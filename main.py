#!/usr/bin/env python3
"""
Simple YouTube Video Downloader
Requirements: pip install pytubefix
"""

import os
from pytubefix import YouTube
from pytubefix.cli import on_progress

def download_video(url, output_path=None):
    """
    Download YouTube video at highest resolution
    
    Args:
        url (str): YouTube video URL
        output_path (str): Optional custom download directory
    """
    try:
        # Create YouTube object with progress callback
        yt = YouTube(url, on_progress_callback=on_progress)
        
        print(f"\n📹 Title: {yt.title}")
        print(f"👤 Channel: {yt.author}")
        print(f"⏱️ Duration: {yt.length} seconds")
        
        # Get highest resolution stream
        video = yt.streams.get_highest_resolution()
        
        # Set download directory
        download_dir = output_path or os.path.join(os.getcwd(), "downloads")
        os.makedirs(download_dir, exist_ok=True)
        
        print(f"\n⬇️ Downloading to: {download_dir}")
        video.download(output_path=download_dir)
        
        print(f"\n✅ Download complete!")
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        return False

def download_audio(url, output_path=None):
    """
    Download only audio from YouTube video
    """
    try:
        yt = YouTube(url, on_progress_callback=on_progress)
        
        print(f"\n🎵 Title: {yt.title}")
        print(f"👤 Channel: {yt.author}")
        
        # Get audio-only stream
        audio = yt.streams.get_audio_only()
        
        download_dir = output_path or os.path.join(os.getcwd(), "downloads")
        os.makedirs(download_dir, exist_ok=True)
        
        print(f"\n⬇️ Downloading audio to: {download_dir}")
        audio.download(output_path=download_dir)
        
        print(f"\n✅ Audio download complete!")
        return True
        
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        return False

def main():
    """Simple interactive CLI"""
    print("\n" + "="*50)
    print("🎬 SIMPLE YOUTUBE DOWNLOADER")
    print("="*50)
    
    while True:
        print("\nOptions:")
        print("1. Download video (highest quality)")
        print("2. Download audio only")
        print("3. Exit")
        
        choice = input("\nChoice (1-3): ").strip()
        
        if choice == '3':
            print("Goodbye! 👋")
            break
            
        if choice not in ['1', '2']:
            print("Invalid choice!")
            continue
        
        url = input("\nEnter YouTube URL: ").strip()
        
        if not url:
            print("No URL provided!")
            continue
        
        if choice == '1':
            download_video(url)
        else:
            download_audio(url)

if __name__ == "__main__":
    main()

    