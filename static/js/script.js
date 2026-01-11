document.addEventListener('DOMContentLoaded', async () => {
    const voiceSelect = document.getElementById('voice-select');
    const speedSlider = document.getElementById('speed-slider');
    const speedValue = document.getElementById('speed-value');
    const generateBtn = document.getElementById('generate-btn');
    const textInput = document.getElementById('text-input');
    const resultArea = document.getElementById('result-area');
    const audioPlayer = document.getElementById('audio-player');
    const downloadLink = document.getElementById('download-link');
    const btnText = generateBtn.querySelector('.btn-text');
    const loader = generateBtn.querySelector('.loader');


    const textFile = document.getElementById('text-file');
    const pitchSelect = document.getElementById('pitch-select');
    const formatSelect = document.getElementById('format-select');
    const musicFile = document.getElementById('music-file');
    const musicVolSlider = document.getElementById('music-vol');
    const musicVolContainer = document.getElementById('music-vol-container');
    const musicVolVal = document.getElementById('music-vol-val');

    // Preview Elements
    const musicPreviewPlayer = document.getElementById('music-preview-player');
    const previewMusicBtn = document.getElementById('preview-music-btn');
    const testVoiceBtn = document.getElementById('test-voice-btn');

    // Load Text File
    textFile.addEventListener('change', (e) => {
        const file = e.target.files[0];
        if (file) {
            const reader = new FileReader();
            reader.onload = (e) => {
                textInput.value = e.target.result;
            };
            reader.readAsText(file);
        }
    });

    // Toggle Music Section & Set Preview Source
    musicFile.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            musicVolContainer.classList.remove('hidden');
            // Create URL for preview
            const fileURL = URL.createObjectURL(e.target.files[0]);
            musicPreviewPlayer.src = fileURL;
            musicPreviewPlayer.volume = parseInt(musicVolSlider.value) / 100;
        } else {
            musicVolContainer.classList.add('hidden');
            musicPreviewPlayer.pause();
            musicPreviewPlayer.src = "";
        }
    });

    // Update music volume display & Preview Volume
    musicVolSlider.addEventListener('input', (e) => {
        const val = e.target.value;
        musicVolVal.textContent = val;
        // Preview volume is 0.0 to 1.0
        if (musicPreviewPlayer) {
            musicPreviewPlayer.volume = parseInt(val) / 100;
        }
    });

    // Play/Pause Music Preview
    previewMusicBtn.addEventListener('click', () => {
        if (musicPreviewPlayer.paused) {
            musicPreviewPlayer.play();
            previewMusicBtn.textContent = "⏸ Stop Preview";
        } else {
            musicPreviewPlayer.pause();
            musicPreviewPlayer.currentTime = 0; // Reset
            previewMusicBtn.textContent = "▶ Preview Music";
        }
    });

    // Handle Music Player Ended
    musicPreviewPlayer.addEventListener('ended', () => {
        previewMusicBtn.textContent = "▶ Preview Music";
    });

    // Test Voice Function (Full Preview)
    testVoiceBtn.addEventListener('click', async () => {
        testVoiceBtn.disabled = true;
        testVoiceBtn.textContent = "Generating Preview...";

        try {
            const formData = new FormData();
            let previewText = textInput.value.trim();
            if (!previewText) {
                previewText = "This is a preview of your current settings with background music.";
            } else if (previewText.length > 200) {
                previewText = previewText.substring(0, 200) + "..."; // Truncate for quick preview
            }

            formData.append('text', previewText);
            formData.append('voice', voiceSelect.value);
            formData.append('speed', speedSlider.value);
            formData.append('pitch', pitchSelect.value);
            formData.append('output_format', 'mp3'); // Force MP3 for faster preview

            if (musicFile.files.length > 0) {
                formData.append('music_file', musicFile.files[0]);
                formData.append('music_volume', musicVolSlider.value);
            }

            const response = await fetch('/api/generate', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) throw new Error('Preview failed');
            const data = await response.json();

            // Play directly
            const audio = new Audio(data.audio_url);
            audio.play();

        } catch (e) {
            alert("Preview failed: " + e.message);
        } finally {
            testVoiceBtn.disabled = false;
            testVoiceBtn.textContent = "▶ Test Settings";
        }
    });



    // Fetch available voices
    try {
        const response = await fetch('/api/voices');
        const data = await response.json();

        // Clear existing options
        voiceSelect.innerHTML = '';

        data.voices.forEach(voice => {
            const option = document.createElement('option');
            option.value = voice;
            option.textContent = voice;

            // Set default to English Heart
            if (voice.includes('Heart')) {
                option.selected = true;
            }
            voiceSelect.appendChild(option);
        });
    } catch (e) {
        console.error("Failed to load voices", e);
    }

    // Update slider value display
    speedSlider.addEventListener('input', (e) => {
        speedValue.textContent = e.target.value;
    });

    // Handle Generation
    generateBtn.addEventListener('click', async () => {
        const text = textInput.value.trim();
        if (!text) return;

        // UI State: Loading
        generateBtn.disabled = true;
        btnText.textContent = "Generating...";
        loader.classList.remove('hidden');
        resultArea.classList.add('hidden');

        try {
            // Use FormData for file upload support
            const formData = new FormData();
            formData.append('text', text);
            formData.append('voice', voiceSelect.value);
            formData.append('speed', speedSlider.value);
            formData.append('pitch', pitchSelect.value);
            formData.append('output_format', formatSelect.value);

            if (musicFile.files.length > 0) {
                formData.append('music_file', musicFile.files[0]);
                formData.append('music_volume', musicVolSlider.value);
            }

            const response = await fetch('/api/generate', {
                method: 'POST',
                body: formData // No Content-Type header needed, browser sets it
            });

            if (!response.ok) {
                const err = await response.json();
                throw new Error(err.detail || 'Generation failed');
            }

            const data = await response.json();

            // Set audio source
            audioPlayer.src = data.audio_url;
            downloadLink.href = data.audio_url;
            // Update download filename extension
            if (data.audio_url.endsWith('.mp3')) {
                downloadLink.download = "speech.mp3";
            } else {
                downloadLink.download = "speech.wav";
            }

            // Show Result
            resultArea.classList.remove('hidden');
            audioPlayer.play();



        } catch (error) {
            console.error(error);
            alert("Error generating speech: " + error.message);
        } finally {
            // UI State: Reset
            generateBtn.disabled = false;
            btnText.textContent = "Generate Speech";
            loader.classList.add('hidden');
        }
    });


});
