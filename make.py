import os, json, time, asyncio, subprocess as sp, urllib.request

E = os.environ.get
LANG, SEC = E("LANG_CODE", "bn"), int(E("SECONDS_LEN", "35"))
DEMO, SILENT, FPS = E("DEMO") == "true", E("SILENT") == "1", int(E("FPS", "30"))
VOICE = E("VOICE") or {"bn": "bn-BD-PradeepNeural", "en": "en-US-AndrewNeural"}[LANG]

PROMPT = """You direct a vertical 3D low-poly explainer Short: "why was it built this way?" (engineering / nature / history).
Topic: {topic}. Narration language: {lang}. Length about {sec} s (about {words} words total).
Structure: hook, cause, failure, fix, reveal. Only well-established facts. One continuous drone shot.
World: y is up, green ground at y=0, keep everything within x,z -18..18. Build recognisable objects from MANY parts.
Return JSON only:
{{"title":str,
"objects":[{{"id":str,"at":[x,y,z],"hidden":bool,"spin":[x,y,z] radians per second (optional, only for rotating things),
 "parts":[{{"s":"box|cyl|cone|sphere|torus|gear","p":[x,y,z] relative,"size":[w,h,d],"r":[deg,deg,deg],"c":"#rrggbb"}}]}}],
"beats":[{{"say":str (one short sentence),"cam":{{"target":[x,y,z],"dist":number 8..55,"az":degrees,"el":degrees 8..70}},
 "show":[ids],"hide":[ids],"flash":{{"ids":[ids],"color":"#rrggbb"}},"arrow":{{"from":[x,y,z],"to":[x,y,z]}} (optional)}}]}}
Flash red for the problem, orange for the fix, yellow for the key idea. Put an arrow in the last beat."""

def plan():
    if DEMO:
        return json.load(open("demo.json", encoding="utf-8"))
    model = E("GEMINI_MODEL") or "gemini-flash-latest"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    text = PROMPT.format(topic=E("TOPIC") or "pick a surprising one yourself", sec=SEC,
                         lang={"bn": "Bangla", "en": "English"}[LANG], words=int(SEC * 2.3))
    body = {"contents": [{"parts": [{"text": text}]}],
            "generationConfig": {"responseMimeType": "application/json"}}
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, json.dumps(body).encode(),
                  {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
            res = json.load(urllib.request.urlopen(req, timeout=300))
            data = json.loads(res["candidates"][0]["content"]["parts"][0]["text"])
            assert data["objects"] and all(b["say"] and b["cam"]["target"] for b in data["beats"])
            return data
        except Exception as ex:
            print("retry:", ex)
            time.sleep(30 * (attempt + 1))
    raise SystemExit("Gemini থেকে সঠিক প্ল্যান পাওয়া যায়নি (key/quota দেখুন)")

async def speak(text, path):
    import edge_tts
    for attempt in range(4):
        try:
            return await edge_tts.Communicate(text, VOICE).save(path)
        except Exception as ex:
            print("tts retry:", ex)
            await asyncio.sleep(10)
    raise SystemExit("TTS ব্যর্থ")

def voice(beats):
    t, files = 0.0, []
    for i, b in enumerate(beats):
        wav = f"out/a{i}.wav"
        if SILENT:
            sp.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                    "-t", str(max(2, len(b["say"].split()) / 2.4)), wav], check=True)
        else:
            asyncio.run(speak(b["say"], f"out/a{i}.mp3"))
            sp.run(["ffmpeg", "-v", "error", "-y", "-i", f"out/a{i}.mp3", "-ar", "48000", "-ac", "1", wav], check=True)
        d = float(sp.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav]))
        b["start"], b["dur"] = t, d
        t += d
        files.append(f"file 'a{i}.wav'")
    open("out/list.txt", "w").write("\n".join(files))
    sp.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", "out/list.txt", "out/voice.wav"], check=True)
    return t

def render(data, total):
    from playwright.sync_api import sync_playwright
    ff = sp.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
                   "-i", "out/voice.wav", "-vf", "scale=1080:1920", "-c:v", "libx264", "-crf", "20",
                   "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "out/short.mp4"], stdin=sp.PIPE)
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
        page = br.new_page(viewport={"width": 720, "height": 1280})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_content(open("scene.html", encoding="utf-8").read())
        page.add_script_tag(path="node_modules/three/build/three.min.js")
        page.evaluate("d => setup(d)", data)
        n = int(total * FPS)
        for i in range(n):
            page.evaluate("t => draw(t)", i / FPS)
            ff.stdin.write(page.screenshot(type="jpeg", quality=92))
            if i % 100 == 0:
                print(f"frame {i}/{n}", flush=True)
                if errors:
                    raise SystemExit(errors[0])
        br.close()
    ff.stdin.close()
    if ff.wait():
        raise SystemExit("ffmpeg ব্যর্থ")

os.makedirs("out", exist_ok=True)
data = plan()
json.dump(data, open("out/plan.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
render(data, voice(data["beats"]))
open("out/title.txt", "w", encoding="utf-8").write(data.get("title", ""))
for f in os.listdir("out"):
    if f.startswith("a") or f in ("list.txt", "voice.wav"):
        os.remove("out/" + f)
print("done: out/short.mp4")
