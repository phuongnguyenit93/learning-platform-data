# Đóng gói ứng dụng kèm tài nguyên bằng quy trình đã học và smoke test trên máy sạch

> **Trọng tâm bài học:** đóng gói GUI TaskManagerDemo cùng runtime và tài nguyên để thiết kế một bản bàn giao độc lập với máy phát triển. **Nguyên tắc cốt lõi:** tài nguyên trong gói là chỉ đọc, dữ liệu người dùng nằm ngoài gói; chỉ chấp nhận đúng artifact khi có bằng chứng smoke trên máy sạch, không suy diễn từ việc build thành công.

## Mục tiêu học tập

Sau bài học, người học cần giải thích và thực hiện được, trong môi trường thực hành được phép:

- Phân biệt tài nguyên đi cùng chương trình với dữ liệu người dùng được phép thay đổi.
- Cấu hình PyInstaller thu thập đúng tệp và giữ đúng đường dẫn tương đối.
- Tạo gói cho một hệ điều hành/kiến trúc xác định, giữ lại thông tin để dựng lại.
- Viết và ghi nhận smoke test trên máy sạch, kể cả tình huống thiếu tài nguyên.
- Quyết định chấp nhận hay chặn bản phát hành dựa trên bằng chứng, không chỉ dựa vào việc thấy cửa sổ xuất hiện.

## Bối cảnh và ranh giới của bài

Ứng dụng quản lý công việc chạy được trong IDE chưa phải là một bản phát hành. IDE có thể đang cung cấp thư mục làm việc, Python, Tcl/Tk và những tệp mà máy người dùng không có. Bài này nối mã nguồn của dự án desktop với một gói ứng dụng có thể bàn giao: mã, runtime, tài nguyên chỉ đọc và cách kiểm tra gói độc lập với môi trường phát triển.

Trong phạm vi **PYTHON_APPLICATION_DEVELOPMENT**, đây là một nhánh phát hành ứng dụng Python có GUI và cơ sở dữ liệu cục bộ. Ta dùng ứng dụng học tập do mình sở hữu, không kết nối API, không có tác vụ nền hay máy chủ WSGI/ASGI. Không cần đưa các thành phần web của module vào một ứng dụng desktop chỉ để đóng gói.

**Lưu ý về bằng chứng:** mọi lệnh, mã và kết quả dưới đây là hướng dẫn hoặc ví dụ minh họa. Bài viết không ghi nhận một lần cài đặt, build, chạy GUI, smoke test, kiểm thử tự động hay triển khai thực tế nào. Các ô kết quả thực tế phải để `CHƯA CHẠY` cho đến khi có người thực hiện và lưu bằng chứng.

## 1. Chốt hợp đồng phát hành trước khi đóng gói

Ta chọn một đích cụ thể để tránh trộn cú pháp và cấu trúc gói giữa các nền tảng:

| Thành phần | Quyết định của ví dụ |
|---|---|
| Ứng dụng | `TaskManagerDemo`, phiên bản học tập `0.1.0` |
| Máy build | Windows 11 x64, CPython 3.12 x64 có Tcl/Tk |
| Công cụ | PyInstaller `6.16.0`, cố định để đối chiếu tài liệu theo phiên bản |
| Máy đích | Windows 11 x64, tài khoản thường, không cài Python hoặc IDE |
| Dạng phát hành | `onedir`: một thư mục ứng dụng được nén thành ZIP |
| Tài nguyên bắt buộc | `defaults.json`: tiêu đề và hai công việc mẫu |
| Tài nguyên trang trí | `logo.png`: ảnh PNG do người học sở hữu hoặc có quyền phân phối |
| Dữ liệu thay đổi | SQLite và log trong thư mục riêng dưới home của người dùng |
| Phạm vi kiểm tra | Chạy một phiên ứng dụng với dữ liệu giả, không dùng dữ liệu cá nhân |

Đây là đích thực hành được chọn, không phải tuyên bố hỗ trợ mọi bản Windows. Khi thực hiện, phải bổ sung số build Windows, bản vá Python, phiên bản Tcl/Tk và phiên bản các phụ thuộc vào hồ sơ build.

PyInstaller thu thập trình thông dịch và các phụ thuộc của chương trình để người nhận không cần cài Python riêng. Tuy nhiên, gói vẫn phụ thuộc nền tảng: không dùng bản `.exe` tạo trên Windows như một bản phát hành cho Linux hoặc macOS. Mỗi đích cần một lượt build và xác minh phù hợp. Bài chọn `onedir` vì dễ quan sát, sao chép và chẩn đoán thiếu tệp hơn trước khi cân nhắc `onefile`. [Cơ chế đóng gói của PyInstaller 6.16.0](https://pyinstaller.org/en/v6.16.0/operating-mode.html)

Ba mức thành công khác nhau:

1. **Build thành công:** công cụ đã tạo đầu ra, không chứng minh ứng dụng chạy đúng.
2. **Smoke test đạt:** đường đi quan trọng hoạt động trên môi trường đích đã ghi nhận.
3. **Sẵn sàng phát hành rộng:** còn cần chính sách hỗ trợ, kiểm thử sâu, giấy phép, ký số hoặc bộ cài nếu dự án yêu cầu. Bài này không thay thế các việc đó.

## 2. Hai vùng lưu trữ không được nhầm lẫn

```mermaid
flowchart TD
    A["Mã nguồn, tài nguyên đã duyệt và môi trường build"] --> B["PyInstaller với tệp spec"]
    B --> C["Gói onedir: executable, runtime, defaults và logo"]
    C --> D["Người dùng chạy bằng tài khoản thường"]
    D --> E["Home/.taskmanager-demo: vùng được ghi"]
    E --> F["tasks.sqlite3: công việc và marker khởi tạo"]
    E --> G["app.log: khởi động, kết thúc và chẩn đoán"]
```

| Loại tệp | Có trong gói? | Có ghi đè khi chạy? | Nếu thiếu/hỏng |
|---|---:|---:|---|
| `defaults.json` | Có | Không | Báo lỗi khởi động, không thay đổi DB |
| `logo.png` | Có ở bản phát hành này | Không | Ghi cảnh báo, vẫn cho dùng tính năng |
| `tasks.sqlite3` | Không | Có, trong home | Tạo mới khi lần đầu; lỗi DB hiện có phải được báo |
| `app.log` | Không | Có, trong home | Báo không chuẩn bị được vùng lưu nếu không mở được log |
| `.venv-build`, mã nguồn, cache build | Không | Không áp dụng | Không chuyển cho máy đích |

Hai lỗi điển hình cần tránh:

```python
# Sai với hợp đồng này: phụ thuộc thư mục đang đứng khi mở ứng dụng.
open("assets/defaults.json", encoding="utf-8")

# Sai: trộn dữ liệu người dùng vào vùng tài nguyên của chương trình.
# sqlite3.connect(ASSET_DIR / "tasks.sqlite3")
```

Không sửa bằng `os.chdir()` để che giấu thiết kế đường dẫn sai. Cũng không yêu cầu chạy bằng quyền quản trị chỉ để lưu một công việc cá nhân.

Trong ví dụ, `.taskmanager-demo` dưới `Path.home()` là quy ước đơn giản cho ứng dụng học tập. Ứng dụng sản phẩm nên chọn thư mục dữ liệu/log theo quy ước hệ điều hành và chính sách tổ chức; thay đổi quy ước đó cần có kế hoạch di chuyển dữ liệu, không tự bỏ DB cũ.

## 3. Cấu trúc đầu vào tối thiểu

Đây là cây dự án để người học chuẩn bị trong khu vực thực hành riêng. Các tên tệp dưới đây là **nội dung ví dụ**, không phải bằng chứng chúng đã được tạo hoặc chạy.

```text
task-manager-demo/
├── desktop_entry.py
├── taskmanager.spec
├── src/
│   └── task_manager/
│       ├── __init__.py
│       ├── app.py
│       ├── resources.py
│       └── assets/
│           ├── defaults.json
│           └── logo.png
└── build-requirements.lock       # tạo sau bước chốt môi trường build
```

- `__init__.py` có thể rỗng.
- Chuẩn bị một PNG nhỏ, hợp lệ, có quyền sử dụng, đặt tên `logo.png`. Bài không đính kèm ảnh nhị phân. Đây là một đầu vào người học phải cung cấp trước khi build cấu hình bên dưới.
- Không đưa DB thật, tệp `.env`, khóa API, dữ liệu khách hàng hoặc đường dẫn máy phát triển vào `assets`.
- `logo.png` dùng bên trong GUI. Nó không tự trở thành biểu tượng của tệp `.exe`. Biểu tượng executable trên Windows là cấu hình build riêng, thường dùng `.ico`; bài không yêu cầu bước trang trí đó.

Tệp `src/task_manager/assets/defaults.json`:

```json
{
  "schema_version": 1,
  "window_title": "Công việc cá nhân",
  "initial_tasks": [
    "Đọc hướng dẫn sử dụng",
    "Tạo công việc đầu tiên"
  ]
}
```

JSON là tài nguyên cấu hình bắt buộc, không phải nơi ứng dụng lưu công việc mới. Ví dụ có đúng hai mục khởi tạo; điều này giúp dự đoán được kết quả smoke test lần đầu.

### Bộ nạp tài nguyên không phụ thuộc thư mục làm việc

Tệp `src/task_manager/resources.py`:

```python
import json
from pathlib import Path

ASSET_DIR = Path(__file__).resolve().parent / "assets"


class ResourceError(RuntimeError):
    pass


def load_defaults():
    path = ASSET_DIR / "defaults.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ResourceError("Không đọc được assets/defaults.json") from exc

    if not isinstance(data, dict):
        raise ResourceError("defaults.json phải chứa một object")
    if type(data.get("schema_version")) is not int or data["schema_version"] != 1:
        raise ResourceError("Không hỗ trợ schema_version của defaults.json")

    title = data.get("window_title")
    tasks = data.get("initial_tasks")
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
        raise ResourceError("window_title phải là chuỗi dài 1–100 ký tự")
    if not isinstance(tasks, list) or len(tasks) > 100:
        raise ResourceError("initial_tasks phải là danh sách tối đa 100 mục")
    if any(not isinstance(t, str) or not 1 <= len(t.strip()) <= 200 for t in tasks):
        raise ResourceError("Mỗi công việc mẫu phải dài 1–200 ký tự")
    return {"window_title": title.strip(), "initial_tasks": [t.strip() for t in tasks]}
```

`__file__` của module được dùng làm mốc, không phải vị trí hiện tại của terminal hay shortcut. Với PyInstaller, đường dẫn tài nguyên trong gói phải khớp vị trí tương đối của module: `task_manager/assets`. Đây là lý do cặp `source`–`destination` trong cấu hình build ở phần sau rất quan trọng. Không hard-code `_internal` hoặc thư mục tạm vào mã ứng dụng. [Thông tin đường dẫn lúc chạy của PyInstaller 6.16.0](https://pyinstaller.org/en/v6.16.0/runtime-information.html)

## 4. Tích hợp tài nguyên, SQLite và lỗi khởi động vào GUI

Nếu dự án đã có các lớp giao diện và repository, áp dụng cùng hợp đồng vào các lớp đó, không cần thay toàn bộ ứng dụng. Mã tối thiểu sau giúp tự đối chiếu đường đi từ tài nguyên đến GUI và dữ liệu bền vững.

Tệp `src/task_manager/app.py`:

```python
import logging
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk

from task_manager.resources import ASSET_DIR, load_defaults

VERSION = "0.1.0"


def open_store(path, initial_tasks):
    conn = sqlite3.connect(path, timeout=5)
    try:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1))
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS app_meta (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                )
            """)
            initialized = conn.execute(
                "SELECT value FROM app_meta WHERE key = 'initialized'"
            ).fetchone()
            if initialized is None:
                conn.executemany(
                    "INSERT INTO tasks(title) VALUES (?)",
                    [(title,) for title in initial_tasks],
                )
                conn.execute(
                    "INSERT INTO app_meta(key, value) VALUES ('initialized', '1')"
                )
    except Exception:
        conn.close()
        raise
    return conn


def main():
    # Nếu Tcl/Tk chưa khởi tạo được, chưa có GUI để hiện hộp thoại.
    root = tk.Tk()
    root.withdraw()
    conn = None
    log_path = None
    try:
        state_dir = Path.home() / ".taskmanager-demo"
        state_dir.mkdir(parents=True, exist_ok=True)
        candidate = state_dir / "app.log"
        logging.basicConfig(
            filename=candidate,
            encoding="utf-8",
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
        )
        log_path = candidate
        logging.info("START version=%s", VERSION)

        # Kiểm tra tài nguyên bắt buộc trước khi mở/tạo DB.
        config = load_defaults()
        conn = open_store(state_dir / "tasks.sqlite3", config["initial_tasks"])
        root.title(f"{config['window_title']} {VERSION}")
        root.geometry("620x380")

        try:
            root.app_icon = tk.PhotoImage(file=str(ASSET_DIR / "logo.png"))
            root.iconphoto(True, root.app_icon)
        except (OSError, tk.TclError):
            logging.warning("Không tải được logo.png; tiếp tục không có logo")

        def callback_error(exc_type, exc, traceback):
            logging.error("GUI callback failed", exc_info=(exc_type, exc, traceback))
            messagebox.showerror(
                "Không hoàn thành thao tác",
                f"Chưa thể hoàn thành thao tác. Xem nhật ký: {log_path}",
                parent=root,
            )

        root.report_callback_exception = callback_error
        title_var = tk.StringVar()
        entry = ttk.Entry(root, textvariable=title_var)
        entry.pack(fill="x", padx=12, pady=8)
        tree = ttk.Treeview(
            root, columns=("title", "done"), show="headings", selectmode="browse"
        )
        tree.heading("title", text="Công việc")
        tree.heading("done", text="Hoàn thành")
        tree.column("title", width=420)
        tree.column("done", width=100)
        tree.pack(fill="both", expand=True, padx=12)

        def refresh():
            for item in tree.get_children():
                tree.delete(item)
            for task_id, title, done in conn.execute(
                "SELECT id, title, done FROM tasks ORDER BY id"
            ):
                tree.insert("", "end", iid=str(task_id), values=(title, "Có" if done else "Chưa"))

        def add_task():
            title = title_var.get().strip()
            if not 1 <= len(title) <= 200:
                messagebox.showwarning(
                    "Nội dung chưa hợp lệ", "Nhập từ 1 đến 200 ký tự.", parent=root
                )
                return
            with conn:
                conn.execute("INSERT INTO tasks(title) VALUES (?)", (title,))
            title_var.set("")
            refresh()

        def mark_done():
            selected = tree.selection()
            if not selected:
                messagebox.showinfo("Chọn công việc", "Hãy chọn một dòng.", parent=root)
                return
            with conn:
                conn.execute("UPDATE tasks SET done = 1 WHERE id = ?", (int(selected[0]),))
            refresh()

        buttons = ttk.Frame(root)
        buttons.pack(fill="x", padx=12, pady=8)
        ttk.Button(buttons, text="Thêm", command=add_task).pack(side="left")
        ttk.Button(buttons, text="Hoàn thành", command=mark_done).pack(side="left", padx=8)
        refresh()
        root.deiconify()
        entry.focus_set()
        root.mainloop()
        logging.info("STOP normal")
        return 0
    except Exception:
        # Hàng rào cuối ở entry point: không nuốt lỗi và không reset DB.
        if log_path is not None:
            logging.exception("Không khởi động được ứng dụng")
            detail = f"Xem nhật ký: {log_path}"
        else:
            detail = "Không chuẩn bị được vùng dữ liệu/nhật ký của tài khoản này."
        messagebox.showerror(
            "Không khởi động được",
            "Không thể mở TaskManagerDemo.\n" + detail,
            parent=root,
        )
        return 1
    finally:
        if conn is not None:
            conn.close()
        try:
            root.destroy()
        except tk.TclError:
            pass  # Cửa sổ có thể đã được đóng bằng nút X.
```

Tệp `desktop_entry.py`:

```python
from task_manager.app import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Những chi tiết ảnh hưởng trực tiếp đến bản đóng gói:

- `defaults.json` được đọc và kiểm tra trước khi tạo hoặc mở DB. Thiếu tài nguyên bắt buộc không được âm thầm thay bằng danh sách rỗng rồi tiếp tục.
- Cờ `initialized` nằm trong DB. Không dùng điều kiện “bảng tasks đang rỗng” để quyết định nạp dữ liệu mẫu, vì người dùng có thể chủ động làm rỗng danh sách.
- SQL dùng tham số `?`; không ghép tiêu đề người dùng vào câu lệnh. Khối `with conn` quản lý commit/rollback, còn `close()` vẫn phải gọi riêng. [Tài liệu sqlite3 của Python 3.12](https://docs.python.org/3.12/library/sqlite3.html)
- Giữ tham chiếu `root.app_icon` để đối tượng ảnh còn tồn tại khi GUI cần nó. PNG là định dạng ảnh được `PhotoImage` hỗ trợ trong các bản Tk tương ứng; môi trường thực hành phải xác minh Tcl/Tk thực tế. [Tkinter và ảnh](https://docs.python.org/3.12/library/tkinter.html#images)
- Lỗi callback được ghi nhận và báo cho người dùng, không chỉ lỗi trong quá trình khởi động. Không ghi nội dung công việc vào log chủ động.
- Không có cơ chế di chuyển schema trong ví dụ. Nếu thay cấu trúc DB ở phiên bản sau, phải thiết kế migration và kiểm thử nâng cấp trước khi phát hành.

Bản GUI không nên dùng `print()` làm kênh báo lỗi duy nhất. Ở chế độ không console trên Windows, các stream chuẩn có thể không sẵn có. Log tệp và thông báo GUI là hai kênh riêng; nếu chương trình hỏng trước khi Tk hoặc logging khởi tạo, phải chẩn đoán bằng bản build có console. [Các lưu ý của PyInstaller về chế độ không console](https://pyinstaller.org/en/v6.16.0/common-issues-and-pitfalls.html#sys-stdin-sys-stdout-and-sys-stderr-in-noconsole-windowed-applications-windows-only)

## 5. Cấu hình gói là một đầu vào có kiểm soát

### Vì sao dùng tệp spec?

Tệp spec lưu các quyết định build, đặc biệt là đường dẫn mã nguồn và danh sách dữ liệu. Nó là mã Python được PyInstaller thực thi: chỉ dùng spec đã được duyệt trong dự án của mình. Khi build từ spec, phần lớn lựa chọn đã nằm trong tệp; không giả định thêm `--windowed`, `--onedir` hoặc `--add-data` ngoài lệnh sẽ ghi đè cấu hình đó. [Cách dùng spec của PyInstaller 6.16.0](https://pyinstaller.org/en/v6.16.0/spec-files.html)

Tệp `taskmanager.spec` cho đúng đích Windows của ví dụ:

```python
from pathlib import Path

ROOT = Path(SPECPATH)

analysis = Analysis(
    [str(ROOT / "desktop_entry.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[
        (str(ROOT / "src/task_manager/assets/defaults.json"), "task_manager/assets"),
        (str(ROOT / "src/task_manager/assets/logo.png"), "task_manager/assets"),
    ],
    hiddenimports=[],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz,
    analysis.scripts,
    [],
    exclude_binaries=True,
    name="TaskManagerDemo",
    console=False,
    debug=False,
    strip=False,
    upx=False,
    contents_directory="_internal",
)
collection = COLLECT(
    exe,
    analysis.binaries,
    analysis.datas,
    strip=False,
    upx=False,
    name="TaskManagerDemo",
)
```

`Analysis`, `PYZ`, `EXE`, `COLLECT` và `SPECPATH` được cung cấp trong ngữ cảnh thực thi spec của PyInstaller, không phải những tên có thể đem chạy bằng `python taskmanager.spec` thông thường.

Đối chiếu hai nửa của hợp đồng:

```text
resources.py ở package task_manager
    -> tìm <thư mục module>/assets/defaults.json

spec: nguồn src/task_manager/assets/defaults.json
    -> đích task_manager/assets/defaults.json trong vùng nội dung gói
```

Cấu hình liệt kê từng tệp thay vì gom toàn bộ thư mục dự án. Như vậy, việc vô tình đặt một DB hay tệp bí mật cạnh mã nguồn không tự đưa nó vào `datas`. Tuy nhiên, vẫn phải kiểm tra toàn bộ đầu ra và import graph; chỉ liệt kê tệp dữ liệu không phải cơ chế chống rò rỉ hoàn chỉnh.

Trong cấu hình này, cả hai tệp phải tồn tại lúc build. “Logo tùy chọn” có nghĩa là ứng dụng chịu được lỗi tải logo lúc chạy; không có nghĩa PyInstaller bỏ qua một đường dẫn nguồn bị thiếu. Nếu chủ ý phát hành không logo, phải sửa cấu hình và hồ sơ tài nguyên cùng nhau.

### Không trộn hai cách biểu diễn cấu hình

Với PyInstaller 6.16.0, tùy chọn CLI tương đương cho một tài nguyên có dạng `--add-data "src/task_manager/assets/defaults.json:task_manager/assets"`; `--paths src` phục vụ tìm package Python, không thay thế `--add-data`. Bài dùng spec làm nguồn cấu hình chính, không cần chạy thêm một lệnh CLI khác để “bù” tài nguyên. [Các tùy chọn PyInstaller 6.16.0](https://pyinstaller.org/en/v6.16.0/usage.html)

## 6. Quy trình build để người học thực hiện sau

**Toàn bộ khối lệnh trong mục này là mẫu, chưa được thực thi.** Chỉ áp dụng trên máy build Windows được phép, trong thư mục dự án học tập do mình sở hữu. Không chạy cài đặt hay build trên máy sạch dùng để kiểm tra gói.

### 6.1. Lập môi trường build lần đầu

PowerShell, tại thư mục `task-manager-demo`:

```powershell
py -3.12 -m venv .venv-build
.\.venv-build\Scripts\python.exe -m pip install "pyinstaller==6.16.0"
.\.venv-build\Scripts\python.exe -m pip freeze > build-requirements.lock
.\.venv-build\Scripts\python.exe --version
.\.venv-build\Scripts\python.exe -m PyInstaller --version
.\.venv-build\Scripts\python.exe -m tkinter
```

Đóng cửa sổ kiểm tra Tkinter trước khi tiếp tục. `python -m tkinter` là cách kiểm tra Tkinter và xem phiên bản Tcl/Tk do tài liệu Python đề xuất; nó chỉ là kiểm tra máy build, không thay thế smoke test của gói. [Tài liệu Tkinter](https://docs.python.org/3.12/library/tkinter.html)

`pip freeze` ở môi trường build riêng ghi lại các phiên bản đã cài, kể cả phụ thuộc của công cụ đóng gói. Dù đặt tên tệp là `build-requirements.lock` trong ví dụ, đây là ảnh chụp danh sách cài đặt, không phải lockfile do bộ giải phụ thuộc tạo. Phải giữ nó cùng hồ sơ Python/OS. Đây là nền tảng dựng lại theo phiên bản, không phải bảo đảm hai lần build sẽ giống từng byte hoặc bảo đảm tính toàn vẹn của gói tải về. Nếu quy trình yêu cầu khóa bằng hash hay kho nội bộ, bổ sung ở cấp quy trình phụ thuộc. [Tài liệu pip freeze](https://pip.pypa.io/en/stable/cli/pip_freeze/)

Khi dựng lại trên một máy build tương đương, tạo venv mới và cài từ lock đã duyệt, thay vì giải quyết lại phiên bản mới nhất:

```powershell
py -3.12 -m venv .venv-rebuild
.\.venv-rebuild\Scripts\python.exe -m pip install -r build-requirements.lock
```

Ghi chính xác bản vá Python và bitness đã dùng; `py -3.12` một mình chưa ghim được bản vá. Những lần build khác OS/kiến trúc phải có hồ sơ và đầu ra riêng.

### 6.2. Kiểm tra nguồn rồi build từ spec

Mẫu chạy nguồn với cấu trúc `src` ở trên:

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
.\.venv-build\Scripts\python.exe .\desktop_entry.py
Remove-Item Env:PYTHONPATH
```

Đây là bước phát hiện lỗi mã hoặc tài nguyên trước khi freeze, không phải bằng chứng máy đích sẽ chạy được. Không dựa vào biến `PYTHONPATH` trên máy đích; spec đã có `pathex` cho lúc phân tích.

Mẫu build sau khi đóng ứng dụng nguồn:

```powershell
.\.venv-build\Scripts\python.exe -m PyInstaller --clean --distpath dist-win-x64 --workpath build-win-x64 .\taskmanager.spec
```

`--clean` dọn cache và tệp build tạm của PyInstaller, không biến máy build thành “máy sạch” và không thay cho việc quản lý đầu vào. `--distpath` và `--workpath` giữ đầu ra của đích này tách biệt. Nếu thư mục đích đã tồn tại, giải quyết xung đột trong vùng build riêng, không ghi đè một bản đang được nghiệm thu. [Ý nghĩa tùy chọn build](https://pyinstaller.org/en/v6.16.0/usage.html)

### 6.3. Kiểm tra đầu ra và đóng gói bản bàn giao

Cây đầu ra **kỳ vọng**, không phải danh sách tệp đã quan sát:

```text
dist-win-x64/
└── TaskManagerDemo/
    ├── TaskManagerDemo.exe
    └── _internal/
        ├── task_manager/
        │   └── assets/
        │       ├── defaults.json
        │       └── logo.png
        └── runtime Python, Tcl/Tk, thư viện và dữ liệu được thu thập
```

Danh sách runtime cụ thể tùy bản Python và các hook. Không tự rút gọn `_internal` vì cho rằng các DLL hoặc tệp Tcl là “không dùng tới”. Không chỉ gửi mỗi `TaskManagerDemo.exe`.

Trước khi tạo ZIP, kiểm tra:

- Hai tài nguyên có đúng đích; JSON đúng UTF-8 và đúng schema.
- Không có DB người dùng, log của máy build, thông tin bí mật hoặc tệp phát sinh không cần thiết.
- Cảnh báo trong thư mục work được đọc và phân loại. Không phải mọi cảnh báo module đều là lỗi, nhưng cảnh báo liên quan đường đi đang dùng phải được giải thích. [Chẩn đoán build và cảnh báo PyInstaller](https://pyinstaller.org/en/v6.16.0/when-things-go-wrong.html)
- Thông tin giấy phép cần phân phối cùng runtime/phụ thuộc được giữ theo yêu cầu tương ứng. Không xóa chúng để giảm kích thước.

Sau đó người học có thể nén **cả thư mục** và lấy hash bằng PowerShell:

```powershell
Compress-Archive -LiteralPath .\dist-win-x64\TaskManagerDemo -DestinationPath .\TaskManagerDemo-0.1.0-win-x64.zip
Get-FileHash -Algorithm SHA256 .\TaskManagerDemo-0.1.0-win-x64.zip
```

`Compress-Archive` có giới hạn về kích thước tệp và bỏ qua mục có thuộc tính hidden; vì vậy phải kiểm kê nội dung ZIP so với thư mục gói, không chỉ kiểm tra ZIP đã được tạo. Nếu đầu ra cần các mục đó hoặc vượt giới hạn công cụ, chọn cách lưu trữ phù hợp thay vì chấp nhận gói thiếu. [Tài liệu Compress-Archive](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.archive/compress-archive)

Ghi hash thật vào hồ sơ; không chép một chuỗi hash minh họa rồi gọi đó là bằng chứng. Hash giúp đối chiếu tính nguyên vẹn với một giá trị lấy từ nguồn tin cậy, không tự xác nhận danh tính tác giả. ZIP không phải bộ cài: nó không tự tạo shortcut, đăng ký gỡ cài đặt hoặc giải quyết ký số. [Tài liệu Get-FileHash](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash)

## 7. Thiết kế “máy sạch” đúng nghĩa

Máy sạch là môi trường chạy độc lập với máy build, không phải một virtualenv rỗng trên cùng máy phát triển. Một VM Windows 11 x64 mới, có giao diện desktop và tài khoản thường, là lựa chọn thực hành thuận tiện.

Trước smoke test:

1. Ghi ID snapshot hoặc cách dựng máy, phiên bản OS và kiến trúc. Máy có thể có các thành phần hệ thống tiêu chuẩn; “sạch” không có nghĩa xóa thư viện của OS.
2. Xác nhận không có Python, IDE, venv, mã nguồn, Tcl/Tk cài riêng cho dự án hoặc DB của lần chạy trước. Kiểm tra cả ứng dụng đã cài và thư mục, không chỉ một lệnh tìm `python` trên PATH. Trên Windows, alias tới Store có thể gây hiểu nhầm.
3. Không gắn thư mục dự án qua shared folder. Chỉ chuyển đúng ZIP cần nghiệm thu và hồ sơ hash, rồi ngắt nguồn mã nguồn khỏi VM.
4. Đối chiếu SHA-256 trước khi giải nén. Giữ một bản ZIP nguyên vẹn và bản gói chuẩn không sửa đổi để có thể khôi phục.
5. Giải nén đến thư mục có dấu cách và Unicode, ví dụ `C:\Users\Tester\Desktop\Bản thử nghiệm\TaskManagerDemo`.
6. Dùng tài khoản có home ghi được. Chỉ dùng dữ liệu giả. Với ứng dụng offline trong bài, có thể ngắt mạng sau khi chuẩn bị để xác minh đường đi chính không cần dịch vụ bên ngoài.
7. Giữ các cơ chế bảo vệ hệ điều hành. Nếu bị chặn bởi chính sách, chữ ký hoặc cảnh báo an toàn, ghi nhận và xử lý theo quy trình được phép; không coi việc tắt bảo vệ là một bước smoke test thông thường.

Một lần không cài Python riêng giúp kiểm tra gói đã mang theo runtime cần thiết. Nó không chứng minh chạy được trên mọi cấu hình Windows. Nếu sản phẩm cam kết thêm hệ điều hành, kiến trúc hoặc phiên bản OS, phải mở rộng ma trận kiểm tra và build tương ứng. Các yêu cầu nền tảng của công cụ cũng cần được kiểm tra theo phiên bản đang dùng. [Yêu cầu PyInstaller 6.16.0](https://pyinstaller.org/en/v6.16.0/requirements.html)

## 8. Giao thức smoke test có kết quả dự kiến

Smoke test là chuỗi ngắn phát hiện gói hỏng nghiêm trọng: không mở được, thiếu tài nguyên, không ghi được, không lưu bền hoặc phụ thuộc máy phát triển. Không biến nó thành một lần kiểm thử toàn diện cho mọi trường hợp nghiệp vụ.

**Điều kiện đầu:** tài khoản thử nghiệm mới chưa có `.taskmanager-demo`; có đúng gói và hash đã ghi; không chạy đồng thời bản nguồn hoặc bản ứng dụng khác.

| Mã | Thao tác người kiểm tra sẽ làm | Kết quả dự kiến để tự đối chiếu | Kết quả thực tế |
|---|---|---|---|
| S01 | Mở `.exe` bằng File Explorer sau khi giải nén toàn bộ ZIP | Cửa sổ `Công việc cá nhân 0.1.0` xuất hiện; không cần lệnh Python | CHƯA CHẠY |
| S02 | Quan sát lần đầu với `defaults.json` mẫu và tài khoản mới | Có 2 công việc mẫu, đều `Chưa`; chữ tiếng Việt đọc được | CHƯA CHẠY |
| S03 | Thêm `Mua sữa – thử đóng gói` | Có đúng 3 dòng; dòng mới giữ nguyên Unicode và ở trạng thái `Chưa` | CHƯA CHẠY |
| S04 | Chọn dòng mới, bấm `Hoàn thành` | Vẫn 3 dòng; dòng đó chuyển sang `Có` | CHƯA CHẠY |
| S05 | Thử thêm nội dung rỗng/chỉ dấu cách | Có cảnh báo; số dòng vẫn là 3 | CHƯA CHẠY |
| S06 | Đóng cửa sổ, kiểm tra tiến trình rồi mở lại cùng gói | Tiến trình cũ kết thúc; vẫn 3 dòng, trạng thái hoàn thành được giữ, không nạp lại 2 dòng mẫu | CHƯA CHẠY |
| S07 | Kiểm tra nơi lưu trong home của tài khoản thử nghiệm | DB và log ở `.taskmanager-demo`, không nằm trong thư mục gói | CHƯA CHẠY |
| S08 | Đóng app, mở qua shortcut có `Start in` là thư mục khác như `C:\Windows` | Vẫn nạp được tài nguyên; vẫn cùng DB của tài khoản đó; không cần ghi vào `Start in` | CHƯA CHẠY |
| S09 | Đóng app, chuyển toàn bộ thư mục gói sang vị trí mới rồi mở lại | Tài nguyên vẫn tải được; dữ liệu của cùng tài khoản vẫn còn | CHƯA CHẠY |
| S10 | Kiểm tra log sau khi đóng bình thường | Có START/STOP tương ứng, không có traceback bất ngờ trong đường đi chính | CHƯA CHẠY |

S02 chỉ kỳ vọng đúng 2 dòng khi dùng cấu hình mẫu và DB mới. Nếu dùng tài khoản đã chạy ứng dụng, trước tiên phải giải thích dữ liệu sẵn có; không xóa dữ liệu chỉ để ép số dòng khớp bài mẫu.

Có thể quy định mục tiêu cục bộ “cửa sổ xuất hiện trong 10 giây trên VM này” và đo bằng đồng hồ. Đó là ngưỡng do nhóm chọn, không phải cam kết thời gian khởi động của PyInstaller. Nếu không đo, đừng ghi thời gian ước lượng thành kết quả.

Đối với S07, cần quan sát trực tiếp thư mục và log bằng công cụ của hệ điều hành, không cần cài Python lên VM. Có thể ghi thời gian sửa DB hoặc hash trước/sau thao tác khi đã đóng app; việc nhìn thấy tệp tồn tại **không** thay cho S06 kiểm tra dữ liệu sau khởi động lại.

## 9. Thử lỗi tài nguyên mà không gây mất dữ liệu

Mục này chỉ thao tác trên **bản sao gói học tập do mình sở hữu**, không đụng gói người dùng đang sử dụng, không sửa bản ZIP chuẩn, không xóa hoặc thay thế DB thật. Đóng ứng dụng trước mỗi lần đổi tệp. Mỗi ca độc lập: khôi phục từ gói chuẩn hoặc quay lại snapshot thích hợp, không cộng dồn lỗi từ ca trước.

### Ca A: thiếu `defaults.json` bắt buộc

1. Tạo bản sao gói có nhãn `fault-missing-defaults` trong khu vực thực hành.
2. Dùng tài khoản thử nghiệm riêng. Đổi tên tạm `_internal\task_manager\assets\defaults.json` thành `defaults.json.bak` trong bản sao đó.
3. Mở bản sao và quan sát thông báo, log, tiến trình và vùng DB.
4. Khôi phục tệp từ bản chuẩn, không chế một JSON rỗng để vượt qua kiểm tra.

**Kết quả dự kiến, chưa quan sát:** GUI báo `Không khởi động được`; log có nguyên nhân `ResourceError` và lỗi gốc; chương trình kết thúc sau khi đóng thông báo. Nếu trước đó chưa có DB thì không tạo `tasks.sqlite3`. Nếu đã có DB, nội dung công việc giữ nguyên vì `load_defaults()` nằm trước `open_store()`; sau khi khôi phục tài nguyên, dữ liệu vẫn đọc được. Thư mục trạng thái và log có thể đã được tạo trước khi lỗi xuất hiện, đó không phải là việc khởi tạo DB.

Đây là phép phân biệt quan trọng: **thiếu tệp dữ liệu của gói** không đồng nghĩa **chưa có dữ liệu người dùng**. Không được lấy lý do lỗi tài nguyên để reset DB.

### Ca B: JSON có mặt nhưng hỏng hoặc sai schema

Trên bản sao độc lập khác, lần lượt thử một JSON sai cú pháp hoặc `schema_version` không được hỗ trợ, mỗi lần đều khôi phục dữ liệu chuẩn trước ca tiếp theo.

**Kết quả dự kiến:** dừng có thông báo và log trước khi mở DB, như ca A. Mã có kiểm tra UTF-8, kiểu object, schema, tiêu đề và danh sách; không chỉ kiểm tra sự tồn tại của tệp. Sửa ở nguồn đã duyệt, tạo gói mới và chạy lại giao thức, thay vì vá âm thầm một gói đã phát hành.

### Ca C: thiếu `logo.png` trang trí

Đổi tên logo trong một bản sao gói còn nguyên `defaults.json`.

**Kết quả dự kiến:** GUI vẫn mở và thêm/hoàn thành công việc được; log có cảnh báo về logo; không phát sinh lỗi khởi động bắt buộc. Đây là nhánh suy giảm có kiểm soát về tính năng, không phải kết luận bản phát hành chuẩn “đủ tài nguyên”. Nếu hợp đồng bàn giao yêu cầu logo thì gói chuẩn thiếu logo vẫn bị chặn ở bước kiểm kê.

### Ca D: không ghi được vùng dữ liệu

Dùng tài khoản/VM riêng với chính sách quyền đã được người quản trị môi trường thử nghiệm cho phép. Không thay ACL của home đang dùng và không dùng dữ liệu thật.

**Kết quả dự kiến:** nếu tạo thư mục hoặc log thất bại, hiện thông báo không chuẩn bị được vùng lưu; không hứa có một log chưa được tạo. Nếu log tạo được nhưng SQLite không mở được, thông báo trỏ đến log. Không yêu cầu quyền quản trị, không chuyển sang lưu DB trong gói, không giả vờ thêm thành công bằng cách chỉ cập nhật giao diện.

Nếu lỗi xảy ra trước khi Tcl/Tk hoặc bootloader tải xong, mã xử lý GUI chưa chạy và có thể không có hộp thoại do ứng dụng tạo. Khi đó ca kiểm tra là lỗi khởi động runtime, cần thu thập chẩn đoán tương ứng, không gán nhầm là lỗi JSON.

## Lỗi thường gặp và cách sửa

Chẩn đoán theo lớp, không thêm tùy chọn một cách may rủi. Mỗi dòng nối một biểu hiện với nguyên nhân hoặc hệ quả và một hướng sửa cụ thể.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Chạy nguồn được, gói báo thiếu `defaults.json` | Đích `datas` lệch đường dẫn helper nên GUI dừng trước khi mở DB | Đối chiếu `task_manager/assets`, sửa spec hoặc helper rồi build lại |
| Chỉ chạy khi mở từ thư mục dự án | Đường dẫn dựa trên CWD nên shortcut hoặc việc chuyển gói làm mất tài nguyên | Dùng mốc `__file__` như `resources.py`, không `os.chdir()`; lặp lại S08/S09 |
| Chép riêng `.exe` sang máy sạch thì lỗi runtime | Bàn giao thiếu phần gói onedir nên executable không có đủ runtime | Chuyển nguyên thư mục onedir; không tải DLL ngẫu nhiên để vá |
| Lỗi `_tkinter`, Tcl hoặc Tk | Python build hoặc hook chưa thu thập đủ runtime GUI nên Tk không khởi tạo | Xác minh Tkinter trên máy build, kiểm tra log/cảnh báo và đầu ra runtime; tạo lại gói khi đã xác định phần thiếu |
| Cửa sổ không lên, không có `app.log` | Lỗi trước logging/Tk hoặc quyền vùng lưu khiến kênh báo lỗi thông thường chưa sẵn có | Phân biệt bootloader/import/Tk với lỗi ứng dụng; dùng bản chẩn đoán có console ở đầu ra riêng |
| Sau mở lại mất công việc | DB nằm sai vị trí hoặc thiếu commit nên dữ liệu chưa được lưu bền đúng chỗ | Kiểm tra DB trong home, transaction và S06; không chỉ nhìn giao diện |
| Mỗi lần mở lại có thêm hai công việc mẫu | Seed mỗi lần startup hoặc dùng bảng rỗng làm dấu khởi tạo gây nhân bản dữ liệu | Dùng marker `initialized` trong bảng `app_meta`, không seed lại khi marker đã có |
| Có `ModuleNotFoundError` cho một plugin thực sự dùng | Import động không được phân tích nên module cần thiết vắng trong gói | Xác định module cụ thể rồi thêm hidden import/hook thích hợp; không dùng `datas` thay import |
| Chỉ lỗi trên OS/kiến trúc khác | Artifact không khớp hợp đồng nền tảng nên runtime không dùng được | Tạo và xác minh artifact riêng cho đích đó; không đổi đuôi tệp để giả đa nền tảng |

Tệp JSON/ảnh không phải module Python. Thêm tên chúng vào `hiddenimports` không giải quyết thiếu tài nguyên. Ngược lại, thêm một module Python vào `datas` không phải cách đúng để bảo đảm import động được phân tích.

Nếu bản `console=False` hỏng trước khi tạo log, trên **máy build** có thể tạo cấu hình chẩn đoán với `console=True` và đầu ra riêng, rồi quan sát traceback. Không chỉ mở terminal quanh cùng bản windowed rồi mặc định sẽ có đầy đủ stdout/stderr. Không giao nhầm bản chẩn đoán thay cho bản GUI đã duyệt. [Hướng dẫn chẩn đoán GUI của PyInstaller](https://pyinstaller.org/en/v6.16.0/when-things-go-wrong.html#figuring-out-why-your-gui-application-won-t-start)

Không tắt antivirus, sửa chính sách bảo mật hay cài bộ phát triển lên máy sạch để biến một lần thất bại thành “PASS”. Sau khi build lại, phải tính lại hash, bàn giao đúng gói mới và thực hiện lại các bước smoke cần thiết, không mặc định kết quả của gói cũ vẫn áp dụng.

## 10. Hồ sơ nghiệm thu và quyết định chặn phát hành

Một hồ sơ ngắn nhưng hữu ích có dạng sau. Đây là **mẫu trống**, không phải biên bản đã hoàn thành:

```text
Ứng dụng / phiên bản: TaskManagerDemo / 0.1.0
Revision mã nguồn: CHƯA GHI
Máy build / Windows build / kiến trúc: CHƯA GHI
Python đầy đủ / bitness / Tcl-Tk: CHƯA GHI
PyInstaller / lock phụ thuộc / cấu hình spec: CHƯA GHI
Tên ZIP / kích thước / SHA-256: CHƯA GHI
Máy sạch / snapshot / tài khoản thử nghiệm: CHƯA GHI
Thời điểm bắt đầu / người kiểm tra: CHƯA GHI
Python hoặc môi trường phát triển trên máy đích: CHƯA XÁC MINH
S01–S10: CHƯA CHẠY
Ca A–D / quan sát / bằng chứng: CHƯA CHẠY
Lỗi còn mở / giới hạn đã biết: CHƯA ĐÁNH GIÁ
Quyết định: CHƯA ĐỦ BẰNG CHỨNG ĐỂ NGHIỆM THU
```

Khi thực hiện, mỗi bước nên có quan sát cụ thể: tên cửa sổ, số dòng, trạng thái, vị trí dữ liệu, trích log liên quan, ảnh chụp nếu cần. Tách cột **dự kiến** và **thực tế**. Không ghi `PASS` cho một bước chưa chạy; nếu môi trường không cho kiểm tra thì ghi `BLOCKED` kèm lý do.

**Chấp nhận smoke của đúng artifact** khi đường đi chính S01–S10 đạt trên đích đã chốt, các ca lỗi xử lý theo hợp đồng và bằng chứng gắn được với hash. Với ca C, trạng thái suy giảm đúng khi chủ động bỏ logo không miễn bước kiểm tra logo có trong gói chuẩn.

**Chặn bản phát hành** khi có một trong các vấn đề: không khởi động; cần Python hoặc mã nguồn ngoài gói; thiếu tài nguyên bắt buộc; mất dữ liệu sau đóng/mở; ghi vào thư mục gói; rò rỉ dữ liệu riêng; lỗi không có cách nhận biết; hoặc chưa kiểm tra được môi trường đích theo cam kết.

Smoke test không chứng minh tính đúng đắn cho migration, nhiều phiên chạy đồng thời, dữ liệu lớn, khả năng truy cập, hiệu năng lâu dài, phục hồi DB hỏng hoặc cơ chế cập nhật. Những cam kết đó cần các bài kiểm thử riêng. Đóng cửa sổ bình thường rồi sao lưu dữ liệu thử nếu cần; không đưa DB/log của người kiểm tra vào ZIP phát hành tiếp theo.

## Sản phẩm mẫu: hồ sơ bàn giao đầu-cuối TaskManagerDemo

**Đầu vào cụ thể:** dùng nguyên `defaults.json` có hai công việc ở mục 3, mã nạp tài nguyên và GUI ở mục 3–4, spec ở mục 5; người học cung cấp PNG hợp lệ có quyền phân phối. Đích là Windows 11 x64, tài khoản thường chưa có DB. Bộ mã hoàn chỉnh này quản lý thêm/đánh dấu hoàn thành và lưu SQLite; không cần viết thêm dịch vụ web hay tải dữ liệu bên ngoài.

**Đường đi đầu-cuối dự kiến:** chốt revision và môi trường build → chuẩn bị đúng cây nguồn → tạo onedir theo spec → kiểm kê tài nguyên/runtime/giấy phép → nén nguyên thư mục và ghi hash thật → chuyển đúng ZIP sang VM sạch → đối chiếu hash → thực hiện S01–S10 và ca A–D trên các bản sao độc lập → điền hồ sơ ở mục 10 → quyết định chấp nhận hoặc chặn. Đây là kịch bản thiết kế, chưa phải nhật ký thực thi.

Sản phẩm bàn giao theo hợp đồng gồm `TaskManagerDemo-0.1.0-win-x64.zip` chứa cây gói ở mục 6.3 và hồ sơ nghiệm thu ở mục 10. SQLite/log chỉ được sinh trong home khi người kiểm tra chạy; chúng không thuộc ZIP. Bảng nghiệm thu mẫu dưới đây nối đầu vào với kết quả dự kiến, mọi quan sát thực tế vẫn là `CHƯA CHẠY`:

| Điều kiện đầu vào | Khi áp dụng giao thức | Đầu ra dự kiến / quyết định theo hợp đồng |
|---|---|---|
| Gói chuẩn đủ hai tài nguyên, tài khoản mới | S01–S05 | GUI có tiêu đề phiên bản; 2 dòng mẫu thành 3; dòng mới hoàn thành; nhập rỗng không thêm dòng |
| Vẫn tài khoản đó, đã thêm một dòng | S06–S10 | Mở lại vẫn 3 dòng, trạng thái được giữ; thay CWD/vị trí gói không đổi DB; log có START/STOP |
| Bản sao mất `defaults.json`, tài khoản có 12 công việc giả | Ca A | Dừng có thông báo; không mở/sửa DB; sau khôi phục đọc lại 12 công việc; bản chuẩn thiếu JSON phải bị chặn |
| Bản sao mất logo nhưng JSON hợp lệ | Ca C | Tính năng chính vẫn dùng được và có cảnh báo; bản chuẩn vẫn phải đủ logo theo hợp đồng |

Ba lựa chọn thiết kế quan trọng:

1. **`onedir` và `datas` liệt kê tệp:** dễ kiểm kê lỗi bàn giao và tránh gom tùy tiện dữ liệu cạnh mã nguồn; vẫn cần kiểm tra toàn bộ artifact để phát hiện rò rỉ.
2. **Mốc `__file__` kết hợp vùng ghi trong home:** tài nguyên đi theo package, DB đi theo tài khoản; việc đổi shortcut hoặc chuyển thư mục gói không được làm mất dữ liệu.
3. **Xác thực JSON trước khi mở DB, seed bằng marker:** lỗi gói không biến thành lý do reset dữ liệu; khởi động lại không tạo thêm hai dòng mẫu.

Ngoại lệ trong bảng không phải cách vá gói phát hành: chỉ đổi tên tài nguyên trên bản sao sở hữu và khôi phục từng ca. Nếu chưa có VM đúng đích hoặc chưa chạy giao thức, hồ sơ giữ `CHƯA ĐỦ BẰNG CHỨNG ĐỂ NGHIỆM THU`, không tự điền `PASS` từ các dự đoán trên.

## Bài thực hành

Bốn bài độc lập dưới đây chỉ yêu cầu sản phẩm thiết kế trên giấy hoặc văn bản. Không cài đặt, build, chạy GUI hay thực thi kiểm thử để làm bài.

1. **Cơ bản: phân loại bản bàn giao.** Đầu vào gồm `TaskManagerDemo.exe`, `_internal`, `defaults.json`, `logo.png`, `tasks.sqlite3` có dữ liệu thử, `app.log` và `.venv-build`. Lập bảng cho cả 7 mục: có thuộc gói bàn giao không, vị trí hợp lệ và có được ứng dụng ghi khi chạy không; lưu ý JSON/PNG nằm bên trong cây `_internal` đã chốt.
2. **Sai lệch đường dẫn tài nguyên.** Trong một spec giả định, JSON có đích `assets`, logo vẫn có đích `task_manager/assets`; helper giữ `Path(__file__).resolve().parent / "assets"`. Viết một dòng `datas` sửa cho JSON, đường dẫn helper kỳ vọng và kết quả khởi động dự kiến trước/sau sửa. Không sửa helper để phụ thuộc CWD.
3. **Thiết kế ngoại lệ không mất dữ liệu.** Tài khoản thử có 12 công việc giả. Hai bản sao gói độc lập lần lượt thiếu JSON và thiếu logo. Lập hai dòng ca kiểm tra gồm điều kiện đầu, thao tác dự kiến, GUI/log/DB kỳ vọng và cách khôi phục; không xóa DB hoặc cộng dồn hai lỗi.
4. **Tổng hợp quyết định nghiệm thu.** Hồ sơ giả định cho biết ZIP chưa được đối chiếu hash, chỉ S01 có quan sát mở cửa sổ, S02–S10 và ca A–D đều `CHƯA CHẠY`; máy thử vẫn gắn thư mục nguồn. Viết quyết định chấp nhận/chặn kèm ít nhất 4 thiếu sót cụ thể và thứ tự thu thập bằng chứng để có thể đánh giá lại, không khẳng định gói đã chạy tốt.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Executable và toàn bộ `_internal` thuộc gói, không được ứng dụng ghi. `defaults.json`/`logo.png` là hai tài nguyên chỉ đọc ở `_internal/task_manager/assets`, không phải hai bản sao đặt cạnh `.exe`. DB và log không vào ZIP; khi chạy nằm dưới `Path.home() / ".taskmanager-demo"` và được ghi. `.venv-build` không bàn giao vì chỉ phục vụ build. Tách như vậy để runtime đi đủ nhưng trạng thái thử và môi trường phát triển không bị chuyển sang máy đích.
2. Dòng đúng là `(str(ROOT / "src/task_manager/assets/defaults.json"), "task_manager/assets"),`. Helper kỳ vọng `<thư mục module task_manager>/assets/defaults.json`. Trước sửa, dự kiến báo lỗi tài nguyên và không mở DB; sau sửa và tạo lại đúng gói, JSON có thể được nạp nếu nội dung hợp lệ và các điều kiện khác đạt. Đây là dự đoán cấu hình, chưa phải kết quả build/smoke.
3. Ca thiếu JSON: đóng app, dùng bản sao riêng và tài khoản có 12 mục giả, đổi tên JSON; dự kiến báo lỗi khởi động, log nêu nguyên nhân, DB không bị mở/sửa. Khôi phục JSON từ bản chuẩn rồi xác minh lại dữ liệu khi thực hành sau này. Ca thiếu logo: dùng bản sao khác, JSON hợp lệ; dự kiến GUI hoạt động, có cảnh báo, 12 công việc vẫn được đọc bình thường. Khôi phục logo; không hứa DB không được mở ở ca này vì ứng dụng vẫn hoạt động. Tách ca để biết lỗi nào gây kết quả nào.
4. Chặn vì chưa gắn được bằng chứng với hash, môi trường còn nguồn, chưa kiểm tra lưu bền/CWD/vị trí dữ liệu và chưa đánh giá nhánh lỗi. Trước hết cố định artifact/hash, chuẩn bị VM độc lập và tài khoản thử phù hợp; sau đó dự kiến chạy S01–S10, ca A–D trên bản sao và điền quan sát vào hồ sơ. Chỉ đánh giá lại khi có bằng chứng; ảnh cửa sổ riêng lẻ không chứng minh gói độc lập hay lưu dữ liệu đúng.

</details>

## Câu hỏi tự kiểm tra

1. Giải thích tại sao `.exe` có mặt nhưng máy nhận vẫn có thể báo thiếu tài nguyên hoặc runtime.
2. Vì sao `--paths` và `hiddenimports` không thay thế được `datas` khi đóng gói JSON hoặc ảnh?
3. Tại sao kiểm tra marker `initialized` tốt hơn đếm dòng trong `tasks` để quyết định seed? Điều gì xảy ra nếu người dùng chủ động làm rỗng danh sách?
4. Vì sao venv rỗng ngay trên máy build chưa phải là “máy sạch” cho smoke test?
5. Khi hai bản ZIP có SHA-256 trùng nhau với giá trị lấy từ nguồn tin cậy, ta xác nhận điều gì và chưa xác nhận điều gì về tác giả hoặc tính đúng đắn của ứng dụng?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. `onedir` cần toàn bộ runtime và tài nguyên đi kèm; sự tồn tại của executable chưa nói đủ về nội dung gói hay độ phù hợp với nền tảng.
2. `--paths` bổ sung nơi tìm module Python khi phân tích, `hiddenimports` chỉ ra module Python không được nhận diện tự động, còn `datas` thu thập tệp dữ liệu và quy định đích tương đối. JSON/ảnh không phải module import nên cần cấu hình tài nguyên đúng, không chỉ thêm tên vào danh sách import.
3. Marker ghi nhận việc đã khởi tạo độc lập với số công việc hiện tại. Nếu danh sách bị làm rỗng có chủ đích, seed theo số dòng bằng không sẽ tạo lại dữ liệu mẫu trái ý người dùng; marker đã có giúp tránh điều đó. Mã ví dụ chưa có nút xóa, đây là trường hợp biên để đánh giá thiết kế lưu trữ.
4. Venv chỉ tách một phần môi trường Python, vẫn cùng OS, biến môi trường, thư viện hệ thống và đường dẫn nguồn của máy build. VM độc lập với hồ sơ rõ ràng giúp phát hiện phụ thuộc vô tình; nó vẫn chỉ chứng minh phạm vi đích đã kiểm tra, không phải mọi máy Windows.
5. Hash dùng để đối chiếu tính nguyên vẹn của đúng artifact với giá trị chuẩn đáng tin cậy. Nó không tự xác thực danh tính tác giả, không chứng minh không có lỗi và không thay thế smoke test; vì vậy hồ sơ còn cần nguồn phân phối, môi trường đích và quan sát hành vi cụ thể.

</details>

## Checklist trước khi xuất bản

Các ô chỉ được đánh dấu khi có bằng chứng tương ứng trong lần thực hành được phép; bài viết này chưa đánh dấu ô nào.

- [ ] Chốt OS/build/kiến trúc đích, revision nguồn, Python/Tcl-Tk, PyInstaller và danh sách phụ thuộc của bản build.
- [ ] Đối chiếu `datas` với helper: đủ JSON/PNG tại `task_manager/assets`; JSON đúng UTF-8 và schema đã hỗ trợ.
- [ ] Kiểm kê toàn bộ onedir và ZIP: runtime/giấy phép đi đủ, không chỉ có `.exe`; nội dung ZIP khớp thư mục gói.
- [ ] Xác nhận ZIP không chứa DB/log thử, `.venv-build`, khóa, `.env` hoặc dữ liệu cá nhân.
- [ ] Ghi SHA-256 thật cho đúng ZIP và đối chiếu trên máy nhận; không dùng hash của artifact cũ sau khi build lại.
- [ ] Ghi snapshot/OS/tài khoản máy sạch và xác minh không dựa Python/IDE/venv hay thư mục nguồn chia sẻ.
- [ ] Có quan sát S01–S05: tiêu đề/Unicode, số dòng và trạng thái đúng, đầu vào rỗng bị từ chối.
- [ ] Có quan sát S06–S10: lưu bền sau mở lại, dữ liệu trong home, đổi CWD/vị trí gói vẫn hoạt động, log phù hợp.
- [ ] Ghi kết quả ca A–D trên bản sao độc lập; lỗi JSON giữ DB, thiếu logo suy giảm đúng, lỗi quyền không được che bằng quyền quản trị.
- [ ] Hồ sơ phân biệt dự kiến/thực tế, gắn bằng chứng với hash, ghi lỗi còn mở; không nghiệm thu nếu đường đi chính hoặc môi trường đích chưa được kiểm tra.

## Tài liệu tham khảo

- [PyInstaller 6.16.0: cơ chế bundle, onedir và onefile](https://pyinstaller.org/en/v6.16.0/operating-mode.html): tra cách thu thập runtime và vì sao bản onedir phải được chuyển nguyên thư mục.
- [PyInstaller 6.16.0: đường dẫn tài nguyên lúc chạy](https://pyinstaller.org/en/v6.16.0/runtime-information.html): đối chiếu `__file__` và vị trí dữ liệu trong bundle, tránh phụ thuộc CWD.
- [PyInstaller 6.16.0: spec và dữ liệu đi kèm](https://pyinstaller.org/en/v6.16.0/spec-files.html): tra `datas`, `pathex` và các đối tượng cấu hình tạo gói.
- [PyInstaller 6.16.0: tùy chọn build](https://pyinstaller.org/en/v6.16.0/usage.html): kiểm tra cú pháp `--add-data`, `--clean`, `--distpath` và giới hạn khi build từ spec.
- [PyInstaller 6.16.0: lỗi thường gặp và chẩn đoán](https://pyinstaller.org/en/v6.16.0/when-things-go-wrong.html): tra cảnh báo phân tích import và cách chẩn đoán GUI không khởi động.
- [Python 3.12: Tkinter](https://docs.python.org/3.12/library/tkinter.html) và [SQLite](https://docs.python.org/3.12/library/sqlite3.html): tra runtime Tcl/Tk, vòng đời ảnh GUI, transaction và đóng kết nối dữ liệu cục bộ.

Các ví dụ cố định một phiên bản công cụ để học nhất quán. Khi nâng Python, PyInstaller hoặc GUI toolkit, đọc lại tài liệu đúng phiên bản, cập nhật hồ sơ build và kiểm tra lại artifact thay vì mặc định kết quả cũ vẫn áp dụng.
