# Giới hạn số tác vụ đồng thời và điều tiết luồng công việc

> **Trọng tâm bài học:** Giới hạn đồng thời phải đi cùng giới hạn hàng chờ, thời hạn và chính sách khi đầy để ứng dụng không tích lũy công việc vượt sức chứa. **Nguyên tắc cốt lõi:** Đặt giới hạn tại đúng tài nguyên và phạm vi chia sẻ, đồng thời truyền sức ép ngược về nguồn thay vì chỉ chuyển phần chờ sang các task khác.

## Mục tiêu học tập

- Phân biệt giới hạn đồng thời, độ dài hàng chờ, tốc độ bắt đầu và thời hạn xử lý.
- Thiết kế pipeline hữu hạn bằng `asyncio.Queue` và nhóm worker cố định, có backpressure lên producer.
- Xác định phạm vi semaphore, timeout và deadline để tính đúng ngân sách tài nguyên, thời gian.
- Phân tích đường đi khi queue đầy, worker lỗi hoặc ứng dụng dừng để không báo nhầm công việc đã thành công.

Một ứng dụng Python có thể nhận công việc nhanh hơn khả năng xử lý: công cụ dòng lệnh đọc hàng nghìn bản ghi, dịch vụ web nhận nhiều yêu cầu cùng lúc, hoặc tác vụ nền tạo nhiều lần gọi đến cơ sở dữ liệu. Tạo thêm coroutine không làm cơ sở dữ liệu có thêm kết nối và cũng không làm bộ nhớ trở nên vô hạn.

Điều cần kiểm soát không chỉ là **bao nhiêu công việc đang chạy**, mà còn là **bao nhiêu công việc được phép chờ**, **chờ trong bao lâu**, và **điều gì xảy ra khi không còn sức chứa**. Bài này xây dựng các giới hạn đó bằng công cụ thư viện chuẩn, trong phạm vi ứng dụng dòng lệnh, dịch vụ WSGI/ASGI và bộ xử lý tác vụ nền.

Các ví dụ dùng Python 3.11 trở lên để sử dụng `asyncio.TaskGroup` và `asyncio.timeout()`. Chúng chỉ mô phỏng công việc cục bộ với số lượng hữu hạn, không gọi mạng, không kết nối cơ sở dữ liệu và không tạo tải lên dịch vụ thật. Mục đích là đọc, phân tích và điều chỉnh thiết kế; các đoạn mã không phải kết quả đo hiệu năng.

## 1. Bốn đại lượng cần tách biệt

| Đại lượng | Câu hỏi được trả lời | Công cụ thường dùng |
| --- | --- | --- |
| Số công việc đang xử lý | Có bao nhiêu công việc chiếm tài nguyên ngay lúc này? | Số worker, `Semaphore`, pool kết nối |
| Số công việc đang chờ | Có bao nhiêu công việc đã nhận nhưng chưa được xử lý? | `Queue(maxsize=...)`, giới hạn tiếp nhận |
| Tốc độ bắt đầu công việc | Trong mỗi khoảng thời gian, được bắt đầu bao nhiêu công việc? | Bộ điều tiết tốc độ, token bucket |
| Thời hạn | Công việc hoặc một bước được phép kéo dài đến khi nào? | Timeout, deadline, hủy tác vụ |

Đây là bốn giới hạn khác nhau. Một semaphore có giá trị 4 có thể giữ số lần xử lý đồng thời không quá 4, nhưng vẫn cho phép tạo một triệu task đang chờ nó. Một hàng đợi có 20 ô có thể giới hạn lượng chờ, nhưng không tự giới hạn số lần gọi mỗi giây. Timeout ngăn chờ quá lâu theo chính sách đã chọn, nhưng không thay thế hàng đợi có giới hạn.

### 1.1. Đồng thời không đồng nghĩa với song song

Trong một event loop, coroutine thường nhường quyền ở các điểm `await`. Nhiều công việc I/O có thể tiến triển xen kẽ, dù không thực thi mã Python cùng lúc trên nhiều lõi. Đoạn xử lý CPU kéo dài hoặc một hàm đồng bộ chặn luồng vẫn có thể làm toàn bộ event loop ngừng đáp ứng.

Giới hạn đồng thời hữu ích cho cả công việc I/O lẫn CPU, nhưng cách thực hiện khác nhau:

- Coroutine I/O: giới hạn bằng worker bất đồng bộ, semaphore và pool của thư viện sử dụng.
- I/O đồng bộ: có thể dùng thread pool với số luồng hữu hạn; vẫn phải giới hạn phần việc chờ gửi vào pool.
- Công việc CPU cần nhiều lõi: cân nhắc process pool phù hợp; số tiến trình, bộ nhớ mỗi việc và lượng việc chờ đều cần giới hạn.

Không chuyển một hàm chặn vào `async def` rồi coi nó là bất đồng bộ. Cũng không nên suy ra rằng hủy coroutine đang chờ thread sẽ dừng được hàm đã chạy trong thread đó.

## 2. Xác định ngân sách tài nguyên trước khi chọn con số

Giả sử một bộ xử lý cục bộ có các điều kiện thiết kế sau:

- Chỉ cho phép 3 công việc đang xử lý.
- Chỉ cho phép 4 công việc đang chờ trong hàng đợi.
- Mỗi phần tử hàng đợi là một mã định danh nhỏ, không phải toàn bộ nội dung tệp.
- Nguồn sinh công việc có thể dừng ở `await queue.put(...)` khi hàng đợi đầy.

Khi 3 worker đều bận và 4 ô đợi đều kín, producer phải đợi. Đây là **backpressure**: sức chứa có hạn ở phía sau được truyền ngược về phía tạo công việc.

```mermaid
flowchart LR
    S["Nguồn công việc hữu hạn"] --> P["Producer: await put"]
    P --> Q["Queue: tối đa 4 phần tử"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> R["Ghi kết quả"]
    W2 --> R
    W3 --> R
    Q -.->|Đầy: producer phải chờ| P
```

Trong mô hình này, tối đa 7 công việc nằm trong phần “đợi hoặc đang xử lý”. Producer còn có thể đang giữ một phần tử chưa đưa được vào hàng đợi; nguồn dữ liệu, nơi ghi kết quả và các thư viện bên dưới cũng có thể có bộ đệm riêng. Vì vậy, `3 + 4` không phải là toàn bộ số đối tượng trong bộ nhớ của ứng dụng.

### 2.1. Giới hạn theo số lượng chưa chắc giới hạn được bộ nhớ

Một hàng đợi 4 mã định danh khác xa một hàng đợi 4 tệp lớn. Ước lượng thô cho bộ nhớ phần tải công việc là:

```text
bộ nhớ phần tải ≈ số phần tử chờ × kích thước trung bình phần tử chờ
                 + số công việc đang chạy × bộ nhớ làm việc mỗi công việc
```

Cần cộng thêm overhead của đối tượng, task, bộ đệm thư viện và kết quả chưa tiêu thụ. Nếu kích thước công việc biến động mạnh, nên:

- Kiểm tra kích thước đầu vào trước khi nhận.
- Đưa tham chiếu hoặc mã bản ghi vào hàng đợi thay vì nội dung lớn.
- Đọc và ghi theo từng phần khi định dạng cho phép.
- Có ngân sách theo byte hoặc theo trọng số, không chỉ theo số phần tử.

Không đọc toàn bộ dữ liệu vào một danh sách khổng lồ rồi mới đưa từng phần tử vào hàng đợi có giới hạn. Khi đó bộ đệm không giới hạn đã nằm ở phía trước hàng đợi.

## 3. Semaphore: giới hạn một đoạn công việc sử dụng tài nguyên

`asyncio.Semaphore(n)` duy trì một số lượng quyền sử dụng. Mỗi lần acquire lấy một quyền; khi release, quyền được trả lại. Khi không còn quyền, coroutine đợi thay vì tiếp tục đi vào vùng được bảo vệ.

Dùng `async with` để quyền được trả lại khi ra khỏi khối, kể cả khi có ngoại lệ hoặc tác vụ bị hủy trong lúc chạy khối đó.

```python
import asyncio


async def read_local_record(record_id: int) -> str:
    # Mô phỏng I/O hợp tác với event loop, không truy cập hệ thống ngoài.
    await asyncio.sleep(0.02)
    return f"record-{record_id}"


async def fetch_with_limit(
    record_id: int,
    permits: asyncio.Semaphore,
) -> str:
    async with permits:
        return await read_local_record(record_id)


async def main() -> None:
    permits = asyncio.Semaphore(2)

    # Sáu task là đầu vào nhỏ, đã được chặn trên về số lượng.
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_with_limit(i, permits))
            for i in range(6)
        ]

    print([task.result() for task in tasks])


if __name__ == "__main__":
    asyncio.run(main())
```

Ví dụ giữ nhiều nhất 2 lần `read_local_record()` trong vùng semaphore. Nó vẫn tạo đủ 6 task ngay từ đầu. Cách này phù hợp khi số đầu vào nhỏ và có giới hạn rõ ràng; không nên thay `range(6)` bằng một nguồn rất lớn hoặc không kết thúc mà giữ nguyên cấu trúc tạo task.

### 3.1. Đặt giới hạn ở đúng phạm vi

Nếu một công việc gồm chuẩn bị dữ liệu, truy cập cơ sở dữ liệu rồi định dạng kết quả, chỉ nên chiếm quyền truy cập cơ sở dữ liệu trong khoảng thực sự sử dụng tài nguyên đó, trừ khi mục tiêu là giới hạn cả công việc.

```python
prepared = prepare_small_input(item)

async with database_slots:
    row = await query_database(prepared)

output = format_small_result(row)
```

Đoạn trên minh họa vị trí đặt giới hạn; các hàm nghiệp vụ và client cơ sở dữ liệu không được triển khai trong ví dụ. Nếu các bước chuẩn bị hoặc định dạng tốn nhiều CPU, đặt chúng ngoài semaphore vẫn không giải quyết được việc chặn event loop.

Một số lỗi phạm vi thường gặp:

- Khởi tạo semaphore ngay trong mỗi lời gọi: mỗi công việc có giới hạn riêng nên không tạo ra giới hạn dùng chung.
- Mỗi yêu cầu web tạo một semaphore mới: không giới hạn tổng tài nguyên của tiến trình phục vụ yêu cầu.
- Chỉ bảo vệ bước tạo coroutine nhưng thực sự `await` nó bên ngoài: giới hạn không bao quanh thời gian làm việc.
- Giữ quyền trong lúc ngủ chờ retry dù tài nguyên đã được giải phóng: làm giảm sức chứa không cần thiết.
- Lấy cùng một semaphore lồng nhau khi không còn quyền: có thể tự gây bế tắc.

Tạo semaphore dùng chung trong vòng đời ứng dụng hoặc pipeline mà nó phải bảo vệ. Các primitive của `asyncio` dành cho phối hợp tác vụ bất đồng bộ, không phải khóa dùng để đồng bộ tùy ý giữa nhiều thread hay nhiều tiến trình.

### 3.2. Semaphore không phải khóa dữ liệu và không phải bộ điều tiết tốc độ

Semaphore với giá trị lớn hơn 1 không ngăn nhiều task cùng thay đổi một trạng thái dùng chung. Nếu cần bảo vệ một bất biến qua các điểm `await`, hãy thiết kế trạng thái hoặc dùng khóa phù hợp.

Ngoài ra, nếu mỗi lần xử lý chỉ mất 1 mili giây, semaphore có 2 quyền vẫn có thể cho rất nhiều công việc bắt đầu trong một giây. Nó không đáp ứng điều kiện “không quá X lần bắt đầu trong một cửa sổ thời gian”. Không dựa vào semaphore để đảm bảo thứ tự ưu tiên hoặc công bằng tuyệt đối giữa các nhóm người dùng.

## 4. Sản phẩm mẫu: hàng đợi có giới hạn và nhóm worker cố định

Đối với nhiều đầu vào hoặc nguồn được đọc dần, cấu trúc dễ kiểm soát hơn là:

1. Một producer đọc từng đầu vào.
2. Một hàng đợi hữu hạn chứa công việc chưa lấy ra xử lý.
3. Một số worker cố định lấy công việc từ hàng đợi.
4. Một chính sách kết thúc, timeout và lỗi rõ ràng.

`asyncio.Queue(maxsize=4)` khiến `await queue.put(item)` chờ khi hàng đợi đầy. Ngược lại, `maxsize=0` có nghĩa là không giới hạn số phần tử, không phải “không cho phần tử nào vào”.

### 4.1. Ví dụ đầy đủ, hữu hạn và chỉ dùng dữ liệu cục bộ

Ví dụ sau tạo 12 mã công việc, 3 worker và 4 ô chờ. `None` là tín hiệu dừng, không phải dữ liệu nghiệp vụ. Mỗi công việc được mô phỏng bằng một lần `asyncio.sleep()` ngắn.

```python
import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class Job:
    job_id: int


async def process_job(job: Job) -> str:
    delay = 0.02 * (1 + job.job_id % 3)
    await asyncio.sleep(delay)
    return f"done-{job.job_id}"


async def worker(
    name: str,
    queue: asyncio.Queue[Job | None],
    results: list[tuple[int, str]],
) -> None:
    while True:
        job = await queue.get()
        try:
            if job is None:
                return

            try:
                # Chỉ giới hạn bước xử lý, không bao gồm lúc đợi trong queue.
                async with asyncio.timeout(0.20):
                    result = await process_job(job)
            except TimeoutError:
                results.append((job.job_id, "timeout"))
            else:
                results.append((job.job_id, result))
                print(f"{name}: {result}")
        finally:
            # Mỗi get() thành công phải có đúng một task_done().
            # Tín hiệu dừng cũng là một phần tử đã lấy ra khỏi queue.
            queue.task_done()


async def main() -> None:
    worker_count = 3
    queue: asyncio.Queue[Job | None] = asyncio.Queue(maxsize=4)
    results: list[tuple[int, str]] = []

    async with asyncio.TaskGroup() as group:
        for number in range(worker_count):
            group.create_task(
                worker(f"worker-{number}", queue, results),
                name=f"worker-{number}",
            )

        # Producer phải await put(), không tạo một task riêng cho mỗi put().
        for job_id in range(12):
            await queue.put(Job(job_id))

        # Chỉ gửi tín hiệu dừng sau khi đã đưa hết công việc vào queue.
        for _ in range(worker_count):
            await queue.put(None)

        await queue.join()

    # Chỉ sắp thứ tự lại khi trình bày, không giữ worker chờ nhau.
    print(sorted(results))


if __name__ == "__main__":
    asyncio.run(main())
```

**Đầu ra:** khi cả 12 việc hoàn tất trong timeout, dòng cuối là danh sách sau; các dòng `worker-N: done-M` trước đó có thứ tự tùy lịch chạy. Đây là kết quả suy ra từ mã, không phải bản ghi thực thi:

```text
[(0, 'done-0'), (1, 'done-1'), (2, 'done-2'), (3, 'done-3'), (4, 'done-4'), (5, 'done-5'), (6, 'done-6'), (7, 'done-7'), (8, 'done-8'), (9, 'done-9'), (10, 'done-10'), (11, 'done-11')]
```

**Phân tích thiết kế:** các lựa chọn dưới đây giữ phần chờ, vòng đời worker và kết quả trong ngân sách đã nêu:

- Chọn đúng 3 worker thay vì một task cho mỗi mã để giữ nhiều nhất 3 lần `process_job()` đang được các worker chờ xử lý tại một thời điểm.
- Chọn queue 4 ô để chặn trên phần chờ; phần tử đang được worker xử lý không còn nằm trong `qsize()`, nên ngân sách còn phải tính riêng 3 việc đang chạy.
- Producer phải chờ nếu không còn ô để truyền backpressure về nguồn, thay vì tạo một task chờ `put()` cho mỗi công việc.
- Mỗi worker nhận một tín hiệu dừng. FIFO của hàng đợi bảo đảm công việc được đưa vào trước các tín hiệu dừng, nhưng không bảo đảm thứ tự hoàn thành.
- Danh sách kết quả có tối đa 12 phần tử vì ví dụ chỉ nhận 12 công việc. Với luồng dài, cần ghi kết quả dần hoặc có thêm kênh đầu ra hữu hạn thay vì tích lũy mãi.
- Các bước chờ đều nhường quyền cho event loop. Không dùng `time.sleep()` trong coroutine.

**Nhánh ngoại lệ:** nếu một việc hết hạn trong khối xử lý, cặp kết quả của mã đó là `(job_id, "timeout")`, không phải `done`. Worker vẫn xác nhận phần tử bằng `task_done()` và nhận việc tiếp theo; vì vậy danh sách cuối phản ánh cả kết quả thất bại thay vì chỉ đếm số lần lấy việc.

Giá trị 0,20 giây là chính sách minh họa cho một bước mô phỏng, không phải khuyến nghị timeout cho API hay cơ sở dữ liệu thật. Bộ lập lịch và tải của máy có thể ảnh hưởng thời gian quan sát được, nên không dùng ví dụ này như phép đo khả năng xử lý.

### 4.2. `task_done()` và `join()` thật sự nói điều gì?

Mỗi `put()` tăng số công việc chưa được xác nhận của queue. Mỗi `task_done()` giảm bộ đếm đó. `join()` hoàn tất khi bộ đếm về 0.

Do đó:

- `join()` không có nghĩa là tất cả công việc đều thành công.
- Công việc timeout trong ví dụ vẫn gọi `task_done()` vì worker đã kết thúc lần xử lý đó và ghi kết quả timeout.
- Gọi `task_done()` thừa có thể gây `ValueError`.
- Quên `task_done()` có thể khiến `join()` chờ mãi.
- Đặt `task_done()` trong `finally` sau một lần `get()` thành công giữ đúng phép đếm khi xử lý lỗi hoặc hủy.

Trong ví dụ, lỗi thông thường không được dự kiến từ `process_job()` sẽ thoát khỏi worker. `TaskGroup` hủy các task còn lại và ngắt luồng đang chạy bên trong nhóm. Bởi vậy, producer hoặc `queue.join()` không bị bỏ lại chờ một nhóm worker đã hỏng trong đường đi lỗi này. Bên gọi nhận lỗi của nhóm thay vì một báo cáo hoàn thành giả.

Đây là chính sách **dừng khi có lỗi ngoài dự kiến**. Nếu ứng dụng cần tiếp tục với công việc khác, hãy bắt những ngoại lệ nghiệp vụ cụ thể, ghi nhận thất bại rồi tiếp tục vòng lặp. Không dùng `except: pass` để biến lỗi hệ thống thành thành công.

## 5. Ba cách khiến giới hạn bị vô hiệu hóa

### 5.1. Tạo mọi task trước rồi mới chờ

```python
# Phản ví dụ minh họa, không dùng với nguồn lớn hoặc vô hạn.
# Semaphore có thể giới hạn vùng I/O nhưng không giới hạn số task được tạo.
tasks = [asyncio.create_task(handle(item)) for item in source]
await asyncio.gather(*tasks)
```

`gather()` không tự chia danh sách đầu vào thành các đợt có sức chứa hữu hạn. Task đang chờ semaphore vẫn cần bộ nhớ cho trạng thái và tham chiếu đầu vào. Sửa bằng cách giới hạn ngay việc tiếp nhận: worker cố định và queue hữu hạn, hoặc một cửa sổ nhỏ các task đang tồn tại.

### 5.2. Tạo task cho thao tác đưa vào queue

```python
# Phản ví dụ: hàng đợi hữu hạn nhưng task chờ put() có thể tăng không giới hạn.
asyncio.create_task(queue.put(item))
```

Động tác trên đẩy bộ đệm sang danh sách các task đang chờ chứ không loại bỏ nó. Producer phải thực sự chờ `await queue.put(item)`, hoặc phải có chính sách từ chối rõ ràng khi không thể chờ.

### 5.3. Bộ đệm đầu ra không có giới hạn

Dù đầu vào tốt, một danh sách `results` tăng mãi vẫn có thể làm hết bộ nhớ. Ví dụ, ba worker đọc tệp nhanh hơn một nơi ghi kết quả; nếu chúng chỉ nối vào danh sách chung, sức ép không quay về nguồn.

Thiết kế pipeline nhiều bước nên có giới hạn ở từng chỗ chuyển giao:

```text
đọc đầu vào
    -> queue A hữu hạn
    -> nhóm biến đổi hữu hạn
    -> queue B hữu hạn
    -> nhóm ghi kết quả hữu hạn
```

Mỗi queue và nhóm worker có chính sách đóng riêng. Phải thiết kế sao cho lỗi ở một bước được truyền về nhóm quản lý chung; nếu bước ghi đã dừng mà bước trước tiếp tục chờ đưa dữ liệu, toàn pipeline có thể treo.

## 6. Khi đầy: chờ, từ chối hay giảm công việc?

Một giới hạn chỉ có ý nghĩa vận hành khi ứng dụng biết làm gì lúc chạm giới hạn.

| Chính sách | Khi thích hợp | Điều cần lưu ý |
| --- | --- | --- |
| Chờ có thời hạn | Producer có thể chậm lại, như CLI đọc dần dữ liệu | Thời gian chờ phải nằm trong ngân sách chung |
| Từ chối sớm | Yêu cầu mới có thể thử lại sau hoặc hệ thống cần giữ ổn định | Báo rõ chưa nhận công việc, tránh để client tưởng đã xử lý |
| Giảm mức phục vụ | Có kết quả rút gọn chấp nhận được | Không làm sai cam kết dữ liệu hoặc nghiệp vụ |
| Thay thế công việc cũ | Chỉ cần trạng thái mới nhất, như cập nhật tiến độ giao diện | Không áp dụng tùy tiện cho giao dịch hoặc công việc bắt buộc |
| Chuyển sang hàng đợi bền vững | Công việc cần sống qua lần khởi động lại | Vẫn cần dung lượng, hạn lưu và chính sách nhận việc |

Ví dụ tiếp nhận không chờ bằng queue cục bộ:

```python
def try_admit(queue: asyncio.Queue[int], item: int) -> bool:
    try:
        queue.put_nowait(item)
    except asyncio.QueueFull:
        return False
    return True
```

Nếu kết quả là `False`, bên gọi phải quyết định cách trả lời hoặc lưu lại yêu cầu theo hợp đồng ứng dụng. Không âm thầm bỏ một công việc quan trọng. Đặc biệt, thêm thành công vào queue trong bộ nhớ chưa phải là cam kết lưu bền khi tiến trình gặp sự cố.

Với yêu cầu HTTP, mã phản hồi phụ thuộc ý nghĩa: giới hạn theo người gọi khác với việc máy chủ tạm hết sức chứa. Không chọn mã chỉ vì queue đầy mà bỏ qua hợp đồng API. Quan trọng là phân biệt “chưa nhận” với “đã nhận và đang xử lý” để tránh gửi trùng khi client thử lại.

## 7. Thời gian chờ, deadline và hủy

### 7.1. Phân biệt timeout của từng giai đoạn

Một công việc có thể đi qua nhiều khoảng thời gian:

```text
chờ tiếp nhận -> chờ queue -> chờ tài nguyên -> xử lý -> ghi kết quả
```

Trong ví dụ worker ở trên, `asyncio.timeout(0.20)` chỉ bao quanh xử lý. Công việc có thể đã chờ trong queue trước đó. Nếu cam kết với người gọi là một thời hạn đầu-cuối, cần tính cả thời gian chờ.

Có thể ghi lại deadline khi công việc được nhận, dùng đồng hồ đơn điệu của event loop:

```python
loop = asyncio.get_running_loop()
deadline = loop.time() + total_budget
```

Khi bắt đầu mỗi giai đoạn, phần thời gian còn lại là `deadline - loop.time()`. Nếu đã hết, không nên bắt đầu một công việc đắt tiền rồi mới phát hiện quá hạn. Trong Python 3.11+, `asyncio.timeout_at(deadline)` có thể biểu diễn mốc tuyệt đối trên cùng đồng hồ event loop.

Deadline này là giá trị dùng trong một tiến trình và event loop tương ứng. Không lưu nguyên giá trị `loop.time()` vào thông điệp để một máy khác diễn giải như thời gian lịch. Với công việc đi qua nhiều dịch vụ hoặc hàng đợi bền vững, phải thiết kế định dạng thời hạn và cách xử lý lệch đồng hồ riêng.

### 7.2. Chờ semaphore có tính vào timeout không?

Vị trí lồng hai khối làm thay đổi chính sách:

```python
# Ngân sách bao gồm cả chờ quyền và xử lý.
async with asyncio.timeout(0.5):
    async with slots:
        await operation()
```

```python
# Chờ quyền không bị timeout bởi khối bên trong.
async with slots:
    async with asyncio.timeout(0.5):
        await operation()
```

`slots` và `operation()` là các thành phần minh họa của ứng dụng. Chọn cấu trúc dựa trên cam kết thời gian, không dựa trên hình thức ngắn gọn. Bắt `TimeoutError` bên ngoài khối `asyncio.timeout()` tương ứng để xử lý việc hết hạn do context manager đó phát ra.

### 7.3. Hủy là hợp tác, không phải nút dừng cứng

Trong mô hình `asyncio`, yêu cầu hủy thường được đưa vào coroutine ở một điểm chờ. Mã chặn event loop hoặc nuốt lỗi hủy có thể làm thời gian dừng kéo dài. Vì vậy:

- Dọn dẹp bằng `try/finally` và context manager.
- Không bắt rồi bỏ qua `asyncio.CancelledError`; nếu cần dọn dẹp riêng, phải truyền lại việc hủy.
- Không mặc định rằng hết timeout đồng nghĩa tác động bên ngoài đã được hoàn tác.
- Với giao dịch hoặc thao tác có hiệu ứng, cần biết trạng thái commit, cơ chế rollback và cách nhận diện yêu cầu lặp.

Nếu coroutine đang chờ `asyncio.to_thread()` bị hủy, hàm đồng bộ đã bắt đầu trong thread không tự động dừng theo. Nếu nhả semaphore ngay khi coroutine đó bị hủy, trong khi thread vẫn chạy, số thao tác đồng bộ thực tế có thể khác điều mà semaphore biểu diễn. Khi phối hợp thread hoặc tiến trình, hãy gắn giới hạn với vòng đời công việc thật sự và thiết kế cách dừng phù hợp cho thư viện đang dùng.

## 8. Giới hạn tốc độ và giới hạn đồng thời bổ sung cho nhau

Giả sử hệ thống chỉ cho 3 thao tác đồng thời. Nếu mỗi thao tác hoàn thành rất nhanh, tốc độ bắt đầu vẫn có thể cao. Ngược lại, bộ điều tiết cho 2 lần bắt đầu mỗi giây nhưng mỗi công việc kéo dài 10 giây có thể để lại nhiều công việc cùng tồn tại.

Một thiết kế có thể cần cả hai:

- **Rate limit:** bao nhiêu công việc được bắt đầu theo thời gian.
- **Concurrency limit:** bao nhiêu công việc được giữ tài nguyên cùng lúc.
- **Queue bound:** bao nhiêu công việc được chờ hai điều kiện trên.

### 8.1. Bộ phát nhịp tuần tự đơn giản

Đoạn mã độc lập dưới đây chỉ minh họa khoảng cách giữa các lần bắt đầu trong một luồng tuần tự, với đúng 4 công việc cục bộ:

```python
import asyncio


async def local_step(item: int) -> None:
    await asyncio.sleep(0.01)
    print(f"handled {item}")


async def main() -> None:
    loop = asyncio.get_running_loop()
    interval = 0.10
    next_start = loop.time()

    for item in range(4):
        await asyncio.sleep(max(0.0, next_start - loop.time()))
        started = loop.time()
        next_start = started + interval
        await local_step(item)


if __name__ == "__main__":
    asyncio.run(main())
```

Trong một lượt gọi `main()`, mỗi lần bắt đầu cách lần bắt đầu trước ít nhất khoảng nhịp theo đồng hồ của chương trình; nếu xử lý chậm hơn nhịp, nó không phát bù một loạt công việc ngay lập tức. Đây là ví dụ tuần tự, không phải bộ giới hạn dùng chung giữa nhiều worker hay nhiều tiến trình, cũng không phải bộ lập lịch thời gian thực.

Token bucket là một lựa chọn khác: token được bổ sung theo tốc độ định trước và có sức chứa tối đa; bắt đầu công việc phải lấy token. Sức chứa quyết định mức dồn cục ngắn hạn có thể được chấp nhận. Nếu nhiều worker cùng chia sẻ bucket, việc kiểm tra và lấy token phải được phối hợp đúng, không để tất cả cùng thấy một token rồi cùng sử dụng.

Khi kết hợp rate limiter và semaphore, thứ tự chờ cũng có ảnh hưởng: giữ slot đồng thời trong lúc chờ token có thể làm phí slot; lấy token quá sớm có thể làm thời điểm thực sự bắt đầu lệch khỏi chính sách. Với yêu cầu tốc độ nghiêm ngặt, nên có bộ lập lịch tập trung quyết định thời điểm phát việc thay vì ghép hai primitive rồi giả định chúng tự tạo ra cam kết mong muốn.

### 8.2. Retry là công việc mới đối với ngân sách

Một công việc lỗi có thể tạo thêm nhiều lần thử. Nếu các lần thử không đi qua giới hạn chung, tổng lưu lượng có thể vượt dự tính dù đầu vào ban đầu nhỏ.

Chính sách retry nên nêu rõ:

1. Chỉ retry lỗi nào được coi là tạm thời.
2. Có tối đa bao nhiêu lần thử và deadline tổng là bao lâu.
3. Mỗi lần thử vẫn phải đi qua giới hạn tài nguyên và tốc độ.
4. Có backoff và độ lệch ngẫu nhiên khi nhiều công việc có thể thử lại cùng lúc.
5. Thao tác có an toàn khi lặp hay có khóa nhận diện yêu cầu để chống hiệu ứng trùng hay không.

Không đẩy công việc retry trở lại chính queue đã đầy trong lúc mọi worker đều đang làm điều đó: tất cả có thể chờ `put()` mà không còn worker nào lấy phần tử ra. Một lịch retry riêng có dung lượng hữu hạn, hoặc retry cục bộ có giới hạn, cần được thiết kế cùng cơ chế đóng và deadline. Nếu giữ một worker để ngủ backoff, đó cũng là một phần chi phí chiếm worker cần tính đến.

## 9. Gắn giới hạn với cơ sở dữ liệu, API và máy chủ ứng dụng

### 9.1. Pool kết nối là một giới hạn, chưa phải toàn bộ chính sách

Pool cơ sở dữ liệu thường giới hạn số kết nối đồng thời của một client. Nhưng ứng dụng còn phải quyết định bao nhiêu task được chờ lấy kết nối và chờ trong bao lâu.

Nếu 20 task cùng cần kết nối trong khi pool chỉ có 4, việc tăng worker lên 40 thường chỉ làm hàng chờ dài thêm. Ngược lại, nếu worker còn thực hiện các bước không dùng cơ sở dữ liệu, số worker có thể lớn hơn pool mà vẫn hợp lý. Hãy đếm thời gian chiếm từng tài nguyên thay vì ép mọi con số bằng nhau.

Tránh giữ kết nối hoặc transaction trong lúc chờ một queue khác, ngủ backoff hay gọi một bước chậm không liên quan. Các tài nguyên đã lấy nhưng chưa nhả có thể tạo vòng chờ giữa các tầng.

### 9.2. Một giới hạn cục bộ không trở thành giới hạn toàn hệ thống

Semaphore nằm trong bộ nhớ một tiến trình. Ví dụ cấu hình giả định:

```text
2 bản sao dịch vụ
× 3 tiến trình mỗi bản sao
× 4 quyền trong semaphore mỗi tiến trình
= tối đa 24 quyền cục bộ cộng lại
```

Phép nhân trên chỉ mô tả các semaphore độc lập được cấu hình như vậy, không khẳng định mọi tiến trình luôn dùng đủ quyền. Nếu một hệ thống bên ngoài chỉ dành ngân sách nhỏ hơn cho cả ứng dụng, phải chia ngân sách giữa các tiến trình hoặc dùng cơ chế phối hợp chung.

Với máy chủ ASGI, số coroutine có thể chờ rất lớn nhưng tài nguyên thực tế vẫn hữu hạn. Với máy chủ WSGI đồng bộ, số tiến trình và thread phục vụ là một giới hạn quan trọng; không áp dụng nguyên xi primitive `asyncio` vào các luồng xử lý đồng bộ độc lập. Trong cả hai trường hợp, cần xem thêm giới hạn tiếp nhận và timeout của máy chủ, không chỉ mã trong handler.

### 9.3. Đưa việc sang thread/process pool không làm phần chờ biến mất

`max_workers` giới hạn số worker của executor. Nó không tự chứng minh rằng toàn bộ công việc đã được ứng dụng gửi vào executor có một bộ đệm chờ nhỏ.

Với nguồn lớn, chỉ duy trì một cửa sổ hữu hạn các future đã submit. Khi một future hoàn tất, thu kết quả rồi mới gửi công việc tiếp theo. Tương tự, gọi `asyncio.to_thread()` cho mọi phần tử trong một danh sách task khổng lồ chỉ chuyển nơi thực thi, không giải quyết số task chờ.

Đặc biệt với process pool, dữ liệu phải chuyển giữa tiến trình có thể tạo thêm chi phí sao chép, tuần tự hóa và bộ đệm. Giới hạn theo số công việc nên được kiểm tra cùng kích thước dữ liệu thực tế, không chỉ số lõi CPU.

## 10. Chọn và điều chỉnh giới hạn bằng tín hiệu nào?

Không có một giá trị đồng thời tối ưu cho mọi ứng dụng. Bắt đầu từ ngân sách tài nguyên đã biết, chọn giá trị bảo thủ, rồi chỉ điều chỉnh dựa trên quan sát trong môi trường được phép kiểm thử.

### 10.1. Ước lượng quan hệ giữa lưu lượng và thời gian

Trong hệ thống ổn định, quan hệ Little có dạng:

```text
số công việc trung bình trong hệ thống
≈ tốc độ hoàn thành trung bình × thời gian lưu trung bình
```

Nếu chỉ xét một bước xử lý, phải dùng thời gian ở đúng bước đó. Nếu xét cả pipeline, phải dùng thời gian đầu-cuối và đếm cả công việc đang chờ trong cùng ranh giới. Không lấy thời gian xử lý ghép với tổng độ dài hàng đợi rồi coi là một phép tính nhất quán.

Ví dụ giả định một bước hoàn thành trung bình 5 việc/giây, mỗi việc ở bước đó trung bình 0,4 giây. Số việc trung bình hiện diện ở bước đó xấp xỉ `5 × 0,4 = 2`. Đây là quan hệ trung bình trong trạng thái ổn định, không chứng minh 2 worker đủ cho mọi đỉnh tải và không xác định được độ trễ đuôi.

### 10.2. Quan sát cả hàng chờ lẫn thời gian

| Tín hiệu | Ý nghĩa cần kiểm tra |
| --- | --- |
| Số công việc đang chạy | Giới hạn có được tuân thủ tại đúng tài nguyên không? |
| Độ dài queue và tuổi công việc cũ nhất | Có tích tụ công việc hay công việc sắp hết hạn không? |
| Thời gian chờ nhận slot | Hạn chế nằm ở tài nguyên hay ở bước khác? |
| Thời gian xử lý, độ trễ đầu-cuối | Tăng đồng thời có làm từng việc chậm hơn không? |
| Số timeout, từ chối, retry và thất bại | Hệ thống đang giảm tải có chủ đích hay mất kiểm soát? |
| Bộ nhớ, số kết nối và mức sử dụng CPU | Giới hạn logic có khớp với tài nguyên thực không? |
| Số lần hoàn thành mỗi đơn vị thời gian | Có thêm kết quả hữu ích hay chỉ thêm việc chờ? |

Queue luôn sát giới hạn không tự động có nghĩa cần tăng queue. Nếu nguồn vào lâu dài nhanh hơn khả năng xử lý, queue lớn chỉ trì hoãn lúc phải từ chối và làm người dùng chờ lâu hơn. Tăng đồng thời cũng có thể làm tài nguyên bên dưới tranh chấp nhiều hơn và giảm thông lượng.

Nên thay từng biến, giữ nguyên các điều kiện khác và ghi rõ phạm vi đo. Bài này không yêu cầu chạy thử tải, mở nhiều kết nối hoặc thực hiện thí nghiệm với dịch vụ ngoài.

## 11. Đóng ứng dụng có kiểm soát

Dừng ứng dụng là một phần của điều tiết luồng công việc. Trình tự thường dùng:

1. Ngừng nhận công việc mới.
2. Đóng hoặc dừng producer để không còn phần tử xuất hiện sau tín hiệu kết thúc.
3. Cho công việc đã nhận được xử lý trong ngân sách dừng mềm.
4. Khi hết ngân sách, hủy các task còn lại và chờ chúng dọn dẹp theo khả năng hợp tác.
5. Ghi rõ công việc nào thành công, thất bại, chưa bắt đầu hoặc chưa xác định được kết quả.
6. Đóng pool kết nối và các tài nguyên dùng chung sau khi các worker không còn cần chúng.

Ở ví dụ cục bộ, producer hữu hạn và gửi một `None` cho mỗi worker. Với nhiều producer, chỉ một thành phần điều phối biết tất cả producer đã kết thúc mới nên phát tín hiệu dừng. Nếu một producer tự gửi tín hiệu dừng trong khi producer khác còn đưa việc vào, worker có thể thoát quá sớm.

Không đồng nhất việc gọi `task_done()` với lưu bền hoặc xác nhận giao dịch. Khi worker bị hủy giữa chừng, bộ đếm queue có thể đã được giảm trong `finally`, nhưng công việc chưa chắc hoàn tất nghiệp vụ. Nếu cần khôi phục sau sự cố, dùng trạng thái bền vững và chính sách xác nhận phù hợp, thay vì dựa riêng vào queue trong bộ nhớ.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân / hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Tạo toàn bộ task rồi để chúng chờ semaphore | Chỉ vùng xử lý bị giới hạn; số task và dữ liệu chúng giữ vẫn tăng | Đọc dần nguồn, dùng số worker cố định và queue hữu hạn như sản phẩm mẫu |
| Dùng `create_task(queue.put(item))` để producer không phải chờ | Task chờ `put()` trở thành bộ đệm mới, làm mất backpressure | Chuyển thành `await queue.put(item)`; nếu không thể chờ, dùng `put_nowait()` và xử lý `QueueFull` rõ ràng |
| Đặt semaphore riêng trong từng lời gọi | Các lời gọi không tranh cùng một tập quyền, nên không có giới hạn chung | Khởi tạo một semaphore trong vòng đời pipeline và truyền cùng đối tượng cho các task |
| Chỉ gọi `task_done()` sau đường xử lý thành công | Timeout hoặc ngoại lệ bỏ qua phép giảm bộ đếm, khiến `join()` có thể chờ mãi | Đặt đúng một `task_done()` trong `finally` sau mỗi `get()` thành công, kể cả tín hiệu dừng |
| Cấp lại toàn bộ timeout sau khi lấy việc khỏi queue | Thời gian đã chờ bị bỏ qua, nên vượt ngân sách đầu-cuối | Gắn deadline lúc nhận việc, kiểm tra phần thời gian còn lại và dùng `timeout_at()` trên cùng đồng hồ event loop |

## Bài thực hành

Không cần chạy mã, tạo tải hoặc kết nối dịch vụ thật để làm các câu sau.

### Bài 1: Đếm đúng giới hạn

Một pipeline có 2 worker, queue có `maxsize=3`, một producer đọc từng mã công việc và `await queue.put(...)`. Không có bộ đệm đầu ra; mỗi worker ghi xong kết quả trước khi lấy việc tiếp theo.

1. Có tối đa bao nhiêu công việc nằm trong queue hoặc đang được worker xử lý?
2. Vì sao số đó không nhất thiết bằng tổng số đối tượng công việc đang tồn tại trong tiến trình?
3. Nếu đổi `await queue.put(item)` thành `create_task(queue.put(item))`, điều gì mất đi?

### Bài 2: Đọc phạm vi timeout

Một yêu cầu có ngân sách đầu-cuối 1 giây. Nó đã chờ queue 0,7 giây, sau đó worker mới bắt đầu một timeout xử lý 0,8 giây.

1. Cách đặt timeout đó có bảo đảm ngân sách đầu-cuối không?
2. Theo ngân sách ban đầu, tại thời điểm worker lấy việc, thời gian còn lại là bao nhiêu?
3. Nên mang thông tin gì theo công việc để quyết định còn được xử lý hay không?

### Bài 3: Tìm ngân sách bị nhân lên

Có 2 tiến trình phục vụ, mỗi tiến trình có semaphore 3 quyền cho cùng một loại thao tác. Một yêu cầu bên ngoài cho phép cả ứng dụng thực hiện nhiều nhất 4 thao tác đồng thời.

1. Hai semaphore độc lập có bảo đảm giới hạn toàn ứng dụng đó không?
2. Đề xuất hai cách giữ tổng ngân sách không vượt yêu cầu, không cần triển khai mã.

### Bài 4: Chọn chính sách khi đầy

Xét hai loại việc: hiển thị tiến độ tải tệp mới nhất trên giao diện và ghi nhận một yêu cầu thanh toán. Với mỗi loại, hãy chọn chính sách khi hàng đợi đầy, cách báo kết quả tiếp nhận và yêu cầu về lưu bền. Không tự giả định được phép bỏ cả hai loại việc như nhau.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

- **Bài 1:** tối đa `2 + 3 = 5` việc ở hai khu vực đã nêu. Producer có thể giữ thêm phần tử đang chờ đưa vào; nguồn và đối tượng khác cũng chiếm bộ nhớ. Tạo task cho `put()` cho phép task chờ tăng lên, làm mất backpressure trực tiếp lên producer.
- **Bài 2:** không bảo đảm 1 giây đầu-cuối; trước các chi phí tiếp theo, còn `1,0 - 0,7 = 0,3` giây. Cần deadline hoặc thời điểm nhận và ngân sách tương ứng; phải tính tiếp thời gian chờ tài nguyên, xử lý và ghi kết quả.
- **Bài 3:** không; tổng số quyền cục bộ là 6. Có thể chia ngân sách bảo thủ thành 2 quyền mỗi tiến trình, hoặc dùng một cơ chế điều phối chung thật sự quản lý ngân sách 4. Khi số tiến trình thay đổi, cách chia tĩnh cũng phải được xem lại.
- **Bài 4:** cập nhật tiến độ có thể gộp theo tệp và chỉ giữ trạng thái mới nhất nếu giao diện chấp nhận. Yêu cầu thanh toán không được âm thầm bỏ; phải từ chối rõ khi chưa nhận, hoặc tiếp nhận bằng cơ chế bền vững và chống hiệu ứng trùng theo hợp đồng đã thiết kế.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao semaphore 2 quyền không bảo đảm tối đa 2 lần bắt đầu mỗi giây?
2. `Queue(maxsize=0)` có nghĩa là không cho phép công việc nào chờ hay không giới hạn hàng chờ?
3. `queue.join()` trả về có chứng minh mọi công việc đã thành công và được lưu bền không?
4. Hủy coroutine đang chờ `to_thread()` có bảo đảm dừng hàm đồng bộ đang chạy trong thread không?
5. Điều gì có thể xảy ra nếu mọi worker đều `await put()` công việc retry vào chính queue đang đầy?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Không, semaphore chỉ đếm số việc cùng giữ quyền. Việc hoàn thành nhanh sẽ trả quyền để việc mới bắt đầu ngay; muốn ràng buộc số lần theo thời gian phải có cơ chế điều tiết tốc độ riêng.
2. Là không giới hạn số phần tử. Muốn giới hạn phần chờ phải chọn `maxsize` dương và bảo đảm producer thực sự đợi hoặc từ chối khi đầy.
3. Không. Nó chỉ xác nhận bộ đếm việc chưa gọi `task_done()` đã về 0; việc timeout cũng có thể đã được xác nhận, còn lưu bền phải do cơ chế lưu trữ bảo đảm.
4. Không. Hủy điểm chờ không tự dừng hàm đã bắt đầu trong thread, nên cần chính sách dừng và giới hạn gắn với vòng đời thao tác thật.
5. Có thể bế tắc: mọi worker chờ ô trống nhưng không còn worker nào lấy phần tử ra. Dùng retry cục bộ hữu hạn hoặc lịch retry riêng có giới hạn, cùng deadline và cơ chế đóng rõ ràng.

</details>

## Checklist trước khi xuất bản

- [ ] Chỉ rõ giới hạn nào áp dụng cho việc đang xử lý, việc chờ và tốc độ bắt đầu; không dùng chúng thay cho nhau.
- [ ] Queue có `maxsize` dương và producer chờ `put()` hoặc xử lý `QueueFull`, không sinh task chờ không giới hạn.
- [ ] Số worker / quyền semaphore có phạm vi chia sẻ đúng; đã tính tổng khi có nhiều tiến trình hoặc bản sao.
- [ ] Đầu vào và đầu ra đều có giới hạn số lượng / kích thước; không tích lũy danh sách kết quả vô hạn.
- [ ] Mỗi `get()` thành công có đúng một `task_done()` kể cả timeout, hủy và tín hiệu dừng.
- [ ] Deadline đầu-cuối tính cả thời gian chờ; không cấp lại toàn bộ ngân sách ở mỗi giai đoạn.
- [ ] Lỗi worker được truyền về nhóm quản lý; không nuốt lỗi hủy hay báo `join()` là bằng chứng thành công nghiệp vụ.
- [ ] Quy định khi đầy và khi dừng phân biệt rõ chưa nhận, đã nhận, thành công và chưa xác định kết quả; ví dụ minh họa vẫn hữu hạn, cục bộ, không tạo tải ngoài.

## Kết luận

Giới hạn số tác vụ đồng thời là bảo vệ tài nguyên đang sử dụng; điều tiết luồng công việc còn phải bảo vệ cả phần chờ và thời gian của người gọi. Một thiết kế tốt trả lời được năm câu hỏi: nhận tối đa bao nhiêu việc, cho bao nhiêu việc chạy, mỗi việc được chờ bao lâu, khi đầy sẽ làm gì, và khi dừng hoặc lỗi thì công việc được ghi nhận ra sao.

Với nguồn lớn, hãy giới hạn ngay từ lúc tiếp nhận bằng queue hữu hạn và nhóm worker cố định. Chỉ thêm semaphore ở ranh giới tài nguyên cần bảo vệ, thêm điều tiết tốc độ khi có ràng buộc theo thời gian, và luôn kiểm tra xem giới hạn đó là của một coroutine, một tiến trình hay toàn ứng dụng.

## Tài liệu tham khảo

- [Python 3.11 — asyncio Queues](https://docs.python.org/3.11/library/asyncio-queue.html): Tra cứu `maxsize`, `put()`, `get()`, `task_done()`, `join()` và ngoại lệ `QueueFull`.
- [Python 3.11 — Synchronization Primitives](https://docs.python.org/3.11/library/asyncio-sync.html): Tra cứu semaphore, cách dùng context manager và phạm vi phối hợp các task trong `asyncio`.
- [Python 3.11 — Coroutines and Tasks](https://docs.python.org/3.11/library/asyncio-task.html): Tra cứu `TaskGroup`, timeout, deadline tuyệt đối, hủy task và giới hạn của `to_thread()`.
