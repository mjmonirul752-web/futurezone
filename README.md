# Future Zone — ইয়ারনিং/ওয়ার্ক ওয়েবসাইট

মালিক: Sanny Leone। Flask + SQLite দিয়ে বানানো সম্পূর্ণ কার্যকর মাল্টি-ইউজার সাইট।

## যা যা আছে
- রেজিস্ট্রেশন/লগইন (পাসওয়ার্ড হ্যাশ করা, সেশন ভিত্তিক)
- হোম: ব্যালেন্স, রেফার কাউন্ট, ভেরিফিকেশন নোটিশ, দৈনিক টাস্ক, কমিউনিটি লিংক
- টাস্ক: প্রতিদিন প্রতি টাস্ক একবার করে রিওয়ার্ড
- ওয়ালেট: ডিপোজিট (সর্বনিম্ন ৳১০০) ও উইথড্র (সর্বনিম্ন ৳২০০) রিকোয়েস্ট, লেনদেন হিস্ট্রি
- রেফারেল: ইউনিক কোড FZ-XXXXXX, প্রতি রেফারে ৳১০ বোনাস
- লিডারবোর্ড: সেরা ১০ ইউজার
- অ্যাডমিন প্যানেল (/admin): ইউজার, টাস্ক, ডিপোজিট/উইথড্র অনুমোদন, সেটিংস

## অ্যাডমিন লগইন
- মোবাইল: `01700000000`
- পাসওয়ার্ড: `admin123`
- **প্রথম কাজই হলো এই পাসওয়ার্ড বদলানো** (প্রোফাইল → পাসওয়ার্ড বদলান)।
- খেয়াল রাখুন: ডাটাবেজ ফাঁকা থাকলে প্রথম যে ইউজার রেজিস্টার করবে সে-ও অ্যাডমিন হয়ে যাবে। তাই deploy করার আগেই seed.py চালিয়ে অ্যাডমিন বানিয়ে রাখুন।

## পেমেন্ট নম্বর বদলানো (খুব জরুরি)
ডিফল্ট নম্বর প্লেসহোল্ডার (`01XXXXXXXXX`)। লগইন করুন →
অ্যাডমিন প্যানেল → সেটিংস → বিকাশ/নগদ/রকেট নম্বর বসিয়ে সেভ করুন।

---

## English — How to run locally
```
pip install -r requirements.txt
python seed.py        # creates futurezone.db (run once)
python app.py         # open http://127.0.0.1:5000
```

## ডিপ্লয় করবেন যেভাবে (Render.com)

### ধাপ ১: GitHub-এ আপলোড
1. github.com-এ গিয়ে নতুন রিপো খুলুন, নাম দিন `futurezone` (Private রাখুন)।
2. এই ফাইলগুলো আপলোড করুন (Add file → Upload files):
   `app.py, seed.py, requirements.txt, Procfile, README.md,` পুরো `templates/` ফোল্ডার আর `static/style.css`
   - খেয়াল রাখুন: `futurezone.db` আপলোড করবেন না।
3. Commit changes চাপুন।

### ধাপ ২: Render-এ ডিপ্লয়
1. render.com-এ গিয়ে GitHub দিয়ে লগইন করুন।
2. New → Web Service → আপনার `futurezone` রিপো সিলেক্ট করুন।
3. সেটিংস:
   - Environment: Python 3
   - Build Command: `pip install -r requirements.txt && python seed.py`
   - Start Command: `gunicorn app:app`
   - (অপশনাল) Environment Variables-এ `SECRET_KEY` যোগ করুন — লম্বা একটা র‍্যান্ডম লেখা দিন।
4. Create Web Service চাপুন। কয়েক মিনিটে সাইট লাইভ হবে।

### গুরুত্বপূর্ণ সতর্কতা (English)
- Render free tier sleeps the site and the SQLite file resets on each deploy — your DB lives on the same disk as the code. For real use, either attach a Render Disk (paid) or accept that every new deploy wipes the DB.
- Change the admin password immediately after first login.
- Payment numbers are placeholders — set the real bKash/Nagad/Rocket numbers in Admin → Settings before sharing the site.
