import os
import random
import soundfile as sf
import torch
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from kokoro import KPipeline
import edge_tts
import asyncio
from pydub import AudioSegment
import io
import shutil

app = FastAPI()

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Kokoro Pipeline (English)
device = 'cuda' if torch.cuda.is_available() else 'cpu'
print(f"Loading Kokoro model on {device}...")
try:
    pipeline = KPipeline(lang_code='a', device=device)
except Exception as e:
    print(f"Error initializing pipeline: {e}")
    pipeline = KPipeline(lang_code='a', device='cpu')

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Voice Mapping
# Categorized into English (Kokoro) and Bengali (Edge-TTS)
VOICES = {
    'English (American Female - Heart)': {'id': 'af_heart', 'engine': 'kokoro'},
    'English (American Female - Bella)': {'id': 'af_bella', 'engine': 'kokoro'},
    'English (American Male - Michael)': {'id': 'am_michael', 'engine': 'kokoro'},
    'English (British Female - Emma)': {'id': 'bf_emma', 'engine': 'kokoro'},
    'English (British Male - George)': {'id': 'bm_george', 'engine': 'kokoro'},
    'Bengali (Bangladesh Female - Nabanita)': {'id': 'bn-BD-NabanitaNeural', 'engine': 'edge'},
    'Bengali (Bangladesh Male - Pradeep)': {'id': 'bn-BD-PradeepNeural', 'engine': 'edge'},
    'Bengali (India Female - Tanishaa)': {'id': 'bn-IN-TanishaaNeural', 'engine': 'edge'},
    'Bengali (India Male - Bashkar)': {'id': 'bn-IN-BashkarNeural', 'engine': 'edge'},
    'Hindi (India Female - Swara)': {'id': 'hi-IN-SwaraNeural', 'engine': 'edge'},
    'Hindi (India Male - Madhur)': {'id': 'hi-IN-MadhurNeural', 'engine': 'edge'},
    'Urdu (Pakistan Female - Uzma)': {'id': 'ur-PK-UzmaNeural', 'engine': 'edge'},
    'Urdu (Pakistan Male - Asad)': {'id': 'ur-PK-AsadNeural', 'engine': 'edge'},
    'Urdu (India Female - Gul)': {'id': 'ur-IN-GulNeural', 'engine': 'edge'},
    'Urdu (India Male - Salman)': {'id': 'ur-IN-SalmanNeural', 'engine': 'edge'},
}

@app.get("/api/voices")
async def get_voices():
    # Return list of voice names
    return {"voices": list(VOICES.keys())}

@app.post("/api/generate")
async def generate_speech(
    text: str = Form(...),
    voice: str = Form(...),
    speed: float = Form(1.0),
    pitch: str = Form("0Hz"),
    music_file: UploadFile = File(None),
    music_volume: int = Form(10), # 1-100 percentage relative or dB reduction
    output_format: str = Form("wav")
):
    voice_info = VOICES.get(voice)
    if not voice_info:
        voice_info = {'id': 'af_heart', 'engine': 'kokoro'}

    # Safe print
    try:
        print(f"Generating: '{text[:20]}...' voice={voice_info['id']} pitch={pitch} music={music_file.filename if music_file else 'None'}")
    except:
        pass

    try:
        os.makedirs("static/audio", exist_ok=True)
        raw_speech_path = f"static/audio/raw_{random.randint(1000,9999)}.wav"
        
        # 1. Generate Speech
        if voice_info['engine'] == 'kokoro':
            # Kokoro doesn't support pitch natively easily, ignoring pitch for now
            generator = pipeline(text, voice=voice_info['id'], speed=speed)
            all_audio = []
            for i, (gs, ps, audio) in enumerate(generator):
                all_audio.append(audio)
            
            if not all_audio:
                raise HTTPException(status_code=500, detail="Failed to generate audio")
            
            final_audio = np.concatenate(all_audio)
            sf.write(raw_speech_path, final_audio, 24000)
            
        elif voice_info['engine'] == 'edge':
            # Edge TTS with Pitch
            # Rate format: "+10%" or "-10%". Speed 1.0 = +0%.
            rate_str = f"{int((speed - 1) * 100):+d}%"
            communicate = edge_tts.Communicate(text, voice_info['id'], rate=rate_str, pitch=pitch)
            await communicate.save(raw_speech_path)

        # 2. Process Audio (Mixing & Conversion)
        speech_audio = AudioSegment.from_file(raw_speech_path)
        
        # Background Music
        if music_file:
            try:
                music_content = await music_file.read()
                music_audio = AudioSegment.from_file(io.BytesIO(music_content))
                
                # Adjust volumes
                # Speech needs to be clear.
                # Music volume comes in as e.g. 10 (quiet) to 50 (loud). 
                # Let's say max music volume is 0dB, min is -30dB?
                # Actually, simple subtraction works well.
                # If volume is 10 (very low), reduce by 20dB. If 50, reduce by 5dB.
                reduction = (50 - int(music_volume)) / 2 
                music_audio = music_audio - reduction - 10 # Baseline reduction
                
                # Loop music if speech is longer
                if len(music_audio) < len(speech_audio):
                    loops = int(len(speech_audio) / len(music_audio)) + 1
                    music_audio = music_audio * loops
                
                # Trim music to speech length
                music_audio = music_audio[:len(speech_audio) + 1000] # Add 1s tail
                
                # Overlay
                final_output = speech_audio.overlay(music_audio, position=0)
                
                # Flatten (add slight silence at end if speech ended abruptly)
                final_output = final_output + AudioSegment.silent(duration=500)
                
            except Exception as e:
                print(f"Music mix error: {e}")
                final_output = speech_audio # Fallback
        else:
            final_output = speech_audio

        # 3. Save Final Output
        # Pydub export requires ffmpeg for mp3. If missing, it might fail.
        # We try to export, catch error, fallback to wav if mp3 requested but failed.
        
        filename = f"speech_{random.randint(10000, 99999)}"
        ext = "mp3" if output_format == "mp3" else "wav"
        output_path = f"static/audio/{filename}.{ext}"
        
        try:
            final_output.export(output_path, format=ext)
        except Exception as e:
            print(f"Export error (ffmpeg missing?): {e}")
            # Fallback to wav
            ext = "wav"
            output_path = f"static/audio/{filename}.{ext}"
            final_output.export(output_path, format="wav")
            
        # Cleanup
        if os.path.exists(raw_speech_path):
            os.remove(raw_speech_path)

        return {"audio_url": f"/static/audio/{filename}.{ext}"}

    except Exception as e:
        print(f"Generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Root endpoint to serve index.html
from starlette.responses import FileResponse

@app.get("/")
async def read_index():
    return FileResponse('static/index.html')
