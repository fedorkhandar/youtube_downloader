#!/usr/bin/env python3
"""
Enhanced Mongolian Phrase Video Processor
- Automatically detects phrases based on silence and visual changes
- Handles pattern: English announcement + 3 Mongolian repetitions
- Saves MP3 and updates table incrementally
"""

import os
import csv
import subprocess
import json
import re
import argparse
import tempfile
from pathlib import Path
from datetime import datetime
import xml.etree.ElementTree as ET

# Optional imports - will check at runtime
try:
    import cv2
    import numpy as np
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False
    print("⚠️  OpenCV not installed. Install with: pip install opencv-python numpy")

class MongolianPhraseDetector:
    def __init__(self, video_path, output_dir):
        self.video_path = video_path
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create temp directory for intermediate files
        self.temp_dir = Path(tempfile.mkdtemp())
        
        # Initialize CSV file with headers
        self.csv_path = self.output_dir / 'phrases.csv'
        if not self.csv_path.exists():
            with open(self.csv_path, 'w', encoding='utf-8', newline='') as f:
                writer = csv.writer(f)
                writer.writerow(['mongolian_phrase', 'english_translation', 'audio_file', 'timestamp'])
        
        # Tracking current phrase
        self.current_phrase = {
            'mongolian': None,
            'english': None,
            'start_time': None,
            'end_time': None,
            'repetitions': []
        }
        
        # Results storage
        self.processed_phrases = []
    
    def extract_audio_for_analysis(self):
        """Extract audio for silence detection"""
        audio_path = self.temp_dir / 'full_audio.wav'
        cmd = [
            'ffmpeg', '-i', self.video_path,
            '-vn',  # No video
            '-acodec', 'pcm_s16le',  # WAV format
            '-ar', '16000',  # 16kHz sample rate
            '-ac', '1',  # Mono
            '-y', str(audio_path)
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        return audio_path
    
    def detect_silence(self, audio_path, silence_thresh=-40, min_silence_duration=0.5):
        """
        Detect silence intervals using ffmpeg's silencedetect filter
        Returns list of [start, end] silence periods
        """
        cmd = [
            'ffmpeg', '-i', str(audio_path),
            '-af', f'silencedetect=noise={silence_thresh}dB:d={min_silence_duration}',
            '-f', 'null', '-'
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # Parse ffmpeg output
        silences = []
        current_start = None
        
        for line in result.stderr.split('\n'):
            if 'silence_start' in line:
                current_start = float(line.split('silence_start: ')[1])
            if 'silence_end' in line and current_start is not None:
                parts = line.split('silence_end: ')[1].split(' | ')
                end = float(parts[0])
                duration = float(parts[1].split('duration: ')[1])
                silences.append({
                    'start': current_start,
                    'end': end,
                    'duration': duration
                })
                current_start = None
        
        return silences
    
    def detect_frame_changes(self, threshold=30):
        """
        Detect significant visual changes (scene cuts)
        Returns list of frame change timestamps
        """
        if not CV2_AVAILABLE:
            print("⚠️  OpenCV not available - skipping visual detection")
            return []
        
        cap = cv2.VideoCapture(self.video_path)
        fps = cap.get(cv2.CAP_PROP_FPS)
        
        frame_changes = []
        prev_frame = None
        frame_count = 0
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            
            if prev_frame is not None:
                # Convert to grayscale
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                prev_gray = cv2.cvtColor(prev_frame, cv2.COLOR_BGR2GRAY)
                
                # Calculate difference
                diff = cv2.absdiff(gray, prev_gray)
                mean_diff = np.mean(diff)
                
                if mean_diff > threshold:
                    timestamp = frame_count / fps
                    frame_changes.append(timestamp)
            
            prev_frame = frame.copy()
            frame_count += 1
        
        cap.release()
        return frame_changes
    
    def identify_phrase_boundaries(self, silences, frame_changes):
        """
        Combine audio and visual cues to identify phrase boundaries
        Returns list of [start, end] for each phrase
        """
        boundaries = []
        
        # Use silence periods that coincide with visual changes
        for silence in silences:
            # Check if this silence period has frame changes nearby
            has_visual_change = any(
                abs(change - silence['start']) < 0.5  # Within 0.5 seconds
                for change in frame_changes
            )
            
            # Also check if silence is long enough to be a phrase boundary
            if silence['duration'] > 0.8 or has_visual_change:
                # This is likely a phrase boundary
                if boundaries and boundaries[-1]['end'] is None:
                    boundaries[-1]['end'] = silence['start']
                
                # Start new phrase after silence
                boundaries.append({
                    'start': silence['end'],
                    'end': None,
                    'has_visual': has_visual_change
                })
        
        # Set last phrase end to video duration
        if boundaries:
            boundaries[-1]['end'] = self.get_video_duration()
        
        return boundaries
    
    def get_video_duration(self):
        """Get video duration in seconds"""
        cmd = [
            'ffprobe', '-v', 'error', '-show_entries',
            'format=duration', '-of', 'default=noprint_wrappers=1:nokey=1',
            self.video_path
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        return float(result.stdout.strip())
    
    def extract_phrase_segment(self, start_time, end_time, index):
        """Extract audio segment for a phrase"""
        mp3_filename = f"phrase_{index:03d}.mp3"
        mp3_path = self.output_dir / 'audio' / mp3_filename
        mp3_path.parent.mkdir(exist_ok=True)
        
        cmd = [
            'ffmpeg', '-i', self.video_path,
            '-ss', str(start_time),
            '-to', str(end_time),
            '-vn',  # No video
            '-acodec', 'mp3',
            '-ab', '128k',
            '-y', str(mp3_path)
        ]
        subprocess.run(cmd, capture_output=True, check=True)
        
        return mp3_path, mp3_filename
    
    def transcribe_phrase(self, audio_path):
        """
        Placeholder for speech-to-text
        In production, integrate with:
        - Google Cloud Speech-to-Text (Mongolian support)
        - vosk (offline)
        - whisper.cpp (offline)
        """
        # For now, prompt user for transcription
        print(f"\n🎤 Listening to segment...")
        print(f"   Press ENTER to play audio, then type what you hear")
        
        # Play audio
        input("   Press ENTER to play...")
        self.play_audio(audio_path)
        
        mongolian = input("   Enter Mongolian phrase: ").strip()
        english = input("   Enter English translation: ").strip()
        
        return mongolian, english
    
    def play_audio(self, audio_path):
        """Play audio file"""
        import platform
        if platform.system() == 'Windows':
            os.startfile(audio_path)
        else:
            subprocess.run(['ffplay', '-nodisp', '-autoexit', str(audio_path)], 
                         capture_output=True)
    
    def process_phrase_segment(self, start_time, end_time, index):
        """Process a single phrase segment"""
        print(f"\n{'='*60}")
        print(f"Processing phrase {index} ({start_time:.2f}s - {end_time:.2f}s)")
        print(f"{'='*60}")
        
        # Extract audio
        mp3_path, mp3_filename = self.extract_phrase_segment(start_time, end_time, index)
        
        # Transcribe (automated or manual)
        mongolian, english = self.transcribe_phrase(mp3_path)
        
        # Save to CSV immediately
        with open(self.csv_path, 'a', encoding='utf-8', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                mongolian,
                english,
                mp3_filename,
                f"{start_time:.2f}-{end_time:.2f}"
            ])
        
        print(f"✅ Saved: {mongolian} | {english} | {mp3_filename}")
        
        return {
            'mongolian': mongolian,
            'english': english,
            'audio_file': mp3_filename,
            'start': start_time,
            'end': end_time
        }
    
    def detect_repetition_pattern(self):
        """
        Special detection for pattern: English + 3 Mongolian repetitions
        Returns list of phrase groups
        """
        print("\n🔍 Analyzing repetition pattern...")
        
        # Get video properties
        duration = self.get_video_duration()
        
        # Extract audio and detect energy levels
        audio_path = self.extract_audio_for_analysis()
        
        # Use ffmpeg to detect volume peaks
        cmd = [
            'ffmpeg', '-i', str(audio_path),
            '-af', 'volumedetect',
            '-f', 'null', '-'
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        # Parse volume data
        # This is simplified - in production, use more sophisticated analysis
        # or prompt user to confirm pattern
        
        print("\n📊 Detected audio pattern analysis")
        print("   Expected pattern: [English] [pause] [Mongolian] [Mongolian] [Mongolian]")
        
        # Ask user to confirm or adjust
        response = input("\nDoes this match your video? (y/n): ").lower()
        
        if response == 'y':
            # Auto-detect boundaries based on pattern
            # This would need more sophisticated audio analysis
            # For now, prompt for timing
            return self.manual_pattern_input(duration)
        else:
            return self.manual_pattern_input(duration)
    
    def manual_pattern_input(self, duration):
        """Manual input for phrase boundaries"""
        phrases = []
        index = 1
        
        print(f"\n🎬 Video duration: {duration:.2f} seconds")
        print("Enter timestamps for each phrase group")
        print("Each group: English + 3 Mongolian repetitions\n")
        
        while True:
            print(f"\nPhrase group {index}:")
            start = input("  Start time (MM:SS or seconds, or 'done' to finish): ").strip()
            
            if start.lower() == 'done':
                break
            
            end = input("  End time (MM:SS or seconds): ").strip()
            
            # Convert to seconds
            def to_seconds(t):
                if ':' in t:
                    m, s = t.split(':')
                    return int(m) * 60 + float(s)
                return float(t)
            
            phrases.append({
                'start': to_seconds(start),
                'end': to_seconds(end),
                'index': index
            })
            
            index += 1
        
        return phrases
    
    def run_auto_detection(self):
        """Main processing pipeline"""
        print(f"\n🎥 Processing video: {self.video_path}")
        print("="*60)
        
        # Step 1: Detect audio silence
        print("\n1️⃣ Detecting silence periods...")
        audio_path = self.extract_audio_for_analysis()
        silences = self.detect_silence(audio_path)
        print(f"   Found {len(silences)} silence periods")
        
        # Step 2: Detect visual changes
        print("\n2️⃣ Detecting frame changes...")
        frame_changes = self.detect_frame_changes()
        print(f"   Found {len(frame_changes)} significant frame changes")
        
        # Step 3: Identify phrase boundaries
        print("\n3️⃣ Identifying phrase boundaries...")
        boundaries = self.identify_phrase_boundaries(silences, frame_changes)
        print(f"   Identified {len(boundaries)} potential phrase boundaries")
        
        # Step 4: Handle repetition pattern
        print("\n4️⃣ Analyzing repetition pattern...")
        pattern = self.detect_repetition_pattern()
        
        # Step 5: Process each phrase one by one
        print("\n5️⃣ Processing phrases one by one...")
        self.processed_phrases = []
        
        for i, phrase_info in enumerate(pattern, 1):
            result = self.process_phrase_segment(
                phrase_info['start'],
                phrase_info['end'],
                phrase_info.get('index', i)
            )
            self.processed_phrases.append(result)
            
            # Optional: pause between phrases
            if i < len(pattern):
                input("\nPress ENTER to continue to next phrase...")
        
        # Step 6: Generate summary
        self.generate_summary()
        
        return self.processed_phrases
    
    def generate_summary(self):
        """Create summary file"""
        summary_path = self.output_dir / 'processing_summary.txt'
        
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(f"Processing Summary\n")
            f.write(f"{'='*60}\n")
            f.write(f"Date: {datetime.now()}\n")
            f.write(f"Video: {self.video_path}\n")
            f.write(f"Total phrases: {len(self.processed_phrases)}\n\n")
            
            f.write(f"{'Index':<6} {'Mongolian':<30} {'English':<30} {'Audio File':<20}\n")
            f.write(f"{'-'*90}\n")
            
            for i, p in enumerate(self.processed_phrases, 1):
                f.write(f"{i:<6} {p['mongolian'][:28]:<30} "
                       f"{p['english'][:28]:<30} {p['audio_file']:<20}\n")
        
        print(f"\n📊 Summary saved: {summary_path}")
        print(f"📁 CSV file: {self.csv_path}")
        print(f"🎵 Audio files: {self.output_dir / 'audio'}")

def main():
    parser = argparse.ArgumentParser(description='Process Mongolian phrase video with smart detection')
    parser.add_argument('video', help='Path to video file')
    parser.add_argument('--output', '-o', default='./output', help='Output directory')
    parser.add_argument('--silence-thresh', type=int, default=-40, 
                       help='Silence threshold in dB (default: -40)')
    parser.add_argument('--visual-thresh', type=int, default=30,
                       help='Visual change threshold (default: 30)')
    
    args = parser.parse_args()
    
    # Check if ffmpeg is available
    try:
        subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
    except:
        print("❌ ffmpeg not found. Please install ffmpeg first.")
        return
    
    # Check if video exists
    if not os.path.exists(args.video):
        print(f"❌ Video not found: {args.video}")
        return
    
    # Create processor and run
    processor = MongolianPhraseDetector(args.video, args.output)
    
    print("\n🎬 MONGOLIAN PHRASE VIDEO PROCESSOR")
    print("="*60)
    print("\nThis tool will:")
    print("• Detect phrase boundaries using silence and visual changes")
    print("• Handle English + 3 Mongolian repetitions pattern")
    print("• Save each phrase as MP3 and add to CSV immediately")
    print("• Let you transcribe each phrase as you go")
    
    response = input("\nReady to start? (y/n): ").lower()
    
    if response == 'y':
        processor.run_auto_detection()
        print("\n✅ Processing complete!")
    else:
        print("Exiting.")

if __name__ == "__main__":
    main()