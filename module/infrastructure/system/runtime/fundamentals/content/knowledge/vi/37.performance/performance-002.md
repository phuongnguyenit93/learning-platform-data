# Phân biệt thời gian chạy trên CPU với thời gian chờ

## 1. Một thao tác mất bao lâu và CPU thực sự làm việc bao lâu?

Khi một request mất 2 giây mới hoàn tất, điều đó không có nghĩa CPU đã tính toán liên tục trong 2 giây. Chương trình có thể chỉ dùng CPU vài mili giây rồi dành phần lớn thời gian chờ network, disk, database, lock, queue, timer hoặc scheduler. Ngược lại, một phép tính có thể dùng gần như toàn bộ thời gian trôi qua trên CPU.

Hai khái niệm cần phân biệt:

- **Wall-clock time (thời gian thực trôi qua):** khoảng thời gian từ mốc bắt đầu tới mốc kết thúc mà người quan sát đo được.
- **CPU time (thời gian CPU):** tổng thời gian CPU thực sự thực thi instruction thay mặt process hoặc thread trong phạm vi đo.

Wall-clock time trả lời “đã mất bao lâu?”. CPU time trả lời “CPU đã thực thi trong bao lâu?”. Hai đại lượng này phục vụ những câu hỏi hiệu năng khác nhau. Chỉ nhìn thời gian request hoàn tất sẽ không biết bottleneck là computation hay waiting.

Bài học thuộc chương **Hiệu năng** của mô-đun **RUNTIME_FUNDAMENTALS**, tìm hiểu runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể. Các khái niệm áp dụng cho process, thread, worker, event loop, task, service và mọi chương trình có thể phải chờ tài nguyên hoặc hệ thống bên ngoài.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Wall-clock time** | Thời gian thực trôi qua giữa hai mốc |
| **CPU time** | Thời gian CPU thực thi thay mặt execution context |
| **User CPU time** | CPU time dùng để thực thi code ở user mode |
| **System CPU time** | CPU time dùng để thực thi code kernel thay mặt process |
| **Elapsed time** | Thời gian đã trôi qua, thường được đo bằng monotonic clock |
| **Waiting time** | Thời gian execution context chờ điều kiện hoặc tài nguyên |
| **Runnable delay** | Thời gian đã sẵn sàng chạy nhưng chưa được scheduler cấp CPU |
| **I/O wait** | Thời gian chờ thao tác hoặc sự kiện I/O |
| **CPU-bound** | Công việc chủ yếu bị giới hạn bởi năng lực CPU |
| **I/O-bound** | Công việc chủ yếu bị giới hạn bởi I/O hoặc dependency bên ngoài |
| **Contention** | Nhiều execution context tranh cùng tài nguyên |

## 2. Wall-clock time

Wall-clock time là khoảng thời gian một thao tác chiếm trên timeline thực tế:

\[
T_{\text{wall}} = t_{\text{end}} - t_{\text{start}}
\]

Ví dụ, một request bắt đầu lúc 10:00:00.000 và kết thúc lúc 10:00:01.250 thì elapsed wall time là 1,25 giây.

Khoảng thời gian đó vẫn trôi qua khi thread:

- Đang được CPU thực thi.
- Đang runnable nhưng chờ scheduler.
- Đang chờ file hoặc network I/O.
- Đang chờ lock, semaphore hoặc condition.
- Đang chờ connection pool hoặc queue.
- Đang sleep hoặc chờ timer.
- Đang chờ service khác phản hồi.

### 2.1. Wall time phản ánh trải nghiệm đầu cuối

Người dùng thường quan tâm request mất bao lâu để nhận kết quả, nên wall-clock latency rất quan trọng. Một service có CPU time thấp nhưng wall time cao vẫn có thể tạo trải nghiệm chậm.

### 2.2. Wall time không cho biết CPU đã làm gì

Một request mất 5 giây có thể gồm 20 ms CPU và gần 5 giây chờ database. Request khác cũng mất 5 giây nhưng dùng 4,8 giây CPU để tính toán. Cùng wall time nhưng hướng xử lý khác nhau.

### 2.3. Đo elapsed time bằng clock phù hợp

Duration nên được đo bằng monotonic clock hoặc timer API dành cho elapsed time. Wall clock theo lịch có thể bị chỉnh bởi đồng bộ thời gian, quản trị viên hoặc thay đổi timezone. Nếu đồng hồ nhảy trong lúc đo, phép trừ timestamp lịch có thể cho kết quả sai.

## 3. CPU time

CPU time tích lũy thời gian CPU thực sự chạy code thay mặt process/thread. Trong lúc một thread bị block hoặc không được scheduler cấp CPU, CPU time của thread đó thường không tăng.

### 3.1. User CPU time

User CPU time là thời gian CPU thực thi code ở user mode, ví dụ:

- Tính toán số học.
- Parse hoặc serialize dữ liệu.
- Mã hóa/giải mã.
- Xử lý ảnh hoặc nén dữ liệu.
- Chạy vòng lặp ứng dụng.
- Thực thi code runtime/JIT ở user space.

### 3.2. System CPU time

System CPU time là thời gian CPU thực thi code kernel thay mặt process, ví dụ:

- Xử lý system call.
- Copy dữ liệu qua một số đường I/O.
- Quản lý socket, file descriptor hoặc memory mapping.
- Xử lý một phần network/filesystem operation.
- Chuyển đổi trạng thái hoặc thao tác kernel object.

Một chương trình có thể có system CPU time đáng kể khi thực hiện nhiều I/O nhỏ, syscall dày đặc hoặc network processing. Vì vậy chỉ xem user CPU time có thể bỏ sót một phần chi phí.

### 3.3. Tổng CPU time

Trong cách đo phổ biến:

\[
T_{\text{CPU}} = T_{\text{user}} + T_{\text{system}}
\]

Định nghĩa chi tiết phụ thuộc OS và công cụ. Một số metric còn tính CPU time của child process, thread hoặc execution context theo quy tắc riêng; cần đọc đúng semantics của counter.

### 3.4. CPU time không phải số chu kỳ CPU

CPU time đo thời gian thực thi được quy cho process/thread, không trực tiếp cho biết số instruction, cycle, IPC hoặc hiệu quả của microarchitecture. Hai đoạn code có cùng CPU time có thể thực hiện lượng công việc khác nhau do CPU frequency, cache miss, vectorization và instruction mix.

## 4. Ví dụ đơn giản: cùng wall time, CPU time khác nhau

Giả sử hai request đều mất 1 giây:

| Request | Wall time | CPU time | Phần lớn thời gian |
|---|---:|---:|---|
| A | 1.000 ms | 950 ms | CPU execution |
| B | 1.000 ms | 25 ms | Waiting |

Request A gần như dùng CPU liên tục. Request B chỉ dùng CPU một phần nhỏ rồi chờ I/O hoặc dependency. Tối ưu thuật toán có thể giúp A; với B, cần tìm điều kiện chờ và giảm thời gian dependency.

### 4.1. Ví dụ CPU-bound

~~~text
start timer
start CPU timer

result = compute_large_dataset()

stop CPU timer
stop wall timer
~~~

Nếu wall time và CPU time gần nhau trên một thread, thao tác có thể CPU-bound. Tuy nhiên, cần tính cả scheduler delay và các thread phụ trước khi kết luận.

### 4.2. Ví dụ I/O-bound

~~~text
start timer
start CPU timer

response = wait_for_remote_service()

stop CPU timer
stop wall timer
~~~

Nếu wall time dài nhưng CPU time thấp, thời gian chờ remote service có thể chiếm phần lớn. CPU optimization của caller không làm server bên kia phản hồi nhanh hơn.

## 5. Phân rã thời gian của một execution context

Với một thread đơn giản và các khoảng không chồng lấn, elapsed time có thể được nhìn như tổng của nhiều phần:

~~~text
Elapsed wall time
    |
    +-- CPU execution
    |      +-- user mode
    |      +-- kernel mode
    |
    +-- Runnable, waiting for scheduler
    |
    +-- Blocked on lock / condition / semaphore
    |
    +-- Waiting for I/O / dependency
    |
    +-- Sleeping / timer wait
    |
    +-- Other queueing or orchestration delay
~~~

Đây là mô hình phân loại để điều tra, không phải một phép trừ có thể áp dụng máy móc cho mọi process. Một số công cụ gộp các trạng thái; một số khoảng chờ có thể được đo ở layer khác; một process đa thread có thể có nhiều khoảng thời gian đồng thời.

### 5.1. Không phải toàn bộ phần chênh lệch đều là I/O wait

Nếu wall time lớn hơn CPU time, phần chênh lệch có thể gồm lock wait, scheduler delay, sleep, queueing, network, I/O và thời gian chờ dependency. Không thể gọi toàn bộ phần chênh lệch là “disk wait” nếu chưa có bằng chứng.

### 5.2. Định nghĩa phạm vi trước khi cộng

Muốn phân rã latency, các thành phần phải dùng cùng boundary và không đếm trùng. Ví dụ queue wait ở gateway và queue wait trong worker pool là hai khoảng khác nhau; dependency span có thể nằm bên trong request span. Cộng metric không cùng semantics sẽ tạo tổng lớn hơn hoặc nhỏ hơn thực tế.

## 6. Running, Runnable và Waiting ảnh hưởng CPU time thế nào?

| State khái quát | CPU time | Wall time |
|---|---|---|
| **Running** | Tăng khi CPU thực thi thread | Tăng |
| **Runnable/Ready** | Thường không tăng khi đang chờ CPU | Tăng |
| **Blocked/Waiting** | Thường không tăng trong lúc chờ | Tăng |
| **Sleeping/Timed waiting** | Thường không tăng trong lúc ngủ | Tăng |
| **Terminated** | Không tăng nữa | Timeline của process vẫn tiếp tục |

Tên state cụ thể phụ thuộc OS/runtime. `Running` có thể là trạng thái tại một CPU sampling point; `Runnable` có thể được biểu diễn là ready hoặc run queue; một runtime async có thể có state task riêng.

### 6.1. Runnable delay là một dạng chờ

Thread có thể không bị block trên lock hay I/O nhưng vẫn không chạy vì scheduler chưa cấp CPU. Nguyên nhân có thể là CPU contention, CPU quota, priority, host overcommit hoặc quá nhiều runnable threads.

### 6.2. Waiting thường không tiêu thụ CPU

Thread chờ condition hoặc socket completion thường không thực thi instruction liên tục. Nếu code dùng polling hoặc spin-wait, nó có thể tiêu thụ CPU dù về mặt logic đang chờ điều kiện.

### 6.3. Spin-wait là trường hợp đặc biệt

Spin-wait liên tục kiểm tra điều kiện trong vòng lặp. Wall time và CPU time có thể gần nhau dù công việc hữu ích không tiến triển. Vì vậy CPU time cao không đồng nghĩa CPU đang tạo ra kết quả hữu ích.

## 7. Waiting time gồm những loại nào?

“Waiting time” là tên chung cho nhiều nguyên nhân chờ khác nhau:

| Loại chờ | Ví dụ | Bằng chứng nên xem |
|---|---|---|
| **Queue wait** | Request chờ worker hoặc connection | Queue depth, oldest age, waiter count |
| **Lock wait** | Chờ mutex/monitor | Stack, lock owner, contention duration |
| **Condition/event wait** | Chờ signal hoặc completion | Wait reason, producer, event lifecycle |
| **I/O wait** | Chờ file, socket hoặc device | I/O latency, completion, OS tracing |
| **Network wait** | Chờ remote service | Trace spans, connect/read latency |
| **Pool wait** | Chờ connection/thread/resource | Active/idle pool, acquire latency |
| **Timer/sleep** | Chờ deadline hoặc backoff | Timer schedule, timeout policy |
| **Scheduler delay** | Runnable nhưng chưa được cấp CPU | Run queue, CPU quota, scheduling metrics |
| **Rate-limit wait** | Chờ quota hoặc token | Limiter state, throttle counters |

Các loại chờ có thể nối tiếp hoặc lồng nhau. Một request có thể chờ connection pool rồi sau đó chờ database query; hai khoảng này cần được phân biệt.

## 8. CPU-bound và I/O-bound

### 8.1. CPU-bound workload

Workload CPU-bound chủ yếu bị giới hạn bởi tốc độ thực thi CPU. Ví dụ:

- Nén/giải nén dữ liệu.
- Hashing hoặc cryptographic computation.
- Render hoặc transform ảnh.
- Parse dữ liệu lớn.
- Simulation và numerical computation.
- Xử lý batch trong bộ nhớ.

Dấu hiệu thường gặp:

- CPU time chiếm tỷ lệ lớn trong wall time của execution context.
- CPU utilization cao ở các core được dùng.
- Sampled profile tập trung ở một số function.
- Tăng CPU capacity có thể tăng throughput cho tới bottleneck tiếp theo.

### 8.2. I/O-bound workload

Workload I/O-bound thường dành phần lớn wall time chờ dữ liệu hoặc dịch vụ:

- Đọc file từ storage chậm.
- Chờ database query.
- Chờ HTTP/RPC response.
- Đọc message từ broker.
- Chờ thiết bị hoặc network.

Dấu hiệu:

- Wall time cao nhưng CPU time thấp.
- Stack thường xuất hiện ở wait primitive hoặc client I/O.
- Dependency latency hoặc queue wait tăng.
- CPU utilization có thể thấp dù request latency cao.

### 8.3. Workload hỗn hợp

Nhiều workload vừa xử lý CPU vừa chờ I/O. Ví dụ server nhận request, parse JSON, gọi database, tính toán kết quả và serialize response. Cần phân rã từng phase thay vì gắn nhãn toàn service là CPU-bound hoặc I/O-bound.

## 9. Lock contention và thời gian chờ đồng bộ

Thread có thể mất nhiều wall time để chờ lock nhưng dùng rất ít CPU. Một critical section quá dài hoặc lock dùng chung cho nhiều worker có thể làm throughput giảm.

### 9.1. Dấu hiệu lock contention

- CPU time của waiter thấp trong khi wall time cao.
- Nhiều thread có stack ở cùng lock/monitor.
- Lock owner giữ critical section lâu.
- Wait duration hoặc contention counter tăng.
- Throughput không tăng dù tăng số worker.

### 9.2. Tìm owner trước khi thay lock

Stack của waiter cho biết nó đang chờ ở đâu. Cần tìm thread giữ lock và xem owner đang:

- Chạy computation dài trong critical section.
- Thực hiện I/O khi vẫn giữ lock.
- Chờ lock khác.
- Bị scheduler trì hoãn.
- Chờ callback hoặc condition không thể xảy ra.

### 9.3. Chờ lock và spinlock khác nhau

Mutex có thể đưa thread vào trạng thái blocked. Spinlock có thể làm thread tiêu thụ CPU trong khi liên tục thử lấy lock. Vì vậy lock contention không phải lúc nào cũng hiện thành CPU time thấp.

## 10. Network và dependency wait

Một client gửi request tới remote service thường tiêu thụ CPU trong giai đoạn chuẩn bị request, sau đó chờ network và server xử lý.

Wall time có thể gồm:

1. DNS lookup.
2. Connection acquisition hoặc connect.
3. TLS handshake.
4. Request serialization và send.
5. Network transit.
6. Server-side queueing và processing.
7. Response transit và read.
8. Deserialization.

Không phải mọi API đều thực hiện đủ các bước trong mỗi request; connection reuse có thể bỏ qua một số bước. Distributed tracing giúp xác định thời gian ở caller, network hoặc dependency.

### 10.1. CPU thấp không có nghĩa dependency khỏe

Caller có thể dùng rất ít CPU vì phần lớn request đang chờ downstream. Cần theo dõi downstream latency, error, saturation và connection pool.

### 10.2. Timeout là wall-time policy

Timeout thường giới hạn thời gian chờ của một operation. Timeout không tự động chứng minh CPU đã ngừng, server đã hủy công việc hoặc tài nguyên đã được release. Cancellation và cleanup cần theo semantics của API.

## 11. Process CPU time và thread CPU time

OS có thể cung cấp CPU accounting ở nhiều cấp:

- **Process CPU time:** tổng CPU time được tính cho process.
- **Thread CPU time:** CPU time của một thread cụ thể.
- **Child process CPU time:** CPU time của child, nếu API/counter có tính.
- **System-wide CPU time:** thời gian CPU trên toàn hệ thống theo các mode.

### 11.1. Process CPU time là tổng của các thread

Trong process đa thread, nhiều thread có thể chạy đồng thời trên các core khác nhau. Tổng CPU time của process là tổng thời gian CPU được tính cho các thread trong phạm vi đo, nên có thể lớn hơn wall-clock elapsed time.

Ví dụ, bốn thread cùng chạy CPU trong hai giây có thể tích lũy gần tám CPU-seconds trong hai giây wall time, nếu cả bốn thực sự được chạy liên tục trên bốn core.

### 11.2. Thread CPU time giúp tìm worker nóng

Process CPU time cao không cho biết thread nào đang tiêu thụ CPU. Per-thread CPU time hoặc sampled profile giúp tìm worker, event loop hoặc background thread gây tải.

### 11.3. Process CPU time không tự phân bổ cho request

Một process phục vụ nhiều request đồng thời. CPU time của process gộp tất cả thread và background work; không thể chia đều cho từng request nếu không có instrumentation hoặc tracing phù hợp.

## 12. CPU utilization và cách diễn giải

CPU utilization biểu thị phần năng lực CPU được dùng trong một khoảng đo. Cách hiển thị có thể khác giữa OS và công cụ.

Một cách tính khái quát cho process:

\[
\text{CPU cores used} \approx
\frac{\Delta T_{\text{process CPU}}}{\Delta T_{\text{wall}}}
\]

Nếu process dùng 2 CPU-seconds trong 1 giây wall time, nó tiêu thụ trung bình tương đương khoảng hai logical CPU trong khoảng đó.

### 12.1. Phần trăm CPU có thể vượt 100%

Một số công cụ chuẩn hóa 100% thành một logical CPU; process chạy trên nhiều core có thể hiển thị 200%, 400% hoặc hơn. Công cụ khác chuẩn hóa theo tổng CPU capacity của máy và hiển thị tối đa 100%. Phải biết convention trước khi so sánh.

### 12.2. Container CPU quota

Process trong container có thể bị giới hạn CPU quota thấp hơn số core host. Nó có thể runnable nhưng bị throttled khi hết quota trong period. Host CPU tổng còn rảnh không có nghĩa container được dùng thêm CPU.

### 12.3. CPU utilization thấp vẫn có thể là saturation ở một tài nguyên khác

Service có thể bị giới hạn bởi database connection, lock, disk, network hoặc rate limit. CPU thấp chỉ nói CPU không được dùng nhiều; nó không nói toàn hệ thống còn capacity.

## 13. Async execution: task chờ nhưng thread vẫn chạy

Trong runtime bất đồng bộ, một task có thể tạm dừng tại I/O await/future và nhường OS thread cho task khác. Vì vậy thời gian task chờ không nhất thiết là thời gian một OS thread bị block.

~~~mermaid
flowchart TD
    A["OS worker thread"] --> B["Scheduler"]
    B --> C["Task A executes"]
    C --> D["Task A awaits I/O"]
    D --> E["Task A suspended"]
    B --> F["Task B executes on same thread"]
    G["I/O completion"] --> H["Task A becomes runnable"]
    H --> B
~~~

### 13.1. Task wall time và thread CPU time khác nhau

Một task có thể sống 500 ms, chỉ tiêu thụ 4 ms CPU, còn lại chờ network. Trong 500 ms đó, OS thread có thể chạy hàng trăm task khác. Thread CPU time không thể được gán nguyên cho task A.

### 13.2. Blocking call trong async worker

Nếu task gọi API blocking trên event-loop/worker thread, OS thread bị giữ trong lúc chờ. Điều này khác với await không blocking, nơi scheduler có thể chạy task khác.

### 13.3. Đo task-level CPU

Muốn biết CPU time của logical task khi nó có thể chuyển thread, cần instrumentation ở runtime/scheduler hoặc profiler có khả năng theo dõi execution context. Không nên dùng CPU time của thread làm CPU time của task nếu thread multiplex nhiều task.

## 14. Queue wait và thời gian xử lý

Một công việc có thể được nhận vào hệ thống trước khi worker bắt đầu xử lý. Khi đó wall time của công việc gồm queue wait và service time:

\[
T_{\text{job}} = T_{\text{queue}} + T_{\text{service}}
\]

Trong service time, công việc có thể tiếp tục gồm CPU execution và các lần chờ I/O/lock/dependency.

### 14.1. Queue wait không phải CPU time

Request nằm trong queue thường chưa được worker xử lý nên không tích lũy CPU time của worker. Tuy vậy wall-clock age của request vẫn tăng.

### 14.2. Queue có thể nằm ở nhiều tầng

Gateway, worker pool, connection pool, database và remote service đều có thể queue. Chỉ đo một queue sẽ không giải thích được toàn bộ latency.

### 14.3. Phân biệt queue wait và scheduler delay

Queue wait là công việc chưa được worker lấy ra. Scheduler delay là thread đã runnable nhưng chưa được CPU chạy. Hai khoảng này xảy ra ở tầng khác nhau và cần metric riêng.

## 15. Đo CPU time và wall time đúng cách

### 15.1. Dùng hai loại timer phù hợp

Để đo một operation:

1. Ghi monotonic timestamp khi bắt đầu.
2. Lấy CPU-time counter phù hợp với process/thread nếu cần.
3. Chạy operation.
4. Ghi monotonic timestamp khi kết thúc.
5. Lấy CPU-time counter lần nữa.
6. Tính elapsed wall time và delta CPU time.

~~~text
wall_start = monotonic_now()
cpu_start  = thread_or_process_cpu_time()

perform_operation()

cpu_end  = thread_or_process_cpu_time()
wall_end = monotonic_now()

wall_elapsed = wall_end - wall_start
cpu_elapsed  = cpu_end - cpu_start
~~~

Tên API thực tế phụ thuộc OS/runtime. Nếu operation có thể chuyển qua nhiều thread, thread CPU counter không đủ; có thể cần process CPU counter hoặc task-aware instrumentation.

### 15.2. Đo đúng scope

Không bắt đầu wall timer sau khi request đã chờ queue nếu mục tiêu là end-to-end latency. Không dùng process CPU delta để đại diện cho một request nếu process còn xử lý request khác đồng thời.

### 15.3. Đo lặp lại

Một phép đo đơn lẻ dễ bị ảnh hưởng bởi cache, scheduler, JIT warm-up, GC, network jitter hoặc background load. Cần lặp đủ mẫu, phân loại workload và xem phân phối thay vì chỉ một số đo.

### 15.4. Overhead của instrumentation

Timer, profiler, trace và stack capture có chi phí. Đo quá dày có thể làm thay đổi chính workload đang quan sát. Dùng sampling hoặc instrumentation có kiểm soát khi overhead đáng kể.

## 16. Profiling: tìm CPU work và waiting

### 16.1. CPU sampling profiler

CPU profiler lấy mẫu những thread đang chạy trên CPU. Function xuất hiện thường xuyên trong mẫu thường tiêu thụ phần đáng kể CPU time. Đây là công cụ hữu ích để tìm hot path.

CPU sampling thường không cho biết đầy đủ thời gian chờ I/O hoặc lock vì thread đang blocked có thể không được lấy CPU sample.

### 16.2. Wall-clock profiler

Wall-clock sampling có thể lấy stack của thread bất kể thread đang chạy hay chờ, tùy công cụ. Nó giúp tìm call path chiếm thời gian thực trôi qua, nhưng cần kết hợp state/wait reason để phân biệt CPU với waiting.

### 16.3. Off-CPU profiling

Off-CPU profiling tập trung vào khoảng thời gian execution context không chạy trên CPU, có thể ghi nhận stack lúc bắt đầu/chấm dứt block hoặc wait. Nó hữu ích để tìm lock, I/O và scheduler delay, nhưng khả năng và độ chính xác phụ thuộc OS/tool.

### 16.4. Flame graph

Flame graph CPU thường biểu diễn phân bố CPU samples theo stack. Một frame rộng cho biết nhiều sample đi qua frame đó, không trực tiếp cho biết wall-clock latency của một request. Flame graph off-CPU/wall-clock có semantics khác; cần đọc đúng loại profile.

## 17. Tìm nguyên nhân khi wall time cao nhưng CPU time thấp

Đây thường là dấu hiệu công việc dành nhiều thời gian chờ, nhưng cần tìm chính xác điều kiện chờ:

1. Xem stack trace hoặc distributed trace.
2. Xác định thread/task đang blocked, waiting hay runnable.
3. Kiểm tra queue wait, pool acquire và dependency latency.
4. Tìm lock owner nếu có synchronization wait.
5. Kiểm tra DNS, connect, TLS, read/write và remote response.
6. Kiểm tra timer, retry/backoff và timeout.
7. Lấy nhiều snapshot để xác nhận chờ kéo dài.
8. Đối chiếu throughput, queue age và resource utilization.

Không nên tối ưu vòng lặp CPU nếu bằng chứng cho thấy request đang chờ connection pool hoặc remote service.

## 18. Tìm nguyên nhân khi CPU time cao

Nếu CPU time chiếm tỷ lệ lớn trong elapsed time hoặc process dùng nhiều core:

- Thu thập CPU profile.
- Xác định function và code path hot.
- Kiểm tra thuật toán, complexity và dữ liệu đầu vào.
- Tìm allocation/GC pressure nếu chúng làm tăng CPU.
- Kiểm tra lock spinning, retry loop và busy polling.
- Xem system CPU time nếu syscall/kernel overhead lớn.
- Đánh giá vectorization, batching, cache locality và parallelism.

CPU time cao không phải lúc nào cũng là computation hữu ích. Spin loop, repeated retry, excessive copying hoặc syscall churn đều tiêu thụ CPU mà không tạo thêm throughput tương xứng.

## 19. Ví dụ: CPU-bound xử lý dữ liệu

Một job xử lý 100 MB dữ liệu có số đo:

| Metric | Giá trị minh họa |
|---|---:|
| Wall time | 800 ms |
| Process CPU time | 760 ms |
| User CPU time | 730 ms |
| System CPU time | 30 ms |

CPU time gần wall time, nên job có thể CPU-bound. Bước tiếp theo là xem CPU profile để tìm parse, transform, compression hoặc allocation hotspot. Nếu chỉ tăng timeout, thời gian xử lý không giảm.

## 20. Ví dụ: I/O-bound chờ remote service

Một API gọi database có số đo:

| Metric | Giá trị minh họa |
|---|---:|
| Wall time | 1.500 ms |
| Thread CPU time | 18 ms |
| Database span | 1.300 ms |
| Queue/pool wait | 120 ms |
| Other overhead | 62 ms |

CPU time thấp trong khi wall time cao. Điều tra nên tập trung vào query plan, database load, connection pool, network và queue. Tối ưu CPU ở caller có thể chỉ tiết kiệm vài mili giây.

## 21. Ví dụ: lock contention giữa nhiều worker

Một request mất 600 ms wall time nhưng thread CPU time chỉ 12 ms. Thread dump cho thấy nhiều worker chờ cùng một mutex; owner giữ lock trong lúc cập nhật một cấu trúc chia sẻ lớn.

Hướng điều tra:

1. Xác định lock owner và thời gian giữ lock.
2. Xem có I/O hoặc callback nằm trong critical section không.
3. Đo contention duration và số waiter.
4. Giảm phạm vi critical section hoặc tách dữ liệu theo shard nếu phù hợp.
5. Kiểm tra tính đúng đắn sau khi thay đổi synchronization.

Tăng số worker có thể làm số waiter tăng và latency xấu hơn nếu lock vẫn là bottleneck.

## 22. Ví dụ: scheduler delay do CPU quota

Một container có CPU quota thấp. Thread thường runnable nhưng chưa được cấp CPU; wall time của request cao trong khi thread CPU time thấp. Host còn nhiều CPU idle nhưng container đã dùng hết quota trong chu kỳ hiện tại.

Điều tra:

- Xem CPU throttling metrics của container/cgroup.
- So sánh runnable delay và CPU time.
- Kiểm tra quota/period và concurrency.
- Đo latency trước/sau khi điều chỉnh budget hoặc giảm CPU demand.

Đây không phải I/O wait hay lock contention. Thread đã sẵn sàng chạy nhưng bị giới hạn bởi scheduling/resource policy.

## 23. Parallelism và CPU time có thể lớn hơn wall time

Với một thread chạy trong một giây, CPU time tối đa thường gần một giây nếu không có accounting đặc biệt. Với nhiều thread chạy song song, tổng CPU time có thể lớn hơn wall time.

Ví dụ, bốn thread cùng chạy computation trong 3 giây trên bốn core có thể tích lũy khoảng 12 CPU-seconds trong 3 giây wall time.

~~~text
Wall timeline:
0s -------------------------------- 3s
Thread 1: [ CPU CPU CPU CPU CPU CPU ]
Thread 2: [ CPU CPU CPU CPU CPU CPU ]
Thread 3: [ CPU CPU CPU CPU CPU CPU ]
Thread 4: [ CPU CPU CPU CPU CPU CPU ]

Aggregate CPU time ~= 4 threads * 3 seconds = 12 CPU-seconds
Wall time = 3 seconds
~~~

### 23.1. Không thể trừ aggregate CPU time khỏi wall time

Nếu process tích lũy 12 CPU-seconds trong 3 giây wall time, phép tính `3 - 12` không phải waiting time. CPU time là tổng trên nhiều thread, có thể chồng lấn theo thời gian.

### 23.2. Parallelism không đảm bảo speedup tuyến tính

Lock contention, memory bandwidth, cache coherence, scheduling và dependency tuần tự có thể giới hạn speedup. CPU time có thể tăng trong khi wall time giảm, vì nhiều core cùng làm việc.

### 23.3. Amdahl’s Law

Nếu một phần công việc bắt buộc tuần tự, tăng số core chỉ tăng tốc phần song song. Vì vậy cần đo CPU time, wall time và phần chờ/synchronization để xác định giới hạn thực tế.

## 24. Waiting có thể làm tăng chi phí CPU gián tiếp

Một thao tác chờ không tiêu thụ CPU trong lúc block, nhưng hệ thống có thể phát sinh CPU overhead xung quanh nó:

- Retry và reconnect.
- Polling hoặc busy wait.
- Context switch.
- Timer wake-up thường xuyên.
- Serialization lại khi retry.
- Repeated allocation và cleanup.
- Lock contention và cache-line bouncing.

Do đó, giảm waiting có thể giảm cả wall time lẫn CPU overhead. Ngược lại, thay blocking wait bằng polling quá dày có thể làm CPU time tăng mạnh.

## 25. Các lỗi đo lường thường gặp

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
|---|---|---|
| Coi wall time là CPU time | Wall time bao gồm mọi khoảng chờ | Đo riêng elapsed và CPU counters |
| Gọi mọi phần chênh lệch là I/O wait | Có lock, queue, scheduler, sleep và dependency wait | Phân loại wait reason |
| Dùng process CPU time cho một request | Process có nhiều request/thread đồng thời | Dùng task-aware instrumentation hoặc trace |
| Dùng thread CPU time cho coroutine | Coroutine có thể chuyển OS thread | Theo dõi logical task qua scheduler |
| Trừ aggregate CPU khỏi wall time | CPU time nhiều thread có thể chồng lấn | Phân tích theo thread và thời gian |
| Chỉ xem user CPU time | Bỏ qua kernel/system overhead | Xem user và system CPU time |
| Dùng wall clock để đo duration | Clock có thể bị chỉnh | Dùng monotonic timer |
| Kết luận CPU thấp nghĩa còn capacity | Dependency hoặc quota khác có thể saturation | Xem pool, queue, throttling và downstream |
| Kết luận CPU cao nghĩa computation hữu ích | Spin/retry/syscall churn cũng dùng CPU | Kết hợp CPU profile với completed work |
| Dùng một snapshot duy nhất | Không thấy trạng thái kéo dài hay thay đổi | Lấy mẫu theo thời gian |
| So sánh CPU % khác công cụ mà không hiểu scale | Một số tool chuẩn hóa theo core, số khác theo máy | Kiểm tra convention và quota |
| Bỏ request timeout khỏi phân tích | Tail waiting bị che | Ghi timeout và cancellation như outcome |

## 26. Quy trình phân tích hiệu năng bằng hai loại thời gian

1. Xác định operation và measurement boundary.
2. Đo wall-clock duration bằng monotonic clock.
3. Đo CPU time ở đúng scope: thread, process hoặc task.
4. Tách user CPU và system CPU nếu có.
5. So sánh CPU time với wall time, đồng thời xét parallelism.
6. Nếu CPU chiếm phần lớn, dùng CPU profiler để tìm hot path.
7. Nếu wall time cao nhưng CPU thấp, kiểm tra wait reason, queue, lock và dependency.
8. Nếu runnable delay cao, kiểm tra scheduler, CPU quota và host contention.
9. Lấy nhiều mẫu và đối chiếu throughput, latency, errors và resource metrics.
10. Thay đổi một bottleneck có bằng chứng rồi đo lại trên cùng workload.

### 26.1. Chọn hướng tối ưu theo bằng chứng

| Bằng chứng | Hướng tối ưu có thể phù hợp |
|---|---|
| CPU time cao, hot function rõ | Thuật toán, batching, data layout, vectorization |
| System CPU time cao | Giảm syscall/copy, batching I/O, xem kernel/network path |
| I/O wait cao | Storage/network/dependency, async I/O, caching phù hợp |
| Lock wait cao | Giảm critical section, sharding, synchronization design |
| Queue wait cao | Admission control, worker capacity, backpressure |
| Pool wait cao | Resource lifecycle, pool sizing, downstream capacity |
| Runnable delay/throttling cao | CPU quota, scheduler contention, concurrency budget |
| Retry/spin CPU cao | Retry policy, backoff, contention và progress condition |

Không nên chọn tối ưu chỉ dựa trên tên metric. Cần kiểm tra root cause và xác nhận thay đổi cải thiện outcome mà không làm giảm correctness hoặc tăng tải ở dependency khác.

## 27. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Request mất một giây nghĩa CPU chạy một giây.” | Request có thể dành phần lớn thời gian chờ. |
| “CPU time thấp nghĩa code đã tối ưu.” | CPU thấp có thể do dependency hoặc resource wait. |
| “Wall time trừ CPU time luôn bằng waiting time.” | Chỉ gần đúng trong phạm vi đơn giản; đa thread và khoảng chồng lấn làm phép trừ không hợp lệ. |
| “Process CPU time không thể lớn hơn elapsed time.” | Nhiều thread có thể tích lũy CPU time song song. |
| “Waiting luôn là I/O.” | Có thể là lock, queue, scheduler, timer, pool hoặc dependency. |
| “Runnable nghĩa CPU đang chạy thread.” | Runnable là sẵn sàng chạy nhưng chưa chắc được scheduler cấp CPU. |
| “CPU utilization thấp nghĩa service còn khỏe.” | Một tài nguyên khác có thể đã saturation. |
| “CPU utilization 100% có cùng nghĩa ở mọi tool.” | Có tool chuẩn hóa theo một core, có tool theo tổng máy. |
| “Async task waiting làm OS thread cũng phải chờ.” | Scheduler có thể dùng thread đó cho task khác. |
| “Thread CPU time là CPU time của task.” | Chỉ đúng nếu thread không multiplex công việc khác hoặc có attribution phù hợp. |
| “CPU profile giải thích mọi latency.” | CPU profile không tự giải thích off-CPU waiting. |
| “Tăng worker luôn tăng throughput.” | Có thể tăng contention và tải lên dependency. |
| “Timeout đồng nghĩa operation đã dừng.” | Operation có thể vẫn in-flight nếu cancellation chưa hoàn tất. |

## 28. Cách tư duy về CPU time và waiting time

~~~text
              OPERATION START
                    |
              WALL-CLOCK TIMER
                    |
           +--------+---------+
           |                  |
      CPU EXECUTION        NOT ON CPU
           |                  |
    USER / SYSTEM       RUNNABLE / WAITING
           |             LOCK / I/O / QUEUE
           |             TIMER / DEPENDENCY
           +--------+---------+
                    |
              OPERATION END
                    |
       COMPARE CPU TIME AND WALL TIME
                    |
       PROFILE CPU OR INVESTIGATE WAITS
                    |
             VERIFY IMPROVEMENT
~~~

Wall-clock time đo thời gian thực trôi qua của operation; CPU time đo phần thời gian CPU thực thi thay mặt process/thread. Khoảng chênh lệch trong một execution context đơn giản có thể gợi ý thời gian không chạy trên CPU, nhưng cần phân loại thành queue, lock, I/O, scheduler, timer hoặc dependency wait. Với process đa thread, aggregate CPU time có thể lớn hơn wall time và không thể dùng phép trừ đơn giản để suy ra waiting.

Khi phân tích runtime, hãy xác định **đang đo wall time hay CPU time, counter thuộc thread/process/task nào, có user và system CPU không, execution context đang running/runnable/blocked hay waiting, phần lớn latency nằm ở queue/lock/I/O/dependency nào và các thread có chạy song song hay không**. Kết hợp CPU profiling, off-CPU evidence, tracing và resource metrics giúp chọn đúng hướng tối ưu cho runtime của chương trình và phần mềm nói chung, độc lập với một ngôn ngữ lập trình cụ thể.
