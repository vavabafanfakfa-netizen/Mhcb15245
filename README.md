# PM2.5 Chachoengsao Dashboard (starter)

แดชบอร์ดต้นแบบ Streamlit สำหรับจังหวัดฉะเชิงเทรา
- Air4Thai: ค่าจากสถานีตรวจวัดภาคพื้นดินระดับจังหวัด
- GISTDA / เช็คฝุ่น: แหล่งข้อมูลประเมิน PM2.5 รายอำเภอ (ต้องตั้งค่า API resource ที่ตรวจสอบแล้ว)
- แสดงภาพรวม ตารางรายอำเภอ กราฟแนวโน้ม และดาวน์โหลด CSV

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Deployment
Deploy repository นี้บน Streamlit Community Cloud โดยเลือกไฟล์หลัก `app.py`.
อย่าใส่ API key หรือรหัสผ่านลงใน repository; ให้ใช้ Streamlit Secrets หรือ Environment Variables.

## Important limitations
This is a starter, not production-ready:
1. GISTDA API URL and payload schema must be verified against the official resource before enabling district readings.
2. SQLite on ephemeral cloud storage is not durable. Use managed PostgreSQL (for example Supabase) for persistent history.
3. Hourly collection requires a separate scheduled worker/cron job. Page refresh is not a data-collection scheduler.
4. Air4Thai station naming and returned station coverage should be verified after deployment.

## Official data references
- Air4Thai: https://air4thai.pcd.go.th/
- GISTDA PM2.5 Open Data: https://opendata.gistda.or.th/dataset/pm2-5
- Streamlit Community Cloud: https://share.streamlit.io/
