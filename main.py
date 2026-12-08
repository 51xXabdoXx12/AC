"""ClipCutter - non-destructive clip trimming & silence removal (Python + FFmpeg)

Timeline items are lists:  clip = [src_in, src_out, 0]   gap = [0.0, length, 1]
"""
import ctypes, glob, hashlib, math, os, platform, shutil, subprocess, sys, tempfile, time
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.ffmpeg*=false")   # hide harmless FFmpeg/MFT log noise
import numpy as np
from PySide6.QtCore import Qt, QUrl, QRectF, QPointF, QLineF, QRect, Signal, QTimer, QProcess, QThread, QLocale, QSettings
from PySide6.QtGui import QPainter, QColor, QPen, QPolygonF, QKeySequence, QShortcut, QIcon
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
                               QFileDialog, QScrollArea, QSlider, QLabel, QMenu, QDoubleSpinBox, QInputDialog,
                               QMessageBox, QStackedLayout, QButtonGroup, QComboBox, QToolButton, QCheckBox, QFrame, QStyle, QSizePolicy,
                              QDialog, QDialogButtonBox, QListWidget, QListWidgetItem, QProgressBar, QProgressDialog, QLineEdit)
import json, re
from datetime import datetime
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaMetaData
from PySide6.QtMultimediaWidgets import QVideoWidget
# ------------------------------------------------------------ language (Arabic by default, English optional)
LANG = "ar"
try: LANG = str(QSettings("ملخصين الجدد", "ملخصين الجدد").value("lang", "ar"))
except Exception: pass
DIR_RTL = Qt.RightToLeft if LANG == "ar" else Qt.LeftToRight     # layout direction follows the language
EN = {
    "لا توجد تحديثات متوفرة.\nأنت تستخدم أحدث إصدار ({0}).": "No updates are available.\nYou are using the latest version ({0}).",
    "يوجد إصدار جديد {0}.\n": "A new version {0} is available.\n",
    "التحديث التلقائي يشتغل بنسخة الـ exe فقط.": "Automatic update works only with the .exe version.",
    "مجلد البرنامج محمي (مثلاً Program Files)، شغّل البرنامج كمسؤول أو حدّثه يدوياً.": "The program folder is protected (for example Program Files). Run the program as administrator or update it manually.",
    "ما في مساحة كافية في مجلد الـ Temp للتحديث.": "Not enough free space in the temp folder for the update.",
    "يوجد تصدير قيد التنفيذ الآن.": "An export is running now.",
    "المعاينة السلسة قيد التجهيز الآن.": "The smooth preview is being built now.",
    "يتم تحميل ملف الآن.": "A file is loading now.",
    "\nحاول التحديث بعد أن ينتهي.": "\nTry updating after it finishes.",
    "تنزيل FFmpeg": "Download FFmpeg",
    "دا ينزّل FFmpeg رسمياً من Windows Package Manager (winget)…\nلا تسكّر النافذة، ممكن ياخذ دقيقة أو دقيقتين.": "Downloading FFmpeg officially from the Windows Package Manager (winget)…\nDon't close this window; it may take a minute or two.",
    "جاري التحضير…": "Preparing…",
    "إلغاء": "Cancel",
    " و ": " and ",
    "FFmpeg ناقص": "FFmpeg missing",
    "البرنامج يحتاج FFmpeg ({0}).\nنصّبه من مدير الحزم:\n    macOS:  brew install ffmpeg\n    Linux:  sudo apt install ffmpeg": "The program needs FFmpeg ({0}).\nInstall it from your package manager:\n    macOS:  brew install ffmpeg\n    Linux:  sudo apt install ffmpeg",
    "البرنامج يحتاج {0} وما لكيت winget بجهازك.\nحدّث «App Installer» من متجر Microsoft، أو نزّل FFmpeg يدوياً وضيفه لـ PATH:\nhttps://www.gyan.dev/ffmpeg/builds/": "The program needs {0} and winget is not available on this computer.\nUpdate \"App Installer\" from the Microsoft Store, or download FFmpeg manually and add it to PATH:\nhttps://www.gyan.dev/ffmpeg/builds/",
    "يحتاج البرنامج إلى {0} ليعمل.\nهل تريد تنزيله تلقائياً من winget (المصدر الرسمي لويندوز)؟": "The program needs {0} to work.\nDo you want it downloaded automatically from winget (Windows' official source)?",
    "لم تكتمل عملية التنزيل.\nيمكنك تنزيله يدوياً من CMD:\n\n    winget install Gyan.FFmpeg\n\nثم أعد تشغيل البرنامج.": "The download did not finish.\nYou can install it yourself from CMD:\n\n    winget install Gyan.FFmpeg\n\nThen restart the program.",
    "✔ تم تنزيل FFmpeg وصار البرنامج جاهز.": "✔ FFmpeg downloaded. The program is ready.",
    "ملف التحديث غير مكتمل على الخادم أو تالف (sha256).": "The update file is not fully ready on the server, or it is corrupt (sha256).",
    "الملف لسه يتجهز بالسيرفر… إعادة المحاولة ({0}/{1})": "The file is still being prepared on the server… retrying ({0}/{1})",
    "دا يجهّز الملفات…": "Preparing files…",
    "فشل التنزيل": "Download failed",
    "مسار غير آمن داخل ملف التحديث: ": "Unsafe path inside the update file: ",
    "الأصلية (بدون تغيير)": "Original (no change)",
    "MP4 - H.264 (توافق عام)": "MP4 - H.264 (wide compatibility)",
    "MP4 - H.265 (حجم أصغر)": "MP4 - H.265 (smaller size)",
    "صوت فقط - M4A (AAC)": "Audio only - M4A (AAC)",
    "صوت فقط - MP3": "Audio only - MP3",
    "Ctrl+Z  تراجع\nCtrl+Shift+Z  إعادة\nCtrl+A  تحديد الكل\nCtrl+C / Ctrl+X / Ctrl+V  نسخ / قص / لصق عند المؤشر\nCtrl+S  حفظ      Ctrl+O  فتح\nCtrl+G  الانتقال إلى وقت\nLeft / Right  خطوة إطار      Shift+Left / Shift+Right  25 إطار\nCtrl+Left / Ctrl+Right  ضبط 1 ملّي ثانية\nCtrl+Shift+Left / Ctrl+Shift+Right  ضبط 10 ملّي ثانية\nHome / End  بداية / نهاية الخط الزمني\nCtrl+=  تكبير الخط الزمني      Ctrl+-  تصغير الخط الزمني\n": "Ctrl+Z  Undo\nCtrl+Shift+Z  Redo\nCtrl+A  Select all\nCtrl+C / Ctrl+X / Ctrl+V  Copy / Cut / Paste at playhead\nCtrl+S  Save      Ctrl+O  Open\nCtrl+G  Go to time\nLeft / Right  Frame step      Shift+Left / Shift+Right  25 frames\nCtrl+Left / Ctrl+Right  Nudge 1 ms\nCtrl+Shift+Left / Ctrl+Shift+Right  Nudge 10 ms\nHome / End  Start / end of timeline\nCtrl+=  Zoom in timeline      Ctrl+-  Zoom out timeline\n",
    "مشروع": "Project",
    "ما لكيت FFmpeg. نزّله وضيفه لـ PATH.": "I couldn't find FFmpeg. Download it and add it to PATH.",
    "حدّد مقطع أولاً حتى تنسخه.": "Select a clip first to copy it.",
    "✔ تم نسخ {0} مقطع - حط المؤشر بأي مكان واضغط Ctrl+V": "✔ Copied {0} clip(s) - put the playhead anywhere and press Ctrl+V",
    "لا يمكن قطع كل المقاطع - يجب أن يبقى مقطع واحد على الأقل.": "Can't cut all clips - at least one clip must remain.",
    "✔ تم قص {0} مقطع - حط المؤشر بأي مكان واضغط Ctrl+V": "✔ Cut {0} clip(s) - put the playhead anywhere and press Ctrl+V",
    "ما في شي منسوخ. حدّد مقطع واضغط Ctrl+C أو Ctrl+X.": "Nothing is copied. Select a clip and press Ctrl+C or Ctrl+X.",
    "✔ تم لصق {0} مقطع": "✔ Pasted {0} clip(s)",
    "رجّع كل المحذوف ({0:.3f} ثانية)": "Restore all removed ({0:.3f} s)",
    "رجّع ثانية بعد المقطع السابق": "Restore 1 second after the previous clip",
    "رجّع ثانية قبل المقطع الجاي": "Restore 1 second before the next clip",
    "رجّع مقدار مخصّص…": "Restore custom amount…",
    "استرجاع": "Restore",
    "الثواني (بعد المقطع السابق):": "Seconds (after the previous clip):",
    "شيل الفراغ (E)": "Remove gap (E)",
    "نسخ  (Ctrl+C)": "Copy  (Ctrl+C)",
    "نسخ المحدد ({0} مقاطع)  (Ctrl+C)": "Copy selection ({0} clips)  (Ctrl+C)",
    "كات  (Ctrl+X)": "Cut  (Ctrl+X)",
    "كات للمحدد ({0} مقاطع)  (Ctrl+X)": "Cut selection ({0} clips)  (Ctrl+X)",
    "قص هنا": "Cut here",
    "حذف المقطع": "Delete clip",
    "حذف المحدد ({0} مقاطع)": "Delete selection ({0} clips)",
    "تصدير هذا المقطع لحاله": "Export this clip alone",
    "تصدير المحدد ({0} مقاطع)": "Export selection ({0} clips)",
    "لصق هنا ({0} مقطع)": "Paste here ({0} clips)",
    "التسلسل": "Timeline",
    "اسحب وأفلت ملف فيديو أو صوت هنا\nأو اضغط «فتح»": "Drag and drop a video or audio file here\nor press \"Open\"",
    "أعلى = أشد (يحذف أكثر). أقل = يخلّي أكثر.": "Higher = stricter (removes more). Lower = keeps more.",
    "حد الصمت": "Silence threshold",
    "حد الكلام": "Speech threshold",
    "يعمل على المقاطع المحددة، وإذا لم يكن هناك تحديد يعمل على كل المقاطع.\nShift + اسحب من مكان فارغ لرسم مربع تحديد، واسحب المقطع لتحريكه.": "Applies to the selected clips, or to all clips if nothing is selected.\nShift + drag from an empty area to draw a selection box, and drag a clip to move it.",
    "✂  شيل الصمت": "✂  Remove silence",
    "يُطبَّق على المقاطع المحددة، أو على كل المقاطع إذا لم يكن هناك تحديد": "Applies to the selected clips, or to all clips if nothing is selected",
    "إزالة الصمت": "Remove silence",
    "📂  فتح ملف": "📂  Open file",
    "المحرّك": "Engine",
    "أقل مدة صمت": "Minimum silence length",
    "هامش قبل/بعد": "Margin before/after",
    "💾  تصدير المحدد فقط": "💾  Export selection only",
    "يصدّر المقاطع المحددة بس، بدل كل الفيديو": "Exports only the selected clips, not the whole video",
    "💾  تصدير الكل": "💾  Export all",
    "⛔  إلغاء التصدير": "⛔  Cancel export",
    "مراقب المشروع": "Project monitor",
    "تشغيل / إيقاف مؤقت (Space)": "Play / Pause (Space)",
    "معاينة سلسة (بروكسي)": "Smooth preview (proxy)",
    "للبداية (Home)": "To start (Home)",
    "إطار للخلف (←)": "Back one frame (←)",
    "إطار للأمام (→)": "Forward one frame (→)",
    "للنهاية (End)": "To end (End)",
    "فتح…": "Open…",
    "تصدير…": "Export…",
    "سدّ كل الفراغات (Shift+E)": "Close all gaps (Shift+E)",
    "ملائمة الخط الزمني": "Fit timeline",
    "الوضع العادي": "Normal mode",
    "وضع الإزاحة (Ripple)": "Ripple mode",
    "أداة التحديد (V)": "Selection tool (V)",
    "أداة الشفرة (X)": "Razor tool (X)",
    "🔗 مربوط": "🔗 Linked",
    "ربط / فصل الفيديو والصوت": "Link / unlink video and audio",
    "قص (F)": "Cut (F)",
    "قص عند المؤشر (F / S)": "Cut at playhead (F / S)",
    "حذف": "Delete",
    "حذف المحدد (Del)": "Delete selection (Del)",
    "يحذف الفراغ الفارغ (E)": "Removes the empty gap (E)",
    "تراجع (Ctrl+Z)": "Undo (Ctrl+Z)",
    "إعادة (Ctrl+Shift+Z)": "Redo (Ctrl+Shift+Z)",
    "تكبير": "Zoom in",
    "ملائمة": "Fit",
    "ملائمة الخط الزمني للشاشة": "Fit timeline to screen",
    "جاهز": "Ready",
    "الخط الزمني": "Timeline",
    "ملف": "File",
    "حفظ  (Ctrl+S)": "Save  (Ctrl+S)",
    "حفظ باسم…": "Save as…",
    "فتح…  (Ctrl+O)": "Open…  (Ctrl+O)",
    "إضافة فيديو للمشروع…": "Add video to project…",
    "تصدير المحدد فقط…": "Export selection only…",
    "إزالة ملف من المشروع…": "Remove file from project…",
    "اختصارات لوحة المفاتيح": "Keyboard shortcuts",
    "خروج": "Quit",
    "تحرير": "Edit",
    "تراجع  (Ctrl+Z)": "Undo  (Ctrl+Z)",
    "إعادة  (Ctrl+Shift+Z)": "Redo  (Ctrl+Shift+Z)",
    "لصق عند المؤشر  (Ctrl+V)": "Paste at playhead  (Ctrl+V)",
    "تحديد الكل  (Ctrl+A)": "Select all  (Ctrl+A)",
    "قص عند المؤشر  (F)": "Cut at playhead  (F)",
    "حذف  (Del)": "Delete  (Del)",
    "شيل الفراغ  (E)": "Remove gap  (E)",
    "سدّ كل الفراغات  (Shift+E)": "Close all gaps  (Shift+E)",
    "عرض": "View",
    "اذهب إلى وقت…  (Ctrl+G)": "Go to time…  (Ctrl+G)",
    "تكبير  (Ctrl+=)": "Zoom in  (Ctrl+=)",
    "تصغير  (Ctrl+-)": "Zoom out  (Ctrl+-)",
    "شيل الصمت": "Remove silence",
    "مساعدة": "Help",
    "التحقق من التحديثات": "Check for updates",
    "حول البرنامج": "About",
    "اذهب إلى وقت": "Go to time",
    "اكتب الوقت (مثال: 83.456 أو 1:23.456 أو 0:01:23.456):": "Enter the time (e.g. 83.456, 1:23.456 or 0:01:23.456):",
    "صيغة الوقت غير صحيحة.": "Invalid time format.",
    "Space  ←  تشغيل / إيقاف مؤقت\nF أو S  ←  قص عند المؤشر\nX  ←  أداة الشفرة\nV  ←  أداة التحديد\nDel  ←  حذف المحدد\nE  ←  شيل الفراغ\nShift+E  ←  سدّ كل الفراغات\nCtrl+Z / Ctrl+Shift+Z  ←  تراجع / إعادة\nCtrl+C  ←  نسخ المحدد\nCtrl+X  ←  كات (قص للحافظة)\nCtrl+V  ←  لصق عند المؤشر (أو كليك يمين ← لصق هنا)\nCtrl+A  ←  تحديد الكل\nShift + اسحب من مكان فاضي  ←  مربع تحديد (مثل سطح المكتب)\nCtrl+Shift + اسحب  ←  إضافة للتحديد الموجود\nShift + ضغط  ←  تحديد مجموعة مقاطع مرة وحدة\nCtrl + ضغط  ←  إضافة / إزالة مقطع من التحديد\nاسحب أي مقطع (أو المجموعة المحددة)  ←  تحريكه لأي مكان، والفراغ ينعمل تلقائي\n← →  ←  إطار بإطار  (Shift = 25 إطار)\nHome / End  ←  للبداية / للنهاية\nCtrl + ← →  ←  حركة بالملي ثانية (Shift = 10 ملي)\nCtrl+G  ←  اذهب لوقت بالضبط\nCtrl + عجلة الماوس  ←  تكبير / تصغير\n\nدوس على أي مكان بالخط الزمني حتى يروح المؤشر له، وبعدها اضغط F للقص.": "Space  ←  Play / Pause\nF or S  ←  Cut at playhead\nX  ←  Razor tool\nV  ←  Selection tool\nDel  ←  Delete selection\nE  ←  Remove gap\nShift+E  ←  Close all gaps\nCtrl+Z / Ctrl+Shift+Z  ←  Undo / Redo\nCtrl+C  ←  Copy selection\nCtrl+X  ←  Cut (to clipboard)\nCtrl+V  ←  Paste at playhead (or right-click ← Paste here)\nCtrl+A  ←  Select all\nShift + drag from an empty area  ←  Selection box (like a desktop)\nCtrl+Shift + drag  ←  Add to the current selection\nShift + click  ←  Select a group of clips at once\nCtrl + click  ←  Add / remove a clip from the selection\nDrag any clip (or the selected group)  ←  Move it anywhere; the gap is closed automatically\n← →  ←  Frame by frame  (Shift = 25 frames)\nHome / End  ←  Start / end\nCtrl + ← →  ←  Milliseconds (Shift = 10 ms)\nCtrl+G  ←  Go to an exact time\nCtrl + mouse wheel  ←  Zoom in / out\n\nClick anywhere on the timeline to move the playhead there, then press F to cut.",
    "التحديث": "Update",
    "التحديث التلقائي غير مفعّل في هذه النسخة.": "Automatic updates are not enabled in this version.",
    "تعذر التحقق من التحديثات:\n": "Could not check for updates:\n",
    "أنت على آخر إصدار ({0}).": "You are on the latest version ({0}).",
    "الإصدار {0} اننشر، بس ملفه لسه يتجهز بالسيرفر (ياخذ كم دقيقة).\nجرّب مرة ثانية بعد شوي.": "Version {0} is out, but its file is still being prepared on the server (this can take a few minutes).\nPlease try again shortly.",
    "يوجد إصدار جديد {0}.\nالتحديث التلقائي يشتغل بنسخة الـ exe فقط.": "New version {0} is available.\nAutomatic updates only work with the exe version.",
    "يتوفر إصدار جديد {0} (الإصدار الحالي {1}).\n": "New version {0} is available (you have {1}).\n",
    "\nما الجديد:\n{0}\n": "\nWhat's new:\n{0}\n",
    "\nهل تريد التحديث الآن؟ سيُغلق البرنامج ويُعاد فتحه تلقائياً بعد التحديث.": "\nDo you want to update now? The program will close and reopen after the update.",
    "تحديث جديد": "New update",
    "توجد تعديلات غير محفوظة. احفظ المشروع أولاً (Ctrl+S) ثم حدّث.": "You have unsaved changes. Save the project first (Ctrl+S), then update.",
    "دا ينزّل التحديث…": "Downloading update…",
    "فشل تنزيل التحديث:\n{0}": "Update download failed:\n{0}",
    "تعذر تشغيل المحدّث:\n{0}": "Could not start the updater:\n{0}",
    "ClipCutter {0}\nقص المقاطع وإزالة الصمت بدون ما تخرب الأصل.\nيشتغل بـ Python + FFmpeg + Silero VAD (اختياري).": "ClipCutter {0}\nCut clips and remove silence without damaging the original.\nRuns on Python + FFmpeg + Silero VAD (optional).",
    "فتح ملف": "Open file",
    "وسائط (*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.flac)": "Media (*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.flac)",
    "إزالة ملف": "Remove file",
    "ما يمكن إزالة الملف الأول (هو أساس المشروع).": "The first file cannot be removed (it is the base of the project).",
    "إزالة ملف من المشروع": "Remove file from project",
    "اختر الملف (تنحذف مقاطعه من الخط الزمني):": "Choose the file (its clips will be removed from the timeline):",
    "✔ انحذف {0} من المشروع": "✔ Removed {0} from the project",
    "دا يحمّل {0} …": "Loading {0} …",
    "خطأ": "Error",
    "ما كدرت أقرأ أي صوت من هذا الملف.": "Could not read any audio from this file.",
    "دا يبني نسخة المعاينة… 0%": "Building smooth preview… 0%",
    "دا يبني نسخة المعاينة… {0}%": "Building smooth preview… {0}%",
    "بدون بروكسي (يستخدم الملف الأصلي)": "No proxy (using the original file)",
    "بدون بروكسي: {0}": "No proxy: {0}",
    "✔ المعاينة السلسة جاهزة": "✔ Smooth preview ready",
    "انتظر حتى تنتهي المعاينة السلسة، ثم اقطع الصمت.": "Wait for the smooth preview to finish, then remove silence.",
    "افتح ملف أول.": "Open a file first.",
    "المحرّك الذكي": "Speech engine",
    "ثبّت مكتبة الذكاء الاصطناعي أولاً:\n\n    pip install onnxruntime\n\nثم اضغط الزر مرة أخرى.": "Install the AI library first:\n\n    pip install onnxruntime\n\nThen press the button again.",
    "موديل Silero VAD": "Silero VAD model",
    "نموذج Silero VAD (حوالي 2 ميغابايت) غير موجود.\nهل تريد تنزيله الآن؟ (يحتاج اتصالاً بالإنترنت مرة واحدة فقط)": "The Silero VAD model (about 2 MB) is missing.\nDo you want to download it now? (needs internet once only)",
    "{0}\n\nنزّل silero_vad.onnx يدوي وخليه بمجلد 'models' جنب main.py.": "{0}\n\nDownload silero_vad.onnx manually and put it in a 'models' folder next to main.py.",
    "دا يحلل الكلام بالذكاء الاصطناعي… 0%": "Detecting speech with AI… 0%",
    "دا يحلل الكلام بالذكاء الاصطناعي… {0}%": "Detecting speech with AI… {0}%",
    "خطأ بالمحرّك الذكي": "Speech engine error",
    "لا يوجد كلام مسموع. خفّض حد الكلام (أو حد الصمت).": "No speech detected. Lower the speech threshold (or the silence threshold).",
    "لا يمكن تنفيذ أي إجراء (المسار مقفل، أو سيُزال كل شيء).": "Nothing to do (the path is locked, or everything would be removed).",
    "انشال الصمت من {0} مقطع": "Silence removed from {0} clip(s)",
    " (المحدد)": " (selected)",
    " (كل المقاطع)": " (all clips)",
    "⛓ غير مربوط": "⛓ Unlinked",
    "إضافة فيديو للمشروع": "Add video to project",
    "دا يضيف {0} …": "Adding {0} …",
    "✔ انضاف {0} للمشروع": "✔ Added {0} to the project",
    "النتيجة: {0:.1f} ث من {1:.1f} ث   |   دقة القص: 1 ملي ثانية": "Result: {0:.1f} s of {1:.1f} s   |   Cut precision: 1 ms",
    "إعدادات التصدير": "Export settings",
    "عنوان المقطع :": "Clip title:",
    "نوع الملف:": "File type:",
    "  (غير متوفر في نسخة FFmpeg المثبتة لديك)": "  (not available in your FFmpeg build)",
    "جودة الفيديو (الدقة):": "Video quality (resolution):",
    "دقة الفيديو الأصلي: {0}×{1}": "Original resolution: {0}×{1}",
    "⚠ هذي الدقة أعلى من الأصلية: الفيديو ينكبّر بدون تحسين حقيقي، والملف يصير أكبر وأبطأ.": "⚠ This resolution is higher than the original: the video is upscaled with no real gain, and the file becomes bigger and slower.",
    "تصدير": "Export",
    "مجلد التصدير (يتحفظ للمشروع)": "Export folder (saved with the project)",
    "تصدير المحدد": "Export selection",
    "حدّد مقطع أو أكثر أول (دوس عليه، أو Shift + اسحب بمكان فاضي).": "Select one or more clips first (click them, or Shift + drag on an empty area).",
    "يوجد تصدير قيد التنفيذ الآن، انتظر حتى ينتهي أو ألغِه.": "An export is already running. Wait for it to finish or cancel it.",
    "التصدير": "Export",
    "هذا الملف ما فيه فيديو. اختر صيغة «صوت فقط».": "This file has no video. Choose \"Audio only\".",
    "هذا الملف ما فيه صوت.": "This file has no audio.",
    "✅ اكتمل التصدير ({0} ملف) - {1}": "✅ Export finished ({0} files) - {1}",
    "❌ ما فيه شي ينصدّر (المقاطع فارغة).": "❌ Nothing to export (the clips are empty).",
    "دا يصدّر ({0}/{1}) 0%": "Exporting ({0}/{1}) 0%",
    "❌ تعذر تشغيل FFmpeg، تأكد من إضافته إلى PATH.": "❌ Could not start FFmpeg. Make sure it is in PATH.",
    "دا يصدّر ({0}/{1}) {2}%": "Exporting ({0}/{1}) {2}%",
    "تم إلغاء التصدير.": "Export cancelled.",
    "❌ فشل التصدير: ": "❌ Export failed: ",
    "❌ تعذر حفظ الملف: {0}": "❌ Could not save the file: {0}",
    "✔ تم حفظ المشروع": "✔ Project saved",
    "حفظ المشروع": "Save project",
    "اسم المشروع:": "Project name:",
    "تعذر قراءة الصوت من ملف المشروع.": "Could not read audio from the project file.",
    "المشروع": "Project",
    "ملفات مفقودة من المشروع:\n": "Some files are missing from the project:\n",
    "تعذر فتح المشروع:\n{0}": "Could not open the project:\n{0}",
    "ملف الفيديو الأصلي لهذا المشروع غير موجود في المكان نفسه.": "The original video for this project is not in the same place.",
    "ClipCutter - المشاريع": "ClipCutter - Projects",
    "اختر مشروعاً محفوظاً، أو ابدأ مشروعاً جديداً:": "Choose a saved project, or start a new one:",
    "فتح المشروع": "Open project",
    "حذف المشروع": "Delete project",
    "فيديو جديد…": "New video…",
    "إغلاق": "Close",
    "تحذف المشروع نهائياً؟": "Delete this project permanently?",
}
_QT_TR = None
def install_qt_translator(app, code):
    global _QT_TR
    if _QT_TR is not None:
        app.removeTranslator(_QT_TR); _QT_TR = None
    if code != "ar": return
    try:
        from PySide6.QtCore import QTranslator, QLibraryInfo
        _QT_TR = QTranslator()
        if _QT_TR.load("qtbase_ar", QLibraryInfo.path(QLibraryInfo.TranslationsPath)): app.installTranslator(_QT_TR)
        else: _QT_TR = None
    except Exception: _QT_TR = None

def T(s):
    """Text shown to the user: Arabic as written, or its English translation when the language is English."""
    return EN.get(s, s) if LANG == "en" else s


HERE = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):                              # packaged: the install folder may be read-only (Program Files)
    DATA_DIR = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "ملخصين الجدد")
else:
    DATA_DIR = HERE
if getattr(sys, "frozen", False):                              # packaged .exe: use the ffmpeg shipped inside it
    os.environ["PATH"] = sys._MEIPASS + os.pathsep + os.environ.get("PATH", "")
SR = 16000
PLAYING = QMediaPlayer.PlaybackState.PlayingState
LEAD = 0.03            # swap players this many seconds before a clip ends

def detect_speech(x, sr, thr_db, min_sil, pad):
    """Returns [(start, end), ...] in seconds with 1 ms resolution (energy over a sliding 3 ms window)."""
    x = np.asarray(x, dtype=np.float32)
    hop = max(1, sr // 1000)                                       # 1 ms
    n = len(x) // hop
    if n < 6: return []
    e = (x[:n * hop] ** 2).reshape(n, hop).mean(1)
    k = 3
    c = np.cumsum(np.concatenate(([0.0], e)), dtype=np.float64)
    sm = np.pad((c[k:] - c[:-k]) / k, (k // 2, k - 1 - k // 2), mode="edge")
    idx = np.flatnonzero(sm > 10 ** (thr_db / 10))
    if len(idx) == 0: return []
    gap = max(1, int(round(min_sil * 1000)))
    br = np.flatnonzero(np.diff(idx) > gap)
    starts = idx[np.concatenate(([0], br + 1))].tolist(); ends = (idx[np.concatenate((br, [len(idx) - 1]))] + 1).tolist()
    total, out = len(x) / sr, []
    for a, b in zip(starts, ends):
        a, b = max(0.0, a / 1000 - pad), min(total, b / 1000 + pad)
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in out]

def parse_time(txt):
    """'83.456' | '1:23.456' | '0:01:23.456' (also Arabic digits) -> seconds, or None."""
    txt = txt.strip().translate(str.maketrans("٠١٢٣٤٥٦٧٨٩٫،", "0123456789..")).replace(",", ".")
    try:
        t = 0.0
        for p in txt.split(":"): t = t * 60 + float(p)
        return t if t >= 0 else None
    except ValueError: return None

def ask_number(parent, title, label, value, lo, hi, dec=3):
    d = QInputDialog(parent); d.setInputMode(QInputDialog.DoubleInput); d.setWindowTitle(title); d.setLabelText(label)
    d.setDoubleDecimals(dec); d.setDoubleRange(lo, hi); d.setDoubleValue(value)
    d.setLocale(QLocale(QLocale.English, QLocale.UnitedStates)); d.setLayoutDirection(Qt.LeftToRight)
    return (d.doubleValue(), True) if d.exec() else (value, False)

def ask_text(parent, title, label, text=""):
    d = QInputDialog(parent); d.setInputMode(QInputDialog.TextInput); d.setWindowTitle(title); d.setLabelText(label)
    d.setTextValue(text); d.setLayoutDirection(Qt.LeftToRight)
    return (d.textValue(), True) if d.exec() else (text, False)

# ------------------------------------------------------------ External tools: FFmpeg (auto-install with winget)
FFMPEG_TOOLS = ("ffmpeg", "ffprobe")
WINGET_FFMPEG = ["install", "--id", "Gyan.FFmpeg", "-e", "--source", "winget",
                 "--accept-package-agreements", "--accept-source-agreements", "--disable-interactivity"]
WINGET_OK = {0, 0x8A150061, 0x8A15002B, 0x8A150061 - 2 ** 32, 0x8A15002B - 2 ** 32}   # ok / already installed / nothing to upgrade

def missing_tools():
    return [t for t in FFMPEG_TOOLS if not shutil.which(t)]

def refresh_path():
    """winget updates PATH for NEW processes only. Re-read it (registry + winget folders) so the running
    program finds ffmpeg right after the install, without a restart."""
    if platform.system() != "Windows": return
    extra = []
    try:
        import winreg
        for root, sub in ((winreg.HKEY_CURRENT_USER, "Environment"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment")):
            try:
                with winreg.OpenKey(root, sub) as k:
                    extra += os.path.expandvars(winreg.QueryValueEx(k, "Path")[0]).split(os.pathsep)
            except OSError: pass
    except ImportError: pass
    base = os.environ.get("LOCALAPPDATA", "")
    extra.append(os.path.join(base, "Microsoft", "WinGet", "Links"))
    extra += glob.glob(os.path.join(base, "Microsoft", "WinGet", "Packages", "Gyan.FFmpeg*", "ffmpeg-*", "bin"))
    cur = [p for p in os.environ.get("PATH", "").split(os.pathsep) if p]
    seen = {p.lower().rstrip("\\/") for p in cur}
    for p in extra:
        key = p.lower().rstrip("\\/")
        if p and key not in seen and os.path.isdir(p): cur.append(p); seen.add(key)
    os.environ["PATH"] = os.pathsep.join(cur)

class FFmpegInstaller(QDialog):
    """Runs `winget install Gyan.FFmpeg` and shows what it is doing. Result in self.ok."""
    def __init__(self, parent=None, program="winget", args=None):
        super().__init__(parent)
        self.setWindowTitle(T("تنزيل FFmpeg")); self.setLayoutDirection(DIR_RTL); self.setMinimumWidth(460)
        self.ok = self.cancelled = False
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("دا ينزّل FFmpeg رسمياً من Windows Package Manager (winget)…\nلا تسكّر النافذة، ممكن ياخذ دقيقة أو دقيقتين.")))
        self.line = QLabel(T("جاري التحضير…")); self.line.setLayoutDirection(Qt.LeftToRight); lay.addWidget(self.line)
        bar = QProgressBar(); bar.setRange(0, 0); lay.addWidget(bar)                 # endless bar: winget gives no usable %
        b = QPushButton(T("إلغاء")); b.clicked.connect(self.reject); lay.addWidget(b)
        self.proc = QProcess(self); self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self.on_out)
        self.proc.finished.connect(self.on_done)
        self.proc.errorOccurred.connect(self.on_err)
        self.proc.start(program, WINGET_FFMPEG if args is None else args)

    def on_out(self):
        text = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="ignore")
        for ln in text.replace("\r", "\n").split("\n"):
            ln = ln.strip()
            if re.search(r"[A-Za-z]{3}", ln): self.line.setText(ln[:90])              # skip progress-bar garbage lines

    def on_done(self, code, status):
        self.ok = (not self.cancelled) and status == QProcess.NormalExit and code in WINGET_OK
        self.accept() if self.ok else QDialog.reject(self)

    def on_err(self, err):
        if err == QProcess.FailedToStart: QDialog.reject(self)                        # no `finished` signal in this case

    def reject(self):
        self.cancelled = True
        if self.proc.state() != QProcess.NotRunning: self.proc.kill(); self.proc.waitForFinished(3000)
        QDialog.reject(self)

def ensure_ffmpeg(parent=None):
    """Make sure ffmpeg + ffprobe are available. On Windows offers to install them with winget. Returns True if ready."""
    refresh_path()
    if not missing_tools(): return True
    names = T(" و ").join(t + ".exe" for t in missing_tools())
    if platform.system() != "Windows":
        QMessageBox.warning(parent, T("FFmpeg ناقص"), T('البرنامج يحتاج FFmpeg ({0}).\nنصّبه من مدير الحزم:\n    macOS:  brew install ffmpeg\n    Linux:  sudo apt install ffmpeg').format(', '.join(missing_tools())))
        return False
    if not shutil.which("winget"):
        QMessageBox.warning(parent, T("FFmpeg ناقص"), T('البرنامج يحتاج {0} وما لكيت winget بجهازك.\nحدّث «App Installer» من متجر Microsoft، أو نزّل FFmpeg يدوياً وضيفه لـ PATH:\nhttps://www.gyan.dev/ffmpeg/builds/').format(names))
        return False
    if QMessageBox.question(parent, T("FFmpeg ناقص"), T('يحتاج البرنامج إلى {0} ليعمل.\nهل تريد تنزيله تلقائياً من winget (المصدر الرسمي لويندوز)؟').format(names)) != QMessageBox.StandardButton.Yes:
        return False
    dlg = FFmpegInstaller(parent); dlg.exec()
    refresh_path()
    if missing_tools():
        QMessageBox.critical(parent, "FFmpeg", T("لم تكتمل عملية التنزيل.\nيمكنك تنزيله يدوياً من CMD:\n\n"
                             "    winget install Gyan.FFmpeg\n\nثم أعد تشغيل البرنامج."))
        return False
    QMessageBox.information(parent, "FFmpeg", T("✔ تم تنزيل FFmpeg وصار البرنامج جاهز."))
    return True

# ------------------------------------------------------------ Auto-update (GitHub Releases or any HTTPS host)
APP_VERSION = "1.1.2"          # raise this number for every release you publish
UPDATE_URL = "https://github.com/51xXabdoXx12/AC/releases/latest/download/version.json"                # e.g. "https://github.com/USER/REPO/releases/latest/download/version.json"  (empty = updates off)

def ver_tuple(v):
    t = [int(x) for x in re.findall(r"\d+", str(v))]
    while t and t[-1] == 0: t.pop()                          # "1.0" == "1.0.0"
    return tuple(t)

def probe_update_zip(url):
    """Size of the update zip when it can really be downloaded right now, else None. A brand-new release answers
    404 (or an HTML page) for a few minutes; a real zip starts with the bytes PK."""
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": "ClipCutter-updater", "Range": "bytes=0-1023"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            if r.status not in (200, 206): return None
            head = r.read(2)
            m = re.search(r"/(\d+)$", r.headers.get("Content-Range", "") or "")
            size = int(m.group(1)) if m else int(r.headers.get("Content-Length") or 0)
    except Exception: return None
    return size if head == b"PK" and size > 0 else None

def fetch_update_info():
    """version.json as a dict if a NEWER version is published, else None. info["_pending"] is True when the new
    version is announced but its zip is not downloadable yet. Raises on network problems."""
    import urllib.request
    if not UPDATE_URL.lower().startswith("https://"): return None
    url = UPDATE_URL + ("&" if "?" in UPDATE_URL else "?") + "_=" + str(int(time.time()))      # skip stale caches
    req = urllib.request.Request(url, headers={"User-Agent": "ClipCutter-updater", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=8) as r:
        info = json.loads(r.read(1 << 20).decode("utf-8-sig"))
    if (ver_tuple(info.get("version", "0")) > ver_tuple(APP_VERSION)
            and str(info.get("url", "")).lower().startswith("https://") and info.get("sha256")):
        size = probe_update_zip(info["url"])
        if size and info.get("size") and int(info["size"]) != size: size = None      # the server has not finished the file yet
        info["_pending"], info["_size"] = size is None, size or 0
        return info
    return None

def install_problem(size):
    """Why this PC cannot install an automatic update right now, or None when it can. Checked BEFORE the person
    is asked, so they are never offered an update that would fail."""
    if not (getattr(sys, "frozen", False) and platform.system() == "Windows"):
        return T("التحديث التلقائي يشتغل بنسخة الـ exe فقط.")
    probe = os.path.join(os.path.dirname(sys.executable), ".cc_write_test")
    try:
        with open(probe, "w") as f: f.write("x")
        os.remove(probe)
    except OSError:
        return T("مجلد البرنامج محمي (مثلاً Program Files)، شغّل البرنامج كمسؤول أو حدّثه يدوياً.")
    try:
        if shutil.disk_usage(tempfile.gettempdir()).free < max(size, 1) * 3:
            return T("ما في مساحة كافية في مجلد الـ Temp للتحديث.")
    except OSError: pass
    return None

class UpdateChecker(QThread):
    manual = False                                          # set by the person's click; each check carries its own flag
    found = Signal(object)                                  # dict (new version) | None (up to date) | str (error)
    def run(self):
        try: self.found.emit(fetch_update_info())
        except Exception as e: self.found.emit(f"{type(e).__name__}: {e}")

class BadHash(Exception): pass

class UpdateDownloader(QThread):
    progress = Signal(int)
    note = Signal(str)                                      # status line for the dialog
    done = Signal(object)                                   # folder with the unzipped update | "cancelled" | error text
    DELAYS = (4, 8, 15, 30)                                 # seconds before each retry (a new release can take minutes to appear)
    def __init__(self, info): super().__init__(); self.info = info; self.stop = False

    def download(self, dest):
        import urllib.request
        h = hashlib.sha256()
        req = urllib.request.Request(self.info["url"], headers={"User-Agent": "ClipCutter-updater", "Cache-Control": "no-cache"})
        with urllib.request.urlopen(req, timeout=20) as r, open(dest, "wb") as f:
            total, got = int(r.headers.get("Content-Length") or 0), 0
            while not self.stop:
                b = r.read(1 << 16)
                if not b: break
                f.write(b); h.update(b); got += len(b)
                if total: self.progress.emit(min(100, int(got * 100 / total)))
        if not self.stop and h.hexdigest() != str(self.info.get("sha256", "")).lower():
            raise BadHash(T("ملف التحديث غير مكتمل على الخادم أو تالف (sha256)."))

    def run(self):
        import urllib.error
        dest = os.path.join(tempfile.gettempdir(), "clipcutter_update.zip"); err = ""
        for attempt in range(len(self.DELAYS) + 1):
            if attempt:
                self.progress.emit(0); self.note.emit(T('الملف لسه يتجهز بالسيرفر… إعادة المحاولة ({0}/{1})').format(attempt, len(self.DELAYS)))
                for _ in range(int(self.DELAYS[attempt - 1] * 5)):
                    if self.stop: break
                    time.sleep(0.2)
            if self.stop: return self.done.emit("cancelled")
            try:
                self.download(dest)
                if self.stop: return self.done.emit("cancelled")
                self.note.emit(T("دا يجهّز الملفات…"))
                return self.done.emit(stage_update(dest, os.path.basename(sys.executable)))
            except urllib.error.HTTPError as e:                 # not there yet (404/403) or server busy: try again
                err = f"HTTPError: HTTP Error {e.code}: {e.reason}"
                if not (e.code in (403, 404, 408, 425, 429) or e.code >= 500): break
            except (urllib.error.URLError, TimeoutError, ConnectionError, BadHash) as e:
                err = f"{type(e).__name__}: {e}"
            except Exception as e:                              # unzip problems etc.: retrying will not help
                return self.done.emit(f"{type(e).__name__}: {e}")
        try: os.remove(dest)
        except OSError: pass
        self.done.emit(err or T("فشل التنزيل"))
def stage_update(zip_path, exe_name):
    """Unzip the update into a short temp folder (done BEFORE the program closes, so any error is shown to the
    person). Keeps the installed exe's current file name. Returns the folder to copy from."""
    import zipfile
    stage = os.path.join(tempfile.gettempdir(), "ccu")
    shutil.rmtree(stage, ignore_errors=True); os.makedirs(stage)
    root = os.path.realpath(stage)
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/").lstrip("/")        # zips made by PowerShell use backslashes
            if not name: continue
            dest = os.path.realpath(os.path.join(stage, *name.split("/")))
            if os.path.commonpath([root, dest]) != root: raise ValueError(T("مسار غير آمن داخل ملف التحديث: ") + info.filename)
            if name.endswith("/"): os.makedirs(dest, exist_ok=True); continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with z.open(info) as src, open(dest, "wb") as out: shutil.copyfileobj(src, out)
    kids = os.listdir(stage)
    if len(kids) == 1 and os.path.isdir(os.path.join(stage, kids[0])): stage = os.path.join(stage, kids[0])
    exes = [f for f in os.listdir(stage) if f.lower().endswith(".exe")]
    if len(exes) == 1 and exes[0] != exe_name: os.replace(os.path.join(stage, exes[0]), os.path.join(stage, exe_name))
    try: os.remove(zip_path)
    except OSError: pass
    return stage

def updater_command(stage, exe):
    """One cmd line, run after we exit: wait a moment, copy over the install folder (robocopy retries files that are
    still locked for up to 30 s each), then start the program again. Output goes to %TEMP%\\clipcutter_update.log"""
    dst = os.path.dirname(exe); log = os.path.join(tempfile.gettempdir(), "clipcutter_update.log")
    inner = (f'ping -n 3 127.0.0.1 >nul & robocopy "{stage}" "{dst}" /E /IS /IT /R:30 /W:1 /NFL /NDL /NJH /NP >"{log}" 2>&1'
             f' & start "" "{exe}" & rmdir /s /q "{stage}"')
    return f'cmd.exe /d /s /c "{inner}"'

def launch_updater(stage):
    subprocess.Popen(updater_command(stage, sys.executable), creationflags=0x08000000 | 0x00000200, close_fds=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def load_audio(path):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vn", "-ac", "1", "-ar", str(SR),
                        "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(p.stdout, dtype=np.float32)

def build_pyramid(pk):
    """Peak pyramid so the waveform can be drawn fast at any zoom level."""
    lv = [pk]
    while len(lv[-1]) > 1 and len(lv) < 16:
        a = lv[-1]
        if len(a) % 2: a = np.append(a, a[-1])
        lv.append(np.maximum(a[0::2], a[1::2]))
    return lv

# ------------------------------------------------------------ Export: multiple formats, 1080p video
# (name shown, size of the SHORT side in pixels; 0 = keep the original size)
EXPORT_QUALITIES = [("الأصلية (بدون تغيير)", 0), ("720p (HD)", 720), ("1080p (Full HD)", 1080),
                    ("1440p (2K)", 1440), ("2160p (4K)", 2160)]

EXPORT_FORMATS = [
    # (display name, extension, kind, ffmpeg codec options)
    ("MP4 - H.264 (توافق عام)", "mp4", "video",
     ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
      "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"]),
    ("MP4 - H.265 (حجم أصغر)", "mp4", "video",
     ["-c:v", "libx265", "-preset", "medium", "-crf", "26", "-tag:v", "hvc1", "-pix_fmt", "yuv420p",
      "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]),
    ("MKV - H.264", "mkv", "video",
     ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
      "-c:a", "aac", "-b:a", "192k"]),
    ("WebM - VP9", "webm", "video",
     ["-c:v", "libvpx-vp9", "-crf", "32", "-b:v", "0", "-row-mt", "1",
      "-c:a", "libopus", "-b:a", "128k"]),
    ("صوت فقط - M4A (AAC)", "m4a", "audio", ["-c:a", "aac", "-b:a", "192k"]),
    ("صوت فقط - MP3", "mp3", "audio", ["-c:a", "libmp3lame", "-q:a", "2"]),
]
_ENCODERS = None
def available_encoders():
    """Names of the encoders this FFmpeg build has (asked once, then cached)."""
    global _ENCODERS
    if _ENCODERS is None:
        try:
            out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=15).stdout
            _ENCODERS = {p[1] for p in (ln.split() for ln in out.splitlines()) if len(p) > 1 and len(p[0]) == 6 and p[0][0] in "VAS"}
        except Exception:
            _ENCODERS = set()
    return _ENCODERS

def format_available(fmt):
    enc = available_encoders()
    if not enc: return True                                 # could not ask FFmpeg: do not block anything
    o = fmt[3]
    return all(o[i + 1] in enc for i in range(len(o) - 1) if o[i] in ("-c:v", "-c:a"))

HW_CHOICES = {"libx264": [("h264_nvenc", "nvenc"), ("h264_qsv", "qsv"), ("h264_amf", "amf")],
              "libx265": [("hevc_nvenc", "nvenc"), ("hevc_qsv", "qsv"), ("hevc_amf", "amf")]}

def _drop_opt(o, key):
    if key in o:
        k = o.index(key); del o[k:k + 2]
    return o

def codec_args(opts, use_hw):
    """Swap the software video encoder for a hardware one if this FFmpeg build has it.
    The quality value (CRF) is carried over to the hardware encoder's own quality option."""
    o = list(opts)
    if not use_hw or "-c:v" not in o: return o
    sw = o[o.index("-c:v") + 1]
    if sw not in HW_CHOICES: return o
    enc = available_encoders()
    for name, kind in HW_CHOICES[sw]:
        if name not in enc: continue
        q = o[o.index("-crf") + 1] if "-crf" in o else "24"
        rest = list(o)
        for key in ("-c:v", "-preset", "-crf"): rest = _drop_opt(rest, key)
        if kind == "nvenc": hw = ["-c:v", name, "-preset", "p4", "-cq", q]
        elif kind == "qsv": hw = ["-c:v", name, "-global_quality", q]
        else: hw = ["-c:v", name, "-quality", "speed", "-rc", "cqp", "-qp_i", q, "-qp_p", q]
        return hw + rest
    return o

def prune_proxy_cache(d, limit=4 * 1024 ** 3, keep=()):
    """Delete the least recently used preview files until the folder is under the size limit."""
    try:
        files = [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".mp4") and not f.endswith(".part.mp4")]
        files.sort(key=os.path.getmtime)
        total = sum(os.path.getsize(f) for f in files)
    except OSError:
        return
    for f in files:
        if total <= limit: break
        if os.path.basename(f) in keep: continue
        try:
            total -= os.path.getsize(f); os.remove(f)
        except OSError: pass

SHORTCUTS_TEXT = ("""Ctrl+Z  تراجع
Ctrl+Shift+Z  إعادة
Ctrl+A  تحديد الكل
Ctrl+C / Ctrl+X / Ctrl+V  نسخ / قص / لصق عند المؤشر
Ctrl+S  حفظ      Ctrl+O  فتح
Ctrl+G  الانتقال إلى وقت
Left / Right  خطوة إطار      Shift+Left / Shift+Right  25 إطار
Ctrl+Left / Ctrl+Right  ضبط 1 ملّي ثانية
Ctrl+Shift+Left / Ctrl+Shift+Right  ضبط 10 ملّي ثانية
Home / End  بداية / نهاية الخط الزمني
Ctrl+=  تكبير الخط الزمني      Ctrl+-  تصغير الخط الزمني
""")

def probe_size(path):
    """(width, height) of the first video stream, or (0, 0)."""
    try:
        p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                            "-of", "csv=p=0", path], capture_output=True, text=True, timeout=15)
        w, h = p.stdout.strip().split(",")[:2]
        return int(w), int(h)
    except Exception:
        return 0, 0
        
def probe_streams(path):
    """Returns (has_video, has_audio) based on the streams actually present in the file."""
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type",
                        "-of", "csv=p=0", path], capture_output=True, text=True)
    kinds = p.stdout.split()
    return "video" in kinds, "audio" in kinds

def build_export_filter(v, a, want_v, want_a, height=0):
    """ffmpeg filter graph. Each range is (start, end, input_index) and trims that input.
    An input used more than once is split first (each output can be used only once).
    Returns (filter_text, video_out_label or None, audio_out_label or None)."""
    stmts, vo, ao = [], None, None
    for kind, ranges, ok in (("v", v, want_v), ("a", a, want_a)):
        if not ranges or not ok: continue
        n = len(ranges)
        trim, pts = ("trim", "setpts") if kind == "v" else ("atrim", "asetpts")
        uses = {}
        for _t0, _t1, inp in ranges: uses[inp] = uses.get(inp, 0) + 1
        for inp, c in uses.items():
            if c > 1:
                stmts.append(f"[{inp}:{kind}]{'a' if kind == 'a' else ''}split={c}" +
                             "".join(f"[{kind}{inp}_{j}]" for j in range(c)))
        seen = {}
        for i, (t0, t1, inp) in enumerate(ranges):
            j = seen.get(inp, 0); seen[inp] = j + 1
            src = f"[{kind}{inp}_{j}]" if uses[inp] > 1 else f"[{inp}:{kind}]"
            stmts.append(f"{src}{trim}=start={t0:.3f}:end={t1:.3f},{pts}=PTS-STARTPTS[{kind}{i}]")
        cat = "".join(f"[{kind}{i}]" for i in range(n))
        if kind == "v":
            sc = (f"scale='if(gt(iw,ih),-2,{height})':'if(gt(iw,ih),{height},-2)',"
                  if height else "scale=trunc(iw/2)*2:trunc(ih/2)*2,")
            stmts.append(f"{cat}concat=n={n}:v=1:a=0,{sc}format=yuv420p[vo]")
            vo = "[vo]"
        else:
            stmts.append(f"{cat}concat=n={n}:v=0:a=1[ao]")
            ao = "[ao]"
    return ";".join(stmts), vo, ao


PROJECTS_DIR = os.path.join(DATA_DIR, "projects")

def project_list():
    """Returns [(name, path, modified_time)] sorted by newest first."""
    os.makedirs(PROJECTS_DIR, exist_ok=True)
    items = []
    for fn in os.listdir(PROJECTS_DIR):
        if fn.endswith(".ccproj"):
            p = os.path.join(PROJECTS_DIR, fn)
            items.append((fn[:-7], p, os.path.getmtime(p)))
    return sorted(items, key=lambda x: x[2], reverse=True)

def safe_name(name):
    return re.sub(r'[\\/:*?"<>|]+', "_", name).strip() or T("مشروع")

def save_project(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)          # كتابة آمنة: لا يتلف الملف إذا انقطع البرنامج

def load_project(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)
        
# ------------------------------------------------------------ AI engine: Silero VAD (ONNX, no PyTorch needed)
MODEL_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"

def silero_model_path():
    for base in (DATA_DIR, HERE):                           # downloaded copy first, then one shipped with the program
        p = os.path.join(base, "models", "silero_vad.onnx")
        if os.path.exists(p): return p
    try:                                                    # also accept a pip-installed silero-vad (without importing torch)
        import importlib.util
        sp = importlib.util.find_spec("silero_vad")
        if sp and sp.submodule_search_locations:
            q = os.path.join(list(sp.submodule_search_locations)[0], "data", "silero_vad.onnx")
            if os.path.exists(q): return q
    except Exception: pass
    return None

def download_silero():
    import urllib.request
    d = os.path.join(DATA_DIR, "models"); os.makedirs(d, exist_ok=True)
    p, tmp = os.path.join(d, "silero_vad.onnx"), os.path.join(d, "silero_vad.onnx.part")
    urllib.request.urlretrieve(MODEL_URL, tmp); os.replace(tmp, p)
    return p

def silero_probs(x, progress=None):
    """Speech probability for every 32 ms window (512 samples @16 kHz)."""
    import onnxruntime as ort
    opts = ort.SessionOptions(); opts.inter_op_num_threads = 1; opts.intra_op_num_threads = 1
    sess = ort.InferenceSession(silero_model_path(), sess_options=opts, providers=["CPUExecutionProvider"])
    W, C = 512, 64
    n = max(1, int(math.ceil(len(x) / W)))
    x = np.pad(np.asarray(x, dtype=np.float32), (0, n * W - len(x)))
    state, ctx, sr = np.zeros((2, 1, 128), np.float32), np.zeros((1, C), np.float32), np.array(16000, dtype=np.int64)
    probs = np.zeros(n, np.float32)
    for i in range(n):
        inp = np.concatenate([ctx, x[i * W:(i + 1) * W][None, :]], axis=1)
        out, state = sess.run(None, {"input": inp, "state": state, "sr": sr})
        ctx, probs[i] = inp[:, -C:], out[0, 0]
        if progress and i % 1500 == 0: progress(i / n)
    return probs

def segments_from_probs(probs, thr, min_sil, pad, total, min_speech=0.15):
    """Probabilities -> [(start, end)] speech segments (hysteresis, min silence, padding, merge)."""
    win, neg = 512 / SR, max(thr - 0.15, 0.01)
    segs, speech, start, tmp = [], False, 0.0, None
    for i, p in enumerate(probs.tolist()):
        t = i * win
        if p >= thr:
            tmp = None
            if not speech: speech, start = True, t
        elif p < neg and speech:
            if tmp is None: tmp = t
            if t - tmp >= min_sil:
                if tmp - start >= min_speech: segs.append((start, tmp))
                speech, tmp = False, None
    if speech and total - start >= min_speech: segs.append((start, total))
    out = []
    for a, b in segs:
        a, b = max(0.0, a - pad), min(total, b + pad)
        if out and a <= out[-1][1]: out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return [(round(a, 3), round(b, 3)) for a, b in out]

class VadWorker(QThread):
    progress = Signal(float)
    done = Signal(object)
    def __init__(self, audio): super().__init__(); self.audio = audio
    def run(self):
        try: self.done.emit(silero_probs(self.audio, lambda f: self.progress.emit(f)))
        except Exception as e: self.done.emit(f"{type(e).__name__}: {e}")

class Loader(QThread):
    done = Signal(object)
    def __init__(self, path): super().__init__(); self.path = path
    def run(self):
        try: self.done.emit(load_audio(self.path))
        except FileNotFoundError: self.done.emit(T("ما لكيت FFmpeg. نزّله وضيفه لـ PATH."))
        except Exception as e: self.done.emit(str(e))

# ------------------------------------------------------------ Timeline (Kdenlive-style)
RULER, TH, HEADER_W = 28, 56, 150
ROWS = [("V2", None), ("V1", "v"), ("A1", "a"), ("A2", None)]       # like Kdenlive: 2 video + 2 audio tracks
ROW_Y = {"v": RULER + TH, "a": RULER + 2 * TH}
H = RULER + len(ROWS) * TH
VIDEO_C, AUDIO_C = "#3b5368", "#1f8f73"

class Playhead(QWidget):
    """Separate overlay widget: moving it never repaints the whole timeline (smooth playback)."""
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents); self.resize(11, H)
    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QPen(QColor("#f2f2f2"), 2)); p.drawLine(5, 0, 5, self.height())
        p.setBrush(QColor("#3daee9")); p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(10, 0), QPointF(10, 8), QPointF(5, 14), QPointF(0, 8)]))

class Timeline(QWidget):
    seek = Signal(float)           # timeline time (seconds)
    reveal = Signal(float, float)  # (بداية، نهاية) المقاطع الملصوقة: العرض يتمرّر لها
    changed = Signal()
    zoom_req = Signal(float, float)
    active_changed = Signal()
    interact = Signal()            # the user touched the timeline -> pause playback
    export_req = Signal()
    notice = Signal(str)           # short message for the status bar

    def __init__(self):
        super().__init__()
        self.clipboard = []            # copied clips: [[src_in, src_out], ...]
        self.file_starts = [0.0]       # where each source file begins on the timeline (trim limits)
        self.v, self.a = [], []
        self.linked, self.pyr, self.pps, self.ripple, self.name = True, None, 40.0, False, ""
        self.dur = self.play_t = 0.0
        self.tool, self.sel, self.sel_tr = 'select', set(), 'v'
        self.locked = {'v': False, 'a': False}
        self.drag, self.scrub, self.hover_x, self.last_scrub = None, False, -1.0, 0.0
        self.undo_stack, self.redo_stack, self.scroll = [], [], None
        self.scrub_dx = 0.0          # offset between mouse and playhead while dragging it
        self.mv, self.anchor, self.mq = None, None, None   # clip-move drag / Shift-range anchor / marquee (rubber-band) selection
        self.setMouseTracking(True)
        self.ph = Playhead(self)
        self.update_size()
    # --- model
    def segs(self, tr): return self.v if tr == 'v' else self.a

    def sync(self, tr):
        if self.linked:
            setattr(self, 'a' if tr == 'v' else 'v', [s[:] for s in self.segs(tr)])

    def ed(self, tr):
        other = 'a' if tr == 'v' else 'v'
        return not self.locked[tr] and not (self.linked and self.locked[other])

    @staticmethod
    def lay(segs):
        t, r = 0.0, []
        for s in segs:
            r.append((t, t + s[1] - s[0])); t += s[1] - s[0]
        return r

    def total(self, tr):
        r = self.lay(self.segs(tr)); return r[-1][1] if r else 0.0

    def clips(self): return [s for s in self.v if not s[2]]

    def limit_next(self, segs, i):
        """Latest source time this clip may extend to (its own file's end, or the start of a
        neighbour that sits right after it in the same source, so the same material is not played twice)."""
        s = segs[i]
        end = min([b for b in self.file_starts if b > s[1] + 1e-9] + [self.dur])
        for j in range(i + 1, len(segs)):
            if not segs[j][2]:
                if segs[j][0] >= s[1] - 1e-9: end = min(end, segs[j][0])
                break
        return end

    def limit_prev(self, segs, i):
        """Earliest source time this clip may extend back to (its own file's start, or the end of a
        neighbour that sits right before it in the same source)."""
        s = segs[i]
        start = max([b for b in self.file_starts if b <= s[0] + 1e-9] + [0.0])
        for j in range(i - 1, -1, -1):
            if not segs[j][2]:
                if segs[j][1] <= s[0] + 1e-9: start = max(start, segs[j][1])
                break
        return start

    def comp_to_src(self, t):
        segs = self.v
        for i, ((a, b), s) in enumerate(zip(self.lay(segs), segs)):
            if t < b or i == len(segs) - 1:
                if s[2]:                                          # inside a gap -> next clip's source start
                    for j in range(i + 1, len(segs)):
                        if not segs[j][2]: return segs[j][0]
                    return self.dur
                return s[0] + max(0.0, min(t - a, s[1] - s[0]))
        return 0.0

    def src_to_comp(self, ts):
        for (a, b), s in zip(self.lay(self.v), self.v):
            if s[2]: continue
            if ts < s[0]: return a
            if ts <= s[1]: return a + ts - s[0]
        return self.total('v')

    def normalize(self, tr):
        """Merge neighbouring gaps, drop empty gaps and trailing gaps."""
        out = []
        for s in self.segs(tr):
            if s[2]:
                if s[1] - s[0] < 0.001: continue
                if out and out[-1][2]: out[-1][1] += s[1] - s[0]; continue
            out.append(s)
        while out and out[-1][2]: out.pop()
        self.segs(tr)[:] = out

    def update_size(self):
        self.setFixedSize(min(16000000, int(max(self.total('v'), self.total('a')) * self.pps) + 200), H)
        self.ph.resize(11, H)

    def set_play_t(self, t):
        self.play_t = max(0.0, min(t, self.total('v')))
        self.ph.move(int(round(self.play_t * self.pps)) - 5, 0)

    # --- undo / redo
    def snap(self): return [s[:] for s in self.v], [s[:] for s in self.a]

    def push_undo(self):
        self.undo_stack.append(self.snap()); del self.undo_stack[:-100]; self.redo_stack.clear()

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.snap()); self.v, self.a = self.undo_stack.pop(); self.after_edit()

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.snap()); self.v, self.a = self.redo_stack.pop(); self.after_edit()

    def after_edit(self):
        self.anchor = None; self.sel = set(); self.update_size(); self.set_play_t(self.play_t); self.update(); self.changed.emit()

    # --- editing commands
    def set_tool(self, tool):
        self.tool = tool; self.setCursor(Qt.CrossCursor if tool == 'razor' else Qt.ArrowCursor)
        self.set_hover(-1.0)

    def split_at(self, tr, t):
        segs = self.segs(tr)
        for i, (a, b) in enumerate(self.lay(segs)):
            if a < t < b:
                s = segs[i]
                if s[2]: return False
                cut = round(s[0] + t - a, 6)
                if cut - s[0] < 0.001 or s[1] - cut < 0.001: return False
                segs.insert(i + 1, [cut, s[1], 0]); s[1] = cut; return True
        return False

    def split_playhead(self):                                       # F / S
        trs = [tr for tr in (('v',) if self.linked else ('v', 'a')) if self.ed(tr)]
        if not trs: return
        self.push_undo(); done = False
        for tr in trs:
            if self.split_at(tr, self.play_t): self.sync(tr); done = True
        if done: self.after_edit()
        else: self.undo_stack.pop()

    def delete_selected(self):                                      # Del: leaves a gap (Normal) / closes it (Ripple)
        tr = self.sel_tr; segs = self.segs(tr)
        if not self.sel or not self.ed(tr): return
        if not [i for i, s in enumerate(segs) if not s[2] and i not in self.sel]: return   # keep at least one clip
        self.push_undo()
        for i in sorted(self.sel, reverse=True):
            s = segs[i]
            if s[2] or self.ripple: segs.pop(i)
            else: segs[i] = [0.0, s[1] - s[0], 1]
        self.normalize(tr); self.sync(tr); self.after_edit()

    # --- copy / cut / paste
    def edit_track(self):
        return 'v' if self.linked else self.sel_tr

    def copy_selected(self, say=True):                              # Ctrl+C
        tr = self.edit_track(); segs = self.segs(tr)
        idx = sorted(i for i in self.sel if i < len(segs) and not segs[i][2])
        if not idx:
            self.notice.emit(T("حدّد مقطع أولاً حتى تنسخه.")); return False
        self.clipboard = [[segs[i][0], segs[i][1]] for i in idx]
        if say: self.notice.emit(T('✔ تم نسخ {0} مقطع - حط المؤشر بأي مكان واضغط Ctrl+V').format(len(idx)))
        return True

    def cut_selected(self):                                         # Ctrl+X
        tr = self.edit_track(); segs = self.segs(tr)
        if not self.sel or not self.ed(tr): return
        if not [i for i, s in enumerate(segs) if not s[2] and i not in self.sel]:
            self.notice.emit(T("لا يمكن قطع كل المقاطع - يجب أن يبقى مقطع واحد على الأقل.")); return
        if not self.copy_selected(say=False): return
        n = len(self.clipboard)
        self.delete_selected()                                      # Normal = leaves a gap, Ripple = closes it
        self.notice.emit(T('✔ تم قص {0} مقطع - حط المؤشر بأي مكان واضغط Ctrl+V').format(n))

    @staticmethod
    def insert_clips(segs, t, items):
        """Insert clips at timeline time t. Inside a clip it is split there; inside a gap the clips fill the gap
        (later material only moves if they are longer than the gap). Returns the inserted segment lists."""
        new = [[float(a), float(b), 0] for a, b in items]
        need = sum(s[1] - s[0] for s in new)
        for i, (a, b) in enumerate(Timeline.lay(segs)):
            if not (a <= t < b): continue
            s, off = segs[i], t - a
            if s[2]:                                                # gap: paste INTO it
                before, after = off, (s[1] - s[0]) - off - need
                segs[i:i + 1] = ([[0.0, before, 1]] if before > 0.001 else []) + new + ([[0.0, after, 1]] if after > 0.001 else [])
            elif off < 0.001:                                       # exactly on a clip start
                segs[i:i] = new
            else:                                                   # inside a clip: split it, paste in the middle
                cut = round(s[0] + off, 6); right = [cut, s[1], 0]; s[1] = cut
                segs[i + 1:i + 1] = new + ([right] if right[1] - right[0] >= 0.001 else [])
            return new
        segs.extend(new); return new                                # playhead at the very end

    def paste_at(self, t=None):                                     # Ctrl+V (at the playhead) / right-click "paste here"
        tr = self.edit_track()
        if not self.clipboard:
            self.notice.emit(T("ما في شي منسوخ. حدّد مقطع واضغط Ctrl+C أو Ctrl+X.")); return
        if not self.ed(tr): return
        t = self.play_t if t is None else max(0.0, min(t, self.total(tr)))
        self.push_undo()
        new = self.insert_clips(self.segs(tr), round(t, 3), self.clipboard)
        end = t + sum(s[1] - s[0] for s in new)
        self.normalize(tr); self.sync(tr); self.after_edit()
        ids = {id(s) for s in new}
        self.sel_tr = tr; self.sel = {k for k, s in enumerate(self.segs(tr)) if id(s) in ids}
        if self.sel: self.anchor = min(self.sel)
        self.update(); self.active_changed.emit()
        self.reveal.emit(round(t, 3), round(end, 3))                # الخط الزمني يمرّ للمقطع الملصوق
        self.seek.emit(round(t, 3))                                 # المؤشر على أول المقطع الملصوق
        self.notice.emit(T('✔ تم لصق {0} مقطع').format(len(new)))

    def remove_space(self, all_gaps=False):                         # E
        tr = self.sel_tr
        if not self.ed(tr): return
        segs = self.segs(tr)
        if all_gaps: idx = [i for i, s in enumerate(segs) if s[2]]
        else:
            idx = [i for i in self.sel if i < len(segs) and segs[i][2]]
            if not idx:                                             # gap under the playhead
                for i, (a, b) in enumerate(self.lay(segs)):
                    if segs[i][2] and a <= self.play_t < b: idx = [i]
        if not idx: return
        self.push_undo()
        for i in sorted(idx, reverse=True): segs.pop(i)
        self.normalize(tr); self.sync(tr); self.after_edit()

    def remove_silence(self, speech):
        """Split the target clips (selected ones, else every clip) into their speech parts only.
        Other clips, gaps and previously deleted material are left untouched. Returns #clips processed or -1."""
        tr = 'v' if self.linked else self.sel_tr
        if not self.ed(tr): return -1
        segs = self.segs(tr)
        targets = {i for i in self.sel if i < len(segs) and not segs[i][2]} or \
                  {i for i, s in enumerate(segs) if not s[2]}
        out = []
        for i, s in enumerate(segs):
            if s[2] or i not in targets: out.append(s); continue
            pieces = [[float(max(a, s[0])), float(min(b, s[1])), 0] for a, b in speech if min(b, s[1]) - max(a, s[0]) >= 0.001]
            out.extend(pieces)                                   # a clip with no speech at all disappears
        if not [x for x in out if not x[2]]: return -1           # never empty the timeline
        self.push_undo(); segs[:] = out
        self.normalize(tr); self.sync(tr); self.after_edit()
        return len(targets)

    def select_all(self):
        self.sel_tr, self.sel = 'v', set(range(len(self.v))); self.update(); self.active_changed.emit()

    def restore(self, tr, i, amount, side):
        if not self.ed(tr): return
        self.push_undo(); segs = self.segs(tr)
        if side == 'l': segs[i][1] = min(segs[i][1] + amount, segs[i + 1][0])
        else: segs[i + 1][0] = max(segs[i + 1][0] - amount, segs[i][1])
        if segs[i + 1][0] - segs[i][1] < 0.001:
            segs[i][1] = segs[i + 1][1]; segs.pop(i + 1)
        self.sync(tr); self.after_edit()

    def trim(self, tr, i, w, dt):
        """Kdenlive-like trim. Extending eats a neighbouring gap (or pushes later clips);
        shrinking leaves a gap in Normal mode and closes up in Ripple mode."""
        segs = self.segs(tr); s = segs[i]
        if w == 1:                                                  # out point
            nxt = segs[i + 1] if i + 1 < len(segs) else None
            new = max(s[0] + 0.001, min(s[1] + dt, self.limit_next(segs, i)))
            if nxt is not None and nxt[2]: new = min(new, s[1] + nxt[1] - nxt[0])
            d = new - s[1]; s[1] = new
            if abs(d) < 1e-9: return
            if nxt is not None and nxt[2]: nxt[1] -= d
            elif d < 0 and nxt is not None and not self.ripple: segs.insert(i + 1, [0.0, -d, 1])
        else:                                                       # in point
            prv = segs[i - 1] if i > 0 else None
            new = min(s[1] - 0.001, max(s[0] + dt, self.limit_prev(segs, i)))
            if prv is not None and prv[2]: new = max(new, s[0] - (prv[1] - prv[0]))
            d = s[0] - new; s[0] = new
            if abs(d) < 1e-9: return
            if prv is not None and prv[2]: prv[1] -= d
            elif d < 0 and not self.ripple: segs.insert(i, [0.0, -d, 1])

    def begin_marquee(self, x, y, mods, gap_i):
        """Press on empty space (gap, empty track, V2/A2, after the last clip).
        Shift + drag = selection rectangle (Ctrl+Shift adds to the current selection).
        Without Shift: the playhead jumps to the click and follows the mouse while dragging."""
        shift, ctrl = bool(mods & Qt.ShiftModifier), bool(mods & Qt.ControlModifier)
        if shift:
            if not ctrl: self.sel = set()
            self.mq = dict(x0=x, y0=y, started=False, add=ctrl, base=set(self.sel) if ctrl else set(), rect=None)
            return self.update()
        if not ctrl: self.sel = {gap_i} if gap_i is not None else set()
        self.update(); self.scrub_dx = 0.0; self.scrub = True; self.scrub_to(x, True)

    def marquee_update(self, x, y):
        mq = self.mq
        rect = QRectF(QPointF(mq['x0'], mq['y0']), QPointF(max(0.0, x), max(float(RULER), min(float(H), y)))).normalized()
        hits = {'v': set(), 'a': set()}
        for tr in ('v', 'a'):
            segs = self.segs(tr)
            for k, (a, b) in enumerate(self.lay(segs)):
                if not segs[k][2] and rect.intersects(QRectF(a * self.pps, ROW_Y[tr], (b - a) * self.pps, TH)): hits[tr].add(k)
        if self.linked: new, tr = hits['v'] | hits['a'], ('v' if hits['v'] else 'a' if hits['a'] else self.sel_tr)
        else: tr = 'v' if hits['v'] else 'a'; new = hits[tr]
        if tr != self.sel_tr and new: self.sel_tr = tr; self.active_changed.emit()
        self.sel = (mq['base'] | new) if mq['add'] else new
        if self.sel: self.anchor = min(self.sel)
        mq['rect'] = rect; self.update()

    def move_selection(self, mv, dt):
        """Move the selected clips by dt seconds. Works on absolute start times: moving into empty space leaves/creates
        a gap automatically; dropping over another clip puts it before or after that clip (by centre), pushing later clips."""
        tr, idx = mv['tr'], mv['idx']
        segs = [s[:] for s in mv['snap']]; lay = self.lay(segs)
        lowest = min(lay[k][0] for k in idx)
        dt = max(dt, -lowest)                                       # never before 0:00
        a0, b0 = lay[mv['i']]                                       # snap the dragged clip's edges to other clips' edges
        edges = [0.0] + [t for k, (a, b) in enumerate(lay) if not segs[k][2] and k not in idx for t in (a, b)]
        tol, best = 8.0 / self.pps, None
        for ed_ in edges:
            for cand in (a0 + dt, b0 + dt):
                d = ed_ - cand
                if abs(d) <= tol and (best is None or abs(d) < abs(best)): best = d
        if best is not None: dt = max(dt + best, -lowest)
        items = []
        for k, s in enumerate(segs):
            if s[2]: continue
            st = lay[k][0] + (dt if k in idx else 0.0)
            items.append((st + (s[1] - s[0]) / 2, st, s, k in idx))
        items.sort(key=lambda r: (r[0], not r[3]))
        out, pos = [], 0.0
        for _, st, s, moved in items:
            st = max(st, pos)                                       # no overlap: later clips are pushed
            if st - pos > 1e-6: out.append([0.0, st - pos, 1])      # automatic empty time
            out.append(s); pos = st + s[1] - s[0]
        live = self.segs(tr); live[:] = out
        ids = {id(s) for _, _, s, moved in items if moved}
        self.normalize(tr)
        self.sel = {k for k, s in enumerate(live) if id(s) in ids}
        self.sync(tr); self.update_size(); self.set_play_t(self.play_t); self.update(); self.changed.emit()

    # --- painting (only the visible rectangle)
    @staticmethod
    def tc(t, step):
        if step < 1:
            d = 3 if step < 0.01 else 2 if step < 0.1 else 1
            return f"{int(t // 60)}:{t % 60:0{d + 3}.{d}f}"
        return f"{int(t // 3600)}:{int(t // 60) % 60:02d}:{int(t) % 60:02d}"

    def paintEvent(self, ev):
        p = QPainter(self); clip, pps, W = ev.rect(), self.pps, self.width()
        p.fillRect(clip, QColor("#1d2023"))
        for k, (name, tr) in enumerate(ROWS):
            y = RULER + k * TH
            p.fillRect(QRect(0, y, W, TH), QColor("#25394a" if tr and tr == self.sel_tr else "#1d2023"))
            p.setPen(QColor("#33383d")); p.drawLine(0, y + TH - 1, W, y + TH - 1)
        p.fillRect(QRect(0, 0, W, RULER), QColor("#31363b"))
        p.setPen(QColor("#1b1e20")); p.drawLine(0, RULER - 1, W, RULER - 1)
        step = next((s for s in (0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 1800, 3600)
                     if s * pps >= 80), 3600)
        p.setPen(QColor("#8a949e"))
        for i in range(max(0, int((clip.left() - 90) / (step * pps))), int((clip.right() + 90) / (step * pps)) + 2):
            x = int(round(i * step * pps))
            p.drawLine(x, RULER - 9, x, RULER); p.drawText(x + 3, RULER - 12, self.tc(i * step, step))
            for j in range(1, 5):                                   # minor ticks
                xm = int(round(x + j * step * pps / 5)); p.drawLine(xm, RULER - 4, xm, RULER)
        for tr, col in (('v', VIDEO_C), ('a', AUDIO_C)):
            y, segs = ROW_Y[tr], self.segs(tr)
            for i, ((a, b), s) in enumerate(zip(self.lay(segs), segs)):
                xa, xb = a * pps, b * pps
                if xb < clip.left() or xa > clip.right(): continue
                selected = i in self.sel and (self.linked or tr == self.sel_tr)
                r = QRectF(xa, y + 2, max(1.0, xb - xa - 1), TH - 4)
                if s[2]:                                            # gap (empty space)
                    if selected:
                        p.setPen(QPen(QColor("#ff8c00"), 2, Qt.DashLine)); p.setBrush(QColor(255, 140, 0, 35))
                        p.drawRect(r.adjusted(1, 1, -1, -1))
                    continue
                p.fillRect(r, QColor(col).lighter(125) if selected else QColor(col))
                if tr == 'a' and self.pyr: self.wave(p, s, xa, xb, y, clip)
                if xb - xa > 24:                                    # Kdenlive-style header strip with the clip name
                    fm = p.fontMetrics()
                    p.fillRect(QRectF(xa, y + 2, max(1.0, xb - xa - 1), 15), QColor(col).darker(140)); p.setPen(QColor("#ffffff"))
                    p.drawText(QRectF(xa + 5, y + 2, max(1.0, xb - xa - 8), 15), Qt.AlignVCenter | Qt.AlignLeft,
                               fm.elidedText(self.name, Qt.ElideRight, max(1, int(xb - xa) - 10)))
                p.setPen(QPen(QColor(col).lighter(175), 1)); p.setBrush(Qt.NoBrush); p.drawRect(r)
                if selected:
                    p.setPen(QPen(QColor("#ff8c00"), 2)); p.setBrush(Qt.NoBrush); p.drawRect(r.adjusted(1, 1, -1, -1))
                nxt = segs[i + 1] if i + 1 < len(segs) else None
                if nxt is not None and not nxt[2] and nxt[0] - s[1] > 0.001:   # "source removed here" marker
                    p.setPen(QPen(QColor("#ff9f1a"), 2)); p.drawLine(QLineF(xb, y + 2, xb, y + TH - 2))
                    p.setBrush(QColor("#ff9f1a")); p.setPen(Qt.NoPen)
                    p.drawPolygon(QPolygonF([QPointF(xb - 7, y + 2), QPointF(xb + 7, y + 2), QPointF(xb, y + 13)]))
            if self.locked[tr]: p.fillRect(QRect(0, y, W, TH), QColor(0, 0, 0, 90))
        if self.tool == 'razor' and self.hover_x >= 0:
            hx = self.hover_x
            p.setPen(QPen(QColor("#ffffff"), 1, Qt.DashLine)); p.drawLine(QLineF(hx, RULER, hx, H))
            t = hx / pps; label = f"{int(t // 60)}:{t % 60:06.3f}"
            p.fillRect(QRectF(hx + 4, 3, 80, 16), QColor("#3daee9")); p.setPen(QColor("#ffffff"))
            p.drawText(int(hx) + 8, 15, label)
        if self.mq and self.mq['started'] and self.mq['rect'] is not None:        # selection rectangle
            p.setPen(QPen(QColor("#3daee9"), 1)); p.setBrush(QColor(61, 174, 233, 55)); p.drawRect(self.mq['rect'])

    def wave(self, p, s, xa, xb, y, clip):
        lv = self.pyr; k = max(0, min(len(lv) - 1, int(math.log2(max(1.0, 1000.0 / self.pps)))))
        x0, x1 = max(int(xa), clip.left()), min(int(xb), clip.right() + 1)
        if x1 <= x0: return
        xs = np.arange(x0, x1)
        ix = np.clip(((s[0] + (xs - xa) / self.pps) * 1000).astype(np.int64) >> k, 0, len(lv[k]) - 1)
        mid, amp = y + (TH + 15) / 2, (TH - 19) / 2 - 1
        h = lv[k][ix] * amp
        pts = [QPointF(float(x), mid - float(v)) for x, v in zip(xs, h)]
        pts += [QPointF(float(x), mid + float(v)) for x, v in zip(xs[::-1], h[::-1])]
        p.setPen(Qt.NoPen); p.setBrush(QColor("#52e3b0")); p.drawPolygon(QPolygonF(pts))

    def snap_x(self, x):
        px = self.play_t * self.pps
        return px if abs(x - px) < 8 else x          # razor snaps to the playhead

    def set_hover(self, x):
        old, self.hover_x = self.hover_x, (self.snap_x(x) if x >= 0 else -1.0)
        for xx in (old, self.hover_x):
            if xx >= 0: self.update(QRect(int(xx) - 4, 0, 96, H))

    # --- hit testing
    def track_at(self, y):
        for tr, ty in ROW_Y.items():
            if ty <= y < ty + TH: return tr

    def clip_at(self, tr, x):
        t = x / self.pps
        for i, (a, b) in enumerate(self.lay(self.segs(tr))):
            if a <= t < b: return i

    def edge_at(self, tr, x):
        """Trim handle under x: the NEAREST clip edge within 10 px (was 6 px and took the first clip found,
        which made short fragments from silence cuts hard to grab)."""
        segs = self.segs(tr); best = None
        for i, (a, b) in enumerate(self.lay(segs)):
            if segs[i][2]: continue
            for d, side in ((abs(x - a * self.pps), 0), (abs(x - b * self.pps), 1)):
                if d <= 10 and (best is None or d < best[0]): best = (d, i, side)
        return None if best is None else (best[1], best[2])

    def marker_at(self, x, y):
        for tr, ty in ROW_Y.items():
            if ty <= y <= ty + 16:
                segs, lay = self.segs(tr), self.lay(self.segs(tr))
                for i in range(len(segs) - 1):
                    if (not segs[i][2] and not segs[i + 1][2] and segs[i + 1][0] - segs[i][1] > 0.001
                            and abs(x - lay[i][1] * self.pps) <= 8):
                        return tr, i

    # --- mouse
    def scrub_to(self, x, force=False):
        now = time.perf_counter()
        if force or now - self.last_scrub > 0.03:
            self.last_scrub = now; self.seek.emit(round(max(0.0, x + self.scrub_dx) / self.pps, 3))

    def mousePressEvent(self, e):
        x, y, gp = e.position().x(), e.position().y(), e.globalPosition().toPoint()
        tr = self.track_at(y)
        if e.button() == Qt.RightButton:
            if tr: self.clip_menu(tr, x, gp)
            return
        if e.button() != Qt.LeftButton: return
        self.interact.emit()
        if y < RULER:
            self.scrub_dx = 0.0; self.scrub = True; return self.scrub_to(x, True)
        if self.tool == 'razor':
            if tr and self.ed(tr):
                t = round(self.snap_x(x) / self.pps, 3)                  # exactly the position shown by the razor line (1 ms)
                self.push_undo()
                if self.split_at(tr, t): self.sync(tr); self.after_edit()
                else: self.undo_stack.pop()
            return
        m = self.marker_at(x, y)
        if m: return self.marker_menu(*m, gp)
        if not tr:                                                  # V2 / A2 rows: still an empty area
            return self.begin_marquee(x, y, e.modifiers(), None)
        if self.sel_tr != tr: self.sel_tr = tr; self.active_changed.emit()
        hit = self.edge_at(tr, x)
        if hit:
            if not self.ed(tr): return
            self.push_undo(); self.drag = (tr, hit[0], hit[1], x, [s[:] for s in self.segs(tr)]); return
        i = self.clip_at(tr, x); segs = self.segs(tr)
        ctrl, shift = bool(e.modifiers() & Qt.ControlModifier), bool(e.modifiers() & Qt.ShiftModifier)
        collapse = False
        if i is None or segs[i][2]:                                 # empty space / gap
            return self.begin_marquee(x, y, e.modifiers(), i)
        if i is None: self.sel = set()
        elif shift and self.anchor is not None and self.anchor < len(segs):      # Shift = select the whole range of clips
            lo, hi = sorted((self.anchor, i))
            self.sel = {k for k in range(lo, hi + 1) if not segs[k][2]} or {i}
        elif ctrl: self.sel ^= {i}; self.anchor = i                               # Ctrl = add / remove one clip
        else:
            if i in self.sel and len(self.sel) > 1: collapse = True               # keep the group so it can be dragged together
            else: self.sel = {i}
            self.anchor = i
        self.update()
        if shift or ctrl: return
        self.scrub_dx = 0.0
        self.scrub_to(x, True)                                      # click on a clip: playhead jumps there, drag moves the clip(s)
        idx = {k for k in self.sel if k < len(segs) and not segs[k][2]} or {i}
        self.mv = dict(tr=tr, i=i, idx=idx, x0=x, snap=[s[:] for s in segs], started=False, collapse=collapse)

    def mouseMoveEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if self.scrub: return self.scrub_to(x)
        if self.mq:
            mq = self.mq
            if not mq['started']:
                if abs(x - mq['x0']) < 4 and abs(y - mq['y0']) < 4: return      # a plain click is not a drag
                mq['started'] = True; self.setCursor(Qt.CrossCursor)
            if self.scroll: self.scroll.ensureVisible(int(x), RULER + 2, 40, 0)  # auto-scroll near the edges
            return self.marquee_update(x, y)
        if self.mv:
            mv = self.mv
            if not mv['started']:
                if abs(x - mv['x0']) < 4: return                   # a plain click is not a drag
                if not self.ed(mv['tr']): self.mv = None; return
                self.push_undo(); mv['started'] = True; self.setCursor(Qt.ClosedHandCursor)
            return self.move_selection(mv, round((x - mv['x0']) / self.pps, 3))
        if self.drag:
            tr, i, w, x0, snap = self.drag
            self.segs(tr)[:] = [s[:] for s in snap]                  # always recompute from the original state
            self.trim(tr, i, w, round((x - x0) / self.pps, 3))
            self.normalize(tr); self.sync(tr)
            self.update_size(); self.set_play_t(self.play_t); self.update(); self.changed.emit()
        elif self.tool == 'razor':
            if self.track_at(y): self.interact.emit()               # razor hover: playback pauses while you choose the cut
            self.set_hover(x if self.track_at(y) else -1.0)
        else:
            tr = self.track_at(y)
            ci = self.clip_at(tr, x) if tr else None
            over_clip = ci is not None and not self.segs(tr)[ci][2]
            self.setCursor(Qt.SizeHorCursor if (tr and self.edge_at(tr, x)) else Qt.OpenHandCursor if over_clip else Qt.ArrowCursor)

    def mouseReleaseEvent(self, e):
        if self.mq:
            self.mq = None; self.setCursor(Qt.ArrowCursor); self.update(); return
        if self.mv:
            mv, self.mv = self.mv, None
            self.setCursor(Qt.OpenHandCursor)
            if mv['started']: self.changed.emit()
            elif mv['collapse']: self.sel = {mv['i']}; self.update()     # plain click inside a group: select just that clip
            return
        if self.scrub: self.scrub_to(e.position().x(), True)
        was = self.drag; self.drag, self.scrub = None, False
        if was: self.changed.emit()

    def leaveEvent(self, e): self.set_hover(-1.0)

    def wheelEvent(self, e):
        d = e.angleDelta().y() or e.angleDelta().x()
        if e.modifiers() & Qt.ControlModifier: self.zoom_req.emit(1.25 if d > 0 else 0.8, e.position().x())
        elif self.scroll: hb = self.scroll.horizontalScrollBar(); hb.setValue(hb.value() - d)
        e.accept()

    # --- menus
    def marker_menu(self, tr, i, pos):
        segs = self.segs(tr); gap = segs[i + 1][0] - segs[i][1]
        m = QMenu(self)
        a_all = m.addAction(T('رجّع كل المحذوف ({0:.3f} ثانية)').format(gap))
        a_l = m.addAction(T("رجّع ثانية بعد المقطع السابق"))
        a_r = m.addAction(T("رجّع ثانية قبل المقطع الجاي"))
        a_c = m.addAction(T("رجّع مقدار مخصّص…"))
        ch = m.exec(pos)
        if ch == a_all: self.restore(tr, i, gap, 'l')
        elif ch == a_l: self.restore(tr, i, 1.0, 'l')
        elif ch == a_r: self.restore(tr, i, 1.0, 'r')
        elif ch == a_c:
            v, ok = ask_number(self, T("استرجاع"), T("الثواني (بعد المقطع السابق):"), min(1.0, gap), 0.001, gap, 3)
            if ok: self.restore(tr, i, v, 'l')

    def clip_menu(self, tr, x, pos):
        i = self.clip_at(tr, x)
        if not self.ed(tr): return
        t = round(min(self.snap_x(x) / self.pps, self.total(tr)), 3)
        m = QMenu(self)
        a_copy = a_cut = a_split = a_del = a_exp = a_rm = None
        if i is not None and self.segs(tr)[i][2]:
            a_rm = m.addAction(T("شيل الفراغ (E)"))
        elif i is not None:
            n = len([k for k in self.sel if k < len(self.segs(tr)) and not self.segs(tr)[k][2]]) if (i in self.sel and self.sel_tr == tr) else 1
            a_copy = m.addAction(T("نسخ  (Ctrl+C)") if n < 2 else T('نسخ المحدد ({0} مقاطع)  (Ctrl+C)').format(n))
            a_cut = m.addAction(T("كات  (Ctrl+X)") if n < 2 else T('كات للمحدد ({0} مقاطع)  (Ctrl+X)').format(n))
            m.addSeparator()
            a_split, a_del = m.addAction(T("قص هنا")), m.addAction(T("حذف المقطع") if n < 2 else T('حذف المحدد ({0} مقاطع)').format(n))
            a_exp = m.addAction(T("تصدير هذا المقطع لحاله") if n < 2 else T('تصدير المحدد ({0} مقاطع)').format(n))
        a_paste = None
        if self.clipboard:
            if not m.isEmpty(): m.addSeparator()
            a_paste = m.addAction(T('لصق هنا ({0} مقطع)').format(len(self.clipboard)))
        if m.isEmpty(): return
        ch = m.exec(pos)
        if ch is None: return
        if ch == a_paste: return self.paste_at(t)
        if ch in (a_copy, a_cut):
            if not (i in self.sel and self.sel_tr == tr): self.sel, self.sel_tr = {i}, tr; self.update()
            return self.copy_selected() if ch == a_copy else self.cut_selected()
        if ch == a_exp:
            if not (i in self.sel and self.sel_tr == tr): self.sel, self.sel_tr = {i}, tr; self.update()
            return self.export_req.emit()
        if ch == a_split:
            self.push_undo()
            if self.split_at(tr, t): self.sync(tr); self.after_edit()
            else: self.undo_stack.pop()
        else:
            if not (ch == a_del and i in self.sel and self.sel_tr == tr): self.sel, self.sel_tr = {i}, tr
            if ch == a_del: self.delete_selected()
            elif ch == a_rm: self.remove_space()

class TrackHeaders(QWidget):
    """Left column like Kdenlive: track names, icons and lock."""
    def __init__(self, tl):
        super().__init__(); self.tl = tl; self.setFixedSize(HEADER_W, H)

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#2a2e32"))
        p.setPen(QColor("#3daee9")); p.drawText(QRect(10, 0, 24, RULER), Qt.AlignVCenter, "✦")
        p.setPen(QColor("#eff0f1")); p.drawText(QRect(36, 0, HEADER_W - 36, RULER), Qt.AlignVCenter, T("التسلسل"))
        for k, (name, tr) in enumerate(ROWS):
            y = RULER + k * TH
            active = tr is not None and tr == self.tl.sel_tr
            p.fillRect(QRect(0, y, HEADER_W, TH), QColor("#25394a" if active else "#232629"))
            p.setPen(QColor("#33383d")); p.drawLine(0, y + TH - 1, HEADER_W, y + TH - 1)
            p.setPen(QColor("#9aa4ad")); p.drawText(QRect(6, y + 6, 18, 20), Qt.AlignCenter, "⌄")
            p.fillRect(QRect(28, y + 8, 22, 16), QColor("#3cc47c")); p.setPen(QColor("#10261a"))
            p.drawText(QRect(28, y + 8, 22, 16), Qt.AlignCenter, name)
            p.setPen(QColor("#9aa4ad"))
            p.drawText(QRect(58, y + 6, 22, 20), Qt.AlignCenter, "✦")
            p.drawText(QRect(86, y + 6, 22, 20), Qt.AlignCenter, "🎞" if name[0] == "V" else "🔊")
            locked = tr is not None and self.tl.locked[tr]
            p.drawText(QRect(114, y + 6, 22, 20), Qt.AlignCenter, "🔒" if locked else "🔓")

    def mousePressEvent(self, e):
        k = int((e.position().y() - RULER) // TH)
        if 0 <= k < len(ROWS) and ROWS[k][1]:
            tr = ROWS[k][1]
            if 110 <= e.position().x() <= 140: self.tl.locked[tr] = not self.tl.locked[tr]
            else: self.tl.sel_tr = tr
            self.tl.update(); self.update()

class JumpSlider(QSlider):
    """Clicking anywhere on the groove jumps there and dragging scrubs (like Kdenlive's monitor ruler)."""
    moved = Signal(int)
    def _at(self, e):
        v = QStyle.sliderValueFromPosition(self.minimum(), self.maximum(), int(e.position().x()), max(1, self.width()), False)
        self.setValue(v); self.moved.emit(v)
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton: self.setSliderDown(True); self._at(e)
    def mouseMoveEvent(self, e):
        if self.isSliderDown(): self._at(e)
    def mouseReleaseEvent(self, e):
        if self.isSliderDown(): self.setSliderDown(False)

# ------------------------------------------------------------ Main window
DARK = """
QWidget { background:#232629; color:#eff0f1; font-size:13px; }
QMenuBar { background:#31363b; border-bottom:1px solid #1b1e20; }
QMenuBar::item { background:transparent; padding:5px 12px; } QMenuBar::item:selected { background:#3daee9; }
QPushButton, QToolButton, QComboBox { background:#31363b; border:1px solid #4d4d4d; border-radius:3px; padding:4px 8px; }
QPushButton:hover, QToolButton:hover { background:#3b4146; }
QPushButton:checked { background:#3daee9; color:#ffffff; border-color:#3daee9; }
QToolButton::menu-indicator { image:none; }
QDoubleSpinBox { background:#1b1e20; border:1px solid #4d4d4d; padding:2px 4px; }
QScrollArea { border:none; }
QScrollBar:horizontal { background:#1d2023; height:12px; }
QScrollBar::handle:horizontal { background:#4d5258; border-radius:5px; min-width:30px; }
QMenu { background:#31363b; border:1px solid #4d4d4d; } QMenu::item { padding:5px 22px; }
QMenu::item:selected { background:#3daee9; }
QFrame#panel { background:#232629; border:1px solid #1b1e20; }
QLabel#title { background:#2a2e32; padding:4px 8px; font-weight:bold; border-bottom:1px solid #1b1e20; }
QLabel#hint { color:#8a949e; }
QStatusBar { background:#2a2e32; border-top:1px solid #1b1e20; }
QSlider::groove:horizontal { height:4px; background:#1b1e20; border-radius:2px; }
QSlider::sub-page:horizontal { background:#3daee9; border-radius:2px; }
QSlider::handle:horizontal { background:#eff0f1; width:10px; margin:-5px 0; border-radius:5px; }
"""

class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ملخصين الجدد"); self.resize(1280, 880); self.setAcceptDrops(True)
        self.path, self.audio, self.proc, self.loader, self.pproc, self.fps = None, None, None, None, None, 0.0
        self.export_dir, self.export_title, self.export_next = "", "", 1
        self.last_pos, self.last_wall, self.hold_until = 0, 0.0, 0.0
        self.silence_after, self.silence_sel = None, (set(), 'v')
        self.jobs, self.job_total = [], 0
        self.job_fmt, self.job_index, self.job_secs = None, 0, 0.0
        self.export_h = 1080                    # chosen export quality (short side in px, 0 = original)
        self.job_buf, self.job_streams, self.job_cancelled = "", (False, False), False

        self.placeholder = QLabel(T("اسحب وأفلت ملف فيديو أو صوت هنا\nأو اضغط «فتح»"))
        self.placeholder.setAlignment(Qt.AlignCenter)
        self.placeholder.setStyleSheet("color:#8a949e; font-size:20px; background:#111;")
        # Two players: while one plays, the other is pre-seeked to the next clip -> instant jumps
        self.stack = QWidget(); sl = QStackedLayout(self.stack); sl.setStackingMode(QStackedLayout.StackAll)
        self.vids, self.players, self.aouts, self.ready_t = [], [], [], [0.0, 0.0]
        for k in range(2):
            vw, pl, ao = QVideoWidget(), QMediaPlayer(), QAudioOutput()
            pl.setAudioOutput(ao); pl.setVideoOutput(vw); sl.addWidget(vw)
            try: vw.videoSink().videoFrameChanged.connect(lambda f, k=k: self.ready_t.__setitem__(k, time.perf_counter()))
            except AttributeError: pass
            self.vids.append(vw); self.players.append(pl); self.aouts.append(ao)
        sl.addWidget(self.placeholder)
        self.cur, self.prep_idx, self.prep_time = 0, -1, 0.0
        self.play_ci = None
        self.use_hw, self.job_cur = True, None                     # hardware encoder first, software if it fails
        self.sources, self.active0, self.psrc = [], None, [-1, -1]   # source files on the timeline, player -> file
        self.tl = Timeline(); self.headers = TrackHeaders(self.tl)
        self.scroll = QScrollArea(); self.scroll.setWidget(self.tl); self.scroll.setFixedHeight(H + 16)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff); self.tl.scroll = self.scroll
        self.tl.seek.connect(self.seek_comp)
        self.tl.reveal.connect(self.reveal_range)
        self.tl.changed.connect(self.on_changed)
        self.tl.active_changed.connect(self.headers.update); self.tl.interact.connect(self.pause_playback)
        self.tl.export_req.connect(self.export_selected)
        self.tl.notice.connect(lambda s: self.status.setText(s))
        self.tl.zoom_req.connect(lambda f, x: self.set_zoom(self.tl.pps * f, x))

        def btn(text, fn=None, checkable=False, tip=None):
            b = QPushButton(text); b.setFocusPolicy(Qt.NoFocus); b.setCheckable(checkable)
            if fn: b.clicked.connect(fn)
            if tip: b.setToolTip(tip)
            return b
        def spin(v, lo, hi, st, suf, dec=2):
            s = QDoubleSpinBox(); s.setLocale(QLocale(QLocale.English, QLocale.UnitedStates)); s.setDecimals(dec)
            s.setRange(lo, hi); s.setSingleStep(st); s.setValue(v); s.setSuffix(suf)
            s.setLayoutDirection(Qt.LeftToRight); s.setAlignment(Qt.AlignLeft | Qt.AlignVCenter); return s
        def ltr(w): w.setLayoutDirection(Qt.LeftToRight); return w
        def panel(text):
            f = QFrame(); f.setObjectName("panel"); v = QVBoxLayout(f); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(0)
            t = QLabel(text); t.setObjectName("title"); v.addWidget(t); return f, v
        def row(label, w):
            c = QWidget(); h = QHBoxLayout(c); h.setContentsMargins(0, 0, 0, 0); label.setMinimumWidth(95)
            h.addWidget(label); h.addWidget(w, 1); return c




        # ---------------- silence-removal panel (like Kdenlive's side panels)
        self.thr, self.minsil, self.pad = spin(-35, -80, 0, 1, " dB", 1), spin(0.004, 0.001, 10, 0.01, " s", 3), spin(0.090, 0, 1, 0.001, " s", 3)
        self.ai_thr = spin(0.5, 0.01, 0.95, 0.01, "")
        self.ai_thr.setToolTip(T("أعلى = أشد (يحذف أكثر). أقل = يخلّي أكثر."))
        self.engine = QComboBox(); self.engine.addItems(["dB", "Silero VAD"]); self.engine.setFocusPolicy(Qt.NoFocus)
        self.engine.currentIndexChanged.connect(self.engine_changed)
        self.lbl_thr, self.lbl_ai = QLabel(T("حد الصمت")), QLabel(T("حد الكلام"))
        self.row_thr, self.row_ai = row(self.lbl_thr, self.thr), row(self.lbl_ai, self.ai_thr)
        self.vad_probs, self.vadw = None, None
        hint = QLabel(T("يعمل على المقاطع المحددة، وإذا لم يكن هناك تحديد يعمل على كل المقاطع.\nShift + اسحب من مكان فارغ لرسم مربع تحديد، واسحب المقطع لتحريكه.")); hint.setObjectName("hint"); hint.setWordWrap(True)
        b_silence = btn(T("✂  شيل الصمت"), self.detect, tip=T("يُطبَّق على المقاطع المحددة، أو على كل المقاطع إذا لم يكن هناك تحديد"))
        b_silence.setStyleSheet("QPushButton{background:#3daee9;color:#fff;font-weight:bold;padding:8px;border:none;} QPushButton:hover{background:#4db8f0;}")
        self.b_silence = b_silence
        sp, sv = panel(T("إزالة الصمت")); body = QWidget(); bl = QVBoxLayout(body); bl.setContentsMargins(10, 10, 10, 10); bl.setSpacing(8)
        bl.addWidget(btn(T("📂  فتح ملف"), self.open_dialog)); bl.addSpacing(6)
        bl.addWidget(row(QLabel(T("المحرّك")), self.engine)); bl.addWidget(self.row_thr); bl.addWidget(self.row_ai)
        bl.addWidget(row(QLabel(T("أقل مدة صمت")), self.minsil)); bl.addWidget(row(QLabel(T("هامش قبل/بعد")), self.pad))
        bl.addWidget(hint); bl.addWidget(b_silence); bl.addStretch(1)
        bl.addWidget(btn(T("💾  تصدير المحدد فقط"), self.export_selected, tip=T("يصدّر المقاطع المحددة بس، بدل كل الفيديو")))
        bl.addWidget(btn(T("💾  تصدير الكل"), self.export))
        bl.addWidget(btn(T("⛔  إلغاء التصدير"), self.cancel_export))
        sv.addWidget(body, 1); sp.setFixedWidth(290)

        # ---------------- monitor (video + seek ruler + transport)
        mp, mv = panel(T("مراقب المشروع")); mv.addWidget(self.stack, 1)
        self.mslider = ltr(JumpSlider(Qt.Horizontal)); self.mslider.setRange(0, 1); self.mslider.setFocusPolicy(Qt.NoFocus)
        self.mslider.moved.connect(lambda v: (self.pause_playback(), self.seek_comp(round(v / 1000, 3)))); mv.addWidget(self.mslider)
        self.play_btn = btn("▶", self.toggle, tip=T("تشغيل / إيقاف مؤقت (Space)")); self.play_btn.setFixedWidth(46)
        self.tc = QLabel("00:00:00.000 / 00:00:00.000"); self.tc.setStyleSheet("font-family:monospace; font-size:14px; color:#3daee9;")
        self.proxy_cb = QCheckBox(T("معاينة سلسة (بروكسي)")); self.proxy_cb.setChecked(True)
        self.proxy_cb.setFocusPolicy(Qt.NoFocus); self.proxy_cb.toggled.connect(self.proxy_toggled)
        self.pstat = QLabel("")
        bar = ltr(QWidget()); mon = QHBoxLayout(bar); mon.setContentsMargins(8, 6, 8, 6)
        mon.addWidget(self.tc); mon.addStretch()
        for w in (btn("⏮", lambda: self.seek_comp(0.0), tip=T("للبداية (Home)")), btn("◀", lambda: self.step(-1), tip=T("إطار للخلف (←)")),
                  self.play_btn, btn("▶|", lambda: self.step(1), tip=T("إطار للأمام (→)")),
                  btn("⏭", lambda: self.seek_comp(self.tl.total('v')), tip=T("للنهاية (End)"))):
            mon.addWidget(w)
        mon.addStretch(); mon.addWidget(self.pstat); mon.addWidget(self.proxy_cb)
        mv.addWidget(bar)

        # ---------------- timeline toolbar (Kdenlive-like)
        menu_btn = QToolButton(); menu_btn.setText("☰"); menu_btn.setPopupMode(QToolButton.InstantPopup)
        menu_btn.setFocusPolicy(Qt.NoFocus)
        mn = QMenu(menu_btn)
        mn.addAction(T("فتح…"), self.open_dialog); mn.addAction(T("تصدير…"), self.export)
        mn.addAction(T("سدّ كل الفراغات (Shift+E)"), lambda: self.tl.remove_space(True)); mn.addAction(T("ملائمة الخط الزمني"), self.fit)
        menu_btn.setMenu(mn)
        self.mode = QComboBox(); self.mode.addItems([T("الوضع العادي"), T("وضع الإزاحة (Ripple)")]); self.mode.setFocusPolicy(Qt.NoFocus)
        self.mode.currentIndexChanged.connect(lambda i: setattr(self.tl, 'ripple', i == 1))
        self.b_sel, self.b_razor = btn("↖", checkable=True, tip=T("أداة التحديد (V)")), btn("✂", checkable=True, tip=T("أداة الشفرة (X)"))
        self.b_sel.setChecked(True)
        grp = QButtonGroup(self); grp.setExclusive(True); grp.addButton(self.b_sel); grp.addButton(self.b_razor)
        self.b_sel.clicked.connect(lambda: self.tl.set_tool('select')); self.b_razor.clicked.connect(lambda: self.tl.set_tool('razor'))
        self.b_link = btn(T("🔗 مربوط"), self.set_link, True, T("ربط / فصل الفيديو والصوت")); self.b_link.setChecked(True)
        self.tc2 = ltr(QLabel("00:00:00.000 / 00:00:00.000")); self.tc2.setStyleSheet("font-family:monospace;")
        self.zoom = ltr(QSlider(Qt.Horizontal)); self.zoom.setRange(0, 100); self.zoom.setFixedWidth(130)
        self.zoom.valueChanged.connect(lambda v: self.set_zoom(0.5 * 40000 ** (v / 100)))
        tbw = QWidget(); tb = QHBoxLayout(tbw); tb.setContentsMargins(6, 6, 6, 6)
        for w in (menu_btn, self.mode, self.b_sel, self.b_razor,
                  btn(T("قص (F)"), self.tl.split_playhead, tip=T("قص عند المؤشر (F / S)")),
                  btn(T("حذف"), self.tl.delete_selected, tip=T("حذف المحدد (Del)")),
                  btn(T("شيل الفراغ (E)"), self.tl.remove_space, tip=T("يحذف الفراغ الفارغ (E)")),
                  btn("↶", self.tl.undo, tip=T("تراجع (Ctrl+Z)")), btn("↷", self.tl.redo, tip=T("إعادة (Ctrl+Shift+Z)")),
                  self.b_link, self.tc2):
            tb.addWidget(w)
        tb.addStretch()
        for w in (QLabel(T("تكبير")), self.zoom, btn(T("ملائمة"), self.fit, tip=T("ملائمة الخط الزمني للشاشة"))): tb.addWidget(w)
        self.status = QLabel(T("جاهز"))

        tracks_w = ltr(QWidget()); tracks = QHBoxLayout(tracks_w); tracks.setSpacing(0); tracks.setContentsMargins(0, 0, 0, 0)
        tracks.addWidget(self.headers, 0, Qt.AlignTop); tracks.addWidget(self.scroll, 1)
        tp, tv = panel(T("الخط الزمني")); tv.addWidget(tbw); tv.addWidget(tracks_w)

        top = QHBoxLayout(); top.setSpacing(6); top.addWidget(sp); top.addWidget(mp, 1)
        lay = QVBoxLayout(); lay.setContentsMargins(6, 6, 6, 6); lay.setSpacing(6)
        lay.addLayout(top, 1); lay.addWidget(tp)
        c = QWidget(); c.setLayout(lay); self.setCentralWidget(c)
        self.statusBar().addWidget(self.status, 1)

        # ---------------- menu bar (Kdenlive-like)
        mb = self.menuBar()
        self.project_path = None
        self.dirty = False
        self.autosave_timer = QTimer(self)
        self.autosave_timer.setInterval(60000)
        self.autosave_timer.timeout.connect(self.autosave)
        self.autosave_timer.start()
        m = mb.addMenu(T("ملف"))
        m.addAction(T("حفظ  (Ctrl+S)"), self.save); m.addAction(T("حفظ باسم…"), self.save_as)
        m.addAction(T("فتح…  (Ctrl+O)"), self.open_dialog); m.addAction(T("إضافة فيديو للمشروع…"), self.add_media); m.addAction(T("تصدير…"), self.export); m.addAction(T("تصدير المحدد فقط…"), self.export_selected); m.addAction(T("إزالة ملف من المشروع…"), self.remove_source); m.addAction(T("اختصارات لوحة المفاتيح"), self.show_shortcuts)
        m.addSeparator(); m.addAction(T("خروج"), self.close)
        m = mb.addMenu(T("تحرير"))
        m.addAction(T("تراجع  (Ctrl+Z)"), self.tl.undo); m.addAction(T("إعادة  (Ctrl+Shift+Z)"), self.tl.redo); m.addSeparator()
        m.addAction(T("نسخ  (Ctrl+C)"), lambda: self.tl.copy_selected()); m.addAction(T("كات  (Ctrl+X)"), lambda: self.tl.cut_selected()); m.addAction(T("لصق عند المؤشر  (Ctrl+V)"), lambda: self.tl.paste_at()); m.addSeparator()
        m.addAction(T("تحديد الكل  (Ctrl+A)"), self.tl.select_all); m.addAction(T("قص عند المؤشر  (F)"), self.tl.split_playhead)
        m.addAction(T("حذف  (Del)"), self.tl.delete_selected); m.addAction(T("شيل الفراغ  (E)"), lambda: self.tl.remove_space(False))
        m.addAction(T("سدّ كل الفراغات  (Shift+E)"), lambda: self.tl.remove_space(True))
        m = mb.addMenu(T("عرض"))
        m.addAction(T("اذهب إلى وقت…  (Ctrl+G)"), self.goto_time); m.addAction(T("ملائمة الخط الزمني"), self.fit)
        m.addAction(T("تكبير  (Ctrl+=)"), lambda: self.set_zoom(self.tl.pps * 1.25)); m.addAction(T("تصغير  (Ctrl+-)"), lambda: self.set_zoom(self.tl.pps * 0.8))
        m = mb.addMenu(T("مشروع")); m.addAction(T("شيل الصمت"), self.detect)
        m = mb.addMenu(T("مساعدة")); m.addAction(T("اختصارات لوحة المفاتيح"), self.show_keys); m.addAction(T("التحقق من التحديثات"), lambda: self.check_updates(True)); m.addAction(T("حول البرنامج"), self.show_about)
        if LANG == "ar":   # Arabic reads right to left: "ملف" stays at the right end, "مساعدة" moves to the left end
            _acts = mb.actions()
            for _a in _acts: mb.removeAction(_a)
            for _a in reversed(_acts): mb.addAction(_a)

        for key, fn in (("Space", self.toggle), ("V", lambda: self.pick('select')), ("X", lambda: self.pick('razor')),
                        ("F", self.tl.split_playhead), ("S", self.tl.split_playhead),
                        ("E", self.tl.remove_space), ("Shift+E", lambda: self.tl.remove_space(True)),
                        ("Delete", self.tl.delete_selected), ("Backspace", self.tl.delete_selected),
                        ("Ctrl+Z", self.tl.undo), ("Ctrl+Shift+Z", self.tl.redo), ("Ctrl+Y", self.tl.redo),
                        ("Ctrl+A", self.tl.select_all), ("Ctrl+O", self.open_dialog),
                        ("Ctrl+C", lambda: self.tl.copy_selected()), ("Ctrl+X", lambda: self.tl.cut_selected()), ("Ctrl+V", lambda: self.tl.paste_at()),
                        ("Ctrl+S", self.save),
                        ("Left", lambda: self.step(-1)), ("Right", lambda: self.step(1)),
                        ("Shift+Left", lambda: self.step(-25)), ("Shift+Right", lambda: self.step(25)),
                        ("Ctrl+Left", lambda: self.nudge(-0.001)), ("Ctrl+Right", lambda: self.nudge(0.001)),
                        ("Ctrl+Shift+Left", lambda: self.nudge(-0.01)), ("Ctrl+Shift+Right", lambda: self.nudge(0.01)), ("Ctrl+G", self.goto_time),
                        ("Home", lambda: self.seek_comp(0.0)), ("End", lambda: self.seek_comp(self.tl.total('v'))),
                        ("Ctrl+=", lambda: self.set_zoom(self.tl.pps * 1.25)), ("Ctrl+-", lambda: self.set_zoom(self.tl.pps * 0.8))):
            QShortcut(QKeySequence(key), self, activated=fn)

        self.timer = QTimer(self); self.timer.setInterval(16); self.timer.timeout.connect(self.tick); self.timer.start()
        # --- AR | EN switch, top-left. Switching rebuilds the window in the new language and keeps the project. Switching rebuilds the window in the new language and keeps the project.
        self.lang_btns = {}
        lang_wrap = QFrame(); lang_wrap.setObjectName("langSwitch")
        ll = QHBoxLayout(lang_wrap); ll.setContentsMargins(3, 3, 3, 3); ll.setSpacing(2)
        grp = QButtonGroup(self); grp.setExclusive(True)
        for code, text in (("ar", "AR"), ("en", "EN")):
            btn = QPushButton(text); btn.setCheckable(True); btn.setChecked(LANG == code)
            btn.setCursor(Qt.PointingHandCursor); btn.setFixedSize(40, 22)
            btn.clicked.connect(lambda _=False, c=code: self.switch_language(c))
            grp.addButton(btn); ll.addWidget(btn); self.lang_btns[code] = btn
        lang_wrap.setStyleSheet("#langSwitch{background:#2b2f36;border:1px solid #3a3f47;border-radius:6px;}"
                                "QPushButton{background:transparent;color:#9aa3ad;border:none;border-radius:4px;font-size:11px;font-weight:600;}"
                                "QPushButton:hover{color:#e6e9ee;}"
                                "QPushButton:checked{background:#3daee9;color:#ffffff;}")
        # same row: AR | EN at the far left. Arabic: menus stay on the right. English: menus move to the left, right after the switch.
        mb = self.menuBar()
        row = QWidget(); row.setLayoutDirection(Qt.LeftToRight)
        rl = QHBoxLayout(row); rl.setContentsMargins(6, 2, 6, 2); rl.setSpacing(8)
        # the menu bar takes the rest of the row; its items sit at the right (Arabic) or the left (English)
        rl.addWidget(lang_wrap)
        mb.setLayoutDirection(Qt.LeftToRight)   # the order is set above, so the bar itself stays left-to-right
        if LANG == "ar":     # Arabic: the menus sit at the right end of the row
            rl.addStretch(1); rl.addWidget(mb)
        else:                # English: the menus sit right after the switch, on the left
            mb.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed); rl.addWidget(mb, 1)
        self.centralWidget().layout().insertWidget(0, row)
        self.zoom.setValue(40); self.update_status(); self.engine_changed(0)

    def pause_playback(self):
        if self.path and self.player.playbackState() == PLAYING: self.player.pause()

    def nudge(self, dt):
        if self.path: self.pause_playback(); self.seek_comp(round(self.tl.play_t + dt, 3))

    def goto_time(self):
        if not self.path: return
        txt, ok = ask_text(self, T("اذهب إلى وقت"), T("اكتب الوقت (مثال: 83.456 أو 1:23.456 أو 0:01:23.456):"), f"{self.tl.play_t:.3f}")
        if not ok: return
        t = parse_time(txt)
        if t is None: return self.status.setText(T("صيغة الوقت غير صحيحة."))
        self.pause_playback(); self.seek_comp(round(t, 3))

    def show_keys(self):
        QMessageBox.information(self, T("اختصارات لوحة المفاتيح"),
            T("Space  ←  تشغيل / إيقاف مؤقت\nF أو S  ←  قص عند المؤشر\nX  ←  أداة الشفرة\nV  ←  أداة التحديد\n"
            "Del  ←  حذف المحدد\nE  ←  شيل الفراغ\nShift+E  ←  سدّ كل الفراغات\nCtrl+Z / Ctrl+Shift+Z  ←  تراجع / إعادة\n"
            "Ctrl+C  ←  نسخ المحدد\nCtrl+X  ←  كات (قص للحافظة)\nCtrl+V  ←  لصق عند المؤشر (أو كليك يمين ← لصق هنا)\nCtrl+A  ←  تحديد الكل\nShift + اسحب من مكان فاضي  ←  مربع تحديد (مثل سطح المكتب)\nCtrl+Shift + اسحب  ←  إضافة للتحديد الموجود\nShift + ضغط  ←  تحديد مجموعة مقاطع مرة وحدة\nCtrl + ضغط  ←  إضافة / إزالة مقطع من التحديد\n"
            "اسحب أي مقطع (أو المجموعة المحددة)  ←  تحريكه لأي مكان، والفراغ ينعمل تلقائي\n← →  ←  إطار بإطار  (Shift = 25 إطار)\nHome / End  ←  للبداية / للنهاية\n"
            "Ctrl + ← →  ←  حركة بالملي ثانية (Shift = 10 ملي)\nCtrl+G  ←  اذهب لوقت بالضبط\nCtrl + عجلة الماوس  ←  تكبير / تصغير\n\nدوس على أي مكان بالخط الزمني حتى يروح المؤشر له، وبعدها اضغط F للقص."))

    # --- auto-update
    def update_busy_reason(self):
        """Why the program must not restart right now (an export, a preview build or a file load is running), else None."""
        if (self.proc and self.proc.state() != QProcess.NotRunning) or self.jobs:
            return T("يوجد تصدير قيد التنفيذ الآن.")
        if self.pproc and self.pproc.state() != QProcess.NotRunning:
            return T("المعاينة السلسة قيد التجهيز الآن.")
        if self.loader and self.loader.isRunning():
            return T("يتم تحميل ملف الآن.")
        return None

    def check_updates(self, manual=False):
        if not UPDATE_URL:
            if manual: QMessageBox.information(self, T("التحديث"), T("التحديث التلقائي غير مفعّل في هذه النسخة."))
            return
        # never replace a check that is still running: destroying a running thread closes the whole program
        if getattr(self, "upd_check", None) is not None and self.upd_check.isRunning():
            self.upd_check.manual = self.upd_check.manual or manual      # its result will be shown to the person
            if manual: QMessageBox.information(self, T("التحديث"), T("التحقق من التحديثات جارٍ الآن، انتظر لحظة."))
            return
        chk = UpdateChecker(); chk.manual = manual
        chk.found.connect(lambda r, c=chk: self.update_found(r, c.manual))
        self.upd_check = chk; chk.start()

    def update_found(self, res, manual=False):
        if isinstance(res, str):
            if manual: QMessageBox.warning(self, T("التحديث"), T("تعذر التحقق من التحديثات:\n") + res)
            return
        if res is None:
            if manual: QMessageBox.information(self, T("التحديث"), T('لا توجد تحديثات متوفرة.\nأنت تستخدم أحدث إصدار ({0}).').format(APP_VERSION))
            return
        if res.get("_pending"):                                 # announced, but the zip is not downloadable yet
            if manual: QMessageBox.information(self, T("التحديث"), T('الإصدار {0} اننشر، بس ملفه لسه يتجهز بالسيرفر (ياخذ كم دقيقة).\nجرّب مرة ثانية بعد شوي.').format(res['version']))
            return
        problem = install_problem(res.get("_size", 0))
        if problem:
            if manual: QMessageBox.information(self, T("التحديث"), T("يوجد إصدار جديد {0}.\n").format(res["version"]) + problem)
            return
        busy = self.update_busy_reason()
        if busy:                                            # the silent check just tries again on the next start
            if manual: QMessageBox.information(self, T("التحديث"), busy + T("\nحاول التحديث بعد أن ينتهي."))
            return
        notes = str(res.get("notes", "")).strip()
        txt = T('يتوفر إصدار جديد {0} (الإصدار الحالي {1}).\n').format(res['version'], APP_VERSION) + (T('\nما الجديد:\n{0}\n').format(notes) if notes else "") + \
              T("\nهل تريد التحديث الآن؟ سيُغلق البرنامج ويُعاد فتحه تلقائياً بعد التحديث.")
        if QMessageBox.question(self, T("تحديث جديد"), txt) != QMessageBox.StandardButton.Yes: return
        if self.dirty and self.path:
            if not self.project_path:
                return QMessageBox.warning(self, T("التحديث"), T("توجد تعديلات غير محفوظة. احفظ المشروع أولاً (Ctrl+S) ثم حدّث."))
            self.save()
        dlg = QProgressDialog(T("دا ينزّل التحديث…"), T("إلغاء"), 0, 100, self)
        dlg.setWindowTitle(T("التحديث")); dlg.setWindowModality(Qt.WindowModal); dlg.setMinimumDuration(0); dlg.setAutoClose(False); dlg.setValue(0)
        self.upd_dl = UpdateDownloader(res)
        self.upd_dl.progress.connect(dlg.setValue); self.upd_dl.note.connect(dlg.setLabelText)
        dlg.canceled.connect(lambda: setattr(self.upd_dl, "stop", True))
        self.upd_dl.done.connect(lambda r: self.update_downloaded(r, dlg))
        self.upd_dl.start()

    def update_downloaded(self, res, dlg):
        dlg.close()
        if res == "cancelled": return
        if not (isinstance(res, str) and os.path.isdir(res)):
            return QMessageBox.critical(self, T("التحديث"), T('فشل تنزيل التحديث:\n{0}').format(res))
        try: launch_updater(res)
        except OSError as e: return QMessageBox.critical(self, T("التحديث"), T('تعذر تشغيل المحدّث:\n{0}').format(e))
        self.close(); QApplication.quit()

    def show_about(self):
        QMessageBox.information(self, T("حول البرنامج"), T('ClipCutter {0}\nقص المقاطع وإزالة الصمت بدون ما تخرب الأصل.\nيشتغل بـ Python + FFmpeg + Silero VAD (اختياري).').format(APP_VERSION))

    @property
    def player(self): return self.players[self.cur]      # the player currently on screen

    # --- opening files (dialog, drag & drop, command line)
    def open_dialog(self):
        path, _ = QFileDialog.getOpenFileName(self, T("فتح ملف"), "", T("وسائط (*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.flac)"))
        if path: self.open_path(path)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls(): e.acceptProposedAction()

    def switch_language(self, code):
        """Rebuilds the window in the chosen language. The project (media, timeline, silence and export settings) is carried over."""
        global LANG
        if code == LANG: return
        busy = [p for p in (self.loader, getattr(self, "proc", None), getattr(self, "pproc", None))
                if p is not None and (p.isRunning() if hasattr(p, "isRunning") else p.state() != QProcess.NotRunning)]
        if busy:
            self.lang_btns[LANG].setChecked(True)
            return self.status.setText(T("انتظر حتى تنتهي العملية الحالية، ثم بدّل اللغة."))
        state = os.path.join(tempfile.gettempdir(), "clipcutter_lang_switch.ccproj")
        has_media = bool(self.path)
        if has_media: save_project(state, self.project_data())
        old_path, old_dirty, geo = self.project_path, self.dirty, self.geometry()
        # only the text changes: the layout direction is kept as it was at launch, so nothing moves on the screen
        LANG = code
        QSettings("ملخصين الجدد", "ملخصين الجدد").setValue("lang", code)
        app = QApplication.instance(); install_qt_translator(app, code)
        for pl in self.players: pl.stop()
        self.timer.stop(); self.autosave_timer.stop()
        new = Main(); new.setGeometry(geo); new.show()
        if has_media:
            new.open_project(state)
            new.project_path, new.dirty = old_path, old_dirty
            try: os.remove(state)
            except OSError: pass
        self.close(); self.deleteLater()

    def show_shortcuts(self):
        QMessageBox.information(self, T("اختصارات لوحة المفاتيح"), T(SHORTCUTS_TEXT))

    def remove_source(self):
        """Removes a file that was added to the project: its clips leave the timeline and later files move back."""
        if len(self.sources) <= 1:
            return QMessageBox.information(self, T("إزالة ملف"), T("ما يمكن إزالة الملف الأول (هو أساس المشروع)."))
        names = [os.path.basename(s["path"]) for s in self.sources[1:]]
        name, ok = QInputDialog.getItem(self, T("إزالة ملف من المشروع"), T("اختر الملف (تنحذف مقاطعه من الخط الزمني):"), names, 0, False)
        if not ok: return
        k = names.index(name) + 1
        s = self.sources[k]; a0, a1 = s["off"], s["off"] + s["dur"]; d = s["dur"]
        tl = self.tl; tl.push_undo()
        for tr in (tl.v, tl.a):
            kept = []
            for seg in tr:
                if seg[2]: kept.append(seg); continue                       # gaps stay
                if seg[0] >= a0 - 1e-6 and seg[1] <= a1 + 1e-6: continue    # a clip from this file: removed
                if seg[0] >= a1 - 1e-6: seg[0] -= d; seg[1] -= d            # a clip from a later file: moves back
                kept.append(seg)
            tr[:] = kept
        self.audio = np.concatenate([self.audio[:int(round(a0 * SR))], self.audio[int(round(a1 * SR)):]])
        del self.sources[k]
        for j in range(k, len(self.sources)): self.sources[j]["off"] -= d
        self.tl.file_starts = [x["off"] for x in self.sources]
        self.tl.dur = len(self.audio) / SR
        self.vad_probs = None
        self.set_wave()
        tl.normalize('v'); tl.normalize('a'); tl.after_edit()
        self.set_source(self.active0)
        self.status.setText(T('✔ انحذف {0} من المشروع').format(name))

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if not u.isLocalFile(): continue
            if not self.path: return self.open_path(u.toLocalFile())
            p = self.tl.mapFrom(self, e.position().toPoint())          # where it was dropped
            at = max(0.0, p.x() / self.tl.pps) if self.tl.rect().contains(p) else self.tl.play_t
            return self.add_path(u.toLocalFile(), at)

    def open_path(self, path):
        if self.loader and self.loader.isRunning(): return
        self.status.setText(T('دا يحمّل {0} …').format(os.path.basename(path)))
        self.loader = Loader(path); self.loader.done.connect(lambda r, p=path: self.loaded(p, r)); self.loader.start()

    def load_media(self, path, res):
        """يحمّل الوسائط: الموجة والمشغل فقط، بدون لمس الخط الزمني."""
        self.path, self.audio, self.vad_probs = path, res, None
        self.sources = [{"path": path, "off": 0.0, "dur": len(res) / SR}]; self.active0 = path
        self.tl.file_starts = [0.0]
        dur = len(res) / SR; w = SR // 1000; nb = len(res) // w
        pk = np.abs(res[:nb * w]).reshape(nb, w).max(1)
        self.tl.pyr = build_pyramid((pk / max(float(pk.max()), 1e-6)).astype(np.float32))
        self.tl.dur, self.tl.name = dur, os.path.basename(path)
        self.set_source(path)
        self.placeholder.hide(); self.vids[self.cur].raise_()
        self.setWindowTitle(f"ClipCutter - {os.path.basename(path)}")
        QTimer.singleShot(900, self.read_fps)
        if self.proxy_cb.isChecked(): self.start_proxy(path)

    def loaded(self, path, res):
        """يُستدعى عند فتح ملف جديد: يبدأ الخط الزمني من الفيديو كاملاً."""
        if isinstance(res, str): return QMessageBox.critical(self, T("خطأ"), res)
        if len(res) == 0: return QMessageBox.critical(self, T("خطأ"), T("ما كدرت أقرأ أي صوت من هذا الملف."))
        if self.pproc: self.pproc.kill(); self.pproc = None
        self.set_silence_enabled(True)
        self.load_media(path, res)
        self.project_path = None               # new video = new, unsaved project (never overwrite the old one)
        dur = self.tl.dur
        self.tl.v, self.tl.a = [[0.0, dur, 0]], [[0.0, dur, 0]]
        self.tl.undo_stack.clear(); self.tl.redo_stack.clear(); self.tl.sel = set()
        self.tl.set_play_t(0); self.fit(); self.on_changed()
        self.dirty = False
        

    def set_source(self, src):
        if self.player.playbackState() == PLAYING: self.player.pause()
        self.active0, self.psrc = src, [-1, -1]
        for pl in range(2): self.load_src(0, pl)
        for pl in self.players: pl.pause()        
        self.prep_idx = -1
        QTimer.singleShot(400, lambda: self.seek_comp(self.tl.play_t))

    def read_fps(self):
        try:
            fr = self.players[0].metaData().value(QMediaMetaData.Key.VideoFrameRate)
            if fr: self.fps = float(fr)
        except Exception: pass
        self.update_tc()

    def set_silence_enabled(self, on):
        if hasattr(self, "b_silence"): self.b_silence.setEnabled(on)
    # --- proxy: all-intra low-res copy => instant, accurate seeking => no stutter at cuts
    def proxy_toggled(self, on):
        if not self.path: return
        if on: self.start_proxy(self.path)
        else:
            if self.pproc: self.pproc.kill(); self.pproc = None
            self.set_silence_enabled(True)
            self.pstat.setText(""); self.set_source(self.path)

    def start_proxy(self, path):
        try: key = hashlib.md5(f"{path}|{os.path.getmtime(path)}|{os.path.getsize(path)}".encode()).hexdigest()[:16]
        except OSError: return
        d = os.path.join(tempfile.gettempdir(), "clipcutter_proxy"); os.makedirs(d, exist_ok=True)
        out = os.path.join(d, key + ".mp4")
        if os.path.exists(out):
            try: os.utime(out)                                   # recently used: kept the longest
            except OSError: pass
            return self.use_proxy(out)
        prune_proxy_cache(d, keep={key + ".mp4"})
        tmp = out + ".part.mp4"     # نفس المجلد، فـ os.replace ما يطلع خطأ بين الأقراص
        self.pbuf = ""
        self.pproc = QProcess(self); self.pproc.setProcessChannelMode(QProcess.MergedChannels)
        self.pproc.readyRead.connect(self.proxy_progress)
        self.pproc.finished.connect(lambda code, _, o=out, t=tmp, pr=self.pproc: self.proxy_done(code, o, t, pr))
        self.set_silence_enabled(False)
        self.pstat.setText(T("دا يبني نسخة المعاينة… 0%"))
        self.pproc.start("ffmpeg", ["-y", "-nostats", "-loglevel", "error", "-progress", "pipe:1", "-i", path,
                                    "-map", "0:v:0", "-map", "0:a:0?", "-vf", "scale=-2:'min(540,ih)'",
                                    "-c:v", "libx264", "-preset", "ultrafast", "-g", "1", "-crf", "24",
                                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", tmp])

    def proxy_progress(self):
        if not self.pproc: return
        self.pbuf += bytes(self.pproc.readAll()).decode(errors="ignore")
        lines = self.pbuf.split("\n"); self.pbuf = lines.pop()
        for line in lines:
            if line.startswith(("out_time_us=", "out_time_ms=")):
                try:
                    pct = int(float(line.split("=", 1)[1]) / 1e6 / max(self.tl.dur, 1) * 100)
                    self.pstat.setText(T('دا يبني نسخة المعاينة… {0}%').format(min(99, max(0, pct))))
                except ValueError: pass

    def proxy_done(self, code, out, tmp, proc):
        if proc is not self.pproc: return                       # عملية قديمة أُلغيت
        self.pproc = None
        try:
            if code == 0 and os.path.exists(tmp):
                os.replace(tmp, out)
                return self.use_proxy(out)
            self.pstat.setText(T("بدون بروكسي (يستخدم الملف الأصلي)"))
        except Exception as e:
            self.pstat.setText(T('بدون بروكسي: {0}').format(e))
        finally:
            self.set_silence_enabled(True)
            if os.path.exists(tmp):
                try: os.remove(tmp)
                except OSError: pass

    def use_proxy(self, out):
        self.set_source(out); self.pstat.setText(T("✔ المعاينة السلسة جاهزة"))

    # --- actions
    def pick(self, tool):
        (self.b_razor if tool == 'razor' else self.b_sel).setChecked(True); self.tl.set_tool(tool)

    def engine_changed(self, i):
        self.row_thr.setVisible(i == 0); self.row_ai.setVisible(i == 1)

    def vad_segments(self):
        return segments_from_probs(self.vad_probs, self.ai_thr.value(), self.minsil.value(), self.pad.value(), len(self.audio) / SR)

    def detect(self):
        if self.pproc is not None:
            return self.status.setText(T("انتظر حتى تنتهي المعاينة السلسة، ثم اقطع الصمت."))
        if self.audio is None: return self.status.setText(T("افتح ملف أول."))
        if self.vadw and self.vadw.isRunning(): return
        if self.engine.currentIndex() == 0:
            return self.apply_speech(detect_speech(self.audio, SR, self.thr.value(), self.minsil.value(), self.pad.value()))
        if self.vad_probs is not None: return self.apply_speech(self.vad_segments())     # cached: instant
        try: import onnxruntime  # noqa: F401
        except ImportError:
            return QMessageBox.information(self, T("المحرّك الذكي"), T("ثبّت مكتبة الذكاء الاصطناعي أولاً:\n\n    pip install onnxruntime\n\nثم اضغط الزر مرة أخرى."))
        if silero_model_path() is None:
            if QMessageBox.question(self, T("موديل Silero VAD"), T("نموذج Silero VAD (حوالي 2 ميغابايت) غير موجود.\n"
                                    "هل تريد تنزيله الآن؟ (يحتاج اتصالاً بالإنترنت مرة واحدة فقط)")) != QMessageBox.StandardButton.Yes: return
            try:
                QApplication.setOverrideCursor(Qt.WaitCursor); download_silero()
            except Exception as e:
                return QMessageBox.critical(self, T("فشل التنزيل"), T("{0}\n\nنزّل silero_vad.onnx يدوي وخليه بمجلد 'models' جنب main.py.").format(e))
            finally: QApplication.restoreOverrideCursor()
        self.status.setText(T("دا يحلل الكلام بالذكاء الاصطناعي… 0%"))
        self.vadw = VadWorker(self.audio)
        self.vadw.progress.connect(lambda f: self.status.setText(T('دا يحلل الكلام بالذكاء الاصطناعي… {0}%').format(int(f * 100))))
        self.vadw.done.connect(self.vad_done); self.vadw.start()

    def vad_done(self, res):
        if isinstance(res, str): return QMessageBox.critical(self, T("خطأ بالمحرّك الذكي"), res)
        self.vad_probs = res; self.apply_speech(self.vad_segments())

    def apply_speech(self, segs):
        if not segs: return QMessageBox.information(self, "ملخصين الجدد", T("لا يوجد كلام مسموع. خفّض حد الكلام (أو حد الصمت)."))
        tl = self.tl
        if self.silence_after is not None and tl.undo_stack and tl.snap() == self.silence_after:
            tl.undo(); tl.sel, tl.sel_tr = set(self.silence_sel[0]), self.silence_sel[1]     # re-apply on the original, not on the cut result
        else:
            self.silence_sel = (set(tl.sel), tl.sel_tr)
        had_sel = any(i < len(tl.v) and not tl.v[i][2] for i in tl.sel)
        n = tl.remove_silence(segs)
        if n < 0: return QMessageBox.information(self, "ملخصين الجدد", T("لا يمكن تنفيذ أي إجراء (المسار مقفل، أو سيُزال كل شيء)."))
        self.silence_after = tl.snap()
        if not had_sel: self.fit()
        self.status.setText(T('انشال الصمت من {0} مقطع').format(n) + (T(" (المحدد)") if had_sel else T(" (كل المقاطع)")))

    def set_link(self):
        on = self.b_link.isChecked(); self.tl.linked = on
        self.b_link.setText(T("🔗 مربوط") if on else T("⛓ غير مربوط"))
        if on: self.tl.push_undo(); self.tl.a = [s[:] for s in self.tl.v]; self.tl.after_edit()

    def set_zoom(self, pps, anchor_x=None):
        pps = max(0.3, min(20000.0, pps, 1.6e7 / max(self.tl.total('v'), self.tl.total('a'), self.tl.dur, 1.0))); tl = self.tl; hb = self.scroll.horizontalScrollBar()
        if anchor_x is not None: t, vx = anchor_x / tl.pps, anchor_x - hb.value()
        tl.pps = pps; tl.update_size(); tl.set_play_t(tl.play_t); tl.update()
        self.zoom.blockSignals(True); self.zoom.setValue(int(100 * math.log(pps / 0.5) / math.log(40000))); self.zoom.blockSignals(False)
        if anchor_x is not None: QTimer.singleShot(0, lambda: hb.setValue(int(t * pps - vx)))

    def fit(self):
        tot = max(self.tl.total('v'), 1.0)
        self.set_zoom((self.scroll.viewport().width() - 40) / tot)
        self.scroll.horizontalScrollBar().setValue(0)

    def step(self, frames):
        self.seek_comp(self.tl.play_t + frames / (self.fps or 25.0))

    def toggle(self):
        if not self.path or not self.tl.v: return
        if self.player.playbackState() == PLAYING: return self.player.pause()
        t = self.tl.play_t
        if t >= self.tl.total('v') - 0.05: t = 0.0
        self.seek_comp(t); self.player.play()

    # --- seeking
        # --- several source files: timeline time t = (file's start on the timeline) + (time inside that file)
    def src_at(self, t):
        """(فهرس الملف، وقته داخل ملفه) لوقت عام t على الخط الزمني."""
        if not self.sources: return 0, max(0.0, t)
        k = 0
        for j, s in enumerate(self.sources):
            if t >= s["off"] - 1e-6: k = j
        return k, max(0.0, t - self.sources[k]["off"])

    def load_src(self, k, pl):
        """يحمّل الملف k في المشغّل pl، إذا ما كان محمّلاً فيه."""
        if not self.sources or self.psrc[pl] == k: return
        self.psrc[pl] = k
        self.players[pl].setSource(QUrl.fromLocalFile(self.active0 if k == 0 else self.sources[k]["path"]))
        self.players[pl].pause()

    def cur_off(self):
        """بداية الملف المحمّل في المشغّل الظاهر على الخط الزمني."""
        k = self.psrc[self.cur]
        return self.sources[k]["off"] if 0 <= k < len(self.sources) else 0.0

    def set_wave(self):
        res = self.audio; w = SR // 1000; nb = len(res) // w
        pk = np.abs(res[:nb * w]).reshape(nb, w).max(1)
        self.tl.pyr = build_pyramid((pk / max(float(pk.max()), 1e-6)).astype(np.float32))

    def attach(self, path, res):
        """يلحق ملفاً بنهاية الصوت الحالي ويرجع بدايته على الخط الزمني (بدون لمس الخط الزمني نفسه)."""
        off = len(self.audio) / SR if self.audio is not None else 0.0
        self.sources.append({"path": path, "off": off, "dur": len(res) / SR})
        self.audio = res if self.audio is None else np.concatenate([self.audio, res])
        self.vad_probs = None
        self.tl.file_starts = [s["off"] for s in self.sources]
        self.tl.dur = len(self.audio) / SR
        self.set_wave()
        return off

    def add_media(self):
        if not self.path: return self.open_dialog()
        path, _ = QFileDialog.getOpenFileName(self, T("إضافة فيديو للمشروع"), "", T("وسائط (*.mp4 *.mkv *.mov *.avi *.webm *.mp3 *.wav *.m4a *.flac)"))
        if path: self.add_path(path, self.tl.play_t)

    def add_path(self, path, at=None):
        if self.loader and self.loader.isRunning(): return
        self.status.setText(T('دا يضيف {0} …').format(os.path.basename(path)))
        self.loader = Loader(path)
        self.loader.done.connect(lambda r, p=path, t=at: self.added(p, r, t)); self.loader.start()

    def added(self, path, res, at=None):
        if isinstance(res, str): return QMessageBox.critical(self, T("خطأ"), res)
        if len(res) == 0: return QMessageBox.critical(self, T("خطأ"), T("ما كدرت أقرأ أي صوت من هذا الملف."))
        tl = self.tl; tl.push_undo()
        off = self.attach(path, res)                       # the file's own time starts after the old audio
        end = off + len(res) / SR
        t = tl.total('v') if at is None else max(0.0, min(at, tl.total('v')))
        Timeline.insert_clips(tl.v, round(t, 3), [(off, end)])     # edits in place, at the drop point
        Timeline.insert_clips(tl.a, round(t, 3), [(off, end)])
        tl.normalize('v'); tl.normalize('a'); tl.after_edit()
        self.status.setText(T('✔ انضاف {0} للمشروع').format(os.path.basename(path)))

    def seek_player(self, src_t):
        src_t = max(0.0, min(src_t, self.tl.dur))
        k, loc = self.src_at(src_t)
        self.load_src(k, self.cur)
        ms = int(round(loc * 1000))
        self.player.setPosition(ms)
        self.last_pos, self.last_wall = ms, time.perf_counter()
        self.hold_until = self.last_wall + 0.15; self.prep_idx = -1

    def seek_comp(self, t):
        """The playhead is set EXACTLY where the user clicked (timeline time) and never overwritten while paused."""
        t = max(0.0, min(t, self.tl.total('v')))
        self.play_ci = self.clip_index_at(t)
        self.seek_player(self.tl.comp_to_src(t)); self.tl.set_play_t(t); self.update_tc()

    def clip_starts(self):
        """وقت بداية كل مقطع على الخط الزمني، بنفس ترتيب tl.clips()."""
        return [a for (a, _b), s in zip(self.tl.lay(self.tl.v), self.tl.v) if not s[2]]

    def clip_index_at(self, t):
        """رقم المقطع (حسب tl.clips()) عند وقت الخط الزمني t، أو None إذا كان فراغاً."""
        clips = self.tl.clips()
        for k, a in enumerate(self.clip_starts()):
            if a <= t < a + (clips[k][1] - clips[k][0]): return k
        return None

    def jump_to_clip(self, ci, clips):
        self.seek_player(clips[ci][0]); self.tl.set_play_t(self.clip_starts()[ci])
        self.play_ci = ci; self.update_tc()
        
    def reveal_range(self, a, b):
        """يمرّر الخط الزمني حتى تصير المقاطع الملصوقة ظاهرة."""
        hb = self.scroll.horizontalScrollBar(); view = self.scroll.viewport().width()
        x0, x1 = int(a * self.tl.pps), int(b * self.tl.pps)
        if x0 < hb.value() or x1 > hb.value() + view - 60:
            hb.setValue(max(0, x0 - 60))
    def seek_src(self, ts):
        self.seek_player(ts); self.tl.set_play_t(self.tl.src_to_comp(ts)); self.update_tc()

    def on_changed(self):
        self.play_ci = None
        self.dirty = True                      # في تعديل جديد على المشروع
        self.prep_idx = -1; self.update_status(); self.update_tc()
        if self.path and not (self.tl.drag or self.tl.mv) and self.player.playbackState() != PLAYING:
            self.seek_player(self.tl.comp_to_src(self.tl.play_t))
    def update_status(self):
        self.status.setText(T('النتيجة: {0:.1f} ث من {1:.1f} ث   |   دقة القص: 1 ملي ثانية').format(self.tl.total('v'), self.tl.dur))

    def fmt(self, t):
        ms = int(round(t * 1000))                                   # hh:mm:ss.mmm
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"

    def update_tc(self):
        s = f"{self.fmt(self.tl.play_t)} / {self.fmt(self.tl.total('v'))}"
        self.tc.setText(s); self.tc2.setText(s)
        self.mslider.setRange(0, max(1, int(self.tl.total('v') * 1000)))
        if not self.mslider.isSliderDown(): self.mslider.setValue(int(self.tl.play_t * 1000))

    # --- playback loop: interpolated position + gap-free clip switching
    def tick(self):
        tl = self.tl
        if not tl.v or not self.path: return
        now = time.perf_counter()
        if now < self.hold_until: return
        playing = self.player.playbackState() == PLAYING
        self.play_btn.setText("⏸" if playing else "▶")
        if not playing: return
        clips, starts = tl.clips(), self.clip_starts()
        if self.clip_index_at(tl.play_t) is None:            # playhead is in a gap: skip forward
            ahead = [s for s in starts if s > tl.play_t + 1e-6]
            if not ahead:
                self.player.pause(); tl.set_play_t(tl.total('v')); self.update_tc(); return
            self.jump_to_clip(starts.index(min(ahead)), clips); self.player.play()
            return
        pos = self.player.position()
        if pos != self.last_pos: self.last_pos, self.last_wall = pos, now
        t = self.cur_off() + pos / 1000 + min(now - self.last_wall, 0.25)
        # المقاطع المنسوخة لها نفس مدى الفيديو الأصلي، لذلك نبقى على المقطع الحالي على الخط الزمني
        base = self.play_ci if self.play_ci is not None else (self.clip_index_at(tl.play_t) or 0)
        ci = base if base < len(clips) and clips[base][0] - 0.02 <= t < clips[base][1] else None
        if ci is None:
            ci = next((i for i in range(base, len(clips)) if t < clips[i][1]), None)
        if ci is None:
            self.player.pause(); tl.set_play_t(tl.total('v')); self.update_tc(); return
        self.play_ci = ci
        if t < clips[ci][0] - 0.02:        # داخل مادة محذوفة: قفز (فوري إذا الجهاز الاحتياطي جاهز)
            return self.switch_to(ci, clips) if self.prep_idx == ci else self.jump_to_clip(ci, clips)
        self.prepare_next(ci + 1, clips)
        ready = self.ready_t[1 - self.cur] > self.prep_time or now - self.prep_time > 0.4
        if ci + 1 < len(clips) and t >= clips[ci][1] - LEAD and ready:
            return self.switch_to(ci + 1, clips)
        tl.set_play_t(starts[ci] + max(0.0, t - clips[ci][0])); self.update_tc()
        hb, x = self.scroll.horizontalScrollBar(), int(tl.play_t * tl.pps)
        if x > hb.value() + self.scroll.viewport().width() - 60 or x < hb.value(): hb.setValue(max(0, x - 60))

    def prepare_next(self, idx, clips):
        """Pre-seek the standby player to the start of the next clip (paused, frame decoded)."""
        if idx >= len(clips) or idx == self.prep_idx: return
        sb = 1 - self.cur
        k, loc = self.src_at(clips[idx][0])
        self.load_src(k, sb)
        self.players[sb].setPosition(int(round(loc * 1000))); self.players[sb].pause()
        self.prep_idx, self.prep_time = idx, time.perf_counter()

    def switch_to(self, idx, clips):
        old = self.player; self.cur = 1 - self.cur
        self.player.play(); old.pause(); self.vids[self.cur].raise_()
        now = time.perf_counter()
        _, loc = self.src_at(clips[idx][0])
        self.last_pos, self.last_wall, self.hold_until = int(round(loc * 1000)), now, now + 0.05        
        self.prep_idx = -1
        self.play_ci = idx
    def to_inputs(self, rs):
        """(بداية، نهاية) على الخط الزمني  ->  (بداية، نهاية، رقم الملف) داخل ملفه."""
        out = []
        for a0, a1 in rs:
            k, loc0 = self.src_at(a0)
            out.append((loc0, a1 - self.sources[k]["off"], k))
        return out
    # --- export (gaps are skipped, same as the preview)
    def ranges(self, selected):
        tl = self.tl
        if not selected:
            return (self.to_inputs([(x[0], x[1]) for x in tl.v if not x[2]]),
                    self.to_inputs([(x[0], x[1]) for x in tl.a if not x[2]]))        
        segs = tl.segs(tl.sel_tr)
        r = self.to_inputs([(segs[k][0], segs[k][1]) for k in sorted(tl.sel) if k < len(segs) and not segs[k][2]])
        return r, r                                         # same ranges for video and audio

    def choose_format(self):
        """Dialog: output type + video quality. Returns the chosen EXPORT_FORMATS entry (or None); the quality goes to self.export_h."""
        st = QSettings("ملخصين الجدد", "ملخصين الجدد")
        d = QDialog(self)
        d.setWindowTitle(T("إعدادات التصدير"))
        d.setLayoutDirection(DIR_RTL)
        d.setMinimumWidth(380)
        lay = QVBoxLayout(d)
        lay.addWidget(QLabel(T("عنوان المقطع :")))
        tb = QLineEdit(self.export_title); tb.setPlaceholderText(os.path.splitext(os.path.basename(self.path))[0])
        lay.addWidget(tb)
        lay.addWidget(QLabel(T("نوع الملف:")))
        cb = QComboBox()
        ok = [format_available(f) for f in EXPORT_FORMATS]
        for k, f in enumerate(EXPORT_FORMATS):
            cb.addItem(T(f[0]) if ok[k] else T(f[0]) + T("  (غير متوفر في نسخة FFmpeg المثبتة لديك)"))
            if not ok[k]: cb.model().item(k).setEnabled(False)
        last = st.value("export/format", 0, type=int)                 # start from what you used last time
        cb.setCurrentIndex(last if 0 <= last < len(ok) and ok[last] else next((k for k, v in enumerate(ok) if v), 0))
        lay.addWidget(cb)
        lay.addWidget(QLabel(T("جودة الفيديو (الدقة):")))
        qb = QComboBox()
        for name, _h in EXPORT_QUALITIES: qb.addItem(T(name))
        lastq = st.value("export/height", 1080, type=int)
        qb.setCurrentIndex(next((k for k, (_n, h) in enumerate(EXPORT_QUALITIES) if h == lastq), 2))
        lay.addWidget(qb)
        sw, sh = probe_size(self.path); short = min(sw, sh)
        lay.addWidget(QLabel(T('دقة الفيديو الأصلي: {0}×{1}').format(sw, sh) if short else ""))
        warn = QLabel(); warn.setWordWrap(True); warn.setStyleSheet("color:#f0a030;"); lay.addWidget(warn)
        def refresh():
            audio = EXPORT_FORMATS[cb.currentIndex()][2] == "audio"
            qb.setEnabled(not audio)                                    # audio-only formats have no resolution
            h = EXPORT_QUALITIES[qb.currentIndex()][1]
            warn.setText(T("⚠ هذي الدقة أعلى من الأصلية: الفيديو ينكبّر بدون تحسين حقيقي، والملف يصير أكبر وأبطأ.")
                         if (not audio and h and short and h > short) else "")
        cb.currentIndexChanged.connect(refresh); qb.currentIndexChanged.connect(refresh); refresh()
        bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        bb.accepted.connect(d.accept); bb.rejected.connect(d.reject)
        lay.addWidget(bb)
        if not d.exec(): return None
        self.export_title = tb.text().strip()
        self.export_h = EXPORT_QUALITIES[qb.currentIndex()][1]
        st.setValue("export/format", cb.currentIndex()); st.setValue("export/height", self.export_h)
        return EXPORT_FORMATS[cb.currentIndex()]

    def ask_save_path(self, fmt, base):
        ext = fmt[1]; st = QSettings("ملخصين الجدد", "ملخصين الجدد")
        folder = st.value("export/dir", "", type=str)                  # last export folder, else next to the video
        if not folder or not os.path.isdir(folder): folder = os.path.dirname(self.path)
        stem = os.path.splitext(os.path.basename(self.path))[0]       # default name = video name + _summary / _part
        out, _ = QFileDialog.getSaveFileName(self, T("تصدير"), os.path.join(folder, f"{stem}_{base}.{ext}"), f"{T(fmt[0])} (*.{ext})")
        if out and not out.lower().endswith("." + ext): out += "." + ext
        if out: st.setValue("export/dir", os.path.dirname(out))
        return out

    def next_export_path(self, fmt):
        """اسم تلقائي: <العنوان> <رقم>.<الصيغة> داخل مجلد المشروع. المجلد يُسأل عنه مرة وحدة بس."""
        if not self.export_dir or not os.path.isdir(self.export_dir):
            folder = QFileDialog.getExistingDirectory(self, T("مجلد التصدير (يتحفظ للمشروع)"), os.path.dirname(self.path))
            if not folder: return None
            self.export_dir = folder
        stem = os.path.splitext(os.path.basename(self.path))[0]
        title = re.sub(r'[\\/:*?"<>|]', "", self.export_title or stem).strip() or stem
        n = max(1, self.export_next)
        while os.path.exists(os.path.join(self.export_dir, f"{title} {n}.{fmt[1]}")): n += 1
        self.export_next = n + 1
        self.dirty = True
        return os.path.join(self.export_dir, f"{title} {n}.{fmt[1]}")

    def export(self):
        if not self.path or not self.tl.v: return
        fmt = self.choose_format()
        if not fmt: return
        out = self.next_export_path(fmt)
        if out:
            v, a = self.ranges(False)
            self.run_jobs([(out, v, a)], fmt)

    def export_selected(self):
        if not self.path or not self.tl.v: return
        r, _ = self.ranges(True)
        if not r:
            return QMessageBox.information(self, T("تصدير المحدد"), T("حدّد مقطع أو أكثر أول (دوس عليه، أو Shift + اسحب بمكان فاضي)."))
        fmt = self.choose_format()
        if not fmt: return
        out = self.next_export_path(fmt)
        if out: self.run_jobs([(out, r, r)], fmt)

    def run_jobs(self, jobs, fmt):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            return self.status.setText(T("يوجد تصدير قيد التنفيذ الآن، انتظر حتى ينتهي أو ألغِه."))
        has_v, has_a = probe_streams(self.path)
        is_video = fmt[2] == "video"
        if is_video and not has_v:
            return QMessageBox.warning(self, T("التصدير"), T("هذا الملف ما فيه فيديو. اختر صيغة «صوت فقط»."))
        if not has_a:
            return QMessageBox.warning(self, T("التصدير"), T("هذا الملف ما فيه صوت."))
        self.job_streams = (has_v, has_a)
        self.job_fmt, self.jobs, self.job_total, self.job_index = fmt, list(jobs), len(jobs), 0
        self.job_cancelled = False
        self.use_hw = True
        self.next_job()

    def next_job(self):
        if not self.jobs:
            if self.job_total:
                self.status.setText(T('✅ اكتمل التصدير ({0} ملف) - {1}').format(self.job_total, T(self.job_fmt[0])))
            return
        out, v, a = self.jobs.pop(0)
        self.job_index += 1
        fmt = self.job_fmt
        has_v, has_a = self.job_streams
        want_v = fmt[2] == "video" and has_v
        want_a = has_a
        filt, vo, ao = build_export_filter(v if want_v else [], a if want_a else [], want_v, want_a, self.export_h)
        if not vo and not ao:
            return self.status.setText(T("❌ ما فيه شي ينصدّر (المقاطع فارغة)."))

        self.job_secs = sum(x[1] - x[0] for x in (v if want_v else a))
        fd, script = tempfile.mkstemp(suffix=".txt")
        os.write(fd, filt.encode("utf-8")); os.close(fd)
        inputs = [x for s in self.sources for x in ("-i", s["path"])] or ["-i", self.path]
        args = ["-y", "-v", "error", "-nostats", "-progress", "pipe:1",
                *inputs, "-/filter_complex", script]
        if vo: args += ["-map", vo]
        if ao: args += ["-map", ao]
        base_, ext_ = os.path.splitext(out)
        tmp = f"{base_}.part{ext_}"                # FFmpeg writes here; the real file is replaced only when it succeeds
        self.job_cur = (out, v, a)
        args += codec_args(fmt[3], self.use_hw) + [tmp]

        self.job_buf = ""
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.SeparateChannels)
        self.proc.readyReadStandardOutput.connect(self.export_progress)
        self.proc.finished.connect(
            lambda code, _, pr=self.proc, sc=script, o=out, t=tmp: self.job_done(code, pr, sc, o, t))
        self.status.setText(T('دا يصدّر ({0}/{1}) 0%').format(self.job_index, self.job_total))
        self.proc.start("ffmpeg", args)
        if not self.proc.waitForStarted(3000):
            self.proc = None
            self.jobs = []
            try: os.remove(script)
            except OSError: pass
            self.status.setText(T("❌ تعذر تشغيل FFmpeg، تأكد من إضافته إلى PATH."))

    def export_progress(self):
        if not self.proc: return
        self.job_buf += bytes(self.proc.readAllStandardOutput()).decode(errors="ignore")
        *lines, self.job_buf = self.job_buf.split("\n")
        for line in lines:
            if line.startswith(("out_time_us=", "out_time_ms=")):
                try: t = int(line.split("=", 1)[1]) / 1e6
                except ValueError: continue
                pct = min(99, int(t / max(self.job_secs, 0.001) * 100))
                self.status.setText(T('دا يصدّر ({0}/{1}) {2}%').format(self.job_index, self.job_total, pct))

    def job_done(self, code, proc, script, out, tmp):
        try: os.remove(script)
        except OSError: pass
        err = bytes(proc.readAllStandardError()).decode(errors="ignore")
        if proc is self.proc: self.proc = None
        if code != 0 and not self.job_cancelled and self.use_hw and self.job_cur:
            # the hardware encoder failed: retry this same file with the software encoder
            self.use_hw = False
            try:
                if os.path.exists(tmp): os.remove(tmp)
            except OSError: pass
            self.jobs.insert(0, self.job_cur); self.job_index -= 1
            return self.next_job()
        if self.job_cancelled or code != 0:
            self.jobs = []
            try:
                if os.path.exists(tmp): os.remove(tmp)      # only the temp file; an existing "out" is never touched
            except OSError: pass
            if self.job_cancelled:
                return self.status.setText(T("تم إلغاء التصدير."))
            return self.status.setText(T("❌ فشل التصدير: ") + err[-300:])
        try: os.replace(tmp, out)                           # success: swap the finished file in
        except OSError as e:
            self.jobs = []
            return self.status.setText(T('❌ تعذر حفظ الملف: {0}').format(e))
        self.next_job()

    def cancel_export(self):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.job_cancelled = True
            self.proc.kill()
    # ---------------- المشاريع ----------------
    def project_data(self):
        tl = self.tl
        return {
            "version": 1,
            "video": self.path,
            "linked": tl.linked,
            "v": tl.v, "a": tl.a,
            "dur": tl.dur,
            "name": tl.name,
            "sources": [s["path"] for s in self.sources],
            "export": {"dir": self.export_dir, "title": self.export_title, "next": self.export_next},
            "silence": {"engine": self.engine.currentIndex(), "thr": self.thr.value(),
                        "ai_thr": self.ai_thr.value(), "minsil": self.minsil.value(), "pad": self.pad.value()},
        }
    def autosave(self):
        """Only projects that were already saved are auto-saved (no 'save as' dialog popping up while you work)."""
        if self.dirty and self.project_path and self.path: self.save()
        
    def save(self):
        if not self.path: return
        if not self.project_path:
            return self.save_as()
        save_project(self.project_path, self.project_data())
        self.dirty = False
        self.status.setText(T("✔ تم حفظ المشروع"))

    def save_as(self):
        if not self.path: return
        name, ok = ask_text(self, T("حفظ المشروع"), T("اسم المشروع:"), os.path.splitext(os.path.basename(self.path))[0])
        if not ok or not name.strip(): return
        self.project_path = os.path.join(PROJECTS_DIR, safe_name(name) + ".ccproj")
        self.save()


        
    def apply_project(self, data, path):
        video = data["video"]
        res = load_audio(video)
        if len(res) == 0:
            return QMessageBox.critical(self, T("خطأ"), T("تعذر قراءة الصوت من ملف المشروع."))
        self.project_path = path
        self.load_media(video, res)
        missing = []
        for p in data.get("sources", [])[1:]:
            if os.path.exists(p): self.attach(p, load_audio(p))
            else: missing.append(os.path.basename(p))
        if missing: QMessageBox.warning(self, T("المشروع"), T("ملفات مفقودة من المشروع:\n") + "\n".join(missing))
        tl = self.tl
        tl.v = [list(s) for s in data["v"]]
        tl.a = [list(s) for s in data["a"]]
        tl.linked = data.get("linked", True)
        self.b_link.setChecked(tl.linked)
        self.b_link.setText(T("🔗 مربوط") if tl.linked else T("⛓ غير مربوط"))
        st = data.get("silence", {})
        self.engine.setCurrentIndex(st.get("engine", 0))
        self.thr.setValue(st.get("thr", -35)); self.ai_thr.setValue(st.get("ai_thr", 0.5))
        self.minsil.setValue(st.get("minsil", 0.5)); self.pad.setValue(st.get("pad", 0.15))
        ex = data.get("export", {})
        self.export_dir, self.export_title, self.export_next = ex.get("dir", ""), ex.get("title", ""), ex.get("next", 1)
        tl.undo_stack.clear(); tl.redo_stack.clear(); tl.sel = set()
        tl.set_play_t(0); self.fit(); self.on_changed()
        self.dirty = False

    def open_project(self, path):
        try:
            data = load_project(path)
        except (OSError, ValueError) as e:
            return QMessageBox.critical(self, T("خطأ"), T('تعذر فتح المشروع:\n{0}').format(e))
        if not os.path.exists(data.get("video", "")):
            return QMessageBox.warning(self, T("المشروع"), T("ملف الفيديو الأصلي لهذا المشروع غير موجود في المكان نفسه."))
        self.apply_project(data, path)
    def closeEvent(self, e):
        for pr in (self.pproc, self.proc):
            if pr: pr.kill()
        super().closeEvent(e)


class ProjectPicker(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(T("ClipCutter - المشاريع"))
        self.resize(560, 420)
        self.setLayoutDirection(DIR_RTL)
        self.choice = None
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(T("اختر مشروعاً محفوظاً، أو ابدأ مشروعاً جديداً:")))
        self.lst = QListWidget()
        for name, path, mt in project_list():
            it = QListWidgetItem(f"{name}    ({datetime.fromtimestamp(mt):%Y-%m-%d %H:%M})")
            it.setData(Qt.UserRole, path)
            self.lst.addItem(it)
        self.lst.itemDoubleClicked.connect(self.open_selected)
        lay.addWidget(self.lst, 1)
        row = QHBoxLayout()
        b_open = QPushButton(T("فتح المشروع")); b_open.clicked.connect(self.open_selected)
        b_del = QPushButton(T("حذف المشروع")); b_del.clicked.connect(self.delete_selected)
        b_new = QPushButton(T("فيديو جديد…")); b_new.clicked.connect(self.new_video)
        b_cancel = QPushButton(T("إغلاق")); b_cancel.clicked.connect(self.reject)
        for b in (b_open, b_del, b_new, b_cancel): row.addWidget(b)
        lay.addLayout(row)

    def open_selected(self):
        it = self.lst.currentItem()
        if it: self.choice = ("project", it.data(Qt.UserRole)); self.accept()

    def delete_selected(self):
        it = self.lst.currentItem()
        if not it: return
        if QMessageBox.question(self, T("حذف"), T("تحذف المشروع نهائياً؟")) == QMessageBox.StandardButton.Yes:
            os.remove(it.data(Qt.UserRole)); self.lst.takeItem(self.lst.row(it))

    def new_video(self):
        self.choice = ("video", None); self.accept()

    def app_icon():
        """Finds the icon next to main.py, inside the PyInstaller package, or next to the exe."""
        for base in (getattr(sys, "_MEIPASS", None), HERE, os.path.dirname(sys.executable)):
            if not base: continue
            for name in ("Screenshot_8.png", "icon.ico"):
                p = os.path.join(base, name)
                if os.path.exists(p): return QIcon(p)
        return QIcon()

if __name__ == "__main__":
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))    # Latin digits + "." in every number field
    app = QApplication(sys.argv); app.setStyle("Fusion"); app.setStyleSheet(DARK)
    def _unexpected_error(exc_type, exc, tb):
        """An error inside a button or a background signal must not silently close the program: log it and show it."""
        import traceback
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        try:
            with open(os.path.join(tempfile.gettempdir(), "clipcutter_error.log"), "a", encoding="utf-8") as f:
                f.write(datetime.now().strftime("%Y-%m-%d %H:%M:%S") + "\n" + text + "\n")
        except OSError: pass
        try: QMessageBox.critical(None, "ClipCutter", T("صار خطأ غير متوقع، والبرنامج يبقى مفتوحاً.\nالتفاصيل محفوظة في:\n") + os.path.join(tempfile.gettempdir(), "clipcutter_error.log") + "\n\n" + str(exc))
        except Exception: pass
    sys.excepthook = _unexpected_error
    # a crash the Python side cannot catch (native) is written here with the stack of every thread
    import faulthandler
    global _crash_log
    _crash_log = open(os.path.join(tempfile.gettempdir(), "clipcutter_crash.log"), "a", encoding="utf-8")
    faulthandler.enable(file=_crash_log, all_threads=True)
    app.setLayoutDirection(DIR_RTL)
    icon = QIcon()
    for base in (getattr(sys, "_MEIPASS", None), HERE, os.path.dirname(sys.executable)):
        p = os.path.join(base or "", "Screenshot_8.png")
        if base and os.path.exists(p): icon = QIcon(p); break
    app.setWindowIcon(icon)
    if platform.system() == "Windows":
        try: ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ClipCutter.App")
        except Exception: pass
    app.setLayoutDirection(DIR_RTL)                  # Arabic UI (the timeline / transport are forced back to LTR)
    install_qt_translator(app, LANG)                       # Qt's standard buttons (OK / Cancel ...) in the chosen language
    ensure_ffmpeg()                                         # offers a winget install if ffmpeg / ffprobe are missing
    picker = ProjectPicker()
    w = Main()
    w.show()
    if len(sys.argv) > 1:
        QTimer.singleShot(0, lambda: w.open_path(sys.argv[1]))
    elif picker.exec():
        kind, value = picker.choice
        if kind == "project":
            QTimer.singleShot(0, lambda: w.open_project(value))
        else:
            QTimer.singleShot(0, w.open_dialog)
    QTimer.singleShot(2500, w.check_updates)                # silent update check a moment after start
    sys.exit(app.exec())