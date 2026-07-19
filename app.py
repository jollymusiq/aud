import os
import uuid
import subprocess
import json
import shutil
from datetime import datetime
from pathlib import Path
from flask import Flask, request, send_file, jsonify, render_template
from flask_cors import CORS
from werkzeug.utils import secure_filename

app = Flask(__name__, static_folder='public', static_url_path='')
CORS(app)

# Configuration
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['CONVERTED_FOLDER'] = 'converted'

# Create folders
for folder in [app.config['UPLOAD_FOLDER'], app.config['CONVERTED_FOLDER']]:
    Path(folder).mkdir(exist_ok=True)

# Supported formats
SUPPORTED_FORMATS = {
    'mp3': {'codec': 'libmp3lame', 'mime': 'audio/mpeg', 'extension': 'mp3'},
    'wav': {'codec': 'pcm_s16le', 'mime': 'audio/wav', 'extension': 'wav'},
    'flac': {'codec': 'flac', 'mime': 'audio/flac', 'extension': 'flac'},
    'aac': {'codec': 'aac', 'mime': 'audio/aac', 'extension': 'aac'},
    'ogg': {'codec': 'libvorbis', 'mime': 'audio/ogg', 'extension': 'ogg'},
    'm4a': {'codec': 'aac', 'mime': 'audio/mp4', 'extension': 'm4a'}
}

ALLOWED_EXTENSIONS = set(SUPPORTED_FORMATS.keys()) | {'mp4', 'm4b', 'm4p'}

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_file_size(filepath):
    """Get human-readable file size"""
    size = os.path.getsize(filepath)
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024.0:
            return f"{size:.1f} {unit}"
        size /= 1024.0
    return f"{size:.1f} TB"

def get_audio_info(filepath):
    """Extract audio metadata using ffprobe"""
    try:
        cmd = [
            'ffprobe', '-v', 'quiet',
            '-print_format', 'json',
            '-show_format',
            '-show_streams',
            filepath
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        data = json.loads(result.stdout)
        
        # Extract useful info
        info = {
            'duration': 'N/A',
            'bitrate': 'N/A',
            'sample_rate': 'N/A',
            'channels': 'N/A',
            'codec': 'N/A'
        }
        
        if 'format' in data:
            if 'duration' in data['format']:
                duration = float(data['format']['duration'])
                minutes = int(duration // 60)
                seconds = int(duration % 60)
                info['duration'] = f"{minutes}:{seconds:02d}"
            if 'bit_rate' in data['format']:
                info['bitrate'] = f"{int(data['format']['bit_rate']) // 1000} kbps"
        
        if 'streams' in data:
            for stream in data['streams']:
                if stream.get('codec_type') == 'audio':
                    if 'sample_rate' in stream:
                        info['sample_rate'] = f"{int(stream['sample_rate']) // 1000} kHz"
                    if 'channels' in stream:
                        info['channels'] = stream['channels']
                    if 'codec_name' in stream:
                        info['codec'] = stream['codec_name'].upper()
                    break
        
        return info
    except:
        return {'duration': 'N/A', 'bitrate': 'N/A', 'sample_rate': 'N/A', 'channels': 'N/A', 'codec': 'N/A'}

@app.route('/')
def index():
    """Serve the main page"""
    return app.send_static_file('index.html')

@app.route('/api/formats', methods=['GET'])
def get_formats():
    """Return supported formats"""
    return jsonify({
        'input': list(ALLOWED_EXTENSIONS),
        'output': list(SUPPORTED_FORMATS.keys())
    })

@app.route('/api/info', methods=['POST'])
def get_info():
    """Get audio file information"""
    try:
        if 'audio' not in request.files:
            return jsonify({'error': 'No file uploaded'}), 400
        
        file = request.files['audio']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Save temporarily
        filename = secure_filename(file.filename)
        temp_path = os.path.join(app.config['UPLOAD_FOLDER'], f"temp_{uuid.uuid4()}_{filename}")
        file.save(temp_path)
        
        # Get info
        info = get_audio_info(temp_path)
        info['filename'] = filename
        info['size'] = get_file_size(temp_path)
        
        # Cleanup
        os.remove(temp_path)
        
        return jsonify(info)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/convert', methods=['POST'])
def convert_audio():
    """Convert audio file"""
    try:
        # Validate file
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file uploaded'}), 400
        
        file = request.files['audio']
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        if not allowed_file(file.filename):
            return jsonify({'error': 'File format not supported'}), 400
        
        # Get parameters
        output_format = request.form.get('format', 'mp3').lower()
        bitrate = request.form.get('bitrate', '192k')
        quality = request.form.get('quality', 'high')
        
        if output_format not in SUPPORTED_FORMATS:
            return jsonify({'error': f'Output format {output_format} not supported'}), 400
        
        # Save input file
        original_filename = secure_filename(file.filename)
        input_ext = original_filename.rsplit('.', 1)[1].lower()
        input_filename = f"{uuid.uuid4()}.{input_ext}"
        input_path = os.path.join(app.config['UPLOAD_FOLDER'], input_filename)
        file.save(input_path)
        
        # Prepare output
        output_filename = f"converted_{datetime.now().strftime('%Y%m%d_%H%M%S')}.{output_format}"
        output_path = os.path.join(app.config['CONVERTED_FOLDER'], output_filename)
        
        # Build FFmpeg command
        codec = SUPPORTED_FORMATS[output_format]['codec']
        
        # Special handling for lossless formats
        if output_format == 'wav':
            cmd = ['ffmpeg', '-i', input_path, '-vn', '-acodec', 'pcm_s16le', '-y', output_path]
        elif output_format == 'flac':
            cmd = ['ffmpeg', '-i', input_path, '-vn', '-acodec', 'flac', '-compression_level', '8', '-y', output_path]
        else:
            # Quality settings for lossy formats
            if quality == 'best':
                bitrate = '320k'
            elif quality == 'high':
                bitrate = '256k' if output_format == 'mp3' else '192k'
            elif quality == 'medium':
                bitrate = '192k' if output_format == 'mp3' else '128k'
            elif quality == 'low':
                bitrate = '128k' if output_format == 'mp3' else '64k'
            
            cmd = [
                'ffmpeg', '-i', input_path,
                '-vn',  # No video
                '-acodec', codec,
                '-b:a', bitrate,
                '-y',  # Overwrite
                output_path
            ]
        
        # Run conversion
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True
        )
        
        _, stderr = process.communicate()
        
        if process.returncode != 0:
            os.remove(input_path)
            return jsonify({'error': f'Conversion failed: {stderr[:200]}'}), 500
        
        # Send file
        try:
            return send_file(
                output_path,
                as_attachment=True,
                download_name=output_filename,
                mimetype=SUPPORTED_FORMATS[output_format]['mime']
            )
        finally:
            # Cleanup
            if os.path.exists(input_path):
                os.remove(input_path)
            if os.path.exists(output_path):
                os.remove(output_path)
                
    except Exception as e:
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/convert/batch', methods=['POST'])
def convert_batch():
    """Convert multiple audio files"""
    try:
        files = request.files.getlist('audio[]')
        if not files:
            return jsonify({'error': 'No files uploaded'}), 400
        
        output_format = request.form.get('format', 'mp3')
        bitrate = request.form.get('bitrate', '192k')
        
        converted_files = []
        
        for file in files:
            if file.filename == '' or not allowed_file(file.filename):
                continue
            
            # Save input
            input_ext = file.filename.rsplit('.', 1)[1].lower()
            input_filename = f"{uuid.uuid4()}.{input_ext}"
            input_path = os.path.join(app.config['UPLOAD_FOLDER'], input_filename)
            file.save(input_path)
            
            # Prepare output
            output_filename = f"{file.filename.rsplit('.', 1)[0]}.{output_format}"
            output_path = os.path.join(app.config['CONVERTED_FOLDER'], output_filename)
            
            # Convert
            cmd = [
                'ffmpeg', '-i', input_path,
                '-vn',
                '-acodec', SUPPORTED_FORMATS[output_format]['codec'],
                '-b:a', bitrate,
                '-y',
                output_path
            ]
            
            subprocess.run(cmd, capture_output=True)
            
            if os.path.exists(output_path):
                converted_files.append(output_path)
            
            os.remove(input_path)
        
        if not converted_files:
            return jsonify({'error': 'No files could be converted'}), 400
        
        # Create ZIP
        import zipfile
        zip_path = os.path.join(app.config['CONVERTED_FOLDER'], f"batch_{uuid.uuid4()}.zip")
        
        with zipfile.ZipFile(zip_path, 'w') as zipf:
            for filepath in converted_files:
                zipf.write(filepath, os.path.basename(filepath))
                os.remove(filepath)
        
        try:
            return send_file(
                zip_path,
                as_attachment=True,
                download_name=f"converted_audio_{datetime.now().strftime('%Y%m%d')}.zip",
                mimetype='application/zip'
            )
        finally:
            if os.path.exists(zip_path):
                os.remove(zip_path)
                
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=3000)