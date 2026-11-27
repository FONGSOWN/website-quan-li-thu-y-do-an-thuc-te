import os
import sqlite3
from datetime import date, datetime, timedelta

from werkzeug.security import generate_password_hash

from app import create_app


def main():
    password = os.environ.get("PETCARE_DEMO_PASSWORD")
    if not password or len(password) < 8:
        raise SystemExit("Đặt biến môi trường PETCARE_DEMO_PASSWORD (ít nhất 8 ký tự) trước khi chạy seed.")

    application = create_app()
    with application.app_context():
        database = sqlite3.connect(application.config["DATABASE"])
        database.row_factory = sqlite3.Row
        database.execute("PRAGMA foreign_keys = ON")

        try:
            pw_hash = generate_password_hash(password)

            staff_accounts = (
                ("demo_doctor", "BS. Nguyễn Văn Demo", "DOCTOR", "Nội khoa & Khám tổng quát", "Bác sĩ Thú y", 6),
                ("demo_cashier", "Trần Thu Ngân Demo", "CASHIER", "Kế toán & Thu ngân", "Cử nhân", 3),
            )
            for username, full_name, role, specialty, degree, exp in staff_accounts:
                database.execute(
                    """
                    INSERT OR IGNORE INTO users(username, password_hash, full_name, role, specialty, degree, experience_years)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (username, pw_hash, full_name, role, specialty, degree, exp),
                )

            database.execute(
                """
                INSERT OR IGNORE INTO users(username, email, password_hash, full_name, role)
                VALUES (?, ?, ?, ?, 'CUSTOMER')
                """,
                ("demo_customer", "demo.customer@petcare.vn", pw_hash, "Lê Minh Khách"),
            )
            cust_user = database.execute("SELECT id, full_name FROM users WHERE username='demo_customer'").fetchone()

            database.execute(
                """
                INSERT OR IGNORE INTO customers(user_id, phone, address)
                VALUES (?, ?, ?)
                """,
                (cust_user["id"], "0909123456", "123 Đường Nguyễn Văn Cừ, Quận 5, TP.HCM"),
            )
            cust_row = database.execute("SELECT id, phone FROM customers WHERE user_id=?", (cust_user["id"],)).fetchone()

            existing_pets = database.execute("SELECT COUNT(*) FROM pets WHERE customer_id=?", (cust_row["id"],)).fetchone()[0]
            if existing_pets == 0:
                database.executemany(
                    """
                    INSERT INTO pets(customer_id, name, species, breed, birth_date, gender, weight, medical_history, allergies)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (cust_row["id"], "Milo", "Chó", "Corgi", "2023-05-10", "Đực", 11.5, "Đã tiêm đủ 7 bệnh", "Không"),
                        (cust_row["id"], "Mimi", "Mèo", "Anh lông ngắn", "2024-02-14", "Cái", 4.2, "Khỏe mạnh", "Dị ứng hải sản"),
                    ],
                )

            pets = database.execute("SELECT id, name FROM pets WHERE customer_id=? ORDER BY id ASC", (cust_row["id"],)).fetchall()
            pet_1, pet_2 = pets[0], pets[-1]

            doctors = database.execute("SELECT id, full_name FROM users WHERE role='DOCTOR' AND is_active=1 ORDER BY id ASC").fetchall()
            today = date.today()
            shifts = ("Cả ngày", "Sáng", "Chiều")
            for idx, doc in enumerate(doctors):
                for offset in range(14):
                    sched_date = (today + timedelta(days=offset)).isoformat()
                    shift_val = "Cả ngày" if offset in (0, 1) else shifts[(idx + offset) % len(shifts)]
                    database.execute(
                        """
                        INSERT INTO doctor_schedules(doctor_id, schedule_date, shift)
                        VALUES (?, ?, ?)
                        ON CONFLICT(doctor_id, schedule_date) DO UPDATE SET shift=excluded.shift
                        """,
                        (doc["id"], sched_date, shift_val),
                    )

            demo_doc = database.execute("SELECT id FROM users WHERE username='demo_doctor'").fetchone() or doctors[0]
            service = database.execute("SELECT id, name FROM services WHERE is_active=1 ORDER BY id ASC LIMIT 1").fetchone()

            tomorrow_str = (today + timedelta(days=1)).isoformat()
            day_after_str = (today + timedelta(days=2)).isoformat()
            today_str = today.isoformat()

            near_slot = (datetime.now() + timedelta(hours=1)).strftime("%H:00")
            if near_slot < "08:00" or near_slot > "16:00":
                near_slot = "08:00"

            existing_demo_appts = database.execute(
                "SELECT COUNT(*) FROM appointments WHERE customer_id=?", (cust_row["id"],)
            ).fetchone()[0]

            if existing_demo_appts == 0 and service:
                sample_appointments = [
                    (
                        cust_user["full_name"], cust_row["phone"], pet_1["name"],
                        tomorrow_str, service["name"], "Khám định kỳ cho bé Milo",
                        "Đã xác nhận", cust_row["id"], pet_1["id"], demo_doc["id"], service["id"], "09:00",
                    ),
                    (
                        cust_user["full_name"], cust_row["phone"], pet_2["name"],
                        day_after_str, service["name"], "Kiểm tra tiêu hóa",
                        "Chờ duyệt", cust_row["id"], pet_2["id"], demo_doc["id"], service["id"], "14:00",
                    ),
                    (
                        cust_user["full_name"], cust_row["phone"], pet_1["name"],
                        today_str, service["name"], "Lịch sát giờ để test quy tắc 4 tiếng",
                        "Đã xác nhận", cust_row["id"], pet_1["id"], demo_doc["id"], service["id"], near_slot,
                    ),
                ]
                for appt in sample_appointments:
                    database.execute(
                        """
                        INSERT OR IGNORE INTO appointments(
                            full_name, phone, pet_name, appointment_date, service, note,
                            status, customer_id, pet_id, doctor_id, service_id, time_slot
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        appt,
                    )

                database.execute(
                    """
                    INSERT INTO notifications(user_id, content, is_read)
                    VALUES (?, ?, 0)
                    """,
                    (
                        cust_user["id"],
                        f"Lịch hẹn khám của bé {pet_1['name']} vào ngày {tomorrow_str} lúc 09:00 đã được xác nhận.",
                    ),
                )

            database.commit()
            print("Seed dữ liệu thành công!")
            print("  - Khách hàng: demo_customer")
            print("  - Bác sĩ:     demo_doctor")
            print("  - Thu ngân:   demo_cashier")
        finally:
            database.close()


if __name__ == "__main__":
    main()
