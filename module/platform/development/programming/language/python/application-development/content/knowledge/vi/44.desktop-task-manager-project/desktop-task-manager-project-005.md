# Hiển thị tiến độ, hủy tác vụ an toàn và dọn worker khi đóng cửa sổ

> **Trọng tâm bài học:** thiết kế một giao thức tiến độ và kết thúc cho tác vụ nền của ứng dụng desktop, để UI vẫn phản hồi khi xử lý, hủy hoặc đóng cửa sổ. **Nguyên tắc cốt lõi:** yêu cầu hủy không phải kết quả đã hủy; chỉ hoàn tất vòng đời sau khi worker dọn tài nguyên, kết thúc và được thu hồi, rồi mới hủy lịch và cửa sổ.

## Mục tiêu học tập

- Phân biệt yêu cầu hủy, thông điệp kết thúc và thời điểm worker thực sự hết sống.
- Thiết kế thông điệp tiến độ có `run_id`, số đơn vị đã hoàn thành và trạng thái cuối không bị ghi đè.
- Áp dụng `Event`, hàng đợi và `after` để tách công việc nền khỏi mọi lời gọi Tk.
- Lần theo quy trình đóng cửa sổ, chỉ ra thứ tự dọn tài nguyên, thu hồi thread và hủy callback.
- Đối chiếu các chuỗi sự kiện giả định để nhận ra cuộc đua, đầu vào rỗng và yêu cầu hủy đến muộn bằng đọc mã.

Trong chương **Dự án quản lý công việc desktop** của **PYTHON_APPLICATION_DEVELOPMENT**, một thao tác như tổng hợp danh sách công việc có thể lâu hơn một lần xử lý sự kiện giao diện. Người dùng cần biết ứng dụng đang làm đến đâu, yêu cầu dừng được, và đóng cửa sổ mà không để luồng nền tiếp tục ngoài ý muốn.

Bài này xây dựng cơ chế vòng đời cho **ứng dụng desktop do mình sở hữu**, chỉ dùng danh sách công việc giả lập trong bộ nhớ. Đây không phải công cụ quản lý hay kết thúc tiến trình của hệ điều hành. Ví dụ không truy cập mạng, không sửa tệp của người dùng và không cần cơ sở dữ liệu. Các chuỗi sự kiện bên dưới là dự kiến để phân tích thiết kế, không phải nhật ký đã chạy hay kết quả kiểm thử giao diện.

Mục tiêu là nối kiến thức Python về hàm, ngoại lệ, luồng và quản lý tài nguyên thành một phần ứng dụng có thể bảo trì. Cùng cách phân chia trách nhiệm này cũng hữu ích khi xây dựng công cụ dòng lệnh, lớp dịch vụ hoặc tác vụ nền trong một ứng dụng Python lớn hơn; cơ chế cập nhật UI ở đây vẫn riêng cho Tkinter.

## 1. Hợp đồng của một tác vụ nền

Sau bài học, cần giải thích và thể hiện được bốn điều:

- Tiến độ phản ánh **đơn vị công việc đã xong**, không phải số giây đã trôi qua.
- Nút Hủy gửi **yêu cầu hợp tác**; worker tự dừng tại điểm an toàn và trả kết quả cuối cùng.
- Giao diện không chờ worker bằng một lời gọi chặn dài.
- Việc đóng cửa sổ đi theo thứ tự: ngừng nhận việc mới, yêu cầu dừng, chờ worker kết thúc và thu hồi, hủy lịch callback, rồi hủy cửa sổ.

Một thiết kế chỉ đổi nhãn thành “Đã hủy” khi người dùng nhấn nút chưa đáp ứng hợp đồng. Worker có thể vẫn đang chạy hoặc còn giữ tài nguyên. Tương tự, thanh tiến độ đạt 100% chưa tự chứng minh luồng đã kết thúc.

### 1.1. Phân quyền sở hữu rõ ràng

| Thành phần | Được sở hữu và thay đổi | Không nên làm |
| --- | --- | --- |
| Luồng giao diện | Widget, biến Tk, trạng thái hiển thị, lịch `after` | Làm việc lâu, `join()` chặn, đợi hàng đợi có dữ liệu |
| Worker | Bản chụp đầu vào, bộ đệm cục bộ, tính toán từng phần | Cập nhật widget hoặc gọi Tk từ luồng nền |
| `Event` | Cờ yêu cầu hủy dùng chung | Đại diện cho kết quả “đã hủy xong” |
| Hàng đợi thông điệp | Chuyển dữ liệu tiến độ và kết quả về UI | Thay thế việc theo dõi worker còn sống hay không |

Tkinter có cơ chế chuyển một số lời gọi giữa các luồng, nhưng việc đó còn phụ thuộc vòng lặp sự kiện và bản dựng Tcl/Tk. Bài chọn quy ước đơn giản hơn: **mọi lời gọi Tk chỉ ở luồng tạo cửa sổ**. Callback UI phải ngắn để các sự kiện khác còn được xử lý. Xem [mô hình luồng của Tkinter](https://docs.python.org/3/library/tkinter.html#threading-model).

Luồng nền nhận một `tuple` các chuỗi, không nhận trực tiếp danh sách đang bị giao diện chỉnh sửa. Nếu dữ liệu là các đối tượng có thể thay đổi, chỉ bọc danh sách trong `tuple` là chưa đủ; cần bản chụp các trường cần thiết, hoặc một chính sách đồng bộ riêng.

## 2. Máy trạng thái và thời điểm được bắt đầu lại

Với một worker tại một thời điểm, đặt các trạng thái giao diện sau:

| Trạng thái | Ý nghĩa | Bắt đầu | Hủy |
| --- | --- | --- | --- |
| `IDLE` | Chưa có lượt nào | Bật | Tắt |
| `RUNNING` | Worker đang xử lý | Tắt | Bật |
| `CANCELLING` | Đã gửi yêu cầu dừng, chưa có kết luận | Tắt | Tắt |
| `FINISHING` | Đã nhận kết quả cuối, chờ thu hồi luồng | Tắt | Tắt |
| `SUCCEEDED` | Thành công và worker đã được thu hồi | Bật | Tắt |
| `CANCELLED` | Worker đã xác nhận hủy và được thu hồi | Bật | Tắt |
| `FAILED` | Có lỗi và worker đã được thu hồi | Bật | Tắt |
| `CLOSING` | Đang đóng ứng dụng | Tắt | Tắt |

Các chuyển đổi chính:

```text
IDLE / SUCCEEDED / CANCELLED / FAILED
    -> RUNNING
RUNNING -> CANCELLING                 (gửi yêu cầu hủy)
RUNNING / CANCELLING -> FINISHING      (nhận thông điệp kết thúc)
FINISHING -> SUCCEEDED / CANCELLED / FAILED
                                         (luồng đã kết thúc, thu hồi xong)
Bất kỳ trạng thái còn cửa sổ -> CLOSING
CLOSING -> hủy cửa sổ                 (không còn worker do app sở hữu)
```

Sơ đồ dưới nhấn mạnh hai nhánh dùng chung bước thu hồi. Đây là sơ đồ thiết kế tĩnh, không phải chuỗi sự kiện đã quan sát khi chạy ứng dụng.

```mermaid
flowchart TD
    A["IDLE hoặc kết quả lượt trước"] --> B["RUNNING: tạo worker và cờ mới"]
    B -->|Người dùng nhấn Hủy| C["CANCELLING: đặt cờ yêu cầu"]
    B -->|Nhận terminal| D["FINISHING: chờ thread hết sống"]
    C -->|Nhận terminal| D
    D --> E["Thread hết sống: join không chặn và đọc nốt hàng đợi"]
    E --> F{"Đang đóng?"}
    F -->|Không| G["Công bố kết quả và cho phép lượt mới"]
    G --> B
    B -->|Đóng cửa sổ| H["CLOSING: chặn việc mới và đặt cờ"]
    C -->|Đóng cửa sổ| H
    D -->|Đóng cửa sổ| H
    H -->|Worker hết sống| E
    F -->|Có| I["Hủy callback còn chờ rồi hủy UI"]
    A -->|Đóng khi không có worker| I
    G -->|Đóng khi không có worker| I
```

`CLOSING` có ưu tiên cao nhất: một thông điệp thành công đến sau yêu cầu đóng không được bật lại nút Bắt đầu. Nhấn đóng nhiều lần cũng không tạo nhiều quy trình dọn dẹp.

### Ba bất biến cần giữ

1. Khi `worker` chưa được thu hồi, không tạo lượt mới, kể cả khi đã nhận thông điệp kết thúc.
2. Chỉ thông điệp có mã lượt hiện hành mới có thể đổi UI; tiến độ không ghi đè kết quả đã chốt.
3. Sau khi hủy cửa sổ, không còn callback của bộ điều phối được lên lịch và không còn worker thuộc bộ điều phối.

Nhận thông điệp cuối và thấy thread đã chết là hai điều kiện khác nhau. Worker có thể đã gửi thông điệp nhưng chưa trở về khỏi hàm. Ngược lại, UI có thể thấy thread đã chết ngay sau lần đọc hàng đợi rỗng; vì vậy cần đọc hàng đợi lần nữa sau khi xác nhận kết thúc, trước khi kết luận worker không gửi kết quả.

## 3. Định nghĩa tiến độ có ý nghĩa

Với `completed` đơn vị đã xử lý và tổng số `total > 0` đã biết:

```text
phần_trăm = completed / total × 100
0 <= completed <= total
```

Nếu có 40 công việc giả lập và đã tổng hợp xong 12 công việc, tiến độ là 30%. Không tăng `completed` trước khi đơn vị tương ứng hoàn thành. Nếu đơn vị hiện tại gây lỗi, số đếm vẫn là số đơn vị thành công trước nó.

`ttk.Progressbar` có chế độ `determinate` cho công việc biết tổng lượng và `indeterminate` khi chưa biết tổng. Ví dụ dùng `maximum=40`, `value=completed`, không dùng đồng hồ để tự tăng phần trăm. Nếu dùng hoạt ảnh tự động qua `start()`, cần `stop()` khi kết thúc hoặc dọn UI. Xem [Progressbar trong tài liệu ttk](https://docs.python.org/3.13/library/tkinter.ttk.html#progressbar).

Các quy ước bổ sung của ứng dụng:

- Không biết tổng thì hiển thị “Đang chuẩn bị” hoặc số lượng đã xử lý, không bịa phần trăm.
- Đầu vào rỗng là một kết quả hợp lệ “Không có công việc”, không thực hiện phép chia cho 0.
- Khi hủy giữa chừng, giữ số đã làm, không nhảy thanh lên 100% và không đưa về 0 như thể chưa từng chạy.
- Có nhiều pha khác chi phí thì công bố tiến độ từng pha, hoặc trọng số có cơ sở. “Đọc xong 100%” không đồng nghĩa “Lưu kết quả xong”.
- Chỉ công bố thành công sau các bước bắt buộc, kể cả đóng tài nguyên. 100% đơn vị xử lý có thể đi cùng trạng thái “Đang hoàn tất”.

Tiến độ và trạng thái cuối là hai loại thông tin. Một tác vụ có thể đã xử lý 40/40 đơn vị nhưng lỗi ở bước hoàn tất; không được suy ra thành công chỉ từ con số.

## 4. Hủy hợp tác và ranh giới an toàn

UI gọi `cancel_event.set()`. Worker đọc cờ bằng `is_set()` hoặc chờ có giới hạn bằng `wait(timeout)`. `Event.wait()` trả về `True` khi cờ được đặt; nó cho phép khoảng chờ giả lập kết thúc sớm khi có yêu cầu hủy. Luồng không có API công khai để cưỡng bức dừng tùy ý một luồng khác. Tài liệu Python khuyến nghị worker không phải daemon cùng một cơ chế báo dừng như `Event` nếu muốn kết thúc có dọn tài nguyên. Xem [Event](https://docs.python.org/3/library/threading.html#event-objects) và [Thread](https://docs.python.org/3/library/threading.html#thread-objects).

Đặt điểm kiểm tra hủy ở ranh giới của từng đơn vị nhỏ:

```text
kiểm tra hủy
    -> làm trọn một đơn vị có giới hạn
    -> tăng số hoàn thành
    -> gửi tiến độ
    -> kiểm tra hủy trước bước hoàn tất
```

Không cắt ngang một cập nhật dữ liệu đang dang dở. Khi thay tác vụ trong bộ nhớ bằng thao tác có tác dụng phụ, phải xác định trước: phần đã xong được giữ, được hoàn tác, hay chỉ được công bố khi toàn bộ thành công. `Event` tự nó không hoàn tác tệp hay giao dịch.

### 4.1. Hủy là yêu cầu, không phải cam kết thắng cuộc đua

Giả sử worker vừa qua điểm kiểm tra cuối và đang kết thúc thành công. Yêu cầu Hủy đến lúc này có thể quá muộn. UI vẫn hiển thị kết quả `SUCCEEDED` mà worker trả về, thay vì tự ghi đè thành `CANCELLED` vì cờ đang bật.

Quy tắc trong bài: **kết quả cuối do worker quyết định tại đường kết thúc của nó**. UI chỉ hiển thị “Đang yêu cầu hủy” trước khi nhận kết quả. Nếu kết quả là `FAILED`, không che lỗi bằng nhãn “Đã hủy”.

### 4.2. Độ trễ hủy phụ thuộc đoạn không kiểm tra cờ

Độ trễ phản hồi hủy gồm thời gian tới điểm kiểm tra tiếp theo, thời gian dọn tài nguyên và thời gian UI nhận thông điệp. Con số này không phải thời gian `after` đơn thuần. Một lời gọi I/O không có timeout có thể khiến cơ chế hủy hợp tác chờ rất lâu.

Trong ví dụ, mỗi đơn vị có một `Event.wait(0.08)` để mô phỏng chờ, rồi thao tác chuỗi nhỏ. Khoảng chờ có thể được đánh thức bởi yêu cầu hủy; 0,08 giây không phải cam kết thời gian thực. Mã không mô phỏng I/O treo và không cố kết thúc tiến trình nào.

## 5. Giao thức thông điệp giữa worker và UI

Mỗi thông điệp bất biến gồm:

| Trường | Mục đích |
| --- | --- |
| `run_id` | Phân biệt các lượt, không dùng ID hệ điều hành của thread |
| `kind` | `progress`, `succeeded`, `cancelled` hoặc `failed` |
| `completed`, `total` | Số lượng của đúng lượt và đúng đơn vị công việc |
| `detail` | Mô tả ngắn của kết quả cuối |

Worker gửi nhiều thông điệp `progress`, sau đó **một thông điệp kết thúc** trên các đường thoát thông thường: thành công, hủy hợp tác hoặc ngoại lệ ứng dụng được bắt. Thông điệp kết thúc được tạo sau khi thoát khỏi vùng quản lý tài nguyên. Đây là giao thức của ứng dụng, không phải bảo đảm khi tiến trình bị hệ điều hành dừng hoặc môi trường hết tài nguyên nghiêm trọng.

Bài chọn `queue.SimpleQueue`: hàng đợi FIFO không giới hạn, phù hợp trao đổi thông điệp giữa các luồng, không có bộ đếm `task_done()`/`join()` của `Queue`. UI dùng `get_nowait()` và bắt `Empty`, không đợi có dữ liệu. Xem [tài liệu queue](https://docs.python.org/3/library/queue.html).

Ví dụ có đúng 40 đơn vị nên tối đa 40 thông điệp tiến độ và một thông điệp kết thúc mỗi lượt. Với hàng triệu đơn vị, cần giảm tần suất báo hoặc gộp tiến độ mới nhất. Không được làm mất thông điệp kết thúc khi gộp. Nếu thay bằng hàng đợi có giới hạn, `put()` chặn cũng cần chính sách thoát; một worker kẹt khi gửi thông điệp sẽ làm quy trình đóng chờ mãi.

## 6. Sản phẩm mẫu: mã minh họa trọn luồng

**Kịch bản đầu-cuối:** trong ứng dụng quản lý công việc cá nhân do mình sở hữu, người dùng muốn tổng hợp 40 tiêu đề giả lập từ `Công việc giả lập 01` đến `Công việc giả lập 40`. Đầu vào mỗi lượt là bản chụp `tuple` của 40 chuỗi; worker chỉ nối các tiêu đề đã bỏ khoảng trắng hai đầu vào bộ đệm riêng. Sản phẩm dưới đây là mã ứng dụng hoàn chỉnh gồm cửa sổ, thanh tiến độ, hai nút, worker, giao thức thông điệp và quy trình đóng, không phải một hàm rời rạc.

Đường đi bình thường dự kiến là Bắt đầu → tạo lượt và cờ mới → nhận tiến độ 1/40 đến 40/40 → nhận `succeeded` sau khi bộ đệm đóng → thu hồi thread → hiển thị kết quả với 40 mục và bật lại Bắt đầu. Không xuất tệp hay lưu bản tổng hợp; đầu ra người dùng nhận là tiến độ và thông báo kết quả. Nếu nhấn Hủy sau một số mục, đầu ra thay bằng kết luận `cancelled` cùng số đã hoàn thành; nếu hủy đến sau điểm kiểm tra cuối, kết quả vẫn có thể là `succeeded`. Các nhánh này được phân tích tĩnh ở mục 8, không phải kết quả thực thi.

Đoạn dưới là một ví dụ độc lập bằng Python 3.11 trở lên và Tkinter. Máy dùng ví dụ cần Python có hỗ trợ Tcl/Tk và môi trường hiển thị desktop. Mã chỉ minh họa thiết kế bằng dữ liệu tổng hợp trong bộ nhớ; không có thao tác chạy UI hay kiểm thử nào được thực hiện trong tài liệu này.

`StringIO` là bộ đệm văn bản cục bộ. Vùng `with` cho thấy tài nguyên thuộc worker được đóng trước khi công bố kết quả. Không có kết quả một phần nào được lưu ra tệp hoặc công bố cho thành phần khác.

```python
from dataclasses import dataclass
from io import StringIO
from queue import Empty, SimpleQueue
from threading import Event, Thread
import tkinter as tk
from tkinter import ttk


TERMINAL_KINDS = frozenset({"succeeded", "cancelled", "failed"})


@dataclass(frozen=True)
class Message:
    run_id: int
    kind: str
    completed: int
    total: int
    detail: str = ""


class CancelledWork(Exception):
    """Worker quan sát thấy yêu cầu hủy tại ranh giới an toàn."""


def build_summary(
    run_id: int,
    tasks: tuple[str, ...],
    cancel: Event,
    events: SimpleQueue,
) -> None:
    total = len(tasks)
    completed = 0
    kind = "failed"
    detail = "Không có kết quả hợp lệ"

    try:
        with StringIO() as buffer:
            for title in tasks:
                # Chờ giả lập có thể được đánh thức bởi yêu cầu hủy.
                if cancel.wait(0.08):
                    raise CancelledWork

                # Một đơn vị nhỏ, chỉ tác động đến bộ đệm của worker.
                buffer.write(title.strip() + "\n")
                completed += 1
                events.put(Message(run_id, "progress", completed, total))

            if cancel.is_set():
                raise CancelledWork
            size = len(buffer.getvalue())

        # Đến đây buffer đã đóng; không đưa buffer cho luồng UI.
        kind = "succeeded"
        detail = f"Hoàn tất {completed}/{total} mục, {size} ký tự giả lập"
    except CancelledWork:
        kind = "cancelled"
        detail = f"Đã hủy, xử lý xong {completed}/{total} mục"
    except Exception as exc:
        kind = "failed"
        detail = f"Lỗi {type(exc).__name__}: {exc}"

    # Đặt sau vùng with và các nhánh except: dọn cục bộ trước khi báo.
    events.put(Message(run_id, kind, completed, total, detail))


class TaskApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.events = SimpleQueue()
        self.worker: Thread | None = None
        self.cancel_event: Event | None = None
        self.terminal: Message | None = None
        self.run_id = 0
        self.state = "IDLE"
        self.closing = False
        self.destroyed = False
        self.poll_id: str | None = None

        root.title("Tổng hợp công việc giả lập")
        frame = ttk.Frame(root, padding=16)
        frame.grid(sticky="nsew")
        self.status = tk.StringVar(value="Sẵn sàng: 40 công việc giả lập")
        ttk.Label(frame, textvariable=self.status, wraplength=480).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, 12)
        )
        self.bar = ttk.Progressbar(
            frame, mode="determinate", maximum=40, length=480
        )
        self.bar.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.start_button = ttk.Button(
            frame, text="Bắt đầu", command=self.start
        )
        self.start_button.grid(row=2, column=0, sticky="w", pady=(12, 0))
        self.cancel_button = ttk.Button(
            frame, text="Hủy", command=self.request_cancel, state="disabled"
        )
        self.cancel_button.grid(row=2, column=1, sticky="e", pady=(12, 0))

        root.protocol("WM_DELETE_WINDOW", self.request_close)
        self.schedule_poll()

    def start(self) -> None:
        if self.closing or self.worker is not None:
            return

        self.run_id += 1
        tasks = tuple(f"Công việc giả lập {i:02d}" for i in range(1, 41))
        self.cancel_event = Event()  # Cờ mới, không tái dùng cờ của lượt trước.
        self.terminal = None
        self.state = "RUNNING"
        self.bar.configure(maximum=max(1, len(tasks)), value=0)
        self.status.set(f"Đang xử lý: 0/{len(tasks)} mục")
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="normal")
        self.worker = Thread(
            target=build_summary,
            args=(self.run_id, tasks, self.cancel_event, self.events),
            name=f"summary-{self.run_id}",
            daemon=False,
        )
        try:
            self.worker.start()
        except Exception as exc:
            # Chưa khởi động được thì không join đối tượng thread này.
            self.worker = None
            self.cancel_event = None
            self.state = "FAILED"
            self.status.set(f"Không khởi động được worker: {exc}")
            self.start_button.configure(state="normal")
            self.cancel_button.configure(state="disabled")

    def request_cancel(self) -> None:
        if self.closing or self.worker is None or self.terminal is not None:
            return
        if self.state == "CANCELLING":
            return
        self.state = "CANCELLING"
        assert self.cancel_event is not None
        self.cancel_event.set()
        self.cancel_button.configure(state="disabled")
        self.status.set("Đang yêu cầu hủy, chờ worker dọn tài nguyên...")

    def accept_message(self, message: Message) -> None:
        if message.run_id != self.run_id or self.worker is None:
            return
        if self.terminal is not None:
            return  # Không cho tiến độ muộn ghi đè kết quả đã nhận.
        if message.kind == "progress":
            if not self.closing:
                self.bar.configure(value=message.completed)
                if self.state == "RUNNING":
                    self.status.set(
                        f"Đang xử lý: {message.completed}/{message.total} mục"
                    )
        elif message.kind in TERMINAL_KINDS:
            self.terminal = message
            if not self.closing:
                self.state = "FINISHING"
                self.cancel_button.configure(state="disabled")
                self.status.set("Đang thu hồi worker...")

    def drain_messages(self) -> None:
        # Mỗi lượt ví dụ có tối đa 41 thông điệp, thấp hơn ngân sách 100.
        for _ in range(100):
            try:
                message = self.events.get_nowait()
            except Empty:
                break
            self.accept_message(message)

    def schedule_poll(self) -> None:
        if not self.destroyed and self.poll_id is None:
            self.poll_id = self.root.after(50, self.poll)

    def poll(self) -> None:
        self.poll_id = None  # Callback này đang chạy, không còn chờ lịch.
        self.drain_messages()

        if self.worker is not None and not self.worker.is_alive():
            self.worker.join(timeout=0)
            # Worker có thể gửi kết quả giữa lần drain đầu và is_alive().
            self.drain_messages()
            result = self.terminal
            self.worker = None
            self.cancel_event = None

            if self.closing:
                self.destroy_window()
                return

            if result is None:
                self.state = "FAILED"
                self.status.set("Worker kết thúc nhưng thiếu thông điệp cuối")
            else:
                self.state = result.kind.upper()
                self.bar.configure(value=result.completed)
                self.status.set(result.detail)
            self.start_button.configure(state="normal")
            self.cancel_button.configure(state="disabled")

        self.schedule_poll()

    def request_close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.state = "CLOSING"
        self.start_button.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        self.status.set("Đang đóng: chờ worker dọn tài nguyên...")
        if self.cancel_event is not None:
            self.cancel_event.set()
        if self.worker is None:
            self.destroy_window()
        # Nếu còn worker, poll đang được duy trì sẽ thu hồi rồi đóng.

    def destroy_window(self) -> None:
        if self.destroyed:
            return
        if self.worker is not None:
            return  # Chỉ hủy UI sau khi đã thu hồi worker.
        self.destroyed = True
        if self.poll_id is not None:
            self.root.after_cancel(self.poll_id)
            self.poll_id = None
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = TaskApp(root)
    root.mainloop()
```

### 6.1. Những lựa chọn quan trọng trong mã

**Một lượt, một cờ, một thread.** Lượt mới có `run_id` mới và `Event` mới. Không gọi `clear()` trên một cờ mà worker cũ còn quan sát. Nút được vô hiệu hóa để dẫn dắt người dùng, đồng thời `start()` vẫn kiểm tra `self.worker` để bảo vệ quy tắc ở mức logic.

**Worker độc lập với Tk.** Hàm `build_summary()` không nhận `root`, `StringVar` hay widget. Đầu ra là các giá trị trong `Message`, không phải tài nguyên đang mở.

**Dọn tài nguyên trước khi báo kết thúc.** Dù `CancelledWork` được phát sinh trong vòng `with`, bộ đệm vẫn được đóng khi rời vùng đó. Ngoại lệ ứng dụng được chuyển thành `failed`, không chỉ in ở terminal khiến UI đợi mãi. `except Exception` ở biên worker không có nghĩa ứng dụng có thể bảo đảm phục hồi sau mọi lỗi hệ thống; nhánh “thiếu thông điệp cuối” là phòng vệ cho sự vi phạm giao thức.

**Giữ `CANCELLING` cho đến khi có kết luận.** Tiến độ đang nằm trong hàng đợi vẫn có thể đến sau yêu cầu Hủy. Mã cập nhật thanh số nhưng không đổi nhãn “Đang yêu cầu hủy” trở lại “Đang xử lý”.

**Không join khi còn sống.** UI chỉ gọi `join(timeout=0)` sau khi `is_alive()` là `False`. Nếu dùng `join(timeout=...)` với thread đang chạy, giá trị trả về luôn là `None`; không thể dùng nó làm cờ thành công. Xem [hợp đồng của Thread.join](https://docs.python.org/3/library/threading.html#threading.Thread.join).

**Không lẫn hai loại join.** `Thread.join()` chờ một luồng kết thúc, còn `Queue.join()` gắn với bộ đếm tác vụ của `Queue`. Ví dụ dùng `SimpleQueue` để nhận sự kiện nên không có cặp `task_done()` và `join()` hàng đợi. Không cần đợi bộ đếm hàng đợi để biết thread đã chết.

## 7. Đóng cửa sổ là một quy trình bất đồng bộ

Thông thường Tk xử lý `WM_DELETE_WINDOW` bằng cách hủy cửa sổ. Đăng ký `root.protocol("WM_DELETE_WINDOW", self.request_close)` thay đường mặc định đó bằng quy trình của ứng dụng. Xem [wm protocol của Tk](https://www.tcl-lang.org/man/tcl8.6/TkCmd/wm.htm).

Trình tự thiết kế trong bài:

1. Đặt `closing=True` trước, để mọi yêu cầu mới đều bị từ chối.
2. Tắt các nút có thể tạo hoặc thay đổi tác vụ; hiển thị đang đóng.
3. Đặt cờ hủy của worker nếu có.
4. Trả quyền điều khiển ngay cho vòng lặp UI, vẫn giữ lịch đọc thông điệp.
5. Khi worker hết sống, thu hồi đối tượng thread và nhận nốt thông điệp cuối.
6. Hủy callback còn chờ bằng ID đã lưu, sau đó mới `root.destroy()`.

`after(50, callback)` lên lịch một callback rồi trả về; callback chỉ tiếp tục chạy khi vòng lặp sự kiện phục vụ nó. Đây không phải một thread mới và không cam kết chính xác 50 ms. Phải lưu ID để hủy đúng callback đang chờ. Trong ví dụ, `poll_id` được xóa ở đầu `poll()` rồi chỉ lên lịch lại một lần, nên không nhân đôi vòng polling. Xem [ngữ nghĩa after và after cancel](https://www.tcl-lang.org/man/tcl8.6/TclCmd/after.htm).

Không gọi `root.update()` trong một vòng lặp đợi thread. Cách đó có thể đưa ứng dụng vào xử lý sự kiện lồng nhau, khiến các callback khác xen vào giữa một trạng thái đang cập nhật dở. Không dùng `sleep()` ở callback UI để “chờ thêm chút nữa”.

### Nếu worker không chịu kết thúc

Với công việc thực, một thư viện chặn vô hạn có thể làm cửa sổ ở `CLOSING` lâu. Cách xử lý là sửa thiết kế công việc: chia nhỏ phần tính toán, đặt timeout cho thao tác chặn và bảo đảm các đường thoát đều dọn tài nguyên. Có thể hiển thị cảnh báo chờ lâu theo chính sách ứng dụng, nhưng không được tuyên bố đã thu hồi khi `is_alive()` còn đúng.

Ví dụ cố ý không cung cấp nút “ép dừng luồng”. `daemon=True` cũng không thay cho dọn dẹp: nó chỉ cho phép chương trình thoát khi chỉ còn daemon, không bảo đảm hoàn tất vùng quản lý tài nguyên. Không đổi worker sang daemon chỉ để che việc đóng bị chờ.

## 8. Các chuỗi sự kiện dự kiến để đọc thiết kế

Bảng sau là **minh họa tĩnh**, không phải khẳng định đã thao tác trên cửa sổ hay chạy kiểm thử. Chữ `r` biểu diễn cùng một `run_id`; các dòng tiến độ ở giữa được rút gọn.

| Tình huống giả định | Chuỗi sự kiện đáng chú ý | Kết luận đúng của UI |
| --- | --- | --- |
| Hoàn tất bình thường | `progress(r, 1/40)` → … → `progress(r, 40/40)` → `succeeded(r)` → thread hết sống | Chỉ bật Bắt đầu sau thu hồi, kết quả `SUCCEEDED` |
| Worker nhận hủy sau 12 mục | UI đặt cờ → worker quan sát cờ → đóng bộ đệm → `cancelled(r, 12/40)` → thread hết sống | `CANCELLED`, giữ tiến độ 12/40 |
| Hủy đến quá muộn | Worker đã qua kiểm tra cuối → UI đặt cờ → `succeeded(r)` | `SUCCEEDED`, không tự sửa thành hủy |
| Lỗi sau một số mục | Ngoại lệ trong công việc → đóng bộ đệm → `failed(r, k/40)` → thread hết sống | `FAILED`, giữ số mục đã hoàn tất |
| Đóng khi đang xử lý | `CLOSING` → đặt cờ → worker thoát và dọn → thu hồi → hủy lịch → hủy UI | Không nhận lượt mới, không bật lại nút |
| Nhấn đóng lần nữa | `closing` đã là `True` | Không sinh thêm callback hoặc quy trình dọn |
| Thông điệp cũ lọt tới UI | `message.run_id` khác lượt hiện hành | Bỏ qua, không lùi thanh tiến độ |
| Đóng khi đang rảnh | Không có worker, có thể có callback đang chờ | Hủy callback rồi hủy UI ngay |

Ví dụ 12/40 là một thời điểm giả định, không phải mốc mà mọi lần hủy đều đạt được. Nếu UI chưa kịp đọc tiến độ cuối, số trên thanh có thể tạm chậm hơn worker. Thông điệp kết thúc mang số cuối cùng giúp UI đồng bộ lại.

### Phân tích hai cuộc đua dễ bỏ sót

**Cuộc đua A: đọc hàng đợi trước khi worker gửi cuối.** Lần đọc đầu chưa có thông điệp; ngay sau đó worker gửi `succeeded` và thoát. `is_alive()` trả `False`. Nếu UI không đọc lại, nó có thể báo thiếu kết quả sai. Mã đọc lại sau `join(timeout=0)` khi worker chắc chắn không tạo thêm thông điệp.

**Cuộc đua B: đóng sau khi đã nhận kết quả.** Worker đã gửi `succeeded`, nhưng UI chưa thu hồi thread. `request_close()` vẫn đặt `closing=True`. Ở lượt polling tiếp theo, nhánh đóng được kiểm tra trước nhánh bật lại nút. Kết quả thành công không vô hiệu hóa ý định đóng.

Vì ví dụ có một producer, FIFO và tối đa 41 thông điệp mỗi lượt, ngân sách đọc 100 đủ lấy cả đuôi sự kiện của một lượt. Nếu tăng số sự kiện, cần thay chính sách đọc/gộp và trạng thái chờ nhận cuối; không được giữ giả định này một cách máy móc.

## Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân thiết kế | Hướng sửa |
| --- | --- | --- |
| Cửa sổ đứng khi nhấn Hủy | Gọi `join()` chặn hoặc làm việc lâu ngay trong callback | Chỉ đặt cờ, để polling nhận kết luận |
| Nhãn hiện “Đã hủy” nhưng worker còn làm | Nhầm yêu cầu hủy với xác nhận kết thúc | Tách `CANCELLING` và `CANCELLED` |
| Thanh tiến độ chạy lùi hoặc đổi sau kết quả | Không có mã lượt hoặc vẫn nhận tiến độ sau terminal | Kiểm tra `run_id`, chốt terminal một lần |
| Đóng cửa sổ nhưng ứng dụng còn chạy | Hủy UI trước khi worker không phải daemon kết thúc | Giữ vòng sự kiện cho tới khi thu hồi worker |
| Lỗi callback sau khi đóng | Quên callback đã đặt lịch hoặc lên lịch lại sau destroy | Sở hữu ID `after`, hủy đúng ID, chặn lên lịch khi destroyed |
| Bấm lại mà lượt mới bị hủy ngay | Dùng lại cờ đã được đặt của lượt trước | Tạo `Event` mới cho từng lượt |
| Hủy không có hiệu lực trong thời gian dài | Một đơn vị công việc hoặc I/O quá dài, không có ranh giới hủy | Chia nhỏ, đặt timeout, kiểm tra cờ ở ranh giới an toàn |
| UI báo thành công khi có lỗi hoàn tất | Chỉ dựa vào 100% hoặc gửi terminal trước cleanup | Kết quả cuối sau xử lý và dọn tài nguyên |

Không giải quyết bằng cách bắt mọi ngoại lệ rồi bỏ qua. Ngoại lệ ở biên worker cần thành kết quả có nghĩa cho UI; lỗi về quyền sở hữu callback và vòng đời phải được sửa ở nơi tạo ra nó.

## 9. Từ ví dụ trong bộ nhớ đến ứng dụng có dữ liệu thật

Bài giữ tác vụ không có tác dụng phụ để tách bài toán vòng đời. Khi tích hợp vào ứng dụng quản lý công việc đầy đủ, lớp thực hiện công việc nên tiếp tục độc lập với widget, nhận bản chụp đầu vào và cung cấp thông điệp có cấu trúc. Việc phát hành ứng dụng cần giữ nguyên các giả định này trên môi trường đích, thay vì chỉ nhìn cửa sổ có hiện hay không.

Một số quyết định phải ghi rõ trước khi mở rộng:

- **Ghi dữ liệu:** xác định ranh giới giao dịch hoặc thời điểm công bố đầu ra. Hủy chỉ dừng phần chưa làm; không mặc nhiên xóa kết quả đã lưu.
- **Tài nguyên:** worker mở tài nguyên nào thì có đường `with`/`finally` đóng tài nguyên đó. UI không đóng tài nguyên worker đang dùng chỉ vì nhận yêu cầu đóng cửa sổ.
- **Thao tác chặn:** mỗi lời gọi ngoài phải có chính sách timeout phù hợp. Việc đặt cờ Python không tự ngắt mọi lời gọi bên dưới.
- **Nhiều worker:** theo dõi từng mã lượt, từng cờ hủy và từng thread; chỉ hủy UI khi toàn bộ worker thuộc ứng dụng đã được thu hồi. Không dùng biến đếm tiến độ đơn lẻ của ví dụ để thay cho sổ theo dõi này.
- **Quan sát vận hành:** ghi nhận mã lượt, trạng thái cuối, số mục hoàn tất và lỗi đã phân loại khi cần; không ghi nội dung công việc nhạy cảm chỉ để theo dõi tiến độ.

Tóm lại, một ứng dụng desktop đáng tin cậy không chỉ có thanh phần trăm và nút Hủy. Nó có giao thức kết thúc: worker sở hữu việc và tài nguyên cục bộ; UI sở hữu hiển thị và lịch sự kiện; yêu cầu hủy có thời điểm xác nhận; cửa sổ chỉ biến mất sau khi phần việc do nó tạo ra đã được dọn xong.

## Bài thực hành

Các bài dưới chỉ yêu cầu phân tích tĩnh trên giấy hoặc văn bản. Không chạy mã, mở UI, tạo tiến trình hay thực hiện thao tác trên dữ liệu thật; mọi số liệu là đầu vào giả định, không phải nhật ký thực nghiệm.

1. **Tiến độ và thời điểm hoàn tất.** Một biến thể worker chỉ báo các mốc chọn lọc thay vì mọi mục; các hàm xử lý UI giữ nguyên như mã mẫu. Lượt `run_id=7` có 8 mục, UI ở `RUNNING`, lần lượt nhận đúng `progress(7, 3, 8)`, `progress(7, 5, 8)`, rồi `succeeded(7, 8, 8)`; tại lúc nhận thông điệp cuối, thread vẫn còn sống. Ở lượt polling kế tiếp, thread hết sống. Lập bảng bốn mốc gồm giá trị thanh tiến độ, phần trăm theo số hiển thị, trạng thái UI và trạng thái nút Bắt đầu. Theo đúng `accept_message()`, không tự gán số cuối lên thanh trước nhánh thu hồi trong `poll()`.
2. **Hủy trong khi còn tiến độ đang chờ.** Lượt 8 có 20 mục, thanh đang ở 9/20, UI ở `RUNNING`. Người dùng nhấn Hủy; sau đó UI nhận một `progress(8, 10, 20)` đã gửi trước đó, rồi `cancelled(8, 10, 20)`, cuối cùng thấy thread hết sống. Viết chuỗi trạng thái, giá trị thanh và nội dung nhãn theo ý nghĩa ở từng mốc; nêu thời điểm cờ được đặt, tài nguyên phải đóng và nút Bắt đầu được bật lại.
3. **Hai đầu vào rỗng.** Xét riêng hàm `build_summary()` với `run_id=42`, `tasks=()`. Ca A có cờ hủy chưa đặt; ca B có cờ đã đặt trước khi hàm vào vòng `try`. Cả hai không có lỗi tài nguyên. Lập bảng mỗi ca gồm số thông điệp `progress`, loại terminal, `completed/total` và lý do. Đề xuất nhãn cho UI nếu sau này cho phép chọn danh sách rỗng, không chia phần trăm cho 0. Không thay đổi mã mẫu đang cố định 40 mục.
4. **Đóng cửa sổ gặp kết quả đến muộn.** Lượt 43 có 10 mục; UI đang `RUNNING` với 8/10. Worker đã đóng bộ đệm, đưa `succeeded(43, 10, 10)` vào hàng đợi và thoát, nhưng UI chưa đọc. Callback đóng cửa sổ chạy trước `poll()`; có một ID polling đang chờ. Lập bảng thứ tự hành động từ yêu cầu đóng đến hủy UI, ghi các giá trị `closing`, `worker`, `poll_id` tại những điểm quan trọng. Giải thích vì sao terminal thành công không bật lại nút, vì sao nhấn đóng lần hai không tạo quy trình mới, và callback đang chạy khác callback còn chờ như thế nào.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **Lượt 7:** bảng dưới theo đúng mã, không suy từ thông điệp terminal rằng thanh đã được cập nhật.

   | Mốc | Giá trị thanh | Phần trăm hiển thị | Trạng thái UI | Bắt đầu |
   | --- | --- | --- | --- | --- |
   | Nhận tiến độ 3/8 | 3/8 | 37,5% | `RUNNING` | Tắt |
   | Nhận tiến độ 5/8 | 5/8 | 62,5% | `RUNNING` | Tắt |
   | Nhận `succeeded`, thread còn sống | 5/8 | 62,5% | `FINISHING` | Tắt |
   | Poll xác nhận thread hết sống và thu hồi | 8/8 | 100% | `SUCCEEDED` | Bật |

   `accept_message()` lưu terminal và đổi nhãn sang đang thu hồi; chỉ nhánh hoàn tất trong `poll()` gán `result.completed` cho thanh. Vì vậy thông điệp terminal vẫn bảo đảm số cuối được đồng bộ dù không đọc một tiến độ 8/8 riêng.
2. **Lượt 8:** nhấn Hủy đặt `Event`, giữ thanh 9/20, chuyển `CANCELLING`, tắt Hủy và nhãn mang nghĩa “đang yêu cầu hủy”. Tiến độ đang chờ nâng thanh lên 10/20 nhưng không đổi nhãn về “đang xử lý”, vì trạng thái không còn `RUNNING`. Worker quan sát cờ, thoát vùng `with` để đóng bộ đệm rồi mới gửi `cancelled`. Khi nhận terminal, UI ở `FINISHING`, thanh vẫn 10/20 và nhãn đang thu hồi. Chỉ sau khi thread hết sống, `join(timeout=0)` và đọc nốt hàng đợi, UI mới ở `CANCELLED`, hiện kết quả 10/20 và bật lại Bắt đầu. Việc đặt cờ riêng nó không chứng minh cleanup đã xong.
3. **Lượt 42:** cả hai ca đều không vào thân vòng lặp nên không có tiến độ; kiểm tra cờ sau vòng lặp quyết định đường kết thúc.

   | Ca | Số `progress` | Terminal | Số cuối | Lý do |
   | --- | --- | --- | --- | --- |
   | A: cờ chưa đặt | 0 | `succeeded` | 0/0 | Bộ đệm rỗng có kích thước 0, đóng bình thường rồi báo thành công |
   | B: cờ đã đặt | 0 | `cancelled` | 0/0 | Kiểm tra cuối phát sinh `CancelledWork`, bộ đệm vẫn được đóng trước khi báo |

   UI mở rộng có thể ghi “Không có công việc” ở ca A và “Đã hủy, chưa xử lý mục nào” ở ca B. Thanh dùng mẫu số hiển thị tối thiểu 1 hoặc không hiện phần trăm; `maximum=max(1, total)` chỉ là cấu hình widget, không biến tổng nghiệp vụ 0 thành 1.
4. **Lượt 43:** thứ tự dự kiến theo mã là:

   | Điểm | Hành động và các giá trị quan trọng |
   | --- | --- |
   | Callback đóng bắt đầu | `closing=True`, trạng thái `CLOSING`; `worker` vẫn tham chiếu thread dù thread đã hết sống; `poll_id` vẫn là ID đang chờ |
   | Gửi yêu cầu | Tắt hai nút, đặt cờ; không hủy UI vì tham chiếu `worker` chưa được thu hồi |
   | Nhấn đóng lần hai | Trả về ngay do `closing=True`; không tạo lịch mới |
   | Poll đã tới lượt chạy | Đặt `poll_id=None`; drain lưu `succeeded` nhưng không đổi hiển thị hoặc bật nút vì đang đóng |
   | Xác nhận và thu hồi | Thấy `is_alive()` là `False`, `join(timeout=0)`, drain lại; đặt `worker=None` và bỏ tham chiếu cờ |
   | Kết thúc UI | Nhánh `closing` gọi `destroy_window()`, đặt `destroyed=True`, hủy UI và trả về trước bước lên lịch tiếp |

   Callback polling đang chạy không còn là callback chờ nên không cần `after_cancel()` ở điểm cuối này. Nếu đóng khi rảnh và vẫn có callback đang chờ, `destroy_window()` hủy chính ID đó trước `destroy()`. Kết quả thành công không lấn át ý định đóng vì nhánh `closing` đi trước nhánh công bố kết quả và bật lại nút.

</details>

## Câu hỏi tự kiểm tra

1. Khi chưa biết tổng số mục, nên chọn kiểu thanh tiến độ nào và có được tự tăng phần trăm theo đồng hồ không?
2. Vì sao nhận `succeeded` chưa đủ điều kiện cho phép tạo lượt mới?
3. Đặt `Event` hủy có tự hoàn tác những thay đổi đã công bố hoặc ngắt ngay mọi lời gọi chặn không?
4. Vì sao worker trong bài gửi `Message` thay vì gọi `StringVar.set()` trực tiếp, dù Tkinter có hỗ trợ một số lời gọi từ luồng khác?
5. Vì sao mỗi lượt cần `Event` mới thay vì gọi `clear()` trên cờ của lượt cũ?
6. Vì sao phải đọc hàng đợi lại sau khi xác nhận thread đã chết, và giả định số sự kiện nào làm ngân sách đọc 100 đủ cho ví dụ?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. Dùng `indeterminate` hoặc chỉ hiển thị số mục đã xử lý. Không bịa phần trăm bằng đồng hồ, vì thời gian trôi qua không đo được phần công việc đã hoàn tất; nếu bật hoạt ảnh phải dừng nó khi kết thúc.
2. Thông điệp có thể được gửi trước khi hàm worker trả về. Phải chờ thread hết sống, thu hồi và đọc nốt thông điệp để giữ bất biến mỗi lúc chỉ một worker chưa thu hồi.
3. Không. Đây là cờ hợp tác mà worker quan sát tại ranh giới an toàn; rollback và timeout phải do thiết kế công việc quy định riêng. Với ví dụ này không có thay đổi bên ngoài để hoàn tác.
4. Quy tắc mọi lời gọi Tk ở luồng UI tránh phụ thuộc vào cơ chế chuyển lời gọi giữa luồng và trạng thái vòng sự kiện của Tcl/Tk. `Message` bất biến chuyển dữ liệu, không trao quyền sở hữu widget cho worker.
5. `clear()` có thể xóa yêu cầu mà worker cũ chưa kịp quan sát. Cờ mới cùng `run_id` mới tách vòng đời các lượt; vẫn phải chặn lượt mới tới khi worker cũ đã được thu hồi.
6. Worker có thể gửi terminal giữa lần drain đầu và lúc UI kiểm tra `is_alive()`. Đọc lại sau khi thread đã chết lấy được đuôi hàng đợi trước khi kết luận thiếu terminal. Ví dụ chỉ có một producer và tối đa 41 thông điệp mỗi lượt, ít hơn 100; không áp dụng nguyên giả định này khi tăng quy mô.

</details>

## Checklist trước khi xuất bản

Đây là checklist rà soát tài liệu và thiết kế bằng đọc mã, không phải tuyên bố đã chạy ứng dụng hoặc kiểm thử giao diện.

- [ ] Mọi truy cập widget, biến Tk và `after` nằm trong luồng UI; chữ ký worker không nhận đối tượng Tk.
- [ ] Đầu vào worker là bản chụp không bị UI sửa trong cùng lượt; nêu rõ ví dụ dùng chuỗi bất biến.
- [ ] `completed` chỉ tăng sau một đơn vị hoàn thành; tổng chưa biết và tổng bằng 0 không tạo phần trăm giả hoặc phép chia cho 0.
- [ ] Thông điệp mang `run_id`; mã bỏ qua lượt cũ và tiến độ đến sau terminal.
- [ ] Mỗi lượt tạo `Event` mới, còn `start()` từ chối tạo lượt khi vẫn giữ worker hoặc đang đóng.
- [ ] Yêu cầu hủy chỉ đặt cờ; các đường thoát thông thường đóng bộ đệm trước terminal, không hứa cưỡng bức dừng thread.
- [ ] Nhận terminal chưa bật lại Bắt đầu; chỉ thu hồi sau khi `is_alive()` là `False` và đọc nốt hàng đợi trước khi công bố kết quả.
- [ ] `CLOSING` chặn việc mới, giữ polling để thu hồi và được xét trước mọi nhánh bật lại nút.
- [ ] Có tối đa một lịch polling; lưu và xóa ID đúng thời điểm, hủy ID còn chờ trước khi hủy UI, không lên lịch lại sau destroy.
- [ ] Các nhánh rỗng, hủy muộn, lỗi, đóng lặp và terminal đến sát lúc thu hồi đều có lời giải thích tĩnh; giới hạn 41 thông điệp được ghi rõ, không nhận là bằng chứng thực nghiệm.

## Tài liệu tham khảo

- [Python: mô hình luồng của Tkinter](https://docs.python.org/3/library/tkinter.html#threading-model). Tra cứu điều kiện chuyển lời gọi giữa luồng và vai trò vòng lặp sự kiện để đánh giá quy tắc chỉ UI gọi Tk.
- [Python: Thread và Event](https://docs.python.org/3/library/threading.html). Tra cứu `is_alive()`, `join()`, daemon và cờ báo dừng hợp tác; phân biệt chờ thread với gửi yêu cầu hủy.
- [Python: queue](https://docs.python.org/3/library/queue.html). Tra cứu `SimpleQueue`, FIFO, `get_nowait()` và `Empty`; đối chiếu với bộ đếm tác vụ riêng của `Queue`.
- [Python: ttk.Progressbar](https://docs.python.org/3.13/library/tkinter.ttk.html#progressbar). Tra cứu `determinate`, `indeterminate`, `maximum`, `value` và vòng đời hoạt ảnh tiến độ.
- [Tcl/Tk: after](https://www.tcl-lang.org/man/tcl8.6/TclCmd/after.htm). Tra cứu ID callback, lên lịch trong vòng sự kiện và `after cancel` để dọn lịch khi đóng cửa sổ.
- [Tcl/Tk: wm protocol](https://www.tcl-lang.org/man/tcl8.6/TkCmd/wm.htm). Tra cứu đăng ký xử lý `WM_DELETE_WINDOW` thay cho đường đóng mặc định.
