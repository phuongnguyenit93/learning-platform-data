# Đồng thời và song song giải quyết những vấn đề khác nhau

> **Chương:** Đồng thời và song song  
> **Trọng tâm:** Phân biệt *concurrency* (đồng thời) với *parallelism* (song song) bằng **mục tiêu**, **cách tiến triển công việc**, **tài nguyên thực thi** và **hệ quả về tính đúng/hiệu năng**. Liên hệ với thuật toán, bộ lập lịch hệ điều hành, luồng/tiến trình, lập trình bất đồng bộ, mạng và cơ sở dữ liệu.

Giả sử một dịch vụ quản lý thư viện cần thực hiện ba việc: đọc hồ sơ người mượn từ cơ sở dữ liệu, hỏi dịch vụ ngoài về tình trạng sách và tính phí mượn dựa trên các dữ liệu đã có. Hai việc đầu có thể mất nhiều thời gian **chờ I/O**, trong khi việc tính phí chủ yếu dùng **CPU**. Nếu cứ chờ từng yêu cầu mạng xong mới bắt đầu yêu cầu tiếp theo, ứng dụng có thể để CPU rảnh dù vẫn còn công việc cần tiến hành. Nhưng nếu thuật toán tính báo cáo có hàng triệu phép toán, chỉ “đổi qua đổi lại” các tác vụ trên một lõi CPU không tự khiến số phép toán hoàn tất nhanh hơn.

Đây là khác biệt nền tảng:

- **Đồng thời (*concurrency*)** quan tâm đến **cách tổ chức nhiều công việc cùng tồn tại và cùng có tiến triển** trong một khoảng thời gian, kể cả khi chúng được thực thi xen kẽ trên một lõi.
- **Song song (*parallelism*)** quan tâm đến **việc nhiều công việc thực sự được thực thi cùng một thời điểm**, chẳng hạn trên nhiều lõi CPU, đơn vị tính toán GPU hoặc máy khác nhau.

Một chương trình có thể **đồng thời mà không song song**, **song song và đồng thời**, hoặc thực hiện tuần tự. Hiểu đúng hai khái niệm giúp chọn mô hình thực thi phù hợp và tránh nghĩ rằng “tạo nhiều thread” luôn làm phần mềm nhanh hơn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa rõ *concurrency*, *parallelism*, *sequential execution* và *asynchrony* mà không đánh đồng chúng.
2. Đọc sơ đồ trục thời gian để nhận ra **xen kẽ trên một lõi** và **chồng lấn thật trên nhiều đơn vị thực thi**.
3. Phân biệt mục tiêu **duy trì khả năng phản hồi, che giấu thời gian chờ** với mục tiêu **tăng thông lượng tính toán hoặc giảm thời gian hoàn tất một tác vụ có thể chia nhỏ**.
4. Giải thích vai trò của **task, thread, process, coroutine, event loop**, bộ lập lịch và số lõi CPU.
5. Chọn cách tiếp cận thích hợp cho tác vụ **I/O-bound**, **CPU-bound** và tác vụ hỗn hợp.
6. Hiểu vì sao **có nhiều tác vụ chưa hoàn tất** khác với **có nhiều đoạn mã đang chạy cùng lúc**.
7. Phân tích race condition, atomicity, lock, deadlock, starvation, fairness và tính đúng của trạng thái dùng chung.
8. Mô tả mô hình dữ liệu bất biến, message passing, producer–consumer và backpressure.
9. Phân biệt sự thuận tiện của `async/await` với khả năng chạy song song trên nhiều lõi; biết giới hạn và giả định của Python/CPython.
10. Ước tính tác động của phần tuần tự, overhead và mức độ tranh chấp bằng **định luật Amdahl** và các chỉ số độ trễ/thông lượng.
11. Thiết kế luồng xử lý request mạng và giao dịch cơ sở dữ liệu để **tận dụng đồng thời mà vẫn bảo vệ bất biến nghiệp vụ**.
12. Đề xuất kiểm thử và đo đạc có thể tái hiện, thay vì chỉ dựa vào `sleep` và một lần đo thời gian may rủi.

## 2. Định nghĩa chính xác: xen kẽ và thực sự cùng chạy

Xét hai tác vụ độc lập:

- A: tính tổng trong một danh sách.
- B: đọc và phân tích một báo cáo.

### 2.1. Thực thi tuần tự

Một chương trình có thể chạy A xong rồi mới chạy B:

```text
Trục thời gian  -------------------------------------------->
Một lõi CPU     [ A A A A A ][ B B B B B ]
```

Không có sự chồng lấn nào giữa hai tác vụ. Việc B phải chờ A có thể hợp lý khi B phụ thuộc vào kết quả của A, nhưng có thể lãng phí nếu hai tác vụ hoàn toàn độc lập và A còn phải chờ I/O.

### 2.2. Đồng thời bằng xen kẽ trên một lõi

```text
Trục thời gian  -------------------------------------------->
Một lõi CPU     [ A A ][ B B ][ A A ][ B B ][ A ][ B ]

Đoạn đang chạy:       A      B      A      B     A    B
```

Tại mỗi khoảnh khắc trong sơ đồ, một lõi chỉ thực thi **một đoạn công việc**; scheduler hoặc runtime **luân phiên** A và B. Cả hai có tiến triển qua cùng một khoảng thời gian, nhưng **không có hai đoạn A/B thực thi đồng thời trên lõi duy nhất ấy**.

Đây là **concurrency không có parallelism** theo nghĩa thực thi tại cùng một thời điểm.

### 2.3. Song song trên hai lõi

```text
Trục thời gian  -------------------------------------------->
Lõi CPU 0       [ A A A A A A A A ]
Lõi CPU 1       [ B B B B B B B B ]
                  ^ ^ ^ ^ ^ ^ ^ ^
                  Nhiều đoạn cùng thời điểm
```

Ở đây A và B thực sự có thể chạy cùng lúc trên hai lõi. Việc có hai lõi **cho phép** parallelism, nhưng tốc độ thực tế còn phụ thuộc dữ liệu, bộ nhớ, quyền truy cập tài nguyên và hệ điều hành.

### 2.4. Đồng thời và song song không phải hai lựa chọn loại trừ

Một server có thể giữ hàng nghìn kết nối mạng **đồng thời** bằng event loop, trong khi nhiều worker process xử lý những công việc tính toán **song song** trên các lõi khác nhau.

Có thể xem hai câu hỏi độc lập:

| Câu hỏi | Thuộc khái niệm |
| --- | --- |
| Chúng ta quản lý được nhiều công việc đang tiến triển không? | **Concurrency**. |
| Những công việc nào thật sự đang được thực thi cùng thời điểm? | **Parallelism**. |
| Khi một việc chờ I/O, việc khác có thể tiến hành không? | Khả năng **che giấu thời gian chờ**, thường là mục tiêu concurrency. |
| Có thể dùng thêm lõi để xử lý nhiều phép tính hơn không? | Khả năng **tăng năng lực tính toán**, thường là mục tiêu parallelism. |

### 2.5. “Cùng lúc” phải gắn với tầng quan sát

Hai thao tác có thể **cùng đang chờ kết quả I/O** mà không có hai luồng mã người dùng đang chạy. Thiết bị mạng, ổ lưu trữ và CPU có thể xử lý các phần công việc **chồng lấn trên những đơn vị phần cứng khác nhau**. Vì thế nên nói rõ ta đang hỏi “các phép tính trên CPU có chạy song song?” hay “nhiều hoạt động hệ thống có chồng lấn thời gian?”.

Trong bài, **parallelism tính toán** chỉ việc nhiều đơn vị thực thi thực sự tiến hành công việc cùng một thời điểm; **concurrency** là cách tổ chức những hoạt động có thể ở trạng thái chạy, sẵn sàng hoặc chờ.

## 3. Hai vấn đề cần giải quyết khác nhau

### 3.1. Concurrency: không lãng phí thời gian chờ và giữ ứng dụng phản hồi

Giả sử một tác vụ:

1. Gửi truy vấn DB.
2. Chờ DB trả kết quả.
3. Tiếp tục xử lý.

Trong bước 2, CPU của ứng dụng có thể chưa có phép tính nào cần làm cho tác vụ đó. Nếu chương trình biết **tạm dừng công việc đang chờ** và chạy việc khác, CPU và luồng xử lý có thể được sử dụng hiệu quả hơn.

Ví dụ ba yêu cầu độc lập mất 100 ms, 150 ms và 120 ms chủ yếu do chờ mạng. Nếu khởi động và chờ lần lượt, thời gian hoàn tất gần **370 ms cộng overhead**; nếu có cơ chế chờ chồng lấn, thời gian có thể tiến gần **150 ms cộng overhead**. Đây là minh họa lý tưởng, không phải cam kết tốc độ cho mọi mạng hay server.

**Mục tiêu ưu tiên:** throughput của hệ phục vụ nhiều yêu cầu, thời gian phản hồi dưới tải, khả năng tiếp nhận công việc khác khi một tác vụ chờ.

### 3.2. Parallelism: rút ngắn khối lượng tính toán có thể chia

Giả sử cần mã hóa một tập dữ liệu lớn thành các phần độc lập hoặc tính tổng nhiều khối dữ liệu. Nếu có bốn lõi và thuật toán cho phép chia việc, bốn worker có thể **tính cùng lúc** trên nhiều lõi.

Lý tưởng hóa: 4 giây CPU cho một công việc chia đều thành bốn phần độc lập có thể tiến gần 1 giây trên bốn lõi, **nhưng thực tế luôn có chi phí** như chia/gộp kết quả, lập lịch, truyền dữ liệu và giới hạn băng thông bộ nhớ.

**Mục tiêu ưu tiên:** rút ngắn thời gian hoàn tất tính toán hoặc tăng số phép tính xử lý được mỗi đơn vị thời gian.

### 3.3. Vấn đề nào không được giải quyết tự động?

| Kỳ vọng sai | Lý do |
| --- | --- |
| “Có concurrency thì mọi phép tính nhanh hơn.” | Trên một lõi, nhiều tác vụ CPU-bound chỉ chia sẻ cùng năng lực tính toán và còn có overhead. |
| “Có parallelism thì luôn giảm thời gian chờ I/O.” | Có thêm worker vẫn có thể cùng kẹt ở một DB pool hoặc cùng một tài nguyên mạng nghẽn. |
| “Chạy nhiều thứ cùng lúc sẽ đúng kết quả.” | Chia sẻ trạng thái có thể gây race, mất cập nhật hoặc vi phạm thứ tự nghiệp vụ. |
| “Tăng số worker không giới hạn.” | Lõi, RAM, connection pool, khóa và thiết bị đều hữu hạn; quá tải có thể làm chậm hơn. |

## 4. Ba phép thử để phân biệt một thiết kế

### 4.1. Hỏi “có nhiều tác vụ sống cùng lúc không?”

Một server giữ 2.000 request đang chờ kết quả DB có **2.000 công việc tồn tại đồng thời**, nhưng không cần 2.000 thread CPU đang chạy. Một số có thể ngủ, một số nằm trong hàng đợi.

Đếm **số task chưa hoàn thành** không đo trực tiếp parallelism.

### 4.2. Hỏi “có hai đơn vị thực thi CPU đồng thời không?”

Nếu hai worker process thực sự đang thực thi lệnh trên hai lõi riêng, chúng có **parallelism**. Nhưng nếu một CPU lõi duy nhất luân phiên giữa chúng, chỉ có concurrency theo nghĩa xen kẽ.

Số thread/process được tạo **không chứng minh** chúng chạy cùng thời điểm; cần xét số lõi được phép dùng, điều phối thực tế và trạng thái runnable/blocking.

### 4.3. Hỏi “có quan hệ phụ thuộc giữa các bước không?”

Nếu B cần kết quả A:

```text
A: xác thực request ---> B: tính phí ---> C: ghi DB
```

Thường không thể đưa B chạy hoàn toàn trước khi A có kết quả mà vẫn giữ đúng nghiệp vụ. Tạo thêm worker không loại bỏ **phụ thuộc dữ liệu**.

Ngược lại hai truy vấn độc lập:

```text
       +--> lấy hồ sơ người dùng ------+
Start -|                              +--> tổng hợp
       +--> lấy danh mục sách --------+
```

có thể khởi động đồng thời, sau đó chỉ tổng hợp khi cả hai hoàn tất. **Sơ đồ phụ thuộc** cho biết phần nào có thể chồng lấn và phần nào phải nối tiếp.

## 5. Tác vụ, luồng, tiến trình và lõi CPU

Một trong những nguyên nhân nhầm lẫn là coi mọi “worker” hay “task” là một CPU riêng.

### 5.1. Task: đơn vị công việc ở mức logic

Một **task** có thể là “xử lý request”, “tính tổng một khối dữ liệu” hoặc “chờ gói tin”. Tùy framework, task có thể được biểu diễn bằng coroutine, future, job, message hoặc hàm đặt vào queue.

Task **không bắt buộc** có thread riêng.

### 5.2. Thread: ngữ cảnh thực thi và bộ lập lịch

Một **thread** có ngăn xếp và trạng thái thực thi riêng, thường được hệ điều hành lập lịch. Các thread trong cùng tiến trình thường chia sẻ không gian địa chỉ và nhiều tài nguyên.

Điều đó thuận tiện để trao đổi dữ liệu, nhưng cũng tạo nguy cơ **cùng sửa một object** không được bảo vệ.

### 5.3. Process: không gian thực thi với ranh giới tài nguyên

Một **process** thường có không gian địa chỉ ảo riêng và những tài nguyên do OS quản lý. Các process có thể chạy song song trên nhiều lõi, nhưng muốn chia sẻ dữ liệu cần cơ chế như pipe, socket, shared memory hoặc IPC khác.

**Process isolation** có thể giảm lỗi sửa bộ nhớ chéo ngoài ý muốn nhưng **không tự** làm các cập nhật DB hay dữ liệu dùng chung trở nên nhất quán.

### 5.4. CPU core: nguồn lực thực sự thực thi lệnh

Một lõi CPU có khả năng thực hiện lệnh của task đang được lập lịch. CPU hiện đại có thể có nhiều lõi và *hardware threads* (SMT). Hai hardware threads cùng một lõi có thể có các luồng lệnh chồng lấn ở mức phần cứng nhưng **chia sẻ nhiều tài nguyên**; hiệu năng không nhất thiết bằng hai lõi vật lý độc lập.

Không nên dùng số **logical CPUs** như một cam kết tốc độ tuyến tính.

### 5.5. Coroutine: điểm tạm dừng do runtime điều phối

Một **coroutine** có thể tạm dừng, nhường quyền và tiếp tục ở những điểm được mô hình ngôn ngữ/runtime cho phép. Trong một event loop một thread, nhiều coroutine tiến triển **đồng thời** nhưng chỉ một đoạn mã Python trong thread đó được thực thi tại mỗi thời điểm.

Nhiều coroutine không mặc nhiên là nhiều thread, cũng không mặc nhiên là nhiều lõi.

### 5.6. So sánh nhanh

| Đơn vị | Ai thường điều phối? | Tách bộ nhớ/điểm chia sẻ | Dùng để làm gì? |
| --- | --- | --- | --- |
| Task/job logic | Runtime, queue hoặc ứng dụng. | Phụ thuộc cách triển khai. | Mô tả công việc, phụ thuộc, ưu tiên. |
| Thread | Bộ lập lịch OS (với thread OS). | Thường chia sẻ address space của process. | Chồng lấn I/O, và có thể song song CPU tùy runtime/lõi. |
| Process | OS scheduler. | Thường address space riêng. | Cô lập, chạy CPU trên nhiều lõi, dịch vụ riêng. |
| Coroutine | Event loop/runtime. | Thường chia sẻ state của process/thread chạy nó. | Nhiều việc chờ I/O với ít thread. |
| CPU core | Phần cứng + OS scheduler. | Cấp tài nguyên thực thi vật lý. | Thực hiện lệnh; hỗ trợ parallelism. |

## 6. Bộ lập lịch: ai thực sự được chạy?

Trong hệ điều hành đa nhiệm, một task có thể ở các trạng thái khái quát:

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: scheduler chọn
    Running --> Ready: bị preempt hoặc nhường
    Running --> Waiting: chờ I/O, khóa, timer
    Waiting --> Ready: điều kiện đã sẵn sàng
    Running --> Done: hoàn tất
    Done --> [*]
```

### 6.1. Ready không có nghĩa Running

Một task đã nhận được dữ liệu mạng và trở thành **ready/runnable** có thể vẫn phải chờ vì số lõi bận hoặc chính sách ưu tiên. Thời gian task chờ trong run queue góp phần vào **độ trễ lập lịch**, dù I/O đã hoàn tất.

### 6.2. Preemptive và cooperative scheduling

- **Preemptive:** hệ thống có thể thu hồi CPU từ một task tại các điểm cho phép theo chính sách OS, không cần task tự gọi hàm nhường.
- **Cooperative:** task tự nhường tại những điểm đã định, ví dụ nhiều mô hình coroutine khi `await` một operation chưa hoàn tất.

Không nên nói mọi event loop là “cooperative và không bao giờ bị preempt”: thread đang chạy event loop vẫn có thể bị **OS preempt**, nhưng việc chuyển giữa các coroutine trong event loop thường theo **các điểm nhường của runtime**.

### 6.3. Context switch có chi phí

Khi chuyển task, hệ thống có thể cần lưu/khôi phục thanh ghi, thay đổi stack, chọn address space và chịu chi phí cache/TLB khác nhau. Với coroutine trong một thread, việc chuyển thường nhẹ hơn context switch process/OS thread trong một số trường hợp, nhưng vẫn có overhead.

**Tạo nhiều đơn vị thực thi không miễn phí.** Nếu một triệu task liên tục nhường mà không làm công việc hữu ích, scheduling overhead có thể chi phối chương trình.

### 6.4. CPU-bound và I/O-bound có hành vi khác

- Tác vụ **CPU-bound** dùng phần lớn thời gian làm tính toán; giới hạn chính có thể là năng lực CPU, cache/bộ nhớ và thuật toán.
- Tác vụ **I/O-bound** dành nhiều thời gian chờ mạng, đĩa, DB hoặc tài nguyên khác; concurrency có thể giúp che giấu thời gian chờ bằng việc chạy tác vụ khác.

Đây là mô tả theo **tải đang đo**, không phải nhãn vĩnh viễn của một hàm. Một tác vụ đọc dữ liệu rồi giải mã/đếm thống kê có thể có **cả pha I/O-bound và pha CPU-bound**.

## 7. Bắt đầu từ phép đo tuần tự

Trước khi triển khai concurrency/parallelism, ta cần một **đường cơ sở** (*baseline*) dễ hiểu.

### 7.1. Ví dụ ba thao tác phải chờ

```python
from time import sleep


def fake_remote_lookup(item: str) -> str:
    sleep(0.1)  # Chỉ mô phỏng thời gian chờ, không gọi mạng thật.
    return f"OK:{item}"


def sequential() -> list[str]:
    return [
        fake_remote_lookup("BOOK"),
        fake_remote_lookup("USER"),
        fake_remote_lookup("FEE"),
    ]


assert sequential() == ["OK:BOOK", "OK:USER", "OK:FEE"]
```

Ba lời gọi xảy ra tuần tự, nên tổng thời gian mô phỏng có thành phần chờ gần \(3\times0{,}1\) giây, cộng overhead. `sleep` chỉ minh họa **một tác vụ chờ mà CPU có thể nhường**; nó **không** mô phỏng đầy đủ DNS, độ trễ mạng, connection pool, retry hay quá tải server.

### 7.2. Vì sao baseline quan trọng?

Khi thêm concurrent workers, ít nhất phải trả lời:

- Kết quả có còn đúng và có giữ thứ tự cần thiết không?
- Những thao tác nào thật sự **độc lập**?
- Thời gian nào là CPU, thời gian nào là I/O/đợi khóa?
- Overhead tạo worker hoặc điều phối có đáng kể không?
- Hệ thống ngoài có cho phép nhiều yêu cầu đồng thời không?

Không đo baseline rất dễ “tối ưu” một đoạn ngắn mà làm toàn hệ thống chậm đi.

## 8. Thread để chồng lấn nhiều công việc chờ I/O

Trong Python có thể dùng `concurrent.futures.ThreadPoolExecutor` để thực hiện nhiều lời gọi chờ độc lập qua một nhóm thread.

### 8.1. Cùng bài toán bằng thread pool

```python
from concurrent.futures import ThreadPoolExecutor
from time import sleep


def fake_remote_lookup(item: str) -> str:
    sleep(0.1)
    return f"OK:{item}"


def concurrent_requests() -> list[str]:
    items = ["BOOK", "USER", "FEE"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(fake_remote_lookup, items))


assert concurrent_requests() == ["OK:BOOK", "OK:USER", "OK:FEE"]
```

Các tác vụ chờ có thể **chồng lấn**, vì một thread đang sleep/chờ I/O không cần chiếm hết CPU. Trong điều kiện mô phỏng, tổng thời gian có thể gần lần chờ dài nhất thay vì tổng của cả ba.

Lưu ý `pool.map` **trả kết quả theo thứ tự input** trong ví dụ, không phải “ai xong trước trả trước”. Thứ tự **thực thi và hoàn tất nội bộ** có thể khác thứ tự danh sách kết quả.

### 8.2. Khi nào thread phù hợp?

- Lời gọi thư viện hiện có là **blocking** và được thiết kế thread-safe theo yêu cầu.
- Có nhiều yêu cầu I/O độc lập có thể chờ song song.
- Số worker được giới hạn theo tài nguyên và khả năng hệ thống ngoài.
- Mã cần dùng chung một số dữ liệu trong tiến trình và có cơ chế đồng bộ rõ ràng.

Không nên tạo **một thread vô hạn cho mọi request**. Mỗi thread có stack, scheduler overhead và một phần tài nguyên; quá nhiều thread có thể tạo contention, context switching và hết bộ nhớ.

### 8.3. Một lỗi về shared mutable state

```python
from concurrent.futures import ThreadPoolExecutor

items: list[str] = []


def record(value: str) -> None:
    items.append(value)


with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(record, ("A", "B", "C")))
```

Không nên từ đoạn này suy ra thứ tự `items` luôn là `["A","B","C"]`. Các worker có thể chạy khác thứ tự; `pool.map` giữ thứ tự **kết quả**, không cam kết thứ tự **tác dụng phụ trên list chung**. Ngay cả khi một thao tác riêng lẻ có vẻ “an toàn” trong một implementation, các **bất biến gồm nhiều bước** vẫn có thể không an toàn.

Nếu ứng dụng cần thứ tự theo input, cách dễ suy luận hơn là **trả kết quả từ từng task**, rồi để thread điều phối tập hợp theo thứ tự đã chọn.

### 8.4. Thread không tự giải quyết việc đọc/ghi cùng tài nguyên

Nếu cả ba worker cập nhật cùng một biến tồn kho hoặc ghi vào cùng một transaction, cần thiết kế đồng bộ và quyền sở hữu. Chồng lấn thời gian chờ **khác** việc được phép sửa dữ liệu dùng chung tùy ý.

## 9. Process để dùng nhiều lõi cho tính toán

Khi tác vụ chủ yếu tiêu thụ CPU và có thể chia thành nhiều khối độc lập, có thể dùng **nhiều process** với `ProcessPoolExecutor`.

### 9.1. Một tác vụ CPU-bound đơn giản

```python
def sum_squares(start: int, stop: int) -> int:
    return sum(i * i for i in range(start, stop))


assert sum_squares(0, 4) == 14
```

Với nhiều khối không chồng lấn, ta có đẳng thức:

\[
\sum_{i=0}^{N-1} i^2
=\sum_{k=0}^{p-1}\ \sum_{i=b_k}^{b_{k+1}-1} i^2,
\]

với các mốc \(0=b_0<b_1<\cdots<b_p=N\).

Tức là có thể tính tổng từng khối rồi **gộp** bằng phép cộng số nguyên.

### 9.2. Chương trình dùng process pool

```python
from concurrent.futures import ProcessPoolExecutor


def sum_squares(start: int, stop: int) -> int:
    return sum(i * i for i in range(start, stop))


def parallel_sum_squares(n: int, workers: int = 4) -> int:
    if n < 0 or workers < 1:
        raise ValueError("n phải không âm và workers phải dương")

    bounds = [(n * i) // workers for i in range(workers + 1)]
    chunks = [
        (bounds[i], bounds[i + 1])
        for i in range(workers)
    ]

    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(sum_squares, start, stop)
            for start, stop in chunks
        ]
        return sum(future.result() for future in futures)


if __name__ == "__main__":
    assert parallel_sum_squares(1000, 4) == sum_squares(0, 1000)
```

Với Python chạy trên hệ dùng cơ chế khởi tạo process cần import module, hãy đặt các hàm worker **ở cấp module** và có guard `if __name__ == "__main__":` như ví dụ. Bài toán thật còn có thể bị hạn chế bởi khả năng pickle/serializable của dữ liệu, cách khởi động process và môi trường thực thi.

### 9.3. Vì sao đây là parallelism?

Khi OS cấp CPU cho các process trên nhiều lõi, những khối có thể được tính **cùng thời điểm**. Mỗi process có bộ nhớ riêng theo mô hình thông thường, nên không mặc nhiên sửa cùng một list Python của process cha.

Tuy nhiên, **tạo process không chứng minh** chương trình sẽ nhanh hơn. Nếu `n=1000` quá nhỏ, thời gian tạo pool và truyền công việc có thể lớn hơn thời gian tính toán.

### 9.4. Chi phí chuyển và gộp dữ liệu

Nếu một bài toán cần gửi danh sách nhiều gigabyte sang từng worker rồi nhận lại dữ liệu lớn, chi phí serialization, IPC, copy và bộ nhớ có thể xóa sạch lợi ích CPU song song. Cần cân nhắc **đưa dữ liệu tới nơi tính toán**, shared memory hoặc cấu trúc chia việc khác khi phù hợp.

Trong trường hợp ví dụ, chỉ truyền **hai số nguyên mốc khối** rồi trả về một số nguyên, nên payload IPC nhỏ.

### 9.5. Task phụ thuộc nhau không thể tự song song

Nếu mỗi bước tính cần kết quả bước trước (ví dụ giải một quan hệ truy hồi tuần tự không có thuật toán tách phù hợp), chia thành nhiều process không tự làm độc lập các bước ấy. Phải tìm **cấu trúc thuật toán có thể chia** trước khi chọn số process.

## 10. Python, GIL và giới hạn suy luận từ tên “thread”

Một ngộ nhận phổ biến là:

> “Python có thread nên mọi Python code CPU-bound luôn chạy song song trên các lõi.”

Trong **các bản CPython dùng Global Interpreter Lock (GIL) thông thường**, tại một thời điểm một interpreter thường bị giới hạn về việc thực thi **Python bytecode** bởi nhiều thread. Vì vậy nhiều thread tính toán Python thuần thường **không tăng tốc tuyến tính** cho một công việc CPU-bound.

Nhưng cần phân biệt:

1. **I/O-bound threads** vẫn có thể giúp, vì các thao tác chờ có thể nhường GIL.
2. Một số thư viện **mã native** giải phóng GIL khi làm tính toán/đợi, có thể cho parallelism ở phần native.
3. Các bản CPython hiện đại có **biến thể free-threaded** và các thay đổi runtime liên quan; khả năng chạy song song Python threads tùy **phiên bản, cách build, extension và cấu hình**. Không được tuyên bố “mọi Python từ trước tới nay chỉ chạy một thread” hoặc “mọi bản Python hiện tại đều không có GIL”.
4. Các triển khai Python khác như PyPy/Jython/IronPython có quy tắc runtime riêng.

### 10.1. GIL không phải khóa nghiệp vụ

Dù trong một bản CPython có GIL, đoạn **đọc–sửa–ghi** biến dùng chung có thể cần phối hợp. GIL không thay thế lock của ứng dụng và không phải đặc tả rằng mọi nhóm phép toán Python đều atomic hoặc thứ tự giữa các thread được bảo đảm.

Ngược lại, dùng process để có parallelism CPU cũng không tự bảo vệ **cơ sở dữ liệu**: các process khác nhau vẫn có thể cùng tạo hai phiếu mượn cho một bản sách.

### 10.2. Chọn theo bottleneck được đo

| Đặc điểm workload | Công cụ đáng cân nhắc | Cần xác minh |
| --- | --- | --- |
| Nhiều lời gọi blocking I/O độc lập. | Thread pool. | Thread-safety, pool/timeout và giới hạn server. |
| Nhiều I/O có API async và ít CPU giữa hai lần chờ. | Event loop + coroutine. | Không vô tình chặn loop, lifecycle và cancellation. |
| Tính toán Python thuần nặng trên CPython có GIL. | Process pool hoặc thư viện native thích hợp. | Overhead IPC, dữ liệu gửi, số lõi thực được cấp. |
| Native computation giải phóng GIL hoặc free-threaded runtime. | Thread parallelism có thể có ích. | Chính xác extension/build, race và benchmark. |
| Nhiều máy cần phối hợp. | Phân tán công việc. | Mạng, lỗi từng phần, retry, nhất quán dữ liệu. |

## 11. `asyncio`: nhiều việc chờ bằng coroutine

Một event loop có thể quản lý nhiều việc **đồng thời** trong một thread mà không cần tạo thread riêng cho từng request.

### 11.1. Hai lời gọi `await` tuần tự

```python
import asyncio


async def fake_fetch(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"OK:{name}"


async def sequential_async() -> list[str]:
    a = await fake_fetch("BOOK", 0.1)
    b = await fake_fetch("USER", 0.1)
    return [a, b]


if __name__ == "__main__":
    assert asyncio.run(sequential_async()) == ["OK:BOOK", "OK:USER"]
```

Chỉ vì hàm được viết `async def` **không có nghĩa** hai lời gọi `await` trên tự chồng lấn: lời gọi thứ hai chỉ bắt đầu sau khi lời gọi thứ nhất trả về kết quả.

### 11.2. Khởi động hai công việc trước khi chờ kết quả

```python
import asyncio


async def fake_fetch(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"OK:{name}"


async def concurrent_async() -> list[str]:
    return list(await asyncio.gather(
        fake_fetch("BOOK", 0.1),
        fake_fetch("USER", 0.1),
    ))


if __name__ == "__main__":
    assert asyncio.run(concurrent_async()) == ["OK:BOOK", "OK:USER"]
```

`gather` điều phối hai coroutine cùng tiến triển; thời gian chờ từ hai `sleep` có thể chồng lấn. Trong mô hình một loop một thread, điều đó **không chứng minh** hai đoạn mã Python thực sự tính toán trên hai lõi cùng lúc.

### 11.3. `await` là điểm nhường có điều kiện

Khi `await` chờ một đối tượng chưa hoàn tất, coroutine có thể tạm dừng để loop chạy công việc khác. Nếu awaited operation đã có kết quả ngay, `await` không nhất thiết nhường quyền theo cùng cách.

Đừng coi mỗi `await` tương đương “OS context switch” hoặc “hardware interrupt”. Đây là cơ chế điều phối của **runtime async**, có thể dựa vào nhiều API I/O, timer và hàng đợi bên dưới.

### 11.4. `asyncio.sleep` chỉ là mô phỏng I/O

Trong ví dụ, `asyncio.sleep` minh họa sự chờ không chặn event loop. Một client HTTP/DB thực tế cần thư viện **có API bất đồng bộ phù hợp**; bọc một hàm blocking như `time.sleep` trong `async def` không tự biến nó thành nonblocking.

### 11.5. Kết quả theo input hay theo thứ tự hoàn thành?

`asyncio.gather` giữ kết quả theo **thứ tự các awaitables được truyền vào** trong ví dụ, không phải thứ tự tác vụ hoàn tất. Nếu muốn phản ứng với kết quả đến trước, có những API/kiến trúc theo **completion order**; cần xét cancellation và cleanup trước khi dùng.

## 12. Một callback chặn event loop làm hỏng lợi thế concurrency

```python
import asyncio
import time


async def bad_wait() -> None:
    time.sleep(0.2)  # Chặn thread đang chạy event loop.


async def good_wait() -> None:
    await asyncio.sleep(0.2)  # Nhường loop trong lúc chờ timer.
```

Hai đoạn trên đều được định nghĩa bằng `async def`, nhưng **cách chúng chờ hoàn toàn khác nhau**:

- `time.sleep` chặn thread gọi trong thời gian sleep; các coroutine khác cùng loop không được tiến hành trên thread đó.
- `await asyncio.sleep` cho phép loop điều phối việc khác trong lúc đợi.

### 12.1. Tác vụ CPU-bound cũng có thể chặn loop

```python
async def cpu_heavy(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total
```

Vì vòng lặp không có điểm nhường thích hợp, nó có thể giữ event loop bận cho đến khi hoàn tất. Thêm `async` vào chữ ký **không làm thuật toán chạy song song**.

Có thể đưa phần tính toán nặng sang process pool hoặc worker thích hợp, hoặc chia nhỏ việc có tính toán ngắn xen kẽ các điểm nhường **nếu** điều đó đáp ứng deadline và hiệu năng.

### 12.2. Chia nhỏ để phản hồi khác với tăng tốc CPU

Nếu một phép tính dài được chia thành các đoạn nhỏ, thỉnh thoảng nhường loop để UI nhận sự kiện, ứng dụng có thể **phản hồi tốt hơn**. Nhưng trên một lõi, phép tính có thể **không hoàn tất nhanh hơn** và còn có scheduling overhead.

Tính **responsive** và tính **fast completion** cần được đo tách biệt.

### 12.3. Đồng thời không đồng nghĩa an toàn dữ liệu

Ngay cả trên một event loop một thread, hai coroutine có thể xen kẽ qua `await` và tạo race đối với trạng thái mutable dùng chung:

```python
import asyncio


async def increment(shared: dict[str, int]) -> None:
    before = shared["count"]
    await asyncio.sleep(0)
    shared["count"] = before + 1


async def demo() -> int:
    shared = {"count": 0}
    await asyncio.gather(increment(shared), increment(shared))
    return shared["count"]


if __name__ == "__main__":
    assert asyncio.run(demo()) == 1  # Cố ý minh họa lost update.
```

Trong ví dụ có chủ đích, cả hai coroutine đọc `0` trước khi nhường, sau đó cùng ghi `1`. Đây là một **lịch xen kẽ có lỗi**, dù không có hai đoạn Python phải chạy cùng lúc trên hai lõi.

**Kết luận:** race condition không đòi hỏi parallel execution thực sự; **interleaving không được đồng bộ** đã đủ.

## 13. Tính đúng của chương trình concurrent: kết quả phụ thuộc lịch xen kẽ

Một chương trình tuần tự có thể được mô tả như chuỗi bước được lập trình viên xác định. Chương trình concurrent phải xét nhiều **lịch thực thi** (*interleavings/schedules*) có thể xảy ra.

Giả sử số bản sách còn lại là 1. Hai yêu cầu đều muốn mượn một bản:

```text
Request A                           Request B
--------------------------------------------------------------
đọc available = 1
                                    đọc available = 1
kiểm tra đủ hàng: đúng
                                    kiểm tra đủ hàng: đúng
ghi available = 0
                                    ghi available = 0
tạo phiếu A
                                    tạo phiếu B
```

Mỗi luồng riêng rẽ có vẻ hợp lệ, nhưng hệ thống tạo **hai phiếu** cho **một bản sách**. Đây là *race condition*: kết quả phụ thuộc vào **thứ tự thời gian và tương tác giữa các thao tác**, không chỉ đầu vào nghiệp vụ.

### 13.1. Race condition khác data race theo nghĩa kỹ thuật

- **Race condition:** hành vi sai hoặc không mong muốn phụ thuộc lịch xen kẽ/timing; có thể xảy ra trong coroutine, process, hệ phân tán hoặc thao tác DB.
- **Data race:** trong những mô hình bộ nhớ cụ thể, là việc các luồng truy cập cùng vùng nhớ không được đồng bộ phù hợp, có ít nhất một thao tác ghi. Định nghĩa chính xác phụ thuộc ngôn ngữ/bộ nhớ (ví dụ C/C++ có quy tắc rất cụ thể).

Hai khái niệm liên quan nhưng không đồng nghĩa. Hai transaction DB trong hai process có thể tạo **race condition nghiệp vụ** dù không có hai thread chia sẻ vùng nhớ heap trực tiếp.

### 13.2. Tái hiện lỗi mất cập nhật có kiểm soát bằng Barrier

Thay vì thêm `sleep` và “hy vọng” scheduler gây ra lỗi, ta ép hai thread **đọc cùng giá trị trước khi ghi**:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def demonstrate_lost_update() -> int:
    shared = {"count": 0}
    after_read = Barrier(2)

    def worker() -> None:
        old = shared["count"]
        after_read.wait()          # Cả hai thread phải đã đọc trước.
        shared["count"] = old + 1  # Cả hai cùng ghi lại 1.

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        for future in futures:
            future.result()

    return shared["count"]


assert demonstrate_lost_update() == 1
```

Ví dụ đúng với giao thức **hai worker, hai slot** và cả hai đều đến được Barrier. Không nên đặt Barrier yêu cầu hai bên trong một thread pool chỉ có `max_workers=1`: thread đầu có thể đợi mãi vì thread thứ hai không có cơ hội chạy.

### 13.3. Nhiều lần chạy thành công không chứng minh mọi lịch đều đúng

Một đoạn tăng biến có thể tình cờ trả đúng kết quả trong hàng nghìn lần thử. Nhưng nếu còn một lịch xen kẽ gây sai, lỗi vẫn tồn tại. Kiểm thử concurrent nên **điều khiển hoặc tạo áp lực lên các điểm xen kẽ quan trọng**, không dựa hoàn toàn vào “thử nhiều lần xem có hỏng không”.

### 13.4. Rủi ro thứ tự nghiệp vụ

Ngay cả khi mỗi cập nhật riêng lẻ atomic, các hành động **theo thứ tự** có thể quan trọng:

- Trừ tồn kho trước khi tạo phiếu, hoặc phải có transaction bao cả hai bước.
- Không gửi email “đặt sách thành công” trước khi commit thành công.
- Không hoàn tiền hai lần nếu message đến lặp.

Đây là vấn đề **thứ tự, ranh giới transaction và bất biến**, không chỉ bảo vệ một biến đếm.

## 14. Atomicity, vùng tới hạn và khóa

Một thao tác **atomic** được quan sát như một bước không bị xen vào ở mức mô hình đang xét. Khái niệm atomic phải gắn với **phạm vi**: atomic trong một biến CPU, trong một vùng nhớ, hay atomic cả transaction nhiều bản ghi là các bảo đảm khác nhau.

### 14.1. Vùng tới hạn (*critical section*)

Một **vùng tới hạn** là đoạn thao tác trên trạng thái dùng chung cần được phối hợp, sao cho những invariant cần thiết không bị phá bởi thực thi đồng thời.

Trong ví dụ số đếm:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import Lock


def increment_safely() -> int:
    shared = {"count": 0}
    lock = Lock()

    def worker() -> None:
        with lock:
            old = shared["count"]
            shared["count"] = old + 1

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: worker(), range(2)))

    return shared["count"]


assert increment_safely() == 2
```

`with lock` bảo vệ **cặp thao tác đọc–ghi** thành một đơn vị logic trong số các thread cùng sử dụng chính lock đó.

### 14.2. Khóa chỉ bảo vệ những người tuân thủ giao thức

Nếu một hàm cập nhật cùng biến mà **không nhận lock**, vùng dữ liệu vẫn có thể sai. Một lock ở một nơi không tự biến mọi đối tượng trong chương trình thành thread-safe.

### 14.3. Phạm vi khóa quá lớn làm mất cơ hội concurrency

```text
Thread A: acquire lock -> gọi HTTP chờ 2 giây -> cập nhật -> release
Thread B: ----------- chờ lock -------------------------> cập nhật
```

Nếu gọi mạng trong critical section không cần thiết, thread B phải chờ dù bản thân thao tác cập nhật chỉ tốn vài microsecond.

Hãy cố giữ **vùng tới hạn nhỏ nhưng đủ bảo vệ bất biến**. Không được rút ngắn đến mức phá atomicity của thao tác nghiệp vụ.

### 14.4. Không phải mọi tài nguyên đều dùng cùng Lock

- Với coroutine cùng event loop, có thể cần `asyncio.Lock`.
- Với process khác nhau, `threading.Lock` trong từng process riêng **không tự bảo vệ** bộ nhớ chung/DB giữa các process.
- Với nhiều máy, lock cục bộ hoàn toàn không đủ để bảo vệ bản ghi ở DB; cần transaction/conditional update hoặc cơ chế phối hợp phân tán tương ứng.

**Chọn cơ chế đồng bộ ở đúng phạm vi chia sẻ.**

### 14.5. Atomic increment không tự bảo vệ số dư

Giả sử một API cho phép atomic decrement. Nó có thể đảm bảo mỗi lần trừ không bị “mất cập nhật”, nhưng nếu hai request đều trừ 1 từ tồn kho 1, kết quả có thể thành -1.

Cần một thao tác **kiểm tra và cập nhật có điều kiện** được bảo vệ cùng ranh giới:

\[
\text{Nếu available}\ge\text{quantity thì trừ; ngược lại từ chối}.
\]

Với dữ liệu lưu ở DB, invariant này phải được bảo vệ bằng cơ chế mà DB thực sự bảo đảm, không chỉ bằng phép trừ atomic ở ứng dụng.

## 15. Deadlock, starvation, livelock và fairness

Concurrent design không chỉ có race condition. Các tác vụ còn có thể **không tiến triển** dù chương trình không crash.

### 15.1. Deadlock: chờ nhau thành vòng

```text
Task A: giữ lock X, chờ lock Y
Task B: giữ lock Y, chờ lock X

             A --chờ Y--> B
             ^           |
             |---chờ X---+
```

Hai task có thể không bao giờ tiếp tục nếu không có timeout, hủy hoặc can thiệp phù hợp. Một biện pháp phổ biến là quy định **thứ tự nhận khóa thống nhất**.

Ví dụ: mọi luồng muốn nhận cả X và Y phải nhận **X trước, Y sau**.

### 15.2. Starvation: một task không được phục vụ đủ

Một task ưu tiên thấp có thể chờ rất lâu nếu tác vụ ưu tiên cao liên tục đến. Ngay cả khi hệ thống vẫn tạo throughput tốt, một số request có thể không bao giờ được xử lý trong thời gian chấp nhận được.

**Fairness** là nhóm chính sách nhằm điều phối cơ hội thực thi/cấp tài nguyên hợp lý. Nó phụ thuộc yêu cầu: công bằng tuyệt đối có thể mâu thuẫn deadline thời gian thực hoặc mức ưu tiên nghiệp vụ.

### 15.3. Livelock: liên tục hoạt động nhưng không hoàn tất

Hai task phát hiện xung đột rồi đồng thời “nhường”/retry theo cùng một mẫu, liên tục lặp lại mà không có tiến triển hữu ích. Khác deadlock (không làm gì), livelock vẫn có hành động nhưng **không hoàn tất công việc**.

Trong một số bài toán có thể dùng backoff ngẫu nhiên, thứ tự ưu tiên hoặc coordinator để tránh đối đầu lặp lại.

### 15.4. Priority inversion

Task ưu tiên cao chờ lock do task ưu tiên thấp giữ; trong khi đó task ưu tiên trung bình chiếm CPU khiến task thấp không được chạy để nhả lock. Đây là **priority inversion**.

Một số hệ điều hành có cơ chế **priority inheritance** cho những loại mutex phù hợp, nhưng không có một cơ chế chung xóa mọi vấn đề về priority, lock và I/O.

### 15.5. Timeout chỉ giúp phát hiện/chấm dứt chờ có giới hạn

Thêm timeout cho một thao tác chờ có thể giúp tránh đợi vô hạn, nhưng **không tự** đưa hệ thống về trạng thái đúng. Nếu tác vụ bị hủy giữa khi đang giữ tài nguyên, phải có cleanup; nếu transaction bị hủy ở giữa, cần rollback hoặc biện pháp khôi phục theo hợp đồng.

## 16. Quyền sở hữu và trao đổi thông điệp thay cho sửa chung tùy ý

Một chiến lược giảm lỗi là **ít chia sẻ trạng thái mutable hơn**.

### 16.1. Một owner cho một phần trạng thái

Thay vì nhiều worker trực tiếp sửa danh sách đơn mượn, có thể thiết kế **một owner** tiếp nhận các thông điệp:

```text
Request A ---\
Request B ----> [Queue] ---> [Owner xử lý tuần tự] ---> [State]
Request C ---/
```

Nếu owner xử lý từng command tuần tự, những cập nhật trong phạm vi state mà owner độc quyền quản lý sẽ dễ suy luận hơn. Đây là ý tưởng gần với **actor model**, message passing hoặc event-driven state machine.

### 16.2. Message passing không có nghĩa mọi vấn đề đồng bộ biến mất

Cần thiết kế:

- Thông điệp có thể đến trễ, sai thứ tự hoặc trùng không?
- Queue có giới hạn không?
- Owner bị lỗi hoặc khởi động lại thì state được khôi phục bằng cách nào?
- Có nhiều owner cùng truy cập một DB không?
- Một hành động có I/O dài có chặn owner xử lý thông điệp khác không?

Message passing chuyển điểm phối hợp sang **giao thức và thứ tự thông điệp**; nó không xóa nhu cầu thiết kế chính xác.

### 16.3. Dữ liệu bất biến giúp chia sẻ an toàn hơn

Nếu một task trả về một tuple/bản ghi bất biến, task khác có thể dùng dữ liệu mà không lo nó bị sửa tại chỗ theo giao diện đã định. Điều này giảm một lớp race do aliasing.

Nhưng immutable object có thể chứa tham chiếu đến đối tượng mutable bên trong; ví dụ `tuple([1, 2])` chứa các phần tử số nguyên bất biến, còn `([1, 2],)` chứa một list mutable.

**Bất biến phải được hiểu ở độ sâu dữ liệu thực sự chia sẻ.**

### 16.4. Hàng đợi có một chủ sở hữu dữ liệu không phải tự đảm bảo thứ tự toàn hệ thống

Nếu có hai hàng đợi riêng cho thanh toán và gửi email, hệ thống cần xác định **quan hệ thứ tự** giữa việc commit thành công và việc phát sự kiện. Một owner nội bộ chỉ đảm bảo những gì nằm trong phạm vi giao thức nó quản lý.

## 17. Producer–consumer và backpressure

Hãy xem một luồng request vào hệ thống:

```text
Producer (HTTP/NIC) -> Queue -> Workers -> Database
```

Nếu producer tạo yêu cầu **nhanh hơn** tốc độ workers hoàn tất, độ dài queue tăng theo thời gian. Thêm concurrency có thể **tăng năng lực xử lý**, nhưng nếu vẫn nhỏ hơn tốc độ đến, hàng đợi vẫn sẽ tích tụ.

### 17.1. Queue vô hạn gây điều gì?

- Bộ nhớ cho request chờ có thể tăng.
- Độ trễ chờ tăng, dù thời gian xử lý riêng từng request không thay đổi.
- Những request quá cũ có thể đã hết timeout nhưng vẫn nằm trong queue.
- Hệ thống dưới tải có thể đột ngột thất bại vì hết bộ nhớ hoặc cạn pool.

**Backpressure** là cách báo hoặc áp giới hạn cho producer để lượng việc chờ không vượt quá khả năng tiếp nhận.

### 17.2. Một mô hình queue có sức chứa hữu hạn

```python
from queue import Queue, Full


pending: Queue[str] = Queue(maxsize=2)
pending.put_nowait("REQ-1")
pending.put_nowait("REQ-2")

try:
    pending.put_nowait("REQ-3")
except Full:
    accepted = False
else:
    accepted = True

assert accepted is False
```

Đây chỉ mô phỏng **giới hạn hàng đợi**; không có thread consumer. Trong hệ thống thật, policy khi queue đầy có thể là chờ có timeout, trả HTTP 429/503 theo hợp đồng, loại việc ưu tiên thấp hoặc giãn tốc độ producer.

### 17.3. Giới hạn concurrency riêng với giới hạn queue

Hai giới hạn khác nhau:

- **In-flight limit:** số công việc đang thật sự xử lý/chờ I/O với tài nguyên được cấp.
- **Queue capacity:** số công việc được nhận nhưng chưa có slot xử lý.

Nếu tăng số worker từ 10 lên 1.000 nhưng DB chỉ có 20 connection, một số worker có thể chỉ **đợi pool** và gây overhead. Một giới hạn hợp lý phải dựa trên **bottleneck thực tế**.

### 17.4. Semaphore để giới hạn số thao tác cùng lúc

```python
import asyncio


async def bounded_lookup(
    name: str,
    semaphore: asyncio.Semaphore,
) -> str:
    async with semaphore:
        await asyncio.sleep(0.01)  # Mô phỏng I/O.
        return f"OK:{name}"


async def main() -> list[str]:
    semaphore = asyncio.Semaphore(2)
    return list(await asyncio.gather(
        *(bounded_lookup(str(i), semaphore) for i in range(5))
    ))


if __name__ == "__main__":
    assert asyncio.run(main()) == [
        "OK:0", "OK:1", "OK:2", "OK:3", "OK:4"
    ]
```

`asyncio.Semaphore(2)` giới hạn **số coroutine cùng ở trong vùng được bảo vệ**. Nó không tự giới hạn số coroutine được tạo hoặc tổng số request đã nằm trong queue. Để bảo vệ hệ thống chịu tải, cần xét cả **admission control** trước khi tạo quá nhiều task.

## 18. Vòng đời task: hủy, lỗi và structured concurrency

Một hệ thống concurrent có thể tạo nhiều công việc. Ai có trách nhiệm **chờ chúng kết thúc**, xử lý lỗi và giải phóng tài nguyên nếu một phần thất bại?

### 18.1. Task bị bỏ quên có thể còn chạy

Trong một số framework, tạo task rồi không quản lý nó có thể khiến công việc tiếp tục chạy sau khi request gốc trả response. Nó có thể giữ bộ nhớ, socket, connection lease hoặc ghi dữ liệu sai thời điểm.

Không nên dùng “fire-and-forget” cho thao tác cần kết quả/rollback mà chưa có **owner** và chính sách lỗi rõ ràng.

### 18.2. Structured concurrency

**Structured concurrency** tổ chức vòng đời task con trong một phạm vi được kiểm soát: task cha/nhóm chịu trách nhiệm đợi chúng, xử lý thất bại và hủy/cleanup phù hợp.

Python 3.11+ có `asyncio.TaskGroup`:

```python
import asyncio


async def fetch(name: str) -> str:
    await asyncio.sleep(0.01)
    return f"OK:{name}"


async def main() -> tuple[str, str]:
    async with asyncio.TaskGroup() as group:
        first = group.create_task(fetch("BOOK"))
        second = group.create_task(fetch("USER"))

    # Rời TaskGroup bình thường khi các task được nhóm quản lý đã xong.
    return first.result(), second.result()


if __name__ == "__main__":
    assert asyncio.run(main()) == ("OK:BOOK", "OK:USER")
```

Khi một task ném ngoại lệ, `TaskGroup` có quy tắc hủy các task còn lại và tổng hợp lỗi theo phiên bản Python; không nên coi nhóm task là một transaction có khả năng **rollback mọi tác dụng phụ** đã thực hiện.

### 18.3. Cancellation không phải “dừng mọi thứ ngay và tự hoàn tác”

Một task đang chờ `await` có thể nhận yêu cầu hủy, nhưng khả năng dừng còn phụ thuộc thư viện và việc mã xử lý cancellation. Nếu task đã gửi một HTTP request hoặc một lệnh ghi DB, việc hủy coroutine **không có nghĩa** phía server đã hủy hay hoàn tác thao tác.

Nếu có tác dụng phụ quan trọng:

- Định nghĩa thời điểm coi là thành công.
- Thực hiện cleanup cho tài nguyên đã nhận.
- Dùng transaction hoặc idempotency khi cần.
- Xác định tình trạng “không rõ đã commit hay chưa” và cách truy vấn/khôi phục.

### 18.4. Dọn dẹp khi có ngoại lệ

```python
async def use_resource(resource):
    await resource.acquire()
    try:
        return await resource.perform()
    finally:
        await resource.release()
```

Đây là **pseudocode theo API giả định**; `resource` phải định nghĩa các coroutine tương ứng. `finally` biểu diễn trách nhiệm cleanup, nhưng chính cleanup async cũng có thể lỗi hoặc chịu tác động hủy tiếp. Dùng `async with` khi thư viện cung cấp để quản lý đúng vòng đời.

### 18.5. Trạng thái hoàn tất cần rõ

Một công việc có thể:

1. Thành công.
2. Thất bại với lỗi có thể báo.
3. Bị hủy.
4. Timeout nhưng tác dụng phụ phía hệ thống ngoài **có thể đã xảy ra**.

Mô hình concurrent tốt không gom bốn trạng thái này thành “không có kết quả, cứ retry”, vì retry mù có thể gây **xử lý trùng**.

## 19. Concurrency và cơ sở dữ liệu: đúng kiểu vẫn có thể ghi sai

Trong hệ thống thư viện, hai request có thể được ứng dụng xử lý đồng thời trong hai coroutine, hai thread, hai process hoặc hai máy khác nhau. **Mọi tầng đều có thể cùng truy cập một cơ sở dữ liệu**, nơi giữ trạng thái có thẩm quyền.

### 19.1. Lỗi kiểm tra rồi cập nhật (*check-then-act*)

```text
R1: SELECT available FROM books WHERE id='BK-1' -> 1
R2: SELECT available FROM books WHERE id='BK-1' -> 1
R1: đủ hàng -> tạo phiếu, ghi available=0
R2: đủ hàng -> tạo phiếu, ghi available=0
```

Cả hai request cùng tạo phiếu mượn. Đây là lỗi **bất biến giao dịch**, không phải vì hai thread chạy không đủ nhanh hay OS lập lịch sai.

### 19.2. Cập nhật có điều kiện ở nguồn trạng thái

Một chiến lược là thực hiện **kiểm tra điều kiện và thay đổi giá trị trong cùng thao tác DB**, theo khả năng của hệ quản trị:

```sql
-- Ví dụ cú pháp SQL minh họa; tham số dùng binding, không ghép chuỗi.
UPDATE book_stock
SET available = available - :quantity
WHERE book_id = :book_id
  AND available >= :quantity;
```

Sau đó kiểm tra số hàng thực sự được cập nhật. Nếu không có hàng nào phù hợp, thao tác thất bại theo nghĩa nghiệp vụ (không đủ bản hoặc mã sách không tồn tại).

**Điều kiện đúng phải được bảo vệ bởi cơ chế transaction/locking/concurrency control của DB tương ứng.** Không suy rằng mọi engine hoặc mọi isolation level có hành vi giống nhau trong mọi truy vấn phức tạp.

### 19.3. Cập nhật tồn kho và tạo phiếu cần chung ranh giới

```text
BEGIN TRANSACTION
    UPDATE tồn kho có điều kiện
    nếu không cập nhật được: ROLLBACK / báo không đủ hàng
    tạo phiếu mượn
COMMIT
```

Nếu update đã thành công nhưng tạo phiếu thất bại, transaction cần rollback phần cập nhật tồn kho. Nếu tạo phiếu nằm ngoài transaction, có thể tạo **trạng thái nửa vời**.

### 19.4. Local lock không thay thế DB transaction

Một `threading.Lock` chỉ bảo vệ những thread trong cùng process cùng dùng đúng đối tượng lock đó. Nếu server chạy trên ba process hoặc ba máy, mỗi process có lock riêng **không có hiệu lực toàn hệ thống**.

Với dữ liệu có thẩm quyền trong DB, phải bảo vệ ở **ranh giới mà mọi người ghi đều đi qua**. Có thể dùng transaction isolation, conditional updates, unique constraints hoặc những cơ chế phối hợp khác theo đặc tả.

### 19.5. Event đã xử lý không đồng nghĩa transaction đã commit

Một event loop có thể gọi handler mượn sách; handler có thể tính toán và trả kết quả tạm thời, nhưng DB commit vẫn có thể thất bại. Nếu phát thông điệp `BookBorrowed` trước commit, hệ thống khác có thể nhận một sự kiện không tương ứng với trạng thái cuối.

Cần xác định **thời điểm phát sự kiện nghiệp vụ**, bảo đảm phù hợp với commit, xử lý retry và tính idempotent. Các mẫu như **transactional outbox** có thể giúp phối hợp ghi DB và phát thông điệp trong hệ thống phân tán.

## 20. Concurrency và mạng: giữ nhiều phiên chờ mà không nghẽn

Một web server phải nhận request, đọc dữ liệu, gọi dịch vụ ngoài và trả response. Những bước này có thể trùng thời gian với nhiều request khác.

### 20.1. Mô hình xử lý tuần tự đơn giản

```text
Request A: đọc -> chờ DB -> xử lý -> trả
Request B:                              đọc -> chờ DB -> xử lý -> trả
Request C:                                                           ...
```

Nếu server chỉ xử lý một request hoàn chỉnh tại một thời điểm và mỗi request dành phần lớn thời gian chờ DB, năng lực tiếp nhận kém mặc dù CPU rảnh phần lớn thời gian.

### 20.2. Concurrency trong một event loop hoặc pool

```text
Task A: đọc -> [chờ DB........] -> xử lý -> trả
Task B:    đọc -> [chờ DB......] -> xử lý -> trả
Task C:       đọc -> [chờ DB.........] -> xử lý -> trả
            ^ nhiều tác vụ đang sống và chờ chồng lấn
```

Không nhất thiết có ba lõi CPU tính toán. Runtime có thể **điều phối chờ** để task nào sẵn sàng thì tiến hành.

### 20.3. Một request có nhiều loại bottleneck

| Giai đoạn | Bottleneck điển hình | Cách tiếp cận đáng cân nhắc |
| --- | --- | --- |
| Chờ gói mạng | Độ trễ I/O, socket buffer. | Nonblocking I/O, event loop hoặc thread thích hợp. |
| Kiểm tra JSON đơn giản | CPU nhỏ. | Xử lý trực tiếp, tránh tạo worker không cần thiết. |
| Giải mã ảnh/file lớn | CPU và băng thông bộ nhớ. | Native library hoặc parallelism nếu workload đủ lớn. |
| Truy vấn DB | DB CPU, khóa, disk và connection pool. | Concurrency có giới hạn và tối ưu truy vấn/index. |
| Ghi transaction | Lock/isolation, số thao tác ghi. | Transaction ngắn, ràng buộc và phối hợp DB. |
| Gửi response | Socket có thể chậm theo client. | Streaming/buffer/backpressure theo API. |

Không có một công cụ “đồng thời” duy nhất tối ưu mọi giai đoạn. Hệ thống thật thường kết hợp **I/O concurrency** và **CPU parallelism** ở các tầng khác nhau.

### 20.4. Đọc TCP và xử lý HTTP là các công việc khác nhau

TCP là luồng byte; một lần socket readable hoặc một lần `recv` không bảo đảm có trọn một HTTP request. Một request có thể đến qua nhiều segment/lần đọc. Concurrency ở tầng transport phải đi cùng **framing, parser, timeout, giới hạn payload và kiểm soát trạng thái kết nối**.

### 20.5. Tăng concurrency mà backend không chịu nổi

Nếu DB chỉ xử lý được 100 truy vấn/giây nhưng server phát 1.000 truy vấn đồng thời, phần lớn công việc có thể nằm trong hàng đợi, tăng timeout và làm backend chậm hơn.

**Tăng số yêu cầu đang xử lý không đồng nghĩa tăng số yêu cầu hoàn tất.** Concurrency có ích khi nó khai thác năng lực đang rảnh; khi nguồn lực đã bão hòa, cần backpressure, giới hạn, cache, tối ưu truy vấn hoặc thêm năng lực thực tế.

### 20.6. Hủy request và tác dụng phụ đã diễn ra

Client có thể ngắt HTTP sau khi server đã gửi lệnh ghi DB. Task xử lý request bị hủy không tự đảo ngược mọi thao tác ở DB. Hệ thống cần policy rõ cho:

- Khi nào coi request **đã thành công**.
- Khi nào rollback được.
- Lúc nào client được phép retry.
- Cách phát hiện **một yêu cầu đã commit** dù response bị mất.

Đây là lý do các API có tác dụng phụ quan trọng thường cần **idempotency key** và cơ chế truy vấn trạng thái kết quả.

## 21. Task parallelism, data parallelism và pipeline

Không phải mọi cách chia việc đều giống nhau.

### 21.1. Task parallelism

Những tác vụ **khác loại** có thể chạy độc lập hoặc chồng lấn:

```text
Lấy hồ sơ người dùng ----\
                         +--> Ghép thông tin --> Trả kết quả
Lấy thông tin sách ------/
```

Mục tiêu có thể là che giấu I/O latency, tăng throughput hoặc khai thác nhiều worker.

### 21.2. Data parallelism

Cùng một phép biến đổi được áp dụng lên **các phần dữ liệu khác nhau**:

```text
                +--> Worker 1: xử lý khối A --+
Input dữ liệu --+--> Worker 2: xử lý khối B --+--> Gộp kết quả
                +--> Worker 3: xử lý khối C --+
```

Ví dụ tính thống kê trên một bảng dữ liệu lớn. Để gộp đúng, phải xét phép toán và thứ tự:

- Cộng số nguyên trong miền không tràn theo mô hình có tính kết hợp.
- Ghép danh sách cần giữ đúng thứ tự khối nếu thứ tự có ý nghĩa.
- Cộng số thực có sai khác làm tròn khi thay thứ tự/gom nhóm.
- Tính median chính xác **không** thể tùy tiện lấy trung bình các median từng khối mà không có đủ thông tin.

### 21.3. Pipeline parallelism

Một quá trình được chia thành các **giai đoạn**, mỗi giai đoạn xử lý một phần việc; trong khi bước sau xử lý phần tử trước, bước trước nhận phần tử tiếp theo:

```text
Thời gian --->  t1       t2       t3       t4
Stage 1        [A]      [B]      [C]      [D]
Stage 2                 [A]      [B]      [C]
Stage 3                          [A]      [B]
```

Pipeline có thể tăng throughput khi đủ dữ liệu và đủ tài nguyên, nhưng **độ trễ một phần tử** còn phụ thuộc thời gian qua toàn bộ các stage. Nếu stage 2 chậm hơn các stage khác, queue trước stage 2 sẽ tăng và stage 2 trở thành **bottleneck**.

### 21.4. Pipeline không nhất thiết chạy các stage song song thật

Một event loop có thể xen kẽ công việc của các stage trên một thread. Nếu các stage nằm trên các worker/lõi khác nhau, có thể có parallel execution thực sự. Vì vậy phải tách **kiến trúc pipeline** khỏi **nguồn tài nguyên thực thi**.

### 21.5. Kết hợp nhiều kiểu

Một hệ thống xử lý ảnh có thể:

1. Nhận upload bằng I/O async.
2. Chia ảnh thành các phần để tính toán trên nhiều process/GPU.
3. Ghép ảnh và lưu kết quả qua I/O async.
4. Đưa tác vụ hoàn tất tới hàng đợi thông báo.

Đó là kết hợp **concurrency, parallelism và pipeline**, mỗi kỹ thuật giải quyết một giới hạn cụ thể.

## 22. Tăng tốc tính toán và định luật Amdahl

Một chương trình có thể có:

- Phần tuần tự chiếm tỷ lệ \(s\) của thời gian chạy ban đầu.
- Phần còn lại \(1-s\) có thể chia và tăng tốc lý tưởng trên \(p\) đơn vị tính toán.

Khi bỏ qua overhead và giả định phần chia được tăng tốc tuyến tính, **định luật Amdahl** cho:

\[
S(p)=\frac{1}{s+\frac{1-s}{p}},
\]

với \(S(p)\) là tỷ số **thời gian chạy tuần tự trên thời gian chạy sau song song hóa**.

### 22.1. Ví dụ phần tuần tự 20%

Giả sử \(s=0{,}2\), \(p=4\):

\[
S(4)=\frac{1}{0{,}2+\frac{0{,}8}{4}}
=\frac{1}{0{,}4}=2{,}5.
\]

Dù có bốn đơn vị tính toán, tăng tốc lý tưởng chỉ khoảng **2,5 lần**. Vì 20% công việc vẫn phải thực hiện nối tiếp, giới hạn khi \(p\) tăng rất lớn là:

\[
\lim_{p\to\infty}S(p)=\frac1{0{,}2}=5.
\]

Đây là **giới hạn của mô hình khi workload cố định**, không phải giới hạn tuyệt đối cho mọi thuật toán hay khi thay kích thước bài toán.

### 22.2. Vì sao thực tế thường chậm hơn mô hình?

Ta còn có:

- Thời gian tạo thread/process và lên lịch.
- Chi phí chia công việc và gộp kết quả.
- Serialization/IPC và truyền qua mạng.
- Tranh chấp khóa hoặc cache coherence.
- Băng thông bộ nhớ, I/O hoặc DB bão hòa.
- Chênh lệch thời gian của từng khối làm một worker chờ worker khác.

Một mô hình tổng quát:

\[
T_p
\approx T_{\text{serial}}+\frac{T_{\text{parallel}}}{p}
+T_{\text{coordination}}(p),
\]

trong đó \(T_{\text{coordination}}(p)\) có thể tăng theo \(p\). Không phải mọi giai đoạn chạy tách biệt tuyệt đối như phép cộng này; đây là công cụ tư duy, cần đo thực tế.

### 22.3. Speedup và efficiency

Đặt:

\[
\text{Speedup}(p)=\frac{T_1}{T_p},\qquad
\text{Efficiency}(p)=\frac{\text{Speedup}(p)}{p}.
\]

Nếu dùng bốn lõi đạt speedup 2,5, efficiency trung bình theo định nghĩa là \(2{,}5/4=0{,}625\), tức **62,5%**. Con số không tự quy tội cho scheduler: phần tuần tự và overhead cũng có thể gây giới hạn.

### 22.4. Parallel slowdown là có thật

Với bài toán quá nhỏ hoặc worker quá đông, \(T_p\) có thể **lớn hơn \(T_1\)**. Ví dụ chia một phép cộng vài số thành tám process sẽ tốn thời gian khởi động, trao đổi và gộp nhiều hơn chính phép tính.

**Đúng cách:** đo workload thực, thử nhiều mức worker và chọn cấu hình hiệu quả chứ không mặc định “càng nhiều càng nhanh”.

## 23. Latency, throughput và độ dài hàng đợi

Ba đại lượng cần phân biệt:

| Đại lượng | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Latency** | Thời gian một request từ lúc bắt đầu mốc đo tới lúc hoàn tất mốc tương ứng. | Một yêu cầu mất 180 ms. |
| **Throughput** | Số công việc hoàn tất trong một đơn vị thời gian. | 200 request/giây. |
| **Concurrency/in-flight** | Số công việc đang được hệ thống giữ hoặc xử lý mà chưa hoàn tất. | 60 request đang chờ kết quả. |

### 23.1. Định luật Little

Trong **hệ ổn định** với những giả định phù hợp về khoảng quan sát và định nghĩa mốc, **định luật Little** liên hệ:

\[
L=\lambda W,
\]

trong đó:

- \(L\): số công việc trung bình có trong hệ thống.
- \(\lambda\): tốc độ công việc trung bình hoàn tất/đến trong trạng thái ổn định.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ hệ xử lý trung bình 100 request/giây, mỗi request lưu trong hệ thống trung bình 0,2 giây, thì:

\[
L=100\times0{,}2=20\text{ request}.
\]

Đây là **quan hệ trung bình**, không nói “một thời điểm phải đúng 20 request”. Nó không bảo đảm chất lượng dịch vụ hoặc hiệu năng khi hệ thống quá tải và queue tăng không giới hạn.

### 23.2. Little's law không hứa tăng throughput bằng cách tăng queue

Nếu server đã bão hòa ở 100 request/giây, nhồi thêm hàng nghìn request đang chờ có thể làm **W tăng** chứ không làm \(\lambda\) tăng tương ứng.

Vì vậy đo throughput chỉ có ích khi cùng xem **latency, queue depth, error rate và resource utilization**.

### 23.3. Tail latency quan trọng

Một dịch vụ có median 50 ms nhưng 99th percentile 3 giây có thể gây trải nghiệm rất kém với người dùng rơi vào đuôi phân bố. Khi tăng concurrency, tranh chấp khóa, GC, hàng đợi hoặc DB pool có thể làm **tail latency** tăng dù trung bình CPU utilization có vẻ hợp lý.

Nên đo **median, p95, p99** và số timeout/lỗi dưới tải đã xác định, thay vì chỉ đo thời gian của một lời gọi may mắn.

### 23.4. Không làm sai số liệu bằng mô phỏng `sleep`

`sleep(0.1)` hữu ích để dạy ý tưởng chồng lấn thời gian chờ, nhưng không thể dùng nó thay benchmark mạng/DB thật. Hệ thống thực có retry, connection setup, server saturation, caching và phân bố độ trễ phức tạp.

## 24. Parallelism phân tán: nhiều máy tạo thêm các loại lỗi

Khi công việc được xử lý trên nhiều **máy**, ta có thể mở rộng năng lực xử lý CPU, RAM hoặc I/O. Nhưng hệ phân tán thêm những khác biệt với nhiều thread trong một process:

- Truyền thông qua mạng có độ trễ và có thể thất bại.
- Không có một bộ nhớ dùng chung đơn giản cho mọi máy.
- Đồng hồ giữa máy có thể sai lệch.
- Một máy hoặc đường mạng có thể lỗi trong khi phần khác vẫn chạy.
- Một request có thể hoàn tất ở server nhưng response không tới client.
- Dữ liệu có thể được nhân bản và cần chính sách nhất quán.

### 24.1. Phân tán không đồng nghĩa tự động parallel

Hai máy đều chờ một nguồn DB nghẽn có thể không hoàn thành nhanh hơn một máy. Ngược lại, nếu chúng xử lý các khối CPU độc lập, có thể đạt parallelism thực sự nhưng chịu chi phí phân phối/gộp.

### 24.2. Partial failure

Giả sử worker A đã tính xong và gửi kết quả, worker B mất kết nối. Bộ điều phối phải quyết định:

- Có retry B không?
- B đã xử lý xong nhưng mất response hay chưa làm gì?
- Gộp kết quả có tạo bản ghi trùng không?
- Nếu hủy toàn bộ job, phần đã ghi ở A có được đảo ngược không?

Đây là bài toán **fault tolerance và consistency** ngoài vấn đề bao nhiêu lõi CPU đang chạy.

### 24.3. Idempotency và kết quả đúng

Một tác vụ **idempotent** có thể thực hiện lại mà không làm thay đổi tác dụng cuối so với một lần, theo hợp đồng cụ thể. Ví dụ “đặt trạng thái của bản ghi thành ĐÃ_XỬ_LÝ với một request ID duy nhất” có thể dễ thiết kế idempotent hơn “cộng thêm 1 không có định danh”.

Không thể suy “nhiều worker + hàng đợi = xử lý đúng chính xác một lần”. Hệ thống phân tán cần quyết định mức đảm bảo giao nhận, deduplication và transaction tương ứng.

## 25. Quy trình chọn mô hình thực thi

Không nên bắt đầu bằng câu “nên dùng bao nhiêu thread?”, mà nên bắt đầu bằng **mục tiêu và bằng chứng bottleneck**.

### 25.1. Bước 1 — Đặc tả đúng kết quả trước

Ví dụ API mượn sách cần:

- Không tạo hai phiếu cho một bản duy nhất.
- Không trừ tồn kho thành số âm.
- Không gửi thông báo thành công trước khi giao dịch thành công.
- Không giữ connection lease quá hạn khi request hủy.

Nếu những invariant này chưa rõ, song song hóa có thể chỉ làm bug chạy nhanh hơn.

### 25.2. Bước 2 — Xác định dạng công việc

| Câu hỏi | Nếu câu trả lời là “có” | Hướng cân nhắc |
| --- | --- | --- |
| Công việc chủ yếu chờ HTTP, DB, socket hoặc tệp? | I/O-bound. | Async I/O hoặc thread pool với giới hạn. |
| Công việc tính toán lớn và chia thành khối độc lập được? | CPU-bound, có thể parallel. | Process, thread trên runtime phù hợp, native/GPU. |
| Một số bước chờ, một số bước tính nặng? | Hỗn hợp. | I/O concurrency + CPU worker riêng. |
| Có cập nhật chung một object/DB row? | Shared mutable state. | Đồng bộ đúng phạm vi hoặc chia quyền sở hữu. |
| Có thứ tự bắt buộc giữa các bước? | Dependency graph. | Giữ thứ tự, chỉ chồng lấn nhánh độc lập. |
| Có nhiều máy và lỗi mạng? | Phân tán. | Giao thức retry, idempotency, quan sát và recovery. |

### 25.3. Bước 3 — Chọn phạm vi chia sẻ dữ liệu

- **Một thread, nhiều coroutine:** dễ chia sẻ object nhưng phải kiểm soát điểm `await` và tránh chặn loop.
- **Nhiều thread:** truyền object/queue thuận tiện; cần lock/atomic/ownership.
- **Nhiều process:** cô lập địa chỉ; cần serialization/IPC và chính sách truyền dữ liệu.
- **Nhiều máy:** thêm lỗi mạng, dữ liệu nhân bản và nhất quán phân tán.

Không có lựa chọn nào luôn “an toàn hơn” nếu quyền sở hữu trạng thái không được thiết kế.

### 25.4. Bước 4 — Đặt giới hạn và đo

Chọn trước:

- Số task in-flight tối đa.
- Số worker CPU.
- Sức chứa queue.
- Giới hạn connection pool.
- Timeout và cancellation policy.
- Các chỉ số throughput, latency, CPU, RAM, queue depth và error rate.

Sau đó thử nghiệm theo các tải đại diện. Khi backend bắt đầu bão hòa, cần xem **số công việc hoàn tất**, không chỉ số công việc đã khởi động.

### 25.5. Bước 5 — Giảm độ phức tạp nếu không có lợi ích

Nếu bài toán chỉ xử lý vài giá trị nhỏ và không có I/O chờ đáng kể, cách tuần tự thường dễ hiểu, ít overhead và dễ kiểm chứng hơn.

**Concurrency/parallelism là công cụ để giải quyết yêu cầu cụ thể, không phải mặc định về sự chuyên nghiệp của mã.**

## 26. Kiểm thử tính đúng của chương trình concurrent

Lỗi đồng thời thường **không tất định** khi chạy trên scheduler thực. Một lần chạy thành công không chứng minh mọi lịch hợp lệ đều đúng.

### 26.1. Bắt đầu từ bất biến

Với kho sách:

\[
\text{available}\ge0
\]

và nếu có \(n\) bản vật lý được phép mượn:

\[
\text{active loans}\le n,
\]

theo quy tắc nghiệp vụ và mô hình dữ liệu đã chọn.

Test nên kiểm tra **trạng thái cuối và tính nhất quán**, không chỉ mã HTTP mỗi request nhận được.

### 26.2. Dùng Barrier để tạo lịch có lỗi

Ví dụ mục 13 ép hai thread cùng đọc `count=0` trước khi ghi. Điều này tốt hơn dùng:

```python
# Test không đáng tin để tạo race:
# time.sleep(0.001)
```

vì `sleep` chỉ tác động thời gian, không buộc các thao tác rơi đúng vào lịch cần thử.

Nếu kiểm thử đồng thời bằng Barrier, phải bảo đảm **số bên tham gia phù hợp số worker khả dụng** và có timeout phù hợp cho test có thể treo vì lỗi lập lịch/thiết kế.

### 26.3. Stress test không thay thế chứng minh bất biến

Chạy 10.000 request đồng thời có thể tìm lỗi, nhưng không thể suy “không thấy lỗi” nghĩa là **không tồn tại lịch sai**.

Với đoạn nhỏ, có thể dùng model checking, systematic concurrency testing hoặc phân tích các lịch xen kẽ có thể xảy ra. Với hệ thống DB, cần test những tình huống isolation level, commit/rollback và xung đột thực sự.

### 26.4. Kiểm thử exception, timeout và cancellation

Hãy thử:

- Một worker ném ngoại lệ khi các worker khác đang chạy.
- Client hủy request giữa khi đang chờ DB.
- Một connection bị mất sau khi gửi lệnh ghi.
- Một task bị timeout nhưng kết quả phía server vẫn có thể commit.
- Một queue đầy và có yêu cầu mới.
- Một worker không trả lease về pool.

Một hệ thống chỉ đúng trong nhánh “mọi thao tác thành công” chưa đủ tin cậy.

### 26.5. Không che lỗi bằng `except Exception: pass`

```python
# Không nên:
# try:
#     await do_work()
# except Exception:
#     pass
```

Bỏ qua mọi lỗi làm hệ thống khó quan sát và có thể biến thất bại thành “thành công giả”. Cần xử lý từng nhóm lỗi theo hợp đồng, ghi metrics/log thích hợp và quyết định retry/rollback rõ.

### 26.6. Test parallel performance cần phương pháp đo

Một bài benchmark nên:

1. Kiểm tra **kết quả đúng** trước.
2. Chạy baseline tuần tự với cùng input.
3. Đo cấu hình worker khác nhau trong điều kiện tải biết trước.
4. Tách thời gian khởi tạo pool với thời gian xử lý ổn định, nếu đó là hai workload khác nhau.
5. Quan sát mức CPU, RAM, GC, bandwidth, số process/thread và tình trạng I/O.
6. Lặp lại nhiều lần, xem phân bố thay vì một số đẹp nhất.

Không so một bản tuần tự đã tối ưu với bản song song chưa tối ưu rồi kết luận về “bản chất” của concurrency.

## 27. Tình huống tổng hợp: xử lý đơn mượn sách dưới tải

Hãy thiết kế một dịch vụ xử lý đơn mượn sách với ba yêu cầu:

- Trả kết quả nhanh dù phải hỏi DB và dịch vụ danh tính.
- Tính điểm/phí cho nhiều đơn bằng thuật toán tương đối nặng.
- Không tạo phiếu trùng hoặc cho mượn vượt tồn kho khi nhiều người gửi đồng thời.

### 27.1. Sơ đồ luồng công việc

```mermaid
flowchart TD
    IN["HTTP requests"] --> ADMIT["Giới hạn in-flight / hàng đợi"]
    ADMIT --> GATHER["Tác vụ I/O concurrent"]
    GATHER --> AUTH["Kiểm tra danh tính"]
    GATHER --> BOOK["Đọc thông tin đầu sách"]
    AUTH --> JOIN["Ghép dữ liệu cần thiết"]
    BOOK --> JOIN
    JOIN --> CPU["CPU workers tính phí/điểm"]
    CPU --> TRAN["DB transaction cập nhật có điều kiện"]
    TRAN --> RESULT{"Commit thành công?"}
    RESULT -->|Không| FAIL["Báo lỗi / retry đúng chính sách"]
    RESULT -->|Có| OUTBOX["Ghi nhận tác dụng phụ/event đáng tin cậy"]
    OUTBOX --> RESP["HTTP response"]
```

Sơ đồ là mô hình thiết kế, không phải kiến trúc bắt buộc của mọi dịch vụ. Trong một hệ thống đơn giản, phần tính phí có thể quá nhỏ để cần pool CPU; khi đó gọi hàm trực tiếp có thể tốt hơn.

### 27.2. Phần concurrency xử lý vấn đề gì?

Request A có thể đang chờ DB, trong khi request B đã có dữ liệu sẵn sàng và được xử lý. Giao diện mạng không phải bị chặn hoàn toàn vì một request chờ.

**Lợi ích:** che giấu I/O latency, tăng khả năng phục vụ nhiều request đang tiến triển và cải thiện độ phản hồi nếu backend còn dư năng lực.

### 27.3. Phần parallelism xử lý vấn đề gì?

Nếu thuật toán tính điểm thật sự nặng và có thể chia/độc lập, nhiều worker có thể tính cho nhiều đơn trên nhiều lõi cùng thời điểm.

**Lợi ích:** tăng thông lượng CPU hoặc giảm thời gian tính những bài toán có thể chia. Chi phí chuyển dữ liệu vào worker cũng phải được tính.

### 27.4. Phần transaction xử lý vấn đề gì?

Hai request đồng thời có thể đọc cùng tồn kho cũ. Transaction và cập nhật có điều kiện ở DB quyết định **yêu cầu nào được phép thành công** và trạng thái cuối có giữ invariant không.

**Lợi ích:** bảo vệ tính đúng, không phải chỉ tăng tốc.

### 27.5. Phần backpressure xử lý vấn đề gì?

Nếu số request đến vượt năng lực DB hoặc CPU worker, hệ thống không được giữ hàng triệu tác vụ đang chờ vô hạn. Giới hạn queue/in-flight giúp ngăn cạn RAM và làm rõ cách từ chối/chờ khi quá tải.

**Lợi ích:** ổn định tải và độ trễ đuôi, dù có thể phải **từ chối hoặc hoãn** một phần yêu cầu.

### 27.6. Các trạng thái kết quả cần phân biệt

| Tình huống | Phản ứng phù hợp theo hợp đồng |
| --- | --- |
| Dữ liệu request sai. | Từ chối trước khi tạo giao dịch. |
| Danh tính không có quyền. | Từ chối và không ghi tồn kho. |
| Không đủ sách. | Giao dịch không tạo phiếu; báo lý do nghiệp vụ. |
| Tính điểm trong worker lỗi. | Thu thập lỗi, không coi như đã tính xong. |
| DB commit thất bại. | Xử lý rollback/khôi phục, không báo thành công giả. |
| Client mất kết nối sau khi DB đã commit. | Kết quả có thể đã thành công; retry cần idempotency. |
| Pool DB đang đầy. | Áp giới hạn, chờ có timeout hoặc từ chối theo policy. |

### 27.7. Một kiến trúc có thể đúng nhưng vẫn chậm

Nếu mỗi request chỉ cần 2 ms CPU nhưng 500 ms để lấy khóa của một bản ghi DB nóng, thêm bốn lõi CPU có thể không giảm được độ trễ. Bottleneck nằm ở **cạnh tranh trên trạng thái có thẩm quyền**, không phải năng lực tính toán.

Ngược lại, nếu DB rất nhanh nhưng phép tính mất 500 ms CPU trên một lõi, chỉ thêm nhiều coroutine chờ có thể không làm phép tính ấy nhanh hơn.

**Đo đúng bottleneck trước khi tăng concurrency hoặc parallelism.**

## 28. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Đồng thời và song song là từ đồng nghĩa.” | Đồng thời có thể là xen kẽ; song song là cùng thực thi. | Tách khả năng tiến triển nhiều việc khỏi việc chạy thực sự cùng lúc. |
| “Một lõi thì không thể có concurrency.” | Scheduler/event loop có thể xen kẽ các task. | Một lõi có thể concurrent nhưng không song song CPU tại cùng thời điểm. |
| “Có nhiều thread tức là có nhiều lõi.” | Thread là ngữ cảnh, lõi là tài nguyên. | OS có thể lập lịch nhiều thread trên một lõi. |
| “Nhiều coroutine là nhiều thread.” | Coroutine thường được điều phối trong event loop. | Task/coroutine không tự tạo thread. |
| “Đặt `async` trước hàm giúp CPU chạy nhanh hơn.” | Hàm CPU nặng có thể chặn loop. | Async hữu ích cho chờ nonblocking và điều phối. |
| “Hai `await` nối tiếp chắc chắn chạy đồng thời.” | Lời gọi thứ hai có thể chỉ bắt đầu sau lời gọi đầu trả kết quả. | Khởi động tác vụ độc lập đúng cách rồi chờ kết quả. |
| “Event loop một thread thì không có race.” | Xen kẽ qua `await` có thể gây lost update. | Bảo vệ bất biến và điểm nhường. |
| “GIL bảo đảm mọi thao tác với biến chung đều atomic.” | GIL không phải hợp đồng đồng bộ nghiệp vụ. | Dùng lock/ownership hoặc transaction phù hợp. |
| “Mọi Python thread đều không thể song song.” | Native code, các implementation và free-threaded build có thể khác. | Xác định đúng interpreter/build và workload. |
| “Process pool luôn nhanh hơn vòng lặp.” | IPC, startup và gộp có thể vượt chi phí tính toán. | Benchmark với khối lượng đủ lớn. |
| “Thread pool hoàn tất theo thứ tự được submit.” | Scheduler có thể hoàn tất khác thứ tự. | Phân biệt completion order với result order của API. |
| “Nhiều worker sẽ làm DB nhanh hơn mãi.” | DB pool/lock/query capacity hữu hạn. | Giới hạn concurrency và tối ưu bottleneck. |
| “Queue vô hạn tốt vì không bỏ request.” | Bộ nhớ và độ trễ có thể tăng không giới hạn. | Dùng admission control/backpressure. |
| “Thêm lock là đủ cho mọi bug đồng thời.” | Lock sai phạm vi, thứ tự, thời gian giữ vẫn có thể sai. | Phân tích invariant, deadlock và quyền sở hữu. |
| “Atomic increment bảo đảm tồn kho không âm.” | Trừ atomic hai lần vẫn có thể thành -1. | Dùng kiểm tra–cập nhật có điều kiện cùng ranh giới. |
| “Lock trong process A bảo vệ cả process B.” | Không phải cùng đối tượng đồng bộ. | Đồng bộ đúng phạm vi dùng chung. |
| “Một task hủy là mọi thay đổi ngoài hệ thống biến mất.” | DB/network có thể đã nhận yêu cầu. | Cleanup, transaction và idempotency. |
| “Không có race khi test 100 lần nghĩa là code an toàn.” | Lịch sai có thể hiếm và khó kích hoạt. | Test có điều khiển và chứng minh/kiểm tra invariant. |
| “Bốn lõi luôn cho speedup bốn lần.” | Có phần tuần tự và overhead. | Dùng Amdahl và đo thực tế. |
| “Throughput cao thì latency luôn thấp.” | Queue và tranh chấp có thể làm p99 tăng. | Đo cả throughput, latency và error rate. |
| “Data parallelism có thể gộp kết quả theo mọi thứ tự.” | Nhiều phép gộp không kết hợp/giao hoán. | Chứng minh quy tắc gộp. |
| “Hàng đợi message tự bảo đảm exactly-once.” | Retry/lỗi mạng có thể tạo trùng. | Xác định delivery guarantee và deduplication. |
| “Có nhiều máy thì sẽ hoàn thành nhanh hơn.” | Có thêm lỗi mạng/đồng bộ và bottleneck chung. | Phân tán chỉ khi lợi ích vượt chi phí. |
| “Responsive đồng nghĩa fast.” | Một task tính lâu có thể nhường loop thường xuyên, UI mượt nhưng hoàn tất chậm. | Đo độ phản hồi và thời gian hoàn tất riêng. |

## 29. Bài tập thực hành có hướng giải

### Bài 1 — Xen kẽ hay song song?

Một CPU một lõi chạy:

```text
t1: A; t2: B; t3: A; t4: B
```

Hỏi hai tác vụ có **concurrency**, **parallelism** hay cả hai?

**Đáp án:** có concurrency do hai tác vụ xen kẽ cùng tiến triển trong một khoảng thời gian; không có parallel execution của A và B trên một lõi ở cùng thời điểm theo mô hình này.

### Bài 2 — Hai lõi cùng chạy

Máy có hai lõi: lõi 0 chạy A, lõi 1 chạy B trong cùng khoảng 10 ms. Đây là dạng gì?

**Đáp án:** có parallelism thực sự và có thể tổ chức A/B như các tác vụ concurrent. Điều này chưa chứng minh tổng thời gian của A/B giảm đúng hai lần, vì còn phụ thuộc tải/bộ nhớ.

### Bài 3 — Chờ I/O có thể chồng lấn

Ba request độc lập lần lượt cần 100 ms, 150 ms, 120 ms thời gian chờ mạng. Giả sử không có tính toán đáng kể, không có tranh chấp/overhead và có thể khởi động cả ba cùng lúc. Hãy ước lượng:

- Chạy lần lượt.
- Chạy concurrent rồi chờ tất cả.

**Đáp án định hướng:** tuần tự gần 370 ms; concurrent lý tưởng gần 150 ms, tức thời gian chờ dài nhất. Không nên lấy mô hình lý tưởng làm SLA thực tế của một server.

### Bài 4 — Nhiều thread nhưng một lõi

Một chương trình có 20 thread CPU-bound trên máy chỉ được cấp một lõi CPU. Có thể khẳng định tính toán nhanh hơn 20 lần không?

**Đáp án:** không. Các thread chia sẻ nguồn lực CPU; context switching còn có overhead. Cần đo, và tìm cơ hội dùng nhiều lõi thật nếu workload cho phép.

### Bài 5 — Nhận diện I/O-bound

Tác vụ A dành 95% thời gian chờ DB. Tác vụ B dành 95% thời gian tính toán trong vòng lặp. Tác vụ nào thường hưởng lợi từ việc chồng lấn nhiều yêu cầu chờ?

**Đáp án:** A là ứng viên I/O concurrency rõ hơn; B muốn tăng tốc thường cần parallel CPU hoặc thuật toán tốt hơn, tùy môi trường và khả năng chia việc.

### Bài 6 — Một task không phải một thread

Server có 10.000 coroutine đang chờ socket, nhưng event loop chính chạy trên một thread. Có nhất thiết tồn tại 10.000 OS threads không?

**Đáp án:** không. Coroutine/task là đơn vị logic, có thể được điều phối trong một số ít thread. Số connection và bộ nhớ vẫn là nguồn lực cần quản lý.

### Bài 7 — Hai `await` có đồng thời không?

```python
async def f():
    a = await fetch("A")
    b = await fetch("B")
    return a, b
```

Giả sử `fetch` trả kết quả sau khi chờ mạng. Hai fetch trên đã được bắt đầu đồng thời chưa?

**Đáp án:** chưa; lời gọi B chỉ được thực hiện khi lời gọi A hoàn tất. Muốn chồng lấn, phải tạo/điều phối cả hai trước khi đợi từng kết quả, ví dụ dùng `asyncio.gather` cho thao tác độc lập.

### Bài 8 — `async` nhưng blocking

```python
import time


async def f():
    time.sleep(0.5)
```

Vì sao hàm có thể làm event loop không phản hồi?

**Đáp án:** `time.sleep` chặn thread đang thực thi. Từ khóa `async` không tự chuyển mọi blocking call sang nonblocking. Dùng API async tương ứng, ví dụ `await asyncio.sleep` cho timer mô phỏng.

### Bài 9 — Chọn thread hay process

Một ứng dụng có hai loại việc:

1. Đọc nhiều URL qua thư viện HTTP blocking.
2. Tính thống kê CPU-bound bằng Python thuần trên nhiều khối dữ liệu rất lớn trong bản CPython có GIL.

Hãy chọn hướng thực thi cần thử nghiệm.

**Hướng giải:** (1) cân nhắc thread pool với concurrency giới hạn; (2) cân nhắc process pool hoặc native computation thích hợp để dùng nhiều lõi. Đo overhead và tốc độ thực, đặc biệt chi phí chuyển dữ liệu.

### Bài 10 — GIL có phải lock ứng dụng?

Hai thread trên CPython có GIL cùng thực hiện:

```python
old = shared["count"]
shared["count"] = old + 1
```

Có được tuyên bố luôn không xảy ra lost update vì GIL?

**Đáp án:** không. Đó là **chuỗi thao tác**, không có bảo đảm atomic cho toàn bộ read–modify–write. Hãy dùng lock/atomic theo yêu cầu, hoặc thiết kế owner duy nhất.

### Bài 11 — Tái hiện race bằng Barrier

Trong ví dụ mục 13, hai thread cùng đọc `count=0`, rồi đợi Barrier và ghi `old+1`. Giá trị cuối là bao nhiêu?

**Đáp án:** bằng 1. Hai worker đã đọc cùng giá trị cũ rồi cùng ghi 1; đây là lỗi mất cập nhật được tạo **có chủ đích**. Sau khi dùng lock bao cả đọc và ghi, kết quả mong đợi là 2.

### Bài 12 — Barrier và deadlock

Một thread pool có `max_workers=1`, nhưng task đầu gọi `Barrier(2).wait()` rồi task thứ hai nằm trong queue. Chuyện gì có thể xảy ra?

**Đáp án:** task đầu chờ bên thứ hai, nhưng pool không còn worker để chạy bên thứ hai; có thể kẹt vô thời hạn nếu không có timeout/cơ chế hủy. Cần đủ workers cho các bên tham gia hoặc thiết kế lại đồng bộ.

### Bài 13 — Đọc–sửa–ghi cần bao một vùng tới hạn

Với `balance=10`, hai task lần lượt rút 7. Tại sao lock chỉ bao quanh phép **gán** `balance = new` là chưa đủ?

**Hướng giải:** cả hai có thể đọc 10 và cùng kết luận đủ tiền trước khi gán. Phải bảo vệ **cùng lúc điều kiện kiểm tra và cập nhật** hoặc dùng transaction ở nguồn trạng thái.

### Bài 14 — Atomic decrement vẫn có thể âm

Kho còn 1, hai tác vụ cùng thực hiện atomic decrement một đơn vị. Có thể có kết quả cuối -1 không?

**Đáp án:** có nếu không có điều kiện chặn phép trừ khi tồn kho không đủ. Atomicity của phép trừ ngăn lost update nhưng không tự bảo vệ invariant `available >= 0`.

### Bài 15 — Local lock với nhiều process

Server chạy bốn process, mỗi process có biến `lock = threading.Lock()` riêng. Cả bốn process cập nhật cùng một bảng DB. Lock ấy có ngăn các process khác ghi đồng thời không?

**Đáp án:** không. Các lock nằm ở những address space khác nhau, không tự phối hợp trên DB. Cần cơ chế transaction/locking ở DB hoặc phối hợp chung được thiết kế phù hợp.

### Bài 16 — Deadlock vì thứ tự nhận khóa

Task A giữ X, chờ Y; Task B giữ Y, chờ X. Hãy đề xuất một quy tắc giảm nguy cơ.

**Đáp án:** quy định mọi task muốn giữ cả hai phải nhận X trước rồi Y; khi tất cả tuân thủ, loại bỏ vòng chờ do thứ tự khóa trái ngược trong kịch bản này. Những deadlock khác vẫn có thể tồn tại nếu còn nhiều tài nguyên/đường chờ.

### Bài 17 — Starvation và fairness

Scheduler luôn ưu tiên request loại VIP. Request thường liên tục nằm trong queue mà không được xử lý vì request VIP đến không ngừng. Đây là gì?

**Đáp án:** **starvation**. Có thể dùng quota, aging, weighted fair scheduling hoặc policy tương ứng nếu cần đảm bảo thời gian phục vụ cho lớp request thường.

### Bài 18 — Livelock khác deadlock

Hai worker luôn phát hiện xung đột, đồng thời retry rồi lại va vào nhau; CPU hoạt động liên tục nhưng không hoàn tất công việc. Đây là lỗi gì?

**Đáp án:** **livelock**. Khác deadlock ở chỗ vẫn có các bước hành động nhưng không có tiến triển hữu ích. Có thể cân nhắc backoff, chọn leader hoặc sắp thứ tự giao thức.

### Bài 19 — Message queue không tự đảm bảo chính xác một lần

Một worker xử lý message “tăng tồn kho lên 1” rồi mất kết nối trước khi broker nhận ACK. Broker gửi lại message. Rủi ro?

**Đáp án:** tăng tồn kho hai lần. Cần xử lý duplicate với message/request ID, idempotency hoặc transaction gắn với trạng thái đã xử lý theo thiết kế.

### Bài 20 — Queue có giới hạn

Producer gửi 100 việc/giây, consumer hoàn tất ổn định 80 việc/giây. Nếu không hạn chế nhận, hàng đợi có xu hướng gì?

**Đáp án:** tăng trung bình khoảng 20 việc/giây trong mô hình ổn định đơn giản, nên latency và bộ nhớ chờ tăng theo thời gian. Cần giảm tốc producer, tăng năng lực thực hoặc áp backpressure/admission control.

### Bài 21 — Semaphore giới hạn điều gì?

Trong `asyncio`, năm coroutine cùng được tạo và dùng chung `asyncio.Semaphore(2)` bao quanh đoạn gọi DB. Semaphore giới hạn cái gì?

**Đáp án:** tối đa hai coroutine **đồng thời vào đoạn được bảo vệ**. Nó không tự giới hạn tổng số coroutine đã được tạo hoặc độ dài queue phía trước; phải kiểm soát admission riêng.

### Bài 22 — Cancellation có rollback DB không?

Client HTTP ngắt kết nối trong khi server đã gửi lệnh commit DB. Coroutine xử lý request bị hủy. Có được kết luận transaction đã rollback không?

**Đáp án:** không. DB có thể đã commit hoặc vẫn đang xử lý; kết quả phía client có thể **không chắc chắn**. Cần chính sách truy vấn trạng thái, idempotency key, transaction handling và cleanup.

### Bài 23 — Độ tăng tốc Amdahl

Một chương trình có 20% thời gian tuần tự và 80% có thể tăng tốc tuyến tính lý tưởng. Dùng bốn đơn vị tính toán, speedup lý tưởng bao nhiêu?

**Hướng giải:**

\[
S(4)=\frac{1}{0{,}2+0{,}8/4}=2{,}5.
\]

Không đạt 4 vì phần tuần tự. Đây là mô hình lý tưởng không tính overhead.

### Bài 24 — Giới hạn Amdahl

Trong bài 23, nếu tăng số worker rất lớn, speedup có thể vượt 5 lần theo mô hình Amdahl cho workload cố định không?

**Đáp án:** không. Phần tuần tự \(s=0{,}2\) tạo giới hạn \(1/s=5\). Muốn vượt cần thay thuật toán, giảm phần tuần tự hoặc thay giả định về workload.

### Bài 25 — Hiệu suất song song

Chương trình có thời gian tuần tự 10 giây, thời gian trên bốn lõi 4 giây. Speedup và efficiency theo định nghĩa bằng bao nhiêu?

**Đáp án:** speedup \(10/4=2{,}5\); efficiency \(2{,}5/4=0{,}625\), tức 62,5%. Chỉ số này không tự chỉ rõ overhead nằm ở đâu.

### Bài 26 — Little's law

Một hệ ở trạng thái ổn định hoàn tất trung bình 100 request/giây, mỗi request ở trong hệ thống 0,2 giây. Số request trung bình đang ở trong hệ thống là bao nhiêu?

**Đáp án:** \(L=\lambda W=100\times0{,}2=20\). Đây là **trung bình dài hạn** theo giả định phù hợp, không phải một con số đúng ở mọi thời điểm.

### Bài 27 — Tăng concurrency khi DB đã bão hòa

DB đang đạt ngưỡng 100 truy vấn/giây; bạn tăng số request in-flight từ 100 lên 5.000. Điều gì có thể xảy ra?

**Hướng giải:** throughput có thể không tăng đáng kể; độ dài queue, memory, contention, timeout và p99 có thể tăng. Cần giới hạn tải, tối ưu query/index hoặc mở rộng năng lực của bottleneck.

### Bài 28 — Task parallelism và data parallelism

Phân loại:

- Gọi đồng thời dịch vụ danh tính và dịch vụ kiểm tra sách.
- Chia một bảng lớn thành tám khối, cùng tính tổng mỗi khối rồi gộp.

**Đáp án:** trường hợp đầu là **task-level concurrency/parallelism** của hai việc khác chức năng; trường hợp sau là **data parallelism**. Cả hai chỉ thực sự song song CPU khi được thực thi trên những đơn vị tính toán cùng lúc.

### Bài 29 — Phép gộp không kết hợp

Một pipeline chia dãy số rồi dùng phép trừ để gộp kết quả theo dấu ngoặc tùy ý. Có đảm bảo bằng tính chất của phép trừ không?

**Đáp án:** không, vì phép trừ không kết hợp. Ví dụ \((10-3)-2=5\) khác \(10-(3-2)=9\). Phải phát biểu đúng quy tắc gộp và giữ thứ tự/nhóm theo đặc tả.

### Bài 30 — Song song hóa tính median

Bạn tính median từng khối dữ liệu rồi lấy trung bình các median làm median toàn cục. Có đúng với mọi dữ liệu không?

**Đáp án:** không. Median không thể gộp bằng phép trung bình median từng khối trong mọi trường hợp; cần thuật toán và thông tin phù hợp để tính median toàn cục.

### Bài 31 — Worker bị lỗi một phần trong hệ phân tán

Worker A báo đã hoàn tất, worker B mất mạng trước khi trả kết quả. Coordinator có được giả định B chưa xử lý gì để retry mà không kiểm tra không?

**Đáp án:** không. B có thể đã xử lý xong nhưng mất response. Nếu có tác dụng phụ, retry phải dựa trên idempotency, định danh job, trạng thái đã commit hoặc giao thức khôi phục.

### Bài 32 — Thời gian hoàn tất và khả năng phản hồi

Một ứng dụng chia tính toán dài thành nhiều đoạn rồi thường xuyên nhường event loop cho UI. Tổng thời gian tính toán không giảm, nhưng giao diện mượt hơn. Đó là lợi ích của gì?

**Đáp án:** **concurrency/cooperative scheduling** giúp khả năng phản hồi. Không cần có CPU parallelism; rút ngắn thời gian hoàn tất phải đo riêng.

### Bài 33 — Khi nào chọn tuần tự?

Một hàm chỉ cộng 100 số nguyên trong bộ nhớ, không gọi I/O, không có deadline chặt và không cần thực hiện nhiều việc khác. Có nhất thiết dùng process pool?

**Đáp án:** không. Overhead khởi tạo/gửi việc/gộp có thể lớn hơn chính phép cộng. Cách tuần tự đơn giản thường phù hợp; chỉ tối ưu sau khi đo.

### Bài 34 — Thread pool có làm các side effect theo thứ tự input?

`ThreadPoolExecutor.map` được gọi với A, B, C; mỗi hàm ghi một dòng vào file hoặc một list chung. Có cam kết side effect luôn xảy ra A→B→C không?

**Đáp án:** không. API có thể **trả kết quả** theo thứ tự input nhưng không bắt buộc tác vụ thực thi/hoàn tất theo thứ tự đó. Nếu cần thứ tự ghi, phải có owner hoặc cơ chế ghi tuần tự rõ.

### Bài 35 — Lựa chọn mức song song CPU

Một máy có 8 logical CPUs, nhưng tiến trình bị container giới hạn 2 CPU. Có nên mặc định khởi động 8 process CPU-bound và kỳ vọng speedup 8 lần?

**Đáp án:** không. Cần xét **CPU quota/affinity thực sự**, SMT, memory bandwidth và workload. Dùng phép đo và giới hạn worker phù hợp thay vì chỉ đọc số lõi logic của máy vật lý.

### Bài 36 — Priority inversion

Task ưu tiên cao chờ một mutex do task ưu tiên thấp giữ; task trung bình luôn chạy làm task thấp khó được CPU. Hãy đặt tên hiện tượng.

**Đáp án:** **priority inversion**. Có thể cân nhắc priority inheritance hoặc chính sách đồng bộ phù hợp nếu runtime/OS hỗ trợ; không tự giải quyết chỉ bằng cách tăng concurrency.

### Bài 37 — Functional core có giúp concurrency không?

Hai worker độc lập tính phí bằng một hàm thuần nhận đối số bất biến. Vì sao thường dễ chia việc hơn một hàm sửa biến global?

**Hướng giải:** không có shared mutable state cần phối hợp trong lõi tính toán; kết quả phụ thuộc đầu vào nên dễ chạy độc lập, thử lại hoặc kiểm thử. Tuy nhiên các worker ghi cùng DB vẫn phải bảo vệ transaction.

### Bài 38 — Phân loại bốn biện pháp

Ghép biện pháp với mục tiêu chính:

1. Tạo nhiều coroutine để chờ nhiều HTTP request.
2. Chia tập dữ liệu thành nhiều khối CPU trên nhiều lõi.
3. Dùng `UPDATE ... WHERE available >= quantity` trong transaction.
4. Giới hạn queue 500 phần tử và trả lỗi khi quá tải.

**Đáp án:** (1) I/O concurrency; (2) CPU parallelism; (3) **bảo vệ bất biến dữ liệu** ở DB; (4) **backpressure/admission control**. Bốn biện pháp bổ trợ nhau chứ không thay thế nhau.

## 30. Bảng kiểm triển khai

| Câu hỏi | Tiêu chí cần đạt |
| --- | --- |
| Mục tiêu chính của concurrency đã rõ chưa? | Biết cần giữ responsive, che giấu I/O hay nhận nhiều công việc đang chờ. |
| Mục tiêu chính của parallelism đã rõ chưa? | Biết cần thêm năng lực CPU và phần việc có thể chia độc lập. |
| Có baseline tuần tự không? | Đã có thời gian, kết quả đúng, input và điều kiện đo. |
| Đã xác định bottleneck chưa? | Phân biệt CPU, network, disk, DB, lock và queue. |
| Mô hình task/thread/process/coroutine có đúng không? | Không suy một task tương ứng một lõi/thread. |
| Số lõi thực được cấp có biết không? | Xét CPU quota, affinity, SMT và tải chung. |
| Mã I/O có thật sự nonblocking không? | Không đặt blocking call vào loop rồi nghĩ nó sẽ nhường. |
| Task phụ thuộc có được chờ đúng thứ tự không? | Không chạy bước cần dữ liệu trước khi dữ liệu sẵn sàng. |
| Shared mutable state có owner rõ không? | Có lock, atomic, message passing hoặc cách thiết kế tránh chia sẻ. |
| Phạm vi đồng bộ có bảo vệ toàn bộ bất biến không? | Không chỉ khóa một phép gán trong read–modify–write. |
| Có nguy cơ deadlock/livelock/starvation không? | Quy tắc lock ordering, timeout và fairness thích hợp. |
| Có queue/in-flight limit không? | Không nhận vô hạn công việc vượt năng lực backend. |
| Có chính sách cancellation không? | Task bị hủy phải có cleanup và xử lý tác dụng phụ ngoài hệ thống. |
| Có quản lý task con không? | Có owner, chờ hoàn tất, xử lý lỗi theo cấu trúc. |
| Pool DB/network có đủ và có giới hạn không? | Không tạo worker nhiều lần hơn năng lực tài nguyên. |
| Trạng thái DB được bảo vệ ở đâu? | Transaction/conditional update/constraint đúng phạm vi tất cả writer. |
| Có retry/idempotency không? | Không tạo tác dụng phụ trùng sau timeout hoặc mất response. |
| Các kết quả song song có gộp đúng không? | Xét tính kết hợp, thứ tự và độ chính xác số học. |
| Có đo throughput và latency cùng lúc không? | Quan sát median/p95/p99, queue và error rate. |
| Có benchmark theo số worker không? | Tính cả startup/IPC tùy kịch bản, đo nhiều lần. |
| Có kiểm thử lịch thực thi xấu không? | Dùng Barrier/kiểm thử race có điều khiển và bất biến. |
| Có test lỗi/hủy/tải cao không? | Kiểm tra rollback, cleanup, queue đầy và client disconnect. |
| Có giải pháp tuần tự đơn giản hơn không? | Không dùng parallelism chỉ để thêm độ phức tạp. |

## 31. Tổng kết

**Đồng thời** và **song song** liên quan nhưng giải quyết những câu hỏi khác nhau:

- **Concurrency:** “Làm sao tổ chức nhiều công việc có thể tiến triển trong cùng một khoảng thời gian, nhất là khi một việc đang chờ?” Nó có thể được thực hiện bằng xen kẽ trên một lõi với thread scheduling hoặc event loop.
- **Parallelism:** “Làm sao thực hiện nhiều phép tính thực sự cùng thời điểm trên nhiều đơn vị tính toán?” Nó phụ thuộc phần việc có thể chia, tài nguyên thực thi và chi phí phối hợp.
- **Asynchrony:** “Làm sao bắt đầu/đợi kết quả mà không chặn không cần thiết luồng điều phối?” Đây là kỹ thuật thường hỗ trợ concurrency, **không mặc nhiên tạo song song CPU**.

Với **I/O-bound workloads**, thread pool hoặc async I/O có thể giúp chồng lấn thời gian chờ; với **CPU-bound workloads**, cần xem khả năng chia thuật toán và các worker thực sự được chạy trên nhiều lõi. Trong Python, ảnh hưởng của GIL phải được đánh giá theo **interpreter, build và thư viện** chứ không áp một khẩu quyết cho mọi môi trường.

Điểm quan trọng không kém tốc độ là **tính đúng**:

- Chỉ cần **xen kẽ** đã có thể gây lost update; không cần hai lõi thực sự chạy song song.
- Lock, atomic operation, immutable state và message passing giúp giảm rủi ro trong phạm vi phù hợp, nhưng không thay thế **transaction DB** khi nhiều process/máy cùng cập nhật nguồn trạng thái có thẩm quyền.
- Giới hạn queue, connection pool, worker và chính sách backpressure là điều kiện để concurrency hoạt động **ổn định dưới tải**, không chỉ trong ví dụ ít request.
- Cancellation, timeout và retry phải được kết hợp với **quyền sở hữu tài nguyên, rollback và idempotency**, bởi một thao tác bên ngoài có thể đã hoàn tất dù caller không nhận được kết quả.
- **Amdahl** giới hạn tăng tốc khi có phần tuần tự; **Little's law** liên hệ lượng việc đang ở trong hệ thống với throughput và thời gian chờ ở hệ ổn định. Không chỉ nhìn vào số thread, số process hoặc CPU utilization để đánh giá.

Khi thiết kế một chức năng, hãy tự hỏi: **“Công việc đang bị giới hạn bởi chờ I/O hay tính toán? Có những nhánh độc lập nào thực sự chồng lấn hoặc chạy song song được? Trạng thái nào được chia sẻ và ai bảo vệ bất biến? Tài nguyên/queue có giới hạn ra sao? Tôi sẽ đo độ đúng, throughput và latency như thế nào?”**. Trả lời đúng những câu hỏi ấy giúp dùng đồng thời và song song như **hai công cụ giải quyết hai nhóm vấn đề**, thay vì nhầm chúng thành một mẹo tăng tốc chung.
