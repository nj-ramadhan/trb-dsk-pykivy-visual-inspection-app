# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

datas = []
binaries = []
hiddenimports = ['pymysql']
tmp_ret = collect_all('kivymd')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]

# mysql-connector (C extension) memuat plugin autentikasi (mysql_native_password.dll, dll.)
# dari <folder _mysql_connector.pyd>/mysql/vendor/plugin. PyInstaller tidak menyalinnya
# otomatis, tanpa ini koneksi database di exe gagal: error 2059 "Authentication plugin
# 'mysql_native_password' cannot be loaded".
import os, mysql
_mysql_vendor = os.path.join(list(mysql.__path__)[0], 'vendor')
for _root, _dirs, _files in os.walk(_mysql_vendor):
    for _f in _files:
        if _f.lower().endswith('.dll'):
            binaries.append((os.path.join(_root, _f),
                             os.path.join('mysql', 'vendor', os.path.relpath(_root, _mysql_vendor))))


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='TRB-VIIMS-VisualInspectionApp-Pandeglang',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['release\\Application Folder\\assets\\images\\logo-visual-app.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='TRB-VIIMS-VisualInspectionApp-Pandeglang',
)
