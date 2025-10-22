import os
import subprocess
import glob
import json

def merge_videos_with_ffmpeg_nvenc(input_dir, output_file, video_extensions=None):
    """
    อ่านข้อมูล, ค้นหา, และรวมไฟล์วิดีโอในโฟลเดอร์ที่กำหนดโดยใช้ ffmpeg และ NVIDIA NVENC
    ไฟล์จะถูกเรียงตามลำดับชื่อไฟล์ก่อนทำการรวม

    Args:
        input_dir (str): โฟลเดอร์ที่มีไฟล์วิดีโอที่ต้องการรวม
        output_file (str): ชื่อไฟล์วิดีโอผลลัพธ์ (เช่น 'merged_video.mp4')
        video_extensions (list, optional): นามสกุลไฟล์วิดีโอที่ต้องการค้นหา
                                            ค่าเริ่มต้นคือ ['.mp4', '.mkv', '.ts', '.avi', '.mov']
    """
    if video_extensions is None:
        video_extensions = ['.mp4', '.mkv', '.ts', '.avi', '.mov']

    print(f"กำลังค้นหาไฟล์วิดีโอใน: {input_dir}")

    # 1. ค้นหาไฟล์วิดีโอทั้งหมดและเรียงลำดับตามชื่อ
    files_to_merge = []
    for ext in video_extensions:
        # ใช้ glob เพื่อค้นหาไฟล์และป้องกันอักขระพิเศษในชื่อไฟล์
        files_to_merge.extend(glob.glob(os.path.join(input_dir, f'*{ext}')))

    if not files_to_merge:
        print("ไม่พบไฟล์วิดีโอในโฟลเดอร์ที่กำหนด")
        return

    # เรียงลำดับไฟล์ตามชื่อจากน้อยไปมาก
    files_to_merge.sort()

    print("\nพบไฟล์ที่จะรวมเรียงตามลำดับดังนี้:")
    for f in files_to_merge:
        print(f" - {os.path.basename(f)}")

    # --- ส่วนที่เพิ่มเข้ามา: อ่านและแสดงผล FPS และ Duration ---
    print("\n" + "-" * 30)
    print("ข้อมูลไฟล์วิดีโอ:")
    total_duration = 0.0
    try:
        for video_file in files_to_merge:
            # สร้างคำสั่ง ffprobe เพื่อดึงข้อมูล stream ในรูปแบบ JSON
            ffprobe_command = [
                'ffprobe',
                '-v', 'quiet',
                '-print_format', 'json',
                '-show_streams',
                video_file
            ]
            
            result = subprocess.run(ffprobe_command, capture_output=True, text=True, check=True, encoding='utf-8')
            video_info = json.loads(result.stdout)
            
            # ค้นหา video stream
            video_stream = next((stream for stream in video_info['streams'] if stream['codec_type'] == 'video'), None)
            
            if video_stream:
                # คำนวณ FPS จาก r_frame_rate (เช่น "30/1")
                fps_str = video_stream.get('r_frame_rate', '0/1')
                num, den = map(int, fps_str.split('/'))
                fps = num / den if den != 0 else 0
                
                # ดึงค่า Duration (เป็นวินาที)
                duration = float(video_stream.get('duration', '0'))
                total_duration += duration
                
                print(f"  - ไฟล์: {os.path.basename(video_file)}, FPS: {fps:.2f}, ความยาว: {duration:.2f} วินาที")
            else:
                print(f"  - ไฟล์: {os.path.basename(video_file)} - ไม่พบ Video Stream")
        
        print(f"\nความยาวรวมโดยประมาณ: {total_duration:.2f} วินาที")
    except FileNotFoundError:
        print("\n[ข้อผิดพลาด] ไม่พบคำสั่ง 'ffprobe'. กรุณาตรวจสอบว่าติดตั้ง FFmpeg และตั้งค่า PATH ถูกต้อง")
    except Exception as e:
        print(f"\n[ข้อผิดพลาด] ไม่สามารถอ่านข้อมูลวิดีโอได้: {e}")

    # 2. สร้างไฟล์ list ชั่วคราวสำหรับ ffmpeg
    filelist_path = os.path.join(input_dir, 'filelist_for_ffmpeg.txt')
    try:
        with open(filelist_path, 'w', encoding='utf-8') as f:
            for video_file in files_to_merge:
                # จัดการกับชื่อไฟล์ที่มี single quote
                safe_path = os.path.basename(video_file).replace("'", "'\\''")
                f.write(f"file '{safe_path}'\n")

        print(f"\nสร้างไฟล์ลิสต์ชั่วคราวที่: {filelist_path}")

        # 3. สร้างและรันคำสั่ง ffmpeg
        # -hwaccel cuda: ใช้ GPU ในการถอดรหัส (decode) เพื่อลดภาระ CPU
        # -f concat: ใช้ demuxer สำหรับการรวมไฟล์
        # -safe 0: อนุญาตให้ใช้ absolute path ใน filelist
        # -i filelist_for_ffmpeg.txt: ไฟล์ input ที่เป็นลิสต์ของวิดีโอ
        # -c:v h264_nvenc: ใช้ NVIDIA H.264 encoder สำหรับวิดีโอ
        # -preset p5: ตั้งค่าคุณภาพ/ความเร็ว (p1-p7, p7เร็วสุด, p1คุณภาพดีสุด)
        # -c:a copy: คัดลอก stream เสียงโดยไม่เข้ารหัสใหม่ (เร็วและคงคุณภาพเดิม)
        command = [
            'ffmpeg',
            # '-hwaccel', 'cuda', # อาจไม่จำเป็นเสมอไป และอาจทำให้เกิดปัญหากับบางไดรเวอร์
            '-f', 'concat',
            '-safe', '0',
            # ใช้แค่ชื่อไฟล์ลิสต์ เพราะเราจะเปลี่ยน working directory
            '-i', os.path.basename(filelist_path),
            '-c:v', 'h264_nvenc',
            '-preset', 'p5',
            '-c:a', 'copy',
            output_file
        ]

        print("\nกำลังรันคำสั่ง FFmpeg:")
        print(' '.join(command))
        print("-" * 30)

        # รันคำสั่งและรอให้เสร็จสิ้น
        # *** ส่วนที่แก้ไข: เปลี่ยน working directory ไปยังโฟลเดอร์ input ***
        # ทำให้ ffmpeg หาไฟล์เจอได้ถูกต้อง
        subprocess.run(command, check=True, cwd=input_dir)

        print("-" * 30)
        print(f"\n🎉 รวมไฟล์วิดีโอสำเร็จ! ไฟล์ผลลัพธ์อยู่ที่: {output_file}")

    except FileNotFoundError:
        print("\n[ข้อผิดพลาด] ไม่พบคำสั่ง 'ffmpeg'. กรุณาตรวจสอบว่าติดตั้ง FFmpeg และตั้งค่า PATH ถูกต้อง")
    except subprocess.CalledProcessError as e:
        print(f"\n[ข้อผิดพลาด] FFmpeg ทำงานผิดพลาด: {e}")
        print("กรุณาตรวจสอบว่า FFmpeg ของคุณรองรับ h264_nvenc และไฟล์วิดีโอทั้งหมดมี codec และ resolution ที่เข้ากันได้")
    finally:
        # 4. ลบไฟล์ list ชั่วคราว
        if os.path.exists(filelist_path):
            os.remove(filelist_path)
            print(f"\nลบไฟล์ลิสต์ชั่วคราว: {filelist_path}")


if __name__ == '__main__':
    # --- ตั้งค่าตรงนี้ ---
    # ระบุพาธของโฟลเดอร์ที่มีไฟล์วิดีโอ
    # ตัวอย่างสำหรับ Windows: 'C:\\Users\\YourUser\\Videos\\Clips'
    # ตัวอย่างสำหรับ Linux/macOS: '/home/user/videos/clips'
    input_directory = './TF1_20250625_0300-0800'

    # ระบุชื่อไฟล์ผลลัพธ์
    output_filename = 'TF1_20250625_0300-0800.mp4'
    # ---------------------

    # สร้างโฟลเดอร์ตัวอย่างและไฟล์วิดีโอ (สำหรับทดสอบ)
    if not os.path.exists(input_directory):
        print(f"สร้างโฟลเดอร์ตัวอย่าง '{input_directory}' สำหรับการทดสอบ...")
        os.makedirs(input_directory)
        # สร้างไฟล์วิดีโอจำลอง (ต้องมี ffmpeg ก่อน)
        try:
            subprocess.run(['ffmpeg', '-f', 'lavfi', '-i', 'testsrc=duration=3:size=1280x720:rate=30', os.path.join(input_directory, 'part1.mp4')], check=True)
            subprocess.run(['ffmpeg', '-f', 'lavfi', '-i', 'testsrc=duration=3:size=1280x720:rate=30', os.path.join(input_directory, 'part2.mp4')], check=True)
            subprocess.run(['ffmpeg', '-f', 'lavfi', '-i', 'testsrc=duration=3:size=1280x720:rate=30', os.path.join(input_directory, 'part3.mp4')], check=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
             print("\n[คำเตือน] ไม่สามารถสร้างไฟล์วิดีโอตัวอย่างได้ กรุณาวางไฟล์วิดีโอของคุณในโฟลเดอร์ที่กำหนดเอง")


    # ตรวจสอบว่า output file มี directory หรือไม่ ถ้าไม่มีให้ใช้ directory ปัจจุบัน
    if os.path.dirname(output_filename) == '':
        output_path = os.path.join(os.getcwd(), output_filename)
    else:
        output_path = output_filename

    # เรียกใช้ฟังก์ชันเพื่อรวมไฟล์
    # *** ส่วนที่แก้ไข: ส่ง Absolute Path ของ output_path เข้าไปในฟังก์ชัน ***
    # เพื่อให้ ffmpeg บันทึกไฟล์ได้ถูกที่ แม้จะเปลี่ยน working directory ไปแล้ว
    absolute_output_path = os.path.abspath(output_path)
    merge_videos_with_ffmpeg_nvenc(input_directory, absolute_output_path)
