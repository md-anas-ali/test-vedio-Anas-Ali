# এক ক্লিকে 3D Explainer Short

## একবারই সেটআপ
1. GitHub-এ নতুন repo খুলে এই ফোল্ডারের সব ফাইল আপলোড করুন (`.github` ফোল্ডারসহ)।
2. https://aistudio.google.com থেকে ফ্রি API key নিন।
3. repo → Settings → Secrets and variables → Actions → New repository secret: `GEMINI_API_KEY`।

## প্রতিবার
Actions → **Make 3D Short** → **Run workflow** → শেষ হলে **short-video** artifact ডাউনলোড করুন।
প্রথমবার `demo` টিক দিয়ে চালিয়ে দেখুন।

আউটপুট: `short.mp4` (1080×1920), `title.txt`, `plan.json`
