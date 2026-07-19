// State
let files = [];
let isConverting = false;

// DOM Elements
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileList = document.getElementById('fileList');
const formatSelect = document.getElementById('formatSelect');
const qualitySelect = document.getElementById('qualitySelect');
const bitrateSelect = document.getElementById('bitrateSelect');
const convertBtn = document.getElementById('convertBtn');
const clearBtn = document.getElementById('clearBtn');
const progressContainer = document.getElementById('progressContainer');
const progressFill = document.getElementById('progressFill');
const progressText = document.getElementById('progressText');
const progressPercent = document.getElementById('progressPercent');
const status = document.getElementById('status');

// Drag & Drop
dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('dragover');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('dragover');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('dragover');
    handleFiles(e.dataTransfer.files);
});

dropZone.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', (e) => {
    handleFiles(e.target.files);
    fileInput.value = '';
});

// Handle files
function handleFiles(fileList) {
    const audioFiles = Array.from(fileList).filter(file => {
        const ext = file.name.split('.').pop().toLowerCase();
        return ['mp3', 'wav', 'flac', 'aac', 'ogg', 'm4a', 'mp4', 'm4b'].includes(ext);
    });
    
    audioFiles.forEach(file => {
        if (!files.find(f => f.name === file.name && f.size === file.size)) {
            files.push(file);
        }
    });
    
    renderFiles();
    updateButtons();
    showStatus(`Added ${audioFiles.length} file(s)`, 'success');
}

// Render files
function renderFiles() {
    if (files.length === 0) {
        fileList.innerHTML = '';
        return;
    }
    
    fileList.innerHTML = files.map((file, index) => {
        const size = (file.size / (1024 * 1024)).toFixed(2);
        const icon = getFileIcon(file.name);
        return `
            <div class="file-item">
                <div class="file-info">
                    <span class="file-icon">${icon}</span>
                    <span class="file-name">${file.name}</span>
                    <span class="file-size">${size} MB</span>
                </div>
                <div class="file-status">
                    <span class="status-badge">Ready</span>
                    <button class="file-remove" data-index="${index}">✕</button>
                </div>
            </div>
        `;
    }).join('');
    
    // Remove handlers
    document.querySelectorAll('.file-remove').forEach(btn => {
        btn.addEventListener('click', (e) => {
            const index = parseInt(e.target.dataset.index);
            files.splice(index, 1);
            renderFiles();
            updateButtons();
            if (files.length === 0) {
                showStatus('No files selected', '');
            }
        });
    });
}

// Get file icon
function getFileIcon(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    const icons = {
        'mp3': '🎵', 'wav': '🎵', 'flac': '🎵',
        'aac': '🎵', 'ogg': '🎵', 'm4a': '🎵',
        'mp4': '🎬', 'm4b': '📚'
    };
    return icons[ext] || '📄';
}

// Update buttons
function updateButtons() {
    convertBtn.disabled = files.length === 0 || isConverting;
}

// Show status
function showStatus(message, type = '') {
    status.textContent = message;
    status.className = type;
}

// Quality change
qualitySelect.addEventListener('change', () => {
    const quality = qualitySelect.value;
    const bitrateMap = {
        'best': '320k',
        'high': '256k',
        'medium': '192k',
        'low': '128k'
    };
    bitrateSelect.value = bitrateMap[quality];
});

// Convert
convertBtn.addEventListener('click', async () => {
    if (isConverting || files.length === 0) return;
    
    isConverting = true;
    updateButtons();
    
    const format = formatSelect.value;
    const quality = qualitySelect.value;
    const bitrate = bitrateSelect.value;
    
    // Show progress
    progressContainer.style.display = 'block';
    progressFill.style.width = '0%';
    progressText.textContent = 'Starting conversion...';
    progressPercent.textContent = '0%';
    
    let progress = 0;
    
    try {
        if (files.length === 1) {
            // Single file
            await convertSingleFile(files[0], format, quality, bitrate);
        } else {
            // Batch conversion
            await convertBatch(files, format, quality, bitrate);
        }
        
        // Success
        showStatus(`✅ Successfully converted ${files.length} file(s)!`, 'success');
        files = [];
        renderFiles();
        updateButtons();
        progressFill.style.width = '100%';
        progressPercent.textContent = '100%';
        
    } catch (error) {
        showStatus(`❌ ${error.message}`, 'error');
    } finally {
        isConverting = false;
        updateButtons();
        setTimeout(() => {
            progressContainer.style.display = 'none';
            progressFill.style.width = '0%';
        }, 3000);
    }
});

// Convert single file
async function convertSingleFile(file, format, quality, bitrate) {
    const formData = new FormData();
    formData.append('audio', file);
    formData.append('format', format);
    formData.append('quality', quality);
    formData.append('bitrate', bitrate);
    
    progressText.textContent = `Converting ${file.name}...`;
    
    const response = await fetch('/api/convert', {
        method: 'POST',
        body: formData
    });
    
    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error || 'Conversion failed');
    }
    
    // Simulate progress
    await simulateProgress();
    
    const blob = await response.blob();
    downloadFile(blob, `converted_${file.name.split('.')[0]}.${format}`);
}

// Convert batch
async function convertBatch(files, format, quality, bitrate) {
    const formData = new FormData();
    files.forEach(file => formData.append('audio[]', file));
    formData.append('format', format);
    formData.append('quality', quality);
    formData.append('bitrate', bitrate);
    
    progressText.textContent = `Converting ${files.length} files...`;
    
    const response = await fetch('/api/convert/batch', {
        method: 'POST',
        body: formData
    });
    
    if (!response.ok) {
        const error = await response.json();
        throw new Error(error.error || 'Batch conversion failed');
    }
    
    await simulateProgress();
    
    const blob = await response.blob();
    downloadFile(blob, `converted_audio_batch.zip`);
}

// Simulate progress
function simulateProgress() {
    return new Promise((resolve) => {
        let progress = 0;
        const interval = setInterval(() => {
            progress += Math.random() * 8 + 2;
            if (progress >= 100) {
                clearInterval(interval);
                progress = 100;
                resolve();
            }
            progressFill.style.width = `${Math.min(progress, 95)}%`;
            progressPercent.textContent = `${Math.min(Math.round(progress), 95)}%`;
        }, 200);
    });
}

// Download file
function downloadFile(blob, filename) {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
}

// Clear all
clearBtn.addEventListener('click', () => {
    files = [];
    renderFiles();
    updateButtons();
    showStatus('Cleared all files', '');
    progressContainer.style.display = 'none';
});

// Keyboard shortcuts
document.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !convertBtn.disabled) {
        convertBtn.click();
    }
    if (e.key === 'Escape') {
        clearBtn.click();
    }
});

console.log('🎵 Audio Converter loaded successfully!');