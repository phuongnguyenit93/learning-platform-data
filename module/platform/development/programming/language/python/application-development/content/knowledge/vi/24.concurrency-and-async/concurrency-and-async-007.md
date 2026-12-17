# Đưa thao tác chặn ra khỏi event loop đúng cách

> **Trọng tâm bài học:** Tách I/O đồng bộ khỏi luồng event loop để task khác vẫn được phục vụ trong lúc chờ. **Nguyên tắc cốt lõi:** Offload phải đi kèm giới hạn tải và quyền sở hữu công việc; hủy bên chờ không đồng nghĩa với dừng thread đang chạy.

## Mục tiêu học tập

- Phân biệt thao tác chặn, I/O bất đồng bộ và công việc nặng CPU để chọn ranh giới thực thi phù hợp.
- Áp dụng `asyncio.to_thread()` hoặc `run_in_executor()` để thu kết quả và ngoại lệ mà không chặn loop.
- Thiết kế giới hạn pool, queue và số consumer cho một lô đầu vào hữu hạn.
- Phân tích timeout, hủy và vòng đời tài nguyên để không bỏ mặc worker còn chạy.

Trong ứng dụng Python bất đồng bộ, một hàm đọc dữ liệu cũ, một lần ghi tệp hoặc một phép tính dài có thể làm mọi yêu cầu khác cùng chậm đi. Vấn đề không nằm ở việc hàm đó được gọi từ CLI hay từ một dịch vụ web ASGI, mà ở chỗ nó đang chiếm luồng chạy event loop.

Bài này giải thích cách tạo ranh giới giữa mã `asyncio` và mã đồng bộ: nhận diện phần gây chặn, chọn nơi thực thi, chờ kết quả mà không khóa vòng lặp, giới hạn tải và quản lý công việc còn chạy sau khi bên chờ bị hủy. Các ví dụ dùng Python 3.11 trở lên, chỉ dùng thư viện chuẩn, dữ liệu giả lập trong bộ nhớ và thời gian chờ ngắn có giới hạn. Không cần API bên ngoài, cơ sở dữ liệu hay máy chủ đang hoạt động.

## Vòng lặp bị chặn như thế nào?

Một event loop chạy các task và callback trên luồng của nó. Khi mã đồng bộ đang thực thi trên luồng này, task khác không được chen vào. `await` cho phép chuyển quyền điều khiển khi đối tượng đang chờ thực sự cần tạm dừng; chỉ xuất hiện từ khóa `await` trong hàm chưa đủ để bảo đảm vòng lặp luôn được nhường. Xem mô hình luồng trong [hướng dẫn phát triển với asyncio](https://docs.python.org/3.11/library/asyncio-dev.html#concurrency-and-multithreading).

Ví dụ sau có cú pháp bất đồng bộ nhưng vẫn gây chặn:

```python
import time


def legacy_lookup(item_id: int) -> str:
    time.sleep(0.2)  # Giả lập thư viện I/O đồng bộ.
    return f"item-{item_id}"


async def get_item_bad(item_id: int) -> str:
    return legacy_lookup(item_id)  # Chạy ngay trên luồng event loop.
```

Trong khoảng chờ đó, event loop không xử lý được heartbeat, kết nối mới hay callback của yêu cầu khác. Nếu nhiều request đi qua cùng đoạn mã, tác động không còn giới hạn ở request đã gọi nó.

Những cách sau không giải quyết được nguyên nhân:

- Đổi `def` thành `async def` nhưng giữ nguyên lời gọi đồng bộ bên trong.
- Dùng `asyncio.create_task()` bao quanh một coroutine vẫn gọi hàm chặn trực tiếp. Task vẫn chạy trên event loop, không tự có luồng riêng.
- Gọi `await asyncio.sleep(0)` ngay trước hoặc sau đoạn chặn. Việc nhường vòng lặp không làm phần chặn ở giữa biến mất.
- Chờ `future.result()` của `concurrent.futures` ngay trên luồng event loop. Nếu kết quả chưa có, chính thao tác lấy kết quả sẽ chặn.

Với chờ thời gian thuần túy, hãy dùng `await asyncio.sleep(...)`, không đưa `time.sleep(...)` vào thread chỉ để tạo bộ hẹn giờ. Trong bài, `time.sleep()` chỉ đóng vai trò giả lập một API đồng bộ không thể sửa.

## Chọn đúng chiến lược trước khi đưa mã sang thread

“Không chặn event loop” và “tăng tốc công việc” là hai mục tiêu khác nhau. Đưa I/O đồng bộ sang thread thường giúp vòng lặp tiếp tục phục vụ task khác, nhưng thời gian I/O riêng lẻ không tự giảm.

| Loại công việc | Hướng xử lý | Điểm cần kiểm tra |
| --- | --- | --- |
| Thư viện có API bất đồng bộ phù hợp | Dùng API đó và `await` trực tiếp | Vòng đời client, pool kết nối, timeout |
| I/O đồng bộ không có lựa chọn async phù hợp | `asyncio.to_thread()` hoặc thread pool riêng | Thread safety, timeout ở thư viện, số việc đồng thời |
| Vòng lặp Python tính toán nặng | Cân nhắc process pool hoặc worker bên ngoài | Chi phí truyền dữ liệu, bộ nhớ, khả năng hủy |
| Phần mở rộng tính toán giải phóng GIL | Thread có thể phù hợp sau khi đo | Hành vi thư viện, số luồng nội bộ, CPU thực dùng |
| Công việc dài cần tiếp tục sau request hoặc sau lần khởi động lại | Hàng đợi tác vụ với worker có vòng đời riêng | Độ bền, trạng thái, thử lại, tính lũy đẳng |
| Phép biến đổi nhỏ và có giới hạn | Thường giữ trên event loop | Đo thời gian; chi phí offload có thể lớn hơn công việc |

Với CPython có GIL, chuyển một vòng lặp Python nặng CPU sang nhiều thread không tạo ra khả năng chạy song song mã Python theo nhiều lõi như process pool. Nó còn có thể tranh CPU và làm tăng độ trễ vòng lặp. Không áp dụng kết luận này máy móc cho mọi phần mở rộng hoặc mọi cấu hình trình thông dịch.

Một hàm có thể chứa cả I/O và CPU. Chẳng hạn, đọc tệp là I/O nhưng giải mã một tài liệu rất lớn có thể chiếm CPU đáng kể. Hãy xác định ranh giới dựa trên toàn bộ đường thực thi, không chỉ tên hàm `read_report()`.

## Ví dụ hoàn chỉnh: tra cứu qua `asyncio.to_thread()`

`asyncio.to_thread(func, *args, **kwargs)` phù hợp khi cần gọi một hàm đồng bộ và chưa cần chọn executor riêng. Nó trả về một coroutine; kết quả hoặc ngoại lệ được nhận tại điểm `await`. Context hiện hành của `contextvars` được truyền sang luồng thực thi. API này có từ Python 3.9. Tham khảo [Running in Threads](https://docs.python.org/3.11/library/asyncio-task.html#asyncio.to_thread).

Một CLI cần tra cứu ID `7` qua thư viện đồng bộ có độ trễ giả lập `0.2` giây, đồng thời báo sáu nhịp. Sản phẩm dưới đây là một chương trình ngoại tuyến hoàn chỉnh: trả chuỗi tra cứu, giữ heartbeat tiến triển và báo lỗi đầu vào âm ở nhánh riêng. Chỉ có một lời gọi tra cứu đang chạy tại mỗi thời điểm nên chưa cần cơ chế nhận một lô lớn.

```python
import asyncio
import time


def legacy_lookup(item_id: int, *, delay: float) -> str:
    if item_id < 0:
        raise ValueError("item_id phải không âm")
    time.sleep(delay)
    return f"item-{item_id}"


async def heartbeat() -> None:
    for index in range(6):
        await asyncio.sleep(0.04)
        print(f"nhịp {index + 1}")


async def main() -> None:
    _, value = await asyncio.gather(
        heartbeat(),
        asyncio.to_thread(legacy_lookup, 7, delay=0.2),
    )
    print("Kết quả:", value)
    try:
        await asyncio.to_thread(legacy_lookup, -1, delay=0.2)
    except ValueError as error:
        print("Đầu vào không hợp lệ:", error)


if __name__ == "__main__":
    asyncio.run(main())
```

Giá trị tra cứu là `item-7`. Các nhịp có thể được xử lý trong khi worker đang chờ, thay vì tất cả bị dồn lại sau lời gọi tra cứu. Khoảng cách thực tế phụ thuộc máy và bộ lập lịch, không nên coi 0,04 giây là cam kết thời gian thực.

Ba quyết định thiết kế cần đối chiếu:

1. Giữ `legacy_lookup` là `def` và chuyển **lời gọi** sang thread; đổi nó thành `async def` không làm `time.sleep()` tự nhường loop.
2. Dùng `gather()` để cùng sở hữu heartbeat và lần tra cứu thành công, thu cả hai kết quả trước khi kết thúc CLI; không bỏ task nền chỉ để trả kết quả sớm.
3. Heartbeat dùng `asyncio.sleep()`, còn `time.sleep()` chỉ nằm trong fake thư viện đồng bộ. Nhờ đó phép quan sát không tự tạo thêm thao tác chặn trên loop.

Nhánh biên dùng ID `-1`: worker ném `ValueError` trước khi ngủ, ngoại lệ được truyền về tại `await` và CLI in `Đầu vào không hợp lệ: item_id phải không âm`. Đây là lỗi dữ liệu xác định, không phải timeout và không nên tự thử lại. Đầu ra thành công gồm sáu dòng nhịp và `Kết quả: item-7`; không dựa vào thời điểm chính xác của từng dòng để nghiệm thu.

Có ba chi tiết dễ dùng sai:

### Truyền hàm, không truyền kết quả đã tính

```python
# Đúng: thư viện sẽ gọi legacy_lookup trong worker.
value = await asyncio.to_thread(legacy_lookup, 7, delay=0.2)

# Sai: legacy_lookup chạy trên event loop trước khi to_thread được gọi.
# value = await asyncio.to_thread(legacy_lookup(7, delay=0.2))
```

Đối số cũng được tính trên luồng gọi. Nếu `build_large_payload()` gây chặn, biểu thức `asyncio.to_thread(send_sync, build_large_payload())` vẫn gây chặn trước khi gửi việc. Hãy chuyển cả phần chuẩn bị gây chặn vào một hàm đồng bộ thích hợp.

### Hàm worker phải là hàm đồng bộ

Không truyền một `async def` cho `to_thread()`. Gọi hàm coroutine trong thread chỉ tạo ra đối tượng coroutine; thân hàm đó không tự chạy ở đây. Nếu thư viện đã có coroutine đúng nghĩa, hãy `await` trực tiếp trong event loop.

### Tạo coroutine chưa đồng nghĩa với đã gửi công việc

```python
operation = asyncio.to_thread(legacy_lookup, 7, delay=0.2)
# operation chưa bắt đầu thực thi chỉ vì vừa được tạo.
value = await operation
```

Nếu cần công việc tiến triển đồng thời với việc khác, dùng `TaskGroup`, `gather()` hoặc tạo task và giữ tham chiếu đến nó. Sau cùng vẫn phải thu kết quả, ngoại lệ và xử lý hủy. Không tạo task rồi bỏ mặc chỉ để request trả về nhanh hơn.

## Khi cần kiểm soát pool: `run_in_executor()`

Một dịch vụ có thể muốn dành pool riêng cho một hệ thống cũ, đặt số worker rõ ràng hoặc tách I/O chậm khỏi công việc dùng executor mặc định. Khi đó dùng `loop.run_in_executor()`.

Các khác biệt chính:

| Đặc điểm | `asyncio.to_thread()` | `loop.run_in_executor()` |
| --- | --- | --- |
| Giá trị trả về | Coroutine | `asyncio.Future` |
| Thời điểm gửi việc | Khi coroutine bắt đầu chạy | Khi gọi phương thức |
| Chọn executor | Dùng executor mặc định của loop | Truyền executor cụ thể, hoặc `None` để dùng mặc định |
| Đối số từ khóa của hàm worker | Truyền trực tiếp | Gói bằng `functools.partial()` |
| Context theo request | Tự sao chép context hiện hành | Không nên giả định có cùng cơ chế; truyền dữ liệu tường minh hoặc dùng `copy_context()` |

Chữ ký và cách chọn executor được mô tả trong [tài liệu `run_in_executor()`](https://docs.python.org/3.11/library/asyncio-eventloop.html#asyncio.loop.run_in_executor).

Ví dụ một pool riêng cho hai lời gọi hữu hạn:

```python
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor
from functools import partial


def format_legacy(item_id: int, *, prefix: str) -> str:
    time.sleep(0.05)
    return f"{prefix}-{item_id}"


async def main(pool: ThreadPoolExecutor) -> None:
    loop = asyncio.get_running_loop()
    first = loop.run_in_executor(
        pool, partial(format_legacy, 1, prefix="report")
    )
    second = loop.run_in_executor(
        pool, partial(format_legacy, 2, prefix="report")
    )
    values = await asyncio.gather(first, second)
    print(values)


if __name__ == "__main__":
    with ThreadPoolExecutor(
        max_workers=2, thread_name_prefix="legacy-io"
    ) as pool:
        asyncio.run(main(pool))
```

Pool được tạo một lần ở điểm vào chương trình và được đóng sau khi vòng lặp đã kết thúc. Không tạo một pool mới cho mỗi request. Cũng không đặt `with ThreadPoolExecutor(...)` ngay trong một handler rồi cho rằng thoát `with` luôn không chặn: thao tác đóng pool mặc định có thể chờ worker hoàn thành.

Trong ứng dụng ASGI, pool riêng thuộc vòng đời ứng dụng, thường được tạo và dọn ở cơ chế startup/shutdown của framework. Trình tự cần có là dừng nhận việc mới, xử lý hoặc hủy việc chưa chạy theo chính sách, đợi việc đang chạy với cơ chế thích hợp, rồi giải phóng tài nguyên. Không gọi `asyncio.run()` từ bên trong handler đang có event loop; framework đã quản lý vòng lặp đó. Ở CLI đồng bộ, `asyncio.run()` có thể là điểm vào và quản lý executor mặc định, theo [tài liệu Runners](https://docs.python.org/3.11/library/asyncio-runner.html#asyncio.run).

## Giới hạn tải trước khi hàng đợi phình ra

`max_workers=4` chỉ giới hạn số thread thực thi đồng thời của pool, không phải lời bảo đảm rằng chỉ bốn công việc được gửi vào. Nếu tạo hàng trăm nghìn task rồi mỗi task gửi việc, bộ nhớ và thời gian nằm chờ vẫn có thể tăng mạnh.

Với một lô nhỏ đã biết kích thước, semaphore là một cách đơn giản:

```python
async def lookup_batch(item_ids):
    limit = asyncio.Semaphore(2)

    async def one(item_id):
        async with limit:
            return await asyncio.to_thread(
                legacy_lookup, item_id, delay=0.05
            )

    return await asyncio.gather(*(one(item_id) for item_id in item_ids))
```

Đoạn trên dùng `asyncio` và `legacy_lookup` đã định nghĩa ở sản phẩm mẫu; chỉ áp dụng cho lô nhỏ, chẳng hạn sáu ID. Nó vẫn tạo một coroutine/task cho từng phần tử khi dùng `gather()`. Không truyền một nguồn dữ liệu vô hạn hoặc một danh sách khổng lồ rồi kỳ vọng semaphore giới hạn cả bộ nhớ.

Ngoài ra, nếu task đang giữ semaphore bị hủy trong khi thread đã chạy, khối `async with` có thể nhả giấy phép trước khi thread thật sự dừng. Vì vậy semaphore quanh `await to_thread(...)` không phải giới hạn tuyệt đối số thao tác đồng bộ còn sống sau hàng loạt lần hủy. Cần kết hợp giới hạn executor, timeout ở tầng I/O và quản lý vòng đời công việc thực tế.

### Hàng đợi hữu hạn và số consumer cố định

Ví dụ sau chỉ xử lý tám ID giả lập, dùng hai consumer và hàng đợi chứa tối đa hai ID đang chờ. Mỗi consumer gửi một việc rồi đợi xong trước khi lấy việc tiếp theo.

```python
import asyncio
import time
from concurrent.futures import ThreadPoolExecutor


def read_legacy(item_id: int) -> str:
    time.sleep(0.03)
    return f"item-{item_id}"


async def process_batch(pool: ThreadPoolExecutor) -> list[str]:
    queue: asyncio.Queue[int | None] = asyncio.Queue(maxsize=2)
    results: dict[int, str] = {}
    loop = asyncio.get_running_loop()
    consumer_count = 2

    async def produce() -> None:
        for item_id in range(8):
            await queue.put(item_id)
        for _ in range(consumer_count):
            await queue.put(None)  # Một tín hiệu kết thúc cho mỗi consumer.

    async def consume() -> None:
        while True:
            item_id = await queue.get()
            if item_id is None:
                return
            value = await loop.run_in_executor(pool, read_legacy, item_id)
            results[item_id] = value

    async with asyncio.TaskGroup() as group:
        group.create_task(produce())
        for _ in range(consumer_count):
            group.create_task(consume())

    return [results[item_id] for item_id in range(8)]


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=2) as pool:
        print(asyncio.run(process_batch(pool)))
```

Vòng lặp consumer kết thúc bằng tín hiệu `None`; nguồn vào chỉ có tám phần tử. Ví dụ không dùng `queue.join()` nên không cần bộ đếm `task_done()`. Kết quả được ghi vào dictionary trên event loop sau `await`, không được worker sửa trực tiếp.

Trong đường chạy thành công, có tối đa hai lời gọi đã gửi mà consumer chưa thu kết quả, và tối đa hai phần tử trong queue. Danh sách kết quả vẫn tăng theo số đầu vào; với dữ liệu lớn cần tiêu thụ kết quả theo luồng hoặc ghi ra nơi lưu trữ có giới hạn riêng. Khi một consumer lỗi, `TaskGroup` hủy các coroutine liên quan, nhưng quy tắc “hủy coroutine không giết thread đang chạy” vẫn áp dụng.

Với dịch vụ thật, queue còn cần chính sách khi đầy: chờ có thời hạn, từ chối có kiểm soát hoặc chuyển sang hệ thống tác vụ nền. Tạo queue hữu hạn nhưng cho vô hạn request chờ `queue.put()` chỉ chuyển nơi tích tụ tải. Giới hạn cũng phải xét theo từng process: bốn process ASGI, mỗi process có pool bốn thread, có thể tạo tới mười sáu lời gọi đồng bộ cùng lúc.

## Timeout và hủy: phân biệt bên chờ với công việc thực

Có ba khoảng thời gian cần phân biệt:

1. Thời gian chờ được nhận vào queue hoặc lấy giấy phép.
2. Thời gian chờ được pool cấp worker và thực thi thao tác.
3. Thời gian coroutine còn sẵn sàng chờ kết quả.

Một timeout quanh `await` có thể bao phủ cả thời gian xếp hàng, tùy vị trí đặt nó. Timeout đó không tự trở thành timeout của socket, truy vấn cơ sở dữ liệu hoặc khóa bên trong thư viện đồng bộ.

Ví dụ, `asyncio.timeout()` giới hạn việc chờ và chuyển hủy do hết hạn thành `TimeoutError` ở bên ngoài khối context. Nhưng nếu worker thread đã bắt đầu gọi thư viện đồng bộ thì hủy đối tượng chờ không cưỡng bức dừng được hàm đó. Tham khảo [Timeouts](https://docs.python.org/3.11/library/asyncio-task.html#timeouts) và quy tắc hủy việc đang chạy trong [Executor shutdown](https://docs.python.org/3/library/concurrent.futures.html#concurrent.futures.Executor.shutdown).

Hệ quả cho ứng dụng:

- Client đóng kết nối không có nghĩa là thao tác ghi phía sau đã bị hủy.
- Nếu thử lại ngay, hai lần ghi có thể cùng xảy ra. Với tác vụ có tác dụng phụ, cần khóa nghiệp vụ hoặc khóa lũy đẳng phù hợp, không suy ra “timeout tức là chưa làm”.
- `shutdown(wait=False)` không biến worker thành công việc đã kết thúc; `cancel_futures=True` cũng không hủy được lời gọi đã chạy.
- Nếu thư viện có connect/read/query timeout, hãy cấu hình ở chính thư viện. Nếu nó hỗ trợ thời hạn tổng hoặc hủy, tích hợp cơ chế đó. Các timeout thành phần không nhất thiết cộng lại thành một thời hạn tổng chính xác.

### Dừng hợp tác khi hàm đồng bộ do mình kiểm soát

Có thể truyền một `threading.Event` để worker tự kiểm tra giữa các bước. Ví dụ dưới đây có tối đa mười bước ngắn; không có vòng lặp chờ vô hạn:

```python
import asyncio
import threading


def legacy_steps(stop: threading.Event) -> str:
    for _ in range(10):
        if stop.wait(0.02):
            return "đã dừng hợp tác"
    return "đã hoàn thành"


async def run_with_deadline() -> str:
    stop = threading.Event()
    job = asyncio.create_task(asyncio.to_thread(legacy_steps, stop))
    try:
        async with asyncio.timeout(0.07):
            return await asyncio.shield(job)
    except (TimeoutError, asyncio.CancelledError):
        stop.set()
        # Chờ xác nhận worker kết thúc trước khi rời phạm vi sở hữu.
        await job
        raise
    finally:
        stop.set()


async def main() -> None:
    try:
        print(await run_with_deadline())
    except TimeoutError:
        print("Đã hết hạn; worker đã được thu hồi trước khi báo lỗi.")


if __name__ == "__main__":
    asyncio.run(main())
```

`shield()` giữ task `job` khỏi bị hủy theo lần chờ để còn có thể thu kết quả và chờ worker kết thúc. Nó không làm hàm đồng bộ nhanh hơn hay cung cấp khả năng giết thread. Đoạn `await job` sau hết hạn là giai đoạn dọn dẹp, nên tổng thời gian trả lỗi có thể vượt thời hạn 0,07 giây.

Đây là mẫu dừng hợp tác trong một phạm vi công việc nhỏ. Nó không bảo đảm hoàn tất dọn dẹp trước mọi lần hủy lặp lại hay trước khi process bị dừng cưỡng bức. Với hàm thư viện bị kẹt trong một lời gọi không có timeout, worker cũng chưa có cơ hội kiểm tra `stop`. Một thao tác bắt buộc có thể chấm dứt độc lập cần kiến trúc cách ly và cơ chế quản lý khác, không thể đạt được chỉ bằng `to_thread()`.

## Tài nguyên thuộc về luồng nào?

Đưa lời gọi ra khỏi loop không làm client, connection hay session trở nên thread-safe. Một số tài nguyên có thể chia sẻ đồng thời; số khác gắn với luồng tạo ra nó hoặc với một transaction cụ thể. Phải kiểm tra hợp đồng của thư viện đang dùng.

Một ranh giới thường dễ kiểm soát là toàn bộ đơn vị I/O đồng bộ:

```mermaid
flowchart TD
    A["Coroutine kiểm tra đầu vào nhỏ"] --> B["Gửi đơn vị đồng bộ vào worker"]
    B --> C["Worker tạo connection và mở transaction"]
    C --> D["Thực hiện truy vấn"]
    D -->|Thành công| E["Chốt và tạo dữ liệu kết quả độc lập"]
    D -->|Lỗi| F["Hoàn tác và giữ ngoại lệ"]
    E --> G["Đóng tài nguyên trong worker"]
    F --> G
    G --> H["Future chuyển kết quả hoặc lỗi về loop"]
    H --> I["Coroutine xử lý sau await"]
```

Nếu connection yêu cầu cùng một thread, đừng chia thành ba lần `to_thread(open_connection)`, `to_thread(query)` và `to_thread(close_connection)`: chúng có thể vào ba worker khác nhau. Hãy gói thành một hàm đồng bộ duy nhất hoặc dùng cơ chế thread-affinity do thư viện hỗ trợ.

Tương tự, mở tệp trên loop rồi chỉ offload `read()` vẫn để thao tác mở/đóng có khả năng chặn nằm trên loop. Chọn ranh giới gồm đủ thao tác liên quan và dùng `with`/`try/finally` để giải phóng tài nguyên cả khi có lỗi. Không trả một cursor còn mở cho coroutine rồi vô tình fetch đồng bộ trên event loop.

Các nguyên tắc khi có dữ liệu dùng chung:

- Ưu tiên truyền tham số đơn giản, bất biến và trả về kết quả độc lập.
- `asyncio.Lock` chỉ phối hợp task trong loop; nó không phải khóa bảo vệ worker thread. Nếu thật sự phải bảo vệ trạng thái giữa thread, chọn cơ chế luồng phù hợp và tránh giữ khóa đồng bộ trong lúc chờ I/O trên loop.
- Worker không trực tiếp sửa `asyncio.Queue`, task hay future thuộc loop. Nếu cần báo về giữa chừng, dùng API giao tiếp thread-safe như `loop.call_soon_threadsafe()` và thiết kế giới hạn bộ đệm.
- `contextvars` hữu ích cho mã request và log, nhưng không phải kênh trả kết quả. Không trông chờ việc gán lại context variable trong worker tự xuất hiện ở context của coroutine gọi.
- Không để worker đợi một công việc khác cùng pool khi pool không còn worker trống. Chu trình chờ lẫn nhau có thể gây deadlock dù event loop vẫn chạy.

## Đưa vào CLI và dịch vụ web

Với CLI bất đồng bộ, mục tiêu thường là tiếp tục cập nhật tiến độ hoặc xử lý nhiều đơn vị I/O trong khi chờ thư viện đồng bộ. Nếu cả CLI chỉ làm một việc đồng bộ rồi thoát và không có công việc đồng thời nào khác, có thể chưa cần thêm `asyncio` và thread.

Với dịch vụ ASGI, hãy xem lời gọi offload là một phần của request trừ khi đã có thiết kế tác vụ nền rõ ràng. Pool trong process không phải hệ thống hàng đợi bền vững. Một task tạo bằng `create_task()` có thể bị mất khi worker web khởi động lại; lỗi của nó cũng cần nơi tiếp nhận.

Với ứng dụng WSGI đồng bộ truyền thống, không nên áp dụng máy móc cùng mẫu handler async. Kiểm tra mô hình thực thi của framework và máy chủ. Một framework có thể tự đưa handler đồng bộ vào thread pool, nhưng gọi một helper đồng bộ từ handler `async def` không nhất thiết được xử lý tương tự. Nếu framework đã offload, thêm một lớp offload nữa có thể làm tăng số hàng đợi và khó theo dõi timeout.

Khi đóng gói và phát hành ứng dụng, đặt các giới hạn pool/queue/timeout ở nơi cấu hình được. Giải thích chúng theo đơn vị mỗi process hay toàn dịch vụ; không mặc định tăng `max_workers` là cách sửa mọi độ trễ.

## Kiểm tra mà không chỉ nhìn tổng thời gian

Một bài kiểm tra “hàm cuối cùng trả đúng chuỗi” chưa phát hiện được event loop đã bị đứng giữa chừng. Cần tách hai loại tiêu chí:

- **Kết quả nghiệp vụ:** giá trị, ngoại lệ, đóng tài nguyên và tính lũy đẳng có đúng không?
- **Khả năng đáp ứng:** task khác còn được chạy khi I/O đồng bộ đang chờ không?

Có thể xây dựng kiểm tra nhỏ, ngoại tuyến với một fake đồng bộ có độ trễ hữu hạn và một coroutine heartbeat. Thu các mốc bằng `loop.time()` hoặc `time.perf_counter()`, so sánh khoảng cách giữa các nhịp. Không kiểm thử bằng điều kiện quá khít như “xong trong đúng 0,2 giây”; máy CI và lịch luồng có dao động.

Với kiểm tra tự động cần ít phụ thuộc lịch chạy hơn, dùng một tín hiệu cho biết worker đã bắt đầu và một tín hiệu cho phép kết thúc; worker phải có thời hạn chờ dự phòng để kiểm tra không bị treo nếu có lỗi. Chỉ cho worker kết thúc sau khi đã quan sát được một task khác tiến triển. Không bắt event loop chờ `threading.Event.wait()` trực tiếp để quan sát tín hiệu đó.

Các tình huống nên có trong bộ kiểm thử của ứng dụng:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Lời gọi thành công | Kết quả được thu, heartbeat vẫn tiến triển |
| Worker ném ngoại lệ | Ngoại lệ đến đúng bên gọi, không bị mất trong task nền |
| Quá thời hạn trước khi được chạy | Không báo nhầm rằng tác dụng phụ chắc chắn đã xảy ra hoặc chắc chắn chưa xảy ra |
| Bên gọi bị hủy khi worker đang chạy | Còn theo dõi và dọn worker theo chính sách, không nhả tài nguyên đang được dùng |
| Hàng đợi đạt giới hạn | Có backpressure hoặc từ chối rõ ràng, không tích tụ vô hạn |
| Ứng dụng shutdown | Dừng nhận việc, xử lý việc còn lại và giải phóng pool đúng thứ tự |

Trong môi trường phát triển, có thể bật `asyncio.run(main(), debug=True)` và điều chỉnh `loop.slow_callback_duration` để phát hiện callback/coroutine giữ loop quá lâu. Tính năng này là công cụ chẩn đoán, không phải bằng chứng mọi đường chạy đều không chặn. Xem [Debug Mode](https://docs.python.org/3.11/library/asyncio-dev.html#debug-mode).

Khi vận hành, theo dõi riêng thời gian chờ được nhận việc, thời gian chờ worker, thời gian thực thi, số việc đang chạy và độ trễ event loop. Nếu chỉ ghi tổng thời gian request, rất khó phân biệt thư viện ngoài chậm với pool bão hòa. Log cũng có thể gây chặn nếu handler thực hiện I/O đồng bộ; đường quan sát không được trở thành điểm nghẽn mới.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| `await asyncio.to_thread(legacy_lookup(7, delay=0.2))` vẫn làm heartbeat đứng | Hàm được gọi khi tính đối số trên loop, trước khi offload; giá trị trả về cũng không phải callable | Truyền `legacy_lookup, 7, delay=0.2` để worker gọi hàm |
| Truyền một hàm `async def` vào `to_thread()` rồi nhận đối tượng coroutine | Thread chỉ gọi hàm tạo coroutine, không thực thi thân coroutine | Với API async thật, `await` trực tiếp; worker của `to_thread()` phải là `def` |
| Gọi `concurrent.futures.Future.result()` trên loop khi việc chưa xong | Lấy kết quả theo API đồng bộ khiến mọi task khác phải chờ | Dùng future do `run_in_executor()` trả về và `await` nó |
| Thử lại thao tác ghi ngay khi timeout vì cho rằng thread đã dừng | Hủy bên chờ không hủy lời gọi đang chạy; có thể ghi hai lần | Đặt timeout trong thư viện I/O, theo dõi worker và dùng khóa lũy đẳng cho lần thử lại có tác dụng phụ |
| Tách mở, dùng và đóng connection thành ba lần offload | Các lần gọi có thể chạy trên thread khác nhau, vi phạm thread-affinity hoặc làm rò tài nguyên khi lỗi | Gói toàn bộ đơn vị I/O trong một `def`, tạo và đóng tài nguyên bằng `with` hoặc `finally` ở đó |
| Tăng `max_workers` nhưng vẫn gửi mọi đầu vào vào pool | Pool chỉ giới hạn việc chạy, không giới hạn lượng việc chờ; bộ nhớ và độ trễ tăng | Dùng queue hữu hạn, số consumer cố định và chính sách khi đầy; tính giới hạn trên tổng số process |

## Bài thực hành

Các bài dùng giả lập cục bộ và không yêu cầu chạy máy chủ hay kết nối mạng. Có thể giải bằng đọc mã và lập luận; không cần thực thi để đối chiếu.

1. **Ranh giới cơ bản.** Cho `legacy_lookup` như sản phẩm mẫu và handler sai `async def fetch(): return legacy_lookup(3, delay=0.05)`. Viết lại `fetch()` để trả `item-3` mà không đặt I/O đồng bộ trên loop. Nêu nơi chạy phần chuẩn bị đối số nếu phần đó cũng chặn.
2. **Ngoại lệ theo từng đầu vào.** Với hai ID `[2, -1]`, dùng `legacy_lookup` và độ trễ `0.03` giây. Viết coroutine trả đúng danh sách `["item-2", "invalid:-1"]` theo thứ tự đầu vào, xử lý `ValueError` riêng từng ID nhưng không nuốt `CancelledError` hay lỗi bất ngờ. Giải thích vì sao một ID sai không làm mất kết quả ID còn lại.
3. **Hết hạn không phải đã dừng.** Giả sử một worker đồng bộ bắt đầu ngay, chờ I/O `0.08` giây rồi ghi thêm một phần tử vào danh sách chỉ do worker đó sở hữu. Coroutine chỉ chờ `0.03` giây. Lập bảng trạng thái lúc bên chờ hết hạn và sau khi worker hoàn tất; nêu liệu phép ghi có thể xảy ra, ai phải thu hồi công việc, và hai biện pháp để không thử lại gây ghi trùng. Không coi các mốc giả định là cam kết thời gian thực.
4. **Thiết kế CLI có giới hạn.** Hàm `render_label_sync(item_id)` chờ I/O giả lập `0.08` giây rồi trả `label-{item_id}`. Phác thảo chương trình cho sáu ID `0` đến `5`, heartbeat chạy đồng thời, tối đa hai lời gọi I/O thực thi và đầu ra theo thứ tự ID. Ghi rõ ranh giới `def`/`async def`, chủ sở hữu pool, xử lý nếu bên chờ hết hạn sau `0.03` giây, và cách đổi cơ chế nhận việc nếu đầu vào đến liên tục thay vì chỉ sáu ID.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. `fetch()` chỉ điều phối; lời gọi đồng bộ chạy trong executor mặc định:

   ```python
   async def fetch() -> str:
       return await asyncio.to_thread(legacy_lookup, 3, delay=0.05)
   ```

   Dùng `asyncio` và `legacy_lookup` của sản phẩm mẫu. Không gọi `legacy_lookup` trước khi truyền cho `to_thread()`. Nếu chuẩn bị đối số cũng chặn, đưa cả bước chuẩn bị và tra cứu vào cùng hàm đồng bộ; đối số của `to_thread()` vẫn được tính ở luồng gọi.

2. Bắt đúng lỗi dữ liệu trong mỗi coroutine, rồi gom kết quả theo thứ tự đầu vào:

   ```python
   async def collect() -> list[str]:
       async def one(item_id: int) -> str:
           try:
               return await asyncio.to_thread(
                   legacy_lookup, item_id, delay=0.03
               )
           except ValueError:
               return f"invalid:{item_id}"

       return await asyncio.gather(*(one(i) for i in [2, -1]))
   ```

   `gather()` giữ thứ tự đầu vào dù thời điểm hoàn tất khác nhau. `ValueError` được đổi thành dữ liệu ở đúng nhánh nên không làm hỏng ID `2`; không có `except` rộng che hủy hoặc lỗi lập trình khác.

3. Bảng dưới dựa trên giả định worker đã chạy và I/O kết thúc bình thường, không phải phép đo thực tế:

   | Mốc | Bên chờ | Worker / phép ghi |
   | --- | --- | --- |
   | Hết `0.03` giây | `asyncio.timeout()` báo `TimeoutError` ngoài context | Vẫn có thể đang chờ I/O, chưa thể kết luận công việc đã dừng |
   | I/O `0.08` giây hoàn tất | Bên gọi có thể đã rời đường xử lý ban đầu | Worker vẫn có thể ghi một phần tử rồi kết thúc |

   Phạm vi ứng dụng đã nhận công việc phải tiếp tục theo dõi và thu hồi nó; không giải phóng tài nguyên worker đang dùng chỉ vì request hết hạn. Biện pháp thứ nhất là dùng mã lũy đẳng kèm kiểm tra/ghi nguyên tử để lần thử lại không tạo bản ghi thứ hai. Biện pháp thứ hai là giữ trạng thái công việc và kiểm tra kết quả đã xác nhận trước khi quyết định thử lại, không suy ra trạng thái từ timeout. Timeout tầng I/O hoặc dừng hợp tác giúp giới hạn thời gian nhưng không tự hoàn tác tác dụng phụ đã xảy ra.

4. `render_label_sync` là `def`; `render_all`, heartbeat và coroutine cho từng ID là `async def`. CLI tạo một `ThreadPoolExecutor(max_workers=2)` ngoài `asyncio.run()` rồi truyền pool vào. Với lô sáu ID, mỗi coroutine giữ `Semaphore(2)`, `await loop.run_in_executor(pool, render_label_sync, item_id)` và trả chuỗi; `gather()` thu sáu chuỗi theo thứ tự, đồng thời chờ heartbeat hữu hạn. Kết quả là `label-0` đến `label-5`; hai thread là trần thực thi dù các coroutine giữ semaphore bị hủy.

   Sau `0.03` giây hết hạn, coroutine dừng chờ không có nghĩa worker dừng. CLI phải thu hồi việc còn chạy trước khi đóng pool ở ngoài loop; tổng thời gian thoát có thể dài hơn timeout. Không chỉ bọc lời gọi đồng bộ bằng `async def` vì thân hàm vẫn chạy trên loop. Nếu nguồn vào liên tục, thay việc tạo task theo từng phần tử bằng số consumer cố định và queue hữu hạn, đồng thời giới hạn producer đang chờ hoặc từ chối khi đầy. Pool thuộc chương trình, không tạo lại cho từng ID.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao `await asyncio.sleep(0)` trước một lời gọi đồng bộ dài vẫn không bảo vệ được khả năng đáp ứng trong lời gọi đó?
2. Tạo đối tượng bằng `asyncio.to_thread()` khác gọi `run_in_executor()` về thời điểm gửi việc như thế nào?
3. Tại sao cần đo lại trước khi dùng thread cho một vòng lặp Python nặng CPU trên CPython có GIL?
4. `contextvars` truyền sang worker có thay thế cho dữ liệu trả về và khóa bảo vệ trạng thái dùng chung không?
5. Vì sao `asyncio.shield(job)` không biến timeout thành thời hạn kết thúc bắt buộc của thread?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Lần `sleep(0)` chỉ nhường loop tại điểm đó. Khi lời gọi đồng bộ bắt đầu, loop lại bị chiếm cho đến khi hàm trả về; cần đổi sang API async hoặc offload chính phần chặn.
2. `to_thread()` tạo coroutine chưa chạy; công việc bắt đầu được gửi khi coroutine được thực thi bởi `await` hoặc task. `run_in_executor()` gửi việc khi được gọi và trả một `asyncio.Future`, nên vòng đời công việc có thể bắt đầu trước điểm `await`.
3. Thread không mặc nhiên tạo khả năng chạy song song mã Python qua nhiều lõi trong cấu hình có GIL. Tranh CPU và chi phí chuyển ngữ cảnh có thể làm tăng độ trễ; cân nhắc process pool cho tính toán phù hợp, còn phần mở rộng giải phóng GIL cần đo riêng.
4. Không. Context giúp chuyển thông tin theo request sang worker, không tự truyền việc gán ngược về context bên gọi và không tạo tính nguyên tử cho dữ liệu dùng chung. Trả dữ liệu tường minh và dùng cơ chế đồng bộ đúng loại khi thực sự cần chia sẻ.
5. `shield()` chỉ ngăn hủy lan từ lần chờ vào task được bảo vệ; nó không giết thread hay rút ngắn I/O. Muốn dọn worker phải giữ tham chiếu, yêu cầu dừng hợp tác nếu có và chờ thu hồi theo chính sách; bước này có thể vượt thời hạn bên chờ.

</details>

## Checklist trước khi xuất bản

- [ ] Không còn I/O đồng bộ có khả năng chặn được gọi trực tiếp trên đường chạy event loop đã rà soát.
- [ ] Worker truyền vào `to_thread()` là callable đồng bộ, không phải kết quả gọi trước hoặc hàm coroutine.
- [ ] Toàn bộ thao tác mở, dùng và đóng tài nguyên có thread-affinity nằm trong cùng ranh giới phù hợp.
- [ ] Số worker, consumer, phần tử chờ và bên sản xuất đang chờ đều có giới hạn hoặc chính sách từ chối rõ ràng.
- [ ] Cấu hình giới hạn ghi rõ theo mỗi process và đã tính tổng số process của dịch vụ.
- [ ] Timeout bên chờ được phân biệt với timeout trong thư viện I/O; không coi timeout là bằng chứng chưa có tác dụng phụ.
- [ ] Mọi task/future có nơi thu kết quả, ngoại lệ và theo dõi công việc còn chạy sau hủy.
- [ ] Shutdown dừng nhận việc trước, thu hồi công việc theo chính sách rồi mới giải phóng pool/tài nguyên.
- [ ] Tiêu chí kiểm thử bao gồm heartbeat tiến triển, lỗi worker, quá tải và hủy, không chỉ giá trị cuối cùng.
- [ ] Thao tác có tác dụng phụ có quy tắc lũy đẳng hoặc kiểm tra trạng thái trước khi thử lại.

## Ghi nhớ

Đưa thao tác chặn ra khỏi event loop là thiết kế một ranh giới thực thi có quyền sở hữu. Ranh giới đó phải trả lời được công việc chạy ở đâu, bao nhiêu việc được nhận, kết quả đi về thế nào và điều gì xảy ra khi bên gọi không còn chờ nữa.

## Tài liệu tham khảo

- [Python 3.11: Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html) — Tra cứu `to_thread()`, `gather()`, `TaskGroup`, `shield()` và timeout của coroutine.
- [Python 3.11: Event Loop](https://docs.python.org/3.11/library/asyncio-eventloop.html) — Tra cứu `run_in_executor()`, chọn executor và cầu nối giữa event loop với mã đồng bộ.
- [Python: concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html) — Tra cứu giới hạn thread pool, trạng thái future và quy tắc `shutdown()` với công việc đang chạy.
- [Python 3.11: Developing with asyncio](https://docs.python.org/3.11/library/asyncio-dev.html) — Tra cứu mã chặn, thao tác thread-safe và chế độ debug để nhận diện callback chậm.
