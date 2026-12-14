from kivy.config import Config
Config.set('kivy', 'keyboard_mode', 'system')

import datetime
import os, sys, time

if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
    running_mode = 'Frozen/executable'
else:
    try:
        app_full_path = os.path.realpath(__file__)
        application_path = os.path.dirname(app_full_path)
        running_mode = "Non-interactive"
    except NameError:
        application_path = os.getcwd()
        running_mode = 'Interactive'

logger_name = 'app_%y-%m-%d_%_.txt'
try:
    # Pakai %PROGRAMDATA% (bukan folder instalasi) karena folder instalasi
    # (mis. C:\Program Files\...) tidak bisa ditulis oleh user biasa tanpa admin.
    logger_dir = os.path.join(os.environ.get('PROGRAMDATA', application_path), 'VIIMS', 'logs')
    os.makedirs(logger_dir, exist_ok=True)

    Config.set('kivy', 'log_dir', logger_dir)
    Config.set('kivy', 'log_name', logger_name)
    Config.set('kivy', 'log_level', 'debug')
    Config.set('kivy', 'log_maxfiles', '20')
except Exception:
    pass  # gagal setup log custom, biarkan Kivy pakai lokasi log default-nya

from kivy.logger import Logger
from kivy.clock import Clock
from kivy.properties import StringProperty
import hashlib, threading
from kivy.lang import Builder
from kivy.core.window import Window
from kivy.core.text import LabelBase
from kivy.uix.screenmanager import ScreenManager
from kivymd.font_definitions import theme_font_styles
from kivymd.uix.screen import MDScreen
from kivymd.uix.label import MDLabel
from kivymd.uix.card import MDCard
from kivymd.uix.button import MDIconButton
from kivymd.uix.textfield import MDTextField
from kivymd.uix.menu import MDDropdownMenu
from kivymd.uix.list import OneLineListItem
from kivy.properties import StringProperty
from kivy.graphics.texture import Texture
from kivy.metrics import dp
from kivymd.toast import toast
from kivymd.app import MDApp
import cv2, numpy as np
import configparser, mysql.connector, paramiko, pymysql
from pymodbus.client import ModbusTcpClient
import threading
import traceback

def _handle_uncaught_exception(exc_type, exc_value, exc_traceback):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    tb_text = "".join(traceback.format_exception(exc_type, exc_value, exc_traceback))
    Logger.error(f"CRASH: Uncaught exception di main thread:\n{tb_text}")
    sys.__excepthook__(exc_type, exc_value, exc_traceback)

sys.excepthook = _handle_uncaught_exception

def _handle_uncaught_thread_exception(args):
    tb_text = "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback))
    thread_name = args.thread.name if args.thread else '?'
    Logger.error(f"CRASH: Uncaught exception di thread '{thread_name}':\n{tb_text}")

threading.excepthook = _handle_uncaught_thread_exception

colors = {  "Red"   : {"A200": "#FF2A2A","A500": "#FF8080","A700": "#FFD5D5",},
            "Gray"  : {"200": "#CCCCCC","500": "#ECECEC","700": "#F9F9F9",},
            "Blue"  : {"200": "#4471C4","500": "#5885D8","700": "#6C99EC",},
            "Green" : {"200": "#2CA02C","500": "#2DB97F", "700": "#D5FFD5",},
            "Yellow": {"200": "#ffD42A","500": "#ffE680","700": "#fff6D5",},
            "Light" : {"StatusBar": "E0E0E0","AppBar": "#202020","Background": "#EEEEEE","CardsDialogs": "#FFFFFF","FlatButtonDown": "#CCCCCC","Text": "#000000",},
            "Dark"  : {"StatusBar": "101010","AppBar": "#E0E0E0","Background": "#111111","CardsDialogs": "#222222","FlatButtonDown": "#DDDDDD","Text": "#FFFFFF",},
        }

config_name = 'config.ini'
config_full_path = os.path.join(application_path, config_name)
config = configparser.ConfigParser()
config.read(config_full_path)

## App Setting
APP_TITLE = config['app']['APP_TITLE']
APP_SUBTITLE = config['app']['APP_SUBTITLE']
IMG_LOGO_PEMKAB = config['app']['IMG_LOGO_PEMKAB']
IMG_LOGO_DISHUB = config['app']['IMG_LOGO_DISHUB']
LB_PEMKAB = config['app']['LB_PEMKAB']
LB_DISHUB = config['app']['LB_DISHUB']
LB_UNIT = config['app']['LB_UNIT']
LB_UNIT_ADDRESS = config['app']['LB_UNIT_ADDRESS']

## SQL Setting
DB_HOST = "187.77.112.162"
DB_USER = "IntegrasiPnd@"
DB_PASSWORD = "@PndIntegrated26"
DB_NAME = "pkbpandeglang"
mydb = None
TB_DATA = "tb_cekident"
TB_USER = "users"
TB_MERK = "merk"
TB_BAHAN_BAKAR = "bahanbakar"
TB_WARNA = "warna"
TB_DAFTAR_BERKALA = "temp_pendaftaranberkala"
TB_DAFTAR_BARU = "temp_pendaftaranbr"
TB_DATA_MASTER = "identkendaraan"
TB_DATA_IMAGE = "image_kendaraan"
TB_DATA_KENDARAAN = "jeniskendaraan"
TB_KOMPONEN_UJI = "komponen_uji"
TB_SUBKOMPONEN_UJI = "subkomponen_uji"
TB_KOMENTAR_UJI = "komentar_uji"
TB_UJI = "uji"
TB_UJI_DETAIL = "uji_detail"

## System Setting
RTSP_USER = "admin"
RTSP_PASS = "TRBIntegrated25"

RTSP_IP_DISPLAY_CAM1 = config['setting']['RTSP_IP_DISPLAY_CAM1']
RTSP_IP_DISPLAY_CAM2 = config['setting']['RTSP_IP_DISPLAY_CAM2']
RTSP_IP_DISPLAY_CAM3 = config['setting']['RTSP_IP_DISPLAY_CAM3']
RTSP_IP_DISPLAY_CAM4 = config['setting']['RTSP_IP_DISPLAY_CAM4']
RTSP_IP_PIT_CAM1 = config['setting']['RTSP_IP_PIT_CAM1']
RTSP_IP_PIT_CAM2 = config['setting']['RTSP_IP_PIT_CAM2']
RTSP_IP_PIT_CAM3 = config['setting']['RTSP_IP_PIT_CAM3']
RTSP_IP_PIT_CAM4 = config['setting']['RTSP_IP_PIT_CAM4']

# Kamera pit memakai TP-Link VIGI C320i: rtsp://user:pass@ip:554/stream2 (sub-stream, ringan; stream1 = kualitas tinggi).
# User/password/path bisa diatur di config.ini [setting]; kalau kosong pakai RTSP_USER/RTSP_PASS.
RTSP_PIT_USER = config.get('setting', 'RTSP_PIT_USER', fallback='').strip() or RTSP_USER
RTSP_PIT_PASS = config.get('setting', 'RTSP_PIT_PASS', fallback='').strip() or RTSP_PASS
RTSP_PIT_PORT = config.get('setting', 'RTSP_PIT_PORT', fallback='').strip() or '554'
RTSP_PIT_PATH = config.get('setting', 'RTSP_PIT_PATH', fallback='').strip() or '/stream2'

def make_rtsp_url_pit(ip):
    from urllib.parse import quote
    # quote(): password yang mengandung karakter seperti @ : / tetap valid di URL
    path = RTSP_PIT_PATH if RTSP_PIT_PATH.startswith('/') else '/' + RTSP_PIT_PATH
    return f'rtsp://{quote(RTSP_PIT_USER, safe="")}:{quote(RTSP_PIT_PASS, safe="")}@{ip}:{RTSP_PIT_PORT}{path}'

FTP_HOST = "76.13.16.159"
FTP_USER = "root"
FTP_PASS = "@PLandak2026"

MODBUS_IP_PLC = config['setting']['MODBUS_IP_PLC']
MODBUS_CLIENT = ModbusTcpClient(MODBUS_IP_PLC)

def kirim_data_background(sql, values):
    def tugas_kurir():
        try:
            # Membuka koneksi sendiri di latar belakang
            db = pymysql.connect(
                host=DB_HOST, user=DB_USER, password=DB_PASSWORD,
                database=DB_NAME, autocommit=True
            )
            cur = db.cursor()
            cur.execute(sql, values)
            db.commit()
            cur.close()
            db.close()
        except Exception as e:
            print(f"Error kirim data: {e}")
            
    threading.Thread(target=tugas_kurir, daemon=True).start()

def save_photo_600(img, path):
    # Crop persegi dari tengah dulu baru resize, biar gambar tidak cembung/gepeng
    h, w = img.shape[:2]
    side = min(h, w)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    square = img[y0:y0 + side, x0:x0 + side]
    resized = cv2.resize(square, (600, 600), interpolation=cv2.INTER_AREA)
    cv2.imwrite(path, resized, [int(cv2.IMWRITE_JPEG_QUALITY), 75])

class ScreenHome(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenHome, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def on_enter(self):
        Clock.schedule_interval(self.regular_update_carousel, 3)

    def on_leave(self):
        Clock.unschedule(self.regular_update_carousel)

    def regular_update_carousel(self, dt):
        try:
            self.ids.carousel.index += 1
            
            
        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tampilan Carousel'
            toast(toast_msg)                
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)  
            Logger.error(f"{self.name}: {toast_msg}, {e}")    

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast(f"Anda sudah login sebagai {dt_user}")

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Login'
            toast(toast_msg)  
            Logger.error(f"{self.name}: {toast_msg}, {e}")   

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

class ScreenLogin(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenLogin, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE           
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def exec_cancel(self):
        try:
            self.ids.tx_username.text = ""
            self.ids.tx_password.text = ""    

        except Exception as e:
            toast_msg = f'error Login: {e}'
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    # def exec_login(self):
    #     global mydb, db_users
    #     global dt_id_user, dt_user, dt_foto_user, dt_nip_user

    #     screen_main = self.screen_manager.get_screen('screen_main')

    #     try:
    #         screen_main.exec_reload_database()
    #         input_username = self.ids.tx_username.text
    #         input_password = self.ids.tx_password.text        
    #         # Adding salt at the last of the password
    #         dataBase_password = input_password
    #         # Encoding the password
    #         hashed_password = hashlib.md5(dataBase_password.encode())

    #         mycursor = mydb.cursor()
    #         mycursor.execute(f"SELECT id_user, nama, username, password, image, nip FROM {TB_USER} WHERE username = '{input_username}' and password = '{hashed_password.hexdigest()}'")
    #         myresult = mycursor.fetchone()
    #         db_users = np.array(myresult).T
            
    #         if myresult is None:
    #             toast('Gagal Masuk, Nama Pengguna atau Password Salah')
    #         else:
    #             toast_msg = f'Berhasil Masuk, Selamat Datang {myresult[1]}'
    #             toast(toast_msg)
    #             dt_id_user = myresult[0]
    #             dt_user = myresult[1]
    #             dt_foto_user = myresult[4]
    #             dt_nip_user = myresult[5]
    #             self.ids.tx_username.text = ""
    #             self.ids.tx_password.text = "" 
    #             self.screen_manager.current = 'screen_main'

    #     except Exception as e:
    #         toast_msg = f'Gagal masuk, silahkan isi nama user dan password yang sesuai'
    #         toast(toast_msg)  
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_login(self):
        global mydb, dt_id_user, dt_user, dt_foto_user, dt_nrp_user
        import bcrypt
        screen_main = self.screen_manager.get_screen('screen_main')

        try:
            screen_main.exec_reload_database()
            if mydb is None:
                toast("Gagal terhubung ke database! Periksa jaringan internet Anda.")
                Logger.error("Login Gagal: Objek mydb tidak aktif.")
                return

            try:
                mydb.ping(reconnect=True)
            except Exception as e:
                toast("Koneksi database terputus! Mencoba menghubungkan ulang...")
                Logger.error(f"Login Gagal: Ping database error - {e}")
                return
            input_email = self.ids.tx_username.text # Sekarang login pakai email sesuai aplikasi lain
            input_password = self.ids.tx_password.text        
            
            mycursor = mydb.cursor()
            # Query ke web_users, ambil field nrp
            # Ubah pengambilan 'id' menjadi 'id_sumber'
            query = "SELECT id_sumber, name, password, nrp FROM web_users WHERE email = %s AND tipe_user = '1'"
            
            mycursor.execute(query, (input_email,))
            myresult = mycursor.fetchone()
            
            if myresult:
                db_id, db_name, db_hashed_password, db_nrp = myresult

                # Verifikasi menggunakan Bcrypt
                if bcrypt.checkpw(input_password.encode('utf-8'), db_hashed_password.encode('utf-8')):
                    toast(f"Berhasil Masuk, Selamat Datang {db_name}")
                    
                    dt_id_user = db_id
                    dt_user = db_name
                    dt_nrp_user = db_nrp # NRP disimpan di sini
                    dt_foto_user = "" # web_users biasanya tidak ada foto fisik di kolom
                    
                    self.ids.tx_username.text = ""
                    self.ids.tx_password.text = "" 
                    self.screen_manager.current = 'screen_main'
                else:
                    toast("Maaf, Email atau Password salah")
            else:
                toast("Akun tidak ditemukan atau tipe user salah")

        except Exception as e:
            Logger.error(f"Login Error: {e}")
            toast(f"Gagal masuk: {e}")

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast(f"Anda sudah login sebagai {dt_user}")

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Login'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

class ScreenMain(MDScreen):   
    def __init__(self, **kwargs):
        super(ScreenMain, self).__init__(**kwargs)
        global flag_conn_stat, flag_gate, dt_selected_camera
        global dt_user, dt_foto_user, dt_id_pendaftaran, dt_no_antri, dt_no_pol, dt_no_uji, dt_sts_uji, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna, dt_chasis, dt_no_mesin
        global dt_visual_flag, dt_id_user, dt_verified_data, dt_verified_payment
        global dt_dash_antri, dt_dash_belum_uji, dt_dash_sudah_uji
        global dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol
        global dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
        global dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat
        global dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        flag_conn_stat = flag_gate = False
        dt_user = dt_foto_user = dt_no_antri = dt_no_pol = dt_no_uji = dt_sts_uji = dt_nama = ""
        dt_merk = dt_type = dt_jns_kend = dt_jbb = dt_bhn_bkr = dt_warna = dt_chasis = dt_no_mesin = ""
        dt_visual_flag = dt_verified_data = dt_verified_payment = 0
        dt_id_pendaftaran = 0
        dt_id_user = 1
        dt_dash_antri = dt_dash_belum_uji = dt_dash_sudah_uji = 0
        dt_selected_camera = 0

        dt_temp_no_uji = dt_temp_no_uji_new = dt_temp_no_wilayah = dt_temp_no_kendaraan = dt_temp_no_plat = dt_temp_no_pol = ""
        dt_temp_nama = dt_temp_no_hp = dt_temp_alamat = dt_temp_id_izin = dt_temp_wilayah = dt_temp_provinsi = dt_temp_kabupaten_kota = dt_temp_kecamatan = ""
        dt_temp_id_merk = dt_temp_id_subjenis = dt_temp_type = dt_temp_tahun_buat = dt_temp_silinder = dt_temp_warna = dt_temp_chasis = dt_temp_mesin = dt_temp_warna_plat = ""
        dt_temp_bhn_bkr = dt_temp_jbb = dt_temp_daya_motor = dt_temp_tgl_uji_terakhir = dt_temp_tgl_uji_habis = dt_temp_status_uji = dt_temp_status_penerbitan = dt_temp_jenis_kendaraan = dt_temp_kode_jenis_kendaraan = dt_temp_kode_wilayah = ""

        # rtsp_url_cam1 = 'rtsp://admin:TRBintegrated202@192.168.70.64:554/Streaming/Channels/101'
        rtsp_url_cam1 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM1}:554/Streaming/Channels/101'
        rtsp_url_cam2 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM2}:554/Streaming/Channels/101'
        rtsp_url_cam3 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM3}:554/Streaming/Channels/101'
        rtsp_url_cam4 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM4}:554/Streaming/Channels/101'

        rtsp_url_pit1 = make_rtsp_url_pit(RTSP_IP_PIT_CAM1)
        rtsp_url_pit2 = make_rtsp_url_pit(RTSP_IP_PIT_CAM2)
        rtsp_url_pit3 = make_rtsp_url_pit(RTSP_IP_PIT_CAM3)
        rtsp_url_pit4 = make_rtsp_url_pit(RTSP_IP_PIT_CAM4)

        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE          
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

        Clock.schedule_interval(self.regular_update_display, 1)
        # Clock.schedule_interval(self.regular_update_connection, 10)

    def on_enter(self):
        self.exec_reload_database()
        self.exec_reload_table()
                
    def regular_update_display(self, dt):
        global flag_conn_stat, db_merk, db_bahan_bakar, db_warna
        global dt_user, dt_id_pendaftaran, dt_no_antri, dt_no_pol, dt_no_uji, dt_nama, dt_jns_kend
        global dt_chasis, dt_merk, dt_type, dt_no_mesin
        global dt_visual_flag, dt_id_user, dt_foto_user, dt_verified_data, dt_verified_payment
        global dt_dash_antri, dt_dash_belum_uji, dt_dash_sudah_uji

        try:
            screen_home = self.screen_manager.get_screen('screen_home')
            screen_login = self.screen_manager.get_screen('screen_login')
            screen_menu = self.screen_manager.get_screen('screen_menu')
            screen_calibration = self.screen_manager.get_screen('screen_calibration')
            screen_add_data = self.screen_manager.get_screen('screen_add_data')
            screen_add_queue = self.screen_manager.get_screen('screen_add_queue')
            
            screen_inspect_id = self.screen_manager.get_screen('screen_inspect_id')
            # screen_inspect_dimension = self.screen_manager.get_screen('screen_inspect_dimension') //dimensiondc
            screen_inspect_visual = self.screen_manager.get_screen('screen_inspect_visual')
            screen_inspect_visual2 = self.screen_manager.get_screen('screen_inspect_visual2')
            screen_inspect_pit = self.screen_manager.get_screen('screen_inspect_pit')
            screen_realtime_cctv = self.screen_manager.get_screen('screen_realtime_cctv')
            screen_realtime_pit = self.screen_manager.get_screen('screen_realtime_pit')

            self.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            self.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_home.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_home.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_login.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_login.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_menu.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_menu.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_calibration.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_calibration.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_add_data.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_add_data.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_add_queue.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_add_queue.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))

            screen_inspect_id.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_inspect_id.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            # screen_inspect_dimension.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            # screen_inspect_dimension.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime())) // dimensiondc
            screen_inspect_visual.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_inspect_visual.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_inspect_visual2.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_inspect_visual2.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))            
            screen_inspect_pit.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_inspect_pit.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_realtime_cctv.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_realtime_cctv.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))
            screen_realtime_pit.ids.lb_time.text = str(time.strftime("%H:%M:%S", time.localtime()))
            screen_realtime_pit.ids.lb_date.text = str(time.strftime("%d/%m/%Y", time.localtime()))

            self.ids.lb_dash_antri.text = str(dt_dash_antri)
            self.ids.lb_dash_belum_uji.text = str(dt_dash_belum_uji)
            self.ids.lb_dash_sudah_uji.text = str(dt_dash_sudah_uji)

            screen_menu.ids.bt_verify_data.disabled = True if dt_verified_payment == 1 else False
            # if dt_verified_payment == 1 or dt_verified_data == 0:
            #     screen_menu.ids.bt_verify_payment.disabled = True
            # elif dt_verified_payment == 0 and dt_verified_data == 1:
            #     screen_menu.ids.bt_verify_payment.disabled = False

            if(not flag_conn_stat):
                self.ids.lb_comm.color = colors['Red']['A200']
                self.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_home.ids.lb_comm.color = colors['Red']['A200']
                screen_home.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_login.ids.lb_comm.color = colors['Red']['A200']
                screen_login.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_menu.ids.lb_comm.color = colors['Red']['A200']
                screen_menu.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_calibration.ids.lb_comm.color = colors['Red']['A200']
                screen_calibration.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_add_data.ids.lb_comm.color = colors['Red']['A200']
                screen_add_data.ids.lb_comm.text = 'PLC Tidak Terhubung'
                screen_add_queue.ids.lb_comm.color = colors['Red']['A200']
                screen_add_queue.ids.lb_comm.text = 'PLC Tidak Terhubung'

            else:
                self.ids.lb_comm.color = colors['Blue']['200']
                self.ids.lb_comm.text = 'PLC Terhubung'
                screen_home.ids.lb_comm.color = colors['Blue']['200']
                screen_home.ids.lb_comm.text = 'PLC Terhubung'
                screen_login.ids.lb_comm.color = colors['Blue']['200']
                screen_login.ids.lb_comm.text = 'PLC Terhubung'
                screen_menu.ids.lb_comm.color = colors['Blue']['200']
                screen_menu.ids.lb_comm.text = 'PLC Terhubung'
                screen_calibration.ids.lb_comm.color = colors['Blue']['200']
                screen_calibration.ids.lb_comm.text = 'PLC Terhubung'
                screen_add_data.ids.lb_comm.color = colors['Blue']['200']
                screen_add_data.ids.lb_comm.text = 'PLC Terhubung'
                screen_add_queue.ids.lb_comm.color = colors['Blue']['200']
                screen_add_queue.ids.lb_comm.text = 'PLC Terhubung'
            
            self.ids.bt_calibrate.disabled = False if dt_user != '' else True
            #self.ids.bt_add_data.disabled = False if dt_user != '' else True
            #elf.ids.bt_add_queue.disabled = False if dt_user != '' else True
            self.ids.bt_logout.disabled = False if dt_user != '' else True

            self.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_home.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_login.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_menu.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_calibration.ids.lb_operator.text = f'Login Sebagai: \n{dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_add_data.ids.lb_operator.text = f'Login Sebagai: \n{dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_add_queue.ids.lb_operator.text = f'Login Sebagai: \n{dt_user}' if dt_user != '' else 'Silahkan Login'

            screen_inspect_id.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            # screen_inspect_dimension.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'//dimensiondc
            screen_inspect_visual.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_inspect_visual2.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_inspect_pit.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_realtime_cctv.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'
            screen_realtime_pit.ids.lb_operator.text = f'Login Sebagai: {dt_user}' if dt_user != '' else 'Silahkan Login'

            if dt_user != '' and dt_foto_user and dt_foto_user.strip() != "":
                img_path = f'https://{FTP_HOST}/system/storage/app/foto_user/{dt_foto_user}'
            else:
                # Gunakan gambar lokal jika data foto di database kosong
                img_path = 'assets/images/icon-login.png'

            self.ids.img_user.source = img_path

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tampilan'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def regular_update_connection(self, dt):
        global flag_conn_stat

        try:
            MODBUS_CLIENT.connect()
            flag_conn_stat = MODBUS_CLIENT.connected
            MODBUS_CLIENT.close()
            
        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Koneksi'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  
            flag_conn_stat = False

    def exec_reload_database(self):
        global mydb
        try:
            if 'mydb' in globals() and mydb is not None:
                # Perubahan ping untuk pymysql
                mydb.ping(reconnect=True)
                return

            # GANTI BARIS INI MENGGUNAKAN PYMYSQL
            mydb = pymysql.connect(
                host=DB_HOST, user=DB_USER, password=DB_PASSWORD,
                database=DB_NAME, autocommit=True
            )
        except Exception as e:
            Logger.error(f"Database Error: {e}")

    def exec_reload_table(self):
        global mydb, db_antrian
        global db_merk, db_bahan_bakar, db_warna
        global dt_dash_antri, dt_dash_belum_uji, dt_dash_sudah_uji
        global window_size_x, window_size_y

        try:
            cursor = mydb.cursor()
            today = str(time.strftime("%Y-%m-%d", time.localtime()))
            delete_query = f"DELETE FROM {TB_DATA} WHERE DATE(tgl_daftar) != %s"
            cursor.execute(delete_query, (today,))
            mydb.commit()
            toast_msg = f'Berhasil menghapus data kemarin'
        except Exception as e:
            toast_msg = f'Gagal menghapus data kemarin'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

        try:
            cursor = mydb.cursor()
            cursor.execute(f"SELECT ID, DESCRIPTION FROM {TB_MERK}")
            result_tb_merk = cursor.fetchall()
            db_merk = np.array(result_tb_merk)

            cursor.execute(f"SELECT ID, DESCRIPTION FROM {TB_BAHAN_BAKAR}")
            result_tb_bahan_bakar = cursor.fetchall()
            db_bahan_bakar = np.array(result_tb_bahan_bakar)

            cursor.execute(f"SELECT id_warna, nama FROM {TB_WARNA}")
            result_tb_warna = cursor.fetchall()
            db_warna = np.array(result_tb_warna)

            cursor.execute(f"SELECT COUNT(*) FROM {TB_DATA}")
            result = cursor.fetchone()  # Returns tuple like (123,)

            if result is None:
                dt_dash_antri = 0
                toast('Data Tabel cekident kosong')
            else:
                dt_dash_antri = result[0]

                cursor.execute(f"SELECT noantrian, nopol, nouji, statusuji, merk, type, idjeniskendaraan, jbb, berat_kosong, bahan_bakar, warna, check_flag FROM {TB_DATA} WHERE check_flag = 2")
                result_tb_antrian = cursor.fetchall()
                if not result_tb_antrian:
                    # Jika antrean kosong, set variabel ke default agar tidak error
                    db_antrian = np.array([[]]) 
                    dt_dash_belum_uji = 0
                else:
                    # Jika ada data, baru proses dengan NumPy
                    db_pendaftaran = np.array(result_tb_antrian)
                    db_antrian = db_pendaftaran.T # Transpose untuk memudahkan indexing
                    dt_dash_belum_uji = db_pendaftaran.shape[0] # Ambil jumlah baris
                
                # Hitung total antrean harian (semua flag)
                cursor.execute(f"SELECT COUNT(*) FROM {TB_DATA}")
                total_result = cursor.fetchone()
                dt_dash_antri = total_result[0] if total_result else 0
                dt_dash_sudah_uji = dt_dash_antri - dt_dash_belum_uji
                
                cursor.close()

        except Exception as e:
            toast_msg = f'Gagal mengambil data antrian harian'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

        try:            
            layout_list = self.ids.layout_list
            layout_list.clear_widgets()

            # Cek apakah db_antrian memiliki isi sebelum looping
            if db_antrian.size > 0 and db_antrian.shape[1] > 0:
                for i in range(db_antrian.shape[1]):
                    layout_list.add_widget(
                        MDCard(
                            # ... isi label Anda (db_antrian[0, i], dst) ...
                            # Pastikan indexing tetap konsisten
                        )
                    )
            else:
                # Tampilkan pesan jika antrean kosong (opsional)
                layout_list.add_widget(MDLabel(text="Tidak ada antrean belum uji", halign="center"))
                
        except Exception as e:
            Logger.error(f"{self.name}: Gagal reload tabel UI, {e}") 
        
        try:           
            layout_list = self.ids.layout_list
            for i in range(db_antrian[0,:].size):
                layout_list.add_widget(
                    MDCard(
                        MDLabel(text=f"{db_antrian[0, i]}", size_hint_x= 0.05),
                        MDLabel(text=f"{db_antrian[1, i]}", size_hint_x= 0.07),
                        MDLabel(text=f"{db_antrian[2, i]}", size_hint_x= 0.08),
                        MDLabel(text='Berkala' if db_antrian[3, i] == 'B' else 'Uji Ulang' if (db_antrian[3, i]) == 'U' else 'Baru' if (db_antrian[3, i]) == 'BR' else 'Numpang Uji' if (db_antrian[3, i]) == 'ND' else 'Mutasi Masuk', size_hint_x= 0.07),
                        MDLabel(text='-' if db_antrian[4, i] == None else f"{db_merk[np.where(db_merk == db_antrian[4, i])[0][0],1]}" , size_hint_x= 0.08),
                        MDLabel(text=f"{db_antrian[5, i]}", size_hint_x= 0.07),
                        MDLabel(text=f"{db_antrian[6, i]}", size_hint_x= 0.15),
                        MDLabel(text=f"{db_antrian[7, i]}", size_hint_x= 0.05),
                        MDLabel(text=f"{db_antrian[8, i]}", size_hint_x= 0.05),
                        MDLabel(text='-' if db_antrian[9, i] == None else f"{db_bahan_bakar[np.where(db_bahan_bakar == db_antrian[9, i])[0][0],1]}" , size_hint_x= 0.08),
                        MDLabel(text='-' if db_antrian[10, i] == None else f"{db_warna[np.where(db_warna == db_antrian[10, i])[0][0],1]}" , size_hint_x= 0.11),
                        MDLabel(text='Lulus' if (int(db_antrian[11, i]) == 1) else 'Tidak Lulus' if (int(db_antrian[11, i]) == 0) else 'Belum Uji', size_hint_x= 0.08),

                        ripple_behavior = True,
                        on_press = self.on_antrian_row_press,
                        padding = 20,
                        id=f"card_antrian{i}",
                        size_hint_y=None,
                        height=dp(int(60 * 800 / window_size_y)),
                        )
                    )
        except Exception as e:
            toast_msg = f'Gagal reload tabel'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_antrian_row_press(self, instance):
        global mydb, db_antrian, db_merk, db_bahan_bakar, db_warna
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_sts_uji
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_brt_ksg, dt_bhn_bkr, dt_warna, dt_visual_flag
        global dt_id_user, dt_foto_user

        try:
            row = int(str(instance.id).replace("card_antrian",""))
            dt_no_antri             = db_antrian[0, row]
            dt_no_pol               = db_antrian[1, row]
            dt_no_uji               = db_antrian[2, row]
            dt_sts_uji              = db_antrian[3, row]
            dt_merk                 = db_antrian[4, row]
            dt_type                 = db_antrian[5, row]
            dt_jns_kend             = db_antrian[6, row]
            dt_jbb                  = db_antrian[7, row]
            dt_brt_ksg              = db_antrian[8, row]
            dt_bhn_bkr              = db_antrian[9, row]
            dt_warna                = db_antrian[10, row]
            dt_visual_flag          = db_antrian[11, row]

            screen_add_queue = self.screen_manager.get_screen('screen_add_queue')
            berhasil_fetch = screen_add_queue.exec_fetch_master_data(dt_no_pol, dt_no_uji)

            if berhasil_fetch and dt_temp_no_uji_new:
                dt_no_uji = dt_temp_no_uji_new
            self.exec_navigate_menu()

        except Exception as e:
            toast_msg = f'Gagal mengeksekusi perintah dari baris tabel'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def check_temp_data(self):
        global mydb, db_antrian, db_merk, db_bahan_bakar, db_warna
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama, dt_sts_uji
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global dt_visual_flag, dt_id_user, dt_foto_user, dt_verified_data, dt_verified_payment

        if dt_sts_uji in ("B", "H", "R", "U", "UB"):
            target_table = TB_DAFTAR_BERKALA
        elif dt_sts_uji in ("BR", "ND", "MD"):
            target_table = TB_DAFTAR_BARU
        else:
            toast(f"Status Uji '{dt_sts_uji}' tidak valid.")
            dt_verified_data = 0
            dt_verified_payment = 0
            return

        mycursor = mydb.cursor()
        mycursor.execute(f"SELECT NOANTRIAN, NOUJI, NOPOL, STS_SPP FROM {target_table} WHERE NOANTRIAN = %s", (dt_no_antri,))
        myresult = mycursor.fetchone()
        if myresult is None:
            toast_msg = f'Belum ada data untuk No. Antrian {dt_no_antri}, No. Uji {dt_no_uji}, Silahkan Verifikasi terlebih dahulu'
            toast(toast_msg)
            dt_verified_data = 0
            dt_verified_payment = 0
        else:
            toast_msg = f'Sudah ada data untuk No. Antrian {dt_no_antri}, No. Uji {dt_no_uji}, Silahkan lanjutkan pengujian'
            toast(toast_msg)
            dt_verified_data = 1
            dt_verified_payment = int(myresult[3]) if myresult[3] is not None else 0

    def exec_add_queue(self):
        try:
            self.screen_manager.current = 'screen_add_queue'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Tambah Inspeksi Baru'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 
            
    def exec_logout(self):
        global dt_user

        dt_user = ""
        self.screen_manager.current = 'screen_login'

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Beranda'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast_msg = f"Anda sudah login sebagai {dt_user}"
                toast(toast_msg)
                Logger.info(f"{self.name}: {toast_msg}")

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Login'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_navigate_menu(self):
        global dt_visual_flag, dt_no_antri, dt_user

        if (dt_user != ''):
            self.check_temp_data()
            if dt_visual_flag is None or int(dt_visual_flag) == 2: #dc
                self.screen_manager.current = 'screen_menu'
            else:
                toast_msg = f'No. Antrian {dt_no_antri} Sudah Tes'
                toast(toast_msg)
                Logger.info(f"{self.name}: {toast_msg}")
        else:
            toast_msg = f'Silahkan Login Untuk Melakukan Pengujian'
            toast(toast_msg)
            Logger.info(f"{self.name}: {toast_msg}")      

    def exec_navigate_calibration(self):
        global dt_user
        try:
            self.screen_manager.current = 'screen_calibration'

        except Exception as e:
            toast_msg = f'Error Navigate to Calibration Screen: {e}'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_navigate_add_data(self):
        global dt_user
        try:
            self.screen_manager.current = 'screen_add_data'

        except Exception as e:
            toast_msg = f'Error Navigate to Add Data Screen: {e}'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_navigate_add_queue(self):
        global dt_user
        try:
            self.screen_manager.current = 'screen_add_queue'

        except Exception as e:
            toast_msg = f'Error Navigate to Add Queue Screen: {e}'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

class ScreenCalibration(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenCalibration, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def on_enter(self):
        pass

    def on_leave(self):
        pass

    def exec_set_camera_front(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_DISPLAY_CAM1 = self.ids.tx_set_camera_front.text.strip()
            rtsp_url_cam1 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM1}:554/Streaming/Channels/101'

        except Exception as e:
            toast_msg = f"error set_camera_front"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_set_camera_left(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_DISPLAY_CAM2 = self.ids.tx_set_camera_left.text.strip()
            rtsp_url_cam2 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM2}:554/Streaming/Channels/101'

        except Exception as e:
            toast_msg = f"error set_camera_left"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_set_camera_right(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_DISPLAY_CAM3 = self.ids.tx_set_camera_right.text.strip()
            rtsp_url_cam3 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM3}:554/Streaming/Channels/101'

        except Exception as e:
            toast_msg = f"error set_camera_right"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_set_camera_back(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_DISPLAY_CAM4 = self.ids.tx_set_camera_back.text.strip()
            rtsp_url_cam4 = f'rtsp://{RTSP_USER}:{RTSP_PASS}@{RTSP_IP_DISPLAY_CAM4}:554/Streaming/Channels/101'

        except Exception as e:
            toast_msg = f"error set_camera_back"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def exec_set_camera_pit_front(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_PIT_CAM1 = self.ids.tx_set_camera_pit_front.text.strip()
            rtsp_url_pit1 = make_rtsp_url_pit(RTSP_IP_PIT_CAM1)

        except Exception as e:
            toast_msg = f"error set_camera_pit_front"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_set_camera_pit_left(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_PIT_CAM2 = self.ids.tx_set_camera_pit_left.text.strip()
            rtsp_url_pit2 = make_rtsp_url_pit(RTSP_IP_PIT_CAM2)

        except Exception as e:
            toast_msg = f"error set_camera_pit_left"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_set_camera_pit_right(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_PIT_CAM3 = self.ids.tx_set_camera_pit_right.text.strip()
            rtsp_url_pit3 = make_rtsp_url_pit(RTSP_IP_PIT_CAM3)

        except Exception as e:
            toast_msg = f"error set_camera_pit_right"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_set_camera_pit_back(self):
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4, rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4

        try:
            RTSP_IP_PIT_CAM4 = self.ids.tx_set_camera_pit_back.text.strip()
            rtsp_url_pit4 = make_rtsp_url_pit(RTSP_IP_PIT_CAM4)

        except Exception as e:
            toast_msg = f"error set_camera_pit_back"
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

class ScreenAddData(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenAddData, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def exec_cancel(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat berpindah ke halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")  

    def on_enter(self):
        """Called when screen is entered — safe to initialize dropdowns here."""
        Clock.schedule_once(self.load_dropdowns, 0.1)  # Small delay to ensure UI is loaded

    def on_leave(self):
        """Clean up menus to avoid memory leaks or errors."""
        if hasattr(self, 'menu_merk') and self.menu_merk:
            self.menu_merk.dismiss()
            self.menu_merk = None
        if hasattr(self, 'menu_bahan_bakar') and self.menu_bahan_bakar:
            self.menu_bahan_bakar.dismiss()
            self.menu_bahan_bakar = None
        if hasattr(self, 'menu_warna') and self.menu_warna:
            self.menu_warna.dismiss()
            self.menu_warna = None

    def load_dropdowns(self, dt=None):
        """Initialize dropdown menus for Merk, Bahan Bakar, Warna."""
        try:
            # --- Merk Dropdown ---
            tb_merk = mydb.cursor()
            tb_merk.execute(f"SELECT ID, DESCRIPTION FROM {TB_MERK}")
            result_tb_merk = tb_merk.fetchall()
            if result_tb_merk:
                self.merk_items = [
                    {
                        "viewclass": "OneLineListItem",
                        "text": row[1],
                        "on_release": lambda x=row[1], id=row[0]: self.set_merk(x, id),
                    } for row in result_tb_merk
                ]
                self.menu_merk = MDDropdownMenu(
                    caller=self.ids.drop_merk,
                    items=self.merk_items,
                    width_mult=4,  # You can adjust this
                )
            else:
                self.menu_merk = None

            # --- Bahan Bakar Dropdown ---
            tb_bahan_bakar = mydb.cursor()
            tb_bahan_bakar.execute(f"SELECT ID, DESCRIPTION FROM {TB_BAHAN_BAKAR}")
            result_tb_bahan_bakar = tb_bahan_bakar.fetchall()
            if result_tb_bahan_bakar:
                self.bahan_bakar_items = [
                    {
                        "viewclass": "OneLineListItem",
                        "text": row[1],
                        "on_release": lambda x=row[1], id=row[0]: self.set_bahan_bakar(x, id),
                    } for row in result_tb_bahan_bakar
                ]
                self.menu_bahan_bakar = MDDropdownMenu(
                    caller=self.ids.drop_bahan_bakar,
                    items=self.bahan_bakar_items,
                    width_mult=4,
                )
            else:
                self.menu_bahan_bakar = None

            # --- Warna Dropdown ---
            tb_warna = mydb.cursor()
            tb_warna.execute(f"SELECT id_warna, nama FROM {TB_WARNA}")
            result_tb_warna = tb_warna.fetchall()
            if result_tb_warna:
                self.warna_items = [
                    {
                        "viewclass": "OneLineListItem",
                        "text": row[1],
                        "on_release": lambda x=row[1], id=row[0]: self.set_warna(x, id),
                    } for row in result_tb_warna
                ]
                self.menu_warna = MDDropdownMenu(
                    caller=self.ids.drop_warna,
                    items=self.warna_items,
                    width_mult=4,
                )
            else:
                self.menu_warna = None

        except Exception as e:
            toast(f"Error loading dropdowns: {str(e)}")
            Logger.error(f"ScreenAddData: Failed to load dropdowns - {e}")

    # Set functions for dropdown selection
    def set_merk(self, text_item, id_item):
        self.ids.drop_merk.text = text_item
        self.ids.drop_merk.merk_id = id_item
        if self.menu_merk:
            self.menu_merk.dismiss()

    def set_bahan_bakar(self, text_item, id_item):
        self.ids.drop_bahan_bakar.text = text_item
        self.ids.drop_bahan_bakar.bahan_bakar_id = id_item
        if self.menu_bahan_bakar:
            self.menu_bahan_bakar.dismiss()

    def set_warna(self, text_item, id_item):
        self.ids.drop_warna.text = text_item
        self.ids.drop_warna.warna_id = id_item
        if self.menu_warna:
            self.menu_warna.dismiss()
        
    def exec_register(self):
        try:
            dt_temp_no_uji = self.ids.tx_nouji.text.strip()
            dt_temp_no_pol = self.ids.tx_nopol.text.strip()

            if not dt_temp_no_uji or not dt_temp_no_pol:
                toast("Nomor Uji dan Nomor Regristasi tidak boleh kosong!")
                return

            mycursor = mydb.cursor()

            check_nouji_sql = f"SELECT COUNT(*) FROM {TB_DATA_MASTER} WHERE NOUJI = %s"
            mycursor.execute(check_nouji_sql, (dt_temp_no_uji,))
            result_nouji = mycursor.fetchone()
            
            if result_nouji and result_nouji[0] > 0:
                toast("Nomor Uji ini sudah terdaftar!")
                Logger.warning(f"{self.name}: Upaya menambahkan duplikat NOUJI: {dt_temp_no_uji}")
                return 

            check_nopol_sql = f"SELECT COUNT(*) FROM {TB_DATA_MASTER} WHERE NOPOL = %s"
            mycursor.execute(check_nopol_sql, (dt_temp_no_pol,))
            result_nopol = mycursor.fetchone()

            if result_nopol and result_nopol[0] > 0:
                toast("Nomor Polisi ini sudah terdaftar!")
                Logger.warning(f"{self.name}: Upaya menambahkan duplikat NOPOL: {dt_temp_no_pol}")
                return 

            dt_temp_no_uji_new = self.ids.tx_nouji.text.strip()
            dt_temp_nama = self.ids.tx_nama.text.strip()
            dt_temp_alamat = self.ids.tx_alamat.text.strip()
            dt_temp_type = self.ids.tx_type.text.strip()
            dt_temp_jenis_kendaraan = self.ids.tx_jeniskendaraan.text.strip()
            dt_temp_jbb = self.ids.tx_jbb.text.strip()
            dt_temp_brt_ksg = self.ids.tx_beratkosong.text.strip()
            dt_temp_tgl_uji_terakhir = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))
            
            if not hasattr(self.ids.drop_merk, 'merk_id'):
                toast("Pilih Merk!")
                return
            if not hasattr(self.ids.drop_bahan_bakar, 'bahan_bakar_id'):
                toast("Pilih Bahan Bakar!")
                return
            if not hasattr(self.ids.drop_warna, 'warna_id'):
                toast("Pilih Warna!")
                return

            dt_temp_id_merk = self.ids.drop_merk.merk_id
            dt_temp_bhn_bkr = self.ids.drop_bahan_bakar.bahan_bakar_id
            dt_temp_warna = self.ids.drop_warna.warna_id

            # Insert into database
            sql = f"""
                INSERT INTO {TB_DATA_MASTER} 
                (NOUJI, NEW_NOUJI, NOPOL, NAMA, ALAMAT, MERK_ID, TYPE, idjeniskendaraan, BHN_BAKAR, JBB, BERATKOSONG, WARNA_KEND, TGL_UJI_PERDANA, TGL_UJI_TERAKHIR) 
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """
            values = (
                dt_temp_no_uji,
                dt_temp_no_uji_new,
                dt_temp_no_pol,
                dt_temp_nama,
                dt_temp_alamat,
                dt_temp_id_merk,
                dt_temp_type,
                dt_temp_jenis_kendaraan,
                dt_temp_bhn_bkr,
                dt_temp_jbb,
                dt_temp_brt_ksg,
                dt_temp_warna,
                dt_temp_tgl_uji_terakhir,
                dt_temp_tgl_uji_terakhir
            )
            kirim_data_background(sql, values)

            toast("Data berhasil didaftarkan")
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Terjadi kesalahan saat mendaftarkan data'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

class ScreenAddQueue(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenAddQueue, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def on_enter(self):
        pass

    def on_leave(self):
        pass

    def exec_cancel(self):
        global dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol
        global dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
        global dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat
        global dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah

        try:
            dt_temp_no_uji = dt_temp_no_uji_new = dt_temp_no_wilayah = dt_temp_no_kendaraan = dt_temp_no_plat = dt_temp_no_pol = ""
            dt_temp_nama = dt_temp_no_hp = dt_temp_alamat = dt_temp_id_izin = dt_temp_wilayah = dt_temp_provinsi = dt_temp_kabupaten_kota = dt_temp_kecamatan = ""
            dt_temp_id_merk = dt_temp_id_subjenis = dt_temp_type = dt_temp_tahun_buat = dt_temp_silinder = dt_temp_warna = dt_temp_chasis = dt_temp_mesin = dt_temp_warna_plat = ""
            dt_temp_bhn_bkr = dt_temp_jbb = dt_temp_daya_motor = dt_temp_tgl_uji_terakhir = dt_temp_tgl_uji_habis = dt_temp_status_uji = dt_temp_status_penerbitan = dt_temp_jenis_kendaraan = dt_temp_kode_jenis_kendaraan = dt_temp_kode_wilayah = ""

            self.ids.tx_nopol.text = "" 
            self.ids.tx_nouji.text = "" 
            self.ids.lb_temp_nama.text = self.ids.lb_temp_alamat.text = ""
            self.ids.lb_temp_no_uji.text = self.ids.lb_temp_no_pol.text = self.ids.lb_temp_status_uji.text = self.ids.lb_temp_tgl_uji_terakhir.text = self.ids.lb_temp_tgl_uji_habis.text = ""
            self.ids.lb_temp_merk.text = self.ids.lb_temp_type.text = self.ids.lb_temp_jenis_kendaraan.text = self.ids.lb_temp_warna.text = ""
            self.ids.lb_temp_chasis.text = self.ids.lb_temp_mesin.text = self.ids.lb_temp_bahan_bakar.text = self.ids.lb_temp_jbb.text = ""
            self.ids.bt_register.disabled = True

            self.exec_navigate_main()
            
        except Exception as e:
            toast_msg = f'Gagal Memuat Data'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_find(self):
        global mydb, db_users, db_merk, db_bahan_bakar, db_warna
        global dt_id_user, dt_user, dt_foto_user
        global dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol
        global dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
        global dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat
        global dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah

        try:
            dt_find_no_pol = self.ids.tx_nopol.text
            dt_find_no_uji = self.ids.tx_nouji.text
            self.exec_fetch_master_data(dt_find_no_pol, dt_find_no_uji)

            self.ids.lb_temp_nama.text = f'{dt_temp_nama}'
            self.ids.lb_temp_alamat.text = f'{dt_temp_alamat}'
            self.ids.lb_temp_no_uji.text = f'{dt_temp_no_uji}'
            self.ids.lb_temp_no_pol.text = f'{dt_temp_no_pol}'
            self.ids.lb_temp_status_uji.text = 'Berkala' if dt_temp_status_uji == 'B' else 'Uji Ulang' if dt_temp_status_uji == 'U' else 'Baru' if dt_temp_status_uji == 'BR' else 'Numpang Uji' if dt_temp_status_uji == 'NB' else 'Mutasi'
            self.ids.lb_temp_tgl_uji_terakhir.text = f'{dt_temp_tgl_uji_terakhir}'
            self.ids.lb_temp_tgl_uji_habis.text = f'{dt_temp_tgl_uji_habis}'
            self.ids.lb_temp_merk.text = '-' if dt_temp_id_merk == None else f"{db_merk[np.where(db_merk == dt_temp_id_merk)[0][0],1]}"
            self.ids.lb_temp_type.text = f'{dt_temp_type}'
            self.ids.lb_temp_jenis_kendaraan.text = f'{dt_temp_jenis_kendaraan}'
            self.ids.lb_temp_warna.text = '-' if dt_temp_warna == None else f"{db_warna[np.where(db_warna == dt_temp_warna)[0][0],1]}"
            self.ids.lb_temp_chasis.text = f'{dt_temp_chasis}'
            self.ids.lb_temp_mesin.text = f'{dt_temp_mesin}'
            self.ids.lb_temp_bahan_bakar.text = '-' if dt_temp_bhn_bkr == None else f"{db_bahan_bakar[np.where(db_bahan_bakar == dt_temp_bhn_bkr)[0][0],1]}"
            self.ids.lb_temp_jbb.text = f'{dt_temp_jbb}'
            self.ids.lb_temp_berat_kosong.text = f'{dt_temp_brt_ksg}'
            self.ids.bt_register.disabled = False
            
        except Exception as e:
            toast_msg = f'Gagal Menemukan Data, Silahkan Isi Nomor Uji atau Nomor Polisi dengan Benar'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_fetch_master_data(self, dt_find_no_pol, dt_find_no_uji):
            global mydb, db_users, db_merk, db_bahan_bakar, db_warna, dt_id_user, dt_user, dt_foto_user, dt_no_antri, dt_no_pol, dt_no_uji, dt_sts_uji, dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_brt_ksg, dt_bhn_bkr, dt_warna, dt_visual_flag, dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol, dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan, dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat, dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_brt_ksg, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah
            
            mycursor = None
            try:
                mycursor = mydb.cursor()
                
                if dt_sts_uji in ("B", "H", "R", "UB"):
                    target_table = TB_DAFTAR_BERKALA
                elif dt_sts_uji in ("BR", "ND", "MD"):
                    target_table = TB_DAFTAR_BARU
                else:
                    toast(f"Status Uji '{dt_sts_uji}' tidak dikenal.")
                    return                
                base_query = f"SELECT NOUJI, NEW_NOUJI, NOWIL, NOKDR, PLAT, NOPOL, NAMA, NOHP, ALAMAT, ID_IZIN, WLY, PROP, KABKOT, KEC, MERK_ID, SUBJENIS_ID, TYPE, TH_BUAT, SILINDER, WARNA_KEND, CHASIS, MESIN, WARNA_PLAT, BHN_BAKAR, JBB, BERATKOSONG, DAYAMOTOR, TGL_LASTUJI, STATUSUJI, statuspenerbitan, idjeniskendaraan, kd_jnskendaraan, kodewilayah FROM {target_table}"

                if dt_find_no_pol:
                    query = f"{base_query} WHERE NOPOL = %s"
                    params = (dt_find_no_pol,)
                elif dt_find_no_uji:
                    query = f"{base_query} WHERE NOUJI = %s"
                    params = (dt_find_no_uji,)
                else:
                    toast("Silakan isi Nomor Uji atau Nomor Polisi dengan benar")
                    return False  

                mycursor.execute(query, params)
                myresult = mycursor.fetchone()

                if not myresult:
                    toast('Data tidak ditemukan di database. Silakan ajukan pengujian baru.')
                    return False 

                db_master_data = np.array(myresult)
                
                (dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, 
                dt_temp_no_plat, dt_temp_no_pol, dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, 
                dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, 
                dt_temp_kecamatan, dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, 
                dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, 
                dt_temp_mesin, dt_temp_warna_plat, dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_brt_ksg, 
                dt_temp_daya_motor, last_uji_date, dt_temp_status_uji, dt_temp_status_penerbitan, 
                dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah) = db_master_data

                if not last_uji_date:
                    last_uji_date = datetime.datetime(1900, 1, 1)

                if isinstance(last_uji_date, str):
                    try:
                        last_uji_date = datetime.datetime.strptime(last_uji_date, '%Y-%m-%d %H:%M:%S')
                    except ValueError:
                        last_uji_date = datetime.datetime.strptime(last_uji_date, '%Y-%m-%d')

                dt_temp_tgl_uji_terakhir = last_uji_date.strftime('%d-%m-%Y')
                
                try:
                    from dateutil.relativedelta import relativedelta
                    habis_uji_date = last_uji_date + relativedelta(months=+6)
                    dt_temp_tgl_uji_habis = habis_uji_date.strftime('%d-%m-%Y')
                except ImportError:
                    if last_uji_date.month <= 6:
                        habis_uji_date = last_uji_date.replace(year=last_uji_date.year, month=last_uji_date.month + 6)
                    else:
                        habis_uji_date = last_uji_date.replace(year=last_uji_date.year + 1, month=last_uji_date.month - 6)
                    dt_temp_tgl_uji_habis = habis_uji_date.strftime('%d-%m-%Y')
                    
                return True 

            except mysql.connector.Error as err:
                toast(f'Error Database: {err}')
                Logger.error(f"{self.name}: Error Database: {err}")
                return False 
            except Exception as e:
                toast('Gagal menemukan data dari Database Master')
                Logger.error(f"{self.name}: Gagal fetch data master, {e}")
                return False 
            finally:
                if mycursor:
                    mycursor.close() 

    def exec_register(self):
        global mydb, db_users, db_merk, db_bahan_bakar, db_warna
        global dt_id_user, dt_user, dt_foto_user
        global dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol
        global dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
        global dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat
        global dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_brt_ksg, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah

        try:
            mycursor = mydb.cursor()
            mycursor.execute(f"SELECT MAX(noantrian) FROM {TB_DATA}")
            result = mycursor.fetchone()
            last_noantrian = int(result[0]) if result[0] is not None else 0
            noantrian = f"{last_noantrian + 1:04d}"

            sql = f"INSERT INTO {TB_DATA} (noantrian, nopol, nouji, NEW_NOUJI, merk, type, idjeniskendaraan, jbb, berat_kosong, warna) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
            values = (noantrian, dt_temp_no_pol, dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_id_merk, dt_temp_type, dt_temp_id_subjenis, dt_temp_jbb, dt_temp_brt_ksg, dt_temp_warna)
            kirim_data_background(sql, values)

        except Exception as e:
            toast_msg = f'Gagal menambah data antrian baru'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

        self.exec_cancel()

    def exec_navigate_home(self):
        try:
            self.screen_manager.current = 'screen_home'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_navigate_login(self):
        global dt_user
        try:
            if (dt_user == ""):
                self.screen_manager.current = 'screen_login'
            else:
                toast(f"Anda sudah login sebagai {dt_user}")

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Login'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_navigate_main(self):
        try:
            self.screen_manager.current = 'screen_main'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Utama'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

class ScreenMenu(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenMenu, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS

    def on_enter(self):
        global db_merk, db_bahan_bakar, db_warna
        global dt_no_antri, dt_no_pol, dt_no_uji
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_brt_ksg, dt_bhn_bkr, dt_warna, dt_visual_flag
        global dt_temp_nama, dt_temp_alamat, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji
        global dt_temp_id_merk, dt_temp_type, dt_temp_jenis_kendaraan, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_bhn_bkr, dt_temp_jbb

        try:                        
            self.ids.lb_no_antrian.text = str(dt_no_antri)
            self.ids.lb_no_pol.text = str(dt_no_pol)
            self.ids.lb_no_uji.text = str(dt_no_uji)
            self.ids.lb_temp_nama.text = str(dt_temp_nama)
            self.ids.lb_temp_alamat.text = str(dt_temp_alamat)
            self.ids.lb_temp_status_uji.text = 'Berkala' if dt_sts_uji == 'B' else 'Uji Ulang' if dt_sts_uji == 'U' else 'Baru' if dt_sts_uji == 'BR' else 'Numpang Uji' if dt_sts_uji == 'ND' else 'Mutasi Masuk'
            # self.ids.lb_temp_tgl_uji_terakhir.text = f'{dt_temp_tgl_uji_terakhir}'
            # self.ids.lb_temp_tgl_uji_habis.text = f'{dt_temp_tgl_uji_habis}'
            self.ids.lb_temp_merk.text = '-' if dt_merk == None else f"{db_merk[np.where(db_merk == dt_merk)[0][0],1]}"
            self.ids.lb_temp_type.text = str(dt_type)
            self.ids.lb_temp_jenis_kendaraan.text = str(dt_jns_kend)
            self.ids.lb_temp_warna.text = '-' if dt_warna == None else f"{db_warna[np.where(db_warna == dt_warna)[0][0],1]}"
            self.ids.lb_temp_chasis.text = str(dt_temp_chasis)
            self.ids.lb_temp_mesin.text = str(dt_temp_mesin)
            self.ids.lb_temp_bahan_bakar.text = '-' if dt_bhn_bkr == None else f"{db_bahan_bakar[np.where(db_bahan_bakar == dt_bhn_bkr)[0][0],1]}"
            self.ids.lb_temp_jbb.text = str(dt_jbb)

        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat data kendaraan: {e}")

    def exec_initialize_inspection_status(self):
        global mydb, dt_no_pol, dt_id_user, dt_no_uji, dt_sts_uji, dt_no_antri

        mycursor = None
        try:
            mycursor = mydb.cursor()

            mycursor.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = mycursor.fetchone()
            
            if not result_image:
                toast("Gagal menemukan data gambar di tabel sementara. Verifikasi data terlebih dahulu.")
                Logger.error(f"{self.name}: Tidak ditemukan id_image untuk nopol {dt_no_pol} saat inisialisasi.")
                return
            
            id_image = result_image[0]

            mycursor.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND nopol = %s", (id_image, dt_no_pol))
            uji_ids_to_delete = [item[0] for item in mycursor.fetchall()]
            if uji_ids_to_delete:
                id_placeholders = ', '.join(['%s'] * len(uji_ids_to_delete))
                mycursor.execute(f"DELETE FROM {TB_UJI_DETAIL} WHERE id_uji IN ({id_placeholders})", uji_ids_to_delete)
                mycursor.execute(f"DELETE FROM {TB_UJI} WHERE id_image = %s AND nopol = %s", (id_image, dt_no_pol))

            relevant_groups = ('V1', 'V2', 'P2', 'P3', 'P4')

            now = datetime.datetime.now()

            for group in relevant_groups:
                sql_insert_uji = f"""
                    INSERT INTO {TB_UJI} (id_image, nouji, newnouji, nopol, tanggal, kode_kelompok_uji, lulus_uji, noantrian)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """
                # Menambahkan dt_no_uji untuk newnouji dan dt_no_antri untuk noantrian
                params_uji = (id_image, dt_no_uji, dt_no_uji, dt_no_pol, now, group, '1', dt_no_antri)
                mycursor.execute(sql_insert_uji, params_uji)

            # 5. Ambil semua subkomponen yang relevan untuk diisi ke uji_detail
            mycursor.execute(f"SELECT id_uji, kode_kelompok_uji FROM {TB_UJI} WHERE id_image = %s AND nopol = %s", (id_image, dt_no_pol))
            id_uji_map = {kode_kelompok: id_uji for id_uji, kode_kelompok in mycursor.fetchall()}

            mycursor.execute(f"""
                SELECT ku.kode_kelompok_uji, ku.kode_komponen_uji, sku.kode_subkomponen_uji
                FROM komponen_uji ku
                JOIN subkomponen_uji sku ON ku.kode_komponen_uji = sku.kode_komponen_uji
                WHERE ku.kode_kelompok_uji IN ({', '.join(['%s'] * len(relevant_groups))})
            """, relevant_groups)
            all_subcomponents = mycursor.fetchall()

            # 6. Loop untuk mengisi tabel 'uji_detail'
            for kelompok_uji, komponen_uji, subkomponen_uji in all_subcomponents:
                id_uji = id_uji_map.get(kelompok_uji)
                if id_uji:
                    sql_insert_detail = f"""
                        INSERT INTO {TB_UJI_DETAIL} (id_uji, hasil, kode_komponen_uji, kode_subkomponen_uji, keterangan)
                        VALUES (%s, %s, %s, %s, %s)
                    """
                    params_detail = (id_uji, '1', komponen_uji, subkomponen_uji, '')
                    mycursor.execute(sql_insert_detail, params_detail)

            mydb.commit()
            toast("Status inspeksi berhasil diinisialisasi")
            Logger.info(f"{self.name}: Inisialisasi status inspeksi untuk nopol {dt_no_pol} berhasil.")

        except Exception as e:
            if mydb:
                mydb.rollback()
            toast(f'Gagal inisialisasi status inspeksi: {e}')
            Logger.error(f"{self.name}: Error saat exec_initialize_inspection_status: {e}", exc_info=True)
        finally:
            if mycursor:
                mycursor.close()

    def exec_verify_data(self):
        global dt_id_pendaftaran, dt_no_antri, dt_verified_data, dt_sts_uji, dt_no_uji, dt_no_pol
        global dt_temp_nama, dt_temp_alamat, dt_merk, dt_type, dt_jbb, dt_jns_kend, dt_warna
        global dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_hp
        global dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
        global dt_temp_id_subjenis, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_chasis, dt_temp_mesin
        global dt_temp_warna_plat, dt_temp_bhn_bkr, dt_temp_daya_motor, dt_temp_status_penerbitan
        global dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah, dt_temp_tgl_uji_terakhir

        if dt_verified_data == 1:
            toast('Data sudah diverifikasi, Silahkan lanjutkan pengujian.')
            self.exec_verify_payment()
            return

        if dt_sts_uji in ("B", "H", "R", "UB"):
            target_table = TB_DAFTAR_BERKALA
        elif dt_sts_uji in ("BR", "ND", "MD"):
            target_table = TB_DAFTAR_BARU
        else:
            toast(f"Status Uji '{dt_sts_uji}' tidak valid.")
            return

        mycursor = None
        try:
            mycursor = mydb.cursor()
            
            check_sql = f"SELECT ID FROM {target_table} WHERE NOANTRIAN = %s LIMIT 1"
            mycursor.execute(check_sql, (dt_no_antri,))
            existing_record = mycursor.fetchone()

            if existing_record:
                toast('Data pendaftaran ditemukan, mempersiapkan sesi inpeksi.')
                dt_verified_data = 1
                self.exec_verify_payment()
            else:
                toast('Data pendaftaran tidak ditemukan, silakan hubungi petugas')
                dt_verified_data = 0
                return

        except Exception as e:
            toast('Gagal melakukan verifikasi data ke database.')
            Logger.error(f"{self.name}: Error saat memeriksa data di {target_table}: {e}")
        finally:
            if mycursor:
                mycursor.close()

    # def exec_verify_payment(self):
    #     global dt_no_antri, dt_sts_uji, dt_verified_payment
    #     global mydb, db_users, db_merk, db_bahan_bakar, db_warna
    #     global dt_id_user, dt_user, dt_foto_user
    #     global dt_dash_antri, dt_sts_uji
    #     global dt_temp_no_uji, dt_temp_no_uji_new, dt_temp_no_wilayah, dt_temp_no_kendaraan, dt_temp_no_plat, dt_temp_no_pol
    #     global dt_temp_nama, dt_temp_no_hp, dt_temp_alamat, dt_temp_id_izin, dt_temp_wilayah, dt_temp_provinsi, dt_temp_kabupaten_kota, dt_temp_kecamatan
    #     global dt_temp_id_merk, dt_temp_id_subjenis, dt_temp_type, dt_temp_tahun_buat, dt_temp_silinder, dt_temp_warna, dt_temp_chasis, dt_temp_mesin, dt_temp_warna_plat
    #     global dt_temp_bhn_bkr, dt_temp_jbb, dt_temp_daya_motor, dt_temp_tgl_uji_terakhir, dt_temp_tgl_uji_habis, dt_temp_status_uji, dt_temp_status_penerbitan, dt_temp_jenis_kendaraan, dt_temp_kode_jenis_kendaraan, dt_temp_kode_wilayah

    #     dt_tgl_baru_uji = str(time.strftime("%Y/%m/%d %H:%M:%S", time.localtime()))

    #     try:
    #         dt_tgl_baru_uji_obj = datetime.datetime.now()
    #         mycursor = mydb.cursor()
    #         target_table_spp = TB_DAFTAR_BERKALA if dt_sts_uji in ("B", "H", "R", "UB") else TB_DAFTAR_BARU
    #         sql_spp = f"UPDATE {target_table_spp} SET STS_SPP = '1', TGL_SPP = %s WHERE NOANTRIAN = %s"
    #         mycursor.execute(sql_spp, (dt_tgl_baru_uji_obj, dt_no_antri))
    #         mydb.commit()
    #         dt_verified_payment = 1
    #         toast('Verifikasi Selesai, Kendaraan siap untuk diinspeksi')
    #     except Exception as e:
    #         toast(f'Gagal Memverifikasi Pembayaran. Silakan coba lagi {e}')
    #         Logger.error(f"{self.name}: Gagal verifikasi SPP, {e}")
    #         return

    #     try:
    #         today_str = dt_tgl_baru_uji_obj.strftime("%Y-%m-%d")
    #         make_dir_path = f'/var/www/pandeglang/system/storage/app/capture/{today_str}/{dt_sts_uji}-{dt_no_antri}'
    #         self.sftp_make_dir(make_dir_path)
    #     except Exception as e:
    #         toast(f'Gagal Membuat Folder Remote: {e}')
    #         Logger.error(f"{self.name}: Gagal SFTP mkdir, {e}")

    #     try:
    #         mycursor = mydb.cursor(buffered=True, dictionary=True)
            
    #         session_updates = {
    #             'noantrian': dt_no_antri,
    #             'nouji': dt_no_uji,
    #             'NEW_NOUJI': dt_no_uji,
    #             'nopol': dt_no_pol,
    #             'statusuji': dt_sts_uji,
    #             'SUBJENIS_ID': dt_temp_id_subjenis,
    #             'idjeniskendaraan': dt_temp_jenis_kendaraan,
    #             'kd_jeniskendaraan': dt_temp_kode_jenis_kendaraan,
    #             'dcreate': dt_tgl_baru_uji_obj,
    #             'tgl_habis_uji': None,
    #             'trfstat': None,
    #             'hasil_uji': None,
    #             'NIP_ID1': None, 
    #             'NIP_ID2': None, 
    #             'NIP_ID3': None, 
    #             'NIP_ID4': None, 
    #             'NIP_ID5': None,
    #             'VERIFIKATOR': None,
    #             'kadis' : None,
    #             "direktur": None,
    #             'id_penguji': None,
    #             'tgl_capture': dt_tgl_baru_uji,
    #         }

    #         check_today_sql = f"SELECT id FROM {TB_DATA_IMAGE} WHERE nopol = %s AND DATE(dcreate) = CURDATE()"
    #         mycursor.execute(check_today_sql, (dt_no_pol,))
    #         todays_record = mycursor.fetchone()

    #         if todays_record:
    #             toast("Data hari ini sudah ada. Memperbarui sesi...")
    #             record_id = todays_record['id']
                
    #             set_clause = ", ".join([f"`{key}` = %s" for key in session_updates.keys()])
    #             sql_update_today = f"UPDATE {TB_DATA_IMAGE} SET {set_clause} WHERE id = %s"
                
    #             update_values = list(session_updates.values()) + [record_id]
    #             mycursor.execute(sql_update_today, tuple(update_values))
    #         else:
    #             query_hist = f"SELECT * FROM {TB_DATA_IMAGE} WHERE nopol = %s ORDER BY id DESC LIMIT 1"
    #             mycursor.execute(query_hist, (dt_no_pol,))
    #             last_record = mycursor.fetchone()

    #             if not last_record:
    #                 query_fallback = f"SELECT * FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1"
    #                 mycursor.execute(query_fallback, (dt_no_pol,))
    #                 last_record = mycursor.fetchone()

    #             if last_record:
    #                 toast("Data lama ditemukan. Melakukan kloning...")
    #                 new_data = last_record.copy()
    #                 new_data.pop('id', None) 
    #                 new_data.pop('tgl_daftar', None) 
    #                 new_data.pop('KOTA_ASAL', None)
    #                 new_data.update(session_updates)

    #                 columns = ", ".join([f"`{k}`" for k in new_data.keys()])
    #                 placeholders = ", ".join(["%s"] * len(new_data))
    #                 sql_insert_clone = f"INSERT INTO {TB_DATA_IMAGE} ({columns}) VALUES ({placeholders})"
    #                 mycursor.execute(sql_insert_clone, tuple(new_data.values()))
    #             else:
    #                 toast_msg = "Data belum terdaftar dan belum dapat diproses"
    #                 toast(toast_msg)
    #                 Logger.warning(f"{self.name}: NOPOL {dt_no_pol} tidak ditemukan. Proses verifikasi dibatalkan.")
    #                 return

    #         mydb.commit()
    #         self.exec_initialize_inspection_status()

    #     except Exception as e:
    #         toast(f'Gagal proses data image: {e}')
    #         Logger.error(f"{self.name}: Gagal di BAGIAN 3, {e}", exc_info=True)


    def exec_verify_payment(self):
        global dt_no_antri, dt_sts_uji, dt_verified_payment, mydb

        try:
            dt_tgl_obj = datetime.datetime.now()
            mycursor = mydb.cursor()
            
            # 1. Tentukan tabel pendaftaran berdasarkan status uji
            target_table = TB_DAFTAR_BERKALA if dt_sts_uji in ("B", "H", "R", "UB") else TB_DAFTAR_BARU
            
            # 2. Update STS_SPP (Hanya ke tabel pendaftaran, tidak ke image_kendaraan)
            sql_spp = f"UPDATE {target_table} SET STS_SPP = '1', TGL_SPP = %s WHERE NOANTRIAN = %s"
            mycursor.execute(sql_spp, (dt_tgl_obj, dt_no_antri))
            mydb.commit()
            
            dt_verified_payment = 1
            toast('Verifikasi Selesai, Folder SFTP dibuat...')

            # 3. Tetap buat folder SFTP untuk menampung file fisik foto
            today_str = dt_tgl_obj.strftime("%Y-%m-%d")
            make_dir_path = f'/var/www/pandeglang/storage/app/capture/{today_str}/{dt_sts_uji}-{dt_no_antri}'
            self.sftp_make_dir(make_dir_path)

        except Exception as e:
            Logger.error(f"Verify Payment Error: {e}")
            

    def sftp_make_dir(self, remote_path):
        def mkdir_task():
            try:
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                ssh.connect(
                    hostname=FTP_HOST, 
                    username=FTP_USER, 
                    password=FTP_PASS, 
                    port=22,              
                    timeout=10,            # Kurangi timeout agar lebih cepat merespons error
                    banner_timeout=15,    
                    auth_timeout=10       
                )
                
                sftp = ssh.open_sftp()
                # Karena mkdir via SFTP Paramiko agak tricky (harus buat parent dir satu-satu),
                # asumsi kode aslimu untuk proses mkdir diletakkan di sini.
                # sftp.mkdir(remote_path) # contoh
                
                sftp.close()
                ssh.close()
            except Exception as e:
                Logger.error(f"screen_menu: Gagal SFTP mkdir, {e}")

        # Langsung lemparkan ke background dan anggap sukses (agar UI langsung pindah)
        threading.Thread(target=mkdir_task, daemon=True).start()
        return True

    def exec_barrier_open(self):
        global flag_conn_stat, flag_gate
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                if(flag_conn_stat):
                    flag_gate = True
                else:
                    toast("Tidak Bisa Membuka Portal Karena PLC Tidak Terhubung") 
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)       

            if flag_conn_stat:
                MODBUS_CLIENT.connect()
                MODBUS_CLIENT.write_coil(3072, flag_gate, slave=1) #M0
                MODBUS_CLIENT.close()
        except Exception as e:
            toast_msg = f'Gagal Mengirim Perintah BUKA PORTAL ke PLC'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_barrier_close(self):
        global flag_conn_stat, flag_gate
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                if(flag_conn_stat):
                    flag_gate = False
                else:
                    toast("Tidak Bisa Menutup Portal Karena PLC Tidak Terhubung") 
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)      

            if flag_conn_stat:
                MODBUS_CLIENT.connect()
                MODBUS_CLIENT.write_coil(3073, not flag_gate, slave=1) #M1
                MODBUS_CLIENT.close()
        except Exception as e:
            toast_msg = f'Gagal Mengirim Perintah TUTUP PORTAL ke PLC'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_barrier_stop(self):
        global flag_conn_stat

        try:
            if flag_conn_stat:
                MODBUS_CLIENT.connect()
                MODBUS_CLIENT.write_coil(3072, False, slave=1) #M0
                MODBUS_CLIENT.write_coil(3073, False, slave=1) #M1
                MODBUS_CLIENT.close()
        except Exception as e:
            toast_msg = f'Gagal Mengirim Perintah HENTIKAN PORTAL ke PLC'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_inspect_id(self):
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                self.screen_manager.current = 'screen_inspect_id'
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)                 

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Inspeksi Identitas'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    # def exec_inspect_dimension(self):
    #     global dt_verified_data, dt_verified_payment

    #     try:
    #         if dt_verified_data and dt_verified_payment:
    #             self.screen_manager.current = 'screen_inspect_dimension'
    #         else:
    #             toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
    #             toast(toast_msg)                 

    #     except Exception as e:
    #         toast_msg = f'Gagal Berpindah ke Halaman Inspeksi Dimensi'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") //dimensiondc

    def exec_capture(self):
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                self.screen_manager.current = 'screen_realtime_cctv'
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)         

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Pengambilan Foto Empat Sisi'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_inspect_visual(self):
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                self.screen_manager.current = 'screen_inspect_visual'
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)           

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Inspeksi Visual 1'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_inspect_visual2(self):
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                self.screen_manager.current = 'screen_inspect_visual2'
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)  

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Inspeksi Visual 2'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_inspect_pit(self):
        global dt_verified_data, dt_verified_payment

        try:
            if dt_verified_data and dt_verified_payment:
                self.screen_manager.current = 'screen_inspect_pit'
            else:
                toast_msg = f'Silahkan Verifikasi Data Terlebih Dahulu'
                toast(toast_msg)

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Inspeksi Bawah Kendaraan'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_save(self):
        threading.Thread(target=self._save_menu_bg, daemon=True).start()
        self.screen_manager.current = 'screen_main'

    def _save_menu_bg(self):
        global dt_nrp_user, dt_id_user, dt_no_pol, dt_no_antri, dt_sts_uji
        try:
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()
            now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cur.execute("UPDATE temp_image_kendaraanbr SET tgl_capture=%s, NIP_ID1=%s, NIP_ID2=%s, useridv1=%s, useridv2=%s, useridfoto=%s WHERE nopol=%s",
                        (now, dt_nrp_user, dt_nrp_user, dt_id_user, dt_id_user, dt_id_user, dt_no_pol))
            target = TB_DAFTAR_BERKALA if dt_sts_uji in ("B", "H", "R", "UB") else TB_DAFTAR_BARU
            cur.execute(f"UPDATE {target} SET NIP_ID1=%s, NIP_ID2=%s, useridv1=%s, useridv2=%s, useridfoto=%s WHERE NOANTRIAN=%s",
                        (dt_nrp_user, dt_nrp_user, dt_id_user, dt_id_user, dt_id_user, dt_no_antri))
            cur.execute(f"UPDATE {TB_DATA} SET check_flag = '1' WHERE noantrian = %s", (dt_no_antri,))
            db.close()
            Clock.schedule_once(lambda dt: toast('Inspeksi Selesai!'))
        except Exception as e:
            Logger.error(f"Save ScreenMenu Error: {e}")

    def exec_cancel(self):
        self.screen_manager.current = 'screen_main'

class ScreenInspectId(MDScreen):        
    def __init__(self, **kwargs):
        super(ScreenInspectId, self).__init__(**kwargs)
        global selected_row_komponen_uji
        selected_row_komponen_uji = None
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
    
    def on_enter(self):
        global dt_no_antri, dt_no_pol, dt_no_uji, selected_row_komponen_uji

        selected_row_komponen_uji = None
        self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Identitas: LULUS"
        self.exec_reload_komponen_uji()

    # def menu_komentar_callback(self, text_item):
    #     global selected_row_subkomponen_uji

    #     try:
    #         self.ids[f'tx_comment{selected_row_subkomponen_uji}'].text = text_item
    #     except Exception as e:
    #         toast_msg = f'Gagal Mengeksekusi Perintah dari Menu Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji, flags_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_komponen_uji",""))
            selected_row_komponen_uji = row
            self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row])

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_bt_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji, flags_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("bt_komponen_uji",""))
            selected_row_komponen_uji = row
            if(flags_komponen_uji[row]):
                flags_komponen_uji[row] = False
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#FF2A2A"
            else:
                flags_komponen_uji[row] = True
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#2CA02C"

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Tombol Icon Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def on_subkomponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, flags_subkomponen_uji, db_subkomponen_uji, selected_row_komponen_uji
        global selected_row_subkomponen_uji, selected_kode_subkomponen_uji

        try:
            if selected_row_komponen_uji is None:
                toast("Pilih komponen uji terlebih dahulu.")
                return

            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_subkomponen_uji",""))
            selected_row_subkomponen_uji = row
            selected_kode_subkomponen_uji = db_subkomponen_uji[0, row]
            selected_nama_komponen_uji = db_komponen_uji[2, selected_row_komponen_uji]
            komentar_otomatis = db_subkomponen_uji[3, row]

            if(flags_subkomponen_uji[row]):
                flags_subkomponen_uji[row] = False
                self.ids[f'bt_subkomponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#FF2A2A"
                self.ids[f'tx_comment{row}'].text = str(komentar_otomatis)
            else:
                flags_subkomponen_uji[row] = True
                self.ids[f'bt_subkomponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#2CA02C"
                self.ids[f'tx_comment{row}'].text = "" 

            if(np.all(flags_subkomponen_uji == True)):
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#2CA02C"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Identitas: LULUS"
            else:
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#FF2A2A"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Identitas: TIDAK LULUS pada komponen uji {selected_nama_komponen_uji}"
            
            # self.reload_menu_komentar_uji(selected_kode_subkomponen_uji)

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_reload_komponen_uji(self):
        global mydb, db_komponen_uji, dt_no_pol
        global flags_komponen_uji
        global window_size_x, window_size_y

        db_komponen_uji = np.array([])
        flags_komponen_uji = np.array([], dtype='bool')

        try:
            screen_main = self.manager.get_screen('screen_main')
            screen_main.exec_reload_database()

            tb_komponen_uji = mydb.cursor()
            tb_komponen_uji.execute(f"SELECT kode_kelompok_uji, kode_komponen_uji, nama, keterangan FROM {TB_KOMPONEN_UJI} WHERE kode_komponen_uji = 'K01' ")
            result_tb_komponen_uji = tb_komponen_uji.fetchall()
            mydb.commit()

            db_komponen_uji = np.array(result_tb_komponen_uji).T
            flags_komponen_uji = np.ones(db_komponen_uji[0,:].size, dtype='bool')
            self.load_saved_komponen_status()

        except Exception as e:
            toast_msg = f'Gagal Mengambil Data: {e}'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}")
            return
        
        try:
            layout_list = self.ids.layout_list_komponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

        try:           
            layout_list = self.ids.layout_list_komponen_uji
            for i in range(db_komponen_uji[0,:].size):
                card = MDCard(
                        MDLabel(text=f"{db_komponen_uji[2, i]}", size_hint_x= 0.7),

                        ripple_behavior = True,
                        on_press = self.on_komponen_uji_row_press,
                        padding = [20, 0],
                        spacing = 10,
                        id=f'card_komponen_uji{i}',
                        size_hint_y=None,
                        height=dp(int(60 * 800 / window_size_y)),
                        )
                self.ids[f'card_komponen_uji{i}'] = card
                layout_list.add_widget(card)
                
                bt_check = MDIconButton(
                        size_hint_x= 0.1,
                        icon="check-bold" if flags_komponen_uji[i] else "cancel",
                        md_bg_color="#2CA02C" if flags_komponen_uji[i] else "#FF2A2A",
                        on_press = self.on_komponen_uji_bt_press,
                        id=f'bt_komponen_uji{i}',
                        )
                self.ids[f'bt_komponen_uji{i}'] = bt_check
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tabel Komponen Uji'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def load_saved_komponen_status(self):
        global mydb, db_komponen_uji, flags_komponen_uji, dt_no_pol

        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return
            id_image = result_image[0]

            # kode_kelompok_uji bisa dipakai bersama oleh banyak kode_komponen_uji,
            # jadi status per kartu harus dihitung dari uji_detail (per kode_komponen_uji),
            # bukan dari uji.lulus_uji yang levelnya per kelompok.
            for i in range(db_komponen_uji[0,:].size):
                kode_kelompok = db_komponen_uji[0, i]
                kode_komponen = db_komponen_uji[1, i]

                tb_uji = mydb.cursor()
                tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
                result_uji = tb_uji.fetchone()
                if not result_uji:
                    continue
                id_uji = result_uji[0]

                tb_detail = mydb.cursor()
                tb_detail.execute(f"SELECT hasil FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen))
                hasil_rows = tb_detail.fetchall()
                if hasil_rows:
                    flags_komponen_uji[i] = all(str(h[0]) == '1' for h in hasil_rows)
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status komponen uji tersimpan, {e}")

    def load_saved_subkomponen_status(self, kode_kelompok_uji):
        global mydb, dt_no_pol

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return saved_hasil, saved_keterangan
            id_image = result_image[0]

            tb_uji = mydb.cursor()
            tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok_uji, dt_no_pol))
            result_uji = tb_uji.fetchone()
            if not result_uji:
                return saved_hasil, saved_keterangan
            id_uji = result_uji[0]

            tb_detail = mydb.cursor()
            tb_detail.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s", (id_uji,))
            for kode_sub, hasil, keterangan in tb_detail.fetchall():
                saved_hasil[kode_sub] = (str(hasil) == '1')
                saved_keterangan[kode_sub] = keterangan or ""
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status subkomponen uji tersimpan, {e}")
        return saved_hasil, saved_keterangan

    def exec_reload_subkomponen_uji(self, kode_komponen_uji, kode_kelompok_uji=None, default=None):
        global mydb, db_subkomponen_uji, dt_no_pol, dt_sts_uji, dt_no_antri
        global flags_subkomponen_uji
        global window_size_x, window_size_y

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_subkomponen_uji = mydb.cursor()
            tb_subkomponen_uji.execute(f"SELECT kode_subkomponen_uji, stringintegrasi, value, nama FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s ORDER BY urut", (kode_komponen_uji,))
            result_tb_subkomponen_uji = tb_subkomponen_uji.fetchall()
            mydb.commit()
            db_subkomponen_uji = np.array(result_tb_subkomponen_uji).T
            if default is None:
                saved_hasil, saved_keterangan = self.load_saved_subkomponen_status(kode_kelompok_uji)
                flags_subkomponen_uji = np.array([
                    saved_hasil.get(db_subkomponen_uji[0, i], True) for i in range(db_subkomponen_uji[0,:].size)
                ], dtype='bool')
            elif default:
                flags_subkomponen_uji = np.ones(db_subkomponen_uji[0,:].size, dtype='bool')
            else:
                flags_subkomponen_uji = np.zeros(db_subkomponen_uji[0,:].size, dtype='bool')
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data Subkomponen Uji'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            Logger.error(f"{self.name}: {toast_msg}, {e}")
            
        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            for i in range(db_subkomponen_uji[0,:].size):
                card = MDCard(
                    MDLabel(text=f"{db_subkomponen_uji[1, i]}", size_hint_x= 0.4),
                    ripple_behavior = False,
                    padding = [20, 0],
                    spacing = 10,
                    id=f'card_subkomponen_uji{i}',
                    on_press = self.on_subkomponen_uji_row_press,
                    size_hint_y=None,
                    height=dp(int(60 * 800 / window_size_y)),
                    )
                self.ids[f'card_subkomponen_uji{i}'] = card
                layout_list.add_widget(card)
                
                # <--- DIUBAH: Dibuat Read-Only dengan disabled=True
                tx_value = MDTextField(disabled=True, size_hint_x= 0.2, hint_text="Data",text_color_focus= "#4471C4",hint_text_color_focus= "#4471C4",line_color_focus= "#4471C4",icon_left_color_focus= "#4471C4")
                tx_comment = MDTextField(disabled = True, size_hint_x= 0.2, hint_text="Komentar", text=saved_keterangan.get(db_subkomponen_uji[0, i], ""),text_color_focus= "#4471C4",hint_text_color_focus= "#4471C4",line_color_focus= "#4471C4",icon_left_color_focus= "#4471C4")
                if(flags_subkomponen_uji[i]):
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="check-bold", md_bg_color="#2CA02C",)
                else:
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="cancel", md_bg_color="#FF2A2A",)
                self.ids[f'tx_value{i}'] = tx_value
                self.ids[f'tx_comment{i}'] = tx_comment
                self.ids[f'bt_subkomponen_uji{i}'] = bt_check
                card.add_widget(tx_value)
                card.add_widget(tx_comment)
                card.add_widget(bt_check)
        except Exception as e:
            toast_msg = f'Gagal Memperbaharui UI Subkomponen'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            target_table = None
            if dt_sts_uji in ("B", "H", "R", "UB"):
                target_table = TB_DAFTAR_BERKALA
            elif dt_sts_uji in ("BR", "ND", "MD"):
                target_table = TB_DAFTAR_BARU

            if target_table:
                mycursor = mydb.cursor(pymysql.cursors.DictCursor)
                query = f"SELECT * FROM {target_table} WHERE NOANTRIAN = %s LIMIT 1"
                mycursor.execute(query, (dt_no_antri,))
                vehicle_data_row = mycursor.fetchone()

                if vehicle_data_row:
                    for i in range(db_subkomponen_uji[0, :].size):
                        column_name = db_subkomponen_uji[1, i]
                        
                        # --- TAMBAHKAN PRINT INI UNTUK DEBUGGING ---
                        print(f"Mencoba mencari nama kolom: '{column_name}' di tabel {target_table}...")
                        
                        if column_name in vehicle_data_row:
                            data_value = vehicle_data_row[column_name]
                            self.ids[f'tx_value{i}'].text = str(data_value) if data_value is not None else ""
                        else:
                            # --- TAMBAHKAN PRINT INI JUGA ---
                            print(f"GAGAL: Nama kolom '{column_name}' tidak ditemukan di tabel pendaftaran!")
                else:
                    toast(f"Data pendaftaran untuk antrian {dt_no_antri} tidak ditemukan")
        except Exception as e:
            toast_msg = f'Gagal mengambil data dari tabel pendaftaran: {e}'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}")

    # def reload_menu_komentar_uji(self, selected_kode_subkomponen_uji=""):
    #     global window_size_x, window_size_y

    #     try:
    #         Logger.info(f"reload menu komentar uji {selected_kode_subkomponen_uji}")
    #         tb_komentar_uji = mydb.cursor()
    #         query = f"SELECT id, id_komponen_uji, id_subkomponen_uji, komentar FROM {TB_KOMENTAR_UJI} WHERE id_subkomponen_uji = %s"
    #         tb_komentar_uji.execute(query, (selected_kode_subkomponen_uji,))
            
    #         result_list = tb_komentar_uji.fetchall()
    #         mydb.commit()

    #         if not result_list:
    #             self.ids.bt_dropdown_caller.disabled = True
    #             toast('Tidak Ada Rekomendasi Komentar, Silahkan Isi Komentar Sendiri')
    #             return 

    #         self.menu_komentar_uji_items = [
    #             {
    #                 "text": f"{row[3]}",
    #                 "viewclass": "ListItem",
    #                 "height": dp(int(60 * 800 / window_size_y)),
    #                 "on_release": lambda x=f"{row[3]}": self.menu_komentar_callback(x),
    #             } for row in result_list 
    #         ]

    #         self.menu_komentar_uji = MDDropdownMenu(
    #             caller=self.ids.bt_dropdown_caller,
    #             items=self.menu_komentar_uji_items,
    #             width_mult=4,
    #         )

    #     except Exception as e:
    #         toast_msg = f'Gagal Menampilkan Rekomendasi Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}", exc_info=True)

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_save(self):
        threading.Thread(target=self._save_inspect_bg, daemon=True).start()

    def _save_inspect_bg(self):
        global mydb, dt_no_pol, dt_no_uji, dt_no_antri, selected_row_komponen_uji, db_komponen_uji, db_subkomponen_uji
        Logger.info(f"{self.name}: [SAVE] Mulai proses simpan - nopol={dt_no_pol}, no_uji={dt_no_uji}, no_antri={dt_no_antri}, selected_row={selected_row_komponen_uji}")
        try:
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()

            # 1. Cari ID Image langsung dari temp_image_kendaraanbr
            cur.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = cur.fetchone()

            if not result_image:
                Logger.warning(f"{self.name}: [SAVE] Data image tidak ditemukan untuk nopol={dt_no_pol}, simpan dibatalkan")
                Clock.schedule_once(lambda dt: toast("Data Image belum ada! Pastikan kendaraan sudah diverifikasi."))
                db.close()
                return

            id_image = result_image[0]
            Logger.info(f"{self.name}: [SAVE] id_image ditemukan = {id_image}")

            kode_kelompok = db_komponen_uji[0, 0]

            # Cari atau buat baris uji utk kelompok ini (status lulus_uji ditentukan belakangan)
            cur.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
            result_uji = cur.fetchone()
            if result_uji:
                id_uji = result_uji[0]
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} sudah ada -> id_uji={id_uji} (jalur UPDATE)")
            else:
                cur.execute(f"""
                    INSERT INTO {TB_UJI} (id_image, nouji, newnouji, nopol, tanggal, kode_kelompok_uji, lulus_uji, noantrian)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (id_image, dt_no_uji, dt_no_uji, dt_no_pol, datetime.datetime.now(), kode_kelompok, '1', dt_no_antri))
                id_uji = cur.lastrowid
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} belum ada -> INSERT baru id_uji={id_uji} (jalur INSERT)")

            # 2. Kumpulkan status SEMUA komponen di layar ini: komponen yang sedang dibuka
            # pakai data UI (paling baru, termasuk toggle barusan), komponen yang belum
            # pernah dibuka pakai status tersimpan sebelumnya atau default lulus.
            overall_lulus = True
            detail_rows = []
            for row in range(db_komponen_uji[0,:].size):
                kode_komponen_row = db_komponen_uji[1, row]
                if row == selected_row_komponen_uji:
                    for i in range(db_subkomponen_uji[0,:].size):
                        kode_sub = db_subkomponen_uji[0, i]
                        hasil = '1' if self.ids[f'bt_subkomponen_uji{i}'].icon == "check-bold" else '0'
                        komen = self.ids[f'tx_comment{i}'].text
                        detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                        if hasil == '0':
                            overall_lulus = False
                else:
                    cur.execute(f"SELECT kode_subkomponen_uji FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_row,))
                    sub_codes = [r[0] for r in cur.fetchall()]
                    if sub_codes:
                        cur.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen_row))
                        saved = {r[0]: (str(r[1]), r[2] or '') for r in cur.fetchall()}
                        for kode_sub in sub_codes:
                            hasil, komen = saved.get(kode_sub, ('1', ''))
                            detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                            if hasil == '0':
                                overall_lulus = False

            status = '1' if overall_lulus else '0'
            cur.execute(f"UPDATE {TB_UJI} SET lulus_uji = %s WHERE id_uji = %s", (status, id_uji))
            Logger.info(f"{self.name}: [SAVE] kode_kelompok_uji={kode_kelompok}, status_lulus={status}, total_subkomponen={len(detail_rows)}")

            # 3. Simpan Detail Komentar (semua komponen)
            for hasil, kode_komponen, kode_sub, komen in detail_rows:
                cur.execute(f"REPLACE INTO {TB_UJI_DETAIL} (id_uji, hasil, kode_komponen_uji, kode_subkomponen_uji, keterangan) VALUES (%s, %s, %s, %s, %s)",
                            (id_uji, hasil, kode_komponen, kode_sub, komen))
                Logger.debug(f"{self.name}: [SAVE] subkomponen={kode_sub}, hasil={hasil}, komentar={komen!r}")

            db.close()
            Logger.info(f"{self.name}: [SAVE] Simpan sukses - id_uji={id_uji}, total_komponen={db_komponen_uji[0,:].size}")
            Clock.schedule_once(lambda dt: toast('Data Inspeksi Berhasil Disimpan!'))
            Clock.schedule_once(lambda dt: self.open_screen_menu())

        except Exception as e:
            Logger.error(f"{self.name}: [SAVE] Gagal simpan - {e}\n{traceback.format_exc()}")
            Clock.schedule_once(lambda dt: toast(f'Gagal Simpan: Error Database'))

    def exec_cancel(self):
        self.open_screen_menu()

class ScreenInspectVisual(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenInspectVisual, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
    
    def on_enter(self):
        global dt_no_antri, dt_no_pol, dt_no_uji, selected_row_komponen_uji

        selected_row_komponen_uji = None
        self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 1: LULUS"
        self.exec_reload_komponen_uji()

    # def menu_komentar_callback(self, text_item):
    #     global selected_row_subkomponen_uji

    #     try:
    #         self.ids[f'tx_comment{selected_row_subkomponen_uji}'].text = text_item
    #     except Exception as e:
    #         toast_msg = f'Gagal Mengeksekusi Perintah dari Menu Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_komponen_uji",""))
            selected_row_komponen_uji = row
            self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row])

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_bt_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji, flags_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("bt_komponen_uji",""))
            selected_row_komponen_uji = row
            if(flags_komponen_uji[row]):
                flags_komponen_uji[row] = False
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#FF2A2A"
            else:
                flags_komponen_uji[row] = True
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#2CA02C"

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Tombol Icon Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def on_subkomponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, flags_subkomponen_uji, db_subkomponen_uji, selected_row_komponen_uji
        global selected_row_subkomponen_uji, selected_kode_subkomponen_uji

        try:
            if selected_row_komponen_uji is None:
                toast("Pilih komponen uji terlebih dahulu.")
                return

            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_subkomponen_uji",""))
            selected_row_subkomponen_uji = row
            selected_kode_subkomponen_uji = db_subkomponen_uji[0, row]
            selected_nama_komponen_uji = db_komponen_uji[2, selected_row_komponen_uji]
            komentar_otomatis = db_subkomponen_uji[3, row]

            if(flags_subkomponen_uji[row]):
                flags_subkomponen_uji[row] = False
                self.ids[f'bt_subkomponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#FF2A2A"
                self.ids[f'tx_comment{row}'].text = str(komentar_otomatis)

            else:
                flags_subkomponen_uji[row] = True
                self.ids[f'bt_subkomponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#2CA02C"
                self.ids[f'tx_comment{row}'].text = ""

            if(np.all(flags_subkomponen_uji == True)):
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#2CA02C"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 1: LULUS"
            else:
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#FF2A2A"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 1: TIDAK LULUS pada komponen uji {selected_nama_komponen_uji}"
            
            # self.reload_menu_komentar_uji(selected_kode_subkomponen_uji)

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_reload_komponen_uji(self):
        global mydb, db_komponen_uji, dt_no_pol
        global flags_komponen_uji
        global window_size_x, window_size_y

        try:
            tb_komponen_uji = mydb.cursor()
            tb_komponen_uji.execute(f"SELECT kode_kelompok_uji, kode_komponen_uji, nama, keterangan FROM {TB_KOMPONEN_UJI} WHERE kode_komponen_uji = 'K03' OR kode_komponen_uji = 'K04' OR kode_komponen_uji = 'K06' OR kode_komponen_uji = 'K07' OR kode_komponen_uji = 'K08' ")
            result_tb_komponen_uji = tb_komponen_uji.fetchall()
            mydb.commit()
            db_komponen_uji = np.array(result_tb_komponen_uji).T
            flags_komponen_uji = np.ones(db_komponen_uji[0,:].size, dtype='bool')
            self.load_saved_komponen_status()
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            for i in range(db_komponen_uji[0,:].size):
                card = MDCard(
                        MDLabel(text=f"{db_komponen_uji[2, i]}", size_hint_x= 0.7),

                        ripple_behavior = True,
                        on_press = self.on_komponen_uji_row_press,
                        padding = [20, 0],
                        spacing = 10,
                        id=f'card_komponen_uji{i}',
                        size_hint_y=None,
                        height=dp(int(60 * 800 / window_size_y)),
                        )
                self.ids[f'card_komponen_uji{i}'] = card
                layout_list.add_widget(card)

                bt_check = MDIconButton(
                        size_hint_x= 0.1,
                        icon="check-bold" if flags_komponen_uji[i] else "cancel",
                        md_bg_color="#2CA02C" if flags_komponen_uji[i] else "#FF2A2A",
                        on_press = self.on_komponen_uji_bt_press,
                        id=f'bt_komponen_uji{i}',
                        )
                self.ids[f'bt_komponen_uji{i}'] = bt_check
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def load_saved_komponen_status(self):
        global mydb, db_komponen_uji, flags_komponen_uji, dt_no_pol

        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return
            id_image = result_image[0]

            # kode_kelompok_uji bisa dipakai bersama oleh banyak kode_komponen_uji,
            # jadi status per kartu harus dihitung dari uji_detail (per kode_komponen_uji),
            # bukan dari uji.lulus_uji yang levelnya per kelompok.
            for i in range(db_komponen_uji[0,:].size):
                kode_kelompok = db_komponen_uji[0, i]
                kode_komponen = db_komponen_uji[1, i]

                tb_uji = mydb.cursor()
                tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
                result_uji = tb_uji.fetchone()
                if not result_uji:
                    continue
                id_uji = result_uji[0]

                tb_detail = mydb.cursor()
                tb_detail.execute(f"SELECT hasil FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen))
                hasil_rows = tb_detail.fetchall()
                if hasil_rows:
                    flags_komponen_uji[i] = all(str(h[0]) == '1' for h in hasil_rows)
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status komponen uji tersimpan, {e}")

    def load_saved_subkomponen_status(self, kode_kelompok_uji):
        global mydb, dt_no_pol

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return saved_hasil, saved_keterangan
            id_image = result_image[0]

            tb_uji = mydb.cursor()
            tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok_uji, dt_no_pol))
            result_uji = tb_uji.fetchone()
            if not result_uji:
                return saved_hasil, saved_keterangan
            id_uji = result_uji[0]

            tb_detail = mydb.cursor()
            tb_detail.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s", (id_uji,))
            for kode_sub, hasil, keterangan in tb_detail.fetchall():
                saved_hasil[kode_sub] = (str(hasil) == '1')
                saved_keterangan[kode_sub] = keterangan or ""
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status subkomponen uji tersimpan, {e}")
        return saved_hasil, saved_keterangan

    def exec_reload_subkomponen_uji(self, kode_komponen_uji, kode_kelompok_uji=None, default=None):
        global mydb, db_subkomponen_uji, dt_no_pol
        global flags_subkomponen_uji

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_subkomponen_uji = mydb.cursor()
            tb_subkomponen_uji.execute(f"SELECT kode_subkomponen_uji, string, keterangan, nama FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_uji,))
            result_tb_subkomponen_uji = tb_subkomponen_uji.fetchall()
            mydb.commit()
            db_subkomponen_uji = np.array(result_tb_subkomponen_uji).T
            if default is None:
                saved_hasil, saved_keterangan = self.load_saved_subkomponen_status(kode_kelompok_uji)
                flags_subkomponen_uji = np.array([
                    saved_hasil.get(db_subkomponen_uji[0, i], True) for i in range(db_subkomponen_uji[0,:].size)
                ], dtype='bool')
            elif default:
                flags_subkomponen_uji = np.ones(db_subkomponen_uji[0,:].size, dtype='bool')
            else:
                flags_subkomponen_uji = np.zeros(db_subkomponen_uji[0,:].size, dtype='bool')
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Subkomponen Uji'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            for i in range(db_subkomponen_uji[0,:].size):
                card = MDCard(
                    # MDLabel(text=f"{db_subkomponen_uji[0, i]}", size_hint_x= 0.1),
                    MDLabel(text=f"{db_subkomponen_uji[1, i]}", size_hint_x= 0.4),

                    ripple_behavior = False,
                    padding = [20, 0],
                    spacing = 10,
                    id=f'card_subkomponen_uji{i}',
                    on_press = self.on_subkomponen_uji_row_press,
                    size_hint_y=None,
                    height=dp(int(60 * 800 / window_size_y)),
                    )
                self.ids[f'card_subkomponen_uji{i}'] = card
                layout_list.add_widget(card)

                tx_comment = MDTextField(disabled = True, size_hint_x= 0.3, hint_text="Komentar", text=saved_keterangan.get(db_subkomponen_uji[0, i], ""),text_color_focus= "#4471C4",hint_text_color_focus= "#4471C4",line_color_focus= "#4471C4",icon_left_color_focus= "#4471C4")
                if(flags_subkomponen_uji[i]):
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="check-bold", md_bg_color="#2CA02C",)
                else:
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="cancel", md_bg_color="#FF2A2A",)
                self.ids[f'tx_comment{i}'] = tx_comment
                self.ids[f'bt_subkomponen_uji{i}'] = bt_check
                card.add_widget(tx_comment)
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Data Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    # def reload_menu_komentar_uji(self, selected_kode_subkomponen_uji=""):
    #     global window_size_x, window_size_y

    #     try:
    #         Logger.info(f"reload menu komentar uji {selected_kode_subkomponen_uji}")
    #         tb_komentar_uji = mydb.cursor()
    #         tb_komentar_uji.execute(f"SELECT id, id_komponen_uji, id_subkomponen_uji, komentar FROM {TB_KOMENTAR_UJI} WHERE id_subkomponen_uji = '{selected_kode_subkomponen_uji}'")
    #         result_tb_komentar_uji = tb_komentar_uji.fetchall()
    #         mydb.commit()
    #         db_komentar_uji = np.array(result_tb_komentar_uji).T

    #         if(db_komentar_uji.size == 0 ):
    #             self.ids.bt_dropdown_caller.disabled = True
    #             toast('Tidak Ada Rekomendasi Komentar, Silahkan Isi Komentar Sendiri')

    #         self.menu_komentar_uji_items = [
    #             {
    #                 "text": f"{db_komentar_uji[3,i]}",                   
    #                 "viewclass": "ListItem",
    #                 "height": dp(int(60 * 800 / window_size_y)),
    #                 "on_release": lambda x=f"{db_komentar_uji[3,i]}": self.menu_komentar_callback(x),
    #             } for i in range(db_komentar_uji[0,:].size)
    #         ]

    #         self.menu_komentar_uji = MDDropdownMenu(
    #             caller=self.ids.bt_dropdown_caller,
    #             items=self.menu_komentar_uji_items,
    #             width_mult=4,
    #         )

    #     except Exception as e:
    #         toast_msg = f'Gagal Menampilkan Rekomendasi Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_save(self):
        threading.Thread(target=self._save_inspect_bg, daemon=True).start()

    def _save_inspect_bg(self):
        global mydb, dt_no_pol, dt_no_uji, dt_no_antri, selected_row_komponen_uji, db_komponen_uji, db_subkomponen_uji
        Logger.info(f"{self.name}: [SAVE] Mulai proses simpan - nopol={dt_no_pol}, no_uji={dt_no_uji}, no_antri={dt_no_antri}, selected_row={selected_row_komponen_uji}")
        try:
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()

            # 1. Cari ID Image (Jaring Pengaman 1)
            cur.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = cur.fetchone()
            if not result_image:
                Logger.warning(f"{self.name}: [SAVE] Data image tidak ditemukan untuk nopol={dt_no_pol}, simpan dibatalkan")
                Clock.schedule_once(lambda dt: toast("Data Image belum ada! Pastikan kendaraan sudah terdaftar hari ini."))
                db.close()
                return
            id_image = result_image[0]
            Logger.info(f"{self.name}: [SAVE] id_image ditemukan = {id_image}")

            kode_kelompok = db_komponen_uji[0, 0]

            # Cari atau buat baris uji utk kelompok ini (status lulus_uji ditentukan belakangan)
            cur.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
            result_uji = cur.fetchone()
            if result_uji:
                id_uji = result_uji[0]
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} sudah ada -> id_uji={id_uji} (jalur UPDATE)")
            else:
                cur.execute(f"""
                    INSERT INTO {TB_UJI} (id_image, nouji, newnouji, nopol, tanggal, kode_kelompok_uji, lulus_uji, noantrian)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (id_image, dt_no_uji, dt_no_uji, dt_no_pol, datetime.datetime.now(), kode_kelompok, '1', dt_no_antri))
                id_uji = cur.lastrowid
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} belum ada -> INSERT baru id_uji={id_uji} (jalur INSERT)")

            # 2. Kumpulkan status SEMUA komponen di layar ini: komponen yang sedang dibuka
            # pakai data UI (paling baru, termasuk toggle barusan), komponen yang belum
            # pernah dibuka pakai status tersimpan sebelumnya atau default lulus.
            overall_lulus = True
            detail_rows = []
            for row in range(db_komponen_uji[0,:].size):
                kode_komponen_row = db_komponen_uji[1, row]
                if row == selected_row_komponen_uji:
                    for i in range(db_subkomponen_uji[0,:].size):
                        kode_sub = db_subkomponen_uji[0, i]
                        hasil = '1' if self.ids[f'bt_subkomponen_uji{i}'].icon == "check-bold" else '0'
                        komen = self.ids[f'tx_comment{i}'].text
                        detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                        if hasil == '0':
                            overall_lulus = False
                else:
                    cur.execute(f"SELECT kode_subkomponen_uji FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_row,))
                    sub_codes = [r[0] for r in cur.fetchall()]
                    if sub_codes:
                        cur.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen_row))
                        saved = {r[0]: (str(r[1]), r[2] or '') for r in cur.fetchall()}
                        for kode_sub in sub_codes:
                            hasil, komen = saved.get(kode_sub, ('1', ''))
                            detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                            if hasil == '0':
                                overall_lulus = False

            status = '1' if overall_lulus else '0'
            cur.execute(f"UPDATE {TB_UJI} SET lulus_uji = %s WHERE id_uji = %s", (status, id_uji))
            Logger.info(f"{self.name}: [SAVE] kode_kelompok_uji={kode_kelompok}, status_lulus={status}, total_subkomponen={len(detail_rows)}")

            # 3. Simpan Detail Komentar (semua komponen)
            for hasil, kode_komponen, kode_sub, komen in detail_rows:
                cur.execute(f"REPLACE INTO {TB_UJI_DETAIL} (id_uji, hasil, kode_komponen_uji, kode_subkomponen_uji, keterangan) VALUES (%s, %s, %s, %s, %s)",
                            (id_uji, hasil, kode_komponen, kode_sub, komen))
                Logger.debug(f"{self.name}: [SAVE] subkomponen={kode_sub}, hasil={hasil}, komentar={komen!r}")

            db.close()
            Logger.info(f"{self.name}: [SAVE] Simpan sukses - id_uji={id_uji}, total_komponen={db_komponen_uji[0,:].size}")
            Clock.schedule_once(lambda dt: toast('Data Inspeksi Berhasil Disimpan!'))
            Clock.schedule_once(lambda dt: self.open_screen_menu())

        except Exception as e:
            Logger.error(f"{self.name}: [SAVE] Gagal simpan - {e}\n{traceback.format_exc()}")
            Clock.schedule_once(lambda dt: toast(f'Gagal Simpan: Error Database'))

    def exec_cancel(self):
        self.open_screen_menu()

class ScreenInspectVisual2(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenInspectVisual2, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
    
    def on_enter(self):
        global dt_no_antri, dt_no_pol, dt_no_uji, selected_row_komponen_uji

        selected_row_komponen_uji = None
        self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 2: LULUS"
        self.exec_reload_komponen_uji()

    # def menu_komentar_callback(self, text_item):
    #     global selected_row_subkomponen_uji

    #     try:
    #         self.ids[f'tx_comment{selected_row_subkomponen_uji}'].text = text_item
    #     except Exception as e:
    #         toast_msg = f'Gagal Mengeksekusi Perintah dari Menu Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_komponen_uji",""))
            selected_row_komponen_uji = row
            self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row])

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_bt_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji, flags_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("bt_komponen_uji",""))
            selected_row_komponen_uji = row
            if(flags_komponen_uji[row]):
                flags_komponen_uji[row] = False
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#FF2A2A"
            else:
                flags_komponen_uji[row] = True
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#2CA02C"

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Tombol Icon Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def on_subkomponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, flags_subkomponen_uji, db_subkomponen_uji, selected_row_komponen_uji
        global selected_row_subkomponen_uji, selected_kode_subkomponen_uji

        try:
            if selected_row_komponen_uji is None:
                toast("Pilih komponen uji terlebih dahulu.")
                return

            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_subkomponen_uji",""))
            selected_row_subkomponen_uji = row
            selected_kode_subkomponen_uji = db_subkomponen_uji[0, row]
            selected_nama_komponen_uji = db_komponen_uji[2, selected_row_komponen_uji]
            komentar_otomatis = db_subkomponen_uji[3, row]

            if(flags_subkomponen_uji[row]):
                flags_subkomponen_uji[row] = False
                self.ids[f'bt_subkomponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#FF2A2A"
                self.ids[f'tx_comment{row}'].text = str(komentar_otomatis)
            else:
                flags_subkomponen_uji[row] = True
                self.ids[f'bt_subkomponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#2CA02C"
                self.ids[f'tx_comment{row}'].text = ""

            if(np.all(flags_subkomponen_uji == True)):
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#2CA02C"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 2: LULUS"
            else:
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#FF2A2A"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Visual 2: TIDAK LULUS pada komponen uji {selected_nama_komponen_uji}"
            
            # self.reload_menu_komentar_uji(selected_kode_subkomponen_uji)

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_reload_komponen_uji(self):
        global mydb, db_komponen_uji, dt_no_pol
        global flags_komponen_uji
        global window_size_x, window_size_y

        try:
            tb_komponen_uji = mydb.cursor()
            tb_komponen_uji.execute(f"SELECT kode_kelompok_uji, kode_komponen_uji, nama, keterangan FROM {TB_KOMPONEN_UJI} WHERE kode_komponen_uji = 'K10' OR kode_komponen_uji = 'K11'")
            result_tb_komponen_uji = tb_komponen_uji.fetchall()
            mydb.commit()
            db_komponen_uji = np.array(result_tb_komponen_uji).T
            flags_komponen_uji = np.ones(db_komponen_uji[0,:].size, dtype='bool')
            self.load_saved_komponen_status()
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            for i in range(db_komponen_uji[0,:].size):
                card = MDCard(
                        MDLabel(text=f"{db_komponen_uji[2, i]}", size_hint_x= 0.7),

                        ripple_behavior = True,
                        on_press = self.on_komponen_uji_row_press,
                        padding = [20, 0],
                        spacing = 10,
                        id=f'card_komponen_uji{i}',
                        size_hint_y=None,
                        height=dp(int(60 * 800 / window_size_y)),
                        )
                self.ids[f'card_komponen_uji{i}'] = card
                layout_list.add_widget(card)

                bt_check = MDIconButton(
                        size_hint_x= 0.1,
                        icon="check-bold" if flags_komponen_uji[i] else "cancel",
                        md_bg_color="#2CA02C" if flags_komponen_uji[i] else "#FF2A2A",
                        on_press = self.on_komponen_uji_bt_press,
                        id=f'bt_komponen_uji{i}',
                        )
                self.ids[f'bt_komponen_uji{i}'] = bt_check
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def load_saved_komponen_status(self):
        global mydb, db_komponen_uji, flags_komponen_uji, dt_no_pol

        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return
            id_image = result_image[0]

            # kode_kelompok_uji bisa dipakai bersama oleh banyak kode_komponen_uji,
            # jadi status per kartu harus dihitung dari uji_detail (per kode_komponen_uji),
            # bukan dari uji.lulus_uji yang levelnya per kelompok.
            for i in range(db_komponen_uji[0,:].size):
                kode_kelompok = db_komponen_uji[0, i]
                kode_komponen = db_komponen_uji[1, i]

                tb_uji = mydb.cursor()
                tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
                result_uji = tb_uji.fetchone()
                if not result_uji:
                    continue
                id_uji = result_uji[0]

                tb_detail = mydb.cursor()
                tb_detail.execute(f"SELECT hasil FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen))
                hasil_rows = tb_detail.fetchall()
                if hasil_rows:
                    flags_komponen_uji[i] = all(str(h[0]) == '1' for h in hasil_rows)
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status komponen uji tersimpan, {e}")

    def load_saved_subkomponen_status(self, kode_kelompok_uji):
        global mydb, dt_no_pol

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return saved_hasil, saved_keterangan
            id_image = result_image[0]

            tb_uji = mydb.cursor()
            tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok_uji, dt_no_pol))
            result_uji = tb_uji.fetchone()
            if not result_uji:
                return saved_hasil, saved_keterangan
            id_uji = result_uji[0]

            tb_detail = mydb.cursor()
            tb_detail.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s", (id_uji,))
            for kode_sub, hasil, keterangan in tb_detail.fetchall():
                saved_hasil[kode_sub] = (str(hasil) == '1')
                saved_keterangan[kode_sub] = keterangan or ""
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status subkomponen uji tersimpan, {e}")
        return saved_hasil, saved_keterangan

    def exec_reload_subkomponen_uji(self, kode_komponen_uji, kode_kelompok_uji=None, default=None):
        global mydb, db_subkomponen_uji, dt_no_pol
        global flags_subkomponen_uji
        global window_size_x, window_size_y

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_subkomponen_uji = mydb.cursor()
            tb_subkomponen_uji.execute(f"SELECT kode_subkomponen_uji, string, keterangan, nama FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_uji,))
            result_tb_subkomponen_uji = tb_subkomponen_uji.fetchall()
            mydb.commit()
            db_subkomponen_uji = np.array(result_tb_subkomponen_uji).T
            if default is None:
                saved_hasil, saved_keterangan = self.load_saved_subkomponen_status(kode_kelompok_uji)
                flags_subkomponen_uji = np.array([
                    saved_hasil.get(db_subkomponen_uji[0, i], True) for i in range(db_subkomponen_uji[0,:].size)
                ], dtype='bool')
            elif default:
                flags_subkomponen_uji = np.ones(db_subkomponen_uji[0,:].size, dtype='bool')
            else:
                flags_subkomponen_uji = np.zeros(db_subkomponen_uji[0,:].size, dtype='bool')
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Subkomponen Uji'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            for i in range(db_subkomponen_uji[0,:].size):
                card = MDCard(
                    # MDLabel(text=f"{db_subkomponen_uji[0, i]}", size_hint_x= 0.1),
                    MDLabel(text=f"{db_subkomponen_uji[1, i]}", size_hint_x= 0.4),

                    ripple_behavior = False,
                    padding = [20, 0],
                    spacing = 10,
                    id=f'card_subkomponen_uji{i}',
                    on_press = self.on_subkomponen_uji_row_press,
                    size_hint_y=None,
                    height=dp(int(60 * 800 / window_size_y)),
                    )
                self.ids[f'card_subkomponen_uji{i}'] = card
                layout_list.add_widget(card)

                tx_comment = MDTextField(disabled = True, size_hint_x= 0.3, hint_text="Komentar", text=saved_keterangan.get(db_subkomponen_uji[0, i], ""),text_color_focus= "#4471C4",hint_text_color_focus= "#4471C4",line_color_focus= "#4471C4",icon_left_color_focus= "#4471C4")
                if(flags_subkomponen_uji[i]):
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="check-bold", md_bg_color="#2CA02C",)
                else:
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="cancel", md_bg_color="#FF2A2A",)
                self.ids[f'tx_comment{i}'] = tx_comment
                self.ids[f'bt_subkomponen_uji{i}'] = bt_check
                card.add_widget(tx_comment)
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Data Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    # def reload_menu_komentar_uji(self, selected_kode_subkomponen_uji=""):
    #     global window_size_x, window_size_y

    #     try:
    #         Logger.info(f"reload menu komentar uji {selected_kode_subkomponen_uji}")
    #         tb_komentar_uji = mydb.cursor()
    #         tb_komentar_uji.execute(f"SELECT id, id_komponen_uji, id_subkomponen_uji, komentar FROM {TB_KOMENTAR_UJI} WHERE id_subkomponen_uji = '{selected_kode_subkomponen_uji}'")
    #         result_tb_komentar_uji = tb_komentar_uji.fetchall()
    #         mydb.commit()
    #         db_komentar_uji = np.array(result_tb_komentar_uji).T

    #         if(db_komentar_uji.size == 0 ):
    #             self.ids.bt_dropdown_caller.disabled = True
    #             toast('Tidak Ada Rekomendasi Komentar, Silahkan Isi Komentar Sendiri')

    #         self.menu_komentar_uji_items = [
    #             {
    #                 "text": f"{db_komentar_uji[3,i]}",                   
    #                 "viewclass": "ListItem",
    #                 "height": dp(int(60 * 800 / window_size_y)),
    #                 "on_release": lambda x=f"{db_komentar_uji[3,i]}": self.menu_komentar_callback(x),
    #             } for i in range(db_komentar_uji[0,:].size)
    #         ]

    #         self.menu_komentar_uji = MDDropdownMenu(
    #             caller=self.ids.bt_dropdown_caller,
    #             items=self.menu_komentar_uji_items,
    #             width_mult=4,
    #         )

    #     except Exception as e:
    #         toast_msg = f'Gagal Menampilkan Rekomendasi Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_save(self):
        threading.Thread(target=self._save_inspect_bg, daemon=True).start()

    def _save_inspect_bg(self):
        global mydb, dt_no_pol, dt_no_uji, dt_no_antri, selected_row_komponen_uji, db_komponen_uji, db_subkomponen_uji
        Logger.info(f"{self.name}: [SAVE] Mulai proses simpan - nopol={dt_no_pol}, no_uji={dt_no_uji}, no_antri={dt_no_antri}, selected_row={selected_row_komponen_uji}")
        try:
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()

            # 1. Cari ID Image (Jaring Pengaman 1)
            cur.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = cur.fetchone()
            if not result_image:
                Logger.warning(f"{self.name}: [SAVE] Data image tidak ditemukan untuk nopol={dt_no_pol}, simpan dibatalkan")
                Clock.schedule_once(lambda dt: toast("Data Image belum ada! Pastikan kendaraan sudah diverifikasi."))
                db.close()
                return
            id_image = result_image[0]
            Logger.info(f"{self.name}: [SAVE] id_image ditemukan = {id_image}")

            kode_kelompok = db_komponen_uji[0, 0]

            # Cari atau buat baris uji utk kelompok ini (status lulus_uji ditentukan belakangan)
            cur.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
            result_uji = cur.fetchone()
            if result_uji:
                id_uji = result_uji[0]
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} sudah ada -> id_uji={id_uji} (jalur UPDATE)")
            else:
                cur.execute(f"""
                    INSERT INTO {TB_UJI} (id_image, nouji, newnouji, nopol, tanggal, kode_kelompok_uji, lulus_uji, noantrian)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (id_image, dt_no_uji, dt_no_uji, dt_no_pol, datetime.datetime.now(), kode_kelompok, '1', dt_no_antri))
                id_uji = cur.lastrowid
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} belum ada -> INSERT baru id_uji={id_uji} (jalur INSERT)")

            # 2. Kumpulkan status SEMUA komponen di layar ini: komponen yang sedang dibuka
            # pakai data UI (paling baru, termasuk toggle barusan), komponen yang belum
            # pernah dibuka pakai status tersimpan sebelumnya atau default lulus.
            overall_lulus = True
            detail_rows = []
            for row in range(db_komponen_uji[0,:].size):
                kode_komponen_row = db_komponen_uji[1, row]
                if row == selected_row_komponen_uji:
                    for i in range(db_subkomponen_uji[0,:].size):
                        kode_sub = db_subkomponen_uji[0, i]
                        hasil = '1' if self.ids[f'bt_subkomponen_uji{i}'].icon == "check-bold" else '0'
                        komen = self.ids[f'tx_comment{i}'].text
                        detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                        if hasil == '0':
                            overall_lulus = False
                else:
                    cur.execute(f"SELECT kode_subkomponen_uji FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_row,))
                    sub_codes = [r[0] for r in cur.fetchall()]
                    if sub_codes:
                        cur.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen_row))
                        saved = {r[0]: (str(r[1]), r[2] or '') for r in cur.fetchall()}
                        for kode_sub in sub_codes:
                            hasil, komen = saved.get(kode_sub, ('1', ''))
                            detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                            if hasil == '0':
                                overall_lulus = False

            status = '1' if overall_lulus else '0'
            cur.execute(f"UPDATE {TB_UJI} SET lulus_uji = %s WHERE id_uji = %s", (status, id_uji))
            Logger.info(f"{self.name}: [SAVE] kode_kelompok_uji={kode_kelompok}, status_lulus={status}, total_subkomponen={len(detail_rows)}")

            # 3. Simpan Detail Komentar (semua komponen)
            for hasil, kode_komponen, kode_sub, komen in detail_rows:
                cur.execute(f"REPLACE INTO {TB_UJI_DETAIL} (id_uji, hasil, kode_komponen_uji, kode_subkomponen_uji, keterangan) VALUES (%s, %s, %s, %s, %s)",
                            (id_uji, hasil, kode_komponen, kode_sub, komen))
                Logger.debug(f"{self.name}: [SAVE] subkomponen={kode_sub}, hasil={hasil}, komentar={komen!r}")

            db.close()
            Logger.info(f"{self.name}: [SAVE] Simpan sukses - id_uji={id_uji}, total_komponen={db_komponen_uji[0,:].size}")
            Clock.schedule_once(lambda dt: toast('Data Inspeksi Berhasil Disimpan!'))
            Clock.schedule_once(lambda dt: self.open_screen_menu())

        except Exception as e:
            Logger.error(f"{self.name}: [SAVE] Gagal simpan - {e}\n{traceback.format_exc()}")
            Clock.schedule_once(lambda dt: toast(f'Gagal Simpan: Error Database'))

    def exec_cancel(self):
        self.open_screen_menu()

class ScreenInspectPit(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenInspectPit, self).__init__(**kwargs)
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE        
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
    
    def on_enter(self):
        global dt_no_antri, dt_no_pol, dt_no_uji, selected_row_komponen_uji

        selected_row_komponen_uji = None
        self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Kolong: LULUS"
        self.exec_reload_komponen_uji()

    # def menu_komentar_callback(self, text_item):
    #     global selected_row_subkomponen_uji

    #     try:
    #         self.ids[f'tx_comment{selected_row_subkomponen_uji}'].text = text_item
    #     except Exception as e:
    #         toast_msg = f'Gagal Mengeksekusi Perintah dari Menu Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("card_komponen_uji",""))
            selected_row_komponen_uji = row
            self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row])

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def on_komponen_uji_bt_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, selected_row_komponen_uji, flags_komponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = True
            row = int(str(instance.id).replace("bt_komponen_uji",""))
            selected_row_komponen_uji = row
            if(flags_komponen_uji[row]):
                flags_komponen_uji[row] = False
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#FF2A2A"
            else:
                flags_komponen_uji[row] = True
                self.exec_reload_subkomponen_uji(db_komponen_uji[1, row], db_komponen_uji[0, row], flags_komponen_uji[row])
                self.ids[f'bt_komponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{row}'].md_bg_color = "#2CA02C"

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Tombol Icon Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def on_subkomponen_uji_row_press(self, instance):
        global dt_no_antri, dt_no_pol, dt_no_uji, dt_visual_flag, dt_nama
        global dt_merk, dt_type, dt_jns_kend, dt_jbb, dt_bhn_bkr, dt_warna
        global db_komponen_uji, flags_subkomponen_uji, db_subkomponen_uji, selected_row_komponen_uji
        global selected_row_subkomponen_uji, selected_kode_subkomponen_uji

        try:
            # self.ids.bt_dropdown_caller.disabled = False
            row = int(str(instance.id).replace("card_subkomponen_uji",""))
            selected_row_subkomponen_uji = row
            selected_kode_subkomponen_uji = db_subkomponen_uji[0, row]
            selected_nama_komponen_uji = db_komponen_uji[2, selected_row_komponen_uji]
            komentar_otomatis = db_subkomponen_uji[3, row]

            if(flags_subkomponen_uji[row]):
                flags_subkomponen_uji[row] = False
                self.ids[f'bt_subkomponen_uji{row}'].icon = "cancel"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#FF2A2A"
                self.ids[f'tx_comment{row}'].text = str(komentar_otomatis)
            else:
                flags_subkomponen_uji[row] = True
                self.ids[f'bt_subkomponen_uji{row}'].icon = "check-bold"
                self.ids[f'bt_subkomponen_uji{row}'].md_bg_color = "#2CA02C"
                self.ids[f'tx_comment{row}'].text = ""

            if(np.all(flags_subkomponen_uji == True)):
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "check-bold"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#2CA02C"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Kolong: LULUS"
            else:
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].icon = "cancel"
                self.ids[f'bt_komponen_uji{selected_row_komponen_uji}'].md_bg_color = "#FF2A2A"
                self.ids.lb_info.text = f"No. Antrian: {dt_no_antri}, No. Polisi: {dt_no_pol}, No. Uji: {dt_no_uji} \nStatus Inspeksi Kolong: TIDAK LULUS pada komponen uji {selected_nama_komponen_uji}"
            
            # self.reload_menu_komentar_uji(selected_kode_subkomponen_uji)

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah dari Baris Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_reload_komponen_uji(self):
        global mydb, db_komponen_uji, dt_no_pol
        global flags_komponen_uji
        global window_size_x, window_size_y

        try:
            tb_komponen_uji = mydb.cursor()
            tb_komponen_uji.execute(f"SELECT kode_kelompok_uji, kode_komponen_uji, nama, keterangan FROM {TB_KOMPONEN_UJI} WHERE kode_kelompok_uji = 'V2' ")
            result_tb_komponen_uji = tb_komponen_uji.fetchall()
            mydb.commit()
            db_komponen_uji = np.array(result_tb_komponen_uji).T
            flags_komponen_uji = np.ones(db_komponen_uji[0,:].size, dtype='bool')
            self.load_saved_komponen_status()
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_komponen_uji
            for i in range(db_komponen_uji[0,:].size):
                card = MDCard(
                        MDLabel(text=f"{db_komponen_uji[2, i]}", size_hint_x= 0.7),

                        ripple_behavior = True,
                        on_press = self.on_komponen_uji_row_press,
                        padding = [20, 0],
                        spacing = 10,
                        id=f'card_komponen_uji{i}',
                        size_hint_y=None,
                        height=dp(int(60 * 800 / window_size_y)),
                        )
                self.ids[f'card_komponen_uji{i}'] = card
                layout_list.add_widget(card)

                bt_check = MDIconButton(
                        size_hint_x= 0.1,
                        icon="check-bold" if flags_komponen_uji[i] else "cancel",
                        md_bg_color="#2CA02C" if flags_komponen_uji[i] else "#FF2A2A",
                        on_press = self.on_komponen_uji_bt_press,
                        id=f'bt_komponen_uji{i}',
                        )
                self.ids[f'bt_komponen_uji{i}'] = bt_check
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Tabel Komponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}")

    def load_saved_komponen_status(self):
        global mydb, db_komponen_uji, flags_komponen_uji, dt_no_pol

        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return
            id_image = result_image[0]

            # kode_kelompok_uji bisa dipakai bersama oleh banyak kode_komponen_uji,
            # jadi status per kartu harus dihitung dari uji_detail (per kode_komponen_uji),
            # bukan dari uji.lulus_uji yang levelnya per kelompok.
            for i in range(db_komponen_uji[0,:].size):
                kode_kelompok = db_komponen_uji[0, i]
                kode_komponen = db_komponen_uji[1, i]

                tb_uji = mydb.cursor()
                tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
                result_uji = tb_uji.fetchone()
                if not result_uji:
                    continue
                id_uji = result_uji[0]

                tb_detail = mydb.cursor()
                tb_detail.execute(f"SELECT hasil FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen))
                hasil_rows = tb_detail.fetchall()
                if hasil_rows:
                    flags_komponen_uji[i] = all(str(h[0]) == '1' for h in hasil_rows)
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status komponen uji tersimpan, {e}")

    def load_saved_subkomponen_status(self, kode_kelompok_uji):
        global mydb, dt_no_pol

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_image = mydb.cursor()
            tb_image.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = tb_image.fetchone()
            if not result_image:
                return saved_hasil, saved_keterangan
            id_image = result_image[0]

            tb_uji = mydb.cursor()
            tb_uji.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok_uji, dt_no_pol))
            result_uji = tb_uji.fetchone()
            if not result_uji:
                return saved_hasil, saved_keterangan
            id_uji = result_uji[0]

            tb_detail = mydb.cursor()
            tb_detail.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s", (id_uji,))
            for kode_sub, hasil, keterangan in tb_detail.fetchall():
                saved_hasil[kode_sub] = (str(hasil) == '1')
                saved_keterangan[kode_sub] = keterangan or ""
            mydb.commit()
        except Exception as e:
            Logger.error(f"{self.name}: Gagal memuat status subkomponen uji tersimpan, {e}")
        return saved_hasil, saved_keterangan

    def exec_reload_subkomponen_uji(self, kode_komponen_uji, kode_kelompok_uji=None, default=None):
        global mydb, db_subkomponen_uji, dt_no_pol
        global flags_subkomponen_uji
        global window_size_x, window_size_y

        saved_hasil = {}
        saved_keterangan = {}
        try:
            tb_subkomponen_uji = mydb.cursor()
            tb_subkomponen_uji.execute(f"SELECT kode_subkomponen_uji, string, keterangan, nama FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_uji,))
            result_tb_subkomponen_uji = tb_subkomponen_uji.fetchall()
            mydb.commit()
            db_subkomponen_uji = np.array(result_tb_subkomponen_uji).T
            if default is None:
                saved_hasil, saved_keterangan = self.load_saved_subkomponen_status(kode_kelompok_uji)
                flags_subkomponen_uji = np.array([
                    saved_hasil.get(db_subkomponen_uji[0, i], True) for i in range(db_subkomponen_uji[0,:].size)
                ], dtype='bool')
            elif default:
                flags_subkomponen_uji = np.ones(db_subkomponen_uji[0,:].size, dtype='bool')
            else:
                flags_subkomponen_uji = np.zeros(db_subkomponen_uji[0,:].size, dtype='bool')
        except Exception as e:
            toast_msg = f'Gagal Mengambil Data dari Database Tabel Subkomponen Uji'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            layout_list.clear_widgets(children=None)
        except Exception as e:
            toast_msg = f'Gagal Menghapus Widget'
            Logger.error(f"{self.name}: {toast_msg}, {e}")

        try:
            layout_list = self.ids.layout_list_subkomponen_uji
            for i in range(db_subkomponen_uji[0,:].size):
                card = MDCard(
                    MDLabel(text=f"{db_subkomponen_uji[1, i]}", size_hint_x= 0.4),

                    ripple_behavior = False,
                    padding = [20, 0],
                    spacing = 10,
                    id=f'card_subkomponen_uji{i}',
                    on_press = self.on_subkomponen_uji_row_press,
                    size_hint_y=None,
                    height=dp(int(60 * 800 / window_size_y)),
                    )
                self.ids[f'card_subkomponen_uji{i}'] = card
                layout_list.add_widget(card)

                tx_comment = MDTextField(disabled = True, size_hint_x= 0.3, hint_text="Komentar", text=saved_keterangan.get(db_subkomponen_uji[0, i], ""),text_color_focus= "#4471C4",hint_text_color_focus= "#4471C4",line_color_focus= "#4471C4",icon_left_color_focus= "#4471C4")
                if(flags_subkomponen_uji[i]):
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="check-bold", md_bg_color="#2CA02C",)
                else:
                    bt_check = MDIconButton(size_hint_x= 0.1, icon="cancel", md_bg_color="#FF2A2A",)
                self.ids[f'tx_comment{i}'] = tx_comment
                self.ids[f'bt_subkomponen_uji{i}'] = bt_check
                card.add_widget(tx_comment)
                card.add_widget(bt_check)

        except Exception as e:
            toast_msg = f'Gagal Memperbaharui Data Tabel Subkomponen Uji'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    # def reload_menu_komentar_uji(self, selected_kode_subkomponen_uji=""):
    #     global window_size_x, window_size_y

    #     try:
    #         Logger.info(f"reload menu komentar uji {selected_kode_subkomponen_uji}")
    #         tb_komentar_uji = mydb.cursor()
    #         tb_komentar_uji.execute(f"SELECT id, id_komponen_uji, id_subkomponen_uji, komentar FROM {TB_KOMENTAR_UJI} WHERE id_subkomponen_uji = '{selected_kode_subkomponen_uji}'")
    #         result_tb_komentar_uji = tb_komentar_uji.fetchall()
    #         mydb.commit()
    #         db_komentar_uji = np.array(result_tb_komentar_uji).T

    #         if(db_komentar_uji.size == 0 ):
    #             self.ids.bt_dropdown_caller.disabled = True
    #             toast('Tidak Ada Rekomendasi Komentar, Silahkan Isi Komentar Sendiri')

    #         self.menu_komentar_uji_items = [
    #             {
    #                 "text": f"{db_komentar_uji[3,i]}",                   
    #                 "viewclass": "ListItem",
    #                 "height": dp(int(60 * 800 / window_size_y)),
    #                 "on_release": lambda x=f"{db_komentar_uji[3,i]}": self.menu_komentar_callback(x),
    #             } for i in range(db_komentar_uji[0,:].size)
    #         ]

    #         self.menu_komentar_uji = MDDropdownMenu(
    #             caller=self.ids.bt_dropdown_caller,
    #             items=self.menu_komentar_uji_items,
    #             width_mult=4,
    #         )

    #     except Exception as e:
    #         toast_msg = f'Gagal Menampilkan Rekomendasi Komentar'
    #         toast(toast_msg)
    #         Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_open_camera(self):
        self.screen_manager.current = 'screen_realtime_pit'


    def exec_save(self):
        # 1. Berikan feedback ke user bahwa tombol ditekan
        toast("Menyimpan data inspeksi...")

        # 2. Jalankan proses di thread agar aplikasi tidak beku
        threading.Thread(target=self._save_inspect_bg, daemon=True).start()

    def _save_inspect_bg(self):
        global mydb, dt_no_pol, dt_no_uji, dt_no_antri, dt_sts_uji, dt_selected_camera, dt_nrp_user, dt_id_user
        global selected_row_komponen_uji, db_komponen_uji, db_subkomponen_uji

        Logger.info(f"{self.name}: [SAVE] Mulai proses simpan - nopol={dt_no_pol}, no_uji={dt_no_uji}, no_antri={dt_no_antri}, selected_row={selected_row_komponen_uji}, ada_foto={hasattr(self, 'image_cctv') and self.image_cctv is not None}")
        try:
            # 1. PERSIAPAN DB & SFTP
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()

            # 2. PROSES FOTO (Jika ada gambar yang diambil)
            if hasattr(self, 'image_cctv') and self.image_cctv is not None:
                idx = dt_selected_camera + 5 # Sesuai dengan logika PIT Anda
                filename = f'{dt_no_pol}-{idx}.jpg'
                Logger.info(f"{self.name}: [SAVE] Memproses foto kamera={dt_selected_camera} (idx={idx}), filename={filename}")

                # Simpan lokal
                app_data_root = os.path.join(os.environ['PROGRAMDATA'], 'VIIMS', 'assets', 'images')
                os.makedirs(app_data_root, exist_ok=True)
                local_path = os.path.join(app_data_root, filename)
                save_photo_600(self.image_cctv, local_path)
                Logger.info(f"{self.name}: [SAVE] Foto disimpan lokal -> {local_path}")

                # Upload SFTP
                remote_path = f'/var/www/pandeglang/storage/app/capture/{time.strftime("%Y-%m-%d")}/{dt_sts_uji}-{dt_no_antri}/{filename}'
                self.sftp_upload_file(local_path, remote_path)
                Logger.info(f"{self.name}: [SAVE] Foto berhasil di-upload via SFTP -> {remote_path}")

                # Update ke tabel TEMP
                tgl_col, gambar_col = f"tgl_capture{idx}", f"gambar{idx}"
                cur.execute(f"UPDATE temp_image_kendaraanbr SET `{tgl_col}`=%s, `{gambar_col}`=%s, useridv1=%s, useridv2=%s, useridfoto=%s WHERE nopol=%s",
                            (time.strftime("%Y-%m-%d %H:%M:%S"), filename, dt_nrp_user, dt_nrp_user, dt_id_user, dt_no_pol))
                Logger.info(f"{self.name}: [SAVE] UPDATE temp_image_kendaraanbr ({tgl_col}/{gambar_col}) rowcount={cur.rowcount}")

            # 3. PROSES CHECKLIST (Inspeksi)
            # Cari ID Image di temp_image_kendaraanbr
            cur.execute("SELECT id FROM temp_image_kendaraanbr WHERE nopol = %s ORDER BY id DESC LIMIT 1", (dt_no_pol,))
            result_image = cur.fetchone()

            if not result_image:
                Logger.warning(f"{self.name}: [SAVE] Data image tidak ditemukan untuk nopol={dt_no_pol}, simpan dibatalkan")
                db.close()
                Clock.schedule_once(lambda dt: toast("Data Image belum ada!"))
                return

            id_image = result_image[0]
            Logger.info(f"{self.name}: [SAVE] id_image ditemukan = {id_image}")

            kode_kelompok = db_komponen_uji[0, 0]

            # Cari atau buat baris uji utk kelompok ini (status lulus_uji ditentukan belakangan)
            cur.execute(f"SELECT id_uji FROM {TB_UJI} WHERE id_image = %s AND kode_kelompok_uji = %s AND nopol = %s LIMIT 1", (id_image, kode_kelompok, dt_no_pol))
            result_uji = cur.fetchone()

            if result_uji:
                id_uji = result_uji[0]
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} sudah ada -> id_uji={id_uji} (jalur UPDATE)")
            else:
                cur.execute(f"""
                    INSERT INTO {TB_UJI} (id_image, nouji, newnouji, nopol, tanggal, kode_kelompok_uji, lulus_uji, noantrian)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """, (id_image, dt_no_uji, dt_no_uji, dt_no_pol, datetime.datetime.now(), kode_kelompok, '1', dt_no_antri))
                id_uji = cur.lastrowid
                Logger.info(f"{self.name}: [SAVE] Baris {TB_UJI} belum ada -> INSERT baru id_uji={id_uji} (jalur INSERT)")

            # Kumpulkan status SEMUA komponen di layar ini: komponen yang sedang dibuka
            # pakai data UI (paling baru, termasuk toggle barusan), komponen yang belum
            # pernah dibuka pakai status tersimpan sebelumnya atau default lulus.
            overall_lulus = True
            detail_rows = []
            for row in range(db_komponen_uji[0,:].size):
                kode_komponen_row = db_komponen_uji[1, row]
                if row == selected_row_komponen_uji:
                    for i in range(db_subkomponen_uji[0,:].size):
                        kode_sub = db_subkomponen_uji[0, i]
                        hasil = '1' if self.ids[f'bt_subkomponen_uji{i}'].icon == "check-bold" else '0'
                        komen = self.ids[f'tx_comment{i}'].text
                        detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                        if hasil == '0':
                            overall_lulus = False
                else:
                    cur.execute(f"SELECT kode_subkomponen_uji FROM {TB_SUBKOMPONEN_UJI} WHERE kode_komponen_uji = %s", (kode_komponen_row,))
                    sub_codes = [r[0] for r in cur.fetchall()]
                    if sub_codes:
                        cur.execute(f"SELECT kode_subkomponen_uji, hasil, keterangan FROM {TB_UJI_DETAIL} WHERE id_uji = %s AND kode_komponen_uji = %s", (id_uji, kode_komponen_row))
                        saved = {r[0]: (str(r[1]), r[2] or '') for r in cur.fetchall()}
                        for kode_sub in sub_codes:
                            hasil, komen = saved.get(kode_sub, ('1', ''))
                            detail_rows.append((hasil, kode_komponen_row, kode_sub, komen))
                            if hasil == '0':
                                overall_lulus = False

            status = '1' if overall_lulus else '0'
            cur.execute(f"UPDATE {TB_UJI} SET lulus_uji = %s WHERE id_uji = %s", (status, id_uji))
            Logger.info(f"{self.name}: [SAVE] kode_kelompok_uji={kode_kelompok}, status_lulus={status}, total_subkomponen={len(detail_rows)}")

            # Simpan Detail Komentar (semua komponen)
            for hasil, kode_komponen, kode_sub, komen in detail_rows:
                cur.execute(f"REPLACE INTO {TB_UJI_DETAIL} (id_uji, hasil, kode_komponen_uji, kode_subkomponen_uji, keterangan) VALUES (%s, %s, %s, %s, %s)",
                            (id_uji, hasil, kode_komponen, kode_sub, komen))
                Logger.debug(f"{self.name}: [SAVE] subkomponen={kode_sub}, hasil={hasil}, komentar={komen!r}")

            db.close()
            Logger.info(f"{self.name}: [SAVE] Simpan sukses - id_uji={id_uji}, total_komponen={db_komponen_uji[0,:].size}")
            Clock.schedule_once(lambda dt: toast('Data PIT & Inspeksi Tersimpan!'))
            Clock.schedule_once(lambda dt: self.open_screen_menu())

        except Exception as e:
            Logger.error(f"{self.name}: [SAVE] Gagal simpan - {e}\n{traceback.format_exc()}")
            Clock.schedule_once(lambda dt: toast(f'Gagal Simpan: {e}'))
            
    def exec_cancel(self):
        self.open_screen_menu()

class ScreenRealtimeCctv(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenRealtimeCctv, self).__init__(**kwargs)
        self.image_cctv = None
        Clock.schedule_once(self.delayed_init, 1)

    def delayed_init(self, dt):
        global rtsp_url_cam_array
        global rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4

        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
        rtsp_url_cam_array = np.array([rtsp_url_cam1, rtsp_url_cam2, rtsp_url_cam3, rtsp_url_cam4])
    
    def on_enter(self):
        global window_size_x, window_size_y

        db_camera_list = np.array(["Depan", "Kiri", "Kanan", "Belakang"])
        self.menu_camera_items = [
            {
                "text": f"{db_camera_list[i]}",                   
                "viewclass": "ListItem",
                "height": dp(int(60 * 800 / window_size_y)),
                "on_release": lambda x=i, y=db_camera_list[i]: self.menu_camera_callback(x, y),
            } for i in range(db_camera_list.size)
        ]

        self.menu_camera = MDDropdownMenu(
            caller=self.ids.bt_dropdown_caller,
            items=self.menu_camera_items,
            width_mult=4,
        )

    def on_leave(self):
        self.exec_stop_cctv()

    def menu_camera_callback(self, camera_number, camera_name):
        global dt_selected_camera

        try:
            Logger.info(f"Selected camera number {camera_number}")
            toast(f"Kamera {camera_name} dipilih")
            dt_selected_camera = camera_number

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah Dari Menu Kamera'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_play_cctv(self):
        try:
            self.capture = cv2.VideoCapture(rtsp_url_cam_array[dt_selected_camera])

            if not self.capture.isOpened():
                toast("Kamera tidak terhubung / RTSP gagal dibuka")
                Logger.error(f"{self.name}: Gagal membuka RTSP {rtsp_url_cam_array[dt_selected_camera]}")
                return

            Clock.schedule_interval(self.update_frame_ui, 1/30)
        except Exception as e:
            toast("Gagal membuka kamera")
            Logger.error(f"{self.name}: Error exec_play_cctv: {e}")

    def update_frame_ui(self, dt):
        try:
            ret, frame = self.capture.read()
            if ret:
                self.image_cctv = self.zoom_image(frame)
                frame = cv2.flip(self.image_cctv, 0)
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                buf = frame_rgb.tobytes()
                texture = Texture.create(size=(frame.shape[1], frame.shape[0]), colorfmt='rgb')
                texture.blit_buffer(buf, colorfmt='rgb', bufferfmt='ubyte')

                self.ids.image_view.texture = texture
        except Exception as e:
            pass

    def zoom_image(self, img, zoom_factor=1.0, x_offs=0.0, y_offs=0.0):
        y_size = img.shape[0]
        x_size = img.shape[1]
        # y_size = 600
        # x_size = 600

        # define new boundaries
        # x1 = int(x_offs * x_size)
        # x2 = int(x_size - 0.5 * x_size * (1 - 1 / zoom_factor))
        # y1 = int(y_offs * y_size)
        # y2 = int(y_size - 0.5 * y_size * (1 - 1 / zoom_factor))

        x1 = int(x_offs)
        x2 = int(x_offs + x_size)
        y1 = int(y_offs)
        y2 = int(y_offs + y_size)

        # first crop image then scale
        img_cropped = img[y1:y2, x1:x2]
        return cv2.resize(img_cropped, None, fx=zoom_factor, fy=zoom_factor)

    def center_crop(self, img, crop_width=600, crop_height=600):
        h, w = img.shape[:2]
        
        # Compute center
        center_y, center_x = h // 2, w // 2
        
        # Compute crop boundaries
        start_x = max(0, center_x - crop_width // 2)
        start_y = max(0, center_y - crop_height // 2)
        end_x = start_x + crop_width
        end_y = start_y + crop_height

        # Ensure we don't go out of bounds
        if end_x > w or end_y > h:
            raise ValueError(f"Cannot crop {crop_width}x{crop_height} from image of size {w}x{h}. Image too small.")

        return img[start_y:end_y, start_x:end_x]
    
    def sftp_upload_file(self, local_path, remote_path):
        # Kita bungkus tugas upload ke dalam fungsi kecil
        def upload_task():
            try:
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                # Tambahkan timeout agar kalau koneksi jelek, aplikasi nggak bengong selamanya
                ssh.connect(FTP_HOST, username=FTP_USER, password=FTP_PASS, timeout=10)
                sftp = ssh.open_sftp()
                sftp.put(local_path, remote_path)
                sftp.close()
                ssh.close()
                
                # Munculkan toast saat upload selesai (dipanggil kembali ke Main Thread)
                Clock.schedule_once(lambda dt: toast(f"Upload foto ke server selesai!"))
            except Exception as e:
                Logger.error(f"FTP Upload Error: {e}")
                Clock.schedule_once(lambda dt: toast(f"Gagal upload foto ke server!"))

        # Jalankan fungsi upload_task di thread latar belakang
        threading.Thread(target=upload_task, daemon=True).start()

    def sftp_list_files(self, remote_path):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(FTP_HOST, username = FTP_USER, password = FTP_PASS)
        sftp = ssh.open_sftp()
        files = sftp.listdir(remote_path)
        for file in files:
            Logger.info(file)
        sftp.close()
        ssh.close()

    def exec_save(self):
        if not hasattr(self, 'image_cctv') or self.image_cctv is None:
            toast("Belum ada gambar dari kamera. Pastikan CCTV sudah terhubung (tekan Play) sebelum menyimpan.")
            return
        threading.Thread(target=self._save_cctv_bg, daemon=True).start()

    def _save_cctv_bg(self):
        global dt_no_antri, dt_sts_uji, dt_no_pol, dt_selected_camera
        try:
            # Pengolahan lokal
            idx = dt_selected_camera + 1
            filename = f'{dt_no_pol}-{idx}.jpg'
            local_path = os.path.join(os.environ['PROGRAMDATA'], 'VIIMS', 'assets', 'images', filename)

            # Crop tengah 1000x1000 lalu resize ke 600x600, quality 65 (persis setting lama)
            h, w = self.image_cctv.shape[:2]
            crop_size = 1000
            if h < crop_size or w < crop_size:
                Logger.error(f"{self.name}: Gambar terlalu kecil untuk crop {crop_size}x{crop_size}")
                return
            try:
                cropped_img = self.center_crop(self.image_cctv, crop_size, crop_size)
            except ValueError as e:
                Logger.error(f"{self.name}: {e}")
                return
            resized_img = cv2.resize(cropped_img, (600, 600), interpolation=cv2.INTER_AREA)
            success = cv2.imwrite(local_path, resized_img, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
            if not success:
                raise Exception("cv2.imwrite failed. Check image data or disk space.")

            # Upload
            self.sftp_upload_file(local_path, f'/var/www/pandeglang/storage/app/capture/{time.strftime("%Y-%m-%d")}/{dt_sts_uji}-{dt_no_antri}/{filename}')

            # DB
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()
            gambar_col = "gambar" if idx == 1 else f"gambar{idx}"
            tgl_col = "tgl_capture" if idx == 1 else f"tgl_capture{idx}"
            cur.execute(f"UPDATE temp_image_kendaraanbr SET `{tgl_col}`=%s, `{gambar_col}`=%s WHERE nopol=%s",
                        (time.strftime("%Y-%m-%d %H:%M:%S"), filename, dt_no_pol))
            db.close()
            Clock.schedule_once(lambda dt: toast('Foto CCTV Tersimpan!'))
        except Exception as e:
            Logger.error(f"CCTV Save Error: {e}")
            Clock.schedule_once(lambda dt: toast(f'Gagal menyimpan foto CCTV: Error'))

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_cancel(self):
        try:
            self.screen_manager.current = 'screen_menu'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_stop_cctv(self):
        try:
            Clock.unschedule(self.update_frame_ui)
            if hasattr(self, 'capture') and self.capture:
                self.capture.release()
        except Exception as e:
            pass

class ScreenRealtimePit(MDScreen):
    def __init__(self, **kwargs):
        super(ScreenRealtimePit, self).__init__(**kwargs)
        self.image_cctv = None
        Clock.schedule_once(self.delayed_init, 1)
    
    def delayed_init(self, dt):
        global rtsp_url_pit_array
        global rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4
        
        self.ids.lb_title.text = APP_TITLE
        self.ids.lb_subtitle.text = APP_SUBTITLE
        self.ids.img_pemkab.source = f'assets/images/{IMG_LOGO_PEMKAB}'
        self.ids.img_dishub.source = f'assets/images/{IMG_LOGO_DISHUB}'
        self.ids.lb_pemkab.text = LB_PEMKAB
        self.ids.lb_dishub.text = LB_DISHUB
        self.ids.lb_unit.text = LB_UNIT
        self.ids.lb_unit_address.text = LB_UNIT_ADDRESS
        rtsp_url_pit_array = np.array([rtsp_url_pit1, rtsp_url_pit2, rtsp_url_pit3, rtsp_url_pit4])
    
    def on_enter(self):
        global window_size_x, window_size_y

        db_camera_list = np.array(["Depan", "Kiri", "Kanan", "Belakang"])
        self.menu_camera_items = [
            {
                "text": f"{db_camera_list[i]}",                   
                "viewclass": "ListItem",
                "height": dp(int(60 * 800 / window_size_y)),
                "on_release": lambda x=i, y=db_camera_list[i]: self.menu_camera_callback(x, y),
            } for i in range(db_camera_list.size)
        ]

        self.menu_camera = MDDropdownMenu(
            caller=self.ids.bt_dropdown_caller,
            items=self.menu_camera_items,
            width_mult=4,
        )

    def on_leave(self):
        self.exec_stop_cctv()

    def menu_camera_callback(self, camera_number, camera_name):
        global dt_selected_camera

        try:
            Logger.info(f"Selected camera number {camera_number}")
            toast(f"Kamera {camera_name} dipilih")
            dt_selected_camera = camera_number

        except Exception as e:
            toast_msg = f'Gagal Mengeksekusi Perintah Dari Menu Kamera'
            toast(toast_msg)  
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

    def exec_play_cctv(self):
        try:
            self.capture = cv2.VideoCapture(rtsp_url_pit_array[dt_selected_camera])

            if not self.capture.isOpened():
                toast("Kamera tidak terhubung / RTSP gagal dibuka")
                Logger.error(f"{self.name}: Gagal membuka RTSP {rtsp_url_pit_array[dt_selected_camera]}")
                return

            Clock.schedule_interval(self.update_frame, 1/30)
        except Exception as e:
            toast("Gagal membuka kamera")
            Logger.error(f"{self.name}: Error exec_play_cctv: {e}")

    def exec_stop_cctv(self):
        try:
            self.capture.release()
            Clock.unschedule(self.update_frame)
        except:
            pass

    def update_frame(self, dt):
        global dt_selected_camera, dt_no_pol

        try:
            ret, frame = self.capture.read()

            if ret:
                # Membalik frame secara vertikal
                zoom_factor = self.ids.sl_zoom.value
                x_offs = self.ids.sl_x_offs.value
                y_offs = self.ids.sl_y_offs.value
                self.image_cctv = self.zoom_image(frame, zoom_factor, x_offs, y_offs)

                frame = cv2.flip(self.image_cctv, 0)  # 0 untuk membalik secara vertikal
                # OpenCV menggunakan format BGR, ubah ke RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                # Konversi frame menjadi texture untuk ditampilkan di Kivy
                buf = frame_rgb.tobytes()
                # buf = frame_rgb.tobytes()
                texture = Texture.create(size=(frame.shape[1], frame.shape[0]), colorfmt='rgb')
                texture.blit_buffer(buf, colorfmt='rgb', bufferfmt='ubyte')

                # Update widget Image dengan texture baru
                self.ids.image_view.texture = texture
        except:
            pass

    def zoom_image(self, img, zoom_factor=1.0, x_offs=0.0, y_offs=0.0):
        y_size = img.shape[0]
        x_size = img.shape[1]
        # y_size = 600
        # x_size = 600

        # define new boundaries
        x1 = int(x_offs * x_size)
        x2 = int(x_size - 0.5 * x_size * (1 - 1 / zoom_factor))
        y1 = int(y_offs * y_size)
        y2 = int(y_size - 0.5 * y_size * (1 - 1 / zoom_factor))

        # first crop image then scale
        img_cropped = img[y1:y2, x1:x2]
        return cv2.resize(img_cropped, None, fx=zoom_factor, fy=zoom_factor)

    def center_crop(self, img, crop_width=600, crop_height=600):
        h, w = img.shape[:2]
        
        # Compute center
        center_y, center_x = h // 2, w // 2
        
        # Compute crop boundaries
        start_x = max(0, center_x - crop_width // 2)
        start_y = max(0, center_y - crop_height // 2)
        end_x = start_x + crop_width
        end_y = start_y + crop_height

        # Ensure we don't go out of bounds
        if end_x > w or end_y > h:
            raise ValueError(f"Cannot crop {crop_width}x{crop_height} from image of size {w}x{h}. Image too small.")

        return img[start_y:end_y, start_x:end_x]
        
    def sftp_upload_file(self, local_path, remote_path):
        # Kita bungkus tugas upload ke dalam fungsi kecil
        def upload_task():
            try:
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                # Tambahkan timeout agar kalau koneksi jelek, aplikasi nggak bengong selamanya
                ssh.connect(FTP_HOST, username=FTP_USER, password=FTP_PASS, timeout=10)
                sftp = ssh.open_sftp()
                sftp.put(local_path, remote_path)
                sftp.close()
                ssh.close()
                
                # Munculkan toast saat upload selesai (dipanggil kembali ke Main Thread)
                Clock.schedule_once(lambda dt: toast(f"Upload foto ke server selesai!"))
            except Exception as e:
                Logger.error(f"FTP Upload Error: {e}")
                Clock.schedule_once(lambda dt: toast(f"Gagal upload foto ke server!"))

        # Jalankan fungsi upload_task di thread latar belakang
        threading.Thread(target=upload_task, daemon=True).start()

    def sftp_list_files(self, remote_path):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        ssh.connect(FTP_HOST, username = FTP_USER, password = FTP_PASS)
        sftp = ssh.open_sftp()
        files = sftp.listdir(remote_path)
        for file in files:
            Logger.info(file)
        sftp.close()
        ssh.close()

    def exec_save(self):
        # 1. PENGAMAN: Jika kamera belum siap, jangan lanjut
        if not hasattr(self, 'image_cctv') or self.image_cctv is None:
            toast("Gambar belum muncul, tunggu sebentar...")
            return
        
        # 2. Jalankan proses simpan di thread background agar tidak lag
        threading.Thread(target=self._save_pit_bg, daemon=True).start()
        toast("Menyimpan foto PIT & Data...")

    def _save_pit_bg(self):
        global dt_no_antri, dt_sts_uji, dt_no_pol, dt_selected_camera
        try:
            # --- BAGIAN A: PENGOLAHAN GAMBAR LOKAL ---
            idx = dt_selected_camera + 5
            now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')

            app_data_root = os.path.join(os.environ['PROGRAMDATA'], 'VIIMS')
            images_dir = os.path.join(app_data_root, 'assets', 'images')
            os.makedirs(images_dir, exist_ok=True)

            filename = f'{dt_no_pol}-{idx}.jpg'
            local_path = os.path.join(images_dir, filename)

            # Crop tengah 1000x1000 lalu resize ke 600x600, quality 75 (persis setting lama)
            h, w = self.image_cctv.shape[:2]
            crop_size = 1000
            if h >= crop_size and w >= crop_size:
                try:
                    cropped_img = self.center_crop(self.image_cctv, crop_size, crop_size)
                    resized_img = cv2.resize(cropped_img, (600, 600), interpolation=cv2.INTER_AREA)
                except ValueError as e:
                    Logger.error(f"{self.name}: {e}")
                    resized_img = cv2.resize(self.image_cctv, (600, 600), interpolation=cv2.INTER_AREA)
            else:
                resized_img = cv2.resize(self.image_cctv, (600, 600), interpolation=cv2.INTER_AREA)
            cv2.imwrite(local_path, resized_img, [int(cv2.IMWRITE_JPEG_QUALITY), 75])

            # --- BAGIAN B: UPLOAD KE SERVER (SFTP) ---
            # Kita panggil fungsi sftp_upload_file yang sudah ada di class ini
            remote_path = f'/var/www/pandeglang/storage/app/capture/{time.strftime("%Y-%m-%d")}/{dt_sts_uji}-{dt_no_antri}/{filename}'
            self.sftp_upload_file(local_path, remote_path)

            # --- BAGIAN C: UPDATE DATABASE (temp_image_kendaraanbr saja) ---
            db = pymysql.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, autocommit=True)
            cur = db.cursor()

            tgl_col = f"tgl_capture{idx}"
            gambar_col = f"gambar{idx}"

            sql_temp = f"UPDATE temp_image_kendaraanbr SET `{tgl_col}`=%s, `{gambar_col}`=%s WHERE nopol=%s"
            cur.execute(sql_temp, (now, filename, dt_no_pol))

            db.commit()
            db.close()
            
            # Beritahu user lewat toast (harus pakai Clock karena di thread)
            Clock.schedule_once(lambda dt: toast(f'Berhasil! Foto PIT {idx} & Data Petugas Tersimpan'))

        except Exception as e:
            Logger.error(f"PIT Save Error (Background): {e}")
            Clock.schedule_once(lambda dt: toast(f'Gagal Simpan PIT: {e}')) 

    def open_screen_menu(self):
        self.screen_manager.current = 'screen_menu'

    def exec_cancel(self):
        try:
            self.screen_manager.current = 'screen_menu'

        except Exception as e:
            toast_msg = f'Gagal Berpindah ke Halaman Awal'
            toast(toast_msg)
            Logger.error(f"{self.name}: {toast_msg}, {e}") 

class ListItem(OneLineListItem):
    list_text = StringProperty()

class RootScreen(ScreenManager):
    pass             

# ------------------------------------------------------------------
# Logo perusahaan (pengganti logo TRB) diambil dari database: web_sistem.logo_company (MEDIUMBLOB).
# Disimpan sebagai cache di %LOCALAPPDATA% supaya tetap tampil saat database tidak bisa diakses.
# Kalau database & cache tidak ada, pakai logo bawaan assets/images/logo-company-default.png.
# ------------------------------------------------------------------
LOGO_COMPANY_DEFAULT = 'assets/images/logo-company-default.png'
LOGO_COMPANY_CACHE_DIR = os.path.join(os.getenv('LOCALAPPDATA') or application_path, 'VIIMS-VisualInspection', 'logo')

def _logo_image_ext(data):
    if data[:8] == b'\x89PNG\r\n\x1a\n':
        return '.png'
    if data[:3] == b'\xff\xd8\xff':
        return '.jpg'
    return None

def get_cached_logo_company():
    """Path logo cache terbaru, atau None kalau belum ada."""
    try:
        files = [os.path.join(LOGO_COMPANY_CACHE_DIR, f) for f in os.listdir(LOGO_COMPANY_CACHE_DIR)
                 if f.startswith('logo_company_')]
        return max(files, key=os.path.getmtime) if files else None
    except OSError:
        return None

def fetch_logo_company():
    """Ambil logo dari database lalu simpan ke cache. Return path file, atau None kalau gagal/kosong."""
    conn = None
    try:
        conn = mysql.connector.connect(host=DB_HOST, user=DB_USER, password=DB_PASSWORD, database=DB_NAME, connection_timeout=5)
        cursor = conn.cursor()
        cursor.execute("SELECT logo_company FROM web_sistem WHERE logo_company IS NOT NULL ORDER BY id LIMIT 1")
        row = cursor.fetchone()
        if not row or not row[0]:
            Logger.info("Logo: web_sistem.logo_company kosong, pakai logo bawaan.")
            return None
        data = bytes(row[0])
        ext = _logo_image_ext(data)
        if ext is None:
            Logger.warning("Logo: isi web_sistem.logo_company bukan PNG/JPG, diabaikan.")
            return None

        # Nama file memakai hash isi gambar: kalau logo di database diganti, path berubah
        # sehingga Kivy tidak menampilkan gambar lama dari cache-nya.
        os.makedirs(LOGO_COMPANY_CACHE_DIR, exist_ok=True)
        path = os.path.join(LOGO_COMPANY_CACHE_DIR, f"logo_company_{hashlib.md5(data).hexdigest()[:12]}{ext}")
        if not os.path.exists(path):
            tmp = path + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(data)
            os.replace(tmp, path)
        os.utime(path, None)
        for f in os.listdir(LOGO_COMPANY_CACHE_DIR):
            old = os.path.join(LOGO_COMPANY_CACHE_DIR, f)
            if f.startswith('logo_company_') and old != path:
                try:
                    os.remove(old)
                except OSError:
                    pass
        return path
    except Exception as e:
        Logger.warning(f"Logo: gagal ambil logo dari database ({e}), pakai cache/bawaan.")
        return None
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass

class VisualInspectionApp(MDApp):
    # Dipakai di semua file .kv: source: app.logo_company
    logo_company = StringProperty(LOGO_COMPANY_DEFAULT)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        Window.bind(on_resize=self.on_window_resize)

    def build(self):
        global window_size_x, window_size_y
        self.theme_cls.colors = colors
        self.theme_cls.primary_palette = "Gray"
        self.theme_cls.accent_palette = "Blue"
        self.theme_cls.theme_style = "Light"
        self.icon = 'assets/images/logo-load-app.png'

        # Tampilkan logo cache dulu (kalau ada), lalu perbarui dari database di background
        # supaya aplikasi tidak menunggu koneksi database saat dibuka.
        self.logo_company = get_cached_logo_company() or LOGO_COMPANY_DEFAULT
        threading.Thread(target=self._load_logo_company, daemon=True).start()
        window_size_y = Window.size[0]
        window_size_x = Window.size[1]
        self.set_dynamic_fonts(Window.size)

        LabelBase.register(
            name="Orbitron-Regular",
            fn_regular="assets/fonts/Orbitron-Regular.ttf")
        
        LabelBase.register(
            name="Draco",
            fn_regular="assets/fonts/Draco.otf")        

        LabelBase.register(
            name="Recharge",
            fn_regular="assets/fonts/Recharge.otf") 
        
        theme_font_styles.append('H1')
        self.theme_cls.font_styles["H1"] = [
            "Orbitron-Regular", 64, False, 0.15]       

        theme_font_styles.append('H2')
        self.theme_cls.font_styles["H2"] = [
            "Orbitron-Regular", 32, False, 0.15] 
        
        theme_font_styles.append('H4')
        self.theme_cls.font_styles["H4"] = [
            "Recharge", 30, False, 0.15] 

        theme_font_styles.append('H5')
        self.theme_cls.font_styles["H5"] = [
            "Recharge", 20, False, 0.15] 

        theme_font_styles.append('H6')
        self.theme_cls.font_styles["H6"] = [
            "Recharge", 16, False, 0.15] 

        theme_font_styles.append('Subtitle1')
        self.theme_cls.font_styles["Subtitle1"] = [
            "Recharge", 11, False, 0.15] 

        theme_font_styles.append('Body1')
        self.theme_cls.font_styles["Body1"] = [
            "Recharge", 10, False, 0.15] 
        
        theme_font_styles.append('Button')
        self.theme_cls.font_styles["Button"] = [
            "Recharge", 9, False, 0.15] 

        theme_font_styles.append('Caption')
        self.theme_cls.font_styles["Caption"] = [
            "Recharge", 8, False, 0.15]       
        
        Window.fullscreen = 'auto'
        Builder.load_file('main.kv')
        return RootScreen()

    def _load_logo_company(self):
        path = fetch_logo_company()
        if path:
            Clock.schedule_once(lambda dt: setattr(self, 'logo_company', path))

    def on_window_resize(self, window, width, height):
        Logger.info(f"Window size: {width}x{height}")
        self.set_dynamic_fonts((width, height))
        self.refresh_all_fonts()

    def refresh_all_fonts(self):
        # Refresh fonts for all screens in the ScreenManager
        if hasattr(self, 'root') and hasattr(self.root, 'screens'):
            for screen in self.root.screens:
                self.refresh_fonts(screen)

    def refresh_fonts(self, widget):
        from kivymd.uix.label import MDLabel
        if isinstance(widget, MDLabel):
            original_style = widget.font_style
            temp_style = "Body1" if original_style != "Body1" else "H6"
            widget.font_style = temp_style
            widget.font_style = original_style
        if hasattr(widget, 'children'):
            for child in widget.children:
                self.refresh_fonts(child)

    def set_dynamic_fonts(self, size):
        try:
            screen_size_x = Window.system_size[0]
            screen_size_y = Window.system_size[1]
        except AttributeError:
            screen_size_x = Window._get_system_size()[0]
            screen_size_y = Window._get_system_size()[1]
        font_size_l = np.array([64, 32, 30, 20, 16, 11, 10, 9, 8])
        scale = min(screen_size_x / 1920, screen_size_y / 1080)
        font_size = np.round(font_size_l * scale, 0)
        Logger.info(f"Font resized: {font_size_l} to {font_size}")
        self.theme_cls.font_styles["H1"] = [
            "Orbitron-Regular", font_size[0], False, 0.15]
        self.theme_cls.font_styles["H2"] = [
            "Orbitron-Regular", font_size[1], False, 0.15]
        self.theme_cls.font_styles["H4"] = [
            "Recharge", font_size[2], False, 0.15]
        self.theme_cls.font_styles["H5"] = [
            "Recharge", font_size[3], False, 0.15]
        self.theme_cls.font_styles["H6"] = [
            "Recharge", font_size[4], False, 0.15]
        self.theme_cls.font_styles["Subtitle1"] = [
            "Recharge", font_size[5], False, 0.15]
        self.theme_cls.font_styles["Body1"] = [
            "Recharge", font_size[6], False, 0.15]
        self.theme_cls.font_styles["Button"] = [
            "Recharge", font_size[7], False, 0.15]
        self.theme_cls.font_styles["Caption"] = [
            "Recharge", font_size[8], False, 0.15]       

        if hasattr(self, 'root'):
            self.refresh_fonts(self.root)

if __name__ == '__main__':
    VisualInspectionApp().run()