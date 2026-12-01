import os, time, json, random, asyncio, requests, edge_tts
from gtts import gTTS
import numpy as np
from scipy.io.wavfile import write as write_wav
from google import genai
from moviepy.editor import AudioFileClip

GEMINI_API_KEY = os.environ["GEMINI_API_KEY"]
PIXABAY_API_KEY = os.environ.get("PIXABAY_API_KEY", "")
MODE = os.environ.get("VIDEO_MODE", "short")

is_short = (MODE == "short")
word_target = "120 words (strictly 43 to 48 seconds)" if is_short else "850 words (around 5.5 minutes)"
extra_tag = " #Shorts" if is_short else ""
past_lines = [l.strip() for l in open("history.txt", encoding="utf-8").readlines() if l.strip()] if os.path.exists("history.txt") else []
past_topics = "\n".join(past_lines[-30:])

pillars = [
    "HIDDEN EVERYDAY SYSTEMS & CONSUMER TRAPS (how airports, supermarkets, airlines, or luxury brands silently manipulate human behavior)",
    "MONEY PSYCHOLOGY & SECRET GLOBAL ECONOMICS (how billionaires, central banks, global shipping, or mega-corporations really operate)",
    "MIND-BLOWING SCIENCE, SPACE & HUMAN BODY FACTS (rare physical phenomena, deep ocean secrets, or astonishing human biology facts)"
]
chosen_pillar = pillars[len(past_lines) % len(pillars)]

client = genai.Client(api_key=GEMINI_API_KEY)
prompt = f"""You are the host of Khaleel Decoded, a global Vox/Netflix-style explainer channel decoding hidden systems, money psychology, and mind-blowing facts.
MANDATORY GENRE FOR THIS VIDEO: {chosen_pillar}
Invent ONE jaw-dropping, verified topic (never repeat anything from: {past_topics}).

STRICT ANTI-SWIPE RETENTION RULES FOR "script":
1. FIRST SENTENCE (0-2.5 SECONDS): Drop the viewer straight into a shocking counter-intuitive fact with a specific number or everyday object (e.g., "Airports deliberately place security checkpoints miles away from your gate for one psychological reason..."). NEVER start with "Did you know", "Have you ever", or "In today's video".
2. SECOND 10 OPEN LOOP: Tease the hidden mechanism ("...but the real trick happens right after you pass the duty-free stores.") so viewers never swipe away.
3. SEAMLESS LOOP ENDING: End with a sharp 5-word revelation or question that flows grammatically right back into the very first word of the hook when the Short replays!
4. Length: {word_target}. Crisp, punchy 6-to-9 word sentences. NO headings, NO brackets, NO emojis.

Return ONLY valid JSON with these exact keys:
- "title": high-CTR curiosity gap title under 54 characters (do NOT include #Shorts)
- "top_badge": 2 to 3 ALL-CAPS words for top gold/cyan badge (e.g. "HIDDEN SYSTEM", "MONEY DECODED", "MIND-BLOWING FACT")
- "thumb_text": punchy 3 to 4 word thumbnail hook in ALL CAPS (e.g. "THE AIRPORT TRAP")
- "description": gripping YouTube description with facts, money & hidden systems hashtags
- "tags": list of 10 global facts, hidden systems, psychology of money & explainer SEO tags
- "video_keywords": list of 8 simple single-word video queries (e.g. "airport", "money", "space", "city", "technology", "ocean", "earth", "science")
- "script": spoken US English script following all anti-swipe rules above."""

pkg = None
for m in client.models.list():
    if "gemini" in m.name and "flash" in m.name and "image" not in m.name and "audio" not in m.name:
        try:
            raw = client.models.generate_content(model=m.name, contents=prompt).text
            pkg = json.loads(raw.strip().removeprefix("```json").removesuffix("```").strip())
            break
        except Exception:
            continue

if not pkg:
    raise RuntimeError("Gemini busy; will retry next scheduled run.")

final_title = (pkg.get("title", "Khaleel Decoded") + extra_tag)[:95]
meta_out = dict(
    title=final_title,
    top_badge=pkg.get("top_badge", "HIDDEN SYSTEM"),
    description=pkg.get("description", ""),
    tags=pkg.get("tags", []),
    mode=MODE,
    script=pkg.get("script", ""),
    thumb_text=pkg.get("thumb_text", "SYSTEM DECODED")
)
json.dump(meta_out, open("video_meta.json", "w", encoding="utf-8"))

async def try_edge_tts(script_text, voice_name):
    communicate = edge_tts.Communicate(script_text, voice_name, rate="+4%")
    with open("voice.mp3", "wb") as f:
        async for chunk in communicate.stream():
            if chunk.get("type") == "audio":
                f.write(chunk.get("data"))

script_text = pkg.get("script", "")
audio_ok = False
for v_name in ["en-US-AndrewNeural", "en-US-ChristopherNeural", "en-US-GuyNeural"]:
    for attempt in range(2):
        try:
            asyncio.run(try_edge_tts(script_text, v_name))
            if os.path.exists("voice.mp3") and os.path.getsize("voice.mp3") > 10000:
                print(f"1. Generated voiceover with {v_name}", flush=True)
                audio_ok = True
                break
        except Exception:
            time.sleep(3)
    if audio_ok:
        break

if not audio_ok:
    gTTS(text=script_text, lang="en", tld="us").save("voice.mp3")

va = AudioFileClip("voice.mp3")
target_duration = min(va.duration, 50.0) if is_short else va.duration
va.close()

def generate_explainer_bgm(duration_sec, filename="bgm_ready.wav"):
    sr = 22050
    t = np.linspace(0, duration_sec, int(sr * duration_sec), endpoint=False)
    notes = [110.0, 130.81, 146.83, 164.81, 196.0, 164.81, 146.83, 130.81]
    step_len = 0.375
    wave = np.zeros_like(t)
    sub = 0.55 * np.sin(2 * np.pi * 55.0 * t)
    for i, start in enumerate(np.arange(0, duration_sec, step_len)):
        mask = (t >= start) & (t < start + step_len)
        lt = t[mask] - start
        freq = notes[i % len(notes)]
        pluck = np.exp(-lt * 6.5) * (np.sin(2 * np.pi * freq * lt) + 0.35 * np.sin(4 * np.pi * freq * lt))
        wave[mask] = sub[mask] + pluck
    peak = np.max(np.abs(wave)) or 1.0
    write_wav(filename, sr, np.int16((wave / peak) * 0.20 * 32767))

generate_explainer_bgm(target_duration)

# Primary Source: Wikimedia Commons Unlimited Free HD Videos (Zero Rate Limits!)
clip_count = 0
headers = {"User-Agent": "KhaleelDecodedBot/1.0 (https://youtube.com)"}
wiki_api = "/".join(["https:/", "commons.wikimedia.org", "w", "api.php"])
keywords = pkg.get("video_keywords", []) + ["earth space", "city timelapse", "ocean waves", "airport", "technology", "factory"]
random.shuffle(keywords)

for kw in keywords:
    if clip_count >= 16:
        break
    try:
        params = dict(action="query", generator="search", gsrsearch=f"filetype:video {kw}", gsrnamespace="6", gsrlimit="8", prop="videoinfo", viprop="url|size", format="json")
        data = requests.get(wiki_api, params=params, headers=headers, timeout=15).json()
        pages = list(data.get("query", {}).get("pages", {}).values())
        random.shuffle(pages)
        for p in pages:
            if clip_count >= 16:
                break
            vinfo = next(iter(p.get("videoinfo", [])), {})
            v_url = vinfo.get("url", "")
            v_size = vinfo.get("size", 0)
            if v_url.endswith((".mp4", ".webm")) and 150000 < v_size < 18000000:
                v_file = f"clip_{clip_count}.mp4"
                resp = requests.get(v_url, headers=headers, timeout=25)
                if resp.status_code == 200 and len(resp.content) > 150000:
                    with open(v_file, "wb") as f:
                        f.write(resp.content)
                    clip_count += 1
                    print(f"Downloaded HD clip {clip_count} ({kw})", flush=True)
    except Exception:
        continue

# Secondary Backup: Pixabay if fewer than 10 clips
if clip_count < 10 and PIXABAY_API_KEY:
    vid_api = "/".join(["https:/", "pixabay.com", "api", "videos"]) + "/"
    for kw in ["city", "space", "technology", "ocean"]:
        if clip_count >= 14:
            break
        try:
            r = requests.get(vid_api, params=dict(key=PIXABAY_API_KEY, q=kw, per_page=5), timeout=15)
            if r.status_code == 200:
                for v in r.json().get("hits", []):
                    if clip_count >= 14:
                        break
                    vids = v.get("videos", {})
                    v_url = vids.get("medium", {}).get("url") or vids.get("small", {}).get("url")
                    if v_url:
                        v_file = f"clip_{clip_count}.mp4"
                        with open(v_file, "wb") as f:
                            f.write(requests.get(v_url, timeout=20).content)
                        clip_count += 1
        except Exception:
            continue

print(f"2. Total HD motion clips ready: {clip_count}", flush=True)
