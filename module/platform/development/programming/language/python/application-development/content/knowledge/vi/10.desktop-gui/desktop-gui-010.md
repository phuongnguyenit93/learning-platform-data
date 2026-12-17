# Đóng gói GUI bằng PyInstaller với Tcl/Tk hoặc Qt plugin, tài nguyên kèm theo và smoke test trên máy sạch

> **Trọng tâm bài học:** Đóng gói đủ runtime Tcl/Tk hoặc Qt, khai báo đúng tài nguyên và kiểm chứng đường đi sống còn của GUI trên máy sạch. **Nguyên tắc cốt lõi:** Tách tài nguyên chỉ đọc khỏi dữ liệu người dùng và chỉ công nhận kết quả kiểm thử gắn với đúng artifact cuối cùng, không dựa vào việc mã nguồn chạy được trên máy build.

## Mục tiêu học tập

- Phân biệt bản `onedir`, bản `onefile` và bộ cài đặt.
- Xây dựng từ môi trường biệt lập, bằng đúng Python và bộ thư viện đã lựa chọn.
- Khai báo dữ liệu đi kèm, tách chúng khỏi dữ liệu người dùng có thể sửa.
- Nhận diện lỗi Tcl/Tk, Qt platform plugin, hidden import và thư viện native.
- Thực hiện smoke test trên máy sạch, lưu được bằng chứng cho đúng artifact định phát hành.

Một cửa sổ chạy được từ IDE chưa phải là ứng dụng có thể giao cho người khác. Máy của lập trình viên đã có Python, thư viện GUI, biến môi trường và nhiều thư viện hệ thống mà máy người dùng có thể không có. Đóng gói ứng dụng desktop là quá trình biến những phụ thuộc ngầm đó thành một sản phẩm có thể kiểm tra và phát hành.

Bài học này dùng PyInstaller để đóng gói ứng dụng Python dùng Tkinter hoặc một Qt binding, minh họa bằng PySide6. Trọng tâm là ba việc: thu thập đúng runtime GUI, giữ đúng đường dẫn tài nguyên và chứng minh bản phân phối chạy được ngoài môi trường phát triển. PyInstaller không thay thế quá trình kiểm thử nghiệp vụ, tạo bộ cài hay ký mã.

## 1. Hiểu đúng sản phẩm PyInstaller tạo ra

PyInstaller phân tích chương trình đầu vào, thu thập mã Python và các phụ thuộc, sau đó tạo một bản phân phối có bootloader để khởi động ứng dụng cùng Python runtime được đóng gói. Người dùng thường không phải cài Python riêng, nhưng ứng dụng vẫn có thể phụ thuộc vào những thành phần hệ điều hành nằm ngoài gói.

Đây không phải trình biên dịch chéo tạo mọi nền tảng từ một máy, cũng không phải cơ chế bảo vệ mã nguồn hoặc bí mật. Không nhúng mật khẩu, khóa API dài hạn hay thông tin đăng nhập vào executable với kỳ vọng rằng người khác không thể lấy ra.

### 1.1. `onedir`, `onefile` và bộ cài

| Dạng phát hành | Đặc điểm | Điểm cần kiểm tra |
|---|---|---|
| `onedir` | Executable nằm trong một thư mục cùng runtime, thư viện và dữ liệu | Phải chuyển cả thư mục; dễ xem những gì đã được thu thập |
| `onefile` | Một executable chứa các thành phần cần giải nén khi chạy | Khởi động có thể chậm hơn; cần quyền ghi và khả năng nạp mã từ vị trí giải nén tạm |
| Bộ cài | Cài artifact vào vị trí phù hợp, có thể tạo shortcut và hỗ trợ gỡ cài đặt | Là một lớp phát hành khác, không tự có chỉ vì đã chạy PyInstaller |

Nên hoàn thiện `onedir` trước. Nếu thiếu một plugin Qt hoặc một tệp dữ liệu, bản này dễ quan sát hơn nhiều. Chỉ chuyển sang `onefile` khi có lý do phân phối rõ ràng, rồi kiểm tra lại chính bản `onefile`.

Không gửi riêng executable lấy ra từ thư mục `onedir`. Các thư mục hỗ trợ, kể cả thư mục ẩn hoặc thư mục nội bộ do phiên bản PyInstaller tạo ra, là một phần của artifact. Khi dùng công cụ nén hoặc bộ cài, phải giữ nguyên cấu trúc, quyền thực thi và các liên kết cần thiết trên nền tảng đích.

### 1.2. Ma trận build là một quyết định phát hành

Tối thiểu phải xác định:

- Hệ điều hành và những phiên bản hệ điều hành được hỗ trợ.
- Kiến trúc CPU, chẳng hạn Windows x64 hoặc macOS arm64.
- Phiên bản Python, PyInstaller, hooks và GUI toolkit dùng để build.
- Các điều kiện hệ thống còn phải có trên máy người dùng.

Build Windows trên Windows, build macOS trên macOS và build Linux trong môi trường Linux phù hợp với tập máy đích. Không đổi phần mở rộng từ một executable Linux thành `.exe` để có bản Windows. Trên Linux, khả năng tương thích thư viện hệ thống, đặc biệt nền tảng C runtime, khiến việc build trên một bản phân phối quá mới rồi chạy trên máy cũ dễ thất bại. Hãy chọn môi trường build tương ứng với nền tảng hỗ trợ cũ nhất mà dự án thực sự kiểm chứng được.

Một artifact chạy trên máy x64 không tự chứng minh rằng nó chạy trên arm64. Chữ ký mã và notarization, nếu quy trình phân phối yêu cầu, cũng phải được thực hiện cho đúng artifact cuối cùng.

## 2. Chuẩn bị môi trường build không che giấu phụ thuộc

Không đóng gói trực tiếp từ môi trường dùng chung cho nhiều dự án. Một môi trường chứa đồng thời nhiều Qt binding hoặc các gói thử nghiệm có thể khiến quá trình phân tích kéo theo thành phần không mong muốn.

Ví dụ tạo môi trường riêng:

```powershell
# Windows PowerShell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install pyinstaller
```

```bash
# macOS hoặc Linux
python3 -m venv .venv
. .venv/bin/activate
python -m pip install pyinstaller
```

Hai khối lệnh là hai lựa chọn theo hệ điều hành, không phải các bước chạy nối tiếp. Nếu không muốn kích hoạt môi trường, có thể gọi trực tiếp Python bên trong `.venv`. Dùng `python -m PyInstaller` giúp gắn công cụ đóng gói với đúng interpreter đang dùng, thay vì vô tình gọi một lệnh `pyinstaller` từ môi trường khác.

Kiểm tra trước khi build:

```bash
python --version
python -m pip --version
python -m pip check
python -m PyInstaller --version
```

Các lệnh cài đặt không ghim phiên bản ở trên chỉ để khởi tạo thử nghiệm. Khi đã xác định được bộ phiên bản tương thích, dự án cần chốt chúng trong tệp phụ thuộc hoặc lockfile của quy trình build. Nếu có `pyinstaller-hooks-contrib`, phiên bản của gói này cũng là một phần của môi trường cần ghi nhận. Không tự nâng Python, PyInstaller, Qt và hooks cùng lúc giữa hai lần phát hành rồi xem đó là cùng một cấu hình build.

### Nếu dùng Tkinter

Chạy bằng đúng interpreter định đóng gói:

```bash
python -m tkinter
```

Một cửa sổ Tk phải mở được. `tkinter` là thành phần trong thư viện chuẩn Python, nhưng một số bản phân phối hệ điều hành tách phần hỗ trợ Tk thành gói cài riêng. `pip install tkinter` không phải cách sửa chung cho mọi môi trường. Nếu lệnh trên không chạy, hãy sửa bộ cài Python hoặc gói Tk tương ứng của hệ điều hành trước khi thử đóng gói.

### Nếu dùng Qt

Chọn đúng một binding cho ứng dụng, ví dụ:

```bash
python -m pip install PySide6
```

Không cài thêm PyQt6, PyQt5 hay PySide2 chỉ để thử khắc phục lỗi plugin. Các binding và phiên bản Qt khác nhau không phải một kho thư viện có thể trộn lẫn tùy ý. Tốt nhất tạo môi trường build riêng cho nhánh Qt thay vì tiếp tục dùng một môi trường thử nghiệm đã tích lũy nhiều binding.

## 3. Thiết kế đường dẫn trước khi đóng gói

Ứng dụng cần phân biệt ba nơi hoàn toàn khác nhau:

| Nơi | Ví dụ | Có nên ghi dữ liệu người dùng vào đó? |
|---|---|---|
| Tài nguyên đi kèm | Mẫu mặc định, bản dịch, biểu tượng | Không; coi như chỉ đọc |
| Thư mục cài đặt hoặc thư mục chứa executable | `Program Files`, thư mục ứng dụng được giải nén | Không giả định có quyền ghi |
| Thư mục dữ liệu của người dùng | Local AppData, Application Support, XDG data directory | Có, theo chính sách ứng dụng |

Không dùng thư mục làm việc hiện tại làm gốc tài nguyên. `Path("assets/defaults.json")` phụ thuộc vào nơi người dùng khởi động chương trình. Khởi chạy từ IDE, shortcut và terminal có thể cho ba thư mục làm việc khác nhau.

Với các phiên bản PyInstaller hiện đại có hỗ trợ đường dẫn `__file__` trong bundle, một cách đơn giản là đặt dữ liệu tương đối với tệp chương trình:

```python
from pathlib import Path

RESOURCE_ROOT = Path(__file__).resolve().parent
DEFAULTS_FILE = RESOURCE_ROOT / "assets" / "defaults.json"
```

Khi chạy từ nguồn, `RESOURCE_ROOT` là thư mục mã nguồn. Khi chạy bản đóng gói, nó trỏ vào bố cục tài nguyên của bundle. Điều kiện quan trọng là khai báo đích `datas` phải khớp với đường dẫn mà mã sử dụng. Không được hard-code đường dẫn `build/`, `dist/`, `.venv/` hoặc đường dẫn máy của người build.

`sys._MEIPASS` là một dấu hiệu riêng của runtime PyInstaller và có thể hữu ích để chẩn đoán, nhưng thường không cần dùng trong mọi hàm đọc tài nguyên nếu cách dùng `__file__` đã đủ. `sys.executable` trong bản frozen là executable của ứng dụng, không phải interpreter phát triển và không phải lúc nào cũng là gốc tài nguyên. Đặc biệt, `onefile` đọc nhiều thành phần từ vùng giải nén tạm chứ không phải từ bên cạnh tệp người dùng vừa tải xuống.

## 4. Sản phẩm mẫu: ReportDesk từ mã nguồn đến artifact nghiệm thu

Kịch bản giả định: phát hành sổ ghi nhận nội bộ cho Windows x64 có desktop, bằng Tkinter và cấu hình `onedir` có console để chẩn đoán trước. Người dùng không cài Python và chạy bằng tài khoản thường. Đầu vào gồm JSON mặc định bên dưới và nội dung người dùng nhập, chẳng hạn `Đã kiểm tra báo cáo ngày 12`; đầu ra là cửa sổ tiếng Việt, `draft.txt` lưu đúng nội dung đó và `app.log` trong thư mục dữ liệu người dùng. Các nhánh macOS/Linux trong mã minh họa cách chọn đường dẫn; chúng không phải lời khẳng định artifact Windows chạy được trên hệ điều hành khác.

Cấu trúc mã nguồn dùng trong ví dụ:

```text
reportdesk/
├── ReportDesk.spec
└── src/
    ├── report_gui.py
    └── assets/
        └── defaults.json
```

Nội dung `src/assets/defaults.json`:

```json
{
  "title": "Sổ ghi nhận",
  "initial_text": "Nhập nội dung cần lưu tại đây."
}
```

Nội dung `src/report_gui.py`:

```python
import json
import logging
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox

APP_ID = "ReportDesk"
RESOURCE_ROOT = Path(__file__).resolve().parent


def user_data_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA")
                    or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME")
                    or Path.home() / ".local" / "share")
    return base / APP_ID


def run_gui(data_dir):
    settings = json.loads(
        (RESOURCE_ROOT / "assets" / "defaults.json")
        .read_text(encoding="utf-8")
    )
    draft_file = data_dir / "draft.txt"
    initial_text = (
        draft_file.read_text(encoding="utf-8")
        if draft_file.exists() else settings["initial_text"]
    )

    root = tk.Tk()
    root.title(settings["title"])
    root.geometry("560x320")
    editor = tk.Text(root, wrap="word")
    editor.pack(fill="both", expand=True, padx=12, pady=12)
    editor.insert("1.0", initial_text)

    def save():
        try:
            draft_file.write_text(
                editor.get("1.0", "end-1c"), encoding="utf-8"
            )
        except OSError:
            logging.exception("Khong luu duoc ban nhap")
            messagebox.showerror(
                "Không lưu được", "Hãy xem app.log trong thư mục dữ liệu.",
                parent=root,
            )
        else:
            logging.info("Saved draft")
            messagebox.showinfo("Đã lưu", "Bản nháp đã được lưu.", parent=root)

    tk.Button(root, text="Lưu bản nháp", command=save).pack(pady=(0, 12))
    root.mainloop()
    return 0


def main():
    data_dir = user_data_dir()
    try:
        data_dir.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=str(data_dir / "app.log"),
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )
    except OSError as exc:
        if sys.stderr is not None:
            print(f"Khong tao duoc thu muc du lieu: {exc}", file=sys.stderr)
        return 2

    logging.info("Starting frozen=%s", bool(getattr(sys, "frozen", False)))
    try:
        return run_gui(data_dir)
    except Exception:
        logging.exception("Startup or GUI failure")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
```

Mã này dành cho một Python hiện đại hỗ trợ các tham số được dùng trong ví dụ. Nó đủ để kiểm tra mở cửa sổ, đọc JSON, hiển thị tiếng Việt, ghi và đọc lại dữ liệu. Khi lỗi xảy ra trước lúc cửa sổ mở, `app.log` là nơi bắt đầu chẩn đoán. Nếu ngay cả thư mục dữ liệu cũng không tạo được, bản có console còn có thông báo trên stderr; sản phẩm thực tế nên có cách báo lỗi khởi động phù hợp với người dùng của nó.

Thư mục dữ liệu theo ví dụ:

- Windows: `%LOCALAPPDATA%\ReportDesk` theo cấu hình người dùng thông thường.
- macOS: `~/Library/Application Support/ReportDesk`.
- Linux: `$XDG_DATA_HOME/ReportDesk`, hoặc `~/.local/share/ReportDesk` khi biến đó không được đặt.

Ví dụ giả định biến XDG, nếu được cấu hình, chỉ đến đường dẫn tuyệt đối hợp lệ. Ứng dụng Qt có thể dùng `QStandardPaths` để lấy vị trí theo quy ước của nền tảng thay vì tự duy trì hàm tương tự.

`defaults.json` là dữ liệu của phiên bản ứng dụng. `draft.txt` là dữ liệu của người dùng. Sự tách biệt này giúp cập nhật ứng dụng không đè lên bản nháp, đồng thời tránh mất dữ liệu sau khi thư mục tạm của `onefile` bị dọn dẹp.

### 4.1. Đóng gói bằng spec để kiểm soát tài nguyên

Tệp `.spec` là mã Python mô tả quá trình phân tích và tạo bundle. Nó giúp đưa cấu hình vào quản lý phiên bản, thay vì phụ thuộc vào một lệnh dài chỉ tồn tại trong lịch sử terminal. Chỉ chạy spec từ nguồn tin cậy vì nội dung của nó được thực thi trong quá trình build.

Ví dụ `ReportDesk.spec` cho bản `onedir` có console phục vụ chẩn đoán:

```python
from pathlib import Path

ROOT = Path(SPECPATH).resolve()
SRC = ROOT / "src"

a = Analysis(
    [str(SRC / "report_gui.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[(str(SRC / "assets"), "assets")],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ReportDesk",
    debug=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ReportDesk",
)
```

`SPECPATH` là biến do PyInstaller cung cấp khi chạy spec. Vì thế ví dụ lấy gốc từ vị trí spec, không phụ thuộc vào thư mục làm việc và cũng không giả định spec có `__file__` như một module thông thường.

Các phần cần hiểu:

- `Analysis`: phân tích import và tập hợp thành phần đầu vào.
- `datas`: cặp đường dẫn nguồn và thư mục đích trong bundle. Cả thư mục `src/assets` được đặt vào `assets`, đúng nơi mã Python tìm JSON.
- `binaries`: thư viện native cần xử lý như binary, không phải nơi tùy tiện đặt mọi loại dữ liệu.
- `hiddenimports`: module Python không tìm ra qua phân tích import thông thường.
- `PYZ`: phần mã Python được tập hợp cho ứng dụng.
- `EXE` và `COLLECT`: tạo executable và thư mục phân phối của cấu hình `onedir` này.

Build từ thư mục dự án:

```bash
python -m PyInstaller --noconfirm --clean ReportDesk.spec
```

Với cấu hình trên, điểm chạy thường là:

```text
Windows:       dist/ReportDesk/ReportDesk.exe
macOS, Linux:  dist/ReportDesk/ReportDesk
```

Trên macOS, ví dụ này tạo dạng executable/thư mục để chẩn đoán, chưa minh họa cấu trúc ứng dụng `.app`. Một bản phát hành qua Finder thường cần cấu hình bundle `.app`, icon và các bước ký phù hợp. Không lấy việc executable chạy trong terminal làm bằng chứng rằng cách phát hành `.app` đã hoàn chỉnh.

`--clean` dọn dữ liệu trung gian/cache liên quan đến build, không thay thế việc tạo môi trường Python sạch. `--noconfirm` cho phép thay thế đầu ra cũ mà không hỏi, nên chỉ dùng khi chắc chắn thư mục đầu ra thuộc quy trình build. Không lưu dữ liệu quan trọng vào `build/` hoặc `dist/`.

Khi build từ spec, nhiều lựa chọn cấu trúc bundle đã nằm trong spec. Không giả định thêm `--onefile`, `--windowed` hoặc tham số thu thập vào lệnh chạy spec sẽ tự ghi đè mọi trường. Hãy sửa spec hoặc tạo cấu hình riêng, rồi đọc đúng cách dùng của phiên bản PyInstaller đã chốt trong dự án.

### 4.2. Phân biệt ba loại thiếu thành phần

| Triệu chứng | Thành phần cần xem xét | Hướng xử lý |
|---|---|---|
| `FileNotFoundError` khi đọc JSON hoặc ảnh | Tài nguyên dữ liệu | Kiểm tra `datas` và đường dẫn tương đối trong mã |
| `ModuleNotFoundError` ở một nhánh được gọi động | Module Python | Kiểm tra import động, `hiddenimports` hoặc hook của package |
| Lỗi nạp DLL, shared library hoặc plugin | Thành phần native và phụ thuộc của nó | Kiểm tra hook, kiến trúc CPU và thư viện hệ thống liên quan |

Ví dụ ứng dụng nạp backend bằng `importlib.import_module("reportdesk_export.csv_backend")` có thể cần khai báo đúng tên module đó trong `hiddenimports`. Ngược lại, thêm tên `defaults.json` vào `hiddenimports` không làm JSON được đóng gói. Chép một DLL vào `datas` cũng không tự bảo đảm rằng toàn bộ phụ thuộc native của DLL đã được xử lý đúng.

Không bắt đầu bằng cách thu thập toàn bộ mọi package trong môi trường. Những cách gom rộng có thể giúp thăm dò, nhưng làm artifact lớn hơn, kéo thêm thư viện ngoài ý muốn và che mất nguyên nhân. Bản sửa cuối cần nêu rõ thành phần nào thực sự cần thiết.

### 4.3. Hoàn thành kịch bản và phân tích thiết kế

Từ thư mục `reportdesk`, chạy `python src/report_gui.py`, nhập chuỗi thử ở đầu mục rồi bấm **Lưu bản nháp**. Đóng, mở lại và đối chiếu nội dung. Sau đó build bằng spec ở trên, chuyển **toàn bộ** `dist/ReportDesk` sang máy Windows x64 sạch, mở từ trình quản lý tệp rồi thực hiện lại cùng luồng. Chạy thêm từ thư mục làm việc khác theo mục 7.3. Sản phẩm bàn giao là nguyên thư mục phân phối được nén, không phải riêng `ReportDesk.exe`, kèm biên bản kiểm thử của gói đó theo mục 7.4.

Ba quyết định thiết kế có chủ đích:

1. **`__file__` kết hợp `datas`:** mã đọc `assets/defaults.json` cạnh entry script, còn spec đặt tài nguyên vào đúng đích `assets`. Hợp đồng này giữ nguyên khi đổi `cwd`, nên shortcut không cần mẹo `cd`.
2. **Thư mục người dùng tách khỏi bundle:** `draft.txt` không bị mất theo vùng tạm của `onefile`, không đòi ghi vào thư mục cài đặt và không bị thay bằng JSON mặc định sau một lần cập nhật.
3. **`onedir` có console trước, logging tồn tại sau:** cấu hình đầu giúp phân biệt thiếu runtime với sai đường dẫn. Logging ra tệp giữ dấu vết lỗi khởi động khi bản GUI cuối cùng không có console; đổi cấu hình vẫn phải smoke test lại.

Nhánh ngoại lệ cụ thể: nếu cấu hình build bỏ `datas`, lần khởi động sẽ thất bại khi đọc JSON; `main()` ghi traceback vào `app.log` và trả mã 1 thay vì mở một cửa sổ dùng dữ liệu sai. Sửa cấu hình, build lại và kiểm tra artifact mới, không chép JSON thủ công vào máy kiểm thử rồi giữ kết luận cũ. Nếu ghi bản nháp gặp `OSError`, callback báo lỗi thay vì thông báo lưu thành công; không yêu cầu chạy quản trị để né lỗi quyền ghi.

Điều kiện nghiệm thu của ví dụ là cửa sổ mở được, hiển thị mặc định ở lần chạy đầu, lưu và phục hồi đúng chuỗi tiếng Việt, vẫn hoạt động khi đổi `cwd`, và không có lỗi ngoài dự kiến trong log. Đây là kết quả **cần kiểm chứng**, không phải biên bản khẳng định đã chạy thử trên máy thật.

## 5. Thu thập runtime Tcl/Tk và Qt đúng cách

### 5.1. Tkinter: có `_tkinter` chưa chắc đã đủ

Tkinter là lớp Python giao tiếp với Tcl/Tk. Một bản chạy được cần cả phần mở rộng native và các thư viện, script dữ liệu tương ứng của Tcl/Tk. Những tệp khởi tạo như `init.tcl` và các thành phần Tk không phải mã Python để giải quyết bằng `hiddenimports`.

PyInstaller có hook và runtime hook phục vụ Tkinter. Với một bộ Python/Tk được hỗ trợ, import `tkinter` theo cách bình thường là điểm khởi đầu để các hook thu thập những thành phần đó. Không cần mặc định tự chép cả thư mục cài Python.

Nếu gặp lỗi như `Can't find a usable init.tcl` hoặc không khởi tạo được Tk:

1. Xác nhận lại `python -m tkinter` chạy được trong đúng môi trường build.
2. Xem log build để biết hook Tkinter/Tcl/Tk có được áp dụng hay không.
3. Kiểm tra đầu ra `onedir` có thành phần Tcl/Tk do hook thu thập.
4. Kiểm tra có biến `TCL_LIBRARY` hoặc `TK_LIBRARY` trỏ về máy phát triển hay không.
5. Kiểm tra bộ Tcl/Tk có cùng kiến trúc và phù hợp với Python dùng để build.

Không đặt toàn cục `TCL_LIBRARY=C:\BuildPython\tcl` trên máy người dùng như một cách sửa sản phẩm. Việc đó có thể chỉ khiến ứng dụng hoạt động nhờ một bản Tcl/Tk ngoài bundle. Nếu cần thu thập bổ sung do bộ Python đặc thù, hãy khai báo có chủ đích trong cấu hình build và kiểm tra lại trên máy sạch. Tên và vị trí thư mục Tcl/Tk trong đầu ra có thể thay đổi theo phiên bản công cụ; không hard-code chúng nếu không có nhu cầu thực sự.

### 5.2. Qt: thư viện Python và platform plugin là hai lớp khác nhau

Qt cần platform plugin để kết nối với hệ thống cửa sổ của hệ điều hành. Ví dụ thường gặp là plugin Windows, Cocoa trên macOS hoặc XCB trên một số desktop Linux. Tệp plugin đúng nền tảng vẫn có thể không nạp được nếu thiếu thư viện native mà nó phụ thuộc.

Một chương trình thử tối thiểu giúp tách lỗi môi trường Qt khỏi lỗi nghiệp vụ:

```python
# src/qt_probe.py
import sys
from PySide6.QtWidgets import QApplication, QLabel


def main():
    app = QApplication(sys.argv)
    label = QLabel("Qt đã khởi động")
    label.resize(320, 100)
    label.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
```

Ví dụ build thử trong môi trường Qt riêng:

```bash
python -m PyInstaller --noconfirm --clean --onedir --console --name QtProbe src/qt_probe.py
```

Đây chỉ là probe để kiểm tra lớp Qt, không phải thay thế cho bản đóng gói ứng dụng thật. Bản thật vẫn phải thu thập tài nguyên, các module Qt nó sử dụng và dữ liệu nghiệp vụ của chính nó.

Hook của binding Qt giúp thu thập thư viện và plugin theo các module được dùng. Ngoài platform plugin, một ứng dụng có thể cần plugin định dạng ảnh, TLS, SQL hoặc các thành phần khác. Ví dụ cửa sổ mở được nhưng ảnh JPEG không hiển thị vẫn có thể là lỗi đóng gói plugin. Ứng dụng dùng QML/Qt Quick hoặc Qt WebEngine có thêm thành phần runtime riêng; việc probe `QtWidgets` chạy được không chứng minh các nhánh đó đã đầy đủ.

Khi gặp thông báo kiểu “could not load the Qt platform plugin”:

- Đọc phần log đầy đủ để phân biệt không tìm thấy plugin với tìm thấy nhưng không nạp được.
- Tìm plugin trong đầu ra `onedir`, không giả định mọi phiên bản dùng cùng một đường dẫn thư mục.
- Kiểm tra binding, phiên bản Qt, kiến trúc CPU và thư viện native liên quan có nhất quán không.
- Kiểm tra biến `QT_PLUGIN_PATH`, `QT_QPA_PLATFORM_PLUGIN_PATH` hoặc `PATH` có làm ứng dụng nạp nhầm thư viện từ bộ Qt/Conda khác không.
- Nếu lỗi chỉ xuất hiện trên Linux đích, kiểm tra nền tảng hiển thị thực tế và các thư viện hệ thống còn thiếu, không chỉ mỗi tệp plugin.

Bật log plugin tạm thời khi chẩn đoán, ví dụ trên PowerShell:

```powershell
$env:QT_DEBUG_PLUGINS = "1"
try {
    & ".\dist\QtProbe\QtProbe.exe"
} finally {
    Remove-Item Env:QT_DEBUG_PLUGINS -ErrorAction SilentlyContinue
}
```

Dùng bản có console và xem cả log của ứng dụng. Không phát hành với các biến chẩn đoán được cài toàn cục. Không chép `qwindows.dll` từ một bản Qt bất kỳ trên Internet vào bundle. Một plugin không tương thích ABI có thể còn gây lỗi khó hiểu hơn việc thiếu plugin.

Cũng không coi `QT_QPA_PLATFORM=offscreen` là cách sửa cho một ứng dụng desktop cần hiển thị cửa sổ. Chế độ đó có thể phục vụ một số bài test không giao diện, nhưng không chứng minh người dùng mở được ứng dụng trên desktop của họ.

### 5.3. Tài nguyên Qt có thể đi theo hai cách

**Tệp ngoài qua `datas`:** phù hợp khi ứng dụng đã dùng `Path` để đọc JSON, template hoặc ảnh. Giữ nguyên hợp đồng đường dẫn như ở ví dụ Tkinter.

**Qt Resource System:** tài nguyên được khai báo trong `.qrc`, rồi chuyển thành module Python bằng công cụ tương ứng với binding, ví dụ:

```bash
pyside6-rcc resources.qrc -o resources_rc.py
```

Ứng dụng phải import module đã sinh và dùng đường dẫn Qt resource như `:/images/logo.png` đúng theo prefix và alias khai báo trong `.qrc`. Đây không phải đường dẫn filesystem để đưa vào `Path(":/images/logo.png").read_bytes()`. Không cần đóng gói lại cùng một ảnh theo cả hai cách nếu ứng dụng chỉ dùng bản Qt resource.

Dù chọn cách nào, kiểm tra bằng thao tác thực tế sử dụng tài nguyên: mở đúng màn hình có logo, đổi ngôn ngữ hoặc xuất đúng mẫu báo cáo. Nhìn thấy tên tệp trong thư mục chưa đủ chứng minh ứng dụng truy cập đúng nó.

## 6. Chuyển từ bản chẩn đoán sang bản phát hành

### 6.1. Chỉ ẩn console sau khi đã có cách thu lỗi

Trong spec minh họa, `console=True` giúp thấy traceback và log từ thành phần native khi khởi động trên các nền tảng phù hợp, đặc biệt Windows. Khi chuyển sang bản phát hành GUI, có thể dùng `console=False` trong cấu hình tương ứng, nhưng phải giữ logging ra tệp và phương án báo lỗi.

Ở bản Windows không có console, `sys.stdout` hoặc `sys.stderr` có thể không sẵn dùng. Không để chương trình hỏng chỉ vì một thư viện hoặc đoạn mã cố ghi vào chúng. Ví dụ đã kiểm tra `sys.stderr is not None` trước khi in thông báo dự phòng.

Cần smoke test lại sau khi ẩn console. Hai cấu hình này không hoàn toàn tương đương về kênh nhập/xuất và khả năng quan sát lỗi.

### 6.2. `onefile` không có cùng vòng đời tài nguyên với thư mục cài đặt

Nếu thực sự cần `onefile`, có thể tạo một spec riêng dùng kết quả `Analysis` và `PYZ` như trên, nhưng thay phần `EXE`/`COLLECT` bằng cấu trúc một tệp:

```python
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="ReportDesk",
    debug=False,
    strip=False,
    upx=False,
    console=False,
)
```

Trong cấu trúc này không giữ `exclude_binaries=True` và không dùng `COLLECT` như bản `onedir`. Đây là ví dụ cho cấu hình executable; các yêu cầu riêng về bundle macOS vẫn cần được xử lý bằng cấu hình phát hành phù hợp. Giữ hai spec khác tên nếu dự án phát hành cả hai dạng để tránh build nhầm.

Những điều phải kiểm tra thêm:

- Khởi động lần đầu có đáp ứng kỳ vọng của người dùng không.
- Vị trí giải nén tạm có cho phép ghi và nạp thư viện/executable không.
- Phần mềm bảo vệ máy hoặc chính sách doanh nghiệp có chặn quá trình khởi động không.
- Nhiều lần mở hoặc nhiều phiên ứng dụng có làm lộ giả định sai về một đường dẫn tạm cố định không.
- Dữ liệu người dùng có còn sau khi tắt và mở lại không.

Không lưu file cấu hình thay đổi, SQLite database hoặc kết quả công việc vào `RESOURCE_ROOT`. Điều đó có thể thất bại do quyền ghi ở `onedir` và mất dữ liệu theo vòng đời vùng giải nén ở `onefile`.

### 6.3. Lưu ý tiến trình con

Nếu GUI dùng `multiprocessing`, mã khởi động cần được bảo vệ đúng cách. Với ứng dụng frozen, dùng `freeze_support()` theo yêu cầu của luồng multiprocessing và gọi trước khi khởi tạo GUI hoặc bắt đầu công việc nặng:

```python
import multiprocessing

if __name__ == "__main__":
    multiprocessing.freeze_support()
    raise SystemExit(main())
```

Nếu không kiểm soát điểm vào, tiến trình con có thể mở thêm cửa sổ hoặc tạo vòng lặp sinh tiến trình. Ví dụ Tkinter trong bài không dùng multiprocessing nên không cần thêm nó chỉ để đóng gói. Nếu sản phẩm có tính năng này, smoke test phải thực sự gọi tính năng đó, không chỉ mở cửa sổ chính.

## 7. Smoke test trên máy sạch

Smoke test là kiểm tra ngắn để xác nhận các đường đi sống còn của bản phát hành. Nó không thay thế unit test, kiểm thử giao diện đầy đủ hay kiểm thử bảo mật, nhưng có thể bắt ngay lỗi “máy tôi chạy được”.

### 7.1. “Sạch” phải được định nghĩa

Một máy hoặc máy ảo kiểm tra nên có:

- Đúng hệ điều hành, kiến trúc và trạng thái cập nhật thuộc phạm vi hỗ trợ.
- Tài khoản người dùng thông thường, không dựa vào quyền quản trị.
- Không cài Python, Qt hoặc môi trường phát triển để vô tình bù phụ thuộc bị thiếu.
- Không mount checkout mã nguồn, không trỏ `PYTHONPATH` hoặc `PATH` về máy build.
- Không có biến Tcl/Tk hoặc Qt tự đặt để hỗ trợ bản phát triển.
- Những thành phần hệ thống đã công bố là điều kiện cài đặt của sản phẩm, nếu có.

Máy sạch không có nghĩa là loại bỏ cả các thư viện hệ thống mà hệ điều hành cần. Nếu ứng dụng Linux yêu cầu một desktop và một số thư viện hệ thống, hãy ghi rõ chúng. Container không có display server không tương đương máy desktop của người dùng. Máy ảo có phiên desktop thường phù hợp hơn để kiểm tra GUI tương tác.

Để kiểm tra cài đặt mới thật sự, dùng snapshot hoặc tài khoản mới. `draft.txt` từ một lần thử cũ cũng có thể che mất việc thiếu `defaults.json` nếu mã đọc tài nguyên chỉ nằm trong nhánh khởi tạo lần đầu của một ứng dụng khác.

### 7.2. Chuyển đúng artifact, không chuyển cả môi trường phát triển

1. Build trên máy build và ghi nhận cấu hình build.
2. Lấy nguyên artifact trong `dist`, không lấy tệp trong `build`.
3. Đóng gói hoặc cài đặt đúng như cách dự định giao cho người dùng.
4. Ghi nhận mã băm, chẳng hạn SHA-256, của gói được chuyển.
5. Chuyển sang máy kiểm tra mà không kèm `.venv` hay cây mã nguồn.
6. Kiểm tra trên bản nhận được; nếu sửa rồi build lại, đó là một artifact mới cần kiểm tra lại.

Nếu sau smoke test còn ký mã, tạo bộ cài hoặc sửa nội dung gói, cần kiểm tra lại sản phẩm sau bước đó. Kết quả của executable trước khi đóng bộ cài không tự xác nhận shortcut, quyền truy cập hoặc cấu trúc thư mục do bộ cài tạo ra.

### 7.3. Bộ kiểm tra tối thiểu cho ví dụ ReportDesk

| Thao tác | Kết quả chấp nhận | Loại lỗi có thể phát hiện |
|---|---|---|
| Mở từ trình quản lý tệp | Cửa sổ xuất hiện và tương tác được | Thiếu runtime, lỗi plugin, lỗi khởi động |
| Mở từ một thư mục làm việc khác | Vẫn đọc được tiêu đề và nội dung mặc định | Phụ thuộc vào `cwd` |
| Kiểm tra tiếng Việt | Tiêu đề, nội dung và hộp thoại hiển thị đúng | Encoding, font, xử lý chuỗi |
| Nhập nội dung có dấu rồi lưu | Hộp thoại thành công; dữ liệu nằm trong thư mục người dùng | Ghi nhầm thư mục cài đặt, thiếu quyền ghi |
| Đóng và mở lại | Nội dung đã lưu được phục hồi | Mất dữ liệu trong vùng tạm, sai đường dẫn |
| Mở màn hình dùng ảnh hoặc bản dịch, nếu sản phẩm có | Tài nguyên được nạp đúng | Thiếu `datas` hoặc plugin định dạng ảnh |
| Đóng ứng dụng | Không còn tiến trình ứng dụng hoặc worker treo ngoài dự kiến | Lỗi vòng đời thread/process |
| Xem log | Có bản ghi khởi động, không có traceback ngoài dự kiến | Lỗi âm thầm sau khi bỏ console |

Ví dụ khởi động từ thư mục khác trên Windows, thay đường dẫn bằng nơi artifact thật sự được giải nén:

```powershell
Push-Location $env:TEMP
try {
    & "C:\Test Packages\ReportDesk\ReportDesk.exe"
} finally {
    Pop-Location
}
```

Ví dụ trên Linux với một vị trí cài đặt thử:

```bash
cd /tmp
"/opt/test-packages/ReportDesk/ReportDesk"
```

Ngoài trường hợp đường dẫn thông thường, hãy thử vị trí có khoảng trắng và ký tự Unicode nếu đó là phạm vi sản phẩm cần hỗ trợ. Với bản phát hành GUI, mở từ shortcut hoặc trình quản lý tệp là một bước riêng, không được bỏ qua chỉ vì khởi động từ terminal thành công.

Với sản phẩm Qt, bổ sung thao tác sử dụng đúng platform plugin, đọc ảnh, đổi bản dịch hoặc mở thành phần Qt chuyên biệt mà sản phẩm dùng. Với sản phẩm có database, API hoặc tác vụ nền, chọn ít nhất một luồng sống còn tương ứng; phân biệt rõ lỗi thiếu thành phần đóng gói với lỗi dịch vụ bên ngoài không sẵn sàng.

### 7.4. Bằng chứng đủ để quyết định phát hành

Một biên bản ngắn cần nêu:

- Phiên bản ứng dụng hoặc commit nguồn, bộ công cụ build và tên cấu hình spec.
- Tên artifact và mã băm của đúng gói đã kiểm tra.
- Hệ điều hành, kiến trúc, tài khoản kiểm tra và điều kiện hệ thống đã cài.
- Các bước đã chạy, kết quả mong đợi, kết quả thực tế.
- Đường dẫn log và ảnh chụp hoặc lỗi quan sát được khi có thất bại.
- Kết luận đạt hoặc không đạt, cùng giới hạn hỗ trợ còn lại.

Không ghi “PASS” chỉ vì executable tồn tại hoặc cửa sổ ló lên rồi biến mất. Với ví dụ trong bài, phải đọc được tài nguyên, lưu được bản nháp và mở lại được bản nháp trên máy sạch mới hoàn thành đường đi sống còn.

## Lỗi thường gặp và cách sửa

Khi bản đóng gói không chạy, thay đổi từng yếu tố và giữ lại log của lần thất bại. Thứ tự khoanh vùng hữu ích là:

```mermaid
flowchart TD
    A["Chạy nguồn trong môi trường build"] --> B{"Nguồn chạy được?"}
    B -->|Không| C["Sửa môi trường hoặc mã nguồn"]
    B -->|Có| D["Chạy onedir có console trên máy build"]
    D --> E{"Onedir chạy được?"}
    E -->|Không| F["Kiểm tra datas, import và hook"]
    E -->|Có| G["Chạy đúng artifact trên máy sạch"]
    G --> H{"Máy sạch đạt?"}
    H -->|Không| I["Kiểm tra phụ thuộc ngầm và nền tảng đích"]
    H -->|Có| J["Kiểm tra bản GUI hoặc onefile và gói cuối"]
```

Nếu nguồn không chạy, chưa có cơ sở đổ lỗi cho PyInstaller. Nếu `onedir` cũng không chạy trên máy build, tập trung vào phân tích import, dữ liệu và hook. Nếu chỉ máy sạch lỗi, tập trung vào phụ thuộc ngầm, kiến trúc, thư viện hệ thống và đường dẫn bị rò từ máy build. Nếu chỉ `onefile` lỗi, xem vùng tạm và chính sách thực thi trước khi sửa mã tài nguyên một cách ngẫu nhiên.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Mở rồi tắt, không có cửa sổ; che lỗi bằng `except: pass` | Lỗi khởi động bị nuốt, nhất là khi không có console; không còn bằng chứng để xác định nguyên nhân | Dùng bản có console để đọc traceback và exit code; giữ `logging.exception` trong nhánh lỗi. Không biến lỗi khởi động thành thành công giả |
| Chỉ chạy khi đứng tại thư mục dự án; dùng `Path("assets/defaults.json")` | `cwd` thay đổi theo cách mở ứng dụng; hoặc `datas` chưa chứa JSON nên shortcut làm lộ lỗi | Dùng `RESOURCE_ROOT / "assets" / "defaults.json"` và khai báo `datas` khớp. Build lại, chạy từ thư mục khác; không buộc người dùng `cd` |
| Tk báo thiếu `init.tcl`; trỏ `TCL_LIBRARY` về máy build | Thiếu dữ liệu Tcl/Tk, lệch bộ runtime hoặc biến môi trường che mất bundle lỗi | Kiểm tra `python -m tkinter`, log hook và đầu ra thu thập; sửa bộ Python/Tk hoặc cấu hình hook phù hợp. Bỏ đường dẫn môi trường tự đặt rồi thử lại trên máy sạch |
| Qt tìm thấy nhưng không nạp được plugin; chép DLL từ bộ Qt khác | Plugin có thể lệch ABI/kiến trúc hoặc thiếu thư viện phụ thuộc; có tệp chưa có nghĩa là nạp được | Bật `QT_DEBUG_PLUGINS` trong phiên chẩn đoán, kiểm tra native dependency và đường dẫn plugin; build lại trong môi trường chỉ có binding đã chọn, không dùng DLL tùy tiện |
| Màn hình chính mở được nhưng tính năng xuất hoặc ảnh lỗi | Import động, resource hoặc plugin chuyên biệt chỉ được dùng ở nhánh đó, nên test mở cửa sổ bỏ sót lỗi | Với module Python, bổ sung đúng `hiddenimports`/hook; với JSON/ảnh, sửa `datas` hoặc Qt resource; với plugin, kiểm tra hook/native dependency. Chạy lại chính tính năng lỗi |
| Lưu vào cạnh executable hoặc `RESOURCE_ROOT`, rồi yêu cầu chạy quản trị | Thư mục cài đặt có thể chỉ đọc; dữ liệu trong vùng tạm có thể mất khi đóng `onefile` | Ghi vào thư mục dữ liệu người dùng, bắt `OSError` và chỉ báo thành công sau khi ghi xong. Thử bằng tài khoản thường và kiểm tra dữ liệu sau khởi động lại |
| `onefile` lỗi nhưng `onedir` đạt; hướng dẫn tắt bảo vệ máy | Vùng tạm không cho nạp mã, chính sách thực thi hoặc cơ chế bảo vệ chặn khởi động; artifact chưa phù hợp máy đích | Thu log, xác nhận quyền và chính sách với môi trường hỗ trợ; cân nhắc phát hành `onedir`/bộ cài đã kiểm chứng. Không tắt bảo vệ máy hoặc áp dụng ngoại lệ toàn cục để che lỗi |

Đọc cảnh báo build có chọn lọc. Không phải mọi dòng missing module đều là lỗi sản phẩm: một số gói có import tùy chọn theo hệ điều hành hoặc tính năng. Ngược lại, không được bỏ qua một cảnh báo liên quan đến tính năng ứng dụng thực sự dùng chỉ vì build đã kết thúc với mã thành công.

Nếu log có đường dẫn, dữ liệu nhập hoặc thông tin hệ thống, hãy rà soát trước khi gửi cho người khác. Log không nên chứa mật khẩu, token hay nội dung nhạy cảm của người dùng.

## 8. Hoàn tất một vòng đóng gói có thể lặp lại

Vòng làm việc nên tạo ra được chuỗi bằng chứng sau:

```mermaid
flowchart LR
    A["Mã nguồn, phụ thuộc đã chốt và spec"] --> B["Build trên nền tảng đích"]
    B --> C["Nhận diện artifact bằng tên và mã băm"]
    C --> D["Smoke test đường đi sống còn trên máy sạch"]
    D --> E{"Kết quả đạt?"}
    E -->|Không| A
    E -->|Có| F["Lưu biên bản và bàn giao đúng gói cuối"]
```

Để tự thực hành, dùng ví dụ Tkinter và thực hiện lần lượt:

1. Chạy từ nguồn, nhập tiếng Việt, lưu rồi mở lại.
2. Build `onedir` từ spec; mở nó khi thư mục làm việc không phải thư mục dự án.
3. Chuyển toàn bộ artifact sang máy ảo sạch và chạy bộ kiểm tra ở trên.
4. Trong một bản cấu hình thử nghiệm riêng, bỏ khai báo `datas` để quan sát lỗi đọc tài nguyên; sau đó khôi phục cấu hình đúng và build lại.
5. Khi bản `onedir` đạt, thử cấu hình không console hoặc `onefile`, rồi kiểm tra lại đúng artifact mới.
6. Nếu chọn Qt cho sản phẩm, thực hiện một vòng tương tự trong môi trường chỉ có binding đã chọn, bắt đầu bằng probe nhỏ rồi chuyển sang ứng dụng thật.

Không xóa hoặc đổi thành phần trong gói đã xác định là bản phát hành để “sửa nhanh” mà không build và kiểm tra lại. Bài học cốt lõi không phải là nhớ một lệnh PyInstaller dài: đó là kiểm soát được runtime GUI, hợp đồng đường dẫn tài nguyên và điều kiện chạy trên máy của người nhận. Một bundle chỉ sẵn sàng khi những giả định ấy đã được kiểm chứng ngoài máy phát triển.

## Bài thực hành

Các tình huống dưới đây độc lập. Mỗi bài yêu cầu một quyết định hoặc sản phẩm cụ thể; không cần coi việc có executable là bằng chứng kiểm thử đã đạt.

1. **Cơ bản — hợp đồng đường dẫn.** Dự án có `desk/Desk.spec`, `desk/src/main.py` và `desk/src/assets/settings.json` chứa `{"title": "Bàn làm việc"}`. Trong mã đang dùng `Path("assets/settings.json")`; bản `onedir` chỉ đọc được khi mở từ `desk/src`. Viết đoạn đọc JSON không dựa vào `cwd`, cặp nguồn–đích `datas` trong spec và hai phép thử chứng minh cả chạy từ nguồn lẫn bundle đọc được tiêu đề khi khởi động ở thư mục khác.
2. **Chẩn đoán biên — hai runtime GUI.** Ca A là ứng dụng Tkinter: `python -m tkinter` mở được trong môi trường build nhưng bundle báo thiếu `init.tcl` ở máy sạch; phiên chạy có `TCL_LIBRARY` trỏ tới thư mục máy phát triển không tồn tại trên máy đó. Ca B là ứng dụng PySide6: log nói tìm thấy platform plugin nhưng không nạp được; gói có DLL plugin từng được chép từ một bản Qt khác. Với mỗi ca, đưa ra ba bước kiểm tra/sửa theo thứ tự và nêu bằng chứng cần có trước khi kết luận đã khắc phục. Không coi hai ca là cùng một lỗi hay cài thêm binding để thử vận may.
3. **Xử lý lỗi ghi — không đổi lỗi thành thành công.** Một GUI Windows chạy bằng tài khoản thường, log ghi được tại `%LOCALAPPDATA%/NoteDesk/app.log`, nhưng nút Lưu đang ghi `C:/Program Files/NoteDesk/draft.txt` và gặp `PermissionError`. Dữ liệu nhập là `Ghi chú có dấu: Đặng`. Đề xuất đường dẫn thay thế, luồng xử lý thành công/thất bại và ba phép thử chấp nhận gồm lưu thành công, từ chối ghi có kiểm soát và mở lại. Không yêu cầu nâng quyền hay ghi vào bundle.
4. **Tổng hợp — quyết định phát hành.** PhotoDesk dùng PySide6 trên Windows x64, đọc JPEG, nạp động module `photodesk_export.csv_backend` và cần chạy không console. Artifact A (`onedir` có console) đã qua thử mở cửa sổ; sau đó nhóm tạo B không console rồi ký và đóng thành gói C. Máy kiểm tra là VM Windows x64 có desktop, tài khoản thường, không có Python/Qt. Thiết kế tối thiểu tám bước smoke test cho **C**, một mẫu biên bản ngắn và quyết định có được dùng kết quả A để cho C đạt không. Các gói đều có tên và SHA-256 riêng nhưng đề chưa cung cấp giá trị đo; không tự điền mã băm hay kết quả PASS.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**Bài 1.** Trong `main.py`, dùng đường dẫn theo entry script:

```python
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
settings = json.loads(
    (BASE / "assets" / "settings.json").read_text(encoding="utf-8")
)
```

Trong spec, đặt `ROOT = Path(SPECPATH).resolve()` sau khi import `Path`, rồi truyền `datas=[(str(ROOT / "src" / "assets"), "assets")]` vào `Analysis`. Đích `assets` phải khớp với phần ghép đường dẫn trong mã. Phép thử thứ nhất chạy entry script bằng đường dẫn tuyệt đối từ thư mục tạm, kiểm tra tiêu đề `Bàn làm việc`; phép thử thứ hai chạy executable `onedir` bằng đường dẫn tuyệt đối từ một thư mục khác, không kèm checkout nguồn, kiểm tra cùng tiêu đề. Hai phép thử loại trừ việc JSON vô tình được tìm từ `cwd` hoặc từ checkout.

**Bài 2.** Ca A: (1) ghi lại log lỗi và chạy thử trong phiên không có `TCL_LIBRARY`/`TK_LIBRARY` tự đặt; không sửa biến toàn cục của người dùng; (2) nếu vẫn lỗi, đối chiếu đúng interpreter build, log hook và bộ dữ liệu Tcl/Tk trong `onedir`, kiểm tra kiến trúc; (3) sửa môi trường Python/Tk hoặc cấu hình thu thập có bằng chứng, build lại rồi chạy trên máy sạch không dựa vào Python ngoài bundle. Biến môi trường là nghi vấn mạnh nhưng thông báo lỗi chưa chứng minh nó là nguyên nhân duy nhất. Bằng chứng đạt gồm cửa sổ mở, thao tác lưu/mở lại hoạt động và không còn lỗi khởi động ở artifact mới.

Ca B: (1) bật `QT_DEBUG_PLUGINS` riêng cho phiên chẩn đoán để đọc lý do không nạp được; (2) loại bỏ cách vá DLL thủ công, build sạch trong môi trường chỉ có PySide6 đã chốt, kiểm tra hook, kiến trúc và native dependency của plugin; (3) thử lại chính bundle mới trên VM không có đường dẫn Qt ngoài gói, rồi tắt biến chẩn đoán. Bằng chứng là GUI thực sự hiển thị và các tính năng Qt đã dùng hoạt động, không chỉ sự tồn tại của tệp plugin. “Tìm thấy” không đồng nghĩa “tương thích và nạp được”.

**Bài 3.** Dùng `draft.txt` trong thư mục dữ liệu người dùng `NoteDesk`, cùng gốc quy ước với log nhưng không ghi cạnh executable. Luồng Lưu lấy văn bản, ghi UTF-8 trong `try`, bắt `OSError` để ghi log và hiện thông báo thất bại, chỉ thông báo thành công trong `else`. `PermissionError` thuộc `OSError`, nên nhánh này bắt đúng lỗi mà không che nó bằng thành công giả.

Ba phép thử: (1) nhập chính chuỗi đã cho, lưu bằng tài khoản thường, kiểm tra tệp ở Local AppData chứa đúng chuỗi; (2) trong môi trường thử riêng, mô phỏng thao tác ghi ném `PermissionError`, xác nhận hiện lỗi, log có sự kiện và không có thông báo thành công, không thay đổi quyền thư mục hệ thống thật; (3) đóng rồi mở lại từ `cwd` khác và kiểm tra nội dung phục hồi. Không tự xóa dữ liệu người dùng nếu lần ghi thất bại. Với sản phẩm cần chống mất dữ liệu khi ghi dở, phải bổ sung và kiểm thử cơ chế ghi nguyên tử riêng; việc bắt exception tự nó chưa bảo đảm điều đó.

**Bài 4.** Không dùng A để cho C đạt: mới kiểm tra một màn hình, B đổi chế độ console và C đổi bước phân phối nên chuỗi bằng chứng chưa bao phủ sản phẩm cuối. Một kế hoạch hợp lệ cho C gồm:

1. Ghi nhận tên, SHA-256 thực đo, phiên bản/commit và cấu hình build; đối chiếu gói nhận trên VM.
2. Xác nhận VM đúng OS/CPU, không có checkout, Python/Qt ngoài gói và không có biến môi trường hỗ trợ máy build.
3. Giải nén hoặc cài đúng hình thức phân phối, kiểm tra chữ ký bằng cơ chế hệ điều hành và mở bằng tài khoản thường từ trình quản lý tệp/shortcut.
4. Chạy từ `cwd` khác và vị trí có khoảng trắng; thêm Unicode nếu nằm trong phạm vi hỗ trợ.
5. Mở ảnh JPEG cụ thể, kiểm tra ảnh hiển thị thật để bao phủ plugin định dạng ảnh.
6. Kích hoạt xuất CSV để thực thi import động, kiểm tra tệp đầu ra và nội dung mong đợi; nếu thiếu module thì sửa hook/`hiddenimports` rồi build lại, không chỉ thử mở cửa sổ.
7. Lưu một thiết lập hoặc dữ liệu thử vào thư mục người dùng, đóng rồi mở lại để xác nhận tồn tại.
8. Gây một lỗi đầu vào có kiểm soát, kiểm tra thông báo và log khi không có console, không lộ token hay nội dung nhạy cảm.
9. Đóng ứng dụng, xác nhận không còn tiến trình treo; thu log và kết luận cho từng bước.

Mẫu biên bản: các trường **Phiên bản/commit**, **spec và bộ phiên bản build**, **tên gói C và SHA-256 thực đo**, **VM/OS/CPU/tài khoản/điều kiện hệ thống**, **bước thử – mong đợi – thực tế – bằng chứng**, **kết luận và giới hạn**. Chưa thực thi thì ghi `CHƯA CHẠY`, chưa đo hash thì ghi `Chưa đo`, không ghi PASS. Nếu thay gói sau khi sửa lỗi, cần mã băm và biên bản cho gói mới vì kết quả cũ không còn định danh nó.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao executable trong `onedir` không thể được lấy riêng để gửi, và vì sao `onefile` chưa phải bộ cài?
2. `cwd`, `__file__` và `sys.executable` biểu diễn ba vị trí khác nhau như thế nào trong ứng dụng frozen?
3. Vì sao thêm `init.tcl` hoặc `defaults.json` vào `hiddenimports` không phải cách sửa đúng?
4. Qt đã báo tìm thấy platform plugin nhưng vẫn không mở cửa sổ. Tại sao chỉ kiểm tra tên tệp plugin là chưa đủ?
5. Điều gì có thể xảy ra nếu lưu dữ liệu người dùng trong `RESOURCE_ROOT` của `onefile`, và vì sao việc chạy được một lần không phát hiện hết vấn đề?
6. Vì sao phải kiểm tra lại sau khi ẩn console, ký mã hoặc đóng bộ cài, dù mã nguồn nghiệp vụ không đổi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `onedir` cần các thư viện/runtime/dữ liệu nằm cùng cây phân phối, nên một executable riêng thường thiếu thành phần khi chạy. `onefile` gom thành phần để giải nén khi chạy, không tự tạo quy trình cài đặt, shortcut hay gỡ cài đặt; đó là trách nhiệm của lớp bộ cài.
2. `cwd` là thư mục làm việc của phiên chạy, có thể thay đổi theo cách mở. `__file__` của module là vị trí module theo bố cục nguồn/bundle; với PyInstaller phù hợp, có thể dùng nó để tìm tài nguyên đã khai báo khớp. `sys.executable` là executable đang khởi động ứng dụng frozen, không mặc định là gốc tài nguyên, nhất là khi `onefile` giải nén ở nơi khác.
3. `hiddenimports` khai báo tên module Python mà phân tích import bỏ sót. JSON là dữ liệu cho `datas`; Tcl/Tk còn cần dữ liệu script và thư viện native do hook/runtime thu thập phù hợp. Đặt tên tệp vào danh sách module không thay thế được việc thu thập đúng loại thành phần.
4. Bộ nạp còn phải giải quyết thư viện phụ thuộc, kiến trúc, ABI và đường dẫn tìm kiếm. Plugin không tương thích hoặc thiếu dependency vẫn có thể hiện diện; cần log plugin và kiểm tra native dependency trong đúng môi trường, không chép một plugin bất kỳ.
5. Có thể mất dữ liệu khi vùng giải nén tạm bị dọn, hoặc không ghi được tùy môi trường. Một lần chạy chỉ xác nhận trạng thái hiện tại, không kiểm tra tính bền vững sau đóng/mở lại; phải lưu ở thư mục dữ liệu người dùng và kiểm tra qua nhiều lần khởi động.
6. Ẩn console làm thay đổi kênh báo lỗi và có thể khiến `stdout`/`stderr` không sẵn dùng. Ký/đóng bộ cài tạo sản phẩm cuối có thể chịu kiểm tra tin cậy, cấu trúc đường dẫn hoặc quyền khác trước. Chỉ kết quả gắn với đúng sản phẩm sau các bước đó mới chứng minh cách người dùng nhận và mở ứng dụng đã được kiểm tra.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi lại OS/CPU đích, phiên bản Python, PyInstaller, GUI toolkit và hooks; môi trường build chỉ có binding Qt đã chọn nếu dùng Qt.
- [ ] Xác nhận nguồn chạy được bằng đúng interpreter; với Tkinter, `python -m tkinter` mở cửa sổ trước khi build.
- [ ] Đối chiếu mọi JSON/ảnh/bản dịch với `datas` hoặc Qt resource và đường dẫn trong mã; chạy được khi đổi `cwd`.
- [ ] Chuyển nguyên cây `onedir` hoặc đúng `onefile`/bộ cài cuối; không phụ thuộc checkout, `.venv` hay biến môi trường của máy build.
- [ ] Kiểm tra runtime Tcl/Tk hoặc Qt platform plugin; thực thi thêm tính năng cần plugin chuyên biệt và import động mà ứng dụng sử dụng.
- [ ] Ghi dữ liệu bằng tài khoản thường vào thư mục người dùng, không vào bundle; đóng/mở lại xác nhận dữ liệu còn nguyên.
- [ ] Kiểm tra nhánh lỗi tài nguyên/ghi tệp có thông báo hoặc log hữu ích; không có `except: pass` che lỗi và không báo lưu thành công khi ghi thất bại.
- [ ] Smoke test bản không console và các đường đi sống còn trên máy sạch đúng nền tảng; nếu có `onefile`, kiểm tra chính sách vùng tạm và lần chạy đầu.
- [ ] Rà log không chứa bí mật; ghi mã băm của đúng gói cuối sau ký/đóng bộ cài và đối chiếu với gói đã chạy thử.
- [ ] Lưu biên bản từng bước mong đợi/thực tế/bằng chứng; chặn phát hành khi còn lỗi sống còn, build lại và thử lại nếu artifact thay đổi.

## Tài liệu tham khảo

- [PyInstaller Documentation](https://pyinstaller.org/en/stable/): Tra các mục *Operating Mode*, *Run-time Information*, *Using Spec Files* và *When Things Go Wrong* để đối chiếu `onedir`/`onefile`, đường dẫn bundle, `datas`, hook và chẩn đoán bản đóng gói theo phiên bản công cụ đã chọn.
- [Python — tkinter: Python interface to Tcl/Tk](https://docs.python.org/3/library/tkinter.html): Tra cách xác nhận Tkinter hoạt động, quan hệ Python–Tcl/Tk và đặc điểm runtime GUI trước khi quy lỗi cho bước đóng gói.
- [Qt for Python Documentation](https://doc.qt.io/qtforpython-6/): Tra hướng dẫn triển khai PySide6, Qt Resource System và `QStandardPaths`; dùng tài liệu đúng bộ Qt đã build để xác định tài nguyên, vị trí dữ liệu người dùng và thành phần cần phát hành.
