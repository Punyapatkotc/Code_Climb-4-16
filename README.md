# Code Climb

เว็บแอปฝึกอ่านโค้ด Python แบบไต่เลเวล ง่าย → กลาง → ยาก (ผ่านเลเวลก่อนหน้าถึงจะปลดล็อกเลเวลถัดไป)

## ข้อมูลที่แอปเก็บ (ฐานข้อมูล SQLite)
| ตาราง | เก็บอะไร |
|---|---|
| users | ชื่อผู้ใช้ + รหัสผ่านที่แฮชแล้ว |
| levels | ชื่อเลเวล, โจทย์, เฉลย |
| progress | เลเวลที่ผู้ใช้แต่ละคนผ่านแล้ว + จำนวนครั้งที่ลอง |

## ฐานข้อมูลถูกซ่อนอย่างไร
1. เบราว์เซอร์คุยได้แค่กับ API (`/api/...`) ไม่มีทางเข้าถึงไฟล์ฐานข้อมูลโดยตรง
2. เฉลยไม่เคยถูกส่งไปหน้าเว็บ ตรวจคำตอบที่ฝั่งเซิร์ฟเวอร์เท่านั้น
3. รหัสผ่านเก็บเป็นแฮช (`generate_password_hash`)
4. SQL ทุกคำสั่งใช้พารามิเตอร์ `?` กัน SQL injection
5. `.env` และ `data.db` อยู่ใน `.gitignore` จึงไม่ถูกอัปขึ้น GitHub
6. โจทย์ของเลเวลที่ยังล็อกอยู่จะไม่ถูกส่งออกไป

## รัน
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # แล้วแก้ SECRET_KEY
python app.py                                         # เปิด http://127.0.0.1:5000
```

## อัปขึ้น GitHub
สร้าง repo ว่างบน github.com ก่อน (ไม่ต้องติ๊กสร้าง README) แล้วรัน
```
git init
git add .
git commit -m "first commit"
git branch -M main
git remote add origin https://github.com/<ชื่อผู้ใช้>/code-climb.git
git push -u origin main
```

## ต่อยอดเลเวลถัดไป
- เพิ่มโจทย์ในลิสต์ `LEVELS` ใน `app.py`
- เปลี่ยนเป็นโจทย์ "เขียนโค้ดเอง" แล้วรันในแซนด์บ็อกซ์
- ตารางคะแนน / ย้ายเป็น PostgreSQL
