import os
import sys
import shutil
from datetime import datetime, timedelta
import pytz
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

# === CONFIGURATION ===
VIDEO_FOLDER = "videos"
UPLOADED_FOLDER = "uploaded"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRET_FILE = "client_secret.json"
CREDENTIALS_FILE = "token.json"

# Time settings
SCHEDULE_TIME = "17:00"  # 5:00 PM
TIMEZONE = "Asia/Karachi"  # ⬅️ CHANGE THIS TO YOUR TIMEZONE!
# Examples: "America/New_York", "Europe/London", "Asia/Kolkata", "Asia/Dubai"

# How many videos to schedule in one run
MAX_VIDEOS_TO_UPLOAD = 10

VIDEO_EXTENSIONS = {'.mp4', '.mov', '.avi', '.mkv', '.webm', '.flv'}

def authenticate():
    creds = None
    if os.path.exists(CREDENTIALS_FILE):
        creds = Credentials.from_authorized_user_file(CREDENTIALS_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRET_FILE, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(CREDENTIALS_FILE, 'w') as token:
            token.write(creds.to_json())
    return build('youtube', 'v3', credentials=creds)

def get_video_files(limit=10):
    videos = []
    for filename in os.listdir(VIDEO_FOLDER):
        _, ext = os.path.splitext(filename)
        if ext.lower() in VIDEO_EXTENSIONS:
            videos.append(os.path.join(VIDEO_FOLDER, filename))
            if len(videos) >= limit:
                break
    return sorted(videos)  # Optional: sort alphabetically

def upload_scheduled_video(youtube, video_path, publish_time_iso):
    filename = os.path.basename(video_path)
    title = os.path.splitext(filename)[0]
    description = title

    body = {
        'snippet': {
            'title': title,
            'description': description,
            'tags': ['auto schedule'],
            'categoryId': '22'
        },
        'status': {
            'privacyStatus': 'private',  # Must be private first
            'publishAt': publish_time_iso  # ISO 8601 format
        }
    }

    media = MediaFileUpload(video_path, chunksize=-1, resumable=True)
    request = youtube.videos().insert(
        part="snippet,status",
        body=body,
        media_body=media
    )

    print(f"Uploading: {title} → Scheduled for {publish_time_iso}")
    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  {int(status.progress() * 100)}% uploaded")
    print(f"✅ Scheduled! Video ID: {response['id']}")
    return response['id']

def main():
    if not os.path.exists(VIDEO_FOLDER):
        print(f"❌ Folder '{VIDEO_FOLDER}' not found!")
        sys.exit(1)
    if not os.path.exists(UPLOADED_FOLDER):
        os.makedirs(UPLOADED_FOLDER)

    video_files = get_video_files(MAX_VIDEOS_TO_UPLOAD)
    if not video_files:
        print("📭 No videos to upload.")
        return

    try:
        youtube = authenticate()
        tz = pytz.timezone(TIMEZONE)

        # Get current time in your timezone
        now = datetime.now(tz)

        for i, video_path in enumerate(video_files):
            # Schedule for day i (today + i days) at 5:00 PM
            scheduled_datetime = now.replace(
                hour=int(SCHEDULE_TIME.split(':')[0]),
                minute=int(SCHEDULE_TIME.split(':')[1]),
                second=0,
                microsecond=0
            ) + timedelta(days=i)

            # If today's 5 PM has passed, start from tomorrow
            if i == 0 and scheduled_datetime < now:
                scheduled_datetime += timedelta(days=1)

            publish_time_iso = scheduled_datetime.isoformat()

            upload_scheduled_video(youtube, video_path, publish_time_iso)
            shutil.move(video_path, os.path.join(UPLOADED_FOLDER, os.path.basename(video_path)))

        print(f"\n🎉 {len(video_files)} videos scheduled successfully!")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    
    main()