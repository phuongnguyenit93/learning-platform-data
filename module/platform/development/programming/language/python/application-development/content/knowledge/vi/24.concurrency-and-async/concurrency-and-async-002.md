# Lựa chọn asyncio, thread hoặc process theo tính chất công việc

> **Trọng tâm bài học:** Chọn mô hình đồng thời dựa trên nơi ứng dụng tiêu tốn thời gian, giao diện thư viện và giới hạn tài nguyên, thay vì chọn theo số lượng công việc. **Nguyên tắc cốt lõi:** Giữ bản tuần tự đúng làm mốc, giới hạn lượng việc đang chạy lẫn đang chờ, và chỉ tăng độ phức tạp khi phép đo cho thấy lợi ích.

## Mục tiêu học tập

- Phân biệt công việc chờ I/O, tính toán Python thuần và công việc bị nghẽn bởi khóa hoặc tài nguyên dùng chung.
- Chọn `asyncio`, thread hoặc process cho một tình huống cụ thể và giải thích điều kiện để lựa chọn đó có lợi.
- Thiết kế giới hạn worker, hàng đợi, timeout và chính sách lỗi phù hợp với vòng đời ứng dụng.
- Kiểm chứng độ đúng và lập kế hoạch đo toàn bộ chi phí trước khi thay bản tuần tự bằng bản đồng thời.

Một ứng dụng Python có thể mất thời gian vì chờ phản hồi API, chờ cơ sở dữ liệu, đọc tệp hoặc thực hiện phép tính. Các nguyên nhân này trông giống nhau từ phía người dùng: lệnh chạy lâu hoặc dịch vụ trả lời chậm. Tuy nhiên, chúng cần những cách xử lý khác nhau. Thêm nhiều thread cho phép tính Python thuần có thể không tăng tốc; đưa mọi lời gọi vào `async def` có thể khiến cả dịch vụ bị nghẽn; chia một công việc rất nhỏ sang process có thể còn chậm hơn chạy tuần tự.

Bài học này xây dựng cách chọn mô hình đồng thời cho công cụ dòng lệnh, tác vụ nền và dịch vụ web Python. Đích đến không phải là dùng mô hình “mạnh nhất”, mà là chọn cách đơn giản nhất đáp ứng thông lượng, độ trễ, giới hạn tài nguyên và khả năng vận hành của ứng dụng.

## 1. Phân biệt đồng thời, song song và chờ đợi

**Đồng thời (concurrency)** là tổ chức nhiều công việc cùng tiến triển trong một khoảng thời gian. **Song song (parallelism)** là thực sự thực hiện nhiều phần việc tại cùng một thời điểm trên các tài nguyên xử lý khác nhau.

Ví dụ, ba yêu cầu đều cần chờ phản hồi từ một dịch vụ bên ngoài:

```text
Tuần tự:
A: [gửi][------ chờ ------][xử lý]
B:                                  [gửi][------ chờ ------][xử lý]
C:                                                                    [gửi][chờ][xử lý]

Đồng thời:
A: [gửi][------ chờ ------][xử lý]
B:   [gửi][------ chờ ------][xử lý]
C:     [gửi][------ chờ ------][xử lý]
```

Các khoảng chờ có thể chồng lên nhau ngay cả khi chỉ có một luồng thực thi mã Python. Ngược lại, ba phép tính độc lập muốn dùng nhiều lõi CPU thường cần một cơ chế cho phép thực thi song song, chẳng hạn nhiều process.

Có ba mô hình cần phân biệt:

| Mô hình | Đơn vị công việc | Cách tiến triển chính | Không tự cung cấp |
|---|---|---|---|
| `asyncio` | Coroutine được lập lịch thành task | Event loop chuyển sang task khác khi task hiện tại nhường quyền, thường tại một thao tác `await` thực sự phải chờ | Song song hóa phép tính Python trên nhiều lõi |
| Thread | Luồng trong cùng process | Hệ điều hành lập lịch các luồng; nhiều thư viện nhả GIL khi chờ I/O | Cách ly bộ nhớ và tự bảo vệ dữ liệu dùng chung |
| Process | Tiến trình có không gian nhớ riêng | Hệ điều hành có thể chạy các tiến trình trên nhiều lõi CPU | Truyền dữ liệu miễn phí hoặc chia sẻ đối tượng Python một cách tự động |

Trong bản CPython thông thường có **GIL**, chỉ một thread trong cùng interpreter thực thi mã Python tại một thời điểm. Điều này không làm thread vô ích: các thao tác I/O thường nhả GIL khi chờ. Một số thư viện tính toán native cũng nhả GIL, vì vậy chúng có thể hưởng lợi từ thread. Không nên suy từ nhãn “CPU-bound” rằng mọi thư viện đều có hành vi giống mã Python thuần. Nếu dùng bản Python free-threaded hoặc một interpreter khác, cần đo lại và kiểm tra tính tương thích của các thư viện thay vì áp dụng máy móc giả định về GIL.

## 2. Xác định công việc đang chậm vì đâu

Trước khi chọn công cụ, hãy mô tả một đơn vị công việc bằng bốn câu hỏi:

1. **Thời gian nằm ở đâu?** Chờ socket, ổ đĩa, connection pool, khóa cơ sở dữ liệu hay thực sự tính toán trên CPU?
2. **Các công việc có độc lập không?** Chúng có thể chạy cùng lúc hay phải cập nhật cùng một trạng thái theo thứ tự?
3. **Thư viện đang dùng hỗ trợ giao diện nào?** Có API bất đồng bộ thật hay chỉ có hàm đồng bộ chặn luồng?
4. **Tài nguyên nào đặt trần?** Số kết nối, hạn mức API, số lõi, RAM, băng thông hay khả năng ghi của cơ sở dữ liệu?

### I/O-bound

Phần lớn thời gian dùng để chờ kết quả từ hệ thống khác, chẳng hạn gọi API, truy vấn cơ sở dữ liệu hoặc chờ dữ liệu trên socket. Khi các yêu cầu độc lập và hệ thống đích còn khả năng phục vụ, chồng các khoảng chờ có thể tăng thông lượng.

Không phải mọi việc liên quan đến tệp đều chỉ là I/O-bound. Đọc tệp rồi phân tích một cấu trúc phức tạp có thể gồm cả giai đoạn chờ đĩa và giai đoạn tính toán. Với ổ đĩa đã bão hòa, tăng số người đọc có thể chỉ tăng tranh chấp.

### CPU-bound

Phần lớn thời gian thực sự dùng để thực hiện phép tính: vòng lặp Python lớn, xử lý quy tắc phức tạp, biến đổi dữ liệu hoặc thuật toán tìm kiếm. Nếu mã chủ yếu là Python thuần trên CPython có GIL, process thường là ứng viên khi cần dùng nhiều lõi.

Trước khi chia process, xem lại thuật toán và cách biểu diễn dữ liệu. Một thuật toán tốt hơn thường có lợi hơn việc nhân đôi số worker của thuật toán kém hiệu quả.

### Công việc hỗn hợp hoặc bị khóa tài nguyên

Một báo cáo có thể tải dữ liệu từ API, tổng hợp trên CPU rồi ghi kết quả vào cơ sở dữ liệu. Không nhất thiết dùng cùng một mô hình cho cả ba giai đoạn.

Một tác vụ cũng có thể chậm vì phải đợi khóa. Thêm worker không loại bỏ quan hệ phụ thuộc hoặc khóa cơ sở dữ liệu; đôi khi còn làm hàng chờ dài hơn. Khi các công việc đều sửa cùng một bản ghi, hãy xem xét lại transaction, thứ tự xử lý và tính idempotent trước khi tăng mức đồng thời.

## 3. Bảng quyết định ban đầu

| Tình huống | Lựa chọn khởi đầu | Điều kiện cần kiểm tra |
|---|---|---|
| Một vài thao tác nhỏ, chạy nhanh, không có yêu cầu thông lượng cao | Tuần tự | Chi phí điều phối có thể lớn hơn phần thời gian tiết kiệm |
| Nhiều thao tác I/O độc lập, thư viện hỗ trợ `await` | `asyncio` | Mọi đường đi quan trọng trên event loop phải tránh chặn luồng |
| I/O chặn luồng với SDK hoặc driver chỉ có giao diện đồng bộ | Thread pool có giới hạn | Tính thread-safe của client, giới hạn kết nối, timeout của thư viện |
| Phép tính Python thuần, đủ lớn và tách được thành các phần độc lập | Process pool có giới hạn | Chi phí khởi động, tuần tự hóa dữ liệu, RAM và phần việc không song song được |
| Thư viện native xử lý nặng và có nhả GIL | Thử thread rồi đo so với process | Thư viện có thread nội bộ không; có gây quá nhiều thread không |
| Dịch vụ bất đồng bộ nhưng thỉnh thoảng phải gọi một hàm I/O đồng bộ | `asyncio.to_thread()` hoặc thread pool được quản lý | Giới hạn số lời gọi; hủy task không dừng được thread đã chạy |
| Công việc cần tiếp tục khi web worker khởi động lại | Hệ thống tác vụ nền bền vững | Đây là yêu cầu về lưu trữ công việc và phục hồi, không chỉ lựa chọn executor |

Bảng này là điểm xuất phát, không thay thế phép đo. Giữ phiên bản tuần tự làm mốc để so sánh độ đúng và chi phí của giải pháp mới.

```mermaid
flowchart TD
    A["Đo một đơn vị công việc"] --> B{"Chủ yếu chờ I/O độc lập?"}
    B -->|Có| C{"Thư viện có API async?"}
    C -->|Có| D["asyncio với giới hạn task và kết nối"]
    C -->|Không| E["Thread pool với client dùng đúng hợp đồng"]
    B -->|Không| F{"CPU Python thuần, chia được và đủ lớn?"}
    F -->|Có| G["Thử process pool và tính chi phí truyền dữ liệu"]
    F -->|Không| H["Xem thuật toán, khóa hoặc thư viện native"]
    D --> I["So với bản tuần tự: độ đúng, độ trễ, RAM"]
    E --> I
    G --> I
    H --> I
    I --> J{"Lợi ích đáp ứng yêu cầu?"}
    J -->|Có| K["Giữ thiết kế có giới hạn và vòng đời rõ"]
    J -->|Không| L["Giữ bản đơn giản hoặc điều chỉnh nút thắt"]
```

Sơ đồ giả định công việc có thể chồng lấp hoặc chia nhỏ; nếu mọi việc buộc phải giữ một khóa chung, cần xử lý quan hệ phụ thuộc trước. Với thư viện native nhả GIL, nhánh CPU cần thêm phép đo thread như trong bảng, không mặc định phải dùng process.

## 4. Khi nào chọn asyncio?

### Cách hoạt động và điều kiện để có lợi

`asyncio` phù hợp khi có nhiều công việc chờ I/O và có thư viện bất đồng bộ tương ứng. Trong một thread event loop, task đang chạy giữ quyền thực thi cho đến khi hoàn thành hoặc nhường quyền. Việc viết `async def` không tự biến thao tác đồng bộ bên trong thành bất đồng bộ.

Ví dụ sau **vẫn chặn event loop**:

```python
import time

async def wrong_wait():
    time.sleep(0.1)  # Chặn thread đang chạy event loop.
```

Vòng lặp tính toán dài bên trong coroutine cũng chặn event loop. Dùng `await asyncio.sleep(0)` có thể tạo điểm nhường quyền nhưng không biến phép tính đó thành xử lý song song, cũng không thay thế việc chọn mô hình phù hợp.

Ngay cả một biểu thức `await` cũng không bảo đảm có lần chuyển task: đối tượng được chờ có thể đã sẵn sàng và hoàn thành ngay. Cần suy nghĩ về thao tác thực sự chờ I/O, không chỉ đếm số từ khóa `await`.

### Ví dụ hữu hạn, không cần mạng

Đoạn mã dưới đây dành cho Python 3.11 trở lên vì dùng `TaskGroup` và `asyncio.timeout()`. Tám tác vụ chỉ mô phỏng việc chờ bằng `asyncio.sleep()`, không gọi API hoặc truy cập cơ sở dữ liệu.

```python
import asyncio

async def simulate_io(job_id: int, gate: asyncio.Semaphore) -> str:
    async with gate:
        await asyncio.sleep(0.05)
        return f"job-{job_id}:ok"

async def main() -> None:
    gate = asyncio.Semaphore(3)
    tasks: list[asyncio.Task[str]] = []

    async with asyncio.timeout(2.0):
        async with asyncio.TaskGroup() as group:
            for job_id in range(8):
                task = group.create_task(simulate_io(job_id, gate))
                tasks.append(task)

    # TaskGroup đã chờ các task hoàn thành thành công.
    # Thứ tự in là thứ tự lưu task, không phải thứ tự hoàn thành.
    print([task.result() for task in tasks])

if __name__ == "__main__":
    asyncio.run(main())
```

`Semaphore(3)` giới hạn tối đa ba tác vụ ở trong vùng mô phỏng I/O cùng lúc. Nó không tạo thêm thread và không tăng số lõi CPU được sử dụng. `TaskGroup` quản lý vòng đời các task con: nếu một task phát sinh lỗi không phải lỗi hủy, nhóm hủy các task còn lại, chờ chúng kết thúc và báo lỗi theo cơ chế exception group.

Trong chương trình thực, thao tác `asyncio.sleep()` cần được thay bằng lời gọi của client bất đồng bộ, ví dụ một thao tác HTTP hoặc truy vấn bằng driver async. Không thay nó bằng một hàm HTTP đồng bộ rồi cho rằng chương trình vẫn không chặn.

Giới hạn hai giây là deadline ở mức coroutine, không phải lời hứa dừng đúng tại thời điểm hai giây trong mọi tình huống. Event loop phải còn khả năng chạy và tác vụ phải hợp tác với việc hủy; một hàm đồng bộ đang chặn event loop có thể trì hoãn cả timeout.

### Ranh giới sử dụng

- Trong CLI sở hữu vòng đời chương trình, thường gọi `asyncio.run()` ở điểm vào ngoài cùng.
- Bên trong một framework hoặc môi trường đã có event loop đang chạy, dùng `await` theo cơ chế của môi trường đó; không gọi lồng `asyncio.run()` trong cùng thread.
- Một client async có pool kết nối nên được tái sử dụng và đóng đúng vòng đời, thay vì tạo lại cho từng thao tác nhỏ.
- Với số lượng công việc rất lớn, semaphore chưa đủ để giới hạn bộ nhớ nếu đã tạo sẵn hàng triệu task. Dùng hàng đợi có `maxsize` và một số worker coroutine cố định để tạo backpressure, tức làm nguồn gửi chậm lại khi bên xử lý không theo kịp.

## 5. Khi nào chọn thread?

### Giữ được thư viện đồng bộ đang dùng

Thread pool là lựa chọn thực dụng cho nhiều thao tác I/O đồng bộ độc lập, nhất là khi SDK hoặc driver không có API async. Mỗi thread có thể chờ một thao tác; trong lúc đó, thread khác tiếp tục làm việc.

Ví dụ hữu hạn sau mô phỏng SDK đồng bộ bằng `time.sleep()`. Ở đây thao tác chặn nằm trong worker thread, không nằm trên event loop.

```python
from concurrent.futures import ThreadPoolExecutor
import time

def blocking_lookup(item_id: int) -> str:
    time.sleep(0.05)
    return f"item-{item_id}:ready"

def main() -> None:
    item_ids = list(range(6))
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(blocking_lookup, item_ids))
    print(results)

if __name__ == "__main__":
    main()
```

Ví dụ chỉ có sáu đầu việc và tối đa ba worker. `pool.map()` trả kết quả theo thứ tự đầu vào. Nếu công việc đầu tiên chậm, việc lấy kết quả theo thứ tự đó có thể phải đợi dù công việc phía sau đã xong. Khi cần xử lý theo thứ tự hoàn thành, có thể dùng `submit()` cùng `as_completed()` rồi tự gắn kết quả với đầu vào tương ứng.

Thoát khỏi khối `with` sẽ đợi pool kết thúc. Nếu một worker mắc kẹt trong lời gọi I/O không có timeout, vòng đời ứng dụng cũng có thể bị kéo dài. Giới hạn thời gian chờ cần được cấu hình ngay ở SDK hoặc driver, không chỉ ở lớp chờ future bên ngoài.

### Rủi ro dữ liệu dùng chung

Thread cùng nhìn thấy bộ nhớ của process. Điều này tiết kiệm chi phí truyền dữ liệu nhưng làm phát sinh tranh chấp trạng thái:

- Không mặc định một client, session hoặc connection có thể dùng đồng thời từ nhiều thread. Kiểm tra hợp đồng của thư viện; dùng tài nguyên riêng theo worker hoặc cơ chế pool phù hợp nếu cần.
- GIL không bảo đảm một chuỗi thao tác “đọc, kiểm tra, cập nhật” là nguyên tử. Tính đúng của chương trình không nên dựa vào việc một thao tác hiện tại có vẻ tình cờ an toàn.
- Ưu tiên worker nhận đầu vào và trả kết quả, còn thread điều phối tổng hợp kết quả. Nếu phải sửa trạng thái chung, dùng khóa hoặc hàng đợi phù hợp và giữ vùng khóa ngắn.
- Tránh để mọi worker đều chờ kết quả của các công việc mới gửi vào chính pool đã hết worker; cấu trúc phụ thuộc như vậy có thể gây deadlock.

Thread không phải ranh giới cách ly lỗi mạnh như process. Một lỗi ở extension native có thể ảnh hưởng toàn bộ process, và các worker vẫn có thể cùng tranh CPU, RAM hoặc connection pool.

## 6. Khi nào chọn process?

### Song song hóa phần tính toán đủ lớn

Process pool phù hợp với các công việc CPU-bound độc lập mà mã Python thuần không hưởng lợi từ thread trên CPython có GIL. Mỗi process có interpreter và không gian nhớ riêng; các phần việc có thể chạy trên nhiều lõi.

Đổi lại, ứng dụng phải trả chi phí:

- Khởi động worker và nạp module.
- Tuần tự hóa, truyền rồi khôi phục đầu vào và kết quả giữa các process.
- Bộ nhớ riêng và tài nguyên riêng của từng worker.
- Điều phối lỗi, đóng worker và gộp kết quả.

Nếu mỗi việc chỉ mất một khoảng thời gian rất ngắn, các chi phí này có thể lấn át lợi ích. Gom nhiều phần nhỏ thành một lô vừa phải thường hợp lý hơn gửi từng phép tính đơn lẻ qua ranh giới process.

### Ví dụ tính toán Python thuần

Ví dụ sau đếm số nguyên tố không lớn hơn từng giới hạn. Đầu vào cố định, nhỏ, không đọc tệp và không dùng mạng. Nó minh họa cấu trúc an toàn khi khởi động process bằng `spawn`, không khẳng định process sẽ nhanh hơn với kích thước mẫu này.

Lưu thành một tệp Python có thể import, chẳng hạn `prime_demo.py`. Hàm worker phải ở cấp module và điểm tạo pool nằm sau điều kiện `__main__`.

```python
from concurrent.futures import ProcessPoolExecutor
from math import isqrt
import multiprocessing as mp
from time import perf_counter

def count_primes(limit: int) -> int:
    count = 0
    for candidate in range(2, limit + 1):
        for divisor in range(2, isqrt(candidate) + 1):
            if candidate % divisor == 0:
                break
        else:
            count += 1
    return count

def main() -> None:
    limits = [25_000, 26_000, 27_000, 28_000]

    start = perf_counter()
    sequential = [count_primes(limit) for limit in limits]
    sequential_seconds = perf_counter() - start

    context = mp.get_context("spawn")
    start = perf_counter()
    with ProcessPoolExecutor(
        max_workers=2,
        mp_context=context,
    ) as pool:
        parallel = list(pool.map(count_primes, limits, chunksize=1))
    process_seconds = perf_counter() - start

    assert parallel == sequential
    print("Kết quả:", parallel)
    print(f"Tuần tự: {sequential_seconds:.4f}s")
    print(f"Process, gồm vòng đời pool: {process_seconds:.4f}s")

if __name__ == "__main__":
    main()
```

Chọn `spawn` tường minh giúp ví dụ không dựa vào cơ chế khởi động mặc định của hệ điều hành. Khi worker import module, điều kiện `if __name__ == "__main__":` ngăn việc tạo pool đệ quy. Không nên chuyển nguyên ví dụ sang môi trường tương tác rồi mặc định mọi hàm đều import được như trong tệp `.py`.

`count_primes` cùng các đối số và kết quả phải truyền được theo cơ chế tuần tự hóa của process pool, thông thường là pickle. Hàm cục bộ, lambda, khóa hoặc connection đang mở không phải đầu vào tùy ý có thể gửi sang worker. Không gửi connection cơ sở dữ liệu hoặc client đang sống từ process cha rồi trông đợi chúng hoạt động đúng ở process con; tạo và đóng tài nguyên trong đúng process sở hữu chúng theo hướng dẫn của thư viện.

`chunksize=1` giữ cách chia bốn công việc dễ quan sát. Với rất nhiều công việc nhỏ, tăng kích thước lô có thể giảm chi phí điều phối, nhưng lô quá lớn làm mất cân bằng tải nếu thời gian mỗi việc khác nhau.

### Dữ liệu lớn và số worker

Truyền một cấu trúc dữ liệu lớn cho từng job có thể khiến thời gian sao chép và lượng RAM tăng mạnh. Cân nhắc chia dữ liệu theo phần, nạp một lần trong worker hoặc thiết kế lưu trữ phù hợp. Bộ nhớ chia sẻ có thể hữu ích trong một số bài toán nhưng đưa thêm trách nhiệm đồng bộ và quản lý vòng đời; không phải bước đầu mặc định.

Không đặt số process chỉ dựa trên số lõi của máy chủ vật lý. Cần xét giới hạn CPU của container, RAM mỗi worker và tổng số worker của toàn dịch vụ. Nếu mỗi web worker lại tạo một pool riêng, số process có thể nhân lên nhanh chóng. Thư viện native còn có thể tạo thread nội bộ, gây quá nhiều đơn vị xử lý cùng tranh số lõi có hạn.

## 7. Kết hợp mô hình mà không làm mất tính kiểm soát

Một dịch vụ có thể nhận yêu cầu bằng ASGI, dùng client async để gọi API và cần gọi một SDK đồng bộ. Trong trường hợp đó, giữ phần chờ bất đồng bộ trên event loop và chuyển riêng lời gọi chặn sang thread là một ranh giới hợp lý.

```python
import asyncio
import time

def legacy_lookup(item_id: int) -> str:
    time.sleep(0.05)
    return f"legacy-{item_id}:ok"

async def lookup_with_limit(
    item_id: int,
    gate: asyncio.Semaphore,
) -> str:
    async with gate:
        return await asyncio.to_thread(legacy_lookup, item_id)

async def main() -> None:
    gate = asyncio.Semaphore(2)
    tasks: list[asyncio.Task[str]] = []
    async with asyncio.TaskGroup() as group:
        for item_id in range(4):
            tasks.append(group.create_task(lookup_with_limit(item_id, gate)))
    print([task.result() for task in tasks])

if __name__ == "__main__":
    asyncio.run(main())
```

Ví dụ có bốn lời gọi, và khi không có hủy tác vụ thì gate chỉ cho tối đa hai lời gọi đang chờ `to_thread()` ở cùng thời điểm. `to_thread()` là cầu nối cho mã chặn, không phải cách biến phép tính Python thuần thành xử lý đa lõi.

Một giới hạn quan trọng: hủy coroutine đang chờ `to_thread()` **không cưỡng bức dừng thread đã bắt đầu chạy**. Coroutine có thể thoát khỏi semaphore trong khi hàm đồng bộ vẫn tiếp tục. Vì vậy, khi có timeout, hủy và thử lại, chỉ dùng semaphore ở lớp coroutine chưa đủ để khẳng định số thao tác đồng bộ thực sự đang chạy luôn dưới cùng một giới hạn. Cần timeout ở SDK, cơ chế hủy hợp tác nếu có, và thiết kế pool/hàng đợi phù hợp. Một thread pool riêng có `max_workers` cố định đặt trần số worker chạy đồng thời, nhưng vẫn cần giới hạn lượng việc chờ gửi vào nó.

Với tính toán CPU nặng trong dịch vụ async, có thể dùng `loop.run_in_executor()` với process pool được ứng dụng quản lý. Pool nên có vòng đời rõ ràng theo ứng dụng, không tạo mới cho từng request. Nếu việc phải tồn tại qua lúc triển khai lại, cần đưa nó sang hệ thống tác vụ nền có lưu trạng thái bền vững thay vì chỉ giữ future trong RAM.

Tương tự, `async def` trong ứng dụng web không tự thay đổi khả năng xử lý đồng thời của máy chủ WSGI hay biến mọi driver thành async. Mô hình của máy chủ, loại worker và cách framework xử lý hàm đồng bộ đều là một phần của thiết kế. Đánh giá toàn đường đi của request, không chỉ chữ ký một hàm.

## 8. Những giới hạn phải thiết kế cùng với mô hình đồng thời

### Giới hạn tài nguyên và backpressure

Số tác vụ hợp lý không nhất thiết bằng số đầu vào:

- Với API, xét số kết nối, độ trễ, hạn mức yêu cầu và khả năng chịu tải của bên nhận.
- Với cơ sở dữ liệu, xét connection pool, transaction và tải truy vấn. Hàng trăm task chờ một pool nhỏ không tạo thêm năng lực cho cơ sở dữ liệu.
- Với CPU, xét tổng số lõi được cấp và tài nguyên của các tiến trình khác.
- Với dữ liệu lớn, xét lượng RAM của đầu vào đang chờ, các bản sao và kết quả chưa được tiêu thụ.

Semaphore giới hạn số công việc hoạt động trong một vùng; hàng đợi hữu hạn giới hạn số công việc tồn đọng. Hai giới hạn này giải quyết hai vấn đề khác nhau và thường phải dùng cùng nhau.

Giới hạn đồng thời cũng không đồng nghĩa giới hạn tốc độ. Ba yêu cầu được phép chạy cùng lúc vẫn có thể tạo ra rất nhiều yêu cầu mỗi giây nếu từng yêu cầu hoàn thành rất nhanh. Nếu dịch vụ ngoài có quota theo thời gian, cần cơ chế điều tiết tốc độ riêng.

### Deadline, timeout và hủy

Có ít nhất hai tầng thời gian chờ cần phân biệt:

1. **Timeout của thao tác:** timeout kết nối, đọc dữ liệu, truy vấn hoặc chờ khóa ngay tại client/driver.
2. **Deadline của công việc:** tổng ngân sách thời gian, có thể gồm chờ hàng đợi, nhiều thao tác và thử lại.

`future.result(timeout=1.0)` giới hạn thời gian bên gọi chờ kết quả, không dừng công việc đã chạy. `Future.cancel()` thường chỉ hủy được việc chưa bắt đầu. Task asyncio được hủy theo cơ chế hợp tác; dùng `try/finally` hoặc context manager để giải phóng tài nguyên, không nuốt `CancelledError` rồi coi như đã thành công.

Process riêng có thể bị hệ thống quản lý chấm dứt trong các thiết kế phù hợp, nhưng không nên xem việc giết worker là cơ chế timeout vô hại. Nó có thể để lại thao tác ghi dở hoặc trạng thái ngoài process chưa rõ ràng. Với cả ba mô hình, dừng chờ kết quả không đồng nghĩa hoàn tác tác dụng phụ đã xảy ra.

### Lỗi một phần và thứ tự kết quả

Trước khi chạy đồng thời, xác định chính sách lỗi:

- Một phần thất bại thì cả nhóm phải dừng, hay vẫn giữ các kết quả thành công?
- Đầu ra cần theo thứ tự đầu vào hay theo thứ tự hoàn thành?
- Lỗi nào được phép thử lại? Một lần thử lại có tạo bản ghi hoặc giao dịch trùng không?
- Kết quả và ngoại lệ của mọi task/future đã được thu nhận chưa?

`TaskGroup` thích hợp cho nhóm tác vụ có vòng đời chung và chính sách dừng các tác vụ còn lại khi một tác vụ lỗi. Nếu cần thu thập lỗi độc lập cho từng mục, phải thiết kế cách ghi nhận lỗi riêng thay vì vô tình che lỗi của toàn nhóm. Với thread/process, nhớ đọc kết quả hoặc ngoại lệ của future; việc gửi công việc thành công không có nghĩa công việc đã thành công.

## 9. Đo lường để xác nhận lựa chọn

### Quy trình so sánh

1. Tạo bản tuần tự đúng và đo được. Dùng cùng bộ dữ liệu cho các phiên bản.
2. Tách thời gian chờ khỏi thời gian tính toán bằng quan sát, log thời gian và profiler phù hợp. CPU sử dụng thấp không tự chứng minh mọi nút thắt đều là mạng; có thể đang chờ khóa hoặc hàng đợi.
3. Chỉ đổi một yếu tố mỗi lần: mô hình, số worker hoặc kích thước lô.
4. Với CLI, đo tổng thời gian từ lúc bắt đầu đến lúc mọi worker đã đóng. Nếu ứng dụng thực sự tái sử dụng pool, đo thêm chi phí ổn định sau khi pool sẵn sàng và báo riêng hai kết quả.
5. Với dịch vụ, đo thông lượng và các mức độ trễ cao như p95/p99 dưới tải đại diện, cùng CPU, RAM, độ sâu hàng đợi, thời gian chờ kết nối và tỷ lệ lỗi.
6. So sánh độ đúng của kết quả, không chỉ tốc độ. Kiểm tra số lượng đầu ra, ánh xạ đầu vào, lỗi một phần và tác dụng phụ.
7. Lặp lại phép đo có kiểm soát. Cache, khởi động worker, giới hạn tài nguyên và tải của hệ thống đích đều có thể làm lần đo đầu khác các lần sau.

`time.perf_counter()` phù hợp để đo khoảng thời gian thực trôi qua của một đoạn công việc. Một phép đo đơn lẻ với `sleep()` chỉ minh họa khả năng chồng thời gian chờ; nó không thay thế benchmark với driver, dữ liệu và giới hạn của ứng dụng thật.

### Vì sao tăng worker không tăng tốc tuyến tính?

Giả sử 80% thời gian tuần tự có thể chia đều cho hai worker và 20% bắt buộc tuần tự. Nếu bỏ qua mọi chi phí điều phối, hệ số tăng tốc lý tưởng là:

```text
1 / (0,20 + 0,80 / 2) ≈ 1,67 lần
```

Đây là giới hạn theo giả định của mô hình, không phải kết quả đo cho một ứng dụng cụ thể. Chi phí truyền dữ liệu, tranh tài nguyên và mất cân bằng công việc sẽ làm kết quả thực tế khác đi. Cách hữu ích nhất để tăng tốc có thể là giảm phần tuần tự hoặc giảm lượng dữ liệu truyền, không phải tiếp tục tăng worker.

## 10. Áp dụng vào các tình huống ứng dụng Python

### CLI tổng hợp dữ liệu từ nhiều nguồn

Nếu thư viện HTTP đã hỗ trợ async và cần chờ nhiều nguồn độc lập, chọn `asyncio` với giới hạn đồng thời. Nếu công cụ đang dùng SDK đồng bộ ổn định và chỉ có một tập công việc vừa phải, thread pool có giới hạn có thể đơn giản hơn việc viết lại toàn bộ luồng xử lý.

Đầu ra báo cáo cần theo thứ tự nào phải được quyết định riêng; thứ tự hoàn thành yêu cầu không nhất thiết là thứ tự dòng trong báo cáo.

### Dịch vụ web tạo báo cáo tính toán nặng

Không chạy vòng tính toán dài trực tiếp trên event loop. Với báo cáo ngắn và ngân sách tài nguyên rõ ràng, có thể chuyển phần CPU sang process pool được quản lý. Với báo cáo dài, cần theo dõi tiến độ, thử lại hoặc sống qua lần triển khai mới, nên tách thành tác vụ nền bền vững và trả về mã công việc.

Pool nội bộ không tự cung cấp lưu trữ bền vững, phân phối công việc giữa nhiều máy hay bảo đảm hoàn thành sau khi web worker dừng.

### Pipeline tải, biến đổi và lưu dữ liệu

Có thể tách thành các tầng:

```mermaid
flowchart LR
    S["Nguồn hữu hạn"] --> Q1["Hàng đợi có giới hạn"]
    Q1 --> IO["Tải I/O bằng async hoặc thread"]
    IO --> Q2["Hàng đợi có giới hạn"]
    Q2 --> CPU["Biến đổi CPU bằng process nếu đo thấy có lợi"]
    CPU --> DB["Ghi với giới hạn kết nối và transaction rõ ràng"]
```

Tầng chậm nhất đặt trần thông lượng toàn pipeline. Mỗi ranh giới thêm hàng đợi, lỗi và trách nhiệm đóng tài nguyên, vì vậy chỉ tách khi có lợi ích cụ thể. Một vòng lặp tuần tự vẫn là lựa chọn đúng nếu nó đã đáp ứng yêu cầu và dễ vận hành hơn.

## 11. Sản phẩm mẫu: CLI tra cứu bằng SDK đồng bộ

### Kịch bản và sản phẩm đầu ra

Một CLI cần tra tên của đúng bốn mã `[101, 102, 103, 104]` qua SDK chỉ có API đồng bộ. Mỗi lần tra là I/O độc lập; mã `103` không tồn tại. Báo cáo phải giữ thứ tự đầu vào và ghi nhận riêng mã thiếu, không bỏ mất cả lô. Vì chưa có nhu cầu viết lại SDK, chọn thread pool hai worker thay vì đưa hàm chặn vào event loop.

Tệp `lookup_report.py` dưới đây dùng thư viện chuẩn, tương thích Python 3.11 trở lên. `time.sleep(0.02)` và bảng dữ liệu cố định thay cho SDK, nên ví dụ hữu hạn, không dùng mạng, cơ sở dữ liệu hay ghi tệp. Đây là mã mẫu để đọc và đối chiếu thiết kế, không phải số liệu benchmark.

```python
from concurrent.futures import ThreadPoolExecutor
import json
import time

NAMES = {101: "An", 102: "Bình", 104: "Dung"}

def blocking_lookup(item_id: int) -> str:
    time.sleep(0.02)
    return NAMES[item_id]

def read_one(item_id: int) -> dict[str, object]:
    try:
        name = blocking_lookup(item_id)
    except KeyError:
        return {"id": item_id, "status": "missing", "name": None}
    return {"id": item_id, "status": "ok", "name": name}

def collect(item_ids: list[int]) -> list[dict[str, object]]:
    if not item_ids:
        return []
    with ThreadPoolExecutor(max_workers=2) as pool:
        return list(pool.map(read_one, item_ids))

def main() -> None:
    item_ids = [101, 102, 103, 104]
    expected = [read_one(item_id) for item_id in item_ids]
    report = collect(item_ids)
    assert report == expected
    assert collect([]) == []
    print(json.dumps(report, ensure_ascii=False))

if __name__ == "__main__":
    main()
```

Nội dung JSON đầu ra mong đợi, không phụ thuộc thứ tự hoàn thành của các worker:

```json
[
  {"id": 101, "status": "ok", "name": "An"},
  {"id": 102, "status": "ok", "name": "Bình"},
  {"id": 103, "status": "missing", "name": null},
  {"id": 104, "status": "ok", "name": "Dung"}
]
```

### Phân tích thiết kế và ngoại lệ

1. **Chọn thread theo hợp đồng thư viện:** Công việc chờ I/O nhưng SDK đồng bộ, nên thread giúp chồng thời gian chờ mà không cần giao diện async giả. Bảng `NAMES` chỉ được đọc; với SDK thật, phải kiểm tra thread-safety và dùng client riêng theo worker nếu cần.
2. **Giới hạn và vòng đời tường minh:** Hai worker là trần chạy đồng thời của ví dụ; `with` đóng pool trước khi CLI kết thúc. Tập đầu vào chỉ có bốn phần tử, không suy rằng `pool.map()` tự tạo backpressure cho nguồn vô hạn.
3. **Độ đúng tách khỏi tốc độ:** Worker trả bản ghi mới, thread điều phối thu kết quả theo thứ tự đầu vào. So sánh với bản tuần tự phát hiện sai ánh xạ hoặc thiếu bản ghi; không khẳng định hai thread nhanh hơn khi chưa đo tổng thời gian.
4. **Lỗi dữ liệu không phải lỗi hệ thống:** `KeyError` tại phép tra bảng mô phỏng được đổi thành `missing`; lỗi bất ngờ không bị nuốt mà truyền về bên gọi khi lấy kết quả. Với SDK thật, chỉ bắt loại lỗi “không tìm thấy” được tài liệu hóa, không dùng `except Exception` để biến mọi lỗi thành thiếu dữ liệu.

Nhánh biên `collect([])` trả danh sách rỗng mà không tạo pool. Nhánh mã thiếu vẫn giữ đủ bốn bản ghi. Nếu SDK thật treo, timeout ở `Future` không thay thế timeout kết nối/đọc ngay tại SDK; việc thoát `with` vẫn có thể phải đợi worker, nên không được quảng bá ví dụ này như cơ chế cưỡng bức dừng lời gọi chặn.

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Dùng `time.sleep()` hoặc SDK đồng bộ ngay trong `async def`; các request khác cùng đứng lại | Coroutine vẫn chạy trên thread event loop; hàm chặn ngăn task khác và timeout được xử lý | Dùng client async thực sự hoặc chuyển riêng I/O chặn sang thread pool có giới hạn; đặt timeout tại SDK |
| Thêm nhiều thread cho vòng lặp Python thuần nhưng CPU không tăng hiệu quả | Trên CPython có GIL, thread không tự chạy mã Python song song trên nhiều lõi; còn thêm chi phí điều phối | Tối ưu thuật toán, thử process với dữ liệu truyền được và so với bản tuần tự; đo riêng thư viện native nếu có |
| Tạo hàng loạt task rồi chỉ đặt semaphore bên trong; RAM vẫn tăng | Semaphore giới hạn vùng đang hoạt động, không giới hạn số task và dữ liệu đã cấp phát | Dùng hàng đợi có `maxsize`, số worker cố định và để producer chờ khi hàng đợi đầy |
| Gọi `future.result(timeout=1.0)` rồi thử lại ngay vì nghĩ việc cũ đã dừng | Timeout chỉ dừng chờ; thread cũ có thể tiếp tục ghi, gây tác dụng phụ trùng | Dùng timeout của thao tác, mã công việc/idempotency khi ghi và xác minh trạng thái lần cũ trước khi thử lại |
| Gửi lambda, connection đang mở hoặc tạo pool ở cấp module cho process | Worker cần import mã và tuần tự hóa dữ liệu; có thể lỗi truyền đối tượng hoặc tạo process đệ quy với `spawn` | Đặt hàm worker ở cấp module, chỉ truyền dữ liệu phù hợp, tạo tài nguyên trong process sở hữu và bảo vệ điểm vào bằng `__main__` |
| Dùng chung client hoặc cập nhật bộ đếm qua nhiều thread mà không kiểm tra | GIL không bảo vệ hợp đồng của client hay chuỗi đọc–sửa–ghi; kết quả có thể sai dù không có ngoại lệ | Dùng tài nguyên theo worker, cho worker trả kết quả để bên điều phối tổng hợp; nếu cần trạng thái chung, dùng khóa cho toàn thao tác liên quan |

## Bài thực hành

Các bài độc lập, chỉ dùng dữ kiện giả định và phân tích tĩnh; không cần gọi dịch vụ thật hoặc chạy tải.

1. **Chọn mô hình khởi đầu:** Có ba CLI trên CPython 3.11 có GIL: A cần 30 lần đọc API độc lập bằng client async; B có 12 lần tra bằng SDK đồng bộ, client không thread-safe; C có bốn lô tính Python thuần độc lập, mỗi lô đủ lớn để xem xét nhiều lõi. Đầu ra: bảng ba dòng ghi mô hình, một giới hạn cần đặt và cách sở hữu client/dữ liệu. Chưa có số đo để hứa tăng tốc.
2. **Giữ thứ tự khi có lỗi dữ liệu:** Một bộ tra cứu đồng bộ có đầu vào `[7, 8, 9]`; mã 7 trả `A`, mã 8 báo lỗi không tìm thấy đã được `read_one` đổi thành `missing`, mã 9 trả `C`. Thứ tự hoàn thành thực tế là 9, 8, 7; kết quả được thu bằng `pool.map()`. Đầu ra: danh sách cặp `(mã, trạng thái)` theo thứ tự báo cáo, kết quả với đầu vào rỗng và chính sách cho lỗi kết nối ngoài dự kiến.
3. **Sửa đường đi của request async:** Một handler ASGI đang gọi trực tiếp SDK đồng bộ để đọc dữ liệu rồi tổng hợp bằng vòng lặp Python thuần nặng. Ngân sách toàn request là hai giây; SDK có tùy chọn timeout đọc/kết nối. Đầu ra: sơ đồ hoặc mô tả phân tầng cho hai phần việc, nơi đặt hai tầng timeout và giải thích điều gì vẫn có thể chạy khi request bị hủy. Không yêu cầu thiết kế tác vụ bền vững ở bài này.
4. **Lập phương án có ngân sách tài nguyên:** Một CLI có 12 lô CPU độc lập, đầu vào nhỏ truyền được bằng pickle. Container được cấp hai lõi và 512 MiB RAM; process cha dùng 200 MiB, mỗi process con cần thêm 120 MiB, đã gồm dữ liệu lô theo giả định bài tập. Đầu ra: số worker tối đa đáp ứng đồng thời hai giới hạn, phép tính RAM, kế hoạch so sánh với bản tuần tự và hai tình huống khiến bạn giữ bản tuần tự. Không tự đặt thời gian chạy hoặc hệ số tăng tốc chưa đo.

<details>
<summary>Đáp án gợi ý cho 4 bài thực hành</summary>

1. **A:** `asyncio`, đặt giới hạn kết nối/task và tái sử dụng client async trong đúng vòng đời event loop. **B:** Thread pool hữu hạn, không chia sẻ client không thread-safe; mỗi worker sở hữu và đóng client của mình theo SDK. **C:** Thử process pool giới hạn bởi CPU/RAM, worker cấp module nhận dữ liệu truyền được. A và B chồng thời gian chờ, C tìm khả năng song song; cả ba cần đối chiếu độ đúng và đo trước khi kết luận.
2. Báo cáo là `[(7, "ok"), (8, "missing"), (9, "ok")]` vì `map()` giữ thứ tự đầu vào, không phải thứ tự hoàn thành. Đầu vào rỗng cho `[]`; có thể trả ngay mà không tạo pool. Lỗi kết nối ngoài dự kiến phải truyền lên hoặc được ghi rõ thành loại lỗi riêng, không giả thành `missing`, vì không có bằng chứng dữ liệu không tồn tại.
3. Event loop điều phối → thread pool giới hạn cho SDK → process pool được quản lý cho phần CPU → trả kết quả. Đặt timeout kết nối/đọc tại SDK và deadline tổng hai giây ở coroutine, tính cả thời gian chờ hàng đợi. Hủy request không cưỡng bức dừng thread hay job process đã chạy; cần thu nhận kết quả/lỗi và đóng tài nguyên đúng vòng đời. Không tạo pool cho từng request; chỉ giữ thiết kế này nếu phép đo chứng minh chi phí chuyển process có lợi.
4. Chọn tối đa hai process con: RAM `200 + 2 × 120 = 440 MiB`, thấp hơn 512 MiB và không vượt hai lõi; ba process cần `560 MiB`, vượt RAM. Đây là phép tính theo giả định, còn triển khai thật cần dự phòng và đo đỉnh RAM. Giữ dữ liệu cố định, so kết quả theo lô, đo tổng thời gian gồm khởi động/truyền dữ liệu/đóng pool, lặp phép đo có kiểm soát. Giữ tuần tự nếu các lô quá nhỏ khiến chi phí pool lấn át hoặc bản tuần tự đã đạt yêu cầu trong khi process làm vận hành phức tạp hơn mà không có lợi ích cần thiết.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao thêm `async def` trước một hàm không bảo đảm event loop không bị chặn?
2. GIL có khiến thread luôn vô ích với I/O và thư viện tính toán native không? Vì sao?
3. Semaphore, hàng đợi hữu hạn và giới hạn yêu cầu mỗi giây kiểm soát ba đại lượng nào khác nhau?
4. Sau khi bên gọi hết thời gian chờ một future, có thể kết luận tác dụng phụ đã dừng hoặc được hoàn tác không?
5. Vì sao một process pool dùng nhiều lõi vẫn có thể chậm hơn vòng lặp tuần tự?

<details>
<summary>Đáp án gợi ý cho 5 câu hỏi tự kiểm tra</summary>

1. Từ khóa chỉ tạo hàm coroutine. Khi được chạy, hàm đồng bộ chặn hoặc vòng lặp CPU bên trong vẫn giữ thread event loop cho tới khi nhường quyền hay kết thúc; ngay cả `await` cũng có thể hoàn thành tức thì mà không chuyển task.
2. Không. I/O thường nhả GIL khi chờ và một số thư viện native nhả GIL khi tính; thread có thể hữu ích trong các trường hợp đó. Cần kiểm tra hợp đồng và đo thư viện cụ thể, không áp kết luận về Python thuần cho mọi mã.
3. Semaphore giới hạn số công việc trong vùng hoạt động; hàng đợi hữu hạn giới hạn số đầu việc đang tồn đọng trong hàng đợi; rate limiter giới hạn số lần bắt đầu/yêu cầu theo thời gian. Các giới hạn không thay thế nhau vì tốc độ hoàn thành và lượng dữ liệu chờ có thể thay đổi độc lập.
4. Không. Future timeout chỉ giới hạn thời gian chờ của bên gọi, còn công việc đã chạy có thể tiếp tục và đã ghi dữ liệu; hủy cũng không tự hoàn tác ghi. Phải thiết kế timeout ở thao tác và chính sách kiểm tra/thử lại an toàn.
5. Khởi động, import, tuần tự hóa, truyền dữ liệu và gộp kết quả đều tốn chi phí; phần tuần tự và mất cân bằng tải giới hạn lợi ích. Với lô nhỏ hoặc dữ liệu truyền lớn, chi phí này có thể vượt thời gian tính tiết kiệm được.

</details>

## Checklist trước khi xuất bản

- [ ] Có bằng chứng thời gian nằm ở I/O, CPU hoặc khóa; không chọn mô hình chỉ từ cảm giác “chậm”.
- [ ] Đã kiểm tra API async, việc nhả GIL và hợp đồng thread-safety của thư viện liên quan.
- [ ] Đã ghi rõ dữ liệu vào/ra của worker, nơi có trạng thái chung và chi phí sao chép dữ liệu lớn.
- [ ] Có giới hạn công việc đang chạy, lượng việc đang chờ và timeout tại thao tác lẫn deadline toàn công việc.
- [ ] Đã phân tích lỗi một phần, đầu vào rỗng và hủy request, nêu rõ công việc nào còn có thể tiếp tục.
- [ ] Mỗi client, connection, executor và pool có chủ sở hữu cùng đường đóng tài nguyên xác định.
- [ ] Đã tính tổng worker theo số web worker và bản sao dịch vụ, không vượt ngân sách CPU/RAM/kết nối.
- [ ] Đã xác định công việc có cần sống qua khởi động lại không; nếu có, không chỉ giữ future trong RAM.
- [ ] Có tiêu chí đối chiếu đầu ra với bản tuần tự và kế hoạch đo trên tải đại diện, gồm toàn bộ vòng đời pool.

## Ghi nhớ

**Nguyên tắc kết luận:** chọn `asyncio` để tổ chức nhiều thao tác chờ có API bất đồng bộ; chọn thread để tích hợp I/O chặn luồng hoặc thư viện native phù hợp; chọn process cho phần CPU có khả năng chia nhỏ và đủ lớn để bù chi phí truyền dữ liệu. Luôn bắt đầu bằng tính đúng, giữ số việc hữu hạn, đo toàn bộ vòng đời và chỉ thêm độ phức tạp khi có lợi ích đã xác nhận.

## Tài liệu tham khảo

- [Python — asyncio: Coroutines and Tasks](https://docs.python.org/3/library/asyncio-task.html): Tra vòng đời task, `TaskGroup`, timeout, hủy hợp tác và `asyncio.to_thread()`; kiểm tra ghi chú phiên bản khi áp dụng cho Python 3.11.
- [Python — concurrent.futures](https://docs.python.org/3/library/concurrent.futures.html): Tra `ThreadPoolExecutor`, `ProcessPoolExecutor`, thứ tự của `map()`, timeout và giới hạn của việc hủy future; phân biệt các tham số mới với API có trong phiên bản triển khai.
- [Python — multiprocessing](https://docs.python.org/3/library/multiprocessing.html): Tra phương thức khởi động process, yêu cầu import điểm vào, truyền đối tượng và các lưu ý về tài nguyên dùng chung.
- [Python — threading](https://docs.python.org/3/library/threading.html): Tra GIL trên CPython, trường hợp I/O và công cụ đồng bộ khi nhiều thread dùng chung trạng thái.
