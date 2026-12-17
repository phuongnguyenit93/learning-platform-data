# Chuyển việc dài của Tkinter sang worker và nhận kết quả qua hàng đợi trên luồng GUI

> **Trọng tâm bài học:** tách công việc dài khỏi vòng lặp sự kiện Tkinter, rồi đưa tiến độ, kết quả và lỗi về bằng hàng đợi để cửa sổ vẫn phản hồi. **Nguyên tắc cốt lõi:** chỉ luồng GUI thao tác với Tkinter; worker trao đổi dữ liệu và nhận yêu cầu hủy hợp tác, còn GUI quản lý vòng đời đến khi worker thực sự thoát.

## Mục tiêu học tập

- Giải thích vì sao callback dài, `join()` và `after(0, expensive_function)` vẫn có thể làm GUI đứng.
- Thiết kế giao thức thông điệp phân biệt tiến độ, thành công, hủy và lỗi theo từng `job_id`.
- Triển khai worker không truy cập Tkinter cùng bộ đọc queue có giới hạn trên luồng GUI.
- Xử lý hủy, chạy lại và đóng cửa sổ mà không chặn event loop hay bỏ sót kết quả kết thúc.
- Kiểm chứng đường thành công, dữ liệu biên, thông điệp cũ và chọn thread hoặc process theo loại công việc.

Một cửa sổ Tkinter có thể mở bình thường nhưng trở nên trắng, không kéo được hoặc bị hệ điều hành đánh dấu “không phản hồi” ngay sau khi người dùng bấm **Bắt đầu**. Nguyên nhân thường không phải widget bị lỗi: callback của nút đang làm công việc quá lâu nên vòng lặp sự kiện không có cơ hội vẽ lại cửa sổ hay nhận thao tác mới.

Bài này xây dựng một mẫu ứng dụng desktop Python với ba thành phần: **luồng GUI sở hữu Tkinter**, **worker thực hiện công việc dài**, và **hàng đợi chuyển dữ liệu từ worker về GUI**. Mẫu có tiến độ, kết quả, báo lỗi, hủy hợp tác và đóng cửa sổ khi tác vụ còn chạy. Nó phù hợp với các ứng dụng nhập dữ liệu, đọc nhiều tệp, gọi API hoặc xử lý các đợt công việc vừa phải; không phải giải pháp tăng tốc mọi phép tính Python.

## 1. Vì sao callback dài làm cửa sổ đứng?

`root.mainloop()` xử lý nhiều loại sự kiện trên luồng tạo giao diện: nhấn nút, bàn phím, vẽ lại, bộ hẹn giờ và callback đã đăng ký. Các callback thông thường phải trả quyền điều khiển nhanh để vòng lặp tiếp tục phục vụ sự kiện khác.

```python
# Không nên làm thế này trong callback của nút.
def import_data():
    records = download_all_records()  # Có thể chờ mạng hàng chục giây.
    save_records(records)
    status_label.config(text="Hoàn tất")
```

Ngay cả khi các hàm trên giải phóng GIL trong lúc chờ I/O, luồng GUI vẫn đang nằm trong lời gọi hàm đó. Vì vậy, cửa sổ vẫn không xử lý sự kiện. `time.sleep()` trong callback cũng có hậu quả tương tự.

Một số cách sửa tưởng đúng nhưng vẫn sai:

- Gọi `worker.join()` ngay sau `worker.start()`: GUI lại chờ worker kết thúc.
- Gọi `future.result()` trong callback khi kết quả chưa có: GUI bị chặn trong lúc đợi.
- Viết vòng lặp lấy thông điệp đến khi queue rỗng mà không giới hạn số lần lấy trong callback: luồng GUI có thể bị chiếm quá lâu nếu worker liên tục gửi thông điệp.
- Gọi `root.update()` bên trong vòng xử lý dài: có thể chạy lồng callback, khiến người dùng khởi động tác vụ thứ hai khi tác vụ đầu chưa xong. Đây không phải cách tổ chức đồng thời có vòng đời rõ ràng.
- Chuyển công việc vào `root.after(0, expensive_function)`: hàm vẫn chạy trên luồng GUI, chỉ là chạy muộn hơn.

Với một công việc rất ngắn hoặc chia được thành các lát nhỏ có thời gian giới hạn, có thể chỉ dùng `after()` để thực hiện từng lát. Khi công việc có thể chặn vì mạng, tệp hay thư viện ngoài, worker thường giúp tách trách nhiệm rõ hơn.

## 2. Quy tắc sở hữu giao diện và luồng dữ liệu

Dùng một quy tắc nhất quán cho ứng dụng: **mọi thao tác Tkinter đều chạy trên luồng GUI**. Worker không gọi `Label.config()`, không đặt `StringVar`, không đọc `Entry`, không mở `messagebox` và cũng không tự gọi `root.after()`.

Tkinter có các cơ chế trung gian giữa luồng Python và Tcl/Tk trong một số cấu hình, nhưng không nên lấy đó làm hợp đồng cho kiến trúc ứng dụng. Tách toàn bộ lời gọi Tkinter về luồng tạo `Tk()` giúp tránh phụ thuộc vào cấu hình Tcl/Tk, thời điểm `mainloop()` đang chạy và cuộc đua khi cửa sổ bị đóng.

```mermaid
flowchart LR
    A["GUI đọc và kiểm tra Entry"] --> B["Chụp tham số, tạo Event và Thread"]
    B --> C["Worker nhận dữ liệu Python"]
    C --> D["Xử lý từng bước, kiểm tra Event"]
    E["GUI yêu cầu hủy hoặc đóng"] --> F["Đặt Event"]
    F --> D
    D --> G["Queue nhận Progress hoặc thông điệp kết thúc"]
    H["GUI lên lịch bằng after"] --> I["Đọc một đợt bằng get_nowait"]
    G --> I
    I --> J["Lọc job_id, cập nhật widget và trạng thái"]
    J --> K["Trả quyền cho mainloop"]
    K --> H
```

Có hai chiều trao đổi độc lập:

| Chiều | Cơ chế | Nội dung |
|---|---|---|
| GUI → worker khi bắt đầu | Tham số hàm | Đường dẫn, lựa chọn, số bản ghi; không truyền widget |
| GUI → worker khi hủy | `threading.Event` | Tín hiệu đề nghị dừng, không phải cưỡng chế kết thúc |
| Worker → GUI | `queue.Queue` | Tiến độ, kết quả hoặc lỗi dưới dạng dữ liệu Python |
| GUI tự lên lịch đọc kết quả | `root.after()` | Callback ngắn, không chờ worker |

`Queue` đã cung cấp đồng bộ hóa cho các thao tác đưa/lấy thông điệp giữa các luồng. Không cần thêm một `Lock` chỉ để bảo vệ `put()` và `get_nowait()`. Tuy vậy, nếu đưa một đối tượng mutable vào queue rồi tiếp tục sửa nó, queue không tự sao chép hoặc bảo vệ nội dung đối tượng ấy. Nên gửi giá trị bất biến hoặc một bản chụp không còn bị thay đổi.

## 3. Thiết kế giao thức trước khi viết callback

Một worker không chỉ có một loại kết quả. Đối với một lượt chạy, hãy phân biệt rõ:

- **Progress**: đã xử lý bao nhiêu trên tổng số bao nhiêu. Có thể nhận nhiều lần.
- **Succeeded**: công việc hoàn tất và có kết quả cuối cùng.
- **Cancelled**: worker đã quan sát yêu cầu hủy và dừng ở điểm an toàn.
- **Failed**: công việc thất bại vì một ngoại lệ.

Ba thông điệp cuối là **thông điệp kết thúc**. Trong mẫu dưới đây, mỗi lượt chạy gửi đúng một thông điệp kết thúc nếu worker hoàn thành theo các nhánh xử lý đã định nghĩa. GUI chỉ cho chạy lượt kế tiếp khi vừa nhận thông điệp kết thúc, vừa thấy thread đã thoát.

Điểm phân biệt này quan trọng: một thông điệp có thể đã vào queue trong khi thread vẫn còn thực hiện vài lệnh cuối trước khi trả về. Ngược lại, thread đã thoát nhưng GUI chưa đọc hết queue thì không được bỏ qua kết quả còn chờ.

Mỗi thông điệp còn mang `job_id`. GUI bỏ qua thông điệp không thuộc lượt hiện tại. Trong ví dụ chỉ cho phép một tác vụ chạy tại một thời điểm, nhưng mã định danh vẫn làm rõ quyền sở hữu kết quả và giúp mở rộng sau này. Nó không thay thế việc giới hạn số worker hoặc giải phóng tài nguyên.

## 4. Ví dụ hoàn chỉnh: xử lý một lô bản ghi có thể hủy

Ví dụ dùng thư viện chuẩn của Python 3.10 trở lên. Mỗi bản ghi được mô phỏng bằng một lần chờ ngắn, rồi cộng bình phương số thứ tự vào tổng kiểm tra. Không cần mạng, cơ sở dữ liệu hay tệp dữ liệu để quan sát vòng đời tác vụ.

Lưu mã thành `queue_gui.py`, chạy bằng `python queue_gui.py` trên máy có môi trường đồ họa và Tkinter. Nếu không có Tkinter, cần cài thành phần Tk phù hợp với bản Python và hệ điều hành đang dùng; trên máy chủ không có màn hình, ví dụ này không tự tạo được cửa sổ.

```python
from __future__ import annotations

from dataclasses import dataclass
from queue import Empty, Queue
import threading
import time
import traceback
import tkinter as tk
from tkinter import messagebox, ttk


@dataclass(frozen=True)
class Progress:
    job_id: int
    done: int
    total: int


@dataclass(frozen=True)
class Succeeded:
    job_id: int
    count: int
    checksum: int


@dataclass(frozen=True)
class Cancelled:
    job_id: int
    processed: int


@dataclass(frozen=True)
class Failed:
    job_id: int
    detail: str


Message = Progress | Succeeded | Cancelled | Failed


def process_batch(
    job_id: int,
    total: int,
    outbox: Queue[Message],
    cancel: threading.Event,
) -> None:
    # Hàm này không được truy cập bất cứ đối tượng Tkinter nào.
    processed = 0
    checksum = 0
    last_report = time.monotonic()

    try:
        for number in range(1, total + 1):
            # Mô phỏng I/O; wait() trở về sớm nếu có yêu cầu hủy.
            if cancel.wait(0.025):
                outbox.put(Cancelled(job_id, processed))
                return

            checksum += number * number
            processed = number
            now = time.monotonic()

            # Giới hạn tần suất báo tiến độ, không gửi mỗi bản ghi.
            if now - last_report >= 0.1 or processed == total:
                outbox.put(Progress(job_id, processed, total))
                last_report = now

        if cancel.is_set():
            outbox.put(Cancelled(job_id, processed))
        else:
            outbox.put(Succeeded(job_id, processed, checksum))
    except Exception as exc:
        # Bản demo ghi chi tiết ra terminal; UI nhận thông báo ngắn.
        traceback.print_exc()
        outbox.put(Failed(job_id, f"{type(exc).__name__}: {exc}"))


class App:
    POLL_MS = 50
    MAX_MESSAGES_PER_TICK = 80

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.messages: Queue[Message] = Queue()
        self.worker: threading.Thread | None = None
        self.cancel_event: threading.Event | None = None
        self.job_id = 0
        self.terminal_seen = False
        self.cancel_requested = False
        self.closing = False
        self.poll_id: str | None = None

        root.title("Worker và hàng đợi trong Tkinter")
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        frame.columnconfigure(1, weight=1)

        ttk.Label(frame, text="Số bản ghi (1–5000):").grid(
            row=0, column=0, padx=(0, 8), sticky="w"
        )
        self.amount = ttk.Entry(frame, width=12)
        self.amount.insert(0, "200")
        self.amount.grid(row=0, column=1, sticky="ew")

        self.start_button = ttk.Button(
            frame, text="Bắt đầu", command=self.start_job
        )
        self.start_button.grid(row=1, column=0, pady=12, sticky="ew")
        self.cancel_button = ttk.Button(
            frame, text="Hủy", command=self.request_cancel, state="disabled"
        )
        self.cancel_button.grid(row=1, column=1, pady=12, sticky="ew")

        self.progress = ttk.Progressbar(frame, mode="determinate", maximum=100)
        self.progress.grid(row=2, column=0, columnspan=2, sticky="ew")
        self.status = tk.StringVar(value="Sẵn sàng")
        ttk.Label(frame, textvariable=self.status, wraplength=500).grid(
            row=3, column=0, columnspan=2, pady=(10, 0), sticky="w"
        )
        self.poll_id = root.after(self.POLL_MS, self.poll_messages)

    def start_job(self) -> None:
        if self.worker is not None or self.closing:
            return
        try:
            total = int(self.amount.get())
            if not 1 <= total <= 5000:
                raise ValueError
        except ValueError:
            messagebox.showerror(
                "Dữ liệu chưa hợp lệ", "Nhập số nguyên từ 1 đến 5000.",
                parent=self.root,
            )
            return

        self.job_id += 1
        self.terminal_seen = False
        self.cancel_requested = False
        self.cancel_event = threading.Event()
        self.progress["value"] = 0
        self.status.set("Đang xử lý…")
        self.amount.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")

        self.worker = threading.Thread(
            target=process_batch,
            args=(self.job_id, total, self.messages, self.cancel_event),
            name=f"batch-{self.job_id}",
            daemon=False,
        )
        try:
            self.worker.start()
        except RuntimeError as exc:
            # Nếu không tạo được thread, không giữ UI ở trạng thái đang chạy.
            self.worker = None
            self.cancel_event = None
            self.status.set(f"Không khởi động được tác vụ: {exc}")
            self.set_idle_controls()

    def request_cancel(self) -> None:
        if self.worker is None or self.cancel_event is None:
            return
        self.cancel_requested = True
        self.cancel_event.set()
        self.cancel_button.configure(state="disabled")
        self.status.set("Đã yêu cầu hủy, đang chờ tác vụ dừng an toàn…")

    def handle_message(self, message: Message) -> None:
        if message.job_id != self.job_id:
            return
        if isinstance(message, Progress):
            self.progress["value"] = 100 * message.done / message.total
            if not self.closing and not self.cancel_requested:
                self.status.set(f"Đã xử lý {message.done}/{message.total}")
            return

        self.terminal_seen = True
        self.cancel_button.configure(state="disabled")
        if self.closing:
            return
        if isinstance(message, Succeeded):
            self.progress["value"] = 100
            self.status.set(
                f"Hoàn tất {message.count} bản ghi; tổng kiểm tra = "
                f"{message.checksum}"
            )
        elif isinstance(message, Cancelled):
            self.status.set(f"Đã hủy sau {message.processed} bản ghi")
        elif isinstance(message, Failed):
            self.status.set(f"Tác vụ thất bại: {message.detail}")

    def poll_messages(self) -> None:
        self.poll_id = None
        for _ in range(self.MAX_MESSAGES_PER_TICK):
            try:
                message = self.messages.get_nowait()
            except Empty:
                break
            self.handle_message(message)

        if (
            self.worker is not None
            and not self.worker.is_alive()
            and self.terminal_seen
        ):
            self.worker = None
            self.cancel_event = None
            if not self.closing:
                self.set_idle_controls()

        if self.closing and self.worker is None:
            self.destroy_window()
            return
        self.poll_id = self.root.after(self.POLL_MS, self.poll_messages)

    def set_idle_controls(self) -> None:
        self.amount.configure(state="normal")
        self.start_button.configure(state="normal")
        self.cancel_button.configure(state="disabled")

    def on_close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.amount.configure(state="disabled")
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        if self.worker is None:
            self.destroy_window()
            return
        self.status.set("Đang dừng tác vụ trước khi đóng…")
        if self.cancel_event is not None:
            self.cancel_event.set()
        # Không join(): poll_messages tiếp tục chạy cho đến khi worker thoát.

    def destroy_window(self) -> None:
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
```

### Những gì cần quan sát

Với giá trị mặc định 200, tác vụ mất khoảng vài giây tùy lịch chạy của hệ điều hành. Trong thời gian đó vẫn có thể di chuyển, thay đổi kích thước cửa sổ và bấm Hủy. Giá trị tổng kiểm tra khi chạy đủ 200 bản ghi là **2.686.700**, theo công thức `n * (n + 1) * (2 * n + 1) // 6`.

Không có thao tác ghi bản ghi thật trong ví dụ. Con số “đã xử lý” khi hủy chỉ mô tả công việc mô phỏng đã hoàn thành, không hàm ý một transaction cơ sở dữ liệu đã commit.

Các quyết định chính trong mã:

- `start_job()` lấy giá trị `Entry` trên luồng GUI trước khi tạo worker. Worker chỉ nhận `int`, `Queue`, `Event` và mã lượt chạy.
- `dataclass(frozen=True)` làm thông điệp khó bị sửa nhầm sau khi gửi. Các trường đều là giá trị bất biến; nếu thêm `list` vào dataclass thì `frozen=True` không làm danh sách bên trong bất biến.
- `cancel.wait(0.025)` vừa mô phỏng chờ, vừa giúp tác vụ đáp ứng nhanh với yêu cầu hủy. Trong công việc thực tế, thay nó bằng thao tác có timeout hoặc các bước xử lý có điểm kiểm tra hủy.
- Worker gửi tiến độ tối đa khoảng 10 lần mỗi giây, cộng thông điệp cuối. Đối với mô phỏng này, tần suất sản xuất thông điệp thấp hơn nhiều khả năng đọc của GUI.
- `get_nowait()` không chờ thông điệp; `Empty` chỉ có nghĩa là hiện tại chưa có gì để đọc. Đây không phải lỗi tác vụ.
- Callback đọc tối đa 80 thông điệp rồi trả quyền về `mainloop()`. Nó không cố lấy cho đến khi mọi worker ngừng gửi.
- Nút Bắt đầu bị khóa, và điều kiện `self.worker is not None` còn chặn cả lời gọi lại từ mã chương trình. Chỉ khóa nút mà không có điều kiện kiểm tra trạng thái thì chưa phải bảo vệ đầy đủ.
- Thread không phải daemon. Cửa sổ giữ vòng lặp sự kiện hoạt động trong lúc yêu cầu worker dừng, thay vì đóng ngay rồi bỏ lại công việc đang chạy.

`root.after(50, self.poll_messages)` không hứa callback chạy chính xác sau 50 ms; đó là thời gian chờ tối thiểu trước khi callback có thể được xử lý. Nếu một callback khác chặn GUI, cả việc đọc queue cũng bị trễ. Vì vậy, mọi callback GUI, bao gồm cả `handle_message()`, vẫn phải ngắn.

**Nhánh biên của sản phẩm mẫu:** đầu vào `0`, `5001` hoặc `abc` bị từ chối trước khi tạo thread; với `1`, kết quả đúng là một bản ghi, tổng kiểm tra `1`. Nếu worker phát sinh ngoại lệ thuộc `Exception`, nó ghi traceback để chẩn đoán và gửi `Failed`; GUI không bật Bắt đầu cho đến khi nhận thông điệp đó và xác nhận thread đã thoát. Nếu Hủy đến sau khi `Succeeded` đã được gửi, giữ kết quả thành công thay vì gán nhầm thành đã hủy.

## 5. Hủy và đóng cửa sổ là hai phần của cùng một vòng đời

### Hủy hợp tác, không giết thread

`Event.set()` không ngắt lời gọi mạng, không làm rollback dữ liệu và không cưỡng chế dừng mã Python tại vị trí bất kỳ. Worker phải kiểm tra tín hiệu tại những điểm có thể dừng an toàn.

Ví dụ khi thay mô phỏng bằng việc nhập dữ liệu:

1. Kiểm tra hủy trước khi mở một đợt xử lý mới.
2. Thực hiện một đợt nhỏ với timeout hợp lý cho các thao tác có thể chặn.
3. Hoàn tất hoặc rollback transaction của đợt đó theo chính sách đã chọn.
4. Kiểm tra hủy trước đợt kế tiếp.
5. Đóng tài nguyên trong `finally` hoặc context manager, rồi gửi kết quả kết thúc.

Nếu mỗi lời gọi mạng có thể chờ rất lâu mà không có timeout, việc thêm `Event` không tự làm nút Hủy phản hồi nhanh. Độ trễ hủy bị giới hạn bởi bước không thể ngắt đang chạy, cộng thời gian dọn dẹp. Timeout của thư viện cũng cần được hiểu đúng: timeout kết nối hoặc đọc không nhất thiết là hạn chót cho toàn bộ tác vụ.

Hủy cũng có cuộc đua với hoàn tất: người dùng có thể bấm Hủy sau khi worker đã xếp `Succeeded` vào queue nhưng trước lúc GUI đọc thông điệp đó. Trong trường hợp này, giao diện cuối cùng báo thành công là hợp lý. “Đã yêu cầu hủy” và “Đã hủy” là hai trạng thái khác nhau; không hứa hủy thành công chỉ vì đã gọi `set()`.

### Không phá cửa sổ trước khi xử lý xong vòng đời

Khi nhận `WM_DELETE_WINDOW`, ứng dụng mẫu:

1. Đánh dấu `closing` để không nhận tác vụ mới.
2. Vô hiệu hóa các nút và gửi tín hiệu hủy.
3. Giữ `mainloop()` cùng bộ đọc queue tiếp tục hoạt động.
4. Chờ worker kết thúc bằng việc kiểm tra `is_alive()` trong các lượt poll, không gọi `join()` chặn GUI.
5. Hủy callback `after()` còn được hẹn trước khi gọi `destroy()`.

Worker không đụng tới Tkinter nên không thể cập nhật widget sau khi widget bị phá. Việc vẫn giữ cửa sổ mở cho tới khi thread thoát còn giúp người dùng hiểu ứng dụng đang dọn dẹp, thay vì tưởng chương trình đã thoát trong khi tiến trình vẫn chạy nền.

Mẫu dựa trên giả định worker hợp tác và mỗi bước chặn có thời gian hữu hạn. Nếu một thư viện bị treo vô hạn, cửa sổ sẽ tiếp tục chờ. Khi yêu cầu sản phẩm cần dừng cưỡng chế sau một hạn chót, cần một thiết kế cô lập phù hợp, thường là process riêng và quy tắc khôi phục dữ liệu. Python không cung cấp cách giết một thread tùy ý một cách an toàn. Đặt `daemon=True` chỉ để chương trình tắt nhanh có thể làm gián đoạn ghi tệp hoặc bỏ qua dọn dẹp tài nguyên.

## 6. Tránh để hàng đợi trở thành điểm nghẽn mới

Chuyển công việc sang thread chỉ giải quyết một nửa vấn đề. Nếu worker gửi hàng trăm nghìn thông điệp hoặc gửi kết quả khiến GUI phải dựng ngay hàng trăm nghìn dòng widget, cửa sổ vẫn có thể đứng.

### Giới hạn lượng dữ liệu, không chỉ số lần poll

Ví dụ dùng queue không giới hạn, nhưng tự hạn chế tốc độ báo tiến độ và chỉ gửi một kết quả nhỏ. Đây là lựa chọn minh họa có chủ đích, không phải khuyến nghị giữ queue vô hạn cho mọi ứng dụng.

Trong hệ thống lớn hơn, có thể:

- Gộp tiến độ: chỉ giữ giá trị mới nhất thay vì bắt GUI hiển thị mọi bước trung gian.
- Tách kênh tiến độ có thể bỏ bớt khỏi kênh kết quả kết thúc không được đánh mất.
- Gửi các lô dữ liệu nhỏ để GUI chèn dần vào bảng bằng `after()`.
- Gửi đường dẫn tệp kết quả hoặc mã định danh thay vì chuyển một tập dữ liệu khổng lồ sang lớp giao diện. Quyền sở hữu và thời điểm xóa tệp phải rõ ràng.
- Đặt giới hạn thời gian xử lý cho một lượt poll bên cạnh giới hạn số thông điệp, đặc biệt nếu chi phí xử lý mỗi thông điệp không đồng đều.

Nếu dùng `Queue(maxsize=100)`, `put()` có thể chặn worker khi queue đầy. Đó là cơ chế tạo áp lực ngược, nhưng cũng gây kẹt khi GUI ngừng đọc queue trong lúc đóng cửa sổ. Phải thiết kế cả phía gửi, chẳng hạn `put(message, timeout=0.1)` cùng việc bắt `Full` và kiểm tra tín hiệu dừng, đồng thời bảo đảm kết quả kết thúc không bị làm mất. Không sao chép nguyên worker của ví dụ rồi đổi queue sang có giới hạn mà bỏ qua điều kiện này.

Không dùng `Queue.empty()` để quyết định bước tiếp theo có chắc lấy được dữ liệu hay không: trạng thái có thể thay đổi giữa lúc kiểm tra và lúc lấy. Dùng `get_nowait()` và bắt `Empty` ngay tại thao tác cần thực hiện. Cũng không dùng `qsize()` làm điều kiện đồng bộ hóa chính xác.

### Công việc xử lý kết quả cũng có thể dài

Đưa 50.000 bản ghi vào `Treeview` trong một callback có thể làm GUI đứng dù bước tải dữ liệu đã chạy nền đúng cách. Có thể giữ dữ liệu trong mô hình Python, phân trang hoặc chèn từng đợt nhỏ. Với ảnh, worker có thể đọc và chuẩn bị dữ liệu ảnh bằng thư viện phù hợp, nhưng việc tạo/cập nhật đối tượng ảnh gắn với Tk phải được thực hiện trên luồng GUI.

## 7. Chọn worker đúng với loại công việc

| Công việc | Hướng lựa chọn | Lưu ý |
|---|---|---|
| Đọc tệp, chờ API, truy vấn cơ sở dữ liệu | Thread thường phù hợp | Đặt timeout, giới hạn đồng thời và dọn tài nguyên |
| Vài bước cực ngắn, chia nhỏ được | `after()` thực hiện từng lát | Không để một lát chặn lâu hoặc chứa I/O không kiểm soát |
| Tính toán Python thuần nặng | Cân nhắc process | Với CPython dùng GIL thông thường, thread không tạo song song CPU cho mã Python thuần |
| Tính toán qua thư viện native có giải phóng GIL | Đo đạc trước khi chọn | Thread có thể hữu ích; kiểm tra an toàn luồng và cách thư viện dùng tài nguyên |

Thread giúp tách thời gian chờ khỏi event loop. Nó không phải lời hứa tăng tốc, và một worker CPU nặng vẫn có thể làm GUI kém mượt vì tranh chấp CPU/GIL. Khi chuyển sang `multiprocessing` hoặc `ProcessPoolExecutor`, các thông điệp vẫn nên là dữ liệu đơn giản có thể tuần tự hóa; không truyền widget, connection hay lock không phù hợp qua process. Cần chọn cơ chế queue, hủy và khởi động process tương ứng, không thay tên lớp một cách máy móc. Giữ khối `if __name__ == "__main__":` khi tổ chức điểm vào ứng dụng.

Nếu dùng `ThreadPoolExecutor`, lưu ý callback hoàn tất của `Future` không phải cam kết chạy trên luồng GUI. Callback ấy chỉ nên đưa kết quả vào queue; GUI vẫn nhận dữ liệu qua bộ poll. Việc gọi `result()` từ callback GUI chỉ an toàn về mặt chờ đợi khi đã biết future hoàn tất, nhưng vẫn phải xử lý ngoại lệ và tránh xử lý kết quả quá nặng tại đó.

Khi tích hợp tài nguyên thật:

- Connection/cursor cơ sở dữ liệu nên được tạo, dùng và đóng trong worker theo quy định của driver. Không mặc định rằng connection tạo ở GUI dùng được ở thread khác.
- HTTP client có thể có hoặc không có cam kết an toàn luồng. Kiểm tra tài liệu của client; tránh chia sẻ session mutable nếu không có hợp đồng rõ ràng.
- Ghi tệp cần chính sách khi bị hủy: giữ tệp một phần, xóa tệp tạm hay hoàn tất rồi thay thế tệp đích. “Hủy” không đồng nghĩa với khôi phục tự động.
- Thông báo lỗi cho người dùng nên ngắn và hữu ích. Log kỹ thuật cần loại bỏ token, mật khẩu, dữ liệu cá nhân và câu truy vấn nhạy cảm. Việc in traceback trong ví dụ phục vụ học tập, không phải chính sách log mặc định cho bản phát hành.

## 8. Tự kiểm chứng ứng dụng

Không chỉ kiểm tra đường chạy thành công. Dùng các tình huống sau để đối chiếu hành vi của ứng dụng:

| Tình huống | Kết quả mong đợi |
|---|---|
| Nhập `abc`, `0` hoặc `5001` | Báo dữ liệu không hợp lệ; không tạo worker |
| Chạy 200 bản ghi tới cuối | GUI vẫn nhận thao tác; kết quả là 200 bản ghi và tổng 2.686.700 |
| Bấm Bắt đầu liên tục | Chỉ một worker được tạo; không có kết quả trộn giữa các lượt |
| Bấm Hủy giữa chừng | Hiện yêu cầu hủy trước, sau đó mới xác nhận số bản ghi đã xử lý |
| Hủy sát lúc hoàn tất | Có thể báo thành công nếu tác vụ đã xong; không coi đó là lỗi tự thân |
| Chạy lại sau khi hủy | Dùng `Event` mới, tiến độ đặt lại; không bị trạng thái hủy cũ tác động |
| Đóng cửa sổ lúc đang chạy | Cửa sổ còn phản hồi trong lúc dừng; tiến trình thoát sau khi worker kết thúc |
| Đóng khi không có tác vụ | Hủy lịch poll rồi đóng ngay |

Để luyện nhánh lỗi, tạm thêm `raise RuntimeError("Lỗi mô phỏng tại bản ghi 40")` trong worker khi `number == 40`. GUI phải hiển thị thất bại, bật lại khả năng chạy mới và không đứng. Bỏ dòng gây lỗi sau khi kiểm tra. Không cố tình gây lỗi Tkinter từ worker để mô phỏng lỗi nghiệp vụ.

Để kiểm tra logic mà không cần mở cửa sổ, tách phần tính toán thành hàm độc lập và gọi worker với queue, event cùng dữ liệu thử. Có thể kiểm tra các tính chất: tiến độ không giảm, không vượt tổng; chỉ có một thông điệp kết thúc; có kết quả đúng khi chạy đủ; và dừng được khi event đã đặt. Những kiểm tra đó không thay thế việc kiểm tra GUI thực tế, đặc biệt cho thao tác đóng cửa sổ và độ mượt khi hàng đợi có nhiều dữ liệu.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Worker gọi `status.set()`, `Label.config()` hoặc `root.after()` | Trộn quyền sở hữu Tkinter, dễ gặp lỗi phụ thuộc Tcl/Tk và thời điểm đóng cửa sổ | Worker chỉ `put()` dữ liệu; chuyển toàn bộ cập nhật widget và đăng ký `after()` về callback GUI |
| GUI gọi `join()` hoặc `future.result()` khi tác vụ chưa xong | Luồng GUI bị chặn, nên không vẽ lại hay tiếp nhận Hủy | Gọi `start()` rồi trả về; poll queue và `is_alive()` bằng `after()` thay vì chờ đồng bộ |
| Dùng `if not queue.empty(): queue.get()` làm bảo đảm không chặn | Kiểm tra và lấy là hai bước riêng; trạng thái có thể đổi giữa hai bước | Dùng `get_nowait()` trong `try/except Empty`; xem `Empty` là hết đợt đọc hiện tại |
| Gửi tiến độ sau mọi bản ghi và đọc queue đến khi rỗng | Tốc độ gửi có thể vượt tốc độ xử lý, làm tăng bộ nhớ và chiếm event loop | Giới hạn tần suất gửi như mốc `0.1` giây trong mẫu; giới hạn mỗi lượt đọc, gộp tiến độ khi cần nhưng giữ thông điệp kết thúc |
| Chạy lại bằng chính `Event` đã được đặt ở lượt trước | Worker mới nhìn thấy yêu cầu hủy cũ và dừng ngay | Tạo `threading.Event()` mới trong mỗi `start_job()`; không xóa tín hiệu của worker vẫn đang chạy |
| Gọi `destroy()` ngay khi người dùng đóng lúc worker còn chạy | Vòng đời bị bỏ dở; thread không daemon có thể giữ tiến trình sống mà không còn GUI | Đặt `closing`, khóa thao tác mới, gửi yêu cầu hủy, tiếp tục poll đến khi đã có kết thúc và thread thoát rồi hủy lịch và đóng |
| Bắt lỗi trong worker rồi chỉ in ra terminal hoặc bỏ qua | GUI không nhận thông điệp kết thúc, có thể giữ nút Bắt đầu bị khóa mãi | Gửi một `Failed` theo giao thức; dọn tài nguyên bằng `finally` hoặc context manager, giữ chi tiết nhạy cảm ngoài thông báo GUI |

## Bài thực hành

1. **Kiểm thử kết quả không mở GUI.** Dùng `process_batch()` của `queue_gui.py`, `job_id=11`, `total=3`, một `Queue` mới và `Event` chưa đặt. Viết một kiểm thử gọi worker trực tiếp rồi lấy hết thông điệp bằng `get_nowait()`. Đầu ra cần kiểm chứng: tổng kiểm tra `14`, đúng một thông điệp kết thúc thuộc lượt `11`, tiến độ cuối là `3/3` và mọi tiến độ nằm trong giới hạn.
2. **Hủy trước khi bắt đầu.** Với `job_id=12`, `total=100`, đặt `Event` trước khi gọi worker và dùng queue riêng. Viết kiểm thử chứng minh đầu ra chỉ có `Cancelled(12, 0)`, không có tiến độ hoặc thành công. Giải thích vì sao không cần dựng cửa sổ để kiểm tra nhánh này.
3. **Thông điệp cũ và thời điểm mở khóa.** Giả sử GUI đang chạy lượt `20`, tổng `100`, thanh tiến độ bắt đầu ở `0`. Queue lần lượt chứa `Progress(19, 90, 100)`, `Failed(19, "Lỗi lượt cũ")`, `Progress(20, 40, 100)`, `Succeeded(20, 100, 338350)`. Ở lần poll đọc hết bốn thông điệp, thread vẫn còn sống; lần poll kế tiếp thread đã thoát. Lập bảng trạng thái sau từng thông điệp và sau mỗi lần poll: tiến độ, `terminal_seen`, quyền bấm Bắt đầu và việc giữ hay xóa tham chiếu worker. Yêu cầu kết quả cũ không làm đổi giao diện hiện tại.
4. **Tổng hợp: thống kê dòng nhiều tệp.** Thay phép cộng bình phương bằng đọc nhiều tệp UTF-8. GUI chọn danh sách đường dẫn trước khi bắt đầu, worker chỉ nhận bản chụp danh sách. Dữ liệu thử theo thứ tự: `a.txt` chứa `a\nb\nc\n`, `b.txt` chứa `x\ny`, và `missing.txt` không tồn tại. Chọn chính sách ghi nhận lỗi từng tệp rồi tiếp tục; đầu ra khi không hủy phải có `attempted=3`, `succeeded=2`, `total_lines=5` và một lỗi gắn với `missing.txt`. Thiết kế thông điệp kết thúc riêng mang báo cáo này, cập nhật handler GUI, gửi tiến độ theo số tệp đã thử và giữ hành vi hủy/đóng như mẫu. Với tệp rất lớn, kiểm tra hủy trong quá trình đọc, không chỉ giữa hai tệp; không tính số dòng dở dang của tệp đang đọc vào tổng tệp đã thành công.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

**1. Kết quả thành công.** Có thể đặt kiểm thử sau trong tệp kiểm thử riêng. Import `queue_gui` không tạo cửa sổ vì điểm vào đã được bảo vệ bằng `if __name__ == "__main__":`.

```python
from queue import Empty, Queue
import threading

from queue_gui import Cancelled, Failed, Progress, Succeeded, process_batch


def test_small_batch():
    messages = Queue()
    process_batch(11, 3, messages, threading.Event())
    received = []
    while True:
        try:
            received.append(messages.get_nowait())
        except Empty:
            break

    terminal = [
        m for m in received if isinstance(m, (Succeeded, Cancelled, Failed))
    ]
    progress = [m for m in received if isinstance(m, Progress)]
    assert terminal == [Succeeded(11, 3, 14)]
    assert received[-1] == terminal[0]
    assert all(m.job_id == 11 for m in received)
    assert progress[-1] == Progress(11, 3, 3)
    assert all(0 <= m.done <= m.total == 3 for m in progress)
    assert [m.done for m in progress] == sorted(m.done for m in progress)
```

Không kiểm tra cứng số lượng thông điệp tiến độ vì lịch chạy có thể thay đổi. Chỉ yêu cầu tiến độ cuối, giới hạn và tính không giảm; `1² + 2² + 3² = 14` kiểm chứng kết quả độc lập với giao diện. Gọi trực tiếp làm kiểm thử đợi một tác vụ rất nhỏ, không phải khuyến nghị làm vậy trong callback GUI. Môi trường import vẫn cần có thành phần Tkinter, dù không cần mở cửa sổ.

**2. Hủy trước khi chạy.** Dùng queue và event mới, không tái sử dụng dữ liệu của bài 1:

```python
def test_cancel_before_start():
    messages = Queue()
    cancel = threading.Event()
    cancel.set()
    process_batch(12, 100, messages, cancel)
    assert messages.get_nowait() == Cancelled(12, 0)
    try:
        messages.get_nowait()
    except Empty:
        pass
    else:
        raise AssertionError("Có thông điệp thừa sau khi hủy")
```

Đoạn kiểm thử dùng cùng các import ở đáp án 1. Lần `cancel.wait()` đầu tiên trả về ngay khi event đã được đặt, nên worker gửi `Cancelled` trước khi cộng số đầu tiên. Nhánh này chỉ phụ thuộc dữ liệu Python và giao thức, không phụ thuộc widget; kiểm thử không chứng minh được độ mượt của cửa sổ thực tế.

**3. Lọc lượt và vòng đời.** Giả sử `terminal_seen=False` ban đầu và Bắt đầu đang bị khóa:

| Thời điểm | Tiến độ | `terminal_seen` | Bắt đầu | Tham chiếu worker |
|---|---|---|---|---|
| Sau `Progress` của lượt 19 | `0%` | `False` | Khóa | Giữ |
| Sau `Failed` của lượt 19 | `0%` | `False` | Khóa | Giữ |
| Sau `Progress` của lượt 20 | `40%` | `False` | Khóa | Giữ |
| Sau `Succeeded` của lượt 20 | `100%` | `True` | Khóa | Giữ |
| Cuối poll thứ nhất, thread còn sống | `100%` | `True` | Khóa | Giữ |
| Cuối poll thứ hai, thread đã thoát | `100%` | `True` | Mở | Đặt về `None` |

`job_id` bị kiểm tra trước cả tiến độ và kết thúc nên lỗi cũ không kết thúc nhầm lượt mới. Nhận `Succeeded` chỉ chứng minh worker đã gửi kết quả; kết hợp thêm `not is_alive()` mới cho phép mở khóa. Tổng `338350` đúng với công thức tổng bình phương đến `100`.

**4. Báo cáo đọc tệp.** Một thiết kế phù hợp là thêm dataclass bất biến `FilesSucceeded(job_id, attempted, succeeded, total_lines, errors)`, trong đó `errors` là tuple các cặp `(path, loại_lỗi)`. Mở rộng kiểu `Message` và nhánh xử lý kết thúc của GUI để nhận `FilesSucceeded`; giữ `Failed` cho lỗi bất ngờ làm hỏng toàn lượt. Không dùng `Succeeded.checksum` để nhét tổng dòng vì tên trường sẽ làm sai hợp đồng dữ liệu.

Thuật toán gợi ý:

1. Nhận `tuple` đường dẫn đã chụp ở GUI. Nếu không có tệp, GUI từ chối trước khi tạo worker để không phát sinh phép chia cho `0` khi tính tiến độ.
2. Đặt `attempted`, `succeeded`, `total_lines` về `0`, dùng danh sách lỗi nội bộ. Trước mỗi tệp và trong mỗi vòng đọc dòng, kiểm tra event. Nếu đã hủy, gửi `Cancelled(job_id, succeeded)` rồi trả về; với biến thể này, GUI phải ghi rõ đơn vị là **tệp hoàn tất**, không phải bản ghi.
3. Mở tệp bằng `with open(path, encoding="utf-8") as stream`; đếm bằng `for line in stream` vào biến cục bộ của tệp. Cả dòng cuối không có ký tự xuống dòng cũng được tính một dòng, nên hai tệp mẫu có `3` và `2` dòng.
4. Khi đọc hết tệp, kiểm tra hủy trước khi cộng số dòng cục bộ vào tổng và tăng `succeeded`. Bắt riêng `OSError` và `UnicodeError` cho lỗi từng tệp, lưu đường dẫn cùng loại lỗi rồi tiếp tục. Context manager đóng tệp cả khi hủy hoặc lỗi; số dòng đã đọc dở không được nhập vào tổng.
5. Sau mỗi tệp thành công hoặc lỗi, tăng `attempted`, gửi tiến độ `attempted/len(paths)` với giới hạn tần suất. Bảo đảm có tiến độ cuối nếu chạy hết danh sách. Sau vòng lặp, kiểm tra hủy lần cuối; gửi đúng một trong `Cancelled` hoặc `FilesSucceeded`. Lỗi ngoài chính sách từng tệp đi vào nhánh `Failed` như mẫu.

Kết quả không hủy là báo cáo `attempted=3`, `succeeded=2`, `total_lines=5`, `errors=(("missing.txt", "FileNotFoundError"),)`. Đây là hoàn tất **có lỗi từng tệp**, không phải thất bại toàn lượt; GUI cần hiển thị cả số tệp lỗi. Khi hủy, `attempted` không nhất thiết bằng số tệp đã đọc thành công, và báo cáo cuối thành công không được gửi thêm. Nếu sản phẩm cần báo cáo chi tiết lúc hủy, bổ sung một kiểu thông điệp hủy có các trường báo cáo thay vì diễn giải quá tải trường `processed`.

Kiểm tra thêm tệp rỗng, UTF-8 không hợp lệ, hủy giữa một tệp lớn và đóng cửa sổ lúc đang đọc. Kiểm tra event mỗi dòng không ngắt được một lời gọi đọc đang chặn trên ổ mạng; giới hạn hủy vẫn phụ thuộc đặc tính nguồn I/O như đã phân tích ở mục 5.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao đưa `expensive_function` vào `root.after(0, expensive_function)` không tự chuyển nó sang worker?
2. `Queue` bảo vệ thao tác đưa/lấy thông điệp. Vì sao worker vẫn không nên sửa một danh sách sau khi đã gửi danh sách đó?
3. Tại sao `Event.set()` chưa đủ để GUI báo “Đã hủy”, nhất là khi hủy sát lúc hoàn tất?
4. Vì sao điều kiện mở lượt mới cần cả thông điệp kết thúc lẫn thread đã thoát, thay vì chỉ kiểm tra một trong hai?
5. Đặt `Queue(maxsize=1)` để tiết kiệm bộ nhớ có thể gây kẹt khi đóng cửa sổ như thế nào?
6. Khi công việc là tính toán Python thuần nặng trên CPython có GIL, thread giúp gì và không bảo đảm điều gì?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `after()` đăng ký callback cho vòng lặp sự kiện Tkinter, không tạo thread. Khi đến lượt chạy, hàm vẫn chiếm luồng GUI; chỉ phù hợp nếu chia công việc thành các lát ngắn không chặn.
2. Queue đồng bộ hóa việc chuyển tham chiếu, không sao chép sâu dữ liệu được gửi. Nếu worker tiếp tục sửa danh sách, GUI có thể thấy dữ liệu thay đổi ngoài giao thức; gửi tuple của các giá trị bất biến hoặc bản chụp rồi không sửa tiếp.
3. Event chỉ là yêu cầu hợp tác. Worker có thể đang trong bước I/O chưa kết thúc, hoặc đã gửi `Succeeded` trước khi yêu cầu hủy đến. GUI chỉ báo hủy khi nhận thông điệp `Cancelled` thuộc lượt hiện tại.
4. Thread đã thoát không có nghĩa GUI đã đọc kết quả còn nằm trong queue. Ngược lại, thông điệp kết thúc có thể được gửi trước khi thread hoàn toàn thoát. Kiểm tra cả hai tránh bỏ kết quả hoặc cho phép chồng vòng đời tác vụ.
5. `put()` có thể chờ vô hạn khi queue đầy; nếu GUI ngừng poll rồi chờ worker thoát, hai phía chờ nhau. Phải duy trì việc đọc trong lúc đóng, dùng chiến lược gửi có timeout/hủy và thiết kế kênh kết thúc không bị đánh mất; chỉ đổi `maxsize` là chưa đủ.
6. Thread tách việc dài khỏi callback và đặc biệt hữu ích cho chờ I/O, nhưng không bảo đảm tăng tốc CPU hoặc GUI luôn mượt. Với mã Python thuần bị GIL chi phối, cân nhắc process và đo đạc, đồng thời thiết kế lại queue/hủy theo cơ chế liên tiến trình.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận worker không đọc widget, đặt biến Tkinter, gọi `after()` hay mở hộp thoại.
- [ ] Thử `abc`, `0`, `5001` và xác nhận không tạo worker; thử `1` và `200` cho kết quả đúng.
- [ ] Kiểm tra mỗi lượt chạy có `job_id` và `Event` mới; thông điệp cũ không đổi tiến độ hoặc trạng thái kết thúc hiện tại.
- [ ] Bấm Bắt đầu liên tiếp và xác nhận tối đa một worker được phép hoạt động trong mẫu này.
- [ ] Rà callback GUI để không có `join()`, chờ queue, chờ future chưa xong hoặc xử lý kết quả dài không chia lô.
- [ ] Xác nhận có giới hạn gửi tiến độ và giới hạn đọc mỗi lượt; thử tải tăng để quan sát backlog và độ phản hồi.
- [ ] Kiểm chứng mỗi nhánh worker gửi đúng một thông điệp kết thúc; ngoại lệ không làm GUI chờ mãi.
- [ ] Thử hủy giữa chừng, hủy sát hoàn tất và chạy lại; giao diện phân biệt yêu cầu hủy với kết quả hủy thực tế.
- [ ] Đóng cửa sổ khi rảnh và khi đang chạy; xác nhận lịch poll được hủy trước khi phá cửa sổ và tiến trình không còn worker bị bỏ lại.
- [ ] Khi tích hợp I/O thật, kiểm tra timeout, dọn tài nguyên, chính sách dữ liệu dở dang và loại bỏ thông tin nhạy cảm khỏi lỗi/log.

## Ghi nhớ

Nguyên tắc mang sang ứng dụng thực tế là: **worker làm việc, queue chở dữ liệu, GUI quyết định cách hiển thị**. Khi cả xử lý kết quả, yêu cầu hủy và đóng cửa sổ đều theo cùng quy tắc sở hữu luồng, ứng dụng dễ mở rộng hơn mà không phải đổi sự ổn định lấy một cửa sổ có vẻ chạy nhanh.

## Tài liệu tham khảo

- [Python: Tkinter và mô hình luồng](https://docs.python.org/3/library/tkinter.html#threading-model). Tra cứu quan hệ giữa Python thread, Tcl interpreter, vòng lặp sự kiện và các giới hạn của lời gọi Tkinter từ luồng khác.
- [Python: queue — hàng đợi đồng bộ giữa các luồng](https://docs.python.org/3/library/queue.html). Tra cứu `Queue`, `get_nowait()`, `Empty`, hành vi queue có giới hạn và giới hạn của `empty()`/`qsize()`.
- [Python: threading — Thread và Event](https://docs.python.org/3/library/threading.html). Tra cứu `start()`, `is_alive()`, `join()`, daemon thread, tín hiệu `Event` và ảnh hưởng của GIL đến lựa chọn worker.
- [Tcl/Tk: lệnh after](https://www.tcl-lang.org/man/tcl8.6/TclCmd/after.htm). Tra cứu cách đăng ký/hủy callback theo lịch và quan hệ của chúng với vòng lặp sự kiện Tcl/Tk.
