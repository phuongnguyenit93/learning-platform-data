# Công việc thiên về CPU và công việc thường xuyên chờ I/O

## Mục tiêu học tập

Trong chương **Lập lịch** thuộc **RUNTIME_FUNDAMENTALS — Tìm hiểu runtime độc lập với ngôn ngữ lập trình**, bài này giúp bạn:

1. Phân biệt công việc thiên về CPU (CPU-bound) với công việc thường xuyên chờ I/O (I/O-bound).
2. Hiểu thời gian thực thi, thời gian chờ, concurrency và parallelism ảnh hưởng đến khả năng xử lý công việc như thế nào.
3. Nhận biết vai trò của scheduler, worker pool, thread, event loop và cơ chế I/O bất đồng bộ.
4. Chọn cách tổ chức số worker và mức concurrency theo đặc điểm workload, thay vì dùng một cấu hình cho mọi loại công việc.
5. Phân tích oversubscription, context switching, head-of-line blocking, queue buildup và các giới hạn của tài nguyên bên ngoài.
6. Đo throughput, latency, CPU utilization, thời gian chờ và queue depth để điều chỉnh lịch thực thi.

> **Phạm vi:** Runtime trong module này là môi trường thực thi của **chương trình và phần mềm nói chung**, không gắn với một ngôn ngữ lập trình cụ thể. CPU-bound và I/O-bound mô tả đặc điểm workload, không phải nhãn cố định của một ngôn ngữ, thread hay API. Cơ chế thread pool, event loop và async I/O tùy runtime và hệ điều hành.

## 1. Hai kiểu công việc thường gặp

Một công việc chạy trong chương trình thường dành thời gian cho hai nhóm hoạt động:

- **Thực thi lệnh trên CPU:** tính toán, xử lý dữ liệu, nén/giải nén, mã hóa, phân tích cú pháp, tìm kiếm hoặc biến đổi cấu trúc dữ liệu.
- **Chờ một tài nguyên hoặc sự kiện:** chờ dữ liệu từ mạng, đĩa, cơ sở dữ liệu, thiết bị, khóa đồng bộ, tiến trình khác hoặc một timer.

Tùy phần thời gian chiếm ưu thế, workload thường được mô tả là:

| Loại công việc | Đặc điểm chính | Ví dụ |
| --- | --- | --- |
| **CPU-bound** | Thường xuyên cần CPU; tiến độ bị giới hạn bởi năng lực tính toán | Mã hóa video, nén dữ liệu, mô phỏng, phân tích dữ liệu lớn |
| **I/O-bound** | Phần đáng kể thời gian chờ I/O hoặc sự kiện bên ngoài | Gọi API mạng, truy vấn cơ sở dữ liệu, đọc tệp, chờ thiết bị |

Đây là hai đầu của một phổ. Một request có thể tải dữ liệu qua mạng, phân tích JSON, truy vấn database rồi mã hóa response. Nó vừa có giai đoạn I/O-bound vừa có giai đoạn CPU-bound.

**I/O-bound không có nghĩa CPU hoàn toàn rảnh**, và CPU-bound không có nghĩa không bao giờ chờ I/O. Hãy xét phần thời gian và tài nguyên thực sự giới hạn tiến độ của workload.

## 2. CPU-bound: công việc bị giới hạn bởi năng lực tính toán

Một công việc CPU-bound có nhiều thao tác cần thực thi trên CPU. Nếu dữ liệu và các phụ thuộc đã sẵn sàng, công việc tiếp tục tiến triển chủ yếu khi được cấp thời gian CPU.

Ví dụ:

- Tính toán ma trận hoặc mô phỏng vật lý.
- Nén, giải nén hoặc mã hóa dữ liệu.
- Render hình ảnh, chuyển mã video.
- Phân tích cú pháp hoặc chuyển đổi một lượng lớn dữ liệu trong bộ nhớ.
- Tính toán hash trên tập dữ liệu lớn.

### Điều gì xảy ra khi thêm worker?

Nếu một worker đang dùng gần hết một CPU logic và có thêm công việc CPU-bound, thêm worker có thể cho phép tận dụng nhiều CPU logic hơn. Nhưng khi số worker vượt quá năng lực CPU được cấp, các worker phải tranh nhau thời gian chạy.

~~~mermaid
flowchart TD
    A["Nhiều công việc CPU-bound"] --> B["Hàng đợi công việc"]
    B --> C["Scheduler chọn worker"]
    C --> D["Worker thực thi trên CPU"]
    D --> E["Hoàn tất hoặc bị preempt"]
    E --> C
~~~

Với CPU-bound, tăng concurrency không tự động làm một phép tính đơn lẻ nhanh hơn. Tốc độ có thể cải thiện khi thuật toán được chia thành phần độc lập và chạy song song trên nhiều CPU, nhưng còn phụ thuộc chi phí chia việc, đồng bộ và kết hợp kết quả.

### Các giới hạn thường gặp

- **CPU quota hoặc affinity:** tiến trình có thể chỉ được phép dùng một phần CPU của máy.
- **Memory bandwidth:** nhiều worker cùng truy cập dữ liệu có thể bị giới hạn bởi băng thông bộ nhớ.
- **Cache contention:** các worker có thể tranh chấp cache hoặc làm dữ liệu bị di chuyển giữa các cache.
- **Synchronization:** khóa và atomic contention có thể khiến worker chờ nhau.
- **Serial portion:** một phần công việc không thể song song hóa sẽ giới hạn mức tăng tốc.

Vì vậy, cần đo scaling khi tăng worker từ ít lên nhiều, thay vì giả định càng nhiều thread càng nhanh.

## 3. I/O-bound: công việc thường xuyên chờ tài nguyên bên ngoài

Một công việc I/O-bound dành một phần đáng kể thời gian chờ hệ thống hoặc dịch vụ khác. Trong lúc chờ, thread có thể không sử dụng CPU nhưng vẫn chiếm một số tài nguyên như stack, bộ nhớ, handle, connection hoặc vị trí trong pool.

Ví dụ:

- Gửi request HTTP và chờ phản hồi.
- Chờ truy vấn cơ sở dữ liệu.
- Đọc dữ liệu từ thiết bị lưu trữ.
- Chờ message từ queue hoặc socket.
- Chờ một thiết bị ngoại vi hoàn thành thao tác.

### Chờ I/O không giống thực thi

~~~text
Bắt đầu request
    -> chuẩn bị dữ liệu trên CPU
    -> gửi yêu cầu I/O
    -> chờ phản hồi (thread có thể được block hoặc task được suspend)
    -> xử lý kết quả trên CPU
    -> hoàn tất
~~~

Nếu thread bị block trong lúc chờ, scheduler của hệ điều hành có thể chạy thread khác. Nếu runtime dùng async I/O, task có thể được suspend và worker tiếp tục xử lý task khác; khi I/O hoàn tất, runtime đưa task trở lại hàng đợi để tiếp tục.

Điều này giúp một nhóm worker nhỏ quản lý nhiều thao tác đang chờ, nhưng không làm thời gian phản hồi của máy chủ, đĩa hay database biến mất.

### Tăng concurrency có thể giúp gì?

Giả sử một request dùng một phần nhỏ thời gian CPU rồi chờ mạng khá lâu. Nếu chỉ có một worker đồng bộ, worker có thể bị block và các request khác phải đợi. Cho phép nhiều request đang chờ I/O cùng tồn tại giúp CPU xử lý request khác trong khoảng thời gian đó.

Tuy nhiên, concurrency quá cao có thể làm:

- Quá nhiều kết nối tới database hoặc dịch vụ ngoài.
- Queue tăng và thời gian chờ dài hơn.
- Bộ nhớ bị chiếm bởi request đang chờ.
- Tài nguyên hệ điều hành như socket/file handle cạn.
- Dịch vụ phụ thuộc bị quá tải, kéo theo timeout và retry.

Do đó, cần giới hạn concurrency theo năng lực của cả hệ thống, không chỉ theo số CPU.

## 4. Concurrency và parallelism

Hai khái niệm này có liên quan nhưng khác nhau:

- **Concurrency (đồng thời):** nhiều công việc có tiến độ chồng lấp trong cùng khoảng thời gian; runtime luân phiên hoặc quản lý trạng thái chờ để các công việc cùng tiến triển.
- **Parallelism (song song):** nhiều công việc thực sự được thực thi cùng lúc trên các đơn vị xử lý khác nhau.

~~~mermaid
flowchart TB
    subgraph C["Concurrency trên một worker"]
        A1["Task A"] --> A2["Task B"]
        A2 --> A3["Task A tiếp tục"]
        A3 --> A4["Task C"]
    end
    subgraph P["Parallelism trên nhiều CPU"]
        B1["CPU 0: Task A"]
        B2["CPU 1: Task B"]
        B3["CPU 2: Task C"]
    end
~~~

Concurrency có thể hữu ích cho I/O-bound vì một task chờ trong khi task khác tiến triển. Parallelism có thể hữu ích cho CPU-bound vì nhiều phần tính toán được thực thi đồng thời. Một hệ thống có thể dùng cả hai: nhiều request đồng thời, trong đó một số bước CPU được chia song song.

**Nhiều task đang tồn tại không có nghĩa chúng đang chạy đồng thời trên nhiều CPU.** Một event loop có thể quản lý hàng nghìn task nhưng thực hiện callback trên một thread tại mỗi thời điểm.

## 5. Scheduler và nơi công việc phải chờ

Trong hệ thống nhiều tầng, có thể tồn tại nhiều hàng đợi:

1. **Application queue:** công việc đang chờ ứng dụng nhận hoặc phân loại.
2. **Runtime scheduler queue:** task đã sẵn sàng nhưng chưa được worker thực thi.
3. **OS run queue:** thread sẵn sàng chạy nhưng đang chờ scheduler của hệ điều hành cấp CPU.
4. **I/O wait:** thao tác đang chờ thiết bị hoặc dịch vụ hoàn tất.
5. **Resource queue:** công việc chờ connection pool, lock, semaphore hoặc quota.

~~~mermaid
flowchart TD
    A["Request / job"] --> B["Application queue"]
    B --> C["Runtime scheduler"]
    C --> D["Worker thread"]
    D --> E{"Cần CPU hay I/O?"}
    E -->|CPU| F["OS run queue"]
    F --> G["CPU thực thi"]
    E -->|I/O| H["I/O hoặc resource wait"]
    H --> I["Completion event"]
    I --> C
    G --> J["Hoàn tất / enqueue bước tiếp"]
~~~

Nếu không đo đúng hàng đợi, dễ chẩn đoán nhầm. Ví dụ CPU utilization thấp nhưng request chậm có thể do database chậm, connection pool cạn hoặc queue chờ quá dài; tăng worker CPU không giải quyết được nút thắt đó.

## 6. Thread pool cho công việc CPU-bound

Một thread pool giữ sẵn một nhóm worker để thực hiện công việc thay vì tạo thread mới cho từng task. Với workload CPU-bound, pool thường được cấu hình gần với số CPU logic thực sự có thể sử dụng, rồi điều chỉnh theo benchmark.

### Vì sao không tạo vô hạn worker?

CPU chỉ có thể thực thi một số luồng cùng lúc tương ứng với tài nguyên phần cứng và chính sách scheduler. Khi có quá nhiều worker runnable:

- Nhiều worker tranh cùng thời gian CPU.
- Context switch tăng.
- Cache locality có thể xấu đi.
- Bộ nhớ dành cho stack và trạng thái thread tăng.
- Latency của từng task có thể tăng dù throughput không cải thiện.

### Số worker nên dựa trên CPU hiệu lực

Không nên chỉ lấy số CPU vật lý ghi trong thông số máy. Tiến trình có thể bị giới hạn bởi:

- Container CPU quota/cpuset.
- CPU affinity của thread/process.
- Processor group hoặc cấu hình hệ thống.
- Tải từ tiến trình khác.
- Giới hạn tài nguyên của nền tảng triển khai.

Số worker khởi đầu có thể dựa trên số CPU logic mà tiến trình được phép sử dụng, nhưng phải đo. SMT sibling, memory-bound workload và mức tranh chấp có thể làm số worker tối ưu khác với số logical CPU.

## 7. Thread pool và concurrency cho I/O-bound

Với I/O-bound, một thread có thể dành phần lớn thời gian bị block. Nếu pool có ít worker và tất cả worker đều chờ I/O, các task mới có thể không được xử lý dù CPU đang rảnh.

Có thể dùng:

- **Blocking worker pool:** nhiều worker để một số worker tiếp tục nhận việc trong lúc worker khác chờ. Cần giới hạn số thread và số thao tác đang chờ.
- **Asynchronous I/O:** dùng completion event hoặc callback để task nhường worker trong lúc I/O đang chờ.
- **Dedicated I/O threads/event loop:** một hoặc một số thread quản lý nhiều socket/handle và phân phối sự kiện.
- **Bounded queue và semaphore:** giới hạn số thao tác đang bay để bảo vệ dịch vụ phụ thuộc.

Không có một tỷ lệ thread cố định phù hợp cho mọi I/O-bound workload. Cần xét thời gian chờ trung bình, mức độ block, số kết nối, memory footprint, giới hạn file descriptor, connection pool và khả năng chịu tải của dịch vụ ngoài.

### Async I/O không có nghĩa không có thread

Một runtime có thể dùng:

- API bất đồng bộ của hệ điều hành, nhận thông báo khi thao tác hoàn tất.
- Một nhóm thread nội bộ để thực hiện các thao tác vốn blocking.
- Event loop kết hợp worker pool cho phần tính toán.

Vì vậy, từ “async” mô tả cách ứng dụng chờ và tiếp tục công việc, không nhất thiết nói rằng bên dưới không dùng thread. Cần xem runtime/API cụ thể.

## 8. Event loop và nguy cơ chặn luồng điều phối

Event loop thường xử lý sự kiện và callback trên một thread hoặc một nhóm thread điều phối. Nó có thể quản lý nhiều kết nối I/O đồng thời, nhưng mỗi callback chạy trên thread event loop cần kết thúc nhanh để các sự kiện khác được xử lý.

Nếu đưa công việc CPU-bound dài hoặc thao tác blocking vào event loop:

- Các callback khác phải chờ.
- Timer và timeout có thể bị trễ.
- I/O đã hoàn tất nhưng callback chưa được xử lý.
- Latency tăng dù số kết nối không đổi.

Một cách tổ chức thường gặp:

~~~mermaid
flowchart LR
    A["Event loop"] --> B["Nhận I/O completion"]
    B --> C["Xử lý callback ngắn"]
    C --> D{"Có việc CPU nặng?"}
    D -->|Không| A
    D -->|Có| E["CPU worker pool"]
    E --> F["Tính toán"]
    F --> G["Gửi kết quả về event loop"]
    G --> A
~~~

Event loop xử lý điều phối và I/O completion; worker pool xử lý phép tính nặng; kết quả được gửi về event loop để hoàn tất giao tiếp hoặc cập nhật trạng thái.

## 9. Workload hỗn hợp: tách giai đoạn thay vì dán một nhãn

Một request thực tế có thể chuyển đổi giữa CPU-bound và I/O-bound nhiều lần:

~~~text
Nhận request
    -> parse dữ liệu (CPU)
    -> gọi database (I/O)
    -> biến đổi kết quả (CPU)
    -> gọi dịch vụ ngoài (I/O)
    -> mã hóa response (CPU)
    -> gửi response (I/O)
~~~

Nếu một worker blocking thread thực hiện cả chuỗi, nó có thể bị giữ trong lúc chờ database hoặc mạng. Nếu dùng async I/O, task có thể suspend trong các giai đoạn chờ và dùng worker cho phần CPU khi cần.

Một kiến trúc thường gặp:

| Giai đoạn | Tài nguyên chính | Cách tổ chức có thể phù hợp |
| --- | --- | --- |
| Nhận và chờ request | Socket/network I/O | Event loop hoặc async I/O |
| Parse/validate | CPU và memory | CPU worker pool nếu xử lý nặng |
| Truy vấn database | Connection pool và I/O | Async client hoặc pool giới hạn |
| Biến đổi dữ liệu | CPU/memory bandwidth | CPU worker pool, batching hoặc vectorization |
| Gọi dịch vụ ngoài | Network và quota dịch vụ | Async I/O, timeout và concurrency limit |
| Trả response | Network I/O | Event loop hoặc async I/O |

Không phải mọi bước CPU nhỏ đều cần chuyển sang worker khác. Việc dispatch cũng có chi phí; hãy tách khi phần tính toán đủ nặng hoặc có nguy cơ chặn event loop.

## 10. Oversubscription và context switching

**Oversubscription** xảy ra khi số worker runnable hoặc số công việc cạnh tranh một tài nguyên vượt quá khả năng phục vụ của tài nguyên đó. Ví dụ, hàng trăm thread CPU-bound cùng tranh một nhóm nhỏ CPU logic.

Hệ quả có thể gồm:

- Context switching thường xuyên.
- Cache và TLB locality kém.
- CPU dành thời gian quản lý scheduler thay vì làm công việc hữu ích.
- Queue dài, latency tăng.
- Công bằng giữa task kém đi.

Context switch là cần thiết để scheduler chia sẻ CPU, nhưng chuyển đổi quá thường xuyên có thể làm tăng overhead. Không phải mọi context switch đều xấu; khi một thread chờ I/O, chuyển CPU cho thread khác là điều hữu ích.

### Oversubscription ở tầng khác

Ngay cả khi số thread hợp lý, hệ thống vẫn có thể oversubscribe:

- Quá nhiều request đang chờ database.
- Quá nhiều tác vụ đồng thời gửi tới một API có quota thấp.
- Quá nhiều job đang giữ buffer lớn.
- Quá nhiều connection cùng tranh một server.

Giới hạn concurrency phải đặt ở tài nguyên thực sự là nút thắt.

## 11. Queue, backpressure và head-of-line blocking

Khi tốc độ tạo công việc lớn hơn tốc độ hoàn thành, queue tăng. Nếu queue không có giới hạn, hệ thống có thể giữ ngày càng nhiều request và dữ liệu, làm latency và memory footprint tăng.

**Backpressure** là cơ chế làm chậm hoặc giới hạn bên gửi khi bên nhận không thể xử lý thêm. Ví dụ:

- Queue có dung lượng tối đa.
- Semaphore giới hạn số request đang thực thi.
- Connection pool giới hạn số truy vấn đồng thời.
- Producer bị block hoặc nhận tín hiệu từ chối khi queue đầy.
- Hệ thống áp dụng rate limit hoặc load shedding.

### Head-of-line blocking

Một công việc chậm ở đầu hàng đợi có thể khiến các công việc phía sau phải đợi, dù chúng có thể được xử lý độc lập. Đây là head-of-line blocking.

Ví dụ, một pool nhỏ nhận cả công việc CPU nặng và các tác vụ I/O ngắn. Nếu tất cả worker bị chiếm bởi CPU job dài hoặc thao tác blocking, các task nhẹ phải chờ. Có thể giảm vấn đề bằng cách phân loại workload, dùng pool riêng, ưu tiên phù hợp hoặc queue tách biệt.

Tách queue/pool cũng có chi phí: cấu hình phức tạp hơn, tài nguyên có thể bị phân mảnh và một pool rảnh trong khi pool khác quá tải. Cần đo trước khi tách.

## 12. Timeout, cancellation và retry trong I/O-bound workload

Thao tác I/O có thể chờ lâu hoặc không hoàn tất. Hệ thống cần quy định:

- **Timeout:** thời gian tối đa chờ một thao tác hoặc một giai đoạn.
- **Cancellation:** cách hủy công việc khi caller không còn cần kết quả.
- **Retry:** điều kiện và số lần thử lại khi lỗi tạm thời.
- **Deadline propagation:** truyền hạn chót của request qua các dịch vụ phụ thuộc.

Retry không giới hạn có thể khuếch đại quá tải: dịch vụ chậm làm request timeout, client retry, số request tăng thêm và dịch vụ càng chậm. Cần giới hạn retry, dùng backoff/jitter và phân biệt lỗi có thể retry với lỗi vĩnh viễn.

Cancellation cũng không có nghĩa thao tác bên dưới lập tức dừng. Một số API chỉ hủy việc chờ kết quả, trong khi thao tác I/O hoặc công việc thiết bị vẫn tiếp tục; cần hiểu semantics của API và dọn dẹp tài nguyên đúng cách.

## 13. Throughput và latency: tối ưu điều gì?

Hai chỉ số thường dùng:

- **Throughput:** số công việc hoàn tất trong một đơn vị thời gian.
- **Latency:** thời gian một công việc đi từ lúc bắt đầu đến lúc hoàn tất.

Tăng concurrency có thể làm throughput tăng đến khi tài nguyên bão hòa. Sau điểm đó, queue và tranh chấp có thể khiến throughput không tăng thêm, trong khi latency tiếp tục tăng.

~~~mermaid
flowchart LR
    A["Concurrency thấp"] --> B["Tăng concurrency"]
    B --> C["Throughput tăng"]
    C --> D["Tài nguyên đạt bão hòa"]
    D --> E["Queue và contention tăng"]
    E --> F["Latency tăng, throughput đi ngang hoặc giảm"]
~~~

Không nên chỉ tối ưu throughput trung bình nếu hệ thống có yêu cầu latency p95/p99. Một dịch vụ có thể xử lý nhiều request hơn nhưng làm một số request chờ rất lâu.

### Little's Law ở mức trực giác

Trong một hệ thống ổn định, quan hệ thường dùng là:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số công việc trung bình đang ở trong hệ thống.
- \(\lambda\): throughput hoặc tốc độ hoàn tất trung bình.
- \(W\): thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn tất trung bình 100 request mỗi giây và mỗi request ở trong hệ thống trung bình 0,2 giây, số request trung bình đang tồn tại trong hệ thống xấp xỉ 20. Đây là quan hệ cho hệ thống ổn định với cách đo cùng ranh giới; nó không tự cho biết số worker tối ưu hoặc thời gian CPU.

## 14. Cách đo để phân loại workload

Không nên chỉ nhìn CPU utilization để gắn nhãn. Hãy kết hợp:

| Chỉ số | CPU-bound thường biểu hiện | I/O-bound thường biểu hiện |
| --- | --- | --- |
| CPU utilization | Cao trên CPU được cấp, nếu có đủ việc | Có thể thấp hoặc dao động do thời gian chờ |
| Thread state | Nhiều worker runnable/running | Nhiều worker blocked/waiting hoặc task suspended |
| I/O latency | Có thể không phải nút thắt chính | Thường ảnh hưởng trực tiếp đến tiến độ |
| Queue depth | Queue chờ CPU/worker có thể tăng | Queue chờ I/O, connection hoặc dịch vụ có thể tăng |
| Throughput khi tăng worker | Có thể tăng đến mức CPU bão hòa rồi đi ngang | Có thể tăng khi overlap chờ, đến khi dịch vụ ngoài bão hòa |
| CPU time / wall-clock time | Tỷ lệ thường cao hơn | Tỷ lệ thường thấp hơn do thời gian chờ |

Một công việc có thể bị giới hạn bởi lock hoặc memory bandwidth mà CPU utilization không cao. Đây không nhất thiết là I/O-bound; cần xác định nó đang chờ tài nguyên nào.

### Quy trình đo

1. Xác định ranh giới công việc: một request, một job hay một giai đoạn.
2. Đo wall-clock time và CPU time cho cùng mẫu dữ liệu.
3. Ghi thời gian chờ mạng, đĩa, database, lock và connection pool nếu có.
4. Theo dõi CPU utilization theo CPU hiệu lực, thread state và run queue.
5. Đo queue depth, throughput, latency p50/p95/p99 và lỗi timeout.
6. Tăng concurrency theo từng mức và quan sát điểm bão hòa.
7. Thử riêng các giai đoạn CPU và I/O để tìm đúng nút thắt.

## 15. Ví dụ lựa chọn cách lập lịch

### Ví dụ A — Mã hóa ảnh hàng loạt

Mỗi ảnh cần nhiều phép tính và hầu như không phải chờ dịch vụ ngoài. Đây là workload thiên về CPU.

Có thể chia ảnh thành các job độc lập và dùng CPU worker pool. Bắt đầu với số worker gần số CPU logic được cấp, rồi đo throughput, CPU utilization, memory bandwidth và latency. Nếu thêm worker làm throughput đi ngang nhưng latency tăng, pool có thể đã quá lớn.

### Ví dụ B — Gateway gọi nhiều dịch vụ

Gateway nhận request, gọi nhiều API và chờ phản hồi. Đây là workload thiên về I/O trong giai đoạn chờ.

Async I/O hoặc event loop có thể quản lý nhiều request đang chờ mà không cần một thread bị block cho mỗi request. Cần giới hạn số request đồng thời, connection pool, timeout và retry để tránh quá tải dịch vụ phụ thuộc.

### Ví dụ C — Đọc dữ liệu rồi phân tích

Ứng dụng đọc tệp hoặc object storage, sau đó parse và tính toán. Đây là workload hỗn hợp.

Có thể dùng I/O pipeline để đọc bất đồng bộ, sau đó đưa dữ liệu đã sẵn sàng vào CPU worker pool. Kích thước queue giữa hai giai đoạn cần giới hạn để không nạp quá nhiều dữ liệu vào RAM khi phần CPU chưa xử lý kịp.

### Ví dụ D — Một worker pool bị kẹt

Một pool có 8 worker. Tất cả worker thực hiện thao tác database blocking kéo dài; CPU còn rảnh nhưng các task mới không có worker để chạy.

Tăng CPU không giải quyết vấn đề nếu pool vẫn bị chiếm bởi I/O. Cần xem xét async database client, pool I/O riêng, giới hạn connection hoặc điều chỉnh worker theo giới hạn database.

## 16. Các nguyên tắc cấu hình

1. **Phân loại theo giai đoạn:** request có thể vừa CPU-bound vừa I/O-bound; đo từng phần.
2. **CPU-bound:** ưu tiên tối ưu thuật toán và mức song song phù hợp số CPU hiệu lực.
3. **I/O-bound:** dùng cơ chế chờ không chiếm worker nếu runtime/API hỗ trợ; giới hạn thao tác đang chờ.
4. **Tách việc blocking:** không để thao tác blocking dài chiếm event loop hoặc pool dành cho task ngắn.
5. **Giới hạn queue:** đặt capacity, backpressure, timeout và cancellation.
6. **Bảo vệ dịch vụ phụ thuộc:** concurrency, connection pool và retry phải tôn trọng năng lực của database/API.
7. **Tránh oversubscription:** tính cả worker, thread nội bộ, container quota và các pool lồng nhau.
8. **Theo dõi tail latency:** p95/p99 và queue depth thường cho thấy bão hòa sớm hơn throughput trung bình.
9. **Điều chỉnh bằng benchmark:** thay đổi một yếu tố mỗi lần, chạy cùng workload và ghi nhận điểm bão hòa.
10. **Đánh giá toàn hệ thống:** tăng throughput của một pool không nên làm dịch vụ khác mất khả năng đáp ứng.

## 17. Bài tập tự kiểm tra

**Câu 1.** Một công việc CPU-bound thường có đặc điểm gì?

**Gợi ý trả lời:** Nó cần nhiều thời gian thực thi lệnh trên CPU; khi có đủ dữ liệu, tiến độ chủ yếu phụ thuộc năng lực tính toán và thời gian CPU được cấp.

**Câu 2.** Vì sao I/O-bound workload có thể hưởng lợi từ concurrency cao hơn?

**Gợi ý trả lời:** Nhiều thao tác có thể chờ I/O cùng lúc; runtime có thể cho công việc khác tiến triển trong khi một thao tác chờ, thay vì để worker bị block không làm việc hữu ích.

**Câu 3.** Concurrency có đồng nghĩa parallelism không?

**Gợi ý trả lời:** Không. Concurrency là nhiều công việc cùng tiến triển trong khoảng thời gian; parallelism là thực thi cùng lúc trên nhiều đơn vị xử lý.

**Câu 4.** Vì sao tăng số thread CPU-bound quá mức có thể làm hệ thống chậm hơn?

**Gợi ý trả lời:** Worker tranh CPU, context switch, cache contention và memory bandwidth; overhead có thể lớn hơn lợi ích song song.

**Câu 5.** Async I/O có nghĩa runtime không dùng thread không?

**Gợi ý trả lời:** Không. Runtime có thể dùng API bất đồng bộ của OS, event loop hoặc thread pool nội bộ để thực hiện thao tác blocking.

**Câu 6.** CPU utilization thấp nhưng request vẫn chậm có thể do đâu?

**Gợi ý trả lời:** Chờ database/network, connection pool cạn, queue dài, lock contention hoặc dịch vụ phụ thuộc chậm. Cần đo thời gian chờ và hàng đợi cụ thể.

**Câu 7.** Vì sao phải đặt giới hạn concurrency với dịch vụ ngoài?

**Gợi ý trả lời:** Quá nhiều request đang chờ có thể làm tăng queue, bộ nhớ, connection và tải của dịch vụ phụ thuộc, dẫn tới timeout và retry khuếch đại quá tải.

**Câu 8.** Nếu một event loop bị chặn bởi phép tính CPU dài, điều gì có thể xảy ra?

**Gợi ý trả lời:** Các callback và I/O completion khác bị trì hoãn; timer, timeout và latency đều có thể tăng. Phép tính nặng nên được chuyển sang worker phù hợp.

**Câu 9.** Khi nào nên tách CPU pool và I/O pool?

**Gợi ý trả lời:** Khi blocking I/O hoặc CPU job dài làm các loại task khác bị đói worker, và phép đo cho thấy tách pool cải thiện latency/throughput mà không gây phân mảnh tài nguyên.

## 18. Ghi nhớ

**CPU-bound** là công việc chủ yếu bị giới hạn bởi năng lực tính toán; **I/O-bound** là công việc dành phần đáng kể thời gian chờ tài nguyên hoặc sự kiện bên ngoài. CPU-bound thường cần mức song song phù hợp CPU hiệu lực; I/O-bound thường cần concurrency để chồng lấp thời gian chờ và giới hạn tài nguyên đang sử dụng.

Concurrency không đồng nghĩa parallelism, async không có nghĩa không dùng thread, và CPU utilization thấp không tự chứng minh thiếu worker. Hãy xác định đúng nơi công việc đang chờ, theo dõi queue, throughput và tail latency, rồi điều chỉnh worker pool, event loop, concurrency limit và backpressure theo workload thực tế.
