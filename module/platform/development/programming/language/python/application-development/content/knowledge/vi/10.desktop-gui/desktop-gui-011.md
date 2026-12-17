# Thực hành phát hành ứng dụng Tkinter có nhập liệu, tác vụ có thể hủy và bộ kiểm thử hồi quy

> **Trọng tâm bài học:** Hoàn thiện TkLedger từ biểu mẫu nhập CSV đến bản phân phối có kiểm thử hồi quy, xử lý lỗi và hủy tác vụ mà không làm treo cửa sổ. **Nguyên tắc cốt lõi:** Chỉ luồng Tk thao tác widget; worker xử lý nghiệp vụ, kiểm tra cờ hủy và gửi kết quả qua hàng đợi, còn bản phát hành phải được nghiệm thu bằng chính artifact giao cho người dùng.

## Mục tiêu học tập

- Xác thực đường dẫn, thuế suất và hợp đồng CSV trước khi công bố kết quả tính bằng `Decimal`.
- Tách mã nghiệp vụ, giao thức worker và widget thành các phần kiểm thử được độc lập.
- Thiết kế hủy hợp tác bằng `Event`, phân biệt yêu cầu hủy với xác nhận dừng và xử lý đóng cửa sổ an toàn.
- Kiểm chứng thông điệp kết thúc, `run_id` và khả năng chạy lại bằng kiểm thử hồi quy không dựa vào `sleep()`.
- Tạo wheel hoặc bản đóng gói PyInstaller, rồi đối chiếu hành vi trên môi trường đích sạch với tiêu chí nghiệm thu.

Một ứng dụng desktop chưa sẵn sàng phát hành chỉ vì cửa sổ đã mở được. Nó cần xử lý dữ liệu sai mà không treo, cho người dùng biết tác vụ đang chạy, dừng công việc theo yêu cầu và giữ được hành vi đúng sau mỗi lần sửa mã. Bài thực hành này xây dựng **TkLedger**, công cụ đọc CSV chi phí, tính tổng trước thuế, tiền thuế và tổng thanh toán.

Ta chọn **Tkinter** để tập trung vào kiến trúc ứng dụng thay vì thư viện giao diện bên ngoài. Các nguyên tắc tách nghiệp vụ khỏi widget, truyền thông điệp từ worker về luồng giao diện và hủy hợp tác cũng áp dụng cho PySide6. Không trộn hai bộ công cụ trong cùng bài.

## 1. Đề bài và tiêu chí hoàn thành

Ứng dụng có ô đường dẫn CSV, nút chọn tệp, ô thuế suất, nút **Tính tổng**, nút **Hủy**, thanh báo đang làm việc và vùng kết quả. Sau khi nhập dữ liệu hợp lệ, người dùng vẫn phải kéo cửa sổ hoặc bấm Hủy được trong lúc đọc tệp.

Dữ liệu mẫu:

```csv
hang_muc,so_tien
Văn phòng phẩm,125000.50
Vận chuyển,20000.00
```

Quy ước nghiệp vụ của bài:

- Tệp dùng UTF-8, có hoặc không có BOM; dấu phân cách là dấu phẩy. Header chính xác là `hang_muc,so_tien`, đúng thứ tự, không thừa cột.
- Mỗi dòng dữ liệu có hạng mục không rỗng, tối đa 120 ký tự và số tiền không âm. Số tiền có tối đa 12 chữ số phần nguyên, tối đa hai chữ số thập phân; không dùng dấu phân nhóm, dấu phẩy thập phân hay ký hiệu tiền tệ.
- Thuế suất từ 0 đến 100, tối đa hai chữ số thập phân. Gõ `8.5`, không gõ `8,5` hoặc `8.5%`.
- Tính bằng `Decimal`. Cộng tiền trước, tính thuế trên tổng, làm tròn tiền thuế đến hai chữ số bằng `ROUND_HALF_UP`, sau đó cộng vào tổng trước thuế. Đây là quy tắc minh họa, không phải hướng dẫn thuế hoặc hóa đơn áp dụng cho mọi nơi.
- Bỏ qua dòng vật lý hoàn toàn trống theo hành vi của bộ đọc CSV. Tệp chỉ có header không phải là một báo cáo thành công. Tối đa 1.000.000 bản ghi dữ liệu.
- Chỉ hiển thị kết quả hoàn chỉnh. Hủy hoặc gặp lỗi thì không công bố tổng dở dang. Phiên bản này không ghi đè CSV, không xuất báo cáo và không gửi dữ liệu ra mạng.

Với dữ liệu mẫu và thuế suất `8`, kết quả là hai bản ghi, trước thuế `145000.50`, thuế `11600.04`, thanh toán `156600.54`.

Tiêu chí nghiệm thu:

| Tình huống | Hành vi cần đạt |
| --- | --- |
| Đường dẫn thiếu, tệp không tồn tại, thuế sai | Báo lỗi trước khi tạo worker; người dùng sửa được đầu vào |
| Tệp lớn đang xử lý | Cửa sổ vẫn phản hồi, không khởi chạy thêm tác vụ thứ hai |
| Bấm Hủy | Chuyển sang “đang yêu cầu hủy”, không khẳng định đã dừng ngay |
| Worker xác nhận hủy | Không hiện kết quả một phần, cho phép chạy lại |
| CSV sai, không đọc được tệp | Báo lỗi, không treo ở trạng thái đang chạy |
| Đóng cửa sổ khi đang xử lý | Yêu cầu hủy, đợi worker kết thúc rồi đóng |
| Bản đóng gói trên máy sạch | Mở được, chọn CSV ngoài thư mục cài đặt, tính và hủy được |

## 2. Cấu trúc dự án và môi trường

Dùng Python 3.11 trở lên có Tk. Từ thư mục gốc dự án, tạo các tệp theo cấu trúc sau. Các lệnh trong bài là những bước người học cần thực hiện, không phải kết quả kiểm thử đã được chạy sẵn.

```text
tk-ledger/
├── pyproject.toml
├── ledger_gui/
│   ├── __init__.py
│   ├── __main__.py
│   ├── domain.py
│   ├── jobs.py
│   └── app.py
├── tests/
│   ├── test_domain.py
│   └── test_jobs.py
└── examples/
    └── sample.csv
```

Tạo môi trường ảo:

```bash
python -m venv .venv
```

Kích hoạt trên Windows PowerShell bằng `.venv\Scripts\Activate.ps1`; trên macOS/Linux bằng `source .venv/bin/activate`. Sau đó:

```bash
python -m tkinter
```

Lệnh này phải mở được cửa sổ kiểm tra Tk. Nếu Python không có `_tkinter`, cài bản Python hoặc gói Tk phù hợp với hệ điều hành và bản phân phối đang dùng. `pip install tkinter` không phải cách bổ sung thành phần Tk của Python.

Tạo `examples/sample.csv` bằng nội dung mẫu ở trên. `ledger_gui/__init__.py` chứa:

```python
__version__ = "0.1.0"
```

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "tk-ledger-demo"
version = "0.1.0"
description = "Desktop CSV summary with cooperative cancellation"
requires-python = ">=3.11"
dependencies = []

[project.gui-scripts]
tk-ledger = "ledger_gui.app:main"

[tool.setuptools.packages.find]
where = ["."]
include = ["ledger_gui*"]
```

Không khai báo Tkinter như một gói PyPI. Việc có Tk trong môi trường chạy hoặc đưa được Tcl/Tk vào bản đóng gói phải được kiểm tra riêng.

## 3. Nghiệp vụ thuần Python

`domain.py` không biết đến cửa sổ, hộp thoại hay hàng đợi. Nó nhận đầu vào đã xác thực, một cờ hủy và hàm nhận tiến độ. Nhờ đó có thể kiểm thử nghiệp vụ trên máy không có màn hình.

Tạo `ledger_gui/domain.py`:

```python
from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP, localcontext
from pathlib import Path
from threading import Event
from typing import Callable


class InputError(ValueError):
    """Dữ liệu đầu vào không đáp ứng hợp đồng của ứng dụng."""


class Cancelled(Exception):
    """Tác vụ đã dừng tại một điểm kiểm tra hủy."""


@dataclass(frozen=True)
class Request:
    path: Path
    vat: Decimal


@dataclass(frozen=True)
class Summary:
    rows: int
    subtotal: Decimal
    tax: Decimal
    total: Decimal


VAT_PATTERN = re.compile(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,2})?")
AMOUNT_PATTERN = re.compile(r"(?:0|[1-9][0-9]{0,11})(?:\.[0-9]{1,2})?")
MAX_ROWS = 1_000_000


def make_request(path_text: str, vat_text: str) -> Request:
    path_text = path_text.strip()
    if not path_text:
        raise InputError("Hãy chọn tệp CSV.")
    path = Path(path_text).expanduser()
    try:
        exists = path.is_file()
    except (OSError, ValueError) as exc:
        raise InputError("Đường dẫn không hợp lệ hoặc không truy cập được.") from exc
    if not exists:
        raise InputError("Đường dẫn phải trỏ tới một tệp đang tồn tại.")

    text = vat_text.strip()
    if not VAT_PATTERN.fullmatch(text):
        raise InputError("Thuế suất dùng dấu chấm và tối đa hai số thập phân.")
    vat = Decimal(text)
    if vat > 100:
        raise InputError("Thuế suất phải nằm trong khoảng 0 đến 100.")
    return Request(path=path, vat=vat)


def check_cancel(cancel: Event) -> None:
    if cancel.is_set():
        raise Cancelled()


def analyze_csv(
    request: Request,
    cancel: Event,
    progress: Callable[[int], None],
) -> Summary:
    check_cancel(cancel)
    # Giới hạn số dòng và độ dài số tiền giữ kết quả trong độ chính xác này.
    # localcontext không thay đổi cấu hình Decimal của những phần khác.
    with localcontext() as ctx:
        ctx.prec = 28
        subtotal = Decimal("0.00")
        rows = 0
        with request.path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream, strict=True)
            if reader.fieldnames != ["hang_muc", "so_tien"]:
                raise InputError("Header phải chính xác là hang_muc,so_tien.")

            for record in reader:
                check_cancel(cancel)
                line = reader.line_num
                if None in record or any(value is None for value in record.values()):
                    raise InputError(f"Dòng {line}: thiếu hoặc thừa cột.")
                category = record["hang_muc"].strip()
                amount_text = record["so_tien"].strip()
                if not category or len(category) > 120:
                    raise InputError(f"Dòng {line}: hạng mục cần có 1–120 ký tự.")
                if not AMOUNT_PATTERN.fullmatch(amount_text):
                    raise InputError(f"Dòng {line}: số tiền không đúng định dạng.")
                rows += 1
                if rows > MAX_ROWS:
                    raise InputError(f"Tệp vượt quá giới hạn {MAX_ROWS} bản ghi.")
                subtotal += Decimal(amount_text)
                if rows % 1000 == 0:
                    progress(rows)

        check_cancel(cancel)
        if rows == 0:
            raise InputError("Tệp chưa có bản ghi dữ liệu.")
        tax = (subtotal * request.vat / Decimal("100")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
        result = Summary(rows, subtotal, tax, subtotal + tax)
        check_cancel(cancel)
        return result
```

Biểu thức chính quy cố ý không nhận `NaN`, `Infinity`, số âm, ký pháp mũ hoặc số có dấu phân nhóm. Đây là hợp đồng của biểu mẫu, không phải giới hạn chung của `Decimal`.

`Path.is_file()` chỉ kiểm tra ở thời điểm nhập liệu. Tệp vẫn có thể bị xóa, đổi quyền hoặc thay nội dung trước lúc worker đọc; vì vậy cần xử lý lỗi I/O ở tầng chạy tác vụ. Người dùng cũng không nên chỉnh sửa chính CSV đang được đọc. Nếu sản phẩm cần dữ liệu chụp tại một thời điểm, phải bổ sung cơ chế tạo bản sao đầu vào có kiểm soát.

`reader.line_num` là số dòng vật lý đã đọc, không luôn bằng số bản ghi CSV: một trường có dấu ngoặc kép có thể trải qua nhiều dòng.

## 4. Giao thức giữa worker và giao diện

Một callback của Tkinter phải kết thúc nhanh để vòng lặp sự kiện tiếp tục xử lý chuột, bàn phím và vẽ lại màn hình. Không đặt vòng đọc CSV trong callback của nút bấm; cũng không gọi `join()` chờ một worker còn chạy ngay trong callback.

Luồng xử lý:

```mermaid
flowchart TD
    A["Luồng Tk: đọc biểu mẫu"] --> B["Xác thực và tạo Request"]
    B --> C["Tạo Event mới và khởi chạy worker"]
    C --> D["Worker: đọc CSV và kiểm tra cờ hủy"]
    C --> E["Người dùng bấm Hủy khi đang chạy"]
    E --> F["Luồng Tk: Event.set và chờ xác nhận"]
    F --> D
    D --> G["Queue: Progress theo từng 1.000 bản ghi"]
    G --> H["Luồng Tk: after thăm dò Queue"]
    D --> I["Queue: Finished, Failed hoặc Canceled"]
    I --> H
    I --> J["Worker trả về và kết thúc luồng"]
    H --> K["Chỉ cập nhật widget với run_id hiện tại"]
    K --> L["Khi worker đã dừng: đọc Queue lần cuối và trở về IDLE"]
    J --> L
```

Chỉ luồng Tk được đọc hoặc sửa widget, kể cả `StringVar`. Worker chỉ làm nghiệp vụ và đưa thông điệp vào `Queue`. Giao diện dùng `after()` để thăm dò hàng đợi. Mỗi thông điệp có mã lượt chạy để kết quả cũ không làm thay đổi lượt mới.

Tạo `ledger_gui/jobs.py`:

```python
from __future__ import annotations

import csv
import logging
from dataclasses import dataclass
from queue import Queue
from threading import Event

from .domain import Cancelled, InputError, Request, Summary, analyze_csv


@dataclass(frozen=True)
class Progress:
    rows: int


@dataclass(frozen=True)
class Finished:
    summary: Summary


@dataclass(frozen=True)
class Canceled:
    pass


@dataclass(frozen=True)
class Failed:
    message: str


Payload = Progress | Finished | Canceled | Failed


@dataclass(frozen=True)
class Message:
    run_id: int
    payload: Payload


def run_job(
    run_id: int,
    request: Request,
    cancel: Event,
    out: Queue[Message],
) -> None:
    def report(rows: int) -> None:
        out.put(Message(run_id, Progress(rows)))

    terminal: Finished | Canceled | Failed
    try:
        summary = analyze_csv(request, cancel, report)
        terminal = Finished(summary)
    except Cancelled:
        terminal = Canceled()
    except (InputError, OSError, UnicodeError, csv.Error) as exc:
        terminal = Failed(str(exc))
    except Exception:
        logging.getLogger(__name__).exception("Unexpected worker failure")
        terminal = Failed("Lỗi nội bộ. Hãy xem nhật ký ứng dụng.")
    out.put(Message(run_id, terminal))
```

Mỗi nhánh chạy bình thường phát đúng một thông điệp kết thúc: `Finished`, `Canceled` hoặc `Failed`. Cờ hủy không phải thông điệp kết thúc. Không viết `except Exception: pass`, vì giao diện sẽ không biết vì sao tác vụ không bao giờ hoàn tất.

Tiến độ chỉ gửi mỗi 1.000 bản ghi. Đây là số đã xử lý, **không phải phần trăm** vì chưa biết tổng số bản ghi. Giới hạn một triệu bản ghi cũng giới hạn số thông điệp tiến độ; không cần nạp toàn bộ tệp để đếm trước.

## 5. Giao diện và vòng đời tác vụ

Ta dùng ba trạng thái `IDLE`, `RUNNING`, `CANCELLING` và một cờ đóng cửa sổ. Trạng thái chỉ trở lại `IDLE` sau khi worker thực sự đã kết thúc, không phải ngay khi nhận yêu cầu hủy.

```text
IDLE -- Tính tổng hợp lệ --> RUNNING -- Hủy --> CANCELLING
  ^                            |                   |
  |                            +-- worker dừng ----+
  +--------- hoàn tất / lỗi / hủy được xác nhận ---+
```

Tạo `ledger_gui/app.py`:

```python
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .domain import InputError, make_request
from .jobs import Canceled, Failed, Finished, Message, Progress, run_job


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("TkLedger 0.1.0")
        self.geometry("780x360")
        self.minsize(640, 340)
        self.protocol("WM_DELETE_WINDOW", self._close)

        self._phase = "IDLE"
        self._closing = False
        self._run_id = 0
        self._thread: Thread | None = None
        self._cancel: Event | None = None
        self._terminal: Finished | Canceled | Failed | None = None
        self._queue: Queue[Message] = Queue()

        self.path_text = tk.StringVar()
        self.vat_text = tk.StringVar(value="8")
        self.status_text = tk.StringVar(value="Chọn CSV và nhập thuế suất.")
        self.result_text = tk.StringVar()

        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)

        ttk.Label(body, text="Tệp CSV:").grid(row=0, column=0, sticky="w")
        self.path_entry = ttk.Entry(body, textvariable=self.path_text)
        self.path_entry.grid(row=0, column=1, sticky="ew", padx=8)
        self.browse_button = ttk.Button(body, text="Chọn tệp…", command=self._browse)
        self.browse_button.grid(row=0, column=2)
        ttk.Label(body, text="Thuế suất (%):").grid(row=1, column=0, sticky="w", pady=12)
        self.vat_entry = ttk.Entry(body, textvariable=self.vat_text, width=12)
        self.vat_entry.grid(row=1, column=1, sticky="w", padx=8)

        actions = ttk.Frame(body)
        actions.grid(row=2, column=0, columnspan=3, sticky="w")
        self.start_button = ttk.Button(actions, text="Tính tổng", command=self._start)
        self.start_button.pack(side="left")
        self.cancel_button = ttk.Button(
            actions, text="Hủy", command=self._request_cancel, state="disabled"
        )
        self.cancel_button.pack(side="left", padx=8)
        self.bar = ttk.Progressbar(body, mode="indeterminate")
        self.bar.grid(row=3, column=0, columnspan=3, sticky="ew", pady=12)
        ttk.Label(body, textvariable=self.status_text, wraplength=600).grid(
            row=4, column=0, columnspan=3, sticky="w"
        )
        ttk.Label(body, textvariable=self.result_text, justify="left").grid(
            row=5, column=0, columnspan=3, sticky="w", pady=12
        )
        self.after(50, self._poll)

    def _browse(self) -> None:
        if self._phase != "IDLE" or self._closing:
            return
        path = filedialog.askopenfilename(
            parent=self,
            title="Chọn CSV chi phí",
            filetypes=[("CSV", "*.csv"), ("Mọi tệp", "*.*")],
        )
        if path:
            self.path_text.set(path)

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for widget in (
            self.path_entry, self.vat_entry, self.browse_button, self.start_button
        ):
            widget.configure(state=state)
        self.cancel_button.configure(state="normal" if busy else "disabled")
        if busy:
            self.bar.start(15)
        else:
            self.bar.stop()

    def _start(self) -> None:
        if self._phase != "IDLE" or self._closing:
            return
        try:
            request = make_request(self.path_text.get(), self.vat_text.get())
        except InputError as exc:
            messagebox.showerror("Đầu vào chưa hợp lệ", str(exc), parent=self)
            return

        self._run_id += 1
        self._cancel = Event()  # Một Event mới cho mỗi lượt; không tái dùng cờ đã set.
        self._terminal = None
        self._phase = "RUNNING"
        self.result_text.set("")
        self.status_text.set("Đang đọc CSV…")
        self._set_busy(True)
        thread = Thread(
            target=run_job,
            args=(self._run_id, request, self._cancel, self._queue),
            daemon=False,
        )
        self._thread = thread
        try:
            thread.start()
        except RuntimeError as exc:
            self._thread = None
            self._cancel = None
            self._phase = "IDLE"
            self._set_busy(False)
            self.status_text.set(f"Không khởi chạy được tác vụ: {exc}")

    def _request_cancel(self) -> None:
        if self._thread is None or self._cancel is None:
            return
        self._cancel.set()
        self._phase = "CANCELLING"
        self.cancel_button.configure(state="disabled")
        self.status_text.set("Đang yêu cầu hủy; chờ tác vụ dừng…")

    def _drain(self) -> None:
        while True:
            try:
                message = self._queue.get_nowait()
            except Empty:
                return
            if message.run_id != self._run_id:
                continue
            payload = message.payload
            if isinstance(payload, Progress):
                if self._phase == "RUNNING" and not self._closing:
                    self.status_text.set(f"Đã đọc {payload.rows:,} bản ghi…")
            else:
                self._terminal = payload

    def _finish(self) -> None:
        terminal = self._terminal
        self._terminal = None
        self._cancel = None
        self._phase = "IDLE"
        self._set_busy(False)
        if isinstance(terminal, Finished):
            summary = terminal.summary
            self.status_text.set("Đã hoàn tất.")
            self.result_text.set(
                f"Số bản ghi: {summary.rows:,}\n"
                f"Trước thuế: {summary.subtotal:,.2f}\n"
                f"Thuế: {summary.tax:,.2f}\n"
                f"Thanh toán: {summary.total:,.2f}"
            )
        elif isinstance(terminal, Canceled):
            self.status_text.set("Đã hủy. Không có kết quả được công bố.")
        elif isinstance(terminal, Failed):
            self.status_text.set("Tác vụ thất bại.")
            messagebox.showerror("Không xử lý được CSV", terminal.message, parent=self)
        else:
            self.status_text.set("Worker kết thúc mà không có kết quả hợp lệ.")

    def _poll(self) -> None:
        self._drain()
        thread = self._thread
        if thread is not None and not thread.is_alive():
            thread.join()  # Chỉ join khi đã biết thread không còn chạy.
            self._thread = None
            # Worker có thể vừa put thông điệp sau lần drain đầu, trước is_alive().
            self._drain()
            if not self._closing:
                self._finish()
        if self._closing and self._thread is None:
            self.destroy()
            return
        self.after(50, self._poll)

    def _close(self) -> None:
        if self._closing:
            return
        if self._thread is None:
            self.destroy()
            return
        self._closing = True
        self._request_cancel()
        self.status_text.set("Đang dừng tác vụ để đóng cửa sổ…")


def main() -> None:
    # Dữ liệu ghi được thuộc thư mục người dùng, không thuộc thư mục bundle.
    log_dir = Path.home() / ".tk-ledger"
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            log_dir / "app.log",
            maxBytes=500_000,
            backupCount=2,
            encoding="utf-8",
        )
    except OSError as exc:
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Không tạo được nhật ký", str(exc), parent=root)
        root.destroy()
        return
    logging.basicConfig(level=logging.INFO, handlers=[handler])
    App().mainloop()
```

Tạo `ledger_gui/__main__.py`:

```python
from ledger_gui.app import main

if __name__ == "__main__":
    main()
```

Dùng import tuyệt đối ở entry point để cùng tệp này có thể làm đầu vào cho công cụ đóng gói. Chạy từ thư mục gốc:

```bash
python -m ledger_gui
```

### Những chi tiết vòng đời không nên bỏ qua

**Nhận kết quả không đồng nghĩa luồng đã thoát.** Worker đưa thông điệp kết thúc vào hàng đợi rồi mới trả về. Giao diện giữ nút khởi chạy bị khóa đến khi `is_alive()` là `False`. Lần đọc hàng đợi thứ hai sau `join()` tránh bỏ sót thông điệp vừa được gửi giữa lần đọc đầu và bước kiểm tra luồng.

**Hủy là hợp tác.** Không có lệnh an toàn để giết tùy ý một `threading.Thread`. Cờ được kiểm tra trước khi đọc, giữa các bản ghi và trước khi trả kết quả. Nếu yêu cầu hủy đến sau lần kiểm tra cuối, tác vụ có thể đã hoàn tất và giao diện vẫn nhận kết quả thành công. Không đổi mọi kết quả thành “đã hủy” chỉ vì nút Hủy vừa được bấm.

**Đóng cửa sổ cũng là một nhánh hủy.** Không dùng daemon thread để bỏ mặc công việc khi tiến trình thoát. Khi đang đóng, giao diện không mở hộp thoại kết quả mới, nhưng vẫn chạy vòng thăm dò cho đến lúc worker kết thúc.

**Không hứa thời gian hủy tuyệt đối.** Một lần mở hoặc đọc tệp có thể đang bị hệ điều hành chặn, đặc biệt trên ổ mạng. Ví dụ này dành cho tệp cục bộ và tác vụ có nhiều điểm kiểm tra ngắn. Với yêu cầu dừng cưỡng bức hoặc công việc CPU nặng, cần thiết kế tiến trình riêng, giao thức kết thúc và khôi phục tài nguyên, không chỉ thay loại thread.

Thanh tiến độ ở đây là vô định. Các con số hiển thị dùng dấu phẩy phân nhóm và dấu chấm thập phân; định dạng hiển thị không làm thay đổi định dạng CSV đầu vào.

## 6. Bộ kiểm thử hồi quy có thể chạy không cần màn hình

Hồi quy là lỗi quay trở lại sau một thay đổi. Bộ kiểm thử nên khóa các hợp đồng quan trọng: cách tính tiền, cách từ chối dữ liệu sai, không phát kết quả thành công khi đã xác nhận hủy và luôn có thông điệp kết thúc khi lỗi xảy ra.

Không dùng `sleep()` để hy vọng một lỗi tranh chấp xuất hiện đúng lúc. Dùng `Event` để sắp xếp các mốc trong kiểm thử đa luồng và đặt thời hạn chờ để kiểm thử không treo vô hạn.

Tạo `tests/test_domain.py`:

```python
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from threading import Event

from ledger_gui.domain import Cancelled, InputError, analyze_csv, make_request


class DomainTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "chi phí.csv"

    def write_csv(self, content):
        self.path.write_text(content, encoding="utf-8-sig")
        return self.path

    def test_sample_totals_and_bom(self):
        self.write_csv(
            "hang_muc,so_tien\n"
            "Văn phòng phẩm,125000.50\nVận chuyển,20000.00\n"
        )
        result = analyze_csv(
            make_request(str(self.path), " 8 "), Event(), lambda rows: None
        )
        self.assertEqual(result.rows, 2)
        self.assertEqual(result.subtotal, Decimal("145000.50"))
        self.assertEqual(result.tax, Decimal("11600.04"))
        self.assertEqual(result.total, Decimal("156600.54"))

    def test_round_tax_once_with_half_up(self):
        self.write_csv("hang_muc,so_tien\nA,1.00\n")
        result = analyze_csv(
            make_request(str(self.path), "8.5"), Event(), lambda rows: None
        )
        self.assertEqual(result.tax, Decimal("0.09"))
        self.assertEqual(result.total, Decimal("1.09"))

    def test_aggregate_before_rounding(self):
        self.write_csv("hang_muc,so_tien\nA,0.05\nB,0.05\n")
        result = analyze_csv(
            make_request(str(self.path), "10"), Event(), lambda rows: None
        )
        # Làm tròn từng dòng sẽ cho 0.02, khác hợp đồng của bài.
        self.assertEqual(result.tax, Decimal("0.01"))

    def test_invalid_vat(self):
        self.write_csv("hang_muc,so_tien\nA,1\n")
        for value in ("", "-1", "100.01", "NaN", "1e1", "8,5", "8.000"):
            with self.subTest(value=value), self.assertRaises(InputError):
                make_request(str(self.path), value)

    def test_missing_file(self):
        with self.assertRaises(InputError):
            make_request(str(self.path), "8")

    def test_invalid_csv_contract(self):
        cases = (
            "name,amount\nA,1\n",
            "hang_muc,so_tien\n",
            "hang_muc,so_tien\nA\n",
            "hang_muc,so_tien\nA,1,extra\n",
            "hang_muc,so_tien\n ,1\n",
            "hang_muc,so_tien\nA,-1\n",
            "hang_muc,so_tien\nA,NaN\n",
            "hang_muc,so_tien\nA,1e3\n",
            "hang_muc,so_tien\nA,1.001\n",
        )
        for content in cases:
            with self.subTest(content=content):
                self.write_csv(content)
                request = make_request(str(self.path), "8")
                with self.assertRaises(InputError):
                    analyze_csv(request, Event(), lambda rows: None)

    def test_cancel_before_reading(self):
        self.write_csv("hang_muc,so_tien\nA,1\n")
        request = make_request(str(self.path), "8")
        cancel = Event()
        cancel.set()
        with self.assertRaises(Cancelled):
            analyze_csv(request, cancel, lambda rows: None)

    def test_cancel_during_processing(self):
        self.write_csv("hang_muc,so_tien\n" + "A,1.00\n" * 1001)
        request = make_request(str(self.path), "8")
        cancel = Event()
        seen = []

        def progress(rows):
            seen.append(rows)
            cancel.set()

        with self.assertRaises(Cancelled):
            analyze_csv(request, cancel, progress)
        self.assertEqual(seen, [1000])

    def test_cancel_at_end_does_not_publish_summary(self):
        self.write_csv("hang_muc,so_tien\n" + "A,1.00\n" * 1000)
        request = make_request(str(self.path), "8")
        cancel = Event()
        with self.assertRaises(Cancelled):
            analyze_csv(request, cancel, lambda rows: cancel.set())


if __name__ == "__main__":
    unittest.main()
```

Tạo `tests/test_jobs.py`:

```python
import tempfile
import unittest
from pathlib import Path
from queue import Queue
from threading import Event, Thread
from unittest.mock import patch

from ledger_gui.domain import Cancelled, InputError, make_request
from ledger_gui.jobs import Canceled, Failed, Finished, Progress, run_job


class JobTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        path = Path(self.temp.name) / "sample.csv"
        path.write_text("hang_muc,so_tien\nA,1.00\n", encoding="utf-8")
        self.request = make_request(str(path), "8")

    def test_success_keeps_run_id(self):
        out = Queue()
        run_job(21, self.request, Event(), out)
        message = out.get_nowait()
        self.assertEqual(message.run_id, 21)
        self.assertIsInstance(message.payload, Finished)
        self.assertTrue(out.empty())  # Producer đã kết thúc; không dùng empty để đồng bộ.

    def test_input_error_becomes_failed(self):
        out = Queue()
        with patch("ledger_gui.jobs.analyze_csv", side_effect=InputError("CSV sai")):
            run_job(22, self.request, Event(), out)
        self.assertEqual(out.get_nowait().payload, Failed("CSV sai"))
        self.assertTrue(out.empty())

    def test_unexpected_error_also_has_terminal_message(self):
        out = Queue()
        with patch("ledger_gui.jobs.analyze_csv", side_effect=RuntimeError("boom")):
            with self.assertLogs("ledger_gui.jobs", level="ERROR"):
                run_job(23, self.request, Event(), out)
        self.assertIsInstance(out.get_nowait().payload, Failed)
        self.assertTrue(out.empty())

    def test_cancel_worker_without_sleep(self):
        out = Queue()
        started = Event()
        cancel = Event()

        def controlled_analysis(request, flag, report):
            report(1000)
            started.set()
            if not flag.wait(timeout=2):
                raise RuntimeError("Kiểm thử không gửi yêu cầu hủy đúng hạn")
            raise Cancelled()

        with patch("ledger_gui.jobs.analyze_csv", side_effect=controlled_analysis):
            worker = Thread(
                target=run_job,
                args=(24, self.request, cancel, out),
                daemon=False,
            )
            worker.start()
            try:
                self.assertTrue(started.wait(timeout=2), "Worker chưa tới điểm chờ")
                cancel.set()
                worker.join(timeout=2)
                self.assertFalse(worker.is_alive(), "Worker không dừng sau yêu cầu hủy")
            finally:
                cancel.set()
                worker.join(timeout=2)

        messages = [out.get_nowait(), out.get_nowait()]
        self.assertTrue(all(message.run_id == 24 for message in messages))
        self.assertIsInstance(messages[0].payload, Progress)
        self.assertIsInstance(messages[1].payload, Canceled)
        self.assertTrue(out.empty())


if __name__ == "__main__":
    unittest.main()
```

Chạy tại thư mục gốc:

```bash
python -m unittest discover -s tests -v
```

Bộ mẫu có 13 phương thức kiểm thử, trong đó một số phương thức chạy nhiều trường hợp con. Cần đạt tất cả trước khi tạo bản phát hành. Kiểm thử worker đa luồng dùng một hàm nghiệp vụ thay thế để dừng ở mốc xác định; kiểm thử nghiệp vụ hủy giữa tệp vẫn chạy bộ đọc CSV thật. Hai lớp kiểm thử bổ sung cho nhau, không thay thế nhau.

Bộ này **chưa tự động kiểm tra widget hoặc tương tác hệ điều hành**. Không gọi đó là bao phủ toàn bộ GUI. Có thể bổ sung kiểm thử giao diện trong môi trường có display, nhưng vẫn cần các bước nghiệm thu bản đóng gói ở phần sau.

### Ma trận hồi quy mở rộng

Ngoài 13 phương thức mẫu, các hợp đồng sau cần được khóa bằng hồi quy trước khi dùng ứng dụng cho dữ liệu thực:

| Nhóm dữ kiện | Kết quả cần kiểm chứng |
| --- | --- |
| CSV sai dấu ngoặc kép, tệp không phải UTF-8, lỗi quyền đọc | `run_job` phát `Failed`, không phát `Finished`, giao diện cho phép sửa và chạy lại |
| Thuế `0` và `100`, số tiền `0` và `999999999999.99`, hạng mục 121 ký tự | Các biên hợp lệ tính đúng; hạng mục quá dài bị từ chối thay vì bị cắt âm thầm |
| Ba bản ghi với `patch("ledger_gui.domain.MAX_ROWS", 2)` | Bản ghi thứ ba gây `InputError`; không cần tạo hàng triệu dòng trong kiểm thử đơn vị |
| Worker lỗi hoặc bị hủy, sau đó có lượt mới | Mỗi lượt có `Event` mới; cờ hủy cũ không làm lượt mới dừng ngay |
| Thông điệp cũ đến muộn và thao tác bấm chạy liên tiếp | Kiểm thử mức giao diện xác nhận bỏ qua `run_id` cũ và chỉ có một worker đang chạy |

Khi tìm thấy lỗi mới, trước hết thêm kiểm thử tái hiện lỗi, rồi sửa mã và chạy lại toàn bộ bộ hồi quy. Không chỉ sửa dữ liệu mẫu để làm lỗi biến mất.

## 7. Kiểm tra tương tác trước khi đóng gói

Dùng một tệp đủ lớn để quan sát tiến độ. Nếu tệp nhỏ chạy xong trước khi bấm Hủy, đó không phải bằng chứng hủy bị lỗi. Không thêm `sleep()` vào mã sản xuất chỉ để làm tác vụ chậm; có thể dùng dữ liệu thử lớn hơn trong giới hạn một triệu bản ghi.

| Thao tác thủ công | Quan sát cần ghi lại |
| --- | --- |
| Mở ứng dụng, để trống đường dẫn, bấm Tính tổng | Hộp thoại lỗi xuất hiện, nút Tính tổng vẫn dùng được |
| Chọn mẫu hai dòng, thuế 8 | Khớp ba số tiền đã nêu ở đề |
| Chọn tệp có tên tiếng Việt và có khoảng trắng | Đọc thành công, không yêu cầu đổi tên tệp |
| Chạy tệp lớn, kéo cửa sổ, bấm Hủy | Không có “Not responding”; dừng ở điểm kiểm tra kế tiếp |
| Bấm Tính tổng nhiều lần khi đang chạy | Không tạo thêm lượt xử lý |
| Hủy, đợi xác nhận, chạy lại cùng tệp | Tác vụ mới hoàn tất, không bị hủy ngay bởi Event cũ |
| Đóng cửa sổ lúc tác vụ còn chạy | Ứng dụng chờ worker dừng rồi thoát; không còn tiến trình bị bỏ lại |
| Chạy CSV lỗi, sau đó chọn CSV đúng | Sau lỗi có thể chạy lại bình thường |
| Thử bàn phím Tab, Enter khi nút được chọn, phóng to màn hình | Điều khiển tới được, chữ không bị che ở mức hiển thị cần hỗ trợ |

Ghi phiên bản Python, Tk, hệ điều hành, kiến trúc CPU và dữ liệu đã dùng. Bộ kiểm thử tự động không thay cho việc này: luồng nghiệp vụ đúng không chứng minh Tcl/Tk đã được đóng gói đúng.

## 8. Đóng gói và phát hành

### 8.1 Tách môi trường chạy khỏi công cụ xây dựng

Ứng dụng dùng thư viện chuẩn, nhưng việc xây dựng gói cần công cụ riêng. Trong một môi trường xây dựng sạch, từ đúng thư mục dự án:

```bash
python -m pip install --upgrade pip
python -m pip install build pyinstaller
python -m unittest discover -s tests -v
```

Sau khi chọn được bộ phiên bản công cụ vượt qua nghiệm thu, lưu danh sách phiên bản theo từng nền tảng, ví dụ:

```bash
python -m pip freeze > requirements-build-windows-py311.txt
```

Đổi tên cho đúng hệ điều hành và phiên bản Python đang dùng. Danh sách này được tạo trong môi trường công cụ chưa cài chính dự án bằng editable install, để không đưa đường dẫn máy cá nhân vào tệp phụ thuộc. Dùng `python -m pip install -r <tệp-đã-chốt>` cho những lần dựng tiếp theo cùng nền tảng.

`pip freeze` giúp ghi lại phiên bản đã sử dụng; nó không tự bảo đảm bản dựng giống từng byte, không khóa hệ điều hành và không thay thế kiểm tra nguồn tải hoặc mã băm khi quy trình phát hành yêu cầu chúng.

### 8.2 Tạo wheel cho người dùng đã có Python

```bash
python -m build --outdir wheelhouse
```

Wheel dành cho môi trường đã có Python phù hợp và Tk. Thử cài wheel vào một môi trường ảo mới, không dựa vào thư mục mã nguồn hiện tại, rồi chạy lệnh `tk-ledger`. Việc chạy thành công từ thư mục dự án có thể che giấu lỗi thiếu tệp trong gói.

### 8.3 Tạo bản chạy độc lập bằng PyInstaller

Bắt đầu với chế độ **onedir**, dễ xem cấu trúc và chẩn đoán hơn một tệp tự giải nén:

```bash
python -m PyInstaller --noconfirm --clean --onedir --windowed --name TkLedger --paths . ledger_gui/__main__.py
```

Nếu cần điều tra lỗi khởi động trên Windows, dựng một bản chẩn đoán với `--console` thay cho `--windowed`. Bản phát hành cuối phải được kiểm thử lại với đúng tùy chọn sẽ giao cho người dùng.

- Trên Windows, thử executable trong `dist/TkLedger/` và phân phối toàn bộ thư mục cần thiết, không chỉ riêng `.exe`.
- Trên Linux, cũng phân phối đầy đủ thư mục đầu ra, kiểm tra khả năng tương thích thư viện hệ thống trên nền tảng đích.
- Trên macOS, kiểm thử gói `.app` được tạo bởi cấu hình windowed; kiểm tra cả thao tác mở bằng Finder, không chỉ từ Terminal.
- Dựng và nghiệm thu riêng cho từng hệ điều hành, kiến trúc CPU dự định hỗ trợ. Không coi một lần dựng trên Windows là bản phát hành chạy cho cả macOS và Linux.

PyInstaller có cơ chế thu thập Tcl/Tk, nhưng thành công của lệnh build không phải bằng chứng bản phân phối chạy được trên máy khác. Nếu thiếu tài nguyên Tk, kiểm tra Python và cấu hình đóng gói của môi trường dựng, không yêu cầu người dùng cuối tự cài ngẫu nhiên các gói.

Phiên bản này không có ảnh hoặc mẫu nhúng nên không cần `--add-data`. Nếu sau này bổ sung tài nguyên, phân biệt rõ:

| Loại đường dẫn | Cách lựa chọn |
| --- | --- |
| CSV do người dùng chọn | Đường dẫn nhận từ hộp thoại hoặc biểu mẫu |
| Tài nguyên chỉ đọc đi kèm ứng dụng | Truy cập qua gói/tài nguyên và cấu hình đóng gói phù hợp |
| Nhật ký, tùy chọn hoặc dữ liệu có thể ghi | Thư mục người dùng có quyền ghi, không phải thư mục bundle |

Không dùng thư mục làm việc hiện tại làm giả định cho mọi đường dẫn. Trong ví dụ, nhật ký luân phiên nằm ở `~/.tk-ledger/app.log`, tối đa hai bản sao lưu ngoài tệp đang dùng. Nhật ký phục vụ lỗi nội bộ; không chủ động ghi nội dung CSV. Nếu cần gửi nhật ký hỗ trợ, xem lại thông tin cá nhân và đường dẫn có thể xuất hiện trong traceback trước khi chia sẻ.

### 8.4 Cổng nghiệm thu bản phát hành

Chuyển **chính artifact sẽ giao** sang máy hoặc máy ảo sạch, lý tưởng không có Python và không có checkout dự án. Chạy ít nhất mẫu đúng, mẫu sai, một lượt hủy, một lượt chạy lại sau hủy và đóng khi đang chạy. Thử mở từ một thư mục làm việc khác và chọn CSV nằm ngoài thư mục ứng dụng.

Trước khi phát hành, lưu cùng phiên bản:

- Mã nguồn hoặc mã commit, phiên bản ứng dụng, Python, Tk và công cụ đóng gói.
- Kết quả bộ hồi quy, nền tảng đã nghiệm thu và những giới hạn đã biết.
- Hướng dẫn định dạng CSV, cách đọc thông báo lỗi và vị trí nhật ký.
- Artifact đầy đủ và mã băm SHA-256 để kiểm tra toàn vẹn khi phân phối.

Không hứa rằng đóng gói sẽ loại bỏ cảnh báo của hệ điều hành. Ký mã trên Windows hoặc ký/notarize trên macOS là bước riêng tùy kênh phân phối. Không hướng dẫn người dùng vô hiệu hóa cơ chế bảo vệ toàn hệ thống để chạy bản chưa được xác minh.

## 9. Sản phẩm mẫu: TkLedger từ CSV đến bản phân phối

**Bối cảnh và đầu vào:** Một nhân viên tổng hợp hai khoản chi trong `examples/sample.csv`: văn phòng phẩm `125000.50` và vận chuyển `20000.00`, thuế suất minh họa `8`. Sản phẩm là toàn bộ dự án ở mục 2–6, gồm các tệp Python hoàn chỉnh, cấu hình gói và 13 phương thức kiểm thử; không cần bổ sung thân hàm hoặc mã giả để chạy ứng dụng.

**Luồng đầu-cuối:** Sau khi kiểm tra môi trường Tk, chạy hai lệnh sau tại thư mục gốc dự án:

```bash
python -m unittest discover -s tests -v
python -m ledger_gui
```

Trong cửa sổ, chọn CSV mẫu, giữ thuế suất `8`, bấm **Tính tổng** và chờ worker hoàn tất. Vùng kết quả dự kiến là:

```text
Số bản ghi: 2
Trước thuế: 145,000.50
Thuế: 11,600.04
Thanh toán: 156,600.54
```

Sau đó tạo wheel hoặc artifact PyInstaller theo mục 8 và chạy lại đúng đầu vào này trên môi trường đích sạch. Với bản độc lập, giao toàn bộ thư mục đầu ra hoặc gói `.app` tương ứng, kèm hướng dẫn CSV, phiên bản, kết quả nghiệm thu và mã băm. Đây là đầu ra cần tạo và kiểm chứng, không phải tuyên bố rằng artifact đã được dựng sẵn trong bài.

**Ba quyết định thiết kế:**

1. **Nghiệp vụ không phụ thuộc widget:** `analyze_csv` nhận `Request`, `Event` và callback tiến độ nên cùng một quy tắc tính được dùng trong GUI và kiểm thử không có display. Sửa bố cục cửa sổ không buộc viết lại phép tính.
2. **Thông điệp thay cho truy cập widget từ worker:** `Queue` và `after()` giữ thao tác Tk trong một luồng. `run_id` phân biệt các lượt, còn kiểm tra luồng đã thoát ngăn việc khởi chạy chồng khi mới nhận thông điệp kết thúc.
3. **Đối chiếu cùng một hợp đồng ở mọi lớp:** `Decimal` và làm tròn một lần cho ra các số chuẩn; kiểm thử khóa quy tắc đó, rồi kiểm tra artifact phát hiện lỗi thiếu Tcl/Tk hoặc phụ thuộc đường dẫn mà kiểm thử nghiệp vụ không thấy.

**Nhánh ngoại lệ:** Đổi dòng thứ hai thành `Vận chuyển,-20.00` rồi chạy lại với thuế `8`. Worker phải phát `Failed`, giao diện báo dòng 3 có số tiền sai định dạng, không hiển thị tổng một phần và sau khi sửa CSV vẫn chạy lại được. Nếu người dùng hủy tệp lớn, chỉ thông báo “đã hủy” sau khi nhận `Canceled` và luồng đã dừng; nếu hoàn tất trước điểm kiểm tra hủy cuối thì `Finished` vẫn hợp lệ.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đọc CSV hoặc gọi `join()` khi worker còn chạy ngay trong callback nút bấm | Vòng lặp Tk bị chặn; cửa sổ không vẽ lại và không nhận Hủy | Sai: đọc tệp trong `_start`. Đúng: tạo `Thread`, trả về callback ngay, thăm dò bằng `after()`; chỉ `join()` sau khi `is_alive()` là `False` |
| Worker gọi `StringVar.set()` hoặc sửa thanh tiến độ | Luồng nghiệp vụ phụ thuộc vòng đời Tcl/Tk, dễ lỗi khi đóng cửa sổ hoặc khi event loop chưa xử lý | Worker gửi tiến độ bằng `out.put(Message(run_id, Progress(rows)))`; luồng Tk đọc hàng đợi trong `_drain()` rồi sửa widget |
| Bấm Hủy là chuyển ngay sang `IDLE` và cho chạy tiếp | `Event.set()` mới là yêu cầu; worker cũ có thể vẫn đang đọc tệp, dẫn đến hai lượt chạy chồng nhau | Chuyển sang `CANCELLING`, khóa nút chạy; đợi worker kết thúc và xử lý thông điệp cuối trước khi mở lại biểu mẫu |
| Lượt chạy sau bị hủy ngay, dù chưa bấm Hủy | Tái dùng `Event` của lượt trước đã được set | Tạo `Event()` mới trong mỗi `_start`, không dùng chung một cờ hủy cho mọi lượt |
| Hai dòng `0.05`, thuế `10` cho tổng thuế `0.02` hoặc tiền bị lệch phần lẻ | Làm tròn thuế từng dòng hoặc tính qua `float` trái hợp đồng | Khởi tạo `Decimal` từ chuỗi, cộng trước thuế trước, rồi `quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)` đúng một lần cho tổng thuế |
| Worker đã thoát nhưng GUI báo không có kết quả, hoặc hiển thị kết quả lượt cũ | Bỏ qua thông điệp đến giữa lần drain đầu và kiểm tra luồng; hoặc không lọc `run_id` | Giữ `run_id` trong mọi thông điệp, bỏ qua mã cũ; drain lần nữa sau khi luồng đã dừng. Không nuốt ngoại lệ bằng `except Exception: pass`; chuyển lỗi thành `Failed` |
| Bản `.exe` chạy trên máy dựng nhưng không chạy trên máy khác, hoặc không ghi được log | Chỉ chép executable trong bản `onedir`, giả định thư mục làm việc hay bundle luôn ghi được | Giao đủ thư mục đầu ra, đặt log tại thư mục người dùng và nghiệm thu chính artifact từ thư mục làm việc khác trên máy sạch |

## Bài thực hành

Mỗi bài dùng CSV UTF-8 với header `hang_muc,so_tien`, trừ khi đề chỉ rõ khác. Các bài độc lập; ghi lại đầu vào, đầu ra quan sát được và kết quả kiểm thử thay vì chỉ chụp cửa sổ đang mở.

1. **Cộng trước khi làm tròn:** Tạo tệp có hai bản ghi `A,0.05` và `B,0.05`, thuế suất `10`. Tính trước ba số tiền mong đợi, sau đó viết một kiểm thử `unittest` đối chiếu `Summary.rows`, `subtotal`, `tax`, `total`. Đầu ra là các giá trị kỳ vọng và kiểm thử có khả năng phát hiện mã làm tròn từng dòng.
2. **Biên nửa đơn vị làm tròn:** Tạo tệp có một bản ghi `A,1.00`, thuế suất `8.5`. Viết kiểm thử xác nhận trước thuế, thuế và thanh toán theo quy tắc của bài; nêu vì sao làm tròn theo quy tắc khác có thể ra `0.08` tiền thuế. Không dùng `float` để tạo giá trị kỳ vọng.
3. **Từ chối dữ liệu và phục hồi:** Tệp có `A,100` và `B,-20`, thuế suất `8`. Nêu lỗi ở dòng nào, kiểu thông điệp kết thúc và trạng thái vùng kết quả. Sau đó sửa dòng hai thành `B,20`, chạy lại và đối chiếu ba số tiền. Đầu ra là hai kết quả đối lập, kèm kiểm thử kiểm tra nhánh lỗi không phát `Finished`.
4. **Hủy có kiểm soát rồi chạy lại:** Dùng tệp 10.000 bản ghi `A,1.00`, thuế `8`. Viết kiểm thử nghiệp vụ đặt cờ hủy khi callback báo 1.000 bản ghi và yêu cầu nhận `Cancelled`, không có `Summary`. Kiểm thử worker bằng các mốc `Event` như bộ mẫu, không dùng `sleep()`. Chạy lại tệp với một `Event` mới và đối chiếu số bản ghi, tổng tiền; mô tả thêm thao tác đóng cửa sổ khi đang chạy và bằng chứng worker đã thoát. Nếu máy xử lý quá nhanh để hủy thủ công, dùng kiểm thử có kiểm soát làm bằng chứng cho nhánh hủy, không giả nhận một lượt thành công là lượt đã hủy.
5. **Thiết kế hồ sơ phát hành:** Đích là Windows cùng kiến trúc CPU với máy dựng, người nhận chưa có Python. Chọn loại artifact, viết lệnh dựng phù hợp và lập bảng nghiệm thu gồm mẫu đúng, mẫu lỗi, hủy, chạy lại sau hủy, đóng khi đang chạy và khởi động từ thư mục làm việc khác. Đầu ra là kế hoạch dựng, danh sách tệp cần giao, bằng chứng cần thu và giới hạn chưa cam kết; không được ghi “đã phát hành” nếu chưa chạy chính artifact trên máy sạch.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. Kỳ vọng `rows=2`, `subtotal=Decimal("0.10")`, `tax=Decimal("0.01")`, `total=Decimal("0.11")`. Kiểm thử gọi `analyze_csv(make_request(str(path), "10"), Event(), lambda rows: None)` với tệp tạm, rồi dùng bốn `assertEqual` cho bốn trường. Thuế được tính từ `0.10 × 10 / 100`; nếu mã làm tròn từng dòng thì kiểm thử thuế sẽ thấy `0.02` và thất bại.
2. Kỳ vọng `subtotal=Decimal("1.00")`, `tax=Decimal("0.09")`, `total=Decimal("1.09")`. Thuế chưa làm tròn là `0.085`; `ROUND_HALF_UP` cho `0.09`, còn làm tròn nửa về số chẵn có thể cho `0.08`. Vì vậy kiểm thử phải khóa cả kiểu số và quy tắc làm tròn, không chỉ kiểm tra chuỗi hiển thị.
3. Dòng vật lý 3 chứa số âm nên `analyze_csv` ném `InputError`; qua `run_job` thành một `Failed`, không có `Finished`. Dùng `Queue`, gọi `run_job` và xác nhận payload lỗi cùng việc hàng đợi không có thông điệp thứ hai sau khi hàm đã trả về. GUI xóa kết quả khi bắt đầu lượt hợp lệ về biểu mẫu, không giữ tổng cũ khi CSV lỗi; sau khi worker dừng, có thể chạy lại. Với `B,20`, kỳ vọng trước thuế `120.00`, thuế `9.60`, thanh toán `129.60`; không chấp nhận tổng `80` của dữ liệu sai.
4. Callback thực hiện `if rows == 1000: cancel.set()`; bọc lời gọi nghiệp vụ bằng `assertRaises(Cancelled)`. Kiểm thử worker chờ mốc `started`, đặt cờ, `join(timeout=2)` và xác nhận có `Progress` rồi đúng một `Canceled`, không có `Finished`, worker không còn sống. Lượt mới dùng `Event()` riêng cho `rows=10000`, trước thuế `10000.00`, thuế `800.00`, thanh toán `10800.00`. Với GUI, đóng khi đang chạy phải giữ vòng thăm dò đến khi worker thoát rồi mới hủy cửa sổ; bằng chứng thủ công gồm cửa sổ đóng và không còn tiến trình TkLedger. Nếu yêu cầu hủy tới sau lần kiểm tra cuối, `Finished` là kết quả cuộc đua hợp lệ, cần thử lại nhánh hủy có kiểm soát.
5. Chọn PyInstaller `onedir`, không chỉ giao wheel vì người nhận chưa có Python. Lệnh mẫu là `python -m PyInstaller --noconfirm --clean --onedir --windowed --name TkLedger --paths . ledger_gui/__main__.py`. Giao toàn bộ thư mục `dist/TkLedger/`, hướng dẫn CSV và log, phiên bản, mã băm SHA-256 cùng ghi chú nền tảng. Bảng nghiệm thu ghi đầu vào, thao tác, kỳ vọng, thực tế và đạt/không đạt cho đủ sáu tình huống đề bài; mẫu lỗi phải cho phép sửa, lượt sau hủy phải thành công, đóng khi chạy không để lại tiến trình. Thu thập kết quả 13 kiểm thử, phiên bản Python/Tk/công cụ dựng và bằng chứng chạy artifact trên Windows sạch từ thư mục khác. Chưa cam kết các hệ điều hành khác hoặc thời gian hủy tối đa vì chưa kiểm chứng chúng.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `make_request` đã kiểm tra `Path.is_file()` nhưng worker vẫn phải bắt `OSError`?
2. Số “đã đọc 1.000 bản ghi” có đủ để hiển thị tiến độ `50%` không? Thanh tiến độ vô định nói lên điều gì?
3. Nhận được `Finished` trong hàng đợi có đồng nghĩa được chạy tác vụ mới ngay không? Vì sao cần drain lần hai?
4. Vì sao đóng cửa sổ khi đang xử lý không nên gọi `destroy()` ngay hoặc dựa vào daemon thread?
5. Tất cả kiểm thử không có màn hình đều đạt có chứng minh bản đóng gói hoạt động đúng trên máy người nhận không?
6. Wheel và bản PyInstaller khác nhau thế nào về môi trường người nhận và phạm vi hệ điều hành hỗ trợ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Kiểm tra đường dẫn chỉ đúng tại thời điểm xác thực. Tệp có thể bị xóa, đổi quyền hoặc xảy ra lỗi I/O trước và trong lúc đọc, nên worker phải chuyển lỗi đó thành `Failed` thay vì để giao diện chờ mãi.
2. Không đủ vì chưa biết tổng số bản ghi. Thanh vô định báo ứng dụng đang làm việc, còn bộ đếm là lượng đã đọc; muốn phần trăm phải có mẫu số đáng tin cậy và định nghĩa rõ phần công việc được đo.
3. Chưa, vì worker có thể vừa `put` thông điệp mà chưa trả về. Chỉ cho chạy lại khi luồng đã dừng; drain lần hai lấy thông điệp có thể đã đến sau lần drain đầu nhưng trước bước `is_alive()`.
4. Cửa sổ đóng ngay có thể làm mất nơi nhận thông điệp trong khi worker còn chạy. Thiết kế hiện tại yêu cầu hủy, duy trì polling, không mở hộp thoại mới và chỉ đóng sau khi worker thoát; daemon không phải cơ chế dọn tài nguyên có kiểm chứng.
5. Không. Bộ này kiểm tra nghiệp vụ và giao thức worker, không kiểm tra widget, tài nguyên Tcl/Tk, quyền ghi log hoặc cách mở ứng dụng của hệ điều hành; phải chạy chính artifact trên môi trường đích sạch.
6. Wheel của bài cần Python phù hợp và Tk tại nơi cài, còn PyInstaller thu gom môi trường chạy vào bản phân phối. Bản đóng gói vẫn gắn với hệ điều hành, kiến trúc và thư viện hệ thống tương thích, vì vậy không thể coi một artifact là chạy trên mọi nền tảng.

</details>

## Checklist trước khi xuất bản

- [ ] Mẫu hai bản ghi với thuế `8` cho đúng `145000.50`, `11600.04`, `156600.54` cả từ mã nguồn lẫn artifact.
- [ ] Đầu vào trống, thuế sai, CSV sai header/cột/số tiền và tệp chỉ có header đều báo lỗi có thể sửa, không công bố tổng một phần.
- [ ] Phép tính dùng `Decimal` từ chuỗi và kiểm thử phân biệt làm tròn tổng với làm tròn từng dòng đều đạt.
- [ ] Callback Tk trả về nhanh, worker không đọc hoặc sửa widget và bấm chạy liên tiếp không tạo hai worker.
- [ ] Hủy có bằng chứng `Canceled`, không có `Finished` cho cùng lượt đã xác nhận hủy; lượt sau dùng `Event` mới và tính đúng.
- [ ] Thông điệp `run_id` cũ bị bỏ qua; worker lỗi vẫn phát thông điệp kết thúc và biểu mẫu dùng lại được.
- [ ] Đóng khi đang xử lý chờ worker dừng, không hiện hộp thoại kết quả mới và không để lại tiến trình sau khi thoát.
- [ ] Đã lưu kết quả bộ hồi quy, kiểm tra bàn phím/phóng to và ghi rõ hệ điều hành, CPU, Python, Tk đã nghiệm thu.
- [ ] Chính artifact đầy đủ chạy trên máy đích sạch từ thư mục làm việc khác, đọc được CSV có tên tiếng Việt ngoài thư mục ứng dụng và ghi log tại thư mục người dùng.
- [ ] Hồ sơ giao có phiên bản, bộ công cụ dựng, mã băm, định dạng CSV và giới hạn hủy; log chia sẻ đã được rà thông tin cá nhân, không yêu cầu tắt bảo vệ hệ điều hành.

## Tổng kết

Bài thực hành hoàn thành khi giao diện, nghiệp vụ, vòng đời worker, kiểm thử và bản phân phối cùng tuân theo một hợp đồng. Widget chỉ là phần nhìn thấy; khả năng phục hồi sau lỗi và phát hành có kiểm chứng mới làm ứng dụng desktop đáng tin cậy.

## Tài liệu tham khảo

- [Python Documentation: tkinter](https://docs.python.org/3/library/tkinter.html). Tra cứu mô hình sự kiện, mô hình luồng của Tkinter và cách kiểm tra cài đặt Tk bằng `python -m tkinter`.
- [Python Documentation: threading](https://docs.python.org/3/library/threading.html). Tra cứu `Thread`, `is_alive()`, `join()` và `Event` dùng cho vòng đời tác vụ, đồng bộ và hủy hợp tác.
- [Python Documentation: unittest](https://docs.python.org/3/library/unittest.html). Tra cứu fixture, assertion, trường hợp con và test discovery để mở rộng bộ hồi quy.
- [Python Documentation: decimal](https://docs.python.org/3/library/decimal.html). Tra cứu `Decimal`, context, `quantize` và các chế độ làm tròn cho quy tắc tính tiền trong bài.
- [PyInstaller Manual](https://pyinstaller.org/en/stable/). Tra cứu cách đóng gói, chế độ phân phối, nền tảng hỗ trợ và chẩn đoán lỗi bản dựng; chọn tài liệu khớp phiên bản công cụ đã chốt.
