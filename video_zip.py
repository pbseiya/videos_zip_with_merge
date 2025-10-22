import os
import zipfile
import glob
from datetime import datetime

def zip_video_files(source_directory, output_dir, file_prefix, start_datetime_str, end_datetime_str):
    """
    ค้นหาและบีบอัดไฟล์วิดีโอตามช่วงเวลาที่กำหนด

    Args:
        source_directory (str): โฟลเดอร์ที่มีไฟล์วิดีโอ
        output_dir (str): โฟลเดอร์ที่จะบันทึกไฟล์ zip
        file_prefix (str): คำนำหน้าของชื่อไฟล์ (เช่น 'TF1')
        start_datetime_str (str): วันที่และเวลาเริ่มต้นในรูปแบบ 'YYYYMMDDHHMM'
        end_datetime_str (str): วันที่และเวลาสิ้นสุดในรูปแบบ 'YYYYMMDDHHMM'
    """
    try:
        # แปลง string เป็น datetime object เพื่อการเปรียบเทียบ
        start_dt = datetime.strptime(start_datetime_str, '%Y%m%d%H%M')
        end_dt = datetime.strptime(end_datetime_str, '%Y%m%d%H%M')
    except ValueError:
        print("[ข้อผิดพลาด] รูปแบบวันที่และเวลาไม่ถูกต้อง กรุณาใช้ 'YYYYMMDDHHMM'")
        return

    # สร้างชื่อไฟล์ zip จากช่วงเวลา
    output_zip_name = f"{file_prefix}_{start_dt.strftime('%Y%m%d_%H%M')}-{end_dt.strftime('%H%M')}.zip"
    output_zip_path = os.path.join(output_dir, output_zip_name)

    files_to_zip = []
    print(f"กำลังค้นหาไฟล์ใน: {source_directory}")

    # 1. สร้างรายการไฟล์ที่จะบีบอัด
    # ค้นหาไฟล์ .mp4 ทั้งหมดในโฟลเดอร์
    search_pattern = os.path.join(source_directory, f"{file_prefix}*.mp4")
    all_files = glob.glob(search_pattern)

    for file_path in all_files:
        filename = os.path.basename(file_path)
        # ดึงส่วนของวันที่และเวลาจากชื่อไฟล์ (YYYYMMDDHHMMSS)
        try:
            file_timestamp_str = filename[len(file_prefix):len(file_prefix) + 14]
            file_dt = datetime.strptime(file_timestamp_str, '%Y%m%d%H%M%S')

            # เปรียบเทียบว่าไฟล์อยู่ในช่วงเวลาที่ต้องการหรือไม่
            if start_dt <= file_dt <= end_dt:
                files_to_zip.append(file_path)
        except (ValueError, IndexError):
            # ข้ามไฟล์ที่ชื่อไม่ตรงตามรูปแบบ
            print(f"คำเตือน: ข้ามไฟล์ '{filename}' เนื่องจากชื่อไม่ตรงตามรูปแบบ")
            continue

    if not files_to_zip:
        print("ไม่พบไฟล์ที่จะบีบอัด")
        return

    # เรียงลำดับไฟล์ตามชื่อเพื่อให้เป็นระเบียบ
    files_to_zip.sort()

    print("\nไฟล์ที่จะถูกเพิ่มลงใน zip:")
    for f in files_to_zip:
        print(f" - {os.path.basename(f)}")

    # 2. สร้างไฟล์ zip
    try:
        print(f"\nกำลังสร้างไฟล์ zip ที่: {output_zip_path}")
        with zipfile.ZipFile(output_zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for file_path in files_to_zip:
                # arcname ทำให้ใน zip file มีแค่ชื่อไฟล์ ไม่ติด path เต็มมาด้วย
                arcname = os.path.basename(file_path)
                zipf.write(file_path, arcname)
                print(f"  -> เพิ่ม {arcname} เรียบร้อย")

        print(f"\n🎉 สร้างไฟล์ {os.path.basename(output_zip_path)} สำเร็จ!")

    except Exception as e:
        print(f"\n[ข้อผิดพลาด] เกิดปัญหาในการสร้างไฟล์ zip: {e}")


if __name__ == '__main__':
    # --- ตั้งค่าตัวแปรตรงนี้ ---
    SOURCE_DIR = '/home/ds/azfs/projects/aiml/flare/results/SaveResult_Clips_tf1' # โฟลเดอร์ต้นทาง
    OUTPUT_DIR = './' # โฟลเดอร์ปลายทางสำหรับไฟล์ zip

    # ข้อมูลจากชื่อไฟล์
    PREFIX = 'TF1'
    # รูปแบบ 'YYYYMMDDHHMM'
    START_DATETIME = '202506250300'
    END_DATETIME = '202506250800'
    # --------------------------

    # เรียกใช้งานฟังก์ชัน
    zip_video_files(SOURCE_DIR, OUTPUT_DIR, PREFIX, START_DATETIME, END_DATETIME)