# Chạy nhập xuất bằng worker nền và chuyển kết quả về luồng GUI để cập nhật an toàn

> **Trọng tâm bài học:** Tách nhập/xuất tệp cục bộ sang worker và chuyển dữ liệu kết quả về luồng GUI mà không chặn event loop. **Nguyên tắc cốt lõi:** GUI sở hữu widget và mô hình, worker sở hữu I/O; chỉ thông điệp kết thúc đúng `job_id` cùng trạng thái luồng đã dừng mới cho phép GUI hoàn tất vòng đời job.

## Mục tiêu học tập

- Phân định quyền sở hữu widget, mô hình, ảnh chụp xuất và tài nguyên tệp giữa GUI với worker.
- Thiết kế hợp đồng `Progress`, `Imported`, `Exported`, `Cancelled`, `Failed` kèm `job_id` để phân biệt tiến độ với kết quả cuối.
- Truy vết cách `after()` và `get_nowait()` chuyển kết quả về GUI mà không chờ I/O trong callback.
- Xác định điểm commit của nhập và xuất, rồi suy luận mô hình hoặc tệp đích còn nguyên trong từng nhánh lỗi.
- Đối chiếu ảnh chụp bất biến, kiểm tra CSV và giới hạn tài nguyên với một đầu vào cụ thể.
- Thiết kế hủy hợp tác và đóng cửa sổ chỉ sau khi worker dừng, không dùng `join()` chặn event loop.

Trong dự án quản lý công việc desktop, nút **Nhập CSV** có thể phải đọc, giải mã và kiểm tra nhiều bản ghi. Nút **Xuất CSV** phải ghi ra đĩa và xử lý lỗi quyền truy cập. Nếu làm tất cả ngay trong callback của nút, cửa sổ có thể ngừng vẽ lại, không nhận thao tác và trông như bị treo. Chuyển việc sang một luồng khác mới giải quyết một nửa vấn đề: nửa còn lại là nhận kết quả, xử lý lỗi và đóng ứng dụng mà không làm hỏng trạng thái.

Bài này xây dựng thiết kế tham chiếu cho một ứng dụng Python hư cấu chỉ quản lý công việc cá nhân trên máy. Phạm vi là nhập/xuất tệp cục bộ do người dùng chủ động chọn, không phải trình quản lý tiến trình của hệ điều hành. Mọi tên công việc, CSV và vết sự kiện đều là dữ liệu tổng hợp. Các đoạn mã là minh họa tĩnh, không phải kết quả đã chạy hay bằng chứng kiểm thử GUI.

Thiết kế nằm trong mạch xây dựng và phát hành ứng dụng Python: tách nghiệp vụ khỏi giao diện, quản lý vòng đời tài nguyên, xác định hợp đồng lỗi và tạo điểm kiểm chứng độc lập. Không cần máy chủ WSGI/ASGI, API hay dịch vụ tác vụ nền cho một lần xuất tệp trên desktop.

## Điều kiện đọc

Ví dụ dùng cú pháp Python 3.12, thư viện chuẩn `threading`, `queue`, `csv`, `tempfile` và `tkinter`. Giả định người học đã biết callback, lớp dữ liệu, ngoại lệ và context manager. Cần phân biệt **luồng** với **tiến trình**: các luồng trong cùng tiến trình có thể cùng nhìn thấy đối tượng Python, nên việc chia sẻ đối tượng không tự động trở thành an toàn.

## 1. Event loop phải được trả quyền điều khiển

Luồng GUI trong bài là luồng chính, nơi tạo `Tk`. Event loop nhận sự kiện chuột, bàn phím, vẽ lại và callback hẹn giờ. Một callback đọc tệp quá lâu sẽ giữ luồng đó bận; thay đổi nhãn “Đang nhập” ngay trước khi đọc không bảo đảm nhãn được vẽ ngay.

Tài liệu Tkinter mô tả cơ chế chuyển một số lời gọi từ luồng khác sang hàng đợi Tcl/Tk, nhưng cơ chế này có điều kiện và phụ thuộc event loop. Quy ước thiết kế ở đây chặt hơn: **mọi lời gọi Tkinter đều ở luồng tạo `Tk`**. Worker không giữ widget, không gọi `StringVar.set()`, `messagebox`, `destroy()` hoặc cả `root.after()`. GUI tự đặt lịch đọc hàng đợi. Quy ước này tránh lệ thuộc vào hành vi xuyên luồng của từng bản Tcl/Tk. [Tài liệu Tkinter: Threading model](https://docs.python.org/3.12/library/tkinter.html#threading-model).

```text
Luồng GUI                               Worker nhập/xuất
----------                              ----------------
Hỏi người dùng chọn tệp
Tạo yêu cầu + job_id
Chụp dữ liệu xuất bất biến  -----------> Đọc/ghi/kiểm tra tệp
Trả callback về event loop              Kiểm tra yêu cầu hủy
                                        Gửi Progress qua Queue
Callback after() lấy sự kiện <---------- Gửi đúng một kết quả kết thúc
Cập nhật widget, mô hình
Thu hồi worker khi đã kết thúc
```

Sơ đồ sau biểu diễn cùng ranh giới sở hữu, với đường quay lại event loop tách khỏi đường I/O:

```mermaid
flowchart TD
    A["GUI: chọn tệp và tạo job_id"] --> B["GUI: tạo Event và ảnh chụp bất biến"]
    B --> C["Khởi động worker"]
    C --> D["GUI: trả quyền cho event loop"]
    C --> E["Worker: đọc hoặc ghi, kiểm tra và quan sát hủy"]
    E --> F["Queue: Progress hoặc kết quả kết thúc"]
    D --> G["GUI: callback after lấy bằng get_nowait"]
    F --> G
    G --> H{"Đúng job_id hiện tại?"}
    H -->|Không| I["Bỏ qua sự kiện cũ"]
    H -->|Có| J{"Terminal và worker đã dừng?"}
    J -->|Chưa| D
    J -->|Rồi| K{"Đang đóng cửa sổ?"}
    K -->|Không| L["GUI: áp dụng kết quả và mở nút"]
    K -->|Có| M["GUI: hủy cửa sổ, không áp dụng kết quả nhập"]
    I --> D
```

Nhánh “chưa” vẫn có thể cập nhật nhãn tiến độ hoặc giữ terminal để chờ; nó không commit dữ liệu nhập. Các mũi tên từ GUI và worker không có nghĩa hai bên được phép cùng sửa widget.

Đưa `time.sleep()` vào callback, gọi `future.result()` khi tác vụ chưa xong, `thread.join()` không giới hạn hoặc `queue.get()` chặn đều có thể làm cửa sổ đứng. Gọi `root.update()` trong vòng lặp nhập không thay thế kiến trúc worker: nó có thể xử lý lồng các thao tác khác khi mô hình đang ở trạng thái dở dang.

Đọc/ghi tệp là công việc có thời gian chờ I/O, nên một worker thread là lựa chọn hợp lý cho ví dụ này. Nó không bảo đảm xử lý CSV nặng CPU nhanh hơn. Nếu biến đổi dữ liệu chiếm CPU rất lâu, cần đánh giá chia lô hoặc tiến trình riêng; vẫn phải chuyển kết quả về GUI bằng một giao thức rõ ràng. [Tài liệu threading](https://docs.python.org/3.12/library/threading.html).

## 2. Chọn quyền sở hữu trước khi chọn thư viện

Một thiết kế ít chia sẻ dữ liệu thường dễ kiểm chứng hơn một thiết kế có nhiều khóa.

| Thành phần | Bên sở hữu | Quy tắc |
|---|---|---|
| Widget, biến Tkinter, danh sách đang hiển thị | GUI | Chỉ đọc/ghi tại luồng GUI |
| Mô hình công việc hiện tại | GUI | Worker không sửa trực tiếp |
| Ảnh chụp dữ liệu xuất | Tạo ở GUI, worker chỉ đọc | `tuple` chứa các `Task` bất biến |
| Danh sách nhập đang xây dựng | Worker | Chưa công bố cho GUI khi còn kiểm tra |
| Tệp đang đọc, tệp tạm đang ghi | Worker | Mở và đóng trong worker bằng `with` |
| Kết quả và tiến độ | Queue | Gửi đối tượng dữ liệu, không gửi widget |
| Yêu cầu hủy | GUI đặt, worker đọc | Một `Event` mới cho mỗi job |
| Trạng thái vòng đời job | GUI | Worker chỉ báo sự kiện, không bật/tắt nút |

`tuple(tasks)` không đủ nếu từng phần tử là `dict` còn bị GUI sửa. Ảnh chụp phải không chứa cấu trúc con khả biến có thể đổi trong khi worker đọc. Ví dụ dùng `Task` bất biến, tất cả trường cũng là kiểu bất biến.

Trong bản tối giản, chỉ cho phép **một job nhập hoặc xuất đang hoạt động**. Khóa các nút có thể sửa mô hình trong thời gian đó. Ứng dụng lớn có thể cho chỉnh sửa khi xuất, nhưng phải thông báo rằng tệp phản ánh ảnh chụp tại thời điểm bắt đầu, không phải trạng thái mới nhất khi ghi xong.

## 3. Hợp đồng dữ liệu và trạng thái job

Quy ước CSV của bài:

- Mã hóa UTF-8; nhập chấp nhận BOM UTF-8.
- Dòng tiêu đề chính xác: `id,title,done`, đúng thứ tự.
- `id` là số nguyên dương, dùng từ 1 đến 10 chữ số ASCII, không trùng sau khi chuyển thành số.
- `title` sau khi bỏ khoảng trắng hai đầu phải có từ 1 đến 200 ký tự, không có ký tự điều khiển ASCII.
- `done` chỉ là `0` hoặc `1`.
- Tối đa 5.000 công việc và tối đa 2 MiB nội dung tệp CSV trong thiết kế minh họa.
- Tệp chỉ có header hợp lệ biểu diễn danh sách rỗng. Nhập là **thay toàn bộ**, không phải gộp.

Giới hạn trên là quyết định của ứng dụng mẫu, không phải giới hạn của CSV hay Python. Chúng giúp có giới hạn tài nguyên rõ ràng và giới hạn số thông điệp tiến độ.

```csv
id,title,done
1,Soạn mô tả bản phát hành,0
2,Rà soát biểu tượng cửa sổ,1
3,"Viết hướng dẫn nhập, xuất",0
```

Không dùng `line.split(',')`: dấu phẩy trong tiêu đề được đặt trong dấu nháy. Bộ đọc CSV chịu trách nhiệm cú pháp, còn ứng dụng chịu trách nhiệm ý nghĩa trường. Khi dùng tệp văn bản với `csv`, tài liệu khuyến nghị `newline=""`; bộ đọc mặc định cũng không tự đổi các trường thành số hoặc boolean. [Tài liệu csv](https://docs.python.org/3.12/library/csv.html).

### Thông điệp đi qua hàng đợi

| Thông điệp | Ý nghĩa | GUI được làm gì? |
|---|---|---|
| `Progress` | Đã xử lý một số bản ghi | Cập nhật nhãn/tiến độ, chưa commit dữ liệu |
| `Imported` | Toàn bộ dữ liệu đã hợp lệ | Thay mô hình một lần |
| `Exported` | Tệp đích đã được thay thành công | Thông báo đã lưu ảnh chụp |
| `Cancelled` | Worker quan sát cờ hủy trước điểm commit | Giữ mô hình/tệp đích cũ |
| `Failed` | Tác vụ không hoàn thành theo hợp đồng | Hiện thông báo phù hợp, cho phép thử lại |

Bốn loại cuối là **kết quả kết thúc**. Mỗi worker phải gửi đúng một kết quả kết thúc trong những đường thoát thông thường được xử lý. Mất điện, tiến trình bị buộc dừng hoặc cạn bộ nhớ không nằm trong bảo đảm này.

Mỗi thông điệp có `job_id`, là số tăng dần do GUI cấp. Không dùng mã luồng làm mã job vì mã luồng có thể được tái sử dụng. Nếu nhận thông điệp thuộc job cũ, GUI bỏ qua thay vì ghi đè kết quả mới.

```text
IDLE -> RUNNING -> có kết quả kết thúc + luồng đã dừng -> IDLE
           |
           +-> CANCEL_REQUESTED -> chờ kết quả thực tế -> IDLE

IDLE/RUNNING -> CLOSING -> worker đã dừng -> DESTROYED
```

“Đã bấm hủy” không đồng nghĩa “đã hủy”. Worker có thể đã qua điểm commit trước khi nhìn thấy cờ. Kết quả thực tế quyết định thông báo cuối, không phải thứ tự người dùng nhìn thấy các nhãn trên màn hình.

## 4. Mã tham chiếu: mô hình, giao thức và worker

Các khối mã từ mục 4 đến mục 6 được hiểu là các phần liên tiếp của cùng một mô-đun minh họa. Chúng không được thực thi trong tài liệu này. Giao diện mẫu chỉ hiển thị tối đa 50 dòng để không biến khâu nhận kết quả thành một lần vẽ hàng nghìn widget.

### 4.1. Mô hình bất biến và tín hiệu hủy

```python
from __future__ import annotations

import csv
import io
import logging
import os
import tempfile
import tkinter as tk
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, Queue
from threading import Event, Thread
from typing import Literal
from tkinter import filedialog, messagebox, ttk

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5_000
MAX_TITLE = 200
PROGRESS_EVERY = 100
HEADER = ("id", "title", "done")
Mode = Literal["import", "export"]
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class Task:
    id: int
    title: str
    done: bool


@dataclass(frozen=True, slots=True)
class Progress:
    job_id: int
    processed: int
    total: int | None


@dataclass(frozen=True, slots=True)
class Imported:
    job_id: int
    tasks: tuple[Task, ...]


@dataclass(frozen=True, slots=True)
class Exported:
    job_id: int
    count: int
    filename: str


@dataclass(frozen=True, slots=True)
class Cancelled:
    job_id: int


@dataclass(frozen=True, slots=True)
class Failed:
    job_id: int
    message: str


Terminal = Imported | Exported | Cancelled | Failed
WorkerEvent = Progress | Terminal


class InvalidData(ValueError):
    pass


class CancelRequested(Exception):
    pass


def check_cancel(cancel: Event) -> None:
    if cancel.is_set():
        raise CancelRequested()
```

`Event.set()` đặt cờ và `is_set()` đọc cờ. Không thể dùng nó để cưỡng bức chấm dứt thread đang nằm trong một lời gọi I/O. Mỗi vòng xử lý bản ghi và trước commit đều cần điểm kiểm tra hủy. Không tái dùng rồi `clear()` cùng một cờ cho job mới khi job cũ còn sống. [Tài liệu Event](https://docs.python.org/3.12/library/threading.html#event-objects).

### 4.2. Nhập vào vùng làm việc riêng

Ở đây đọc nhiều nhất `MAX_BYTES + 1` byte trong worker rồi mới giải mã. Vì có giới hạn nhỏ rõ ràng, cách này đơn giản và không phụ thuộc vào một phép `stat()` có thể lỗi thời nếu tệp thay đổi. Nó không phải bộ nhập streaming cho dữ liệu rất lớn.

```python
def parse_task(row: list[str], record_no: int, seen: set[int]) -> Task:
    if len(row) != 3:
        raise InvalidData(f"Bản ghi {record_no}: cần đúng 3 cột.")

    raw_id, raw_title, raw_done = row
    if not (raw_id.isascii() and raw_id.isdecimal()):
        raise InvalidData(f"Bản ghi {record_no}: id phải là chữ số ASCII.")
    # Giới hạn độ dài trước int(), độc lập với giới hạn chuyển đổi của Python.
    if len(raw_id) > 10:
        raise InvalidData(f"Bản ghi {record_no}: id quá dài.")
    task_id = int(raw_id)
    if task_id <= 0 or task_id in seen:
        raise InvalidData(f"Bản ghi {record_no}: id phải dương và không trùng.")

    title = raw_title.strip()
    if not 1 <= len(title) <= MAX_TITLE:
        raise InvalidData(f"Bản ghi {record_no}: độ dài tiêu đề không hợp lệ.")
    if any(ord(char) < 32 or ord(char) == 127 for char in title):
        raise InvalidData(f"Bản ghi {record_no}: tiêu đề có ký tự điều khiển.")
    if raw_done not in {"0", "1"}:
        raise InvalidData(f"Bản ghi {record_no}: done chỉ nhận 0 hoặc 1.")

    seen.add(task_id)
    return Task(task_id, title, raw_done == "1")


def read_tasks(
    path: Path,
    cancel: Event,
    events: Queue[WorkerEvent],
    job_id: int,
) -> tuple[Task, ...]:
    check_cancel(cancel)
    with path.open("rb") as source:
        payload = source.read(MAX_BYTES + 1)
    check_cancel(cancel)
    if len(payload) > MAX_BYTES:
        raise InvalidData("Tệp nhập vượt giới hạn 2 MiB.")

    text = payload.decode("utf-8-sig")
    tasks: list[Task] = []
    seen: set[int] = set()
    with io.StringIO(text, newline="") as source:
        reader = csv.reader(source, strict=True)
        if next(reader, None) != list(HEADER):
            raise InvalidData("Header phải đúng thứ tự id,title,done.")
        for record_no, row in enumerate(reader, start=1):
            check_cancel(cancel)
            if record_no > MAX_ROWS:
                raise InvalidData("Tệp nhập vượt giới hạn 5.000 công việc.")
            tasks.append(parse_task(row, record_no, seen))
            if record_no % PROGRESS_EVERY == 0:
                events.put(Progress(job_id, record_no, None))

    check_cancel(cancel)
    return tuple(tasks)
```

Nếu bản ghi thứ 101 sai, 100 bản ghi đầu chỉ tồn tại trong biến cục bộ `tasks` của worker. GUI chưa thay mô hình, nên không phải tìm cách “gỡ” 100 thay đổi. `record_no` là thứ tự bản ghi dữ liệu sau header, không được quảng cáo là số dòng vật lý vì một bản ghi CSV có thể trải qua nhiều dòng. Bộ đọc vẫn có thể từ chối trường quá lớn theo giới hạn nội bộ của `csv`; lỗi đó sẽ được phân loại là lỗi cú pháp/giới hạn bộ đọc, không bị nuốt mất.

Không đếm tổng số bản ghi bằng số ký tự xuống dòng. Với nhập, `total=None` nghĩa là chưa biết tổng; GUI hiển thị “đã kiểm tra N bản ghi”, không bịa ra phần trăm. Tiến độ kiểm tra cũng không phải số bản ghi đã lưu vào mô hình.

### 4.3. Xuất vào tệp tạm, commit bằng thay thế

Nếu ghi thẳng vào đích bằng chế độ `"w"`, tệp cũ có thể bị cắt về rỗng trước khi xuất xong. Thay vào đó, tạo tệp tạm trong cùng thư mục, ghi và đóng xong rồi mới thay đích. `NamedTemporaryFile(delete=False)` đòi hỏi chương trình tự dọn tệp. Phải đóng tệp tạm trước khi thay để tránh phụ thuộc cách hệ điều hành xử lý tệp đang mở. [Tài liệu tempfile](https://docs.python.org/3.12/library/tempfile.html#tempfile.NamedTemporaryFile).

```python
def write_tasks(
    path: Path,
    snapshot: tuple[Task, ...],
    cancel: Event,
    events: Queue[WorkerEvent],
    job_id: int,
) -> None:
    if len(snapshot) > MAX_ROWS:
        raise InvalidData("Ảnh chụp vượt giới hạn 5.000 công việc.")
    check_cancel(cancel)
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=".task-export-",
            suffix=".tmp",
            delete=False,
        ) as target:
            temp_path = Path(target.name)
            writer = csv.writer(target, lineterminator="\n")
            writer.writerow(HEADER)
            for count, task in enumerate(snapshot, start=1):
                check_cancel(cancel)
                writer.writerow((task.id, task.title, int(task.done)))
                if count % PROGRESS_EVERY == 0:
                    events.put(Progress(job_id, count, len(snapshot)))
            target.flush()
            # Không tuyên bố đây là bảo đảm sống sót qua mọi sự cố nguồn điện.

        if temp_path.stat().st_size > MAX_BYTES:
            raise InvalidData("Tệp xuất vượt giới hạn 2 MiB.")
        check_cancel(cancel)
        os.replace(temp_path, path)  # Điểm commit của thao tác xuất.
        temp_path = None
        # Không kiểm tra hủy sau replace: đích đã đổi thì phải báo Exported.
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
```

Tệp tạm cùng thư mục giúp tránh trường hợp đổi tên qua hai hệ thống tệp. Tài liệu mô tả `os.replace()` có thể thay tệp đích sẵn có khi được phép; nếu thành công, thao tác đổi tên là nguyên tử theo yêu cầu POSIX. Tuy vậy, đây không phải bảo đảm chống mất điện, sao lưu, giữ nguyên metadata hay điều phối nhiều chương trình cùng ghi. [Tài liệu os.replace](https://docs.python.org/3.12/library/os.html#os.replace).

**Các giả định cần nói rõ:** chỉ ứng dụng này ghi vào đích trong thời gian xuất; người dùng đã chấp thuận thay tệp nếu nó tồn tại; thư mục đích là thư mục cục bộ họ được phép dùng. Hộp thoại xác nhận ghi đè không phải khóa liên tiến trình. Khi cần nhiều bên cùng ghi, phải bổ sung chính sách xung đột/version hoặc cơ chế phối hợp riêng.

Sau khi đóng tệp tạm, worker cũng kiểm tra kích thước byte để không tạo một tệp xuất vượt giới hạn nhập của chính ứng dụng. Mô hình GUI phải luôn giữ cùng bất biến về id, tiêu đề và trạng thái như bộ nhập; mọi luồng thêm/sửa công việc sau này phải dùng chung quy tắc đó. Nếu hủy trước `os.replace()`, đích cũ chưa bị thay. Nếu yêu cầu hủy đến ngay sau lần kiểm tra cuối, `replace()` vẫn có thể diễn ra; kết quả phải là `Exported`. Nếu xóa tệp tạm thất bại trong `finally`, ngoại lệ được đưa về nhánh lỗi I/O, không giả vờ dọn dẹp thành công. Có thể còn tệp `.task-export-*.tmp` cần xử lý; không tự xóa hàng loạt các tệp khác cùng mẫu tên.

### 4.4. Một cửa ra cho kết quả kết thúc

Worker nhận dữ liệu thuần và các primitive giao tiếp. Nó không nhận `self` của cửa sổ. Tất cả ngoại lệ nghiệp vụ được quy thành thông điệp trước khi rời worker.

```python
def run_job(
    job_id: int,
    mode: Mode,
    path: Path,
    snapshot: tuple[Task, ...],
    cancel: Event,
    events: Queue[WorkerEvent],
) -> None:
    terminal: Terminal
    try:
        if mode == "import":
            imported = read_tasks(path, cancel, events, job_id)
            terminal = Imported(job_id, imported)
        elif mode == "export":
            write_tasks(path, snapshot, cancel, events, job_id)
            terminal = Exported(job_id, len(snapshot), path.name)
        else:
            raise ValueError("Mode nội bộ không hợp lệ")
    except CancelRequested:
        terminal = Cancelled(job_id)
    except InvalidData as exc:
        terminal = Failed(job_id, str(exc))
    except UnicodeError:
        terminal = Failed(job_id, "Tệp nhập không giải mã được bằng UTF-8.")
    except csv.Error:
        terminal = Failed(job_id, "CSV sai cú pháp hoặc vượt giới hạn bộ đọc.")
    except OSError:
        terminal = Failed(
            job_id,
            "Không hoàn tất được thao tác tệp. Kiểm tra quyền, dung lượng "
            "và khả năng dọn tệp tạm trước khi thử lại.",
        )
    except Exception as exc:
        # Chỉ ghi loại lỗi, không ghi nội dung công việc hoặc đường dẫn đầy đủ.
        logger.error("Worker job=%s error_type=%s", job_id, type(exc).__name__)
        terminal = Failed(job_id, "Có lỗi nội bộ khi xử lý tác vụ.")

    events.put(terminal)
```

`except Exception` ở ranh giới worker nhằm tránh GUI chờ vô hạn trong các lỗi thông thường không lường trước. Nó không thay thế xử lý cụ thể ở các nhánh trên và không bắt `BaseException`. Ứng dụng phát hành cần kênh chẩn đoán phù hợp, có chính sách bảo vệ nội dung tệp và đường dẫn riêng tư. Không hiện nguyên traceback hoặc `str(OSError)` như thông báo mặc định cho người dùng.

## 5. GUI khởi động worker bằng yêu cầu bất biến

Mã sau tạo phần giao diện tối thiểu: nhập, xuất, hủy, nhãn tiến độ và một danh sách xem trước. Mô hình ban đầu gồm ba công việc hư cấu. Trong ứng dụng đầy đủ, các nút thêm/sửa/xóa cũng phải tuân theo trạng thái bận.

```python
@dataclass(slots=True)
class ActiveJob:
    job_id: int
    thread: Thread
    cancel: Event
    terminal: Terminal | None = None


class TaskManager:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.tasks = (
            Task(1, "Soạn mô tả bản phát hành", False),
            Task(2, "Rà soát biểu tượng cửa sổ", True),
            Task(3, "Viết hướng dẫn nhập, xuất", False),
        )
        self.events: Queue[WorkerEvent] = Queue()
        self.active: ActiveJob | None = None
        self.next_job_id = 0
        self.closing = False
        self.after_id: str | None = None

        root.title("Quản lý công việc minh họa")
        frame = ttk.Frame(root, padding=12)
        frame.pack(fill="both", expand=True)
        actions = ttk.Frame(frame)
        actions.pack(fill="x")
        self.import_button = ttk.Button(
            actions, text="Nhập CSV", command=self.on_import
        )
        self.export_button = ttk.Button(
            actions, text="Xuất CSV", command=self.on_export
        )
        self.cancel_button = ttk.Button(
            actions, text="Hủy", command=self.on_cancel, state="disabled"
        )
        for button in (
            self.import_button, self.export_button, self.cancel_button
        ):
            button.pack(side="left", padx=3)
        self.status = tk.StringVar(root, value="Sẵn sàng")
        self.count = tk.StringVar(root)
        ttk.Label(frame, textvariable=self.status, wraplength=550).pack(anchor="w")
        ttk.Label(frame, textvariable=self.count).pack(anchor="w")
        self.preview = tk.Listbox(frame, width=70, height=10)
        self.preview.pack(fill="both", expand=True)
        self.refresh_preview()
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.after_id = root.after(50, self.poll_events)

    def refresh_preview(self) -> None:
        self.preview.delete(0, tk.END)
        for task in self.tasks[:50]:
            mark = "x" if task.done else " "
            self.preview.insert(tk.END, f"[{mark}] {task.id}: {task.title}")
        self.count.set(
            f"Có {len(self.tasks)} công việc; xem trước tối đa 50 công việc."
        )

    def set_busy(self, busy: bool) -> None:
        state = "disabled" if busy or self.closing else "normal"
        self.import_button.configure(state=state)
        self.export_button.configure(state=state)
        cancel_state = "normal" if busy and not self.closing else "disabled"
        self.cancel_button.configure(state=cancel_state)

    def on_import(self) -> None:
        if self.active is not None or self.closing:
            return
        if not messagebox.askyesno(
            "Thay danh sách",
            "Nhập thành công sẽ thay toàn bộ danh sách hiện tại. Tiếp tục?",
            parent=self.root,
        ):
            return
        selected = filedialog.askopenfilename(
            parent=self.root,
            title="Chọn CSV công việc",
            filetypes=[("CSV", "*.csv")],
        )
        if selected and not self.closing:
            self.start_job("import", Path(selected))

    def on_export(self) -> None:
        if self.active is not None or self.closing:
            return
        selected = filedialog.asksaveasfilename(
            parent=self.root,
            title="Lưu ảnh chụp công việc",
            defaultextension=".csv",
            filetypes=[("CSV", "*.csv")],
            confirmoverwrite=True,
        )
        if selected and not self.closing:
            self.start_job("export", Path(selected))

    def start_job(self, mode: Mode, path: Path) -> None:
        if self.active is not None or self.closing:
            return
        self.next_job_id += 1
        job_id = self.next_job_id
        cancel = Event()
        snapshot = self.tasks if mode == "export" else ()
        worker = Thread(
            target=run_job,
            args=(job_id, mode, path, snapshot, cancel, self.events),
            name=f"task-file-{job_id}",
            daemon=False,
        )
        self.active = ActiveJob(job_id, worker, cancel)
        self.set_busy(True)
        self.status.set("Đang nhập..." if mode == "import" else "Đang xuất...")
        try:
            worker.start()
        except RuntimeError:
            self.active = None
            self.set_busy(False)
            self.status.set("Không khởi động được worker; chưa xử lý tệp.")

    def on_cancel(self) -> None:
        if self.active is None or self.closing:
            return
        self.active.cancel.set()
        self.cancel_button.configure(state="disabled")
        self.status.set("Đã yêu cầu hủy; đang chờ kết quả cuối.")
```

`Thread(target=run_job, ...)` truyền hàm, không phải `target=run_job(...)`, vì dạng có ngoặc gọi hàm ngay trên GUI. Cũng không gọi `worker.run()` thay cho `start()`: khi đó công việc vẫn chạy ngay trên luồng gọi.

Luồng không phải daemon để quá trình thoát không tự bỏ ngang một lần ghi. Tài liệu cảnh báo daemon thread có thể bị dừng đột ngột khi tắt trình thông dịch; dừng có kiểm soát cần tín hiệu và quản lý vòng đời. [Tài liệu vòng đời Thread](https://docs.python.org/3.12/library/threading.html#thread-objects).

## 6. GUI lấy kết quả và đóng cửa sổ mà không chặn

Các phương thức dưới đây vẫn thuộc lớp `TaskManager`. Chúng được gọi bởi event loop, không bởi worker.

```python
    def poll_events(self) -> None:
        self.after_id = None
        # Giới hạn số sự kiện một lượt để nhường thời gian cho vẽ và nhập liệu.
        for _ in range(64):
            try:
                event = self.events.get_nowait()
            except Empty:
                break
            try:
                active = self.active
                if active is None or event.job_id != active.job_id:
                    continue
                if isinstance(event, Progress):
                    if not self.closing and not active.cancel.is_set():
                        if event.total is None:
                            self.status.set(
                                f"Đã kiểm tra {event.processed} bản ghi..."
                            )
                        else:
                            self.status.set(
                                f"Đã ghi {event.processed}/{event.total} "
                                "bản ghi vào tệp tạm..."
                            )
                else:
                    active.terminal = event
            finally:
                self.events.task_done()

        active = self.active
        if (
            active is not None
            and active.terminal is not None
            and not active.thread.is_alive()
        ):
            active.thread.join(timeout=0)
            terminal = active.terminal
            self.active = None
            if not self.closing:
                self.apply_terminal(terminal)

        if self.closing and self.active is None:
            self.destroy_window()
            return
        self.after_id = self.root.after(50, self.poll_events)

    def apply_terminal(self, terminal: Terminal) -> None:
        self.set_busy(False)
        if isinstance(terminal, Imported):
            self.tasks = terminal.tasks
            self.refresh_preview()
            self.status.set(f"Đã nhập {len(self.tasks)} công việc.")
        elif isinstance(terminal, Exported):
            self.status.set(
                f"Đã xuất {terminal.count} công việc vào {terminal.filename}."
            )
        elif isinstance(terminal, Cancelled):
            self.status.set("Đã hủy trước điểm commit; dữ liệu cũ được giữ.")
        else:
            self.status.set(terminal.message)

    def on_close(self) -> None:
        if self.closing:
            return
        self.closing = True
        self.set_busy(self.active is not None)
        if self.active is None:
            self.destroy_window()
        else:
            self.active.cancel.set()
            self.status.set("Đang chờ worker dừng trước khi đóng cửa sổ...")

    def destroy_window(self) -> None:
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.root.destroy()


# Điểm ghép tĩnh vào ứng dụng desktop, không thực thi trong bài học:
# root = tk.Tk()
# app = TaskManager(root)
# root.mainloop()
```

### Vì sao có cả terminal và is_alive()?

Worker có thể vừa `put(Imported(...))` nhưng chưa thực sự rời hàm. GUI nhận kết quả, giữ nó trong `ActiveJob.terminal`, rồi chỉ thu hồi khi luồng đã dừng. Điều này bảo đảm không mở job kế tiếp trong lúc job cũ vẫn còn sống. `join(timeout=0)` ở đây không chờ; không được thay bằng `join()` không giới hạn trong callback.

### Vì sao không kiểm tra empty() trước get()?

`Queue` cung cấp cơ chế đồng bộ cho việc chuyển thông điệp. `empty()` và `qsize()` chỉ là quan sát tại một thời điểm, không phải phép đặt chỗ cho lần đọc kế tiếp. Dùng `get_nowait()` và xử lý `Empty` trực tiếp tránh chuyển sang một lần đọc chặn ngoài ý muốn. Ví dụ gọi `task_done()` tương ứng với mỗi lần lấy sự kiện; không dùng `Queue.join()` để chờ trên GUI. [Tài liệu Queue](https://docs.python.org/3.12/library/queue.html#queue-objects).

### Vì sao hàng đợi không có maxsize?

Trong đúng thiết kế này, mỗi job tối đa 5.000 hàng, chỉ phát tiến độ mỗi 100 hàng và có một terminal: nhiều nhất 50 sự kiện tiến độ cộng một kết quả kết thúc. Chỉ có một job, poller vẫn hoạt động khi đóng, nên dùng hàng đợi không giới hạn làm ví dụ đơn giản mà không tạo dòng sự kiện vô hạn.

Nếu bỏ giới hạn đầu vào hoặc thêm nhiều worker, phải thiết kế lại: gộp tiến độ thành giá trị mới nhất, hạn chế tần suất và dành đường truyền chắc chắn cho terminal. Không đặt `Queue(maxsize=1)` rồi để worker `put()` vô hạn khi GUI đã ngừng đọc. Có thể bỏ một cập nhật tiến độ trung gian; không được tùy tiện bỏ thành công, lỗi hoặc hủy.

### Điều gì xảy ra khi đóng lúc worker đang bận?

GUI đặt cờ hủy, khóa nút và tiếp tục poll. Nó không `destroy()` ngay, không chặn để chờ. Khi worker đã phát terminal và kết thúc, cửa sổ mới bị hủy. Ở trạng thái đóng, kết quả nhập không còn được áp dụng vào một cửa sổ sắp biến mất; tệp xuất có thể đã commit trước khi nhận yêu cầu hủy và không bị xóa để “hoàn tác” giả.

Đây là dừng có hợp tác, không phải đóng tức thời có thời hạn bảo đảm. Một lần đọc hoặc ghi hệ thống tệp đang kẹt có thể kéo dài thời gian đợi. Không có API an toàn chung để giết tùy ý Python thread. Với sản phẩm cần thời hạn đóng nghiêm ngặt hoặc xử lý I/O có thể kẹt lâu, cần kiến trúc cô lập tiến trình và chính sách phục hồi khác, không thêm một `join()` chặn để che vấn đề.

## 7. Các điểm commit khác nhau, không được đánh đồng

| Hoạt động | Điểm trước commit | Điểm commit | Sau commit |
|---|---|---|---|
| Nhập CSV | Worker đang tạo tuple riêng | GUI gán `self.tasks = terminal.tasks` | Mô hình mới thay mô hình cũ |
| Xuất CSV | Worker ghi tệp tạm | `os.replace(temp_path, path)` thành công | Đích đã chứa ảnh chụp |
| Đóng ứng dụng | Cờ hủy đã đặt | GUI xác nhận worker dừng rồi `destroy()` | Không còn callback truy cập widget |

`Progress(5000, 5000)` của xuất chỉ nói đã ghi đủ bản ghi vào tệp tạm. Việc đóng tệp hoặc thay đích vẫn có thể thất bại, nên không hiển thị “Đã lưu” tại mốc tiến độ đó. Danh sách rỗng vẫn xuất một header; không chia cho 0 nếu bổ sung thanh phần trăm.

Trong ví dụ, “nhập thành công” chỉ thay mô hình trong bộ nhớ. Nếu ứng dụng có cơ sở dữ liệu, phải định nghĩa commit lưu trữ riêng và dùng transaction trước khi báo đã lưu bền vững. Không mang kết nối/cursor được tạo ở GUI sang thread một cách tùy tiện. Một thiết kế mở rộng có thể để worker mở kết nối riêng và giao dịch riêng, nhưng phải xác định lại nguồn dữ liệu chuẩn và điểm GUI được phép thay trạng thái.

## 8. Sản phẩm mẫu: nhập rồi xuất CSV an toàn

### Kịch bản đầu-cuối và sản phẩm đầu ra

Ứng dụng hư cấu đang có hai công việc với id 90 và 91. Người dùng chủ động chọn nhập tệp `cong-viec-vao.csv`, đồng ý thay toàn bộ mô hình; đây là job 7. Tệp UTF-8 tổng hợp có toàn bộ nội dung như sau:

```csv
id,title,done
10,  Hoàn thiện hướng dẫn  ,0
20,"Rà soát nhập, xuất",1
30,Chuẩn bị bản phát hành,0
```

Đọc tĩnh mã ở mục 4–6 cho ta sản phẩm mô hình sau; bảng là kết quả suy luận, không phải bản chụp một ứng dụng đã chạy:

| id | title sau chuẩn hóa | done |
|---|---|---|
| 10 | Hoàn thiện hướng dẫn | `False` |
| 20 | Rà soát nhập, xuất | `True` |
| 30 | Chuẩn bị bản phát hành | `False` |

Worker nhập xây đủ tuple ba `Task`, gửi `Imported(7, tuple_ba_task)`, rồi dừng. Không có `Progress` vì số bản ghi nhỏ hơn 100. Poller chỉ thay mô hình khi đã nhận terminal và thấy thread dừng; hai id 90, 91 không được giữ lại vì nhập không phải gộp. GUI báo “Đã nhập 3 công việc.” và mở lại nút.

Sau đó người dùng chọn xuất sang tệp cục bộ `cong-viec-ra.csv`, chấp thuận ghi đè nếu đích tồn tại. Job 8 nhận đúng ảnh chụp ba công việc vừa nhập. Trong nhánh thành công giả định quyền ghi và dung lượng đều đủ, worker đóng tệp tạm, kiểm tra giới hạn byte, gọi `os.replace()` thành công rồi gửi `Exported(8, 3, "cong-viec-ra.csv")`. Nội dung đầu ra hoàn chỉnh theo `csv.writer` và `lineterminator="\n"` của bài là:

```csv
id,title,done
10,Hoàn thiện hướng dẫn,0
20,"Rà soát nhập, xuất",1
30,Chuẩn bị bản phát hành,0
```

Sau khi job 8 dừng, GUI báo “Đã xuất 3 công việc vào cong-viec-ra.csv.”, mô hình vẫn giữ ba công việc và không còn job hoạt động. Đây là đích nghiệm thu tĩnh, không khẳng định tệp đã được tạo trên máy.

**Bốn quyết định thiết kế trong kịch bản:**

1. Worker kiểm tra toàn bộ và chỉ gửi tuple hoàn chỉnh, nên một bản ghi sai không làm mất hai công việc cũ trước khi GUI quyết định commit.
2. Dùng bộ đọc/ghi CSV thay vì tách chuỗi để dấu phẩy trong tiêu đề id 20 được bảo toàn; phép `strip()` chỉ chuẩn hóa khoảng trắng hai đầu theo hợp đồng.
3. Job xuất nhận ảnh chụp bất biến của mô hình đã commit, nên nội dung tệp có một phiên dữ liệu xác định, không phụ thuộc từng lượt GUI vẽ lại.
4. Tệp tạm và terminal tách tiến độ khỏi thành công: chỉ `Exported` sau `replace()` mới cho phép thông báo đã lưu, không phải việc đã ghi xong ba hàng.

**Nhánh ngoại lệ độc lập:** Giữ nguyên đầu vào nhưng đổi `done` của id 20 thành `yes`. `parse_task` từ chối bản ghi dữ liệu thứ hai, worker gửi `Failed(7, "Bản ghi 2: done chỉ nhận 0 hoặc 1.")`. GUI vẫn có id 90 và 91, không áp dụng riêng id 10 và không tự bắt đầu job xuất. Nếu lỗi xảy ra ở lần xuất thay vì nhập, chẳng hạn `os.replace()` bị từ chối quyền, GUI phải báo lỗi và giữ mô hình; không suy từ thành công nhập ra thành công xuất.

### Các vết sự kiện bổ sung

Các bảng sau là tình huống tự tạo, không phải log của máy hay tệp thật. Đọc từng hàng và xác định bên nào được thay đổi mô hình.

Các ca A–D dưới đây độc lập với kịch bản ba bản ghi ở trên; mỗi ca có dữ kiện riêng, không cộng dồn số lượng công việc giữa các ca.

### Ca A: nhập hợp lệ

Giả sử mô hình cũ có 3 công việc. Tệp hư cấu có đúng 200 công việc hợp lệ, id từ 1 đến 200.

| Bước | Sự kiện | Trạng thái mong đợi |
|---|---|---|
| 1 | GUI tạo job 7 | Nút nhập/xuất khóa, mô hình vẫn có 3 công việc |
| 2 | Worker gửi `Progress(7, 100, None)` | Nhãn nói đã kiểm tra 100, mô hình vẫn là bản cũ |
| 3 | Worker gửi `Progress(7, 200, None)` | Chưa được báo đã nhập |
| 4 | Worker gửi `Imported(7, tuple_200)` | Poller nhận và giữ terminal |
| 5 | Poller thấy worker đã dừng | Gán tuple mới, mô hình có 200 công việc, mở nút |

### Ca B: nhập sai ở giữa

Với cùng cấu trúc 200 bản ghi, bản ghi dữ liệu thứ 101 có `done=maybe`. Worker đã có thể phát tiến độ 100, nhưng sau đó gửi `Failed` về giá trị `done`. Mô hình cũ vẫn có 3 công việc. Không hiển thị “đã nhập 100 công việc” và không để lại 100 công việc nhập dở trong mô hình.

### Ca C: hủy xuất và cuộc đua với commit

| Thời điểm worker quan sát cờ | Kết quả đúng | Điều không được làm |
|---|---|---|
| Trước khi tạo tệp tạm | `Cancelled` | Báo lỗi không rõ lý do hoặc tạo đích rỗng |
| Giữa các bản ghi | Dọn tệp tạm, rồi `Cancelled` nếu dọn thành công | Thay đích bằng nội dung dở |
| Ngay trước `replace()` | `Cancelled` nếu cờ đã được thấy | Vẫn commit dù helper đã ném hủy |
| Sau kiểm tra cuối và đã thay đích thành công | `Exported` | Báo “đã hủy” dù đích đã thay |

Nếu dọn tệp tạm bị lỗi I/O, kết quả là `Failed` theo mã minh họa, không phải `Cancelled`. Cần phân biệt “đích cũ chưa đổi” với “mọi tệp tạm đều đã dọn sạch”.

### Ca D: sự kiện không còn thuộc phiên hiện tại

Giả sử một sự kiện tổng hợp `Progress(6, 100, None)` được đưa đến khi GUI đang theo dõi job 7. Poller kiểm tra `job_id` và bỏ qua. Không sửa nhãn của job 7. Trong thiết kế một worker này, worker gửi FIFO vào cùng Queue và chỉ gửi terminal cuối cùng; bộ lọc mã job là hàng rào bổ sung cho sự kiện tồn đọng hoặc thay đổi kiến trúc sau này, không phải cớ cho phép nhiều lần commit vô trật tự.

## Lỗi thường gặp và cách sửa

| Cách làm sai | Vì sao sai | Thay bằng |
|---|---|---|
| Worker gọi `label.configure()` | Phụ thuộc lời gọi Tkinter xuyên luồng | Gửi dữ liệu, GUI cập nhật |
| GUI `join()` ngay sau `start()` | Vẫn chặn event loop đến khi xong | Poll kết quả và trạng thái luồng |
| `after(50, read_big_file())` | Gọi hàm ngay rồi truyền giá trị trả về | Worker chạy I/O; `after` nhận callback ngắn |
| Worker sửa `self.tasks` từng bản ghi | Mô hình có trạng thái dở, khó rollback | Xây tuple riêng rồi commit một lần |
| Xuất trực tiếp từ list/dict đang bị sửa | Tệp có thể trộn nhiều phiên dữ liệu | Ảnh chụp bất biến hoặc khóa nghiệp vụ rõ ràng |
| Dùng `bool("0")` cho trường done | Chuỗi không rỗng được coi là true | So sánh hợp đồng `raw_done == "1"` |
| Bắt lỗi rồi chỉ `print()` | GUI không nhận terminal, nút mãi khóa | Gửi `Failed` có job_id |
| Mỗi hàng gửi một sự kiện | GUI bận xử lý tiến độ hơn công việc chính | Gộp/lấy mẫu tiến độ |
| Bật nút ngay sau khi đặt cờ hủy | Worker cũ vẫn có thể ghi tệp | Chờ terminal và luồng dừng |
| Đặt thread daemon để đóng nhanh | Có thể bỏ ngang ghi và cleanup | Hủy hợp tác, tiếp tục đọc sự kiện |
| Hủy timer poll trước khi worker kết thúc | Không còn ai nhận terminal | Chỉ dừng poll lúc hoàn tất đóng |
| Đánh dấu “đã lưu” khi đạt 100% hàng | Đóng tệp hoặc replace vẫn có thể lỗi | Chỉ báo lưu khi nhận `Exported` |

Không dùng khóa để bọc cả một thao tác I/O dài trên GUI: nếu GUI cần lấy khóa đó để vẽ/cập nhật thì vẫn đứng. Trong thiết kế này, Queue đã đồng bộ kênh thông điệp; không cần một khóa tự tạo quanh widget vì worker không được sở hữu widget ngay từ đầu.

## Bài thực hành

Các bài độc lập, tăng dần từ truy vết đơn giản đến phối hợp lỗi và vòng đời. Chỉ lập bảng kết quả hoặc viết lập luận dựa trên mã tham chiếu; không mở GUI, tạo tệp hay chạy thử mã.

1. **Nhập danh sách rỗng hợp lệ.** GUI đang có hai công việc id 70, 71 và không ở trạng thái đóng. Job 21 nhận tệp chỉ chứa `id,title,done` cùng ký tự xuống dòng cuối. Hãy ghi terminal, số sự kiện tiến độ và số công việc trước khi nhận terminal, khi thread còn sống, sau khi thread dừng. Nêu trạng thái nút cuối cùng.
2. **Một bản ghi hợp lệ rồi lỗi tiêu đề.** GUI đang có ba công việc. Job 32 nhận CSV tổng hợp dưới đây, không có yêu cầu hủy. Xác định bản ghi bị từ chối, nội dung lỗi theo `parse_task`, terminal và số công việc còn lại trên GUI; giải thích vì sao không còn lại một công việc nhập dở.

   ```csv
   id,title,done
   5,Viết ghi chú,0
   6,   ,1
   ```

3. **Hủy quanh điểm commit xuất.** Đích đang chứa một bản xuất cũ; snapshot của job 43 có hai `Task` hợp lệ, tệp tạm đã ghi và đóng, kích thước hợp lệ. Xét riêng hai ca: (A) `check_cancel()` cuối thấy cờ đã đặt và việc dọn tệp tạm thành công; (B) cờ chỉ được đặt sau lần kiểm tra cuối, `os.replace()` vẫn thành công. Lập bảng terminal, nội dung đích cũ/mới, tình trạng tệp tạm và thông báo đúng của GUI khi không đóng cửa sổ.
4. **Khởi động lỗi, thử lại và sự kiện cũ.** Ban đầu có bốn công việc, `next_job_id=60`, không có job hoạt động. Lần xuất đầu gọi `start_job()` nhưng `Thread.start()` ném `RuntimeError` trước khi worker chạy. Người dùng thử lại và job mới khởi động bình thường. Khi job mới đang chạy, Queue lần lượt có `Progress(61, 100, None)`, `Imported(60, tuple_rong)`, rồi `Failed(62, "Không ghi được tệp minh họa.")`; hai sự kiện đầu là dữ liệu tổng hợp cố ý đưa vào để xét bộ lọc. Sau terminal, thread job mới đã dừng. Lập bảng trạng thái sau lỗi khởi động, sau lần thử lại, sau hai sự kiện cũ và sau terminal mới: `active`, số công việc, trạng thái nút nhập/xuất, nội dung thông báo cuối. Chỉ ra lúc nào được thử job tiếp theo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. Header được chấp nhận và không có bản ghi dữ liệu nên terminal là `Imported(21, ())`, không có `Progress`. Mô hình vẫn có hai công việc trước terminal và khi đã nhận terminal nhưng thread còn sống. Chỉ khi thread dừng, `apply_terminal()` mới thay thành tuple rỗng, báo “Đã nhập 0 công việc.” và mở nút nhập/xuất. Danh sách rỗng là đầu vào hợp lệ, không phải lỗi thiếu dữ liệu.
2. Bản ghi dữ liệu thứ hai có tiêu đề sau `strip()` dài 0, nên lỗi là “Bản ghi 2: độ dài tiêu đề không hợp lệ.” và terminal là `Failed(32, "Bản ghi 2: độ dài tiêu đề không hợp lệ.")`. GUI vẫn có ba công việc cũ. Công việc id 5 chỉ nằm trong danh sách cục bộ của worker; không có `Imported` để GUI commit. Không có tiến độ vì mới xử lý dưới 100 bản ghi.
3. Hai ca không được gộp thành cùng một kết quả:

   | Ca | Terminal | Tệp đích | Tệp tạm | Thông báo GUI |
   |---|---|---|---|---|
   | A | `Cancelled(43)` | Giữ nội dung cũ | Đã dọn theo giả định đề | Đã hủy trước điểm commit |
   | B | `Exported(43, 2, ten_tep_dich)` | Nội dung snapshot hai công việc | Đã được chuyển sang đích bởi `replace()` | Đã xuất 2 công việc |

   Ca A thoát trước thao tác thay đích. Ca B đã commit nên phải báo xuất thành công dù cờ hiện đã bật; kiểm tra cờ sau `replace()` rồi báo hủy sẽ mô tả sai trạng thái tệp. `ten_tep_dich` ở bảng là tên tệp người dùng đã chọn, không phải một tên cụ thể được đề cung cấp.
4. Trạng thái suy luận theo từng mốc:

   | Mốc | `active` | Số công việc | Nút nhập/xuất | Thông báo liên quan |
   |---|---|---|---|---|
   | `start()` job 61 lỗi | `None` | 4 | Mở | Không khởi động được worker; chưa xử lý tệp. |
   | Thử lại | Job 62 | 4 | Khóa | Đang xuất |
   | Bỏ hai sự kiện cũ | Vẫn job 62 | 4 | Vẫn khóa | Không đổi vì sự kiện không thuộc job 62 |
   | Nhận `Failed` job 62 và thấy thread dừng | `None` | 4 | Mở | Không ghi được tệp minh họa. |

   `next_job_id` không lùi lại sau lỗi khởi động, nên lần thử lại là 62, không phải tái sử dụng 61. Mô hình không bị tuple rỗng của job 60 ghi đè. Có thể thử lại ngay sau lỗi khởi động vì không có thread đã chạy; sau job 62 phải chờ cả terminal và thread dừng, không chỉ chờ một sự kiện bất kỳ.

</details>

## Câu hỏi tự kiểm tra

Không cần mở GUI hoặc đụng tệp cá nhân để làm các câu hỏi sau. Dùng hợp đồng và các vết sự kiện tổng hợp trong bài.

1. Callback nút nhập đang chứa `worker.start(); worker.join()`. Hãy chỉ ra vì sao thêm thread vẫn không làm cửa sổ phản hồi và đề xuất đường đi của kết quả.
2. GUI bắt đầu xuất tuple có 3 công việc. Sau đó một phiên bản mở rộng cho phép sửa tiêu đề của công việc trên GUI. Với kiểu `Task` trong bài, tệp xuất nên phản ánh phiên dữ liệu nào? Nếu thay `Task` bằng dict khả biến thì có rủi ro gì?
3. Tệp tổng hợp có hai dòng id `01` và `1`. `parse_task` chấp nhận cả hai riêng lẻ về hình thức. Kết quả nhập chung là gì?
4. Worker phát `Progress(job_id=9, processed=100, total=100)`, rồi việc thay tệp đích bị từ chối do quyền. GUI có được báo thành công không? Kết quả cuối là gì?
5. Người dùng bấm đóng khi worker đã gửi `Imported`, nhưng thread vẫn sống trong thời gian rất ngắn. Có được `destroy()` ngay không? Mô hình mới có cần áp dụng khi đang đóng không?
6. Sau khi bỏ `MAX_ROWS`, một lập trình viên giữ nguyên `events.put()` cho mọi bản ghi và dùng Queue không giới hạn. Cần thay điều gì trước khi coi đây là thiết kế dùng cho tệp lớn?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. `join()` chặn đúng luồng đang cần xử lý sự kiện. Worker phải gửi terminal vào Queue; GUI đặt `after()` để lấy sự kiện không chặn và chỉ thu hồi sau khi thread dừng.
2. Tệp phản ánh tuple tại thời điểm bắt đầu. `Task` bất biến cho phép giữ ảnh chụp đó; GUI phải tạo đối tượng mới khi sửa. Nếu tuple chứa dict bị sửa tại chỗ, tuple không bảo vệ được nội dung và tệp có thể trộn trạng thái.
3. `int("01")` và `int("1")` cùng là 1. `seen` phát hiện trùng ở bản ghi thứ hai; nhập thất bại toàn bộ, mô hình cũ được giữ.
4. Không. Tiến độ mới đến tệp tạm; worker gửi `Failed` do `OSError`. Đích cũ chưa bị thay bởi lần `replace()` thất bại trong giả định của bài.
5. Cờ `closing` được đặt, poller tiếp tục cho đến khi thread dừng. Không áp dụng danh sách mới vào cửa sổ đang đóng; không gọi widget sau khi hủy cửa sổ.
6. Cần giới hạn tài nguyên, quyết định nhập streaming hay phân trang, gộp/lấy mẫu tiến độ, bảo đảm không mất terminal và giới hạn công việc mỗi lượt GUI. Đổi mỗi Queue sang `maxsize` mà không có chính sách chặn/hủy chưa đủ.

</details>

## Checklist trước khi xuất bản

- [ ] Xác nhận mọi lời gọi widget, `StringVar`, hộp thoại và `after()` đều nằm trên luồng tạo `Tk`; worker chỉ nhận dữ liệu và primitive giao tiếp.
- [ ] Đối chiếu callback nút để không có đọc/ghi tệp dài, `join()` chặn, `get()` chặn hoặc `future.result()` chưa sẵn sàng.
- [ ] Kiểm tra ảnh chụp xuất là tuple các `Task` bất biến và không chứa dict/list con còn được sửa tại chỗ.
- [ ] Đối chiếu mọi nhánh nhập với hợp đồng header, UTF-8, id sau chuyển số, tiêu đề, `done`, giới hạn 2 MiB và 5.000 bản ghi; danh sách rỗng vẫn hợp lệ.
- [ ] Xác nhận nhập chỉ thay mô hình sau `Imported` đúng job và worker đã dừng; lỗi ở giữa không để lại bản ghi nhập dở.
- [ ] Xác nhận xuất ghi tệp tạm cùng thư mục, đóng trước `os.replace()` và chỉ báo thành công sau khi thay đích thành công.
- [ ] Truy vết cả hủy trước và sau điểm commit; nếu đích đã đổi thì terminal không được mô tả là đã hủy.
- [ ] Đối chiếu các nhánh lỗi, kể cả khởi động thread và dọn tệp tạm, để GUI không mắc kẹt ở trạng thái bận hoặc báo dọn sạch khi còn lỗi.
- [ ] Xác nhận mỗi job được khởi động có `Event` mới, mã tăng dần và đúng một terminal trong các đường thoát thông thường được xử lý; poller bỏ sự kiện khác mã.
- [ ] Đối chiếu nhịp tiến độ tối đa 50 lần/job và giới hạn 64 sự kiện mỗi lượt; nếu bỏ giới hạn đầu vào thì phải thay chính sách hàng đợi trước.
- [ ] Truy vết thao tác đóng để poll tiếp đến khi worker dừng, không áp dụng nhập khi `closing` và không còn callback truy cập widget đã hủy.
- [ ] Rà soát thông báo/log để không lộ nội dung công việc, đường dẫn đầy đủ hay traceback mặc định; tài liệu phân biệt rõ suy luận tĩnh với kết quả đã chạy.

## Tóm lược

Mẫu cốt lõi là **GUI sở hữu giao diện và mô hình, worker sở hữu I/O, Queue chuyển dữ liệu, Event chuyển yêu cầu hủy**. Callback GUI chỉ chuẩn bị yêu cầu, trở về event loop, rồi xử lý kết quả ngắn gọn. Nhập không commit từng hàng; xuất không cắt tệp đích từ đầu; tiến độ không thay thế thông báo thành công. Khi đóng, tiếp tục nhận kết quả cho đến khi worker dừng thay vì chặn hoặc bỏ mặc thread.

Các giới hạn và chính sách trong ví dụ là một phần của thiết kế ứng dụng, không phải chi tiết có thể bỏ qua khi đóng gói phát hành. Muốn mở rộng sang dữ liệu lớn, nhiều job hoặc lưu trữ cơ sở dữ liệu, hãy giữ nguyên ranh giới sở hữu và xác định lại điểm commit trước khi thêm tính năng.

## Tài liệu tham khảo

- [Python 3.12: Tkinter, Threading model](https://docs.python.org/3.12/library/tkinter.html#threading-model) — Tra cứu quan hệ giữa luồng Python, trình thông dịch Tcl/Tk và event loop; phân biệt khả năng thư viện với quy ước GUI-only chặt hơn của bài.
- [Python 3.12: threading](https://docs.python.org/3.12/library/threading.html) — Tra cứu `Thread.start()`, `is_alive()`, `join()`, daemon thread và `Event` khi quản lý khởi động, hủy hợp tác và đóng ứng dụng.
- [Python 3.12: queue](https://docs.python.org/3.12/library/queue.html) — Tra cứu `Queue`, `get_nowait()`, `Empty`, `task_done()` và giới hạn ý nghĩa của `empty()`/`qsize()` trong kênh chuyển kết quả.
- [Python 3.12: csv](https://docs.python.org/3.12/library/csv.html) — Tra cứu đọc/ghi CSV, quoting, `newline=""` và ngoại lệ để không nhầm phân tích cú pháp với kiểm tra nghiệp vụ.
- [Python 3.12: tempfile.NamedTemporaryFile](https://docs.python.org/3.12/library/tempfile.html#tempfile.NamedTemporaryFile) — Tra cứu tham số tạo tệp tạm, vòng đời đóng/xóa và trách nhiệm dọn khi dùng `delete=False`.
- [Python 3.12: os.replace](https://docs.python.org/3.12/library/os.html#os.replace) — Tra cứu hành vi thay tệp đích và giới hạn bảo đảm của thao tác đổi tên tại điểm commit xuất.
