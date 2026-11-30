# Bất đồng bộ, vòng lặp sự kiện và áp lực ngược (backpressure)

Một máy chủ có thể phải nhận hàng nghìn kết nối nhưng phần lớn thời gian của từng kết nối lại dành để **chờ mạng, ổ lưu trữ hoặc cơ sở dữ liệu**. Nếu mỗi yêu cầu đều chặn một luồng chỉ để đợi kết quả, hệ thống có thể tiêu tốn nhiều bộ nhớ và chi phí chuyển ngữ cảnh. Một giải pháp là **lập trình bất đồng bộ (asynchronous programming)**: khi một công việc chưa thể tiếp tục vì đang chờ, nó có thể **nhường quyền thực thi**, để hệ thống xử lý công việc khác.

Bất đồng bộ không tự tạo thêm lõi CPU và cũng không biến mọi phép toán thành nhanh hơn. Khi lượng việc mới đến nhanh hơn năng lực xử lý, dù dùng coroutine, thread hay worker, một **hàng đợi không giới hạn** vẫn có thể tăng mãi, làm hết RAM và khiến độ trễ tăng. Vì vậy, thiết kế bất đồng bộ đúng cần đi cùng **áp lực ngược (backpressure)**: điều tiết tốc độ nguồn gửi hoặc giới hạn lượng việc đang tồn tại, thay vì tiếp nhận vô điều kiện.

Bài thuộc chương **Đồng thời và song song** của **COMPUTER_SCIENCE_FUNDAMENTALS**. Nội dung nối tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ Python tập trung vào **asyncio**, song các nguyên tắc cũng áp dụng cho server, pipeline, luồng dữ liệu, message broker và hệ thống phân tán khi điều chỉnh theo hợp đồng của từng nền tảng.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **synchronous, asynchronous, concurrency, parallelism** và **non-blocking I/O**.
2. Giải thích cấu trúc **event loop**, các tác vụ sẵn sàng, tác vụ đang chờ và những nguồn sự kiện có thể đánh thức chúng.
3. Hiểu vai trò của **coroutine**, **Task**, **Future**, **await**, **create_task**, **gather** và **TaskGroup** trong Python.
4. Giải thích vì sao **await không mặc nhiên làm chạy song song bằng nhiều lõi**.
5. Nhận diện tác hại của **blocking call trong event loop**, CPU-bound workload và các đường gọi đồng bộ.
6. Sử dụng **timeout**, **cancellation**, **Semaphore** và **bounded Queue** đúng ngữ nghĩa.
7. Giải thích **backpressure** bằng tốc độ đến, tốc độ xử lý, kích thước hàng đợi, latency và bộ nhớ.
8. Thiết kế pipeline **producer–consumer** có giới hạn in-flight work và chính sách dừng rõ ràng.
9. Phân biệt **buffering, batching, throttling, rate limiting, load shedding** và backpressure.
10. Hiểu cơ chế **drain** trên luồng ghi mạng, các giới hạn của stream buffer và những điểm cần đo.
11. Nêu ảnh hưởng của **retry, timeout, deadline, cancellation và idempotency** trong hệ thống mạng/database.
12. Mô tả các lỗi như task bị bỏ quên, unbounded fan-out, cancellation bị nuốt, queue join treo và shutdown không sạch.
13. Dùng **Little's Law** để ước tính số việc đang xử lý và kiểm tra giả định hệ thống ổn định.
14. Xác định chỉ số giám sát gồm queue depth, age, in-flight, throughput, p95/p99 và thời gian chờ.
15. Đề xuất thiết kế phục vụ lượng truy cập lớn mà vẫn giữ giới hạn RAM, quyền tài nguyên và tính đúng dữ liệu.

## 2. Bốn khái niệm dễ bị đánh đồng

| Khái niệm | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Đồng bộ (synchronous)** | Lời gọi có phải chờ kết quả trước khi tiếp tục theo luồng điều khiển hiện tại? | Hàm đọc tệp đồng bộ |
| **Bất đồng bộ (asynchronous)** | Công việc có thể tạm chờ và tiếp tục khi có sự kiện/kết quả? | Coroutine chờ socket |
| **Đồng thời (concurrency)** | Có nhiều công việc cùng đang tiến triển hoặc được quản lý xen kẽ? | Event loop xử lý nhiều request |
| **Song song (parallelism)** | Nhiều phần việc có thực sự chạy cùng thời điểm trên tài nguyên thực thi khác nhau? | Nhiều lõi CPU xử lý nhiều phép tính |

Một chương trình có thể **bất đồng bộ và đồng thời nhưng không thực thi Python code song song trên nhiều lõi**. Ngược lại, một chương trình có nhiều process tính toán song song có thể không sử dụng async/await.

### 2.1. Ví dụ chờ hai dịch vụ

Giả sử cần kết quả từ hai dịch vụ độc lập, mỗi dịch vụ thường trả sau khoảng một giây.

- Gọi đồng bộ nối tiếp: yêu cầu 1 rồi yêu cầu 2, tổng thời gian chờ có thể gần hai giây, chưa tính overhead.
- Gửi đồng thời hai yêu cầu bất đồng bộ: thời gian chờ có thể gần thời gian của yêu cầu chậm hơn, nếu mạng/server cho phép.

Đây là **ví dụ lý tưởng hóa**. Nếu hai yêu cầu có phụ thuộc, cùng tranh chấp giới hạn kết nối hoặc bị throttling, tổng thời gian có thể khác nhiều.

### 2.2. Async không tương đương multi-thread

Một event loop có thể chạy các coroutine trên **một OS thread**. Nó chuyển giữa công việc tại các điểm tạm dừng, thay vì yêu cầu một luồng OS cho từng kết nối.

### 2.3. Async không đồng nghĩa non-blocking ở mọi lớp

Một API có thể có giao diện async nhưng gọi hàm blocking bên trong; khi đó event loop vẫn có thể bị giữ lại. Cần xét **triển khai thực tế**, không chỉ tiền tố async trong tên hàm.

## 3. Vì sao các tác vụ I/O thường cần bất đồng bộ?

Một tác vụ kết nối mạng có thể làm:

~~~text
Chuẩn bị yêu cầu
  -> Gửi dữ liệu qua socket
  -> Chờ server xử lý
  -> Nhận phản hồi
  -> Giải mã và xử lý kết quả
~~~

Trong khoảng **chờ phản hồi**, CPU của ứng dụng thường không cần chạy liên tục cho riêng tác vụ đó. Thời gian có thể chiếm phần lớn độ trễ.

### 3.1. Thiết kế blocking theo từng yêu cầu

~~~text
Request A: CPU 2 ms -> chờ I/O 200 ms -> CPU 3 ms
Request B: CPU 2 ms -> chờ I/O 200 ms -> CPU 3 ms
~~~

Nếu xử lý nối tiếp trên một luồng blocking, request B bắt đầu sau khi A hoàn tất.

### 3.2. Thiết kế cho phép overlap

~~~text
Thời gian →
A: [CPU][-------- chờ mạng --------][CPU]
B:       [CPU][-------- chờ mạng --------][CPU]
C:             [CPU][-------- chờ --------][CPU]
~~~

Khi A chờ, event loop có thể chạy B hoặc C. Lợi ích là **tận dụng khoảng chờ I/O**, không phải thực thi cùng một phép toán CPU nhanh hơn.

### 3.3. Điều kiện để có lợi

- Có nhiều tác vụ I/O có thể chờ độc lập.
- Driver, thư viện và API có cơ chế chờ hiệu quả.
- Tác vụ không giữ event loop quá lâu bằng mã đồng bộ.
- Có đủ RAM, file descriptors và giới hạn kết nối phù hợp.
- Tốc độ đầu vào không vượt quá năng lực xử lý mãi mãi.

## 4. Event loop là gì?

**Event loop (vòng lặp sự kiện)** là một cơ chế điều phối những công việc có thể chạy và những công việc đang chờ sự kiện.

Mô hình đơn giản:

~~~mermaid
flowchart TD
    READY["Hàng công việc sẵn sàng"] --> EXEC["Chạy một đoạn công việc/callback"]
    EXEC --> DECIDE{"Đã hoàn tất hay cần chờ?"}
    DECIDE -->|Hoàn tất| DONE["Hoàn tất / trả kết quả"]
    DECIDE -->|Chờ I/O/timer/Future| WAIT["Đăng ký trạng thái chờ"]
    WAIT --> EVENT["Sự kiện sẵn sàng / Future hoàn tất"]
    EVENT --> READY
    DECIDE -->|Có thêm công việc sẵn| READY
~~~

Mô hình ấy mô tả cách event loop **chọn và tiếp tục** tác vụ; không khẳng định mọi bước loop trong mọi thư viện đều có đúng một hàng FIFO và một callback cố định.

### 4.1. Ready và waiting

- **Ready:** công việc đủ điều kiện tiếp tục ngay.
- **Waiting:** công việc cần một Future, timer, khóa, dữ liệu mạng hoặc điều kiện khác trước khi chạy tiếp.

### 4.2. Event loop không nhất thiết bận chờ

Khi không có việc sẵn sàng, một event loop có thể dùng cơ chế chờ của OS để ngủ tới khi có I/O hoặc timer, thay vì vòng lặp CPU liên tục.

### 4.3. Ai điều phối?

Trong Python, **asyncio** cung cấp event loop, Task, Future và API đồng bộ. Trong browser, JavaScript runtime có mô hình loop, task/microtask riêng. Trong Node.js, libuv và runtime phối hợp với cơ chế I/O của OS. Các hệ thống này **không có một bộ quy tắc scheduling đồng nhất**.

## 5. Vai trò của hệ điều hành: readiness và completion

Để phục vụ nhiều socket, event loop thường dùng giao diện hệ điều hành thông báo **sẵn sàng cho I/O** hoặc **I/O đã hoàn tất**, tùy nền tảng.

Các cơ chế thường gặp ở những hệ điều hành/phiên bản thích hợp:

- **select/poll:** kiểm tra khả năng thực hiện I/O đối với những descriptor.
- **epoll:** cơ chế quan sát sự kiện I/O trên Linux.
- **kqueue:** cơ chế quan sát sự kiện trên một số hệ BSD/macOS.
- **IOCP:** cơ chế nhận completion của những hoạt động I/O trên Windows.
- Những API khác như **io_uring** trên Linux có mô hình riêng và không được mọi runtime dùng như nhau.

### 5.1. Readiness khác completion

- **Readiness-based:** hệ thống báo socket có thể thử đọc/ghi mà không bị chặn theo hợp đồng liên quan.
- **Completion-based:** hệ thống báo một tác vụ I/O đã hoàn tất.

Việc thư viện sử dụng đường nào phụ thuộc OS và event loop implementation.

### 5.2. Không đồng nghĩa mọi I/O đều có API non-blocking giống nhau

Socket network, file thông thường trên disk, pipe và thiết bị khác có các đặc điểm riêng. Không nên khẳng định mọi **read()** tệp thường đều được event loop quản lý theo cùng cơ chế non-blocking như socket.

### 5.3. DMA không thay event loop

DMA là cơ chế phần cứng chuyển dữ liệu. Event loop là **cơ chế điều phối phần mềm**. Chúng có thể phối hợp trong đường I/O nhưng là các khái niệm khác nhau.

## 6. Coroutine: một công việc có thể tạm dừng

Trong Python:

~~~python
import asyncio

async def greet():
    print("Bat dau")
    await asyncio.sleep(0.1)
    print("Ket thuc")

asyncio.run(greet())
~~~

Trong ví dụ này, hàm định nghĩa bằng **async def** là một coroutine function. Khi được gọi, nó tạo **coroutine object**; việc thực thi thực tế được event loop điều phối khi coroutine được await hoặc lên lịch thành Task.

### 6.1. Ý nghĩa của await

**await** lấy kết quả của một awaitable theo hợp đồng của Python, đồng thời **có khả năng** tạm dừng coroutine hiện tại nếu kết quả chưa sẵn sàng.

Không được kết luận **mỗi await chắc chắn nhường điều khiển**: một awaitable đã hoàn tất có thể trả kết quả ngay mà không cần event loop chuyển sang tác vụ khác.

### 6.2. Một coroutine không tự chạy chỉ vì được tạo

~~~python
async def work():
    print("Chay cong viec")

coroutine = work()
# Chỉ tạo coroutine object, chưa tự thực thi thân hàm.
~~~

Nếu không được await hoặc lên lịch đúng cách, công việc có thể không chạy; tùy trường hợp còn có cảnh báo coroutine chưa được await.

### 6.3. Cơ chế tiếp tục

Khi coroutine tạm dừng, runtime giữ trạng thái cần thiết: vị trí tiếp tục, dữ liệu cục bộ và các awaitable liên quan. Không nên hình dung một coroutine đang chờ phải chiếm một OS thread riêng để giữ toàn bộ native stack.

## 7. Task: coroutine được lên lịch

**asyncio.Task** bao bọc một coroutine để event loop lên lịch tiến triển của nó.

~~~python
import asyncio

async def worker(name, delay):
    print("Bat dau:", name)
    await asyncio.sleep(delay)
    print("Xong:", name)
    return name

async def main():
    first = asyncio.create_task(worker("A", 0.2))
    second = asyncio.create_task(worker("B", 0.1))

    a = await first
    b = await second
    print(a, b)

asyncio.run(main())
~~~

Mặc dù **await first** xuất hiện trước **await second**, cả hai Task đã được tạo trước đó, nên công việc B có thể hoàn tất trước A.

### 7.1. Task khác lời gọi hàm đồng bộ

- Gọi hàm sync: thực thi theo đường gọi hiện tại cho tới khi trả hoặc phát sinh exception.
- Tạo Task: lên lịch coroutine, rồi tác vụ có thể chạy xen kẽ với các Task khác ở những thời điểm tạm dừng.

### 7.2. Không tạo Task rồi bỏ quên

Một Task được tạo nhưng không ai theo dõi có thể:

- Phát sinh ngoại lệ không được xử lý đúng.
- Bị hủy khi scope/application kết thúc.
- Tiêu tốn tài nguyên vì không có chính sách vòng đời.
- Khiến shutdown phải xử lý công việc dang dở.

**Tạo Task cần đi cùng cách chờ hoàn tất, thu kết quả, hủy hoặc chuyển quyền sở hữu rõ ràng.**

### 7.3. Event loop không phải lịch công bằng tuyệt đối

Một coroutine chạy CPU liên tục mà không tạm dừng có thể giữ event loop, khiến Task khác không tiến triển. Không nên coi một số lượng Task lớn là bằng chứng scheduler sẽ chia CPU đều.

## 8. Async I/O overlap so với nối tiếp

Đoạn mã sau dùng timer để minh họa **khoảng chờ**, không nhằm benchmark mạng thật.

~~~python
import asyncio
from time import perf_counter

async def slow_io_simulation(name, delay):
    await asyncio.sleep(delay)
    return f"{name}-done"

async def sequential():
    a = await slow_io_simulation("A", 0.2)
    b = await slow_io_simulation("B", 0.2)
    return a, b

async def concurrent():
    return await asyncio.gather(
        slow_io_simulation("A", 0.2),
        slow_io_simulation("B", 0.2),
    )

async def main():
    start = perf_counter()
    print(await sequential(), perf_counter() - start)

    start = perf_counter()
    print(await concurrent(), perf_counter() - start)

asyncio.run(main())
~~~

Thời gian lý tưởng hóa có thể gần:

- Sequential: khoảng **0,4 giây**.
- Concurrent: khoảng **0,2 giây**.

Số thực tế chịu tác động của timer granularity, scheduler và tải máy.

### 8.1. Vì sao gather tạo overlap?

**gather** sắp xếp các awaitable để có thể cùng tiến triển; khi một coroutine đang chờ sleep, coroutine còn lại có thể tiến triển.

### 8.2. Không tự tăng tốc CPU-bound

Nếu hai hàm đều có vòng lặp tính toán thuần Python dài không await, gather không biến chúng thành hai phép tính đồng thời trên hai lõi.

## 9. Await không phải một phép tạo luồng

Ví dụ:

~~~python
async def compute():
    total = 0
    for value in range(10_000_000):
        total += value
    return total
~~~

Dù được khai báo **async def**, phần vòng lặp vẫn là tính toán đồng bộ trong coroutine. Khi bắt đầu thực hiện, nó không có điểm await, nên có thể chiếm event loop tới khi kết thúc.

### 9.1. Các giải pháp cho CPU-bound

- Dùng thuật toán tốt hơn.
- Sử dụng thư viện native có khả năng thực thi hiệu quả.
- Dùng **process pool** cho một số loại công việc Python CPU-bound, có cân nhắc chi phí truyền dữ liệu.
- Dùng thread pool cho những API sync/I/O hoặc code native có đặc tính thích hợp.
- Thiết kế worker bên ngoài khi công việc nặng và cần cách ly.

### 9.2. Vì sao chỉ thêm await asyncio.sleep(0) chưa đủ?

Thêm **await asyncio.sleep(0)** có thể cho phép Task khác chạy, nhưng **không làm tổng số phép toán biến mất** và không tạo song song CPU thực sự trên một event loop một thread. Nó cũng có chi phí điều phối.

### 9.3. Phải kiểm soát concurrency của worker

Chuyển 10.000 phép tính nặng sang một executor không có nghĩa máy xử lý 10.000 phép tính đồng thời hiệu quả. Pool thường có số worker hữu hạn và queue chờ; cần xét RAM, CPU quota và backpressure.

## 10. Blocking call trong event loop

Một lỗi phổ biến:

~~~python
import asyncio
import time

async def bad_task():
    time.sleep(2)  # Chặn OS thread hiện tại.
    return "done"

async def main():
    await asyncio.gather(bad_task(), bad_task())

asyncio.run(main())
~~~

Mỗi **time.sleep(2)** chặn thread đang chạy event loop. Với hai Task này, tổng thời gian có thể gần bốn giây thay vì overlap như **asyncio.sleep(2)**.

### 10.1. Vì sao không dùng time.sleep trong coroutine?

**time.sleep** không đăng ký một timer để coroutine tạm dừng hợp tác; nó khóa thread thực thi trong thời gian ngủ.

### 10.2. Ví dụ dùng asyncio.sleep

~~~python
async def good_task():
    await asyncio.sleep(2)
    return "done"
~~~

Khi await timer, coroutine có thể tạm chờ để Task khác được chạy.

### 10.3. Blocking không chỉ là sleep

- Đọc socket đồng bộ.
- Gọi SDK database đồng bộ chờ server.
- Phân tích dữ liệu lớn thuần CPU.
- Mở và xử lý file khổng lồ bằng API đồng bộ.
- Dùng lock của thread sai cách trong coroutine.

Đây là lý do cần kiểm tra **toàn bộ đường gọi I/O**, không chỉ tên hàm cấp ngoài.

## 11. to_thread: tích hợp lời gọi đồng bộ khi phù hợp

Python hỗ trợ **asyncio.to_thread** để chạy một hàm đồng bộ trong một thread riêng theo cơ chế executor.

~~~python
import asyncio
import time

def blocking_io():
    time.sleep(0.2)
    return "ket qua I/O"

async def main():
    result = await asyncio.to_thread(blocking_io)
    print(result)

asyncio.run(main())
~~~

### 11.1. Khi nào có ích?

Một số API đồng bộ chờ I/O nhưng chưa có phiên bản async có thể được đưa khỏi event loop để tránh chặn các coroutine khác.

### 11.2. Giới hạn

- Việc gọi **to_thread** không tự cho concurrency vô hạn; executor có giới hạn và chi phí.
- Thread không tự an toàn khi cùng sửa dữ liệu.
- Trong CPython truyền thống có GIL, nó thường **không làm CPU-bound Python thuần tăng tốc nhiều lõi** theo cách trực tiếp.
- **Hủy coroutine đang await to_thread** không mặc nhiên dừng được hàm đã chạy trong OS thread; cần cơ chế hủy hợp tác ở cấp công việc.

### 11.3. File I/O cũng có nhiều con đường

Đọc tệp thông thường bằng API sync có thể có thời gian chờ do OS. Một thư viện async file có thể dùng executor hoặc cơ chế platform-specific. Không suy rằng mọi lệnh **await read_file** dùng socket readiness hoặc DMA theo cùng cách.

## 12. create_task, gather và TaskGroup: vòng đời quan trọng

Ba công cụ phục vụ những mục đích liên quan nhưng không đồng nhất.

| Công cụ | Ý nghĩa điển hình | Cần lưu ý |
| --- | --- | --- |
| **create_task(coro)** | Đặt một coroutine thành Task được lên lịch | Người tạo cần quản lý vòng đời Task |
| **gather(...)** | Chờ nhiều awaitable, gom kết quả theo thứ tự đầu vào | Hành vi ngoại lệ/hủy cần hiểu theo API |
| **TaskGroup** | Nhóm task có vòng đời cấu trúc trong một scope | Nếu một task thất bại không do hủy, nhóm xử lý hủy task còn lại theo hợp đồng |

### 12.1. gather trả kết quả theo thứ tự nào?

~~~python
import asyncio

async def work(name, delay):
    await asyncio.sleep(delay)
    return name

async def main():
    answers = await asyncio.gather(
        work("slow", 0.2),
        work("fast", 0.05),
    )
    print(answers)  # ['slow', 'fast']

asyncio.run(main())
~~~

Kết quả **theo thứ tự awaitable đầu vào**, không theo thời điểm hoàn tất.

### 12.2. gather và ngoại lệ

Với cấu hình mặc định, khi một awaitable gây exception, **gather** có thể chuyển exception cho người await mà **không tự hủy tất cả awaitable khác như mô hình TaskGroup**. Không dùng gather như một bảo đảm mọi sibling đều hoàn tất/hủy khi một task lỗi nếu chưa xử lý chính sách.

### 12.3. TaskGroup trong Python 3.11+

~~~python
import asyncio

async def fetch_item(name):
    await asyncio.sleep(0.05)
    return name.upper()

async def main():
    async with asyncio.TaskGroup() as group:
        a = group.create_task(fetch_item("a"))
        b = group.create_task(fetch_item("b"))

    # Ra khỏi context: các task trong nhóm đã hoàn tất thành công.
    print(a.result(), b.result())

asyncio.run(main())
~~~

Nếu một child task gặp lỗi không phải cancellation, **TaskGroup** sẽ xử lý các task còn lại theo hợp đồng và báo lỗi nhóm phù hợp. Đây là dạng **structured concurrency**: scope bao quanh sở hữu vòng đời các tác vụ con.

## 13. Structured concurrency: không để công việc thất lạc

Một lỗi kiến trúc là cho phép một request tạo hàng loạt task nhưng **không còn người chịu trách nhiệm** chờ/hủy chúng.

~~~text
Request bắt đầu
  ├── tạo Task A
  ├── tạo Task B
  └── trả response ngay
        Task A/B vẫn tiếp tục không có chính sách owner
~~~

Nếu nghiệp vụ cần A và B hoàn tất trước response, hành vi trên không đúng.

### 13.1. Quy tắc sở hữu

Một phạm vi xử lý nên biết:

- Những task con nào thuộc nó.
- Khi nào được coi hoàn tất.
- Nếu một task lỗi thì task khác cần tiếp tục hay hủy?
- Khi client ngắt hoặc request timeout thì điều gì xảy ra?
- Ai ghi log/thu exception?
- Khi ứng dụng shutdown thì hủy và chờ thế nào?

### 13.2. Tác vụ nền có thể hợp lệ

Có những tác vụ sống lâu hơn request, như worker gửi email. Nhưng khi đó cần **chuyển ownership rõ ràng** cho một worker/service/supervisor có queue bền vững, chứ không chỉ gọi create_task rồi bỏ đó.

### 13.3. Cách tính kết quả không phải chính sách giao dịch

TaskGroup quản lý task lifecycle trong một event loop, không tự làm một chuỗi cập nhật database hoặc gửi email trở thành **atomic transaction**.

## 14. Cancellation: hủy là một yêu cầu hợp tác

Một Task có thể bị yêu cầu hủy:

~~~python
task.cancel()
~~~

Trong asyncio, cơ chế hủy thường đưa **CancelledError** vào coroutine ở thời điểm phù hợp khi nó tiến triển, thường gần một điểm await. Đây là **cancellation hợp tác**, không giống kết thúc một OS process cưỡng bức.

### 14.1. Dọn tài nguyên bằng finally

~~~python
import asyncio

async def background():
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        print("Don dep tai nguyen")

async def main():
    task = asyncio.create_task(background())
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("Da xac nhan huy")

asyncio.run(main())
~~~

### 14.2. Không nuốt CancelledError tùy tiện

Một coroutine bắt rồi **bỏ qua** cancellation có thể khiến timeout, TaskGroup và shutdown không hoạt động như mong đợi. Khi xử lý dọn dẹp, thông thường nên **cho cancellation được truyền tiếp**.

### 14.3. finally không bảo đảm mọi hoàn cảnh

Nếu tiến trình bị kill ở mức OS hoặc mất điện, Python không có cơ hội chạy cleanup. Dữ liệu quan trọng cần cơ chế phục hồi qua transaction, log và quy trình khởi động lại.

### 14.4. Không giả định task chưa từng chạy

Một Task có thể đã thực hiện một phần I/O hoặc ghi DB trước khi bị hủy. **Cancellation không hoàn tác những tác dụng phụ đã hoàn tất**.

## 15. Timeout và deadline

**Timeout** giới hạn thời gian chờ một thao tác theo cách đo đã định. **Deadline** là mốc thời gian mà toàn bộ tác vụ cần đáp ứng.

Trong Python 3.11+:

~~~python
import asyncio

async def slow_call():
    await asyncio.sleep(2)
    return "ok"

async def main():
    try:
        async with asyncio.timeout(0.2):
            return await slow_call()
    except TimeoutError:
        return "qua han"

print(asyncio.run(main()))  # qua han
~~~

### 15.1. Timeout không tự dừng mọi I/O ngoài hệ thống

Ngay cả khi Task của ứng dụng bị hủy, server bên ngoài có thể **đã nhận và xử lý** yêu cầu. Một lệnh thanh toán hoặc ghi database không tự bị rollback chỉ vì caller hết timeout.

### 15.2. Truyền deadline theo toàn bộ chuỗi

Nếu request có ngân sách 2 giây mà từng bước độc lập đều được phép chờ 2 giây:

~~~text
Xác thực 2 s + DB 2 s + mạng 2 s → tổng tới 6 s
~~~

Để giữ ngân sách chung, nên truyền **deadline còn lại** tới các bước theo khả năng của framework.

### 15.3. Timeout quá ngắn tạo retry storm

Nếu timeout đặt thấp hơn p95 bình thường, nhiều yêu cầu bị coi thất bại rồi retry, tăng thêm tải đúng lúc hệ thống quá chậm. Cần cân nhắc **độ trễ thực, retry budget, exponential backoff và jitter**.

## 16. Semaphore: giới hạn số thao tác đồng thời

**Semaphore** là một công cụ quản lý số quyền tham gia (permits). Trong asyncio:

~~~python
import asyncio

async def one_request(name, semaphore):
    async with semaphore:
        await asyncio.sleep(0.1)
        return name

async def main():
    limit = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(one_request(f"job-{i}", limit) for i in range(10))
    )
    print(len(results))  # 10

asyncio.run(main())
~~~

Tại một thời điểm, tối đa **ba** coroutine trong ví dụ giữ permit và thực hiện vùng I/O được bảo vệ.

### 16.1. Vì sao cần giới hạn?

Nếu mỗi yêu cầu cần kết nối DB hoặc mở socket, tạo quá nhiều yêu cầu in-flight có thể gây:

- Cạn pool kết nối.
- Cạn file descriptors.
- Tăng bộ nhớ cho request/response.
- Làm quá tải dịch vụ đích.
- Tăng tỷ lệ lỗi và timeout.

### 16.2. Một điểm tinh tế

Ví dụ trên tạo **10 coroutine/gather awaitables** rồi dùng semaphore giới hạn số **được vào vùng xử lý**. Nếu thay 10 bằng **10 triệu**, danh sách task/coroutine chờ permit vẫn có thể rất lớn.

**Semaphore không tự giới hạn số lượng task được tạo.** Với đầu vào rất lớn, cần **bounded queue** hoặc cơ chế sinh công việc theo từng đợt.

### 16.3. Semaphore không phải mutex dữ liệu

Semaphore(3) cho phép ba tác vụ vào cùng lúc, nên không bảo vệ một biến như một critical section cần đúng một chủ sở hữu. Dùng **Lock** hoặc thiết kế khác khi cần mutual exclusion.

## 17. Hàng đợi vô hạn: từ chậm thành sập hệ thống

Giả sử producer tạo **200 yêu cầu/giây** nhưng consumer chỉ xử lý ổn định **150 yêu cầu/giây**.

~~~text
Tốc độ đến λ = 200 / s
Năng lực xử lý μ = 150 / s
Chênh lệch   =  50 / s
~~~

Nếu mọi yêu cầu đều được nhận và lưu vào một queue không có giới hạn, lượng việc chờ có xu hướng tăng khoảng **50 yêu cầu mỗi giây** trong mô hình tốc độ ổn định đơn giản.

Sau 60 giây, có thể xuất hiện khoảng **3.000 công việc tồn đọng**, trước khi xét các dao động thực tế.

### 17.1. Hàng đợi lớn tạo những tác động nào?

- RAM tăng do payload và trạng thái task.
- Những yêu cầu mới phải chờ lâu.
- Timeout tăng.
- Client retry làm tốc độ đến tăng thêm.
- Hệ thống có thể vượt giới hạn memory hoặc connection pool.
- Khi downstream phục hồi, backlog quá lớn kéo dài thời gian phục hồi.

### 17.2. Async chỉ giúp overlap, không tạo năng lực vô hạn

Một server dùng event loop có thể nhận kết nối hiệu quả, nhưng CPU, database và mạng vẫn có throughput hữu hạn.

**Nếu tốc độ đến vượt tốc độ xử lý trong thời gian dài, không có cách scheduling nào tự làm hàng đợi hữu hạn mà vẫn nhận vô điều kiện mọi công việc.**

## 18. Backpressure: định nghĩa và bản chất

**Áp lực ngược (backpressure)** là cơ chế khiến phía upstream **giảm tốc độ, chờ hoặc thay đổi cách phát công việc** khi downstream không còn đủ năng lực tiếp nhận theo các giới hạn đã đặt.

~~~mermaid
flowchart LR
    PRODUCER["Producer: sinh yêu cầu"] --> QUEUE["Queue hữu hạn"]
    QUEUE --> CONSUMER["Consumer: xử lý"]
    QUEUE -. "Đầy: upstream phải chờ/giảm tốc" .-> PRODUCER
~~~

### 18.1. Mục tiêu

- Giữ **lượng việc đang chờ** trong giới hạn.
- Tránh tăng RAM vô hạn.
- Ổn định độ trễ trong phạm vi có thể quản lý.
- Cho phép downstream xử lý theo năng lực thực.
- Làm rõ chính sách đối với công việc vượt năng lực.

### 18.2. Không phải mọi hệ thống đều có thể chặn producer

Nếu upstream là một thiết bị hoặc nguồn sự kiện không thể dừng, hệ thống cần chính sách **drop, sample, spill to disk, reject hoặc điều phối lại**. Đây là bài toán đánh đổi: có thể không giữ được mọi sự kiện mà vẫn giữ giới hạn bộ nhớ và độ trễ.

### 18.3. Phải theo dõi cả upstream lẫn downstream

Một queue hữu hạn bảo vệ bộ nhớ cục bộ nhưng có thể chuyển áp lực sang upstream. Nếu client bị block lâu rồi timeout, chính sách retry có thể tạo tải phụ. Vì vậy cần thiết kế **end-to-end**, không chỉ thêm maxsize rồi kết luận xong.

## 19. Bounded Queue: công cụ backpressure cơ bản

**asyncio.Queue(maxsize=N)** giới hạn số phần tử **đang nằm trong queue**, không trực tiếp giới hạn mọi object ở các tầng khác.

~~~python
import asyncio

async def producer(queue):
    for value in range(5):
        await queue.put(value)
        print("Da gui:", value)

async def consumer(queue):
    for _ in range(5):
        item = await queue.get()
        try:
            await asyncio.sleep(0.1)
            print("Da xu ly:", item)
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=2)
    await asyncio.gather(producer(queue), consumer(queue))
    await queue.join()

asyncio.run(main())
~~~

### 19.1. Điều xảy ra khi queue đầy

Khi **queue.put** được await trên queue đầy, coroutine producer có thể **tạm dừng** tới khi consumer lấy phần tử đi và có chỗ trống.

Đó là đường **backpressure được biểu diễn bằng await**.

### 19.2. Lỗi thường gặp: put_nowait không có chính sách

~~~python
queue.put_nowait(item)
~~~

Khi queue đầy, thao tác có thể phát sinh **QueueFull**. Dùng put_nowait hợp lệ nếu hệ thống có chính sách **từ chối/ghi log/drop/retry**; không nên bỏ qua exception và làm mất dữ liệu âm thầm.

### 19.3. maxsize=0 có ý nghĩa gì trong asyncio?

Trong asyncio.Queue, **maxsize <= 0** nghĩa là **không giới hạn số phần tử theo maxsize**. Vì vậy dùng **Queue()** mặc định không phải cách tự động bảo vệ khỏi backlog tăng.

## 20. Queue depth khác số việc đang xử lý

Giả sử:

- Queue có tối đa 100 phần tử đang chờ.
- Có 8 consumer, mỗi consumer đã lấy một item và đang xử lý.
- Producer còn giữ một số payload đã tạo nhưng chưa đưa vào queue.

Số việc trong hệ thống có thể lớn hơn 100:

\[
L_{\text{in system}}
=L_{\text{queued}}+L_{\text{in service}}+L_{\text{upstream holding}}.
\]

### 20.1. Điều queue maxsize thực sự bảo vệ

Nó giới hạn các phần tử **ở trong cấu trúc queue**, theo API cụ thể.

### 20.2. Điều nó không tự bảo vệ

- Danh sách hàng triệu task đã tạo trước rồi chờ **queue.put**.
- Buffer của socket đang giữ các request khác.
- Payload do producer tạo sẵn ngoài queue.
- Bộ nhớ ở downstream (DB, decoder, response buffers).
- Task trong executor hoặc hệ thống ngoài event loop.

### 20.3. Giới hạn end-to-end

Có thể kết hợp:

1. Bounded input queue.
2. Số worker cố định.
3. Semaphore cho connection pool.
4. Deadline và giới hạn payload.
5. Rate limit hoặc từ chối sớm ở cổng nhận.
6. Chỉ số về queue, in-flight và memory.

Backpressure đúng là **chuỗi giới hạn liên thông**, không chỉ một biến maxsize.

## 21. Mẫu producer–consumer đầy đủ với worker cố định

Ví dụ sau dùng **Queue có giới hạn**, **ba worker**, **sentinel để dừng** và **task_done** đúng số lần:

~~~python
import asyncio

WORKERS = 3
STOP = object()

async def producer(queue, total_jobs):
    for job_id in range(total_jobs):
        await queue.put(job_id)  # Chờ khi queue đầy.

async def worker(worker_id, queue, results):
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return

            await asyncio.sleep(0.02)  # Mô phỏng I/O.
            results[item] = worker_id
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=5)
    results = {}
    workers = [
        asyncio.create_task(worker(i, queue, results))
        for i in range(WORKERS)
    ]

    await producer(queue, total_jobs=20)
    await queue.join()  # Các job đã được xử lý/task_done.

    for _ in workers:
        await queue.put(STOP)
    await queue.join()  # Sentinel cũng được task_done.
    await asyncio.gather(*workers)

    assert len(results) == 20
    print("Da xu ly:", len(results))

asyncio.run(main())
~~~

### 21.1. Vì sao không tạo 20 Task riêng cho từng job?

Chỉ có **ba Task worker** và một cấu trúc Queue hữu hạn. Số task không tăng theo số job, thuận lợi khi số job có thể rất lớn.

### 21.2. Vai trò của task_done

Mỗi **get** tăng nghĩa vụ xử lý một item mà queue đã tính vào bộ đếm unfinished tasks khi **put**. Sau khi xử lý xong, phải gọi **task_done** đúng một lần, kể cả sentinel được đưa qua put.

**queue.join** chỉ đợi số nghĩa vụ task_done về 0; nó không tự biết công việc nghiệp vụ có thực sự thành công hay đã được commit.

### 21.3. Vì sao dùng finally?

Nếu một exception xảy ra khi xử lý item, **task_done** vẫn được gọi, tránh bộ đếm unfinished task bị treo. Nhưng điều này đặt ra một yêu cầu khác: hệ thống sản xuất phải định nghĩa cách xử lý item thất bại (**retry, dead-letter, report, dừng worker**), không coi task_done đồng nghĩa kết quả thành công.

### 21.4. Giới hạn của ví dụ

Ví dụ cố ý không mô phỏng lỗi I/O và không có transaction. Nếu một worker chết giữa chừng, producer và join có thể bị treo hoặc job bị mất theo logic; cần chính sách failure/shutdown bổ sung ở môi trường thật.

## 22. Queue và dữ liệu lớn: giới hạn theo số item chưa đủ

Giả sử queue có tối đa 100 item, nhưng mỗi item chứa một ảnh 50 MiB. Chỉ riêng payload ở queue có thể cần khoảng:

\[
100\times50\text{ MiB}=5000\text{ MiB}\approx4.88\text{ GiB}.
\]

### 22.1. Khi payload không đồng đều

Một queue maxsize=100 không cho biết **số byte tối đa** nếu kích thước mỗi item rất khác nhau.

### 22.2. Giải pháp

- Giới hạn **max payload size** tại ingress.
- Dùng queue theo **tổng byte** hoặc weighted semaphore nếu phù hợp.
- Lưu reference/path thay vì giữ toàn bộ bytes trong RAM.
- Dùng streaming các chunk nhỏ.
- Giới hạn số request đang giải mã/đọc file.
- Từ chối hoặc đẩy dữ liệu sang lưu trữ bền vững theo chính sách.

### 22.3. Một giới hạn chỉ có ý nghĩa khi đầy đủ

Nếu queue giữ **đường dẫn đến file** nhưng mỗi worker lại đọc nguyên file 20 GiB vào RAM, nguy cơ OOM vẫn còn. Giới hạn cần bao gồm **memory footprint của worker**, không chỉ queue.

## 23. Semaphore và Queue: hai loại giới hạn khác nhau

| Công cụ | Giới hạn trực tiếp | Công việc điển hình |
| --- | --- | --- |
| **Semaphore(N)** | Số permit được giữ đồng thời | Tối đa N truy vấn DB đang chạy |
| **Queue(maxsize=M)** | Số item đang nằm trong queue | Giới hạn backlog giữa producer và consumer |
| **N worker cố định** | Số tác vụ xử lý đồng thời trong worker loop | Không tăng task count theo N job |
| **Rate limiter** | Tốc độ nhận/gửi theo cửa sổ hoặc token | Không vượt quota dịch vụ |
| **Connection pool** | Số kết nối đang dùng | Kiểm soát tài nguyên network/DB |

### 23.1. Ví dụ sai về giới hạn

~~~python
tasks = [
    asyncio.create_task(handle_one(item, semaphore))
    for item in millions_of_items
]
~~~

Semaphore giới hạn số task **đang ở trong handle_one vùng bảo vệ**, nhưng danh sách tasks vẫn có thể dài hàng triệu.

### 23.2. Mẫu tốt hơn

~~~text
Nguồn dữ liệu dạng iterator/stream
    -> await bounded_queue.put(...)
    -> N worker xử lý
    -> kết quả và trạng thái được xử lý có kiểm soát
~~~

Có thể thêm **giới hạn đầu vào** nếu nguồn quá lớn hoặc client gửi nhanh hơn khả năng đọc từ socket.

## 24. Nguyên tắc Little's Law cho hàng đợi

Ở trạng thái ổn định, dưới những giả định áp dụng phù hợp:

\[
L=\lambda W
\]

Trong đó:

- \(L\): số công việc **trung bình** đang có trong hệ thống được xét.
- \(\lambda\): throughput **trung bình** của hệ thống.
- \(W\): thời gian **trung bình** một công việc nằm trong hệ thống đó.

Ví dụ xử lý 200 request/s với thời gian trung bình từ lúc vào đến khi xong 0,25 giây:

\[
L=200\times0.25=50.
\]

Hệ thống có thể có **khoảng 50 request in-flight trung bình**, gồm cả queue và đang được xử lý tùy ranh giới đo.

### 24.1. Little's Law không phải công thức đo từng request

Một request có thể mất 10 ms, một request khác mất 3 giây. Quan hệ trên nói về **trung bình trong trạng thái ổn định**, không đoán thời gian chính xác của mỗi yêu cầu.

### 24.2. Khi đến nhanh hơn xử lý lâu dài

Nếu queue tăng không giới hạn và hệ thống không ổn định, không nên lấy một \(W\) hữu hạn giả định rồi dùng Little's Law để kết luận có thể tiếp nhận vô hạn.

### 24.3. Tại sao hữu ích cho capacity planning?

Có thể dùng throughput mục tiêu và latency mục tiêu để ước lượng **mức concurrency cần thiết**, rồi kiểm tra xem CPU, RAM, pool DB và network có đủ tải ở mức đó không.

## 25. Utilization cao và độ trễ hàng đợi

Một hệ thống có thể nhìn “gần đầy công suất” nhưng độ trễ lại tăng rất nhanh khi tải tiến tới giới hạn xử lý.

### 25.1. Mô hình M/M/1 để hiểu xu hướng

Một mô hình hàng đợi lý tưởng **M/M/1** giả định:

- Các yêu cầu đến theo quá trình Poisson với tốc độ trung bình \(\lambda\).
- Thời gian phục vụ có phân phối mũ với tốc độ \(\mu\).
- Một server xử lý, hàng đợi có dung lượng không giới hạn.
- Hệ thống ổn định khi \(\lambda < \mu\), không có bỏ yêu cầu.

Theo mô hình ấy, thời gian trung bình trong hệ thống:

\[
W=\frac{1}{\mu-\lambda}.
\]

Nếu \(\mu=100\) yêu cầu/giây:

| Tốc độ đến \(\lambda\) | Mức sử dụng lý tưởng \(\rho=\lambda/\mu\) | \(W\) trong M/M/1 |
| ---: | ---: | ---: |
| 50/s | 50% | 0,02 s |
| 80/s | 80% | 0,05 s |
| 90/s | 90% | 0,10 s |
| 99/s | 99% | 1,00 s |

### 25.2. Điều bài học muốn rút ra

Khi tải tiến rất gần năng lực xử lý, **thời gian chờ có thể tăng không tuyến tính**, dù throughput vẫn nhìn có vẻ gần tối đa.

### 25.3. Giới hạn của ví dụ

Không áp dụng trực tiếp công thức M/M/1 cho mọi web server, database hoặc hàng đợi nhiều worker. Phân phối tác vụ, batching, retries, nhiều server và chính sách xử lý làm kết quả thực khác. Giá trị của mô hình là **giúp suy luận về saturation và queueing delay**, không thay benchmark.

## 26. Buffering, batching và backpressure khác nhau

Ba cơ chế dễ cùng xuất hiện trong một pipeline nhưng mục đích không giống nhau.

| Cơ chế | Chức năng chính | Rủi ro nếu thiết kế sai |
| --- | --- | --- |
| **Buffering** | Tạm giữ dữ liệu để các tầng có thể hoạt động với nhịp khác nhau | Buffer lớn dần không giới hạn |
| **Batching** | Gom nhiều item xử lý trong một lượt để giảm overhead | Chờ đủ batch tăng latency, batch lớn tốn RAM |
| **Backpressure** | Báo upstream chậm lại/chờ khi downstream gần hết năng lực | Upstream bị block quá lâu, cần timeout hoặc chính sách khác |
| **Rate limiting** | Giới hạn tốc độ yêu cầu theo quota/chính sách | Có thể từ chối cả lúc downstream vẫn còn công suất |
| **Load shedding** | Chủ động bỏ/từ chối một phần yêu cầu khi quá tải | Mất công việc nếu không có hợp đồng retry |

### 26.1. Batch size là một đánh đổi

Nếu gom 100 bản ghi mỗi lần ghi database, chi phí round-trip có thể giảm; nhưng bản ghi đầu tiên trong batch có thể phải **chờ** trước khi gửi.

Một chính sách thường cần cả:

- **Kích thước batch tối đa**.
- **Thời gian chờ batch tối đa**.
- **Giới hạn byte của batch**.
- **Cách flush khi shutdown**.

### 26.2. Backpressure và buffering cần dùng cùng nhau

Buffer nhỏ giúp hấp thụ burst ngắn, nhưng khi đầy cần **ngừng nhận/giảm tốc**, hoặc đưa ra quyết định từ chối/dời công việc.

### 26.3. Batch không tự bảo đảm atomic database write

Một nhóm 100 SQL statements được gửi chung không nhất thiết thành một giao dịch. Cần transaction nếu nghiệp vụ đòi toàn bộ thành công hoặc rollback cùng nhau.

## 27. Rate limiting và token bucket

**Rate limiter** quy định mức độ yêu cầu được chấp nhận theo thời gian, ví dụ 100 requests/giây cho một tenant.

Một mô hình phổ biến là **token bucket**:

- Token được bổ sung theo tốc độ \(r\) token/giây.
- Bucket chứa tối đa \(B\) token.
- Một request cần một hoặc nhiều token.
- Khi không đủ token, request có thể phải chờ hoặc bị từ chối theo chính sách.

### 27.1. Tại sao cho phép burst?

Nếu bucket đầy B token và có B yêu cầu đến ngay, hệ thống có thể cho phép một burst ngắn, rồi tốc độ dài hạn bị giới hạn quanh \(r\).

### 27.2. Rate limit khác giới hạn concurrency

Một dịch vụ cho phép 100 requests/s nhưng mỗi request mất 10 giây có thể tích lũy rất nhiều in-flight requests nếu không có giới hạn khác.

Ngược lại, semaphore giới hạn 10 request đang chạy nhưng không quy định mỗi giây có tối đa 100 request nếu các request hoàn tất rất nhanh.

### 27.3. Rate limiting không bảo đảm downstream luôn đủ công suất

Một giới hạn cố định có thể không phản ánh thời gian phục vụ thay đổi. Hệ thống thực thường kết hợp rate limit với **concurrency limit, queue limit, timeout và theo dõi saturation**.

### 27.4. Theo từng tenant và toàn hệ thống

Cần cân bằng **quota từng client** với **khả năng tổng**. Nếu chỉ giới hạn từng client nhưng có vô hạn client mới, tổng tải vẫn có thể quá cao.

## 28. Admission control và load shedding

**Admission control** quyết định **có nhận thêm một yêu cầu vào phần xử lý tốn tài nguyên hay không**.

Khi hệ thống gần quá tải, một phản hồi từ chối sớm có thể tốt hơn việc:

1. Chấp nhận mọi yêu cầu.
2. Để chúng nằm trong queue nhiều giây.
3. Cạn RAM.
4. Trả lỗi timeout hàng loạt.

### 28.1. Các chính sách

- **Block/wait:** áp lực ngược tự nhiên, khi upstream có thể chờ.
- **Reject:** trả lỗi nhanh khi không còn chỗ.
- **Drop:** bỏ những dữ liệu không thiết yếu theo hợp đồng.
- **Sample:** giữ một phần sự kiện phục vụ thống kê.
- **Spill to disk:** chuyển sang lưu trữ bền vững với giới hạn và chính sách phục hồi.
- **Priority queue:** ưu tiên công việc quan trọng, có thể cần chống starvation.

### 28.2. Không đánh đồng “drop” với mất dữ liệu chấp nhận được

Hệ thống nhận giao dịch thanh toán không thể tùy tiện bỏ yêu cầu như hệ thống thu thập telemetry có thể bỏ một mẫu thống kê. Chính sách backpressure là **quyết định nghiệp vụ và vận hành**.

### 28.3. Ưu tiên từ chối ở đầu pipeline

Từ chối sau khi đã đọc payload 100 MiB và mở hàng chục kết nối downstream có thể không tiết kiệm được nhiều tài nguyên. Nên kiểm tra quota/kích thước và khả năng tiếp nhận **càng sớm càng hợp lý**.

## 29. HTTP 429, 503 và Retry-After

Khi ứng dụng phải từ chối yêu cầu, HTTP có các mã phản hồi hữu ích:

- **429 Too Many Requests:** thường dùng khi vượt một chính sách giới hạn tốc độ.
- **503 Service Unavailable:** thường dùng khi dịch vụ tạm thời không sẵn sàng hoặc quá tải.
- **Retry-After:** có thể cung cấp hướng dẫn về thời điểm gửi lại theo định dạng HTTP phù hợp.

### 29.1. Đừng luôn hứa retry sẽ thành công

Một lỗi 429/503 có thể do quá tải kéo dài hoặc phụ thuộc downstream. Header Retry-After nên dựa trên chính sách thực thay vì một con số tùy ý.

### 29.2. Client phải tôn trọng giới hạn

Nếu một trăm client lập tức retry cùng lúc sau một timeout, hệ thống có thể nhận một **thundering herd**. Dùng exponential backoff và jitter để tránh đồng bộ thời điểm gửi lại.

### 29.3. Idempotency là thiết yếu với ghi dữ liệu

Một request có thể đã được xử lý thành công ở server dù client thấy timeout. Nếu gửi lại mà không có **idempotency key** hoặc cơ chế chống trùng, có thể tạo hai giao dịch.

### 29.4. Xác định nơi xử lý lỗi

Việc client dùng 429 hay 503 còn phải phù hợp hợp đồng API, proxy và logic retry. Không xem một mã trạng thái HTTP như cơ chế tự động ngăn mọi yêu cầu tăng.

## 30. Backpressure trong TCP

TCP có **flow control** để điều tiết lượng dữ liệu gửi khi phía nhận không thể tiếp nhận thêm vào bộ đệm của mình.

### 30.1. Receive window

Phía nhận quảng bá khả năng tiếp nhận dữ liệu theo cơ chế TCP. Nếu cửa sổ nhận thu hẹp, phía gửi phải tuân theo giới hạn liên quan.

~~~text
Ứng dụng đọc socket chậm
    ↓
Bộ đệm nhận ở kernel đầy dần
    ↓
TCP điều chỉnh cửa sổ nhận
    ↓
Phía gửi bị hạn chế tốc độ gửi
~~~

### 30.2. TCP flow control khác congestion control

- **Flow control:** bảo vệ khả năng tiếp nhận của bên nhận.
- **Congestion control:** điều chỉnh lưu lượng theo trạng thái nghẽn mạng.

Cả hai ảnh hưởng throughput, nhưng không cùng mục tiêu.

### 30.3. Không suy rằng TCP bảo vệ mọi bộ nhớ ứng dụng

Một HTTP server có thể đọc nhanh từ TCP vào một **queue ứng dụng không giới hạn**, làm bộ đệm kernel trống nên TCP vẫn nhận thêm dữ liệu, còn RAM ứng dụng tăng.

Vì vậy **network-level backpressure cần được nối tới application-level backpressure**.

### 30.4. Các lớp trung gian

Proxy, load balancer, TLS buffers và các tầng giao thức có thể giữ dữ liệu riêng. Chặn một coroutine không nhất thiết ngay lập tức chặn client từ xa nếu còn nhiều bộ đệm nằm giữa.

## 31. StreamWriter.drain trong asyncio

Khi ghi dữ liệu lên socket qua **asyncio.StreamWriter**, phương thức **write** đưa dữ liệu vào cơ chế ghi/buffer; **await drain()** giúp phối hợp với **flow-control state** của transport.

~~~python
import asyncio

async def send_lines(writer, lines):
    for line in lines:
        writer.write((line + "\n").encode("utf-8"))
        await writer.drain()
~~~

### 31.1. Vì sao drain quan trọng?

Nếu ứng dụng liên tục write rất nhanh khi mạng chậm mà không theo dõi flow control, **buffer ghi phía ứng dụng/transport có thể phình to**. Drain cung cấp một điểm để coroutine tạm chờ khi cơ chế flow control yêu cầu.

### 31.2. Drain không phải xác nhận từ client

**await writer.drain() không có nghĩa client đã nhận, giải mã, xử lý hoặc lưu bền vững dữ liệu.** Nó chỉ có hợp đồng về buffer/flow control của transport tương ứng.

Nếu nghiệp vụ cần xác nhận xử lý, phải thiết kế **application acknowledgment** hoặc transaction phù hợp.

### 31.3. Không nhất thiết drain sau từng byte

Có thể gom dữ liệu thành khối rồi drain theo chiến lược hợp lý. Điều quan trọng là **không gửi vượt hạn mức buffer vô kiểm soát**, đồng thời cân bằng độ trễ và overhead.

## 32. Ví dụ TCP echo server nhỏ với asyncio

Đoạn sau minh họa kết nối socket, đọc từng dòng, viết phản hồi và đóng kết nối.

~~~python
import asyncio

MAX_LINE_BYTES = 1024

async def handle_client(reader, writer):
    try:
        while True:
            # Chương trình minh họa: mỗi dòng phải kết thúc bằng newline.
            line = await asyncio.wait_for(
                reader.readline(),
                timeout=15.0,
            )

            if not line:
                break

            if len(line) > MAX_LINE_BYTES:
                writer.write(b"error: line too long\n")
                await writer.drain()
                break

            writer.write(b"echo: " + line)
            await writer.drain()
    except (asyncio.TimeoutError, ValueError):
        # ValueError có thể xuất hiện khi vượt giới hạn StreamReader.
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="127.0.0.1",
        port=9000,
        limit=2048,
    )
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
~~~

### 32.1. Vì sao chọn loopback?

Địa chỉ **127.0.0.1** giới hạn ví dụ vào máy cục bộ thông thường. Không tự coi đoạn mã này là một server Internet sẵn sàng sản xuất.

### 32.2. Điều gì chưa được xử lý ở mức production?

- Xác thực và phân quyền.
- Tổng số kết nối đồng thời.
- Rate limit và admission control.
- Deadline toàn request thay vì chỉ một lần đọc.
- Chuẩn giao thức và cách xử lý dữ liệu không phải văn bản.
- Giới hạn tổng lượng dữ liệu theo kết nối.
- Giám sát, graceful shutdown và lỗi network phức tạp.
- Xử lý task/connection khi client cố tình giữ kết nối lâu.

### 32.3. StreamReader limit và readline

Giới hạn **limit** của StreamReader liên quan bộ đệm/đọc dòng theo API, không thay toàn bộ cơ chế bảo vệ độ lớn request. Server vẫn cần kiểm soát kích thước message, thời gian và số kết nối đang hoạt động.

### 32.4. Buffer đa tầng

Phản hồi đã được đưa vào writer không đồng nghĩa đã tới đích. Một thiết kế cần ack từ client không thể chỉ dựa vào drain hoặc wait_closed.

## 33. Async iterator và async generator

Dữ liệu không nhất thiết được tạo toàn bộ rồi mới xử lý. Một **async iterator** cho phép bên tiêu thụ chờ từng phần dữ liệu.

~~~python
import asyncio

async def generate_events(total):
    for index in range(total):
        await asyncio.sleep(0.01)
        yield {"event_id": index}

async def consume_events():
    count = 0
    async for event in generate_events(5):
        print(event)
        count += 1
    return count

print(asyncio.run(consume_events()))  # 5
~~~

### 33.1. Backpressure tự nhiên trong một đường xử lý tuần tự

Trong ví dụ, generator chỉ tiến đến phần tử kế tiếp khi consumer yêu cầu tiếp thông qua async iteration. Nếu consumer đang xử lý một event, nó chưa yêu cầu phần tử sau, nên nguồn có thể tạm chờ theo cấu trúc này.

### 33.2. Cẩn thận khi biến streaming thành list

~~~python
items = [item async for item in generate_events(1_000_000)]
~~~

Dù generator phát theo dòng, list comprehension này vẫn **gom toàn bộ các item vào RAM**. Không thể chỉ nhìn keyword async rồi kết luận bộ nhớ bị chặn.

### 33.3. Streaming có thể làm giảm bộ nhớ trung gian

Nếu mỗi item được xử lý rồi bỏ đi, dữ liệu lưu tạm có thể có bậc O(kích thước item/buffer) thay vì O(tổng dữ liệu), ngoài trạng thái runtime và cache.

## 34. Async database access và connection pool

Một ứng dụng async không tự làm database có thể xử lý vô hạn truy vấn.

Giả sử server tạo 10.000 task, mỗi task chờ một connection:

~~~text
10.000 coroutine
   ↓
Pool DB chỉ có 20 connection
   ↓
Tối đa 20 truy vấn đang giữ connection
   ↓
Phần còn lại chờ trong pool/queue
~~~

### 34.1. Giới hạn pool

Connection pool giúp tái sử dụng và giới hạn số kết nối, nhưng lượng task **đang chờ pool** vẫn có thể tăng nếu server nhận vô hạn request.

### 34.2. Áp lực ngược trước pool

Nên có giới hạn ở ingress, queue hoặc semaphore phù hợp để không tạo hàng triệu Task chỉ để xếp hàng lấy connection.

### 34.3. Transaction có vòng đời riêng

Nếu coroutine bị hủy khi đang trong transaction:

- Framework/driver phải xử lý việc trả connection và rollback/cleanup theo hợp đồng.
- Một thao tác SQL có thể đã được server database thực hiện một phần hoặc đã commit.
- Cancellation phía client không đảm bảo transaction phía database đã được hủy.

### 34.4. Dùng driver đúng mô hình

Một SDK database đồng bộ gọi trực tiếp từ event loop có thể chặn thread. Có thể cần **async driver** hoặc chuyển I/O đồng bộ sang executor với giới hạn phù hợp.

## 35. Retry, backoff, jitter và retry budget

Một network call có thể thất bại tạm thời do timeout, reset connection hoặc một dịch vụ downstream quá tải.

**Retry** hữu ích nếu lỗi có thể phục hồi, nhưng cũng là nguồn nhân tải.

### 35.1. Exponential backoff

Nếu lần đầu đợi \(d\), các lần sau có thể tăng gần:

\[
d,\quad 2d,\quad 4d,\quad 8d,\ldots
\]

Thường cần **giới hạn tối đa** để tránh chờ quá lâu.

### 35.2. Jitter

Nếu hàng nghìn client cùng retry đúng sau 1, 2, 4 giây, đợt retry có thể tạo peak mới. **Jitter** phân tán thời điểm retry.

### 35.3. Retry budget

Đặt số lần retry tối đa hoặc ngân sách tổng thời gian/tải. Không được retry vô hạn khi downstream đang suy giảm.

### 35.4. Ví dụ mã giả bất đồng bộ

~~~python
import asyncio
import random

async def call_with_retry(call, attempts=3):
    if type(attempts) is not int or attempts < 1:
        raise ValueError("attempts phai duong")

    for index in range(attempts):
        try:
            return await call()
        except (OSError, TimeoutError):
            if index == attempts - 1:
                raise

            base_delay = min(0.1 * (2 ** index), 2.0)
            await asyncio.sleep(random.uniform(0, base_delay))
~~~

### 35.5. Giới hạn của ví dụ

Đây là mô hình cho các lỗi đã chọn, **không nên áp dụng mù quáng cho mọi side effect**. Nếu thao tác tạo đơn hàng đã thành công nhưng phản hồi bị mất, retry không có idempotency có thể tạo đơn trùng.

Mã trên không nuốt **asyncio.CancelledError**, vì vậy yêu cầu hủy từ scope bên ngoài vẫn được truyền tiếp theo đường thông thường.

## 36. Hủy tác vụ giữa khi đang ghi dữ liệu

Xét một quy trình:

~~~text
1. Cập nhật bản ghi trong database
2. Gửi sự kiện thông báo
3. Trả response
~~~

Nếu timeout xảy ra giữa bước 1 và 2, ứng dụng có thể ở trạng thái:

- Database đã commit.
- Sự kiện chưa được gửi.
- Client không biết cập nhật thành công hay thất bại.

### 36.1. Cancellation không phải rollback tổng quát

Hủy coroutine không tự hoàn tác một transaction đã commit hoặc một email đã được gửi.

### 36.2. Mẫu transactional outbox

Trong cùng transaction:

1. Ghi thay đổi nghiệp vụ.
2. Ghi bản ghi sự kiện vào **outbox**.
3. Commit transaction.

Sau đó một worker đọc outbox và gửi sự kiện với retry/idempotency.

### 36.3. Backpressure cho worker outbox

Nếu số sự kiện sinh nhanh hơn tốc độ gửi, outbox có thể tăng. Cần:

- Giới hạn tốc độ gửi.
- Theo dõi tuổi bản ghi chưa xử lý.
- Năng lực mở rộng worker.
- Cơ chế dead-letter hoặc điều tra sự kiện lỗi lặp.
- Chính sách giữ và dọn dữ liệu.

Backpressure ở **bộ nhớ ứng dụng** không loại bỏ nhu cầu quản lý backlog **bền vững**.

## 37. Shutdown an toàn cho ứng dụng async

Một dịch vụ thường có ba pha dừng:

1. **Ngừng nhận công việc mới.**
2. **Cho công việc đang chạy hoàn tất trong một deadline hợp lý**, hoặc ghi trạng thái có thể khôi phục.
3. **Hủy phần còn lại, dọn tài nguyên và thoát.**

### 37.1. Tại sao không hủy mọi Task ngay?

Nếu đang ghi transaction, xóa tệp tạm hoặc phát sự kiện, hủy bất ngờ có thể gây trạng thái dang dở. Dĩ nhiên không phải công việc nào cũng được phép chờ mãi.

### 37.2. Queue.join có thể treo nếu quản lý lỗi sai

Queue.join đợi các item có **task_done**. Nếu một worker nhận item rồi chết mà không gọi task_done, join có thể chờ vô hạn.

### 37.3. TaskGroup và sentinel

Sử dụng TaskGroup giúp quản lý vòng đời worker, nhưng cần thiết kế cách:

- Dừng producer.
- Đánh dấu no-more-work.
- Đưa sentinel hoặc đóng queue theo API hỗ trợ.
- Chờ drain.
- Hủy có kiểm soát khi hết deadline.

Một số phiên bản Python mới có thêm API shutdown cho asyncio.Queue; không nên giả định mọi phiên bản đều hỗ trợ cùng một phương thức.

### 37.4. Bản ghi dở dang cần khôi phục

Nếu worker bị OS kill, **finally không bảo đảm chạy**. Một queue bền vững/database phải có timeout/lease/ack để công việc có thể được nhận lại khi cần.

## 38. Bounded memory và cách tính dung lượng

Giả sử một worker đồng thời xử lý tối đa C request. Mỗi request sử dụng gần đúng M byte dữ liệu tạm. Queue chứa tối đa Q item kích thước trung bình B byte.

Phần bộ nhớ trực tiếp theo mô hình:

\[
M_{\text{workload}}\approx C\times M+Q\times B+M_{\text{shared}}.
\]

Ví dụ:

- C = 20.
- M = 2 MiB/request.
- Q = 50.
- B = 0,5 MiB/item.

Khi ấy:

\[
20\times2+50\times0.5=65\text{ MiB}
\]

trước các buffer chung, runtime, kernel, allocator fragmentation và những cấu trúc khác.

### 38.1. Số item trung bình không phải giới hạn tối đa

Nếu payload dao động từ 1 KiB tới 100 MiB, chỉ dùng **kích thước trung bình** là chưa đủ để bảo vệ RAM. Cần **max payload bytes** hoặc weighted accounting.

### 38.2. Tính cả response buffer

Khi server tạo response lớn, dù request nhỏ, phần output có thể chiếm nhiều RAM. Streaming và writer.drain giúp phối hợp flow control, nhưng cần xem cả socket buffer và giới hạn kết nối.

### 38.3. Đừng xóa giới hạn chỉ vì peak load hiếm

Một đợt burst hiếm có thể đủ gây OOM. Hệ thống nên có chính sách quá tải rõ ngay cả khi lưu lượng bình thường thấp.

## 39. Burst traffic: hấp thụ bao nhiêu là đủ?

Một queue hữu hạn có thể hấp thụ burst ngắn mà không cần từ chối ngay, miễn sau đó consumer đủ năng lực giải phóng backlog.

Giả sử:

- Nguồn gửi 300 request/s trong 10 giây.
- Downstream xử lý ổn định 200 request/s.
- Ban đầu queue rỗng.
- Không có overhead hoặc dao động khác.

Backlog tăng gần:

\[
(300-200)\times10=1000\text{ requests}.
\]

### 39.1. Điều kiện để queue hấp thụ hết burst

Trong mô hình lý tưởng, queue cần chứa khoảng 1000 item tồn đọng, cộng biên cho dao động và công việc khác.

Nhưng nếu mỗi item 1 MiB, queue 1000 item có thể tốn khoảng 1 GiB dữ liệu. Có thể tốt hơn nếu **từ chối một phần, giảm tốc upstream hoặc spill có kiểm soát**, tùy yêu cầu nghiệp vụ.

### 39.2. Thời gian xả backlog

Nếu sau burst, nguồn giảm còn 100 request/s và consumer xử lý 200 request/s, chênh lệch dành để xả là 100/s. Backlog 1000 item cần khoảng **10 giây** để trở về 0, theo mô hình tốc độ ổn định.

### 39.3. Độ trễ cuối hàng

Trong khoảng backlog lớn, request mới có thể chờ đáng kể dù processor đang hoạt động hết công suất. Vì thế cần giám sát **queue age** và p95/p99, không chỉ throughput.

## 40. Ví dụ pipeline có giới hạn và thu lỗi có kiểm soát

Ví dụ sau dùng một producer tạo sự kiện từ nguồn **giả lập**, một queue hữu hạn và N worker xử lý I/O. Nó minh họa cơ chế backpressure, không giả làm hệ thống message broker bền vững.

~~~python
import asyncio

WORKERS = 3
STOP = object()

async def event_source(total):
    for event_id in range(total):
        await asyncio.sleep(0.001)  # Mô phỏng nguồn có await.
        yield event_id

async def producer(queue, total):
    async for event in event_source(total):
        await queue.put(event)  # Chờ khi downstream chưa kịp lấy.

async def consumer(queue, processed, errors):
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return

            try:
                await asyncio.sleep(0.01)  # Mô phỏng lưu DB.
                processed.add(item)
            except Exception as exc:
                errors.append((item, repr(exc)))
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=8)
    processed = set()
    errors = []

    workers = [
        asyncio.create_task(consumer(queue, processed, errors))
        for _ in range(WORKERS)
    ]

    try:
        await producer(queue, 50)
        await queue.join()

        for _ in workers:
            await queue.put(STOP)
        await queue.join()
        await asyncio.gather(*workers)

        print("processed:", len(processed))
        print("errors:", len(errors))
    finally:
        for task in workers:
            if not task.done():
                task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

asyncio.run(main())
~~~

### 40.1. Vì sao giới hạn được số Task?

Có đúng ba Task consumer, thay vì tạo 50 Task cho từng event. Producer chỉ đưa event tiếp theo vào queue khi có chỗ.

### 40.2. Vì sao bắt Exception riêng bên trong xử lý?

Ví dụ cố **thu lỗi theo item** thay vì để worker kết thúc im lặng; tuy nhiên chính sách production có thể cần retry/dead-letter theo loại lỗi, không phải cứ ghi vào một list vô hạn.

### 40.3. Giới hạn còn lại

- **processed set** và **errors list** tăng theo tổng số item: muốn xử lý dữ liệu không giới hạn phải ghi kết quả sang sink có giới hạn/bền vững thay vì giữ mãi trong RAM.
- Không có transaction hay retry cho DB thật.
- Khi cancel trong khi công việc I/O đang chạy, task_done vẫn được gọi trong finally nhưng thao tác nghiệp vụ có thể chưa hoàn tất; cần chính sách khôi phục.
- Chỉ dùng một event loop theo hợp đồng Python; không coi set như cấu trúc chia sẻ an toàn giữa nhiều OS thread tùy ý.

### 40.4. Tại sao vẫn là ví dụ có giá trị?

Nó phân biệt **backpressure ở input queue** với **việc lưu kết quả**, minh họa quyền sở hữu worker, cleanup và các điểm cần harden khi chuyển sang production.

## 41. Async Lock và race tại await

Asyncio chạy nhiều coroutine trên một event loop vẫn có thể có lỗi lost update:

~~~python
import asyncio

counter = 0

async def bad_increment():
    global counter
    snapshot = counter
    await asyncio.sleep(0)  # Cho coroutine khác chạy.
    counter = snapshot + 1

async def main():
    await asyncio.gather(bad_increment(), bad_increment())
    print(counter)  # 1 trong kịch bản ví dụ này.

asyncio.run(main())
~~~

### 41.1. Khắc phục khi cần

~~~python
lock = asyncio.Lock()

async def safe_increment():
    global counter
    async with lock:
        snapshot = counter
        await asyncio.sleep(0)
        counter = snapshot + 1
~~~

Khi cùng dùng một **asyncio.Lock**, hai coroutine không đồng thời vào critical section ấy. Tuy nhiên trong thực tế nên **tránh await không cần thiết khi đang giữ lock**, vì làm tăng thời gian giữ và contention.

### 41.2. Lock trong một process không bảo vệ DB ở nhiều máy

Hai API instance đều có asyncio.Lock riêng **không ngăn** một lost update trên cùng bản ghi database. Cần transaction, unique constraint, optimistic concurrency/version hoặc conditional update ở nguồn có thẩm quyền.

### 41.3. Backpressure khác mutual exclusion

Queue(maxsize) và Semaphore giới hạn luồng công việc, còn Lock giữ bất biến dữ liệu. Có thể cần cả ba trong một hệ thống.

## 42. Fairness, starvation và head-of-line blocking

### 42.1. Fairness

Một scheduler hoặc queue có thể phục vụ công việc theo những quy tắc ưu tiên và thời điểm khác nhau. Không nên giả định **mọi Task được chạy công bằng tuyệt đối** nếu API không bảo đảm.

### 42.2. Starvation

Một nhóm yêu cầu nhỏ có thể liên tục chiếm tài nguyên, khiến yêu cầu khác chờ rất lâu nếu chính sách ưu tiên không phù hợp.

### 42.3. Head-of-line blocking

Một công việc chậm ở đầu hàng đợi tuần tự có thể làm các công việc sau phải chờ ngay cả khi chúng xử lý nhanh.

Giải pháp tùy yêu cầu:

- Tách queue theo loại việc.
- Nhiều worker trong giới hạn tài nguyên.
- Chính sách ưu tiên có chống starvation.
- Batching phù hợp.
- Deadline hoặc timeout cho job quá lâu.

### 42.4. Không có fairness miễn phí

Chính sách công bằng có thể giảm throughput tối đa hoặc tăng complexity. Cần thống nhất **mục tiêu latency và nhóm khách hàng** trước khi triển khai.

## 43. Giám sát hệ thống backpressure

Một hệ thống có backpressure cần chỉ số **trước khi sự cố xảy ra**, không chỉ khi OOM.

| Chỉ số | Diễn giải | Gợi ý hành động |
| --- | --- | --- |
| **Queue depth** | Số item đang chờ | Tăng đều → tốc độ đến > xử lý |
| **Oldest item age** | Tuổi item chờ lâu nhất | Tăng → latency backlog xấu |
| **In-flight tasks** | Số việc đang xử lý | So với giới hạn worker/pool |
| **Admission reject rate** | Tỷ lệ từ chối yêu cầu | Xem quota và quá tải |
| **Throughput** | Công việc hoàn tất mỗi giây | So với tốc độ đầu vào |
| **p50/p95/p99 latency** | Phân phối thời gian đáp ứng | Phát hiện tail latency |
| **Event loop lag** | Độ trễ xử lý callback/timer so với dự kiến | Có thể bị blocking hoặc quá tải |
| **DB pool wait** | Thời gian chờ connection | Có thể pool/downstream là nút thắt |
| **Memory/RSS** | Bộ nhớ cư trú | Xem retention, buffer, queue |
| **Retry/timeout rate** | Tỷ lệ thao tác thất bại/chờ quá hạn | Nguy cơ retry storm |

### 43.1. Đo ở từng đoạn pipeline

~~~text
Ingress accepted
   ↓ thời gian đợi vào queue
Queued
   ↓ thời gian chờ consumer
Processing
   ↓ thời gian gọi downstream
Completed / Failed / Timed out
~~~

Nên đo các khoảng này riêng để biết cần cải thiện **admission**, **worker throughput** hay **downstream latency**.

### 43.2. p99 quan trọng khi tải cao

Độ trễ trung bình có thể không thay đổi nhiều trong khi 1% request chậm nhất tăng mạnh. Điều này ảnh hưởng SLA và lượng công việc chờ tích lũy.

### 43.3. Đừng chỉ nhìn CPU %

CPU utilization thấp nhưng queue dài có thể là dấu hiệu đang **chờ DB hoặc mạng**, không phải cần tăng xung nhịp CPU.

## 44. Kiểm thử backpressure và cancellation

### 44.1. Test queue hữu hạn

Thiết kế một test với queue maxsize=1:

1. Put item thứ nhất.
2. Tạo task put item thứ hai.
3. Kiểm tra task put thứ hai chưa hoàn tất trong khi queue đầy.
4. Get item đầu và đánh dấu xử lý.
5. Quan sát put thứ hai có thể hoàn tất.

Điều cần chứng minh là **producer thực sự bị chặn tại điểm giới hạn**, không chỉ queue có một nhãn maxsize.

### 44.2. Test consumer lỗi

Cho một worker phát sinh exception giữa xử lý một item. Kiểm tra:

- Có gọi task_done theo chính sách?
- Lỗi có được thu thập/báo cáo?
- Hàng đợi còn công việc thì xử lý tiếp hay dừng?
- Join có thể bị treo không?
- Có retry/rollback hợp lệ không?

### 44.3. Test cancellation

Cho client hủy request lúc task đang:

- Chờ lấy permit.
- Đợi queue.put do queue đầy.
- Đang đọc socket.
- Đang giữ một transaction.
- Đang flush kết quả.

Kiểm tra permit, lock, connection có được trả đúng hợp đồng và trạng thái nghiệp vụ có thể khôi phục hay không.

### 44.4. Stress test

Dùng tốc độ đến lớn hơn tốc độ xử lý trong một khoảng được kiểm soát, quan sát:

- Queue có vượt giới hạn không?
- RAM có tiếp tục tăng không?
- Tỷ lệ từ chối và độ trễ thay đổi ra sao?
- Hệ thống hồi phục được sau khi burst kết thúc không?

### 44.5. Một lần test pass không chứng minh an toàn tuyệt đối

Cần kết hợp kiểm thử, mô hình hóa trạng thái, giới hạn tài nguyên, quan sát production và thiết kế ownership rõ ràng.

## 45. Case study: hệ thống chấm bài bất đồng bộ

Một hệ thống học tập nhận bài nộp, lưu metadata vào database, đưa job vào queue rồi chấm bằng worker.

~~~mermaid
flowchart TD
    CLIENT["Client gửi bài"] --> API["API ingress / xác thực"]
    API --> LIMIT["Admission control / quota"]
    LIMIT --> DB["DB: lưu submission + outbox"]
    DB --> BROKER["Queue/broker có giới hạn và chính sách"]
    BROKER --> WORKER["N worker chấm bài"]
    WORKER --> RESULT["Ghi kết quả bằng transaction"]
    RESULT --> NOTIFY["Outbox thông báo kết quả"]
    LIMIT -. "Quá tải: từ chối/điều tiết" .-> CLIENT
~~~

### 45.1. Bất đồng bộ ở đâu?

- API có thể dùng async I/O để chờ database và network.
- Worker có thể lấy job không đồng bộ.
- Bộ chấm CPU-bound có thể chạy trong process/container chuyên biệt, không nên giữ event loop web trong vòng tính toán dài.
- Worker gửi notification có thể dùng async network I/O.

### 45.2. Backpressure ở đâu?

- Giới hạn kích thước bài nộp.
- Giới hạn số request/connections in-flight.
- Queue hoặc broker có giới hạn theo số item/byte, retention và chính sách từ chối.
- Giới hạn số tác vụ chấm CPU-bound.
- Giới hạn connection pool database.
- Rate limit/429 hoặc overload policy cho client.

### 45.3. Tại sao broker bền vững vẫn cần backpressure?

Một broker có dung lượng đĩa lớn hơn RAM có thể giữ backlog lâu hơn nhưng không tạo ra **năng lực xử lý vô hạn**. Nếu job đến nhanh hơn khả năng chấm nhiều ngày, thời gian hoàn tất có thể tăng không chấp nhận được và dung lượng lưu trữ vẫn hữu hạn.

### 45.4. Trạng thái job và retry

Một job có thể được nhận lại sau worker crash. Cần:

- Idempotency theo submission_id và version.
- Transaction hoặc cập nhật có điều kiện.
- Retry theo lỗi tạm thời.
- Dead-letter cho lỗi không phục hồi hoặc vượt retry budget.
- Không để kết quả version cũ ghi đè version mới.

### 45.5. Khi client ngắt kết nối

Một request web bị hủy không nên làm mất bài nộp **đã commit**. Sau commit, ownership nên được chuyển tới queue/outbox bền vững và worker, theo hợp đồng riêng của dịch vụ.

### 45.6. Chọn chỉ số

- Tốc độ bài nộp/s và job hoàn tất/s.
- Backlog depth và age.
- p95 thời gian từ nhận bài tới có kết quả.
- CPU/RAM của worker.
- DB latency và pool wait.
- Retry/dead-letter.
- Tỷ lệ từ chối khi quá tải.

## 46. Bảng quyết định thiết kế

| Tình huống | Công cụ ưu tiên xem xét | Cạm bẫy |
| --- | --- | --- |
| Nhiều request mạng độc lập | async event loop/async client | Blocking call trong coroutine |
| Một phép tính CPU-bound nặng | Process/worker phù hợp | Async def không tạo thêm lõi |
| Giới hạn kết nối DB đồng thời | Semaphore/pool | Tạo hàng triệu task chờ pool |
| Producer nhanh hơn consumer | Bounded Queue, flow control | Queue ngoài cùng chưa giới hạn |
| Request gửi quá quota | Rate limiter, 429 | Retry storm |
| Downstream tạm quá tải | Admission control, 503/backoff | Nhận mọi request rồi timeout |
| Ghi response lớn | Streaming, writer.drain | Drain không phải client ack |
| Đợi kết quả nhiều việc liên quan | TaskGroup/structured concurrency | Task con bị bỏ quên |
| Hủy request trong transaction | Cleanup và giao thức rollback/commit | Cancellation không tự rollback |
| Gửi job qua broker | Ack/retry/idempotency | Trùng job và backlog bền vững |
| Nhiều worker cùng ghi DB | Transaction/constraint/version | Lock trong một process không đủ |
| Tối ưu tail latency | Đo queue age, p95/p99, saturation | Chỉ xem throughput trung bình |

## 47. Bài tập thực hành

### Bài 1 — Async và parallel

Một web server dùng một event loop trên một OS thread nhưng xử lý xen kẽ 10.000 kết nối đang chờ I/O. Server có concurrency không? Có thể kết luận Python code chạy song song trên 10.000 lõi không?

### Bài 2 — Awaitable

Việc gọi một hàm async rồi giữ coroutine object mà không await hoặc create_task có tự chạy code bên trong không?

### Bài 3 — Sequential vs gather

Hai coroutine độc lập mỗi cái await sleep(0.5). So sánh thời gian lý tưởng khi await nối tiếp và khi await bằng gather. Nêu một lý do kết quả thật có thể khác.

### Bài 4 — Blocking sleep

Trong một coroutine, vì sao time.sleep(2) có thể làm các Task khác chậm? Nên dùng gì nếu thực sự chỉ cần chờ timer?

### Bài 5 — CPU-bound

Một coroutine giải nén dữ liệu bằng vòng lặp Python thuần mất 5 giây mà không await. Có nên cho nó chạy trực tiếp trên event loop xử lý request hay không? Đề xuất giải pháp.

### Bài 6 — Task lifecycle

Một request gọi create_task để ghi DB rồi trả response mà không lưu/chờ task. Nêu hai rủi ro.

### Bài 7 — gather và TaskGroup

Nêu khác biệt quan trọng về vòng đời/điều kiện lỗi giữa gather mặc định và TaskGroup trong Python 3.11+.

### Bài 8 — Cancellation

Một coroutine gửi lệnh thanh toán, sau đó client timeout và hủy Task. Có thể kết luận thanh toán chưa xảy ra không? Cần cơ chế gì để gửi lại an toàn?

### Bài 9 — Semaphore

Một chương trình tạo 1.000.000 Task nhưng bọc đoạn gọi mạng trong Semaphore(10). Có thể khẳng định chương trình dùng bộ nhớ O(10) theo số Task không? Vì sao?

### Bài 10 — Queue maxsize

Producer dùng await queue.put với maxsize=2. Khi queue có hai phần tử và chưa có consumer lấy ra, coroutine producer có thể xảy ra điều gì?

### Bài 11 — Queue task_done

Một worker get một item rồi gặp exception trước khi gọi task_done. queue.join có nguy cơ gì? Nên bảo đảm điều gì?

### Bài 12 — Hệ thống quá tải

Nguồn tạo 200 jobs/s, consumer xử lý 150 jobs/s trong 120 giây, queue không giới hạn và ban đầu rỗng. Backlog lý tưởng khoảng bao nhiêu item?

### Bài 13 — Little's Law

Hệ thống ổn định hoàn tất 250 requests/s và mỗi request ở trong hệ thống trung bình 0,12 giây. Tính concurrency trung bình.

### Bài 14 — M/M/1

Trong mô hình M/M/1, \(\mu=100\) jobs/s. So sánh thời gian trung bình khi \(\lambda=80\) và 99 jobs/s. Vì sao không được áp nguyên công thức cho mọi backend?

### Bài 15 — Byte budget

Queue chứa tối đa 100 item nhưng mỗi item có thể 50 MiB. Mức dữ liệu payload tối đa có thể vào khoảng bao nhiêu GiB? Nêu cách giới hạn tốt hơn chỉ dùng maxsize.

### Bài 16 — TCP backpressure

Ứng dụng server đọc socket quá nhanh rồi đẩy toàn bộ request vào một queue không giới hạn. Vì sao TCP flow control chưa đủ bảo vệ RAM ứng dụng?

### Bài 17 — drain

Một coroutine writer.write liên tục nhiều MiB và không await writer.drain. Rủi ro gì? Drain có bảo đảm client đã lưu dữ liệu không?

### Bài 18 — Rate limit vs concurrency limit

Một API giới hạn 100 requests/s, mỗi request mất 10 giây. Rate limit một mình có giữ số in-flight tối đa 100 không? Nên thêm giới hạn gì?

### Bài 19 — Retry

1000 client cùng timeout và đều retry sau đúng một giây. Điều gì có thể xảy ra? Nêu hai cơ chế giảm vấn đề.

### Bài 20 — Thiết kế hệ thống

Một nền tảng chấm bài nhận 500 job/s, xử lý ổn định 300 job/s, cần bảo vệ RAM và không được làm mất bài nộp đã xác nhận. Hãy nêu các lớp backpressure, nơi cần lưu dữ liệu bền vững, cách xử lý retry và ba chỉ số giám sát.

## 48. Gợi ý lời giải

**Bài 1.** Có concurrency vì event loop quản lý nhiều kết nối đang chờ/tiến triển xen kẽ. Không thể kết luận có 10.000 phép chạy Python đồng thời trên 10.000 lõi; event loop một thread vẫn có thể xử lý nhiều công việc I/O.

**Bài 2.** Không. Gọi async function tạo coroutine object; cần await hoặc lên lịch phù hợp để thực thi. Nếu bỏ quên có thể có cảnh báo và công việc không diễn ra.

**Bài 3.** Nối tiếp lý tưởng khoảng **1 giây**; gather khoảng **0,5 giây** nếu các timer độc lập cùng tiến triển. Scheduler, overhead và tải máy có thể làm thời gian khác.

**Bài 4.** time.sleep chặn OS thread chạy event loop, khiến các Task khác không tiến triển trên thread đó. Dùng **await asyncio.sleep(2)** để coroutine tạm chờ timer.

**Bài 5.** Không nên chạy trực tiếp khi phục vụ request vì chặn loop. Có thể dùng **process pool hoặc worker riêng**, cải thiện thuật toán hoặc thư viện native; giới hạn số job CPU-bound và kích thước payload.

**Bài 6.** Task có thể bị hủy khi scope/server dừng, hoặc exception không được thu thập. Response có thể trả thành công dù ghi DB chưa xong; cần scope quản lý task hoặc chuyển ownership vào queue/outbox bền vững theo chính sách.

**Bài 7.** gather mặc định gom kết quả và có quy tắc truyền exception riêng; khi một awaitable lỗi, nó không tự bảo đảm hủy mọi sibling như TaskGroup. TaskGroup quản lý vòng đời task trong scope và xử lý hủy task còn lại theo hợp đồng khi một child lỗi không phải hủy.

**Bài 8.** Không. Server có thể đã xử lý thanh toán dù caller hết timeout. Cần **idempotency key**, truy vấn trạng thái authoritative và retry có giới hạn theo hợp đồng.

**Bài 9.** Không. Semaphore(10) giới hạn số permit, **không giới hạn 1.000.000 Task đã được tạo**. Dùng worker cố định và queue hữu hạn hoặc lazy scheduling.

**Bài 10.** await queue.put có thể **tạm dừng** tới khi có chỗ trống. Nếu không có consumer hoặc bị lỗi, nó có thể chờ lâu; cần xử lý timeout/cancellation theo yêu cầu.

**Bài 11.** queue.join có thể chờ mãi vì unfinished task count không về 0. Cần **task_done đúng một lần cho mỗi item được get thành công**, thường trong finally, và chính sách báo lỗi/retry độc lập với việc đánh dấu hoàn tất của queue.

**Bài 12.** Chênh lệch 50 jobs/s trong 120 giây → khoảng **6000 item** tồn đọng theo mô hình tốc độ không đổi, chưa tính thay đổi tải và overhead.

**Bài 13.** \(L=250\times0.12=30\) requests trung bình trong hệ thống, theo Little's Law và giả định ổn định.

**Bài 14.** Với \(\lambda=80\), \(W=1/(100-80)=0.05\) s; với 99, \(W=1\) s. M/M/1 đòi mô hình đến/phục vụ cụ thể, một server và các giả định ổn định; backend thật có nhiều worker, phân phối khác và các cơ chế bổ sung.

**Bài 15.** \(100\times50=5000\) MiB ≈ **4,88 GiB** payload. Cần giới hạn byte mỗi item, tổng byte đang queue/in-flight hoặc dùng reference/streaming thay vì giữ bytes lớn.

**Bài 16.** Ứng dụng **tiêu thụ socket buffer nhanh** nhưng lưu request vào queue trong RAM, nên cơ chế nhận TCP có thể tiếp tục cho phép gửi; queue ứng dụng mới là nơi tăng. Phải nối giới hạn queue/admission tới tốc độ đọc và xử lý.

**Bài 17.** Buffer ghi của transport/ứng dụng có thể tăng khi mạng chậm. Await drain giúp phối hợp flow control, nhưng **không phải xác nhận client đã nhận/xử lý/lưu dữ liệu**.

**Bài 18.** Không. Với 100 request/s và mỗi request mất 10 s, Little's Law trong điều kiện ổn định có thể cho khoảng **1000 request in-flight trung bình**. Cần thêm concurrency limit, connection pool và queue/admission limit.

**Bài 19.** Dễ tạo **thundering herd/retry storm**, khiến downstream quá tải hơn. Dùng exponential backoff với jitter, retry budget và tôn trọng Retry-After khi phù hợp.

**Bài 20.** Cần giới hạn payload, admission ở ingress, bounded queue hoặc broker có quota/dung lượng bền vững, worker count phù hợp CPU/RAM và pool DB giới hạn. Lưu bài nộp cùng metadata/outbox qua transaction trước khi xác nhận, xử lý job bằng retry/idempotency/version và dead-letter khi cần. Theo dõi **backlog depth/age, tốc độ hoàn tất so với đến, p95/p99 thời gian có kết quả**; cũng nên theo dõi memory, reject và retry. Với tốc độ đến 500 > xử lý 300 lâu dài, **phải tăng năng lực, điều tiết nguồn hoặc chấp nhận SLA/backlog**, không thể giữ queue hữu hạn và nhận vô hạn mọi job mãi mãi.

## 49. Checklist tự đánh giá trước khi triển khai

### Mô hình thực thi

- [ ] Có phân biệt concurrency, parallelism và asynchronous I/O?
- [ ] Có biết coroutine chỉ chạy khi được await/lên lịch phù hợp?
- [ ] Có điểm await thực sự cho các tác vụ đang chờ?
- [ ] Có blocking call nào đang giữ event loop?
- [ ] Có tách CPU-bound workload ra khỏi đường I/O của event loop khi cần?

### Vòng đời task

- [ ] Mỗi Task có chủ sở hữu chịu trách nhiệm chờ, hủy và ghi nhận lỗi?
- [ ] Có chính sách khi một child task thất bại?
- [ ] Có deadline tổng và timeout phù hợp?
- [ ] Có cho phép cancellation được truyền qua khi cần?
- [ ] Có cleanup cho connection/transaction và trạng thái dang dở?
- [ ] Có graceful shutdown và phục hồi khi process bị kill?

### Backpressure và bộ nhớ

- [ ] Queue có giới hạn số item hoặc byte không?
- [ ] Có tạo số Task lớn hơn giới hạn tác vụ thực thi không?
- [ ] Có giới hạn payload và response buffer?
- [ ] Có giới hạn in-flight requests và connection pool?
- [ ] Khi queue đầy, upstream có **thật sự** bị chậm/từ chối?
- [ ] Có chính sách cho nguồn dữ liệu không thể dừng?
- [ ] Có bảo vệ cả queue trong RAM lẫn backlog bền vững?
- [ ] Có tránh nuốt QueueFull hoặc bỏ item không có hợp đồng?

### Mạng và database

- [ ] Có dùng drain/flow control khi stream dữ liệu lớn?
- [ ] Có biết drain không phải application acknowledgment?
- [ ] Retry có giới hạn, jitter và idempotency khi ghi?
- [ ] Cancellation có thể xảy ra sau khi server đã commit không?
- [ ] Có transactional outbox hoặc quy trình phục hồi phù hợp?
- [ ] Có bảo vệ invariant ở database khi nhiều server cùng cập nhật?

### Đo lường và thử nghiệm

- [ ] Có đo tốc độ đến và tốc độ hoàn tất?
- [ ] Có đo queue depth và oldest-item age?
- [ ] Có p50/p95/p99 latency và event loop lag?
- [ ] Có đo pool wait, memory và tỷ lệ timeout/retry?
- [ ] Có test queue đầy, worker lỗi và client hủy?
- [ ] Có stress burst và xác minh hồi phục sau khi tải giảm?
- [ ] Có chọn cơ chế phù hợp với SLA thay vì chỉ tối đa hóa throughput?

## 50. Tổng kết

**Bất đồng bộ** cho phép công việc chờ I/O tạm dừng để công việc khác tiến triển. **Event loop** là cơ chế điều phối những Task có thể chạy và những Task đang chờ sự kiện. **Coroutine**, **await**, **Task** và các công cụ như **TaskGroup** giúp biểu diễn công việc ấy, nhưng **không tự tạo song song CPU, không biến I/O blocking thành non-blocking và không thay cho việc quản lý vòng đời tác vụ**.

**Backpressure** bảo vệ hệ thống khi upstream tạo việc nhanh hơn downstream xử lý: queue hữu hạn, worker giới hạn, semaphore, flow control, rate limit, admission control hoặc load shedding có thể được phối hợp. Một Queue(maxsize) chỉ bảo vệ phần tử nằm trong chính queue; muốn giữ RAM hữu hạn phải tính cả task đã tạo, payload, bộ đệm socket, kết nối database, công việc đang xử lý và backlog bền vững.

Độ trễ không chỉ là thời gian xử lý. Khi tải gần hoặc vượt công suất, **thời gian chờ hàng đợi** và tail latency có thể tăng mạnh. Vì vậy cần theo dõi **tốc độ đến, throughput, queue depth/age, in-flight tasks, p95/p99, event loop lag và mức sử dụng tài nguyên**, rồi điều chỉnh giới hạn theo workload và SLA thực.

Cuối cùng, hãy luôn đặt câu hỏi: **“Khi downstream chậm lại hoặc ngừng hoạt động, upstream sẽ làm gì, dữ liệu đang nằm ở đâu, lượng công việc có bị chặn không, ai chịu trách nhiệm cho task bị hủy, và hệ thống có thể phục hồi mà không làm mất hoặc nhân đôi tác dụng phụ quan trọng không?”** Trả lời được những câu hỏi đó là nền tảng để xây dựng ứng dụng bất đồng bộ đúng, ổn định và có khả năng mở rộng.

