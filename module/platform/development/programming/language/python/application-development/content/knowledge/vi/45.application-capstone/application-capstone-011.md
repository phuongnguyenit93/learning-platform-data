# Giới hạn tác vụ bất đồng bộ, pool và hàng đợi, kiểm thử thao tác chặn, hủy và dọn tài nguyên

> **Trọng tâm bài học:** Thiết kế một lô async hữu hạn bằng worker cố định và queue có sức chứa, rồi chứng minh vòng đời qua trace thành công, lỗi và hủy. **Nguyên tắc cốt lõi:** Giới hạn nơi chờ và nơi thực thi là hai trách nhiệm riêng; chỉ kết luận đã dọn khi chủ sở hữu xác nhận công việc và tài nguyên thực sự kết thúc, không chỉ khi người chờ rời đi.

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt giới hạn số công việc đang xử lý, số phần tử chờ và số tài nguyên được mượn.
- Giải thích vì sao semaphore hoặc thread pool riêng lẻ chưa tạo ra một đường đi hữu hạn cho toàn bộ công việc.
- Đọc một worker pool với queue có sức chứa, chỉ ra ai tạo, ai chờ và ai dọn từng tài nguyên.
- Theo dõi chính xác `put`, `get`, `task_done`, kết thúc bình thường và kết thúc do hủy.
- Nhận ra thao tác đồng bộ chặn event loop và giới hạn của việc chuyển nó sang thread.
- Viết tiêu chí kiểm tra bằng bất biến và quan hệ trước/sau, thay vì dựa vào thời gian ngủ hoặc thứ tự log ngẫu nhiên.

Người học cần biết coroutine, `await`, ngoại lệ, `try/finally` và context manager. Chưa cần một framework web cụ thể.

Trong đồ án ứng dụng Python, một chức năng có thể đúng với từng bản ghi nhưng vẫn sai về vòng đời: tạo quá nhiều task, giữ tài nguyên khi không còn người chờ, hoặc báo đã dừng trong khi công việc ở thread còn tiếp tục. Bài này xây dựng cách đọc và thiết kế một lô công việc hữu hạn có giới hạn rõ ràng, rồi đối chiếu từng bước khi hoàn thành, gặp lỗi và bị hủy.

Ngữ cảnh thuộc phạm vi **PYTHON_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng từ công cụ dòng lệnh đến dịch vụ web, quản lý phụ thuộc, tích hợp dữ liệu, API, tác vụ nền, kiểm thử và đóng gói. Ở đây chỉ xét phần điều phối công việc bên trong một ứng dụng giả định do nhóm phát triển sở hữu. Không cần kết nối cơ sở dữ liệu, gọi API, cài gói, khởi động máy chủ hay triển khai ứng dụng.

**Hình thức học:** đọc mã minh họa, lập bảng trạng thái và kiểm tra kết quả mong đợi trên giấy. Mọi fixture đều nhỏ và hữu hạn. Các trace trong bài là lịch sự kiện được chỉ định, không phải log đo được và không phải hướng dẫn thực hiện thử nghiệm trên hệ thống đang hoạt động. Các API được đối chiếu với tài liệu Python 3.12; ví dụ dùng `TaskGroup`, vì vậy cần hiểu ngữ nghĩa từ Python 3.11 trở lên.

## 1. Chốt hợp đồng trước khi chọn API

### 1.1. Tình huống đồ án

Ứng dụng giả định **Sổ tay nội bộ** tạo bản xem trước cho tiêu đề ghi chú của chính nhóm. Một lô chỉ có bốn mục:

| Mã | Tiêu đề đầu vào | Bản xem trước mong đợi |
|---|---|---|
| A | `"  ghi chú a "` | `"GHI CHÚ A"` |
| B | `"ghi chú b"` | `"GHI CHÚ B"` |
| C | `" ghi chú c"` | `"GHI CHÚ C"` |
| D | `"ghi chú d  "` | `"GHI CHÚ D"` |

Quy tắc biến đổi chỉ là `strip().upper()`. Tài nguyên trong ví dụ là một **phiên giả trong bộ nhớ**, được dùng để ghi nhận mở/đóng; không phải phiên cơ sở dữ liệu thật. Các cổng `Event` đóng vai trò điểm chờ có kiểm soát để người học chọn lịch hoàn thành.

Hợp đồng thiết kế của lô:

1. Hai coroutine worker, ký hiệu `W = 2`.
2. Queue chứa tối đa hai mục đang chờ, ký hiệu `B = 2`.
3. Mỗi worker chỉ giữ một mục, không tạo task con cho từng mục.
4. Một coroutine gọi hàm đóng vai producer, đưa từng mục vào queue và chờ khi cần.
5. Thành công trả đủ bốn kết quả theo mã đã sắp xếp. Không công bố kết quả từng phần như một lô thành công.
6. Lỗi xử lý làm hỏng cả lô. Hủy lô dừng các coroutine thuộc lô và thu hồi các phiên giả đã mở.
7. Không thử lại tự động, không tác dụng phụ bên ngoài và không cam kết lưu giữ công việc sau khi tiến trình kết thúc.

Đây là các quyết định của đồ án, không phải mặc định mà mọi thư viện cung cấp.

### 1.2. Bốn câu hỏi phải trả lời

| Câu hỏi | Câu trả lời trong đồ án |
|---|---|
| Ai sở hữu các worker? | Lời gọi xử lý lô, thông qua một `TaskGroup` |
| Khi nào mục được nhận vào hệ thống điều phối? | Khi `await queue.put(mục)` hoàn tất |
| Khi nào người gọi nhận kết quả? | Sau khi tất cả mục thành công và mọi worker đã kết thúc |
| Nếu người gọi không chờ nữa? | Hủy lời gọi lô; không để worker tách rời tiếp tục âm thầm |

Không đồng nhất “người dùng đã đóng trang” với “mọi thao tác bên dưới đã dừng”. Hợp đồng hủy phải đi qua từng lớp mà ứng dụng sử dụng.

## 2. Vẽ đúng các giới hạn

```text
Nguồn: A, B, C, D
        |
        | một producer, await put từng mục
        v
Queue: tối đa B = 2 mục đang chờ
        |
        +---- worker 1 ---- một phiên giả ---- kết quả
        |
        +---- worker 2 ---- một phiên giả ---- kết quả

TaskGroup sở hữu cả hai worker.
Hàm gọi sở hữu queue và bộ kết quả của riêng lô.
```

Sơ đồ dưới đây tách đường đi dữ liệu bằng nét liền và quan hệ sở hữu bằng nét đứt. Bộ kết quả chỉ được trả sau khi phạm vi nhóm đã kết thúc bình thường; mũi tên từ phiên đến bộ kết quả không có nghĩa công bố ngay từng phần.

```mermaid
flowchart LR
    N["Nguồn hữu hạn A đến D"] --> P["Một producer chờ put"]
    P --> Q["Queue có sức chứa B bằng 2"]
    Q --> W1["Worker 1 giữ tối đa một mục"]
    Q --> W2["Worker 2 giữ tối đa một mục"]
    W1 --> S1["Phiên giả 1 mở rồi đóng"]
    W2 --> S2["Phiên giả 2 mở rồi đóng"]
    S1 --> R["Bộ kết quả trong phạm vi lô"]
    S2 --> R
    R --> K["Xác nhận queue và kết thúc worker"]
    K --> O["Thoát nhóm rồi trả đủ kết quả theo mã"]
    G["TaskGroup thuộc lời gọi lô"] -.-> W1
    G -.-> W2
```

### 2.1. Task, semaphore, queue và pool không thay thế nhau

| Cơ chế | Giới hạn mà thiết kế muốn kiểm soát | Điều vẫn phải kiểm soát riêng |
|---|---|---|
| Số worker coroutine cố định | Số mục được worker giữ đồng thời | Độ dài queue, kích thước mục, bộ kết quả |
| Semaphore dùng chung | Số đoạn đang giữ giấy phép | Số task đã tạo và số người đang chờ giấy phép |
| Queue có sức chứa dương | Số mục nằm chờ trong queue | Công việc đã lấy ra, dữ liệu còn ở nguồn |
| Thread pool | Số callable đồng bộ thực thi đồng thời trong pool | Số lần submit, công việc đang chờ và vòng đời thread |
| Pool kết nối | Số kết nối có thể mượn theo cấu hình pool | Số worker chờ mượn và thời gian giữ kết nối |

`asyncio.Semaphore` có bộ đếm giấy phép; `async with sem` ghép lấy và trả giấy phép theo phạm vi. Nó không phải nơi chứa công việc. Nếu đã tạo bốn task rồi mới để chúng chờ semaphore có hai giấy phép, vẫn tồn tại bốn task. Trong bài, hai worker cố định đã đủ giới hạn xử lý, nên không thêm semaphore chỉ để lặp lại cùng giới hạn. Xem [Synchronization Primitives](https://docs.python.org/3.12/library/asyncio-sync.html#asyncio.Semaphore).

`asyncio.Queue(maxsize=2)` làm `put()` phải chờ khi có đủ hai phần tử; `maxsize=0` không biểu thị “không cho chờ” mà là không đặt giới hạn sức chứa. `get()` lấy mục ra khỏi queue, vì vậy `qsize()` không tính mục worker đang giữ. Queue này dùng trong asyncio, không dùng trực tiếp như một queue đồng bộ hóa giữa các OS thread. Xem [Queues](https://docs.python.org/3.12/library/asyncio-queue.html#asyncio.Queue).

### 2.2. Các bất biến của thiết kế

Đặt:

- `Q`: số mục đang nằm trong queue.
- `A`: số mục nghiệp vụ đã lấy ra nhưng chưa xử lý xong.
- `P`: tổng số lần `put` hoàn tất.
- `D`: tổng số lần `task_done` hợp lệ.
- `U = P - D`: số mục queue chưa được xác nhận kết thúc phần xử lý.

Trong pha xử lý bốn mục, với một `task_done` cho mỗi `get` thành công:

```text
0 <= Q <= 2
0 <= A <= 2
U = Q + A
U <= B + W = 4
```

Các đẳng thức áp dụng tại các mốc ổn định trong trace, sau các cập nhật liền nhau không có điểm chờ. Chúng không phải phép đọc nguyên tử nhiều bộ đếm từ một hệ thống khác.

Một producer có thể đang cầm thêm một mục chưa `put` xong. Mục đó chưa tính vào `P`; nếu tính cả ứng viên này, có thể có tối đa năm mục ở đường đi producer/queue/worker khi nguồn đủ dài. Fixture chỉ có bốn mục nên không vượt bốn mục nghiệp vụ. Không mở rộng kết luận này thành giới hạn bộ nhớ của cả chương trình: tuple nguồn, tiêu đề, kết quả, nhật ký và bộ đệm của thư viện vẫn chiếm bộ nhớ riêng.

Giới hạn đồng thời cũng không phải giới hạn số công việc mỗi giây. Bài không suy ra tốc độ xử lý từ `W = 2`.

## 3. Sản phẩm mẫu: một lô hữu hạn có chủ sở hữu

Mã dưới đây chỉ là tài liệu để phân tích. Không có lệnh gọi khởi chạy, không có I/O ngoài bộ nhớ và không cần thực thi mã để làm các bài tập. `gates` là các cổng của fixture; lịch mở cổng được nêu riêng trong từng trace.

Sản phẩm mẫu dùng đúng bốn tiêu đề A–D ở mục 1: nhận tuple, kiểm tra cấu hình và mã, phân phối qua queue, tạo bản xem trước, đóng phiên rồi trả dictionary đã sắp mã. Mục 3.1 phân tích các lựa chọn thiết kế; mục 4 cung cấp toàn bộ đầu ra và sổ trạng thái của đường thành công. Mục 5 và 6 khép kín hai nhánh lỗi/hủy; các ca đầu vào rỗng, mã trùng và thiếu cổng ở mục 10 là tiêu chí biên của cùng sản phẩm. Đây là một hồ sơ đọc hiểu đầu-cuối, không phải yêu cầu chạy ứng dụng.

```python
import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    key: str
    title: str


class PreviewError(Exception):
    pass


class FakeSessions:
    """Chỉ ghi sổ vòng đời trong bộ nhớ, không mở kết nối thật."""

    def __init__(self):
        self.active = 0
        self.peak = 0
        self.opened = 0
        self.closed = 0
        self.events = []

    @asynccontextmanager
    async def borrow(self, key):
        self.active += 1
        self.opened += 1
        self.peak = max(self.peak, self.active)
        self.events.append(("open", key))
        try:
            yield
        finally:
            # Cố ý không await: fixture đóng tài nguyên ngay trong bộ nhớ.
            self.active -= 1
            self.closed += 1
            self.events.append(("close", key))


async def make_preview(job, sessions, gates, fail_key):
    async with sessions.borrow(job.key):
        sessions.events.append(("waiting", job.key))
        await gates[job.key].wait()
        if job.key == fail_key:
            raise PreviewError(job.key)
        value = job.title.strip().upper()
        sessions.events.append(("value", job.key))
        return value


async def build_previews(
    jobs, sessions, gates, *, workers=2, capacity=2, fail_key=None
):
    if workers < 1 or capacity < 1:
        raise ValueError("workers và capacity phải dương")
    keys = [job.key for job in jobs]
    if len(keys) != len(set(keys)):
        raise ValueError("mã công việc phải duy nhất")
    if any(key not in gates for key in keys):
        raise ValueError("thiếu cổng fixture")
    if not jobs:
        return {}

    queue = asyncio.Queue(maxsize=capacity)
    results = {}

    async def consume():
        while True:
            job = await queue.get()
            # Không có await giữa get thành công và việc vào try.
            try:
                if job is None:
                    return
                results[job.key] = await make_preview(
                    job, sessions, gates, fail_key
                )
            finally:
                queue.task_done()

    async with asyncio.TaskGroup() as group:
        for number in range(workers):
            group.create_task(consume(), name=f"preview-{number}")

        for job in jobs:
            await queue.put(job)

        # Pha 1: chờ các mục nghiệp vụ được xác nhận.
        await queue.join()

        # Pha 2: kết thúc bình thường, một dấu dừng cho mỗi worker.
        for _ in range(workers):
            await queue.put(None)
        await queue.join()

    return dict(sorted(results.items()))
```

Dữ liệu cố định dùng để đọc mã:

```python
JOBS = (
    Job("A", "  ghi chú a "),
    Job("B", "ghi chú b"),
    Job("C", " ghi chú c"),
    Job("D", "ghi chú d  "),
)
```

Các tham số `jobs` trong bài là tuple nhỏ, không phải generator dùng một lần. Mỗi ca có `FakeSessions` và bộ cổng riêng, không dùng lại trạng thái từ ca trước. Cổng ban đầu đóng trừ khi đề ca nói khác. Theo định nghĩa `asyncio.Event`, `wait()` chờ đến khi cờ được bật, còn `set()` đánh thức các bên chờ; đây là lý do chọn cổng thay cho khoảng ngủ đoán mò. Xem [Event](https://docs.python.org/3.12/library/asyncio-sync.html#asyncio.Event).

### 3.1. Những quyết định quan trọng trong mã

- Producer nằm trong lời gọi lô; không tạo thêm task cho từng lần `put`.
- Worker lấy mục rồi vào ngay `try/finally`. Không xác nhận một mục mà mình chưa lấy.
- `None` không phải `Job`, nên được dùng làm dấu dừng không nhập nhằng trong ví dụ này.
- Lỗi `make_preview` đi ra khỏi worker. Không đổi lỗi thành chuỗi thành công và không bắt mọi ngoại lệ để tiếp tục vòng lặp.
- Chỉ đường thành công mới gửi dấu dừng. Đường lỗi/hủy để `TaskGroup` quản lý việc kết thúc các worker.
- Không lộ handle để bên ngoài tùy tiện hủy riêng một worker. Nếu chỉ hủy một worker rồi vẫn giữ producer chờ `join`, mô hình này không cung cấp cơ chế thay worker và có thể mất tiến triển. Đơn vị hủy của hợp đồng là **cả lời gọi lô**.

`TaskGroup` chờ các task thuộc nhóm khi thoát phạm vi. Một lỗi task không phải `CancelledError` dẫn tới hủy các task còn lại; lỗi được báo sau khi nhóm thu xếp kết thúc chúng. Vì vậy kết quả chỉ trả sau phạm vi nhóm, và lỗi worker không để lại một lô được báo thành công. Xem [Task Groups](https://docs.python.org/3.12/library/asyncio-task.html#task-groups).

### 3.2. Xác nhận queue không có nghĩa là nghiệp vụ thành công

`task_done()` khép sổ cho một mục đã lấy, còn `join()` dựa vào sổ này để chờ. Trong thiết kế trên, `finally` xác nhận cả mục thành công lẫn mục đã kết thúc do lỗi/hủy; thành công nghiệp vụ được quyết định bởi việc toàn bộ phạm vi nhóm thoát không lỗi. Với hệ thống lưu giữ công việc bền vững, quy tắc xác nhận có thể khác và phải được thiết kế riêng. Xem [task_done và join](https://docs.python.org/3.12/library/asyncio-queue.html#asyncio.Queue.task_done).

Hai lỗi ngược nhau cần tránh:

- Quên `task_done` sau một `get` thành công: sổ còn mục chưa xác nhận, nên đường thành công có thể chờ mãi.
- Gọi `task_done` khi `get` vẫn đang chờ hoặc gọi hai lần: sổ bị sai; gọi quá số mục đã đưa vào gây `ValueError`.

Dấu dừng cũng được đưa vào queue và được lấy ra, nên cũng phải có xác nhận. `join()` lần đầu không tự làm worker thoát: khi hết việc, chúng vẫn chờ `get` tiếp theo.

## 4. Trace thành công: tính đúng trước khi quan tâm thứ tự log

Giả định producer, hai worker và bộ điều khiển fixture được xen kẽ theo đúng các mốc sau. Bộ điều khiển chỉ mở bốn cổng theo thứ tự B, A, D, C. Không xem lịch này là bảo đảm lập lịch của Python.

Trong bảng, `U` chỉ tính mục nghiệp vụ cho đến khi có ghi rõ dấu dừng.

| Mốc | Sự kiện đã hoàn tất | Queue | Worker đang giữ | P | D | U |
|---|---|---|---|---:|---:|---:|
| 0 | Bắt đầu | rỗng | không | 0 | 0 | 0 |
| 1 | Producer đưa A, B | A, B | không | 2 | 0 | 2 |
| 2 | Hai worker lấy A, B và chờ cổng | rỗng | A, B | 2 | 0 | 2 |
| 3 | Producer đưa C, D | C, D | A, B | 4 | 0 | 4 |
| 4 | B xong, worker đó lấy C | D | A, C | 4 | 1 | 3 |
| 5 | A xong, worker đó lấy D | rỗng | C, D | 4 | 2 | 2 |
| 6 | D xong | rỗng | C | 4 | 3 | 1 |
| 7 | C xong | rỗng | không | 4 | 4 | 0 |

Ở mốc 3, queue đầy nhưng toàn bộ nguồn đã được nhận. Nếu có thêm mục E giả định, producer phải chờ một chỗ trống trước khi nhận E; E không thuộc fixture đang tính.

Sau mốc 7, `join` lần đầu có thể hoàn tất. Producer đưa hai dấu dừng, làm `P` tăng thêm hai; hai worker lấy và xác nhận chúng, làm `D` tăng thêm hai. Sổ cuối cùng là `P = D = 6`, `U = 0`; hai worker đều đã thoát trước khi trả kết quả.

Kết quả mong đợi của ca thành công:

```text
{
    'A': 'GHI CHÚ A',
    'B': 'GHI CHÚ B',
    'C': 'GHI CHÚ C',
    'D': 'GHI CHÚ D'
}
opened = 4
closed = 4
active = 0
peak = 2, với lịch đã chỉ định ở trên
```

Thứ tự hoàn thành là B, A, D, C, nhưng kết quả được sắp theo mã. Với một lịch khác, chỉ nên khẳng định `peak <= 2`; không ép mọi lịch phải đạt đúng hai phiên đồng thời.

Nhật ký của từng mã phải giữ quan hệ:

```text
open(mã) < waiting(mã) < value(mã) < close(mã)
```

Không cần ép toàn bộ danh sách `events` thành một thứ tự duy nhất giữa các mã độc lập. Nếu đổi fixture thành mở sẵn mọi cổng, một worker có thể hoàn thành liên tiếp nhiều mục mà không cần nhường ở cổng; điều đó vẫn phù hợp giới hạn.

## 5. Trace lỗi: dừng lô nhưng không giả vờ đã xử lý phần còn lại

Dùng lại bốn mục, hai worker và queue hai chỗ. Đây là một ca mới với bộ phiên và cổng mới:

1. Producer nhận A, B, C, D; worker giữ A và B, queue giữ C và D.
2. Cả A và B đã ghi `waiting`. Cổng B vẫn đóng.
3. `fail_key = "A"`; bộ điều khiển mở cổng A.
4. A phát sinh `PreviewError`. Phiên A đóng trong `finally`, rồi worker xác nhận A và kết thúc bằng lỗi.
5. Nhóm quan sát lỗi và yêu cầu hủy worker còn lại. B đang chờ cổng nên thoát theo đường hủy; phiên B đóng và B được xác nhận.
6. Phạm vi nhóm báo lỗi. Không có giá trị trả về từ `build_previews`.

Đối chiếu sau khi nhóm đã kết thúc, với đúng lịch này:

| Đại lượng | Kỳ vọng |
|---|---|
| Phiên đã mở | A và B, tổng 2 |
| Phiên đã đóng | A và B, tổng 2 |
| Phiên còn hoạt động | 0 |
| Kết quả thành công được trả cho người gọi | Không có |
| C và D | Chưa bắt đầu, không có sự kiện `open` |
| Sổ nghiệp vụ | `P = 4`, `D = 2`, còn `U = 2` |

Queue cục bộ còn hai mục chưa xử lý; mã không gọi `join` để đợi chúng trên đường lỗi và không gọi `task_done` giả cho chúng. Sau khi phạm vi nhóm kết thúc và không còn tham chiếu giữ lô, các cấu trúc trong bộ nhớ có thể được thu hồi. Đây là **bỏ lô trong bộ nhớ**, không phải giữ công việc để làm tiếp sau sự cố.

Lỗi của nhóm thường được biểu diễn bằng `ExceptionGroup` chứa lỗi gốc. Tiêu chí ca này là tìm được `PreviewError("A")` và xác nhận dọn phiên, không so khớp nguyên chuỗi traceback hay giả định mọi lỗi nhóm luôn chỉ có một ngoại lệ. Ở lịch khác, mục khác có thể đã hoàn tất trước khi nhóm xử lý lỗi; các kết quả trung gian đó vẫn không biến cả lô thành thành công.

## 6. Hủy là một đường kết thúc cần được thiết kế

Khi task được yêu cầu hủy, `CancelledError` xuất hiện tại cơ hội thích hợp; đây không phải thao tác ngắt cưỡng bức mọi dòng mã. Nên dọn tài nguyên trong `finally`; nếu bắt riêng `CancelledError` để ghi nhận, thông thường cần phát lại bằng `raise`. Nuốt tín hiệu hủy có thể làm sai cơ chế phối hợp của nhóm. Xem [Task Cancellation](https://docs.python.org/3.12/library/asyncio-task.html#task-cancellation).

### 6.1. Trace hủy khi đang chờ công việc

Lịch cố định: A và B đang ở cổng đóng, C và D trong queue. Chủ sở hữu yêu cầu hủy **lời gọi lô**, không hủy riêng một worker.

```text
Yêu cầu hủy lời gọi lô
    -> nhóm yêu cầu hai worker kết thúc
    -> A thoát điểm chờ, đóng phiên, xác nhận mục đã lấy
    -> B thoát điểm chờ, đóng phiên, xác nhận mục đã lấy
    -> nhóm chờ hai worker kết thúc
    -> tín hiệu hủy truyền ra người gọi
```

A và B có thể dọn theo thứ tự khác nhau. Sau khi việc hủy đã hoàn tất: `opened = closed = 2`, `active = 0`; không trả dictionary thành công; C và D chưa mở phiên. Không dùng sự kiện “đã gửi yêu cầu hủy” làm bằng chứng rằng dọn dẹp đã xong.

### 6.2. Hủy tại các điểm chờ khác nhau

| Điểm hủy | Điều phải kiểm tra bằng trace |
|---|---|
| Producer đang chờ `put` vì queue đầy | Mục chưa `put` xong chưa được tính là nhận; không tự xác nhận nó |
| Worker đang chờ `get` trên queue rỗng | Chưa sở hữu mục nào nên không gọi `task_done` |
| Worker đã lấy mục và đang chờ cổng | `finally` của phiên và `finally` xác nhận mục đều phải đi qua |
| Đang đợi `join` | Hủy đường chờ không tự biến mục đang chờ thành hoàn thành |
| Đang gửi dấu dừng | Nhóm vẫn phải thu xếp các worker; không cố nhét thêm dấu dừng vô hạn trong cleanup |

Trong ví dụ, không có `await` chen giữa `get` thành công và `try`, và việc đóng phiên giả không có `await`. Hai đặc điểm này giúp xác định ranh giới sở hữu dễ dàng.

### 6.3. Tài nguyên thật cần hợp đồng mạnh hơn fixture

`asynccontextmanager` cho phép gom phạm vi sử dụng và dọn tài nguyên vào một chỗ; cấu trúc `try/finally` quanh `yield` làm rõ trách nhiệm trả tài nguyên. Xem [contextlib.asynccontextmanager](https://docs.python.org/3.12/library/contextlib.html#contextlib.asynccontextmanager).

Với phiên cơ sở dữ liệu hoặc client thật, `close`/`release` có thể cần chờ. Việc có một khối `finally` không tự chứng minh cleanup sẽ luôn hoàn tất trước mọi lần hủy tiếp theo. Thiết kế phải nêu ai tiếp tục giám sát việc đóng, cách phát hiện đóng thất bại và giới hạn chờ phù hợp với thư viện. Không thay phần đóng trong fixture bằng một lời gọi bất kỳ rồi giữ nguyên mọi kết luận của bài.

Cũng phải phân biệt đóng tài nguyên với đảo ngược nghiệp vụ. Nếu một thao tác ghi đã được hệ thống khác chấp nhận trước khi mất phản hồi, hủy người chờ không chứng minh thao tác ghi chưa xảy ra. Đồ án này cố ý chỉ tính bản xem trước trong bộ nhớ để có thể bỏ kết quả an toàn; khi bổ sung thao tác ghi, cần quyết định riêng về giao dịch, khóa định danh công việc và đối chiếu trạng thái trước khi thử lại.

## 7. Nhận diện thao tác chặn mà không thực hiện thử nghiệm sống

### 7.1. `async def` không biến hàm đồng bộ thành bất đồng bộ

Xét một bộ đọc cũ giả định `legacy_reader` có ba bước hữu hạn R1, R2, R3. Trong hợp đồng giả lập, mỗi bước chiếm thread gọi cho đến khi xong và không nhường quyền điều khiển. Không cần cài đặt hoặc gọi bộ đọc này.

```python
# Chỉ để đọc: dấu hiệu cần xem xét trong code review.
async def read_with_legacy(legacy_reader, item):
    return legacy_reader(item)
```

Khai báo ngoài bằng `async def` không thêm điểm nhường bên trong `legacy_reader`. Mã đồng bộ chặn chạy trên thread event loop làm trì hoãn các task khác; tài liệu Python mô tả việc dùng executor để tách loại công việc này khỏi thread của loop. Xem [Running Blocking Code](https://docs.python.org/3.12/library/asyncio-dev.html#running-blocking-code).

Hai trace chỉ để đối chiếu thứ tự:

| Cách bố trí | Chuỗi sự kiện hợp lệ trong mô hình |
|---|---|
| Gọi trực tiếp trên loop | `bắt đầu R1 -> hết R1 -> hết R2 -> hết R3 -> task kiểm tra khác mới có lượt` |
| Bộ đọc ở thread, loop đang await kết quả | `thread bắt đầu R1 -> loop cho task kiểm tra khác một lượt -> thread kết thúc R1/R2/R3 -> người chờ nhận kết quả` |

Trace thứ hai minh họa khả năng cho loop tiếp tục, không cam kết hệ điều hành luôn lập lịch theo đúng chuỗi đó. Tiêu chí tĩnh cần tìm là **điểm chuyển công việc ra khỏi thread loop** và **điểm await**; không suy ra từ việc hàm có tên bắt đầu bằng `async_`.

`asyncio.to_thread` là một công cụ cho callable đồng bộ, thường phù hợp với I/O chặn. Với CPython 3.12 thông thường, không nên suy ra rằng thread làm mã Python thuần tính toán CPU chạy song song hiệu quả do GIL. Bài không tối ưu hay đo tốc độ CPU. Xem [Running in Threads](https://docs.python.org/3.12/library/asyncio-task.html#running-in-threads).

### 7.2. Pool giới hạn thực thi, không tự giới hạn nơi chờ

Nếu cần chỉ định executor riêng, `loop.run_in_executor(pool, func, ...)` đưa callable vào executor đó; truyền `None` dùng executor mặc định. Tham số pool là một phần của thiết kế sở hữu, không nên tạo một pool mới cho từng mục. Xem [Executing code in thread or process pools](https://docs.python.org/3.12/library/asyncio-eventloop.html#executing-code-in-thread-or-process-pools).

Một thiết kế mở rộng hợp lý để phân tích trên giấy là:

```text
một producer -> queue B=2 -> hai async worker
                                  |
                                  | mỗi worker chỉ giữ một lời gọi đang chờ
                                  v
                         thread pool riêng T=2
```

Nếu mỗi worker chỉ submit một lần rồi chờ đến khi callable thực sự kết thúc trước khi lấy mục tiếp theo, số lời gọi chưa kết thúc do hai worker tạo ra không vượt hai. Ngược lại, nếu worker submit xong lập tức lấy mục mới, queue bên ngoài có sức chứa hai cũng không ngăn công việc tích tụ ở executor.

Pool kết nối là một tầng nữa. Nếu một giai đoạn cần đồng thời một worker và một kết nối, với hai worker nhưng một kết nối thì tối đa một mục có kết nối ở giai đoạn ấy. Không giữ kết nối trong lúc chỉ chờ một tác vụ không liên quan. Các giới hạn theo tiến trình cũng không tự gộp: hai tiến trình ứng dụng, mỗi tiến trình có hai worker, có thể có tổng bốn worker. Đây là phép đếm kiến trúc, không phải phép đo khả năng phục vụ.

## 8. Hủy người chờ không đồng nghĩa dừng thread

Đây là khác biệt quan trọng nhất khi nối async worker với thư viện đồng bộ. `concurrent.futures.Future.cancel()` không hủy một callable đã chạy. `shutdown(cancel_futures=True)` chỉ hủy công việc chưa bắt đầu; `wait=True` đợi công việc đang chạy hoàn tất. Thoát context manager executor cũng chờ tương tự. Xem [Executor shutdown và Future.cancel](https://docs.python.org/3.12/library/concurrent.futures.html#concurrent.futures.Executor.shutdown).

### 8.1. Trace bốn sự kiện cho một callable

Dùng đúng một công việc X với hai bước đồng bộ hữu hạn X1, X2:

| Mốc | Người chờ async | Thread sở hữu X |
|---|---|---|
| 1 | Chờ kết quả X | Đã bắt đầu X1 |
| 2 | Nhận yêu cầu hủy, ngừng chờ | Vẫn có thể ở X1 |
| 3 | Task chờ đã kết thúc | Hoàn tất X1 rồi X2 theo hợp đồng của callable |
| 4 | Không còn người chờ kết quả | Callable trả tài nguyên của chính nó và kết thúc |

Từ mốc 2 đến mốc 4, không được ghi nhận “X đã dừng” chỉ vì task chờ đã bị hủy. Nếu tài nguyên đang được thread sử dụng, thread phải có quyền sở hữu phù hợp để dọn nó; coroutine không đóng sớm tài nguyên đó trong lúc thread còn dùng.

### 8.2. Một lỗi giới hạn thường bị bỏ qua

Giả sử mỗi người chờ lấy giấy phép rồi chuyển việc vào thread. Nếu khi người chờ bị hủy, giấy phép được trả ngay nhưng callable cũ vẫn chạy, người chờ mới có thể nhận giấy phép trước khi công việc cũ kết thúc. Vì vậy số người giữ semaphore không còn biểu thị số callable còn sống. Pool riêng vẫn chặn số thread thực thi theo `T`, nhưng hàng công việc chờ có thể tăng nếu cứ nhận thêm.

Một bản thiết kế đầy đủ phải chọn rõ chính sách:

- Ngừng nhận mục mới khi lô bị hủy.
- Có danh tính và chủ sở hữu cho callable đã bắt đầu, kể cả khi người chờ ban đầu rời đi.
- Nếu callable hỗ trợ dừng hợp tác, quy định điểm kiểm tra cờ dừng và hành động khi nhìn thấy cờ. Cờ không ngắt được một lời gọi thư viện đang mắc bên trong nếu thư viện không hỗ trợ.
- Chỉ ghi nhận tài nguyên vật lý được trả sau khi có bằng chứng callable đã kết thúc và đã dọn phần của nó.
- Không gọi thao tác chờ thread đồng bộ dài ngay trên thread event loop rồi cho rằng cleanup không thể chặn.

Không có mã cầu nối thread trong ví dụ chính vì hợp đồng của bộ đọc thật chưa được cung cấp. Dùng mã `consume` cho phiên giả thuần async không phải bằng chứng rằng có thể thay hàm xử lý bằng mọi thư viện đồng bộ mà không đổi vòng đời.

## 9. Thời hạn, hàng đợi và vòng đời ứng dụng

Thời hạn cần chỉ rõ bao gồm phần nào: chờ được nhận vào queue, chờ worker, mượn tài nguyên, xử lý và đóng tài nguyên. Nếu mỗi tầng tự đặt lại một khoảng chờ đầy đủ, tổng thời gian có thể khác ý định ban đầu. Bản thiết kế nên mô tả ngân sách của cả lô và cách các giai đoạn dùng phần còn lại, thay vì chỉ ghi “có timeout”.

Trong phân tích tĩnh, có thể thay “hết hạn” bằng một sự kiện ở mốc xác định: chẳng hạn sau khi A/B đã chờ cổng và trước khi cổng mở. Sau đó đi theo đúng đường hủy của mục 6. Không cần chờ số giây thật để chứng minh thứ tự cleanup. Thời hạn của người chờ không cung cấp khả năng ngắt cưỡng bức callable đồng bộ ở mục 8.

Đặt chủ sở hữu theo hình thức ứng dụng:

| Hình thức | Chủ sở hữu nên được nêu trong thiết kế |
|---|---|
| Công cụ dòng lệnh xử lý một lô | Phạm vi lời gọi lô giữ worker đến khi kết thúc hoặc hủy xong |
| Xử lý trong một yêu cầu ASGI | Phạm vi yêu cầu hoặc dịch vụ sở hữu công việc, theo hợp đồng đã chọn của ứng dụng |
| Tác vụ nền thuộc ứng dụng | Thành phần vòng đời ứng dụng sở hữu queue/worker, ngừng nhận trước khi dọn |
| Ứng dụng WSGI đồng bộ | Không giả định có sẵn event loop và pool async dùng chung giữa các yêu cầu |

Trong mọi trường hợp, không dùng một task tách rời không ai giữ trách nhiệm như một hàng đợi công việc bền vững. Nếu cần tiếp tục sau khi người gọi rời đi hoặc sau khi tiến trình khởi động lại, đó là hợp đồng khác với queue trong bộ nhớ của bài này.

## 10. Bộ ca đối chiếu tĩnh cho đồ án

Mỗi ca bắt đầu từ trạng thái mới. “Đạt” dưới đây nghĩa là trace và lý luận đáp ứng tiêu chí; bài không yêu cầu chạy test, tạo lưu lượng hay thử trên dịch vụ thật.

| Ca | Dữ kiện hữu hạn | Kết quả mong đợi |
|---|---|---|
| S1: đủ kết quả | A–D, lịch B/A/D/C ở mục 4 | Bốn giá trị đúng; `opened = closed = 4`; `active = 0`; mọi worker thoát |
| S2: queue đầy | Dừng trace ở mốc 3 | `Q = 2`, `A = 2`, `U = 4`; không kết luận cả lô xong vì queue chỉ có hai mục |
| S3: lỗi nghiệp vụ | Lịch A lỗi, B chờ, C/D chưa bắt đầu ở mục 5 | Có lỗi A; không trả thành công; hai phiên đã mở đều đóng |
| S4: hủy cả lô | A/B chờ cổng đóng, C/D nằm queue | Hủy truyền ra sau khi nhóm thu xếp worker; `active = 0`; không tự xử lý C/D |
| S5: đầu vào rỗng | `jobs = ()`, cổng rỗng | `{}`; không mở phiên, không tạo worker do nhánh trả sớm |
| S6: cấu hình sai | `workers = 0` hoặc `capacity = 0` | `ValueError` trước tạo queue/worker; không mở phiên |
| S7: mã trùng | Hai mục có cùng mã A | `ValueError` trước khi nhận mục; không âm thầm ghi đè kết quả |
| S8: thiếu cổng | Có mục C nhưng không có cổng C | `ValueError` trước tạo worker; không để lỗi thiếu fixture xuất hiện giữa lô |
| S9: thread còn chạy | X1 đã bắt đầu, người chờ bị hủy | Không coi X đã dừng cho đến khi callable và cleanup của nó kết thúc |

### 10.1. Cách ghi bằng chứng

Một phiếu đối chiếu tốt gồm:

1. **Giả định:** phiên bản ngữ nghĩa, số worker, sức chứa, điểm chờ và ai điều khiển cổng.
2. **Trace hữu hạn:** mỗi dòng là một chuyển trạng thái đã nêu, không dùng “chờ một lát chắc sẽ xong”.
3. **Bất biến:** `Q <= B`, `A <= W`, mọi phiên đã mở cuối cùng được đóng khi lô đã kết thúc.
4. **Kết quả nghiệp vụ:** đủ kết quả, lỗi hoặc hủy, chỉ chọn đúng một loại kết thúc của lời gọi.
5. **Điều chưa chứng minh:** ví dụ chưa có hợp đồng dừng callable đồng bộ, chưa có lưu trữ công việc bền vững.

Không dùng `qsize() == 0` làm bằng chứng không còn công việc: ở mốc 2 của trace thành công, queue rỗng nhưng A và B vẫn đang xử lý. Không dùng số phiên đóng đúng làm bằng chứng dữ liệu nghiệp vụ đúng: có thể đóng đủ phiên nhưng biến đổi sai tiêu đề.

## Lỗi thường gặp và cách sửa

Các lỗi sau được nhận diện bằng mã và trace hữu hạn của ứng dụng Sổ tay nội bộ; không cần tạo thêm công việc hay thực hiện thử nghiệm trên dịch vụ.

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể trong bản thiết kế |
|---|---|---|
| Tạo một task cho mỗi mục rồi mới chờ semaphore | Giấy phép chỉ giới hạn đoạn đang giữ nó, không giới hạn số task đã tồn tại | Dùng hai worker cố định, mỗi worker giữ một mục; producer chờ `put` vào queue hai chỗ như mục 3 |
| Đặt `maxsize=0` để diễn đạt queue không có chỗ chờ | Với `asyncio.Queue`, giá trị này bỏ giới hạn sức chứa | Ghi sức chứa dương và kiểm tra cấu hình trước tạo queue; với fixture này chọn `capacity=2` |
| Thấy queue rỗng rồi trả kết quả | Mục đã `get` không còn trong `qsize()` nhưng có thể vẫn chờ cổng | Đối chiếu `U` và trạng thái worker, chờ xác nhận đúng rồi chờ nhóm kết thúc; dùng mốc 2 để bác bỏ kết luận sai |
| Gọi `task_done` ngay khi nhận mục, hoặc xác nhận mục chưa lấy | Sổ có thể báo hết việc trước khi xử lý xong; xác nhận thừa còn có thể gây `ValueError` | Ghép đúng một xác nhận với mỗi `get` thành công trong `finally`, kể cả dấu dừng; không xác nhận C/D chưa lấy trên đường lỗi |
| Bỏ dấu dừng vì `join` lần đầu đã xong | Hết mục chưa xác nhận không làm vòng lặp worker kết thúc; nhóm còn chờ worker ở `get` | Giữ một `None` cho mỗi worker ở đường thành công, xác nhận cả hai dấu dừng rồi chờ thoát nhóm |
| Bọc `legacy_reader` bằng `async def` rồi gọi trực tiếp | Callable đồng bộ vẫn chiếm thread loop cho đến khi trả về, làm task khác mất lượt | Trong phiếu thiết kế, tách callable chặn sang executor do một chủ sở hữu quản lý và await kết quả; đồng thời nêu giới hạn submit và hợp đồng dọn, không chỉ đổi tên hàm |
| Nuốt `CancelledError` để trả dictionary đang có | Hủy bị đổi thành thành công từng phần, có thể phá phối hợp của nhóm | Dọn trong `finally`; nếu bắt riêng hủy để ghi nhận thì phát lại sau cleanup, không trả bộ kết quả thiếu |
| Ghi “thread đã dừng” ngay khi người chờ bị hủy | Callable đã chạy có thể còn dùng tài nguyên; trả giấy phép không chứng minh nó đã kết thúc | Giữ danh tính và chủ sở hữu callable đến sự kiện kết thúc/đóng của nó; phân biệt số người chờ, số callable đang chạy và số chưa kết thúc |

## Bài thực hành

Làm độc lập từng bài bằng bảng hoặc trace trên giấy, không thực thi mã. Mỗi bài có trạng thái mới; chỉ dùng các mục và tham số được nêu, không mang bộ đếm từ bài trước sang. Các bài đi từ đếm trạng thái đến phát hiện sai lệch, kết thúc worker và tổng hợp vòng đời thread.

**Bài A.** Ở mốc 3 của trace thành công, thay `B = 2` bằng `B = 1`, giữ hai worker và lịch xử lý. Mục nào không thể được nhận ngay nếu A/B vẫn chờ? Viết lại `P`, `Q`, `A`, `U` ở trạng thái đó.

Đầu vào là đúng bốn mục A–D, producer đã nhận A/B và hai worker đang chờ cổng của chúng; chưa mục nào được xác nhận. Đầu ra là một dòng trạng thái sau khi C được nhận và producer chuẩn bị nhận D, kèm vị trí của D và phép kiểm `U = Q + A`.

**Bài B.** Một bản sửa đặt `queue.task_done()` ngay sau `get()` và trước `make_preview()`. Dựng phản ví dụ chỉ có A và cổng A đang đóng: `join()` có thể nói gì sai về xử lý nghiệp vụ? Vì sao một nhóm task còn sống không sửa lại ý nghĩa của sổ queue?

Dùng một worker, queue một chỗ và một phiên giả mới. Đầu ra gồm trace bốn mốc: nhận A, lấy A, xác nhận sớm, mở phiên rồi chờ cổng; ghi `P`, `D`, `U`, `Q` ở mốc cuối và phân biệt “`join` có thể qua” với “hàm lô đã trả”.

**Bài C.** Một bản sửa bỏ toàn bộ phần gửi `None` nhưng vẫn chờ thoát `TaskGroup` bình thường. Sau khi bốn mục đều xong, hai worker đang chờ điều gì? Phân biệt `join` của queue với việc task worker kết thúc.

Đầu vào là hai worker, queue hai chỗ, bốn kết quả A–D đã ghi đủ và `P = D = 4`. Không còn mục mới, không có yêu cầu hủy. Đầu ra là bảng ba dòng cho `join` lần đầu, hai worker và phạm vi nhóm, cùng mô tả cách sửa đường thành công mà không cần chạy bản sửa.

**Bài D.** Một thiết kế dùng semaphore hai giấy phép cho người chờ thread. Công việc X đã chạy rồi người chờ X bị hủy và trả giấy phép; công việc Y mới được nhận. Chỉ ra vì sao bộ đếm giấy phép không đủ chứng minh X đã giải phóng tài nguyên.

Đầu vào bổ sung: pool có `T = 2`; ban đầu X và Z chiếm hai thread và hai giấy phép. X còn ở bước X1 khi người chờ của nó bị hủy; Z cũng chưa xong. Sau đó Y lấy giấy phép vừa trả và submit đúng một callable. Đầu ra là bảng đếm người giữ giấy phép, callable đang chạy và callable đã submit nhưng chưa kết thúc tại ba mốc: ban đầu, sau hủy người chờ X, sau submit Y; thêm hai điều kiện cần có để ghi nhận X đã được dọn.

### Đáp án gợi ý bài thực hành

<details>
<summary>Mở đáp án A–D sau khi tự đối chiếu</summary>

- **A:** Khi A và B ở worker, producer có thể đưa C vào queue một chỗ; lần `put(D)` phải chờ. Tại mốc này `P = 3`, `Q = 1`, `A = 2`, `D = 0` và `U = 3`. D là ứng viên producer giữ nhưng chưa nhận vào queue.
- **B:** Sau khi lấy A và xác nhận sớm, `U` có thể về 0 dù A chưa qua cổng. `join` lúc đó chỉ phản ánh sổ đã bị xác nhận sai thời điểm. Nhóm vẫn có thể chờ worker, nhưng không khôi phục được ý nghĩa “xử lý xong” của `join` đã dùng sai.
- **C:** Hai worker chờ `get` trên queue rỗng; không còn ai đưa dấu dừng. `join` hoàn tất không kết thúc vòng lặp worker, nên đường thoát nhóm bình thường không hoàn tất như mong muốn.
- **D:** X vẫn có thể ở X1/X2 sau khi người chờ đã kết thúc. Phải theo dõi callable và việc đóng tài nguyên của nó; chỉ nhìn số giấy phép còn lại không đủ.

Chi tiết đầu ra để đối chiếu:

| Bài | Bằng chứng và giải thích |
|---|---|
| A | `U = 3 = 1 + 2`; D chưa góp vào `P` vì `put(D)` chưa hoàn tất. Queue một chỗ không có nghĩa toàn bộ đường đi chỉ giữ một mục |
| B | Trace: `put(A)` → `get(A)` → `task_done(A)` sớm → mở phiên/chờ cổng. Mốc cuối có `P=1`, `D=1`, `U=0`, `Q=0`, nhưng A chưa tạo giá trị. Vì vậy sổ cho phép `join` qua, còn nhóm vẫn có worker chưa xong; hàm lô chưa được chứng minh đã trả |
| C | `join` lần đầu: đã có thể qua vì `U=0`; worker 1 và 2: chờ `get`; phạm vi nhóm: chưa thoát bình thường. Sửa bằng hai dấu dừng, hai xác nhận tương ứng rồi chờ nhóm; cuối đường thành công `P=D=6` |
| D | Ban đầu: 2 người giữ phép, 2 callable chạy, 2 callable chưa kết thúc. Sau hủy người chờ X: 1, 2, 2. Sau submit Y: 2, 2, 3; Y đang chờ trong executor vì X/Z còn chiếm thread. Pool vẫn giữ giới hạn thực thi 2 nhưng sổ người chờ đã mất liên hệ với vòng đời X. Muốn ghi X đã dọn phải có bằng chứng callable X kết thúc và phần tài nguyên do nó sở hữu được trả; một chủ sở hữu còn tồn tại phải ghi nhận cả hai sự kiện đó |

</details>

## Câu hỏi tự kiểm tra

1. Hai coroutine worker có bắt buộc tương ứng với hai OS thread không? Vì sao `peak=1` vẫn có thể hợp lệ khi mọi cổng mở sẵn?
2. `TaskGroup` có tự phát hiện được lỗi nghiệp vụ nếu worker bắt lỗi rồi đổi nó thành một chuỗi kết quả bình thường không?
3. Vì sao xác nhận queue trong `finally` trên đường lỗi của bài không đồng nghĩa công bố lô thành công?
4. Dọn phiên trong bộ nhớ có chứng minh một thao tác ghi ở hệ thống khác đã được đảo ngược khi hủy không?
5. Vì sao dùng `Event` với lịch mở cổng xác định phù hợp phiếu đối chiếu hơn giả định “ngủ đủ lâu sẽ xong”?
6. Nếu yêu cầu của ứng dụng là tiếp tục công việc sau khi tiến trình khởi động lại, queue cục bộ trong sản phẩm mẫu còn đáp ứng hợp đồng không?

### Đáp án gợi ý tự kiểm tra

<details>
<summary>Mở đáp án 1–6 sau khi trả lời</summary>

1. **Không.** Hai task asyncio có thể dùng cùng thread event loop. Khi cổng đã bật, `wait()` có thể trả ngay; một worker có thể làm liên tiếp trước khi worker kia có lượt, nên giới hạn cần giữ là `peak <= 2`, không phải luôn bằng 2.
2. **Không.** Nhóm quản lý vòng đời và các ngoại lệ thực sự đi ra từ task; chuỗi trả về không mang ngữ nghĩa lỗi cho nhóm. Thiết kế này phải để lỗi xử lý truyền ra nếu muốn lỗi đó làm hỏng cả lô.
3. Xác nhận chỉ kết thúc trách nhiệm sổ queue đối với mục đã lấy. Nhóm vẫn báo lỗi hoặc hủy và không đi tới lệnh trả kết quả thành công; C/D chưa lấy cũng không được xác nhận thay.
4. **Không.** Đóng tài nguyên và đảo ngược nghiệp vụ là hai trách nhiệm khác nhau. Fixture không ghi ra ngoài; nếu có ghi thật, phải có hợp đồng giao dịch và đối chiếu trạng thái riêng, không suy ra từ `active=0`.
5. Cổng xác định điểm task được phép vượt qua, nên phiếu có quan hệ trước/sau rõ ràng và hữu hạn. Một khoảng ngủ không chứng minh task đã đến điểm cần kiểm tra; lịch mở cổng vẫn là giả định của ca, không phải bảo đảm lập lịch chung.
6. **Không.** Queue và bộ kết quả chỉ thuộc bộ nhớ của lời gọi lô. Tiếp tục sau khởi động lại đòi hỏi hợp đồng lưu giữ, nhận/xác nhận và phục hồi công việc khác; không thể gắn cam kết đó cho mẫu hiện tại.

</details>

## Checklist nghiệm thu

- [ ] Phiếu nêu rõ Python 3.12, tuple bốn mục A–D và bộ phiên/cổng mới cho từng ca.
- [ ] Thiết kế có đúng hai worker, queue sức chứa dương bằng hai và không tạo task cho từng mục.
- [ ] Ở từng mốc ổn định của pha nghiệp vụ, bảng thỏa `Q <= 2`, `A <= 2` và `U = P - D = Q + A`.
- [ ] Mỗi `get` thành công có đúng một `task_done`; không có xác nhận cho mục chưa lấy hoặc xác nhận sớm khi còn xử lý.
- [ ] Trace thành công cho đủ bốn chuỗi xem trước đúng theo mã; `opened=closed=4`, `active=0`, `peak<=2`.
- [ ] Đường thành công tính thêm hai dấu dừng vào sổ, có `P=D=6` và hai worker kết thúc trước khi trả kết quả.
- [ ] Trace lỗi A và trace hủy lô đều đóng hai phiên đã mở, không trả thành công và không giả xử lý C/D còn trong queue.
- [ ] Các ca đầu vào rỗng, cấu hình không dương, mã trùng và thiếu cổng có kết luận trước khi tạo worker như mục 10.
- [ ] Phiếu nhận diện lời gọi đồng bộ chặn bằng điểm thực thi/điểm await, không chỉ căn cứ vào chữ `async def`.
- [ ] Trace thread tách người chờ bị hủy khỏi callable kết thúc và tài nguyên được trả; không dùng giấy phép làm bằng chứng thay thế.
- [ ] Phạm vi sở hữu được nêu cho CLI hoặc dịch vụ giả định; không hứa queue trong bộ nhớ tiếp tục sau khởi động lại.
- [ ] Bằng chứng nghiệm thu chỉ gồm đọc mã, bảng và trace hữu hạn; không yêu cầu chạy mã, cài đặt, gọi API hay thử trên ứng dụng đang hoạt động.

## Kết luận thiết kế

Một đường xử lý async có giới hạn cần đồng thời trả lời ba việc: nhận bao nhiêu mục, cho bao nhiêu mục làm việc và ai chịu trách nhiệm khi phải dừng. Hai worker cộng queue hai chỗ làm giới hạn trong đồ án nhìn thấy được; `TaskGroup`, xác nhận queue đúng chỗ và phiên có phạm vi giúp đọc rõ vòng đời.

Khi nối thêm thư viện đồng bộ, cần phân tích lại chủ sở hữu và đường hủy. Hoàn tất task chờ, hoàn tất callable và hoàn tất việc đóng tài nguyên là ba sự kiện có thể khác nhau. Chỉ ghi nhận điều mà trace và hợp đồng của từng lớp thực sự chứng minh.

## Tài liệu tham khảo

- [Python 3.12: Coroutines and Tasks](https://docs.python.org/3.12/library/asyncio-task.html)  
  Tra Task Groups, Task Cancellation và Running in Threads để đối chiếu phạm vi nhóm, truyền hủy và giới hạn của `to_thread`.
- [Python 3.12: Queues](https://docs.python.org/3.12/library/asyncio-queue.html)  
  Tra `maxsize`, `put`, `get`, `task_done` và `join` để kiểm tra sổ mục chưa được xác nhận.
- [Python 3.12: Synchronization Primitives](https://docs.python.org/3.12/library/asyncio-sync.html)  
  Tra `Event` và `Semaphore` để phân biệt cổng điều phối fixture với bộ đếm giấy phép.
- [Python 3.12: Developing with asyncio](https://docs.python.org/3.12/library/asyncio-dev.html)  
  Tra Concurrency and Multithreading và Running Blocking Code để nhận diện công việc chiếm thread event loop.
- [Python 3.12: concurrent.futures](https://docs.python.org/3.12/library/concurrent.futures.html)  
  Tra `Executor.shutdown`, `Future.cancel` và `ThreadPoolExecutor` để phân biệt việc chưa bắt đầu với callable đã chạy.
- [Python 3.12: contextlib](https://docs.python.org/3.12/library/contextlib.html)  
  Tra `asynccontextmanager` để đối chiếu cấu trúc phạm vi sử dụng và cleanup quanh `yield`.
