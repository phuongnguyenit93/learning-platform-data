# Chọn số tác vụ theo CPU, I/O và tài nguyên đích

Một pipeline xử lý dữ liệu đọc sự kiện bán hàng, chuẩn hóa khóa, tra cứu sản phẩm, join bảng tham chiếu, gom nhóm và tính doanh thu. Khi một worker xử lý chậm, cách phản ứng dễ gặp là tăng từ 4 lên 16, rồi 64 hoặc 256 tác vụ song song. Thế nhưng nhiều tác vụ hơn **không nhất thiết** làm hệ thống nhanh hơn. CPU có thể đạt trần, hàng đợi chờ database phình to, connection pool cạn, bộ nhớ tạm tăng, và sink bị quá tải. Kết quả cuối thậm chí có thể sai nếu nhiều tác vụ cùng sửa một `HashMap` hoặc phát lại cùng một sự kiện.

Trong chương **Đồng thời và song song** của module **DATA_PROCESSING**, bài học này hướng dẫn cách chọn **số tác vụ đồng thời có căn cứ** theo khả năng CPU, thời gian chờ I/O, sức chứa của tài nguyên đích và yêu cầu tính đúng. Các nguyên tắc được áp dụng cho pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API; đồng thời phân biệt batch, streaming và phân tán, trạng thái, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **concurrency** (đồng thời), **parallelism** (song song thực sự), số thread, số task, số request *in flight*, số partition và kích thước hàng đợi.
2. Đo tỷ lệ **thời gian dùng CPU** và **thời gian chờ I/O** để đề xuất mức đồng thời ban đầu, thay vì chọn một con số tùy ý.
3. Áp dụng định luật Little và công thức dung lượng CPU như **ước lượng có điều kiện**, không xem chúng là bảo đảm throughput.
4. Giới hạn số task theo **connection pool, quota API, tốc độ sink, bộ nhớ, file descriptor, network và phân bố khóa**.
5. Viết Java 17 xử lý batch bằng executor, `CompletionService`, `Semaphore` và số task *in flight* được chặn trên.
6. Tránh race condition và lỗi kết quả do `HashMap` mutable, `parallelStream()`, state theo khóa, retry hoặc việc tổng hợp output không theo thứ tự.
7. Thiết kế backpressure và chính sách quá tải có thể quan sát, bảo vệ cả hệ nguồn và hệ đích.
8. So sánh cách chọn mức đồng thời trong batch, streaming, xử lý phân tán; kiểm thử bằng throughput, độ trễ, tài nguyên và bất biến dữ liệu.

## 2. Trước tiên phải phân biệt năm loại “số lượng”

| Khái niệm | Ví dụ | Nó giới hạn điều gì? |
|---|---|---|
| **Task** | Một file, một batch, một request tra cứu | Đơn vị công việc; có thể đang chờ trong queue |
| **Worker thread** | Thread Java đang chạy phép biến đổi | Số tác vụ có thể thực thi hoặc **bị chặn** cùng lúc trong pool |
| **CPU core/quota** | Container có khoảng 4 CPU hữu dụng | Năng lực thực thi CPU cùng lúc, không nhất thiết bằng số thread |
| **In-flight limit** | Tối đa 12 tác vụ đã nhận nhưng chưa hoàn thành | Khống chế cả active và queued task, giúp hạn chế bộ nhớ/backlog |
| **Partition/slot** | 8 partition Kafka, 4 task slot streaming | Mức song song do cách chia nguồn/state và engine cho phép |

**Concurrency** là nhiều công việc cùng đang tiến triển hoặc cùng tồn tại trong hệ thống; **parallelism** là thực sự chạy các phần việc tại cùng thời điểm trên các tài nguyên khác nhau. Một máy có 4 CPU có thể duy trì 100 request I/O đang chờ, nhưng không vì thế mà chạy được 100 phép tính CPU đồng thời với tốc độ của 100 core.

Một `ExecutorService` có 8 thread không có nghĩa pipeline chỉ nhận tối đa 8 tác vụ. Nếu hàng đợi không giới hạn, 100.000 task vẫn có thể được submit và giữ trong RAM, dù chỉ 8 task được chạy ở một thời điểm.

### 2.1. Ví dụ cùng 16 task nhưng trạng thái rất khác

```text
Tình huống A: 16 tác vụ nén file đang dùng CPU
  -> 4 CPU hữu dụng: nhiều thread cạnh tranh CPU

Tình huống B: 16 tác vụ gọi API, mỗi tác vụ chờ mạng 80 ms
  -> trong khi request chờ, CPU còn rảnh để xử lý request khác

Tình huống C: 16 tác vụ ghi database, pool còn 6 connection
  -> ít nhất một phần task sẽ chờ pool hoặc timeout
     tăng task không tạo thêm connection
```

Vì thế, câu hỏi đúng không phải chỉ là **“nên tạo bao nhiêu thread?”** mà là **“từng công đoạn được phép có bao nhiêu việc đang thực hiện, bao nhiêu request đến đích và bao nhiêu dữ liệu đang xếp hàng?”**

## 3. Lập bản đồ tài nguyên của pipeline trước khi chọn mức song song

Một đường xử lý điển hình:

```mermaid
flowchart LR
    A[Đọc file / message] --> B[Parse + chuẩn hóa]
    B --> C[Lọc + dedup]
    C --> D[Tra cứu / join]
    D --> E[GroupBy / tổng hợp]
    E --> F[Ghi database hoặc sink]
    G[CPU budget] -.-> B
    G -.-> C
    G -.-> E
    H[I/O + pool + API quota] -.-> A
    H -.-> D
    H -.-> F
    I[State + RAM + backpressure] -.-> C
    I -.-> E
```

| Công đoạn | Tài nguyên thường quyết định | Điều cần đo |
|---|---|---|
| Parse JSON/CSV, chuẩn hóa số và chuỗi | CPU, allocation, GC | CPU time/record, bytes allocated/record |
| Lọc, biến đổi thuần | CPU, memory bandwidth | Throughput/core, chi phí mỗi biến đổi |
| Dedup | State store, RAM hoặc disk, contention | Số ID đang giữ, thời gian lookup |
| Join bảng tham chiếu trong RAM | CPU, cache, memory | Kích thước index, fanout, hit rate |
| Join bằng truy vấn remote | Network, API, connection pool | Độ trễ gọi, request rate, error/429 |
| GroupBy/aggregate | CPU, keyed state, lock contention | Hot key, số nhóm, time/update |
| Ghi database/object store | I/O, pool, transaction, rate limit | Commit latency, throughput, retry |
| Checkpoint và shuffle phân tán | Disk/network, state backend | Checkpoint duration, spill bytes, shuffle bytes |

**Nút nghẽn tổng thể** có thể nằm ở công đoạn khác với công đoạn đang tăng thread. Nếu sink chỉ ghi bền vững được 2.000 bản ghi/giây thì upstream tạo 10.000 bản ghi/giây sẽ chủ yếu làm tăng backlog; phải điều tiết hoặc cải thiện sink, chứ không chỉ tăng số worker.

## 4. Chọn mức song song cho công việc CPU-bound

**CPU-bound** là công việc dành phần lớn thời gian để tính toán, ví dụ parsing nặng, mã hóa, hash nhiều dữ liệu hoặc áp hàng triệu quy tắc biến đổi trong bộ nhớ.

Nếu một container có `C` CPU thực sự sử dụng được, số thread **đang chạy CPU liên tục** thường bắt đầu quanh `C`, sau đó đo thực nghiệm. Ví dụ:

```text
CPU hữu dụng: 4 vCPU (theo quota/giới hạn triển khai)
Tác vụ: 100% tính toán, ít hoặc không block

Điểm thử ban đầu: 1, 2, 4, 6, 8 worker
Chọn theo throughput + p95 latency + CPU throttling + GC,
không mặc định 8 luôn tốt hơn 4.
```

### 4.1. CPU quota khác số CPU của máy vật lý

Một container có thể chạy trên máy 32 core nhưng chỉ được phân phối quota tương đương 4 CPU. `Runtime.getRuntime().availableProcessors()` là **tín hiệu tham khảo**, có thể bị ảnh hưởng bởi giới hạn container, JVM và cấu hình runtime; không nên thay cho việc kiểm tra quota/cgroup, quyền CPU thực tế và CPU throttling trong môi trường triển khai.

Trong hệ có hyper-threading, hai logical processor không nhất thiết tương đương hai core vật lý độc lập. Memory bandwidth, cache miss, đồng bộ lock và garbage collection có thể làm throughput tăng ít hoặc giảm khi số runnable thread vượt mức CPU phù hợp.

### 4.2. Ước lượng giới hạn throughput bởi CPU

Nếu mỗi sự kiện cần trung bình `D_CPU` giây CPU và có `C` CPU hữu dụng, giới hạn lý tưởng về số sự kiện mỗi giây là:

```text
throughputCPU <= C / D_CPU
```

Ví dụ: `C = 4`, `D_CPU = 0,020 s/event`:

```text
throughputCPU lý tưởng <= 4 / 0,020 = 200 event/s
```

Đây là **trần ước lượng theo CPU**, chưa trừ GC, scheduler, lock, serialization, context switching, hoạt động của các tiến trình khác hay chi phí lưu trạng thái. Khi muốn còn dư năng lực cho đột biến, không nên vận hành lâu dài đúng 100% của trần này. Mức headroom cụ thể cần quyết định từ SLA và số đo thực tế.

## 5. Chọn mức đồng thời cho công việc I/O-bound

Một phép xử lý I/O-bound có thể dùng vài mili-giây CPU nhưng chờ network, disk hoặc database hàng chục mili-giây. Trong lúc thread bị block, CPU có thể rảnh.

Ký hiệu:

- `C_time`: thời gian CPU trung bình của một task.
- `W_time`: thời gian task ở trạng thái chờ I/O, **không sử dụng CPU của task**.
- `P_cpu`: số CPU hữu dụng.

Một **heuristic khởi đầu** cho mô hình task blocking đồng nhất là:

```text
concurrencyCandidates ≈ P_cpu × (1 + W_time / C_time)
```

Ví dụ `P_cpu = 4`, `C_time = 20 ms`, `W_time = 80 ms`:

```text
4 × (1 + 80/20) = 20 worker đồng thời (ước lượng)
```

**Không chọn thẳng 20 theo công thức.** Kết quả này giả định CPU và I/O có thể chồng lấn lý tưởng, thời gian đo ổn định, mỗi task chạy một thread kiểu blocking, và **bỏ qua giới hạn của đích**. Nếu database chỉ cho 8 truy vấn hiệu quả đồng thời hoặc mỗi task giữ 20 MiB RAM, tạo 20 thread có thể làm tình hình tệ hơn.

Với API bất đồng bộ/non-blocking, số request *in flight* **không nhất thiết bằng số thread**. Một event loop có thể duy trì nhiều request chờ I/O mà không cần một thread bị block cho mỗi request. Do đó phải tách rõ giới hạn request, giới hạn connection, giới hạn CPU callbacks và giới hạn bộ nhớ.

### 5.1. Định luật Little để ước lượng in-flight

Trong hệ có trạng thái ổn định:

```text
L = λ × R
```

Trong đó:

- `L`: số công việc trung bình đang ở **trong ranh giới đo**.
- `λ`: tốc độ hoàn thành/đến ổn định (công việc/giây).
- `R`: thời gian trung bình một công việc ở trong ranh giới ấy (giây).

Nếu muốn xử lý `70 event/s` và mỗi event cần `0,10 s` từ lúc vào công đoạn tới lúc hoàn thành:

```text
L ≈ 70 × 0,10 = 7 tác vụ in flight trung bình
```

Để đạt mục tiêu đó trong điều kiện trên, mức giới hạn in-flight 7 có thể là rất sát; thử mức 8 hoặc cao hơn nếu tài nguyên cho phép, rồi đo. **L = λR là quan hệ trung bình**, không phải lời hứa rằng 7 thread sẽ đạt 70 event/s hoặc rằng p99 latency luôn bằng 100 ms. Queueing, độ biến động và retry có thể làm `R` tăng khi vượt công suất.

### 5.2. Khi throughput không tăng nữa

Nếu tăng concurrency từ 4 → 8 → 16 mà:

- Throughput gần như không tăng;
- p95/p99 latency tăng mạnh;
- Connection-pool wait, 429/503, timeout hoặc queue depth tăng;
- CPU throttling, GC hoặc lock contention tăng;

thì rất có thể hệ đã đi qua điểm làm việc hiệu quả. **Giảm concurrency**, giảm tốc độ nhận dữ liệu, chia batch khác đi hoặc tăng năng lực tài nguyên đích thường hợp lý hơn việc tiếp tục tăng thread.

## 6. Tài nguyên đích là một ràng buộc độc lập

Một phép join với bảng sản phẩm có thể gọi database để lấy thông tin danh mục. Dù CPU còn rảnh, số request song song vẫn bị ràng buộc bởi:

| Tài nguyên | Ví dụ ràng buộc | Nếu vượt |
|---|---|---|
| **DB connection pool** | 16 kết nối, cần giữ 4 cho tác vụ khác | Request đợi pool, timeout, tăng latency |
| **DB server** | Chỉ xử lý hiệu quả khoảng 10 truy vấn nặng cùng lúc | Contention, lock/I/O tăng, throughput giảm |
| **API quota** | 600 request/phút, burst tối đa 20 | 429, retry storm |
| **Sink throughput** | 3.000 dòng/giây bền vững | Backlog, flush chậm hoặc thất bại |
| **File descriptor** | Giới hạn file/socket mở | Lỗi mở file hoặc connection |
| **Network** | Băng thông/connection giới hạn | Chờ I/O, packet loss, timeout |
| **State RAM** | Bộ nhớ còn lại sau JVM/GC/queue | OOM, GC kéo dài |
| **Partition count** | Chỉ 8 partition có thể đọc độc lập | Không thể khai thác 64 consumer đọc độc lập theo cùng nhóm |

### 6.1. Không nên coi connection pool size là “công suất database”

Một pool 32 connection không có nghĩa database xử lý 32 truy vấn đồng thời hiệu quả. Connection pool chủ yếu giới hạn số connection được mượn; **năng lực thực** còn phụ thuộc query, index, lock, cache, disk và tải từ những ứng dụng khác.

Giả sử:

```text
Pool tối đa: 16 connection
Giữ dự phòng cho job khác: 4 connection
Số connection có thể dành cho bước join: tối đa 12
```

`12` là trần cấu hình cho bước này, **chưa phải mức tối ưu**. Có thể chỉ `6` query đồng thời cho throughput/latency tốt hơn nếu truy vấn gây tranh chấp I/O. Khi nhiều instance cùng chạy, cần tính tổng nhu cầu trên **toàn hệ**, không phải mỗi instance đều tự lấy đủ 12.

### 6.2. Rate limit khác concurrency limit

**Concurrency limit** nói có bao nhiêu request đồng thời. **Rate limit** nói có thể phát bao nhiêu request trong một khoảng thời gian:

```text
API: tối đa 600 request / phút
    -> trung bình 10 request / giây theo quota

Concurrency = 5 chưa đủ để tuân quota nếu mỗi request
chỉ mất 50 ms: client vẫn có thể gửi gần 100 request/s.
```

Để tôn trọng cả hai, có thể kết hợp **semaphore** giới hạn request đang xử lý và **token bucket/rate limiter** giới hạn tốc độ phát. Retry phải tiêu thụ ngân sách hợp lý, tôn trọng `Retry-After` nếu nhà cung cấp áp dụng, tránh các worker cùng retry theo nhịp gây *thundering herd*.

### 6.3. Nhiều ràng buộc cùng lúc

Giả sử đo được:

| Ràng buộc | Giá trị minh họa |
|---|---:|
| CPU hữu dụng | 4 CPU |
| CPU time/task | 20 ms |
| I/O wait/task | 80 ms |
| Heuristic từ CPU + wait | Khoảng 20 task |
| Giới hạn connection dành cho job | 12 |
| RAM còn dành cho task in-flight | 96 MiB |
| Bộ nhớ trung bình/tác vụ | 12 MiB |
| Trần từ RAM (theo giả định đo) | 8 task |
| Mục tiêu throughput | 70 task/s |
| Mean latency không queue | 100 ms |
| In-flight trung bình theo Little | Khoảng 7 |

**Ứng viên ban đầu: 8 tác vụ in-flight**, vì nhỏ hơn các trần 12 và 20, phù hợp ước lượng RAM, và cao hơn mức in-flight trung bình 7 cần để thử mục tiêu. Đây **không phải** chứng minh đạt 70 task/s: phải đo với dữ liệu thật và tính thêm queue, GC, biến động độ trễ, các thành phần khác trong pipeline.

Nếu tài nguyên đích chỉ cho 6 task đồng thời ở 100 ms/task, công suất lý tưởng khoảng `6 / 0,10 = 60 task/s`. Khi đó **không thể** vừa giữ giới hạn 6 vừa kỳ vọng 70 task/s ổn định mà không giảm latency, giảm chi phí request, batch/thay API hoặc tăng công suất đích.

## 7. Công thức thực dụng để chọn ứng viên ban đầu

Tập hợp các giới hạn thay vì lấy duy nhất một công thức:

```text
P_candidate = min(
    P_cpu_wait_heuristic,
    P_target_capacity,
    P_memory_budget,
    P_input_partition_limit,
    P_state_or_ordering_limit
)
```

Giải thích:

- `P_cpu_wait_heuristic`: từ CPU time, wait time, loại tác vụ blocking hay async.
- `P_target_capacity`: connection/request concurrency của DB/API/sink; còn có **rate limit riêng**.
- `P_memory_budget`: bộ nhớ còn lại sau heap state, buffers, cache, checkpoint, GC và phần dự phòng.
- `P_input_partition_limit`: số phần dữ liệu thực sự có thể thực hiện đồng thời.
- `P_state_or_ordering_limit`: giới hạn do một khóa/partition cần cập nhật theo thứ tự hoặc có lock chung.

Đây là **bài toán chọn điểm thử**, không phải một định lý đảm bảo thông lượng. Các giới hạn có thể không độc lập; ví dụ tăng thread làm latency API tăng, dẫn tới số request in-flight tăng tiếp theo Little, khiến tải và bộ nhớ còn nặng hơn.

### Số tác vụ đang chờ cũng là tài nguyên

Giả sử mỗi task trong queue giữ payload 200 KiB. Hàng đợi 50.000 task tiêu tốn gần `9,5 GiB` chỉ cho payload, chưa tính object, closures, futures, metadata và copy dữ liệu. Một `newFixedThreadPool(8)` dùng hàng đợi mặc định có thể **nhận rất nhiều task** nếu producer submit không kiểm soát; vì vậy phải giới hạn **cả outstanding/in-flight**, không chỉ số thread.

## 8. Backpressure và giới hạn hàng đợi

**Backpressure** là cơ chế cho upstream biết downstream không còn đủ năng lực nhận thêm công việc với tốc độ hiện tại. Nó khác việc lưu mọi event vào queue vô hạn rồi hy vọng sink tự bắt kịp.

Một mô hình đơn giản:

```mermaid
flowchart LR
    A[Producer đọc input] --> B{Còn slot in-flight?}
    B -->|Có| C[Submit task tới worker pool]
    B -->|Không| D[Chờ / tạm dừng poll nguồn]
    C --> E[CPU transform]
    E --> F[Semaphore: giới hạn gọi DB/API]
    F --> G[Sink / kết quả]
    G --> H[Trả slot cho producer]
    H --> B
```

Chính sách khi đầy:

| Chính sách | Cách hoạt động | Khi nào phù hợp |
|---|---|---|
| **Block/throttle producer** | Tạm ngừng submit/đọc tiếp cho tới khi còn slot | Dữ liệu cần xử lý đầy đủ và nguồn cho phép backpressure |
| **Bounded queue + reject** | Trả lỗi hoặc không nhận task mới | Có giao thức retry ở upstream, không được bỏ dữ liệu âm thầm |
| **CallerRunsPolicy** | Thread submit tự thực thi task khi pool/queue đầy | Có thể làm producer chậm lại; phải xét thread caller và nguy cơ lock/deadlock |
| **Rate limiter** | Kiểm soát tốc độ cấp request | Hữu ích với API quota hoặc write QPS |
| **Spill/durable queue** | Chuyển backlog xuống storage bền vững | Khi burst vượt RAM nhưng vẫn cần giữ dữ liệu |
| **Drop/sampling** | Bỏ bớt dữ liệu theo hợp đồng | Chỉ dùng khi nghiệp vụ cho phép mất mẫu/độ chính xác |

Không dùng `CallerRunsPolicy` một cách máy móc trong callback đang giữ lock hoặc thread xử lý bắt buộc phản hồi nhanh; task bị chạy ngay trên thread caller có thể kéo dài thời gian giữ lock hoặc làm nghẽn event loop. Với queue bền vững, vẫn phải có quota và chính sách khi ổ đĩa đầy.

### Backpressure phải nối được qua toàn pipeline

Nếu producer đọc 10.000 event/s, phép join chỉ xử lý 2.000 event/s và sink ghi 1.500 event/s, giới hạn nhận dữ liệu phải phản ánh công suất **sink**. Chặn queue của một stage nhưng để stage trước tiếp tục nạp vào một queue khác không giới hạn chỉ **chuyển** vấn đề bộ nhớ sang chỗ khác.

Với message broker, tạm dừng poll hoặc giảm số message chưa ack cần tuân đúng API và cơ chế lease/heartbeat của nguồn. Đối với batch file, có thể trì hoãn đọc chunk tiếp theo. Với HTTP inbound, có thể trả 429/503 theo hợp đồng retry; **không** xác nhận nhận thành công khi dữ liệu chưa được lưu hoặc chưa có khả năng phục hồi.

## 9. Java 17: điều phối số task và tài nguyên đích có giới hạn

Ví dụ sau minh họa batch có một bước **chuẩn hóa CPU nhẹ**, một bước **I/O chờ từ dịch vụ tham chiếu giả lập**, rồi tổng hợp doanh thu theo danh mục.

Đặt ra hai giới hạn riêng:

1. `workerThreads`: số thread của executor, ví dụ 4.
2. `maxInFlight`: số task đã submit nhưng chưa thu kết quả, ví dụ 6; chặn producer khi đầy.
3. `maxRemoteRequests`: số request tham chiếu được sử dụng đồng thời, ví dụ 2; dùng `Semaphore`.

Bản ghi không bị cộng vào shared `HashMap` ngay từ worker. Worker chỉ trả một `Contribution` bất biến; **thread điều phối** thu các task hoàn tất qua `CompletionService` rồi cập nhật map tổng. Như vậy tránh race trên aggregator và kết quả tổng không phụ thuộc thứ tự hoàn thành.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public class ConcurrencyCapacityDemo {
    record Sale(
            String eventId,
            String category,
            long amountCents,
            int simulatedWaitMillis
    ) {}

    record Contribution(String category, long amountCents) {}

    record Report(long eventCount, Map<String, Long> totals) {
        Report {
            totals = Map.copyOf(totals);
        }

        long totalCents() {
            long total = 0L;
            for (long value : totals.values()) {
                total = Math.addExact(total, value);
            }
            return total;
        }
    }

    // Mô phỏng một dịch vụ tham chiếu có quota concurrency.
    // Thread.sleep KHÔNG phải lời gọi DB thật và không là benchmark.
    static Contribution transform(
            Sale sale, Semaphore remoteSlots
    ) throws InterruptedException {
        String category = sale.category().trim()
                .toUpperCase(Locale.ROOT);

        remoteSlots.acquire();
        try {
            Thread.sleep(sale.simulatedWaitMillis());
        } finally {
            remoteSlots.release();
        }
        return new Contribution(category, sale.amountCents());
    }

    static void validate(List<Sale> input) {
        Set<String> eventIds = new HashSet<>();
        for (Sale sale : input) {
            if (sale == null || sale.eventId() == null
                    || sale.eventId().isBlank()
                    || sale.category() == null
                    || sale.category().isBlank()
                    || sale.simulatedWaitMillis() < 0) {
                throw new IllegalArgumentException(
                        "Bản ghi không hợp lệ");
            }
            if (!eventIds.add(sale.eventId())) {
                throw new IllegalArgumentException(
                        "Trùng eventId: " + sale.eventId());
            }
        }
    }

    static final class Aggregator {
        private final Map<String, Long> totals = new HashMap<>();
        private long count = 0L;

        // Chỉ thread điều phối gọi phương thức này.
        void accept(Contribution contribution) {
            long nextCount = Math.addExact(count, 1L);
            long old = totals.getOrDefault(
                    contribution.category(), 0L);
            long next = Math.addExact(
                    old, contribution.amountCents());
            totals.put(contribution.category(), next);
            count = nextCount;
        }

        Report finish() {
            return new Report(count, totals);
        }
    }

    static Report runBatch(
            List<Sale> input,
            int workerThreads,
            int maxInFlight,
            int maxRemoteRequests
    ) throws InterruptedException, ExecutionException {
        if (workerThreads <= 0 || maxInFlight <= 0
                || maxRemoteRequests <= 0) {
            throw new IllegalArgumentException("Cấu hình không hợp lệ");
        }
        validate(input); // Xác nhận trước khi chạy task.

        ExecutorService pool =
                Executors.newFixedThreadPool(workerThreads);
        CompletionService<Contribution> completion =
                new ExecutorCompletionService<>(pool);
        Semaphore remoteSlots =
                new Semaphore(maxRemoteRequests);
        Aggregator aggregator = new Aggregator();
        int outstanding = 0;
        boolean success = false;

        try {
            for (Sale sale : input) {
                // Chặn upstream: không giữ queue vô hạn.
                if (outstanding == maxInFlight) {
                    aggregator.accept(completion.take().get());
                    outstanding--;
                }

                completion.submit(
                        () -> transform(sale, remoteSlots));
                outstanding++;
            }

            // Thu hết những task đã nhận trước khi trả report.
            while (outstanding > 0) {
                aggregator.accept(completion.take().get());
                outstanding--;
            }

            success = true;
            return aggregator.finish();
        } finally {
            if (success) {
                pool.shutdown();
            } else {
                pool.shutdownNow();
            }
        }
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Sale> sales = List.of(
                new Sale("E-01", " phone ", 1200, 40),
                new Sale("E-02", "laptop", 2500, 20),
                new Sale("E-03", "PHONE", 300, 60),
                new Sale("E-04", "phone", -100, 10),
                new Sale("E-05", "book", 500, 30)
        );

        Report result = runBatch(
                sales,
                4,  // CPU + waiting worker threads
                6,  // tối đa 6 task outstanding
                2   // tối đa 2 I/O mô phỏng đồng thời
        );

        System.out.println("events=" + result.eventCount());
        System.out.println("totalCents=" + result.totalCents());
        System.out.println(
                "byCategory=" + new TreeMap<>(result.totals()));
    }
}
```

Kết quả mong đợi:

```text
events=5
totalCents=4400
byCategory={BOOK=500, LAPTOP=2500, PHONE=1400}
```

Trong ví dụ, phép `Thread.sleep` chỉ mô phỏng **thời gian chờ I/O**; code không thực hiện remote request. Nhiều thread có thể hoàn thành khác thứ tự submit, nhưng mọi `Contribution` được gom ở một thread nên tổng chính xác theo input hợp lệ, với `Math.addExact` để phát hiện tràn số nguyên.

### 9.1. Vì sao `maxInFlight` quan trọng?

`Executors.newFixedThreadPool(4)` có hàng đợi task nội bộ, và bản thân nó không áp một trần nhỏ cho số task được submit. Vòng lặp `if (outstanding == maxInFlight)` bảo đảm có **tối đa 6 task đã submit chưa được thu kết quả**; producer chờ kết quả trước khi submit task thứ bảy. Vì vậy, lượng task chờ/đang chạy **trong ví dụ** được giới hạn dù executor có hàng đợi mặc định không giới hạn.

`CompletionService` giúp thu **task hoàn thành trước**, tránh phải chờ theo thứ tự input như khi giữ từng `Future` rồi `get()` tuần tự. Tuy nhiên, task hoàn thành rất chậm vẫn có thể giữ một slot in-flight lâu; timeout và cancellation cần được bổ sung khi triển khai thật.

### 9.2. Vì sao dùng `Semaphore`?

`maxRemoteRequests = 2` giới hạn số worker đang ở phần mô phỏng gọi dịch vụ tham chiếu. Worker đang chờ permit vẫn chiếm thread trong pool. Vì vậy, nếu `maxRemoteRequests` thấp hơn nhiều so với số worker, một lượng thread có thể chỉ nằm chờ semaphore; trong ứng dụng lớn có thể cân nhắc **cấp permit trước khi xếp task**, tách stage I/O hoặc dùng API bất đồng bộ để tránh block worker.

Semaphore không thay thế **rate limit** của API, không giới hạn connection do các process khác tạo và không quyết định năng lực thực của database.

### 9.3. Giới hạn của ví dụ

- Đầu vào là `List` hữu hạn và được kiểm tra ID duy nhất trước khi chạy; đây không phải cơ chế dedup xuyên retry, across worker hoặc nhiều nguồn.
- Số tiền giả định là **cùng một currency** và cent là đơn vị thống nhất; khoản `-100` minh họa điều chỉnh hợp lệ theo hợp đồng ví dụ.
- `Thread.sleep` không mô phỏng CPU/network contention thực, vì vậy **không** dùng con số thời gian của ví dụ để kết luận mức concurrency tốt nhất.
- Nếu worker ném exception, batch báo lỗi và yêu cầu retry từ ranh giới hợp lệ; ví dụ không ghi sink ngoài nên không có tác dụng phụ cần rollback. Với database/API thật, phải có idempotency và transaction phù hợp.
- Các lệnh `CompletionService.take().get()` có thể chờ không giới hạn. Production cần deadline, `poll(timeout)`, timeout I/O, cancellation, giới hạn retry và cơ chế xử lý interrupt.
- `shutdownNow()` **yêu cầu** ngắt các worker, không thể cưỡng bức hủy mọi tác vụ I/O; thư viện DB/HTTP phải có timeout và hỗ trợ cancellation.
- `maxInFlight` giới hạn **số task**, không phải byte. Nếu mỗi task chứa payload quá lớn, vẫn cần giới hạn bộ nhớ theo byte/batch.
- Nếu chạy nhiều instance JVM, mỗi instance có semaphore riêng; toàn bộ API/DB vẫn có thể bị vượt quota nếu không có bộ điều tiết tập trung hoặc chia ngân sách rõ ràng.
- Ví dụ dùng một thread để gộp kết quả; khi số nhóm lớn, cần keyed partition/partial aggregation, state backend hoặc gộp các map đúng hợp đồng.

## 10. Những sai lầm đồng thời trong Java Collections và Stream API

### 10.1. Shared `HashMap` không thread-safe

Ví dụ không an toàn:

```java
Map<String, Long> totals = new HashMap<>();

sales.parallelStream().forEach(sale -> {
    // Sai: hai task có thể đọc cùng old value rồi ghi đè nhau.
    totals.merge(sale.category(), sale.amountCents(),
            Long::sum);
});
```

`HashMap` không hỗ trợ nhiều thread ghi đồng thời mà không có đồng bộ. Ngay cả khi code chạy không ném exception, tổng có thể bị mất cập nhật hoặc trạng thái map bị hỏng.

### 10.2. Dùng collector thay cho chia sẻ state mutable

Khi input hữu hạn và phép tổng hợp thuần, `Collectors.groupingBy` và `reducing` có thể tạo các partial result do Stream API quản lý:

```java
Map<String, Long> totals = sales.parallelStream().collect(
        java.util.stream.Collectors.groupingBy(
                Sale::category,
                java.util.stream.Collectors.reducing(
                        0L,
                        Sale::amountCents,
                        Math::addExact
                )
        )
);
```

Đây là **ví dụ về cơ chế giảm shared mutable state**, không khẳng định `parallelStream()` luôn nhanh hơn `stream()`. Collector và hàm gộp phải có tính chất đúng (không có side effect, kết quả có thể hợp nhất); nếu có rounding, `double`, comparator không ổn định hoặc kết quả phụ thuộc thứ tự, cần kiểm tra kỹ.

### 10.3. `ConcurrentHashMap` không tự sửa mọi race

`ConcurrentHashMap` hỗ trợ các cập nhật đồng thời theo API của nó; ví dụ `compute`, `merge` hoặc `LongAdder` có thể phù hợp với bộ đếm. Nhưng:

- Một chuỗi thao tác “kiểm tra rồi cập nhật” trên **nhiều khóa** không trở thành transaction chỉ vì dùng concurrent map.
- Thống kê đọc giữa lúc worker đang cập nhật có thể chưa phản ánh một snapshot toàn cục nhất quán.
- Tính đúng của keyed state, idempotency, offset nguồn và sink vẫn phải được thiết kế riêng.
- Thêm nhiều thread cập nhật cùng một **hot key** có thể tạo contention; partition theo key hoặc partial aggregation có thể tốt hơn.

### 10.4. `parallelStream()` không phù hợp cho mọi I/O

Stream song song dùng cơ chế thực thi đặc thù của JVM, thường liên quan đến ForkJoinPool và khả năng chia dữ liệu; không nên dùng một cách tùy tiện cho hàng nghìn lời gọi HTTP blocking hoặc database query. Việc không kiểm soát pool và concurrency có thể khiến tác vụ khác bị ảnh hưởng. `forEach` song song không cam kết thứ tự encounter; nếu thứ tự kết quả quan trọng, cần hợp đồng sắp xếp và hiểu chi phí `forEachOrdered`.

**Tách phần biến đổi CPU thuần khỏi I/O blocking** thường giúp đo và giới hạn tài nguyên rõ hơn là gom mọi thứ vào một `parallelStream()`.

## 11. Tránh contention khi groupBy, join và keyed state

Một pipeline tổng hợp theo `customerId` thường có nhiều event cùng khóa. Nếu các event của cùng khách đi tới nhiều thread và cùng cập nhật một state mutable, hệ thống phải dùng một trong các chiến lược:

1. **Phân vùng theo khóa:** cùng `customerId` đến cùng owner/state shard.
2. **Partial aggregation:** mỗi task tính một map cục bộ rồi merge trên coordinator; phù hợp `SUM/COUNT` có quy tắc merge đúng.
3. **Concurrent data structure:** sử dụng các operation atomic phù hợp khi thật sự cần chia sẻ.
4. **Single-threaded state owner:** một thread/actor xử lý tuần tự các update của mỗi key.

| Công đoạn | Ràng buộc về thứ tự và trạng thái |
|---|---|
| Normalize/filter thuần | Có thể song song hóa theo record nếu không có side effect |
| Dedup chính xác | Phải có quyết định duy nhất cho mỗi ID trong phạm vi dedup |
| Join stream–stream | Hai phía cùng key phải phối hợp state và event-time interval |
| Tính `SUM/COUNT` | Có thể partial merge nếu cùng currency, cùng đơn vị và không đếm trùng |
| `FIRST/LAST` theo event time | Cần comparator/tie-break; thứ tự task hoàn thành không phải thứ tự nghiệp vụ |
| CEP liên tiếp | Cùng key cần thứ tự sự kiện logic đã xác định |
| Checkpoint | Cần state/source position tương ứng cùng một ranh giới |

**Tăng số worker không có nghĩa tăng song song của một hot key.** Nếu một key phải được cập nhật tuần tự theo thứ tự event time, việc chia bừa key đó thành nhiều task có thể thay đổi kết quả; muốn mở rộng cần thuật toán chia state/merge có chứng minh tính đúng.

## 12. Batch: chọn số task theo kích thước unit và công suất đích

Trong batch hữu hạn, có thể chia dữ liệu thành các unit:

```text
File A -> parse -> normalize -> partial aggregate -> committed output A
File B -> parse -> normalize -> partial aggregate -> committed output B
File C -> parse -> normalize -> partial aggregate -> committed output C
                            \-> merge các output đã commit
```

Nếu có 1.000 file nhưng chỉ 4 CPU và sink ghi tối đa 8 batch đồng thời, không cần submit ngay 1.000 future vào một queue lớn. Có thể giữ 8–16 unit in-flight (tùy đo đạc), khi một unit hoàn thành mới đưa unit kế tiếp vào. Với unit có nhiều bản ghi, cân nhắc chunk size sao cho:

- Quá nhỏ: overhead scheduling, mở file và metadata tăng.
- Quá lớn: một unit kéo dài, khó retry và có thể chiếm RAM lớn.
- Quá lệch: một file lớn giữ worker trong khi các worker khác đã hết việc.
- Quá nhiều ghi đồng thời: database/object storage bị nghẽn hoặc bị throttle.

Kết quả tổng hợp toàn batch nên gộp **mỗi committed unit đúng một lần**. Nếu worker chết giữa chừng, retry một unit phải dùng staging/commit idempotent, không cộng lại partial đã được ghi vào global sum.

Đặt `parallelism = số file` là sai nếu file rất nhiều. Đặt `parallelism = số core` cũng chưa chắc tối ưu nếu phần lớn thời gian mỗi unit chờ disk/network hoặc đích có giới hạn thấp hơn.

## 13. Streaming: concurrency, backpressure và tiến độ dữ liệu

Trong streaming, công việc đến liên tục; không thể dựa vào “khi nào hết input” để giải phóng queue. Mức song song cần phối hợp:

- **Số source partition:** một consumer group có thể không khai thác nhiều consumer độc lập hơn số partition được gán; số luồng thực thi còn tùy engine.
- **Keyed state ownership:** các bản ghi có cùng key cần truy cập state/timer đúng owner.
- **Watermark:** worker/partition chậm có thể giữ tiến độ event time và khiến state cửa sổ/join tồn tại lâu hơn.
- **Checkpoint:** tăng parallelism có thể tăng số shard state và lượng dữ liệu checkpoint; không tự tạo exactly-once.
- **Backpressure:** khi sink chậm, upstream phải giảm tốc, không giữ message vô hạn trong JVM.
- **Late event:** tăng tốc worker không thay đổi hợp đồng cho phép đến muộn; có thể thay đổi tương quan processing time và watermark nếu pipeline không được thiết kế cẩn thận.

### 13.1. Little's law cho backlog

Nếu nguồn đến ổn định `λ_in = 5.000 event/s` nhưng sink chỉ xử lý `λ_out = 4.000 event/s`, backlog tăng lý tưởng khoảng `1.000 event/s` cho tới khi bị chặn:

```text
Sau 60 giây: backlog có thể tăng ~60.000 event
Sau 10 phút: backlog có thể tăng ~600.000 event
```

Đây là **tăng backlog do chênh lệch tốc độ**; không phải áp trực tiếp công thức Little cho một hệ đang tăng hàng đợi không ổn định. Nếu chỉ tăng worker ở giai đoạn parse nhưng sink vẫn 4.000/s, backlog không biến mất. Cần giảm tốc đọc, tăng hiệu quả ghi, batch sink hoặc cấp thêm năng lực đích.

### 13.2. Tác dụng của quota lên watermark

Một worker quá tải có thể xử lý event time chậm; watermark không tiến, keyed state của cửa sổ và interval join không được dọn. Khi đó tăng concurrency quá mức có thể **làm tăng state thay vì giảm** do contention và queue. Cần quan sát `watermark_lag`, `open_windows`, `state_bytes` cùng throughput.

## 14. Xử lý phân tán: tính tổng ngân sách trên toàn hệ

Giả sử có 6 instance pipeline, mỗi instance tạo pool 12 connection:

```text
6 instance × 12 connection/instance = 72 connection tiềm năng
```

Nếu database chỉ dành được 40 connection cho hệ này, cấu hình từng instance “12 là an toàn” vẫn dẫn đến quá tải. **Giới hạn tài nguyên phải tính ở cấp cụm**, cùng với connection của service khác và quá trình scale tự động.

### 14.1. Cách phân phối ngân sách

- Phân ngân sách kết nối/QPS theo tenant/instance hoặc dùng gateway/rate limiter chung.
- Điều chỉnh concurrency khi autoscaling, tránh mỗi pod mới tự cấp toàn bộ quota.
- Đo phân bố key; cân nhắc repartition/shuffle, không chỉ tăng số node.
- Giới hạn task/byte in-flight và request retry theo từng tầng.
- Đặt mức dự phòng cho nguồn/sink và những tác vụ vận hành như checkpoint, compaction.
- Giám sát throughput hiệu dụng ở đích, không chỉ số thread đang chạy.

### 14.2. Bảo toàn kết quả khi tăng số worker

Khi `SUM/COUNT` dùng số nguyên kiểm tra overflow và các partial không trùng, có thể merge theo khóa mà không phụ thuộc thứ tự task. Nhưng với:

- `double`: cộng khác thứ tự có thể sai khác do dấu phẩy động;
- `BigDecimal`: làm tròn ở mỗi partial có thể khác làm tròn cuối;
- `COUNT(DISTINCT)`: không cộng distinct của partition chồng nhau;
- `FIRST/LAST`: cần thứ tự logic;
- `TOP-K`: cần comparator và tie-break;
- dedup/join/CEP: cần keyed state hoặc phối hợp giao dịch;

thì tăng song song có thể làm sai kết quả nếu không giữ đúng hợp đồng thuật toán.

## 15. Chọn số task bằng thử nghiệm có kiểm soát

### 15.1. Chuẩn bị workload đại diện

Không dùng chỉ một tập dữ liệu nhẹ rồi kết luận cho production. Nên có ít nhất:

1. Nhiều bản ghi nhỏ, chủ yếu tính toán CPU.
2. I/O chậm và biến động p95/p99, có timeout.
3. Một số khóa nóng, các khóa còn lại phân tán đều.
4. Bảng tham chiếu lớn gây cache miss hoặc join fanout cao.
5. Sink đạt quota/giới hạn connection thực tế.
6. Retry, 429/503, database lock, nguồn tạm thời mất kết nối.
7. Tập có data correction, dedup và cửa sổ để kiểm tra kết quả sau replay.

### 15.2. Tăng dần concurrency

Ví dụ thử `1 → 2 → 4 → 8 → 12 → 16` task in-flight, giữ **cùng dữ liệu và hạ tầng có kiểm soát**. Với mỗi cấu hình, đo sau khi hệ ổn định:

| Chỉ số | Câu hỏi |
|---|---|
| `throughput_records_per_second` | Năng suất có thực sự tăng không? |
| `cpu_utilization` / `cpu_throttling` | CPU gần trần hoặc bị bóp quota không? |
| `p50/p95/p99_end_to_end_latency` | Độ trễ tail có xấu đi khi tăng task? |
| `connection_pool_wait` | Task đang chờ pool hay DB thực sự chạy? |
| `api_429_503` / `timeout_rate` | Đích đã bắt đầu từ chối? |
| `inflight_tasks` / `queue_depth` | Backlog có bị tích lũy? |
| `heap_used` / `gc_pause` | Bộ nhớ và GC có bị tăng bất thường? |
| `sink_commit_latency` / `write_qps` | Sink đạt công suất thật bao nhiêu? |
| `checkpoint_duration` / `state_bytes` | Streaming có bị khó khôi phục? |
| `watermark_lag` | Window/state có bị giữ lâu? |
| `reconciliation_diff` | Kết quả vẫn đúng khi thay đổi concurrency không? |

**Chọn cấu hình tối ưu theo mục tiêu và ràng buộc**, chẳng hạn throughput cao nhất khi p99 latency nằm trong SLA và CPU/DB còn headroom, chứ không mặc định chọn mức có throughput đỉnh dù timeout tăng hoặc trạng thái không an toàn.

### 15.3. Phân biệt service time và queueing time

Tổng latency của một tác vụ:

```text
endToEndLatency
  = waitInInputQueue
  + waitForExecutor
  + CPU/service work
  + waitForDBOrAPI
  + waitForSink
  + retry/backoff (nếu có)
```

Nếu tăng concurrency làm `waitForDBOrAPI` và `retry/backoff` tăng, số request in-flight có thể tăng mà throughput không đổi. Không dùng **latency đo ở cấu hình đã quá tải** rồi đưa thẳng vào công thức Little để suy rằng cần thêm thread: đó có thể là vòng lặp làm hệ quá tải nặng hơn.

## 16. Timeout, retry và chính sách khi lỗi

Một pipeline đồng thời cần giới hạn đồng bộ **nhiều thứ**:

- Timeout kết nối, request và transaction tới DB/API;
- Deadline toàn công việc để không chờ vô hạn;
- Số lần retry, backoff và jitter;
- Số task outstanding và số request đích;
- Dung lượng pending data theo byte;
- Số job/checkpoint có thể chạy song song;
- Tổng quota trên mọi instance.

Một lỗi timeout không có nghĩa request chưa tạo side effect. Nếu đang ghi thanh toán, transaction hoặc thông báo, retry chỉ an toàn khi đích hỗ trợ **idempotency key**, dedup hoặc transaction phù hợp. Tăng `maxInFlight` khi hệ đang có timeout có thể sinh thêm retry storm.

**Circuit breaker** có thể ngắt tạm đường gọi tới đích đang lỗi; **bulkhead** tách tài nguyên theo nhóm nghiệp vụ để một đích chậm không dùng hết toàn bộ thread/connection. Các cơ chế này bảo vệ tính sẵn sàng, nhưng không thay thế việc lưu dữ liệu và đối soát khi tác vụ bị từ chối.

## 17. Kiểm chứng tính đúng khi thay concurrency

### 17.1. Bất biến cho ví dụ Java

Với dữ liệu demo:

```text
Input hợp lệ: 5 eventId duy nhất
PHONE: 1200 + 300 - 100 = 1400 cent
LAPTOP:                  2500 cent
BOOK:                     500 cent
Tổng:                    4400 cent
```

Chạy `runBatch` với cấu hình:

```text
(workers=1, maxInFlight=1, remote=1)
(workers=2, maxInFlight=3, remote=1)
(workers=4, maxInFlight=6, remote=2)
(workers=8, maxInFlight=12, remote=3)
```

**Kỳ vọng:** tất cả cấu hình trả cùng `eventCount=5` và cùng `Map<category,totalCents>`. Thứ tự hoàn thành có thể khác; kết quả về tiền và số dòng không được khác. Với dữ liệu ở nhiều currency, phải thêm currency vào khóa trước khi kiểm chứng tổng.

### 17.2. Những ca test cần có

| Trường hợp | Kỳ vọng |
|---|---|
| `maxInFlight < workerThreads` | Số outstanding không vượt maxInFlight |
| `maxRemoteRequests = 1` | Không quá một I/O operation ở đoạn được bảo vệ |
| 1, 2, 4, 8 worker trên cùng input | Cùng multiset/contribution và tổng hợp |
| Task chậm hơn các task sau | `CompletionService` thu kết quả đúng, không lệ thuộc thứ tự |
| Một task ném exception | Batch báo lỗi và không công bố kết quả hoàn chỉnh giả |
| Interrupted worker | Permit được trả và retry đúng hợp đồng |
| Pool bị shutdown khi còn task | Không silently drop task được coi là đã commit |
| Queue chạm trần | Upstream chờ/reject đúng hợp đồng |
| API rate limit thấp dù concurrency nhỏ | Không vượt QPS nhờ rate limiter riêng |
| Nhiều instance cùng chạy | Tổng connection/QPS không vượt ngân sách |
| Hot key chiếm phần lớn event | Không mất cập nhật; đo contention và skew |
| Retry cùng eventId | Dedup/idempotency tránh cộng hai lần |
| Output từ join một-nhiều | Kiểm tra fanout và cardinality đúng nghiệp vụ |
| `SUM(long)` vượt giới hạn | Phát hiện bằng `Math.addExact` |
| Event time đảo thứ tự, window/CEP | Kết quả đúng theo watermark và ordering policy |
| Restart sau checkpoint | State, source position và sink nhất quán |

### 17.3. Kiểm thử race và mất cập nhật

Một chương trình có race condition có thể chạy đúng một nghìn lần rồi mới sai. Vì thế, không chỉ kiểm thử một lần với đầu vào nhỏ:

- Tăng số lượng event và số khóa trùng;
- Thay đổi ngẫu nhiên thời gian chờ của task để tạo nhiều thứ tự hoàn thành;
- Lặp lại cùng workload với nhiều mức concurrency;
- So với một **baseline tuần tự** tin cậy theo khóa và đa tập;
- Kiểm thử lỗi/khôi phục và idempotent sink;
- Dùng các công cụ phân tích thread/lock/heap phù hợp khi cần.

Nơi có nhiều record cùng `eventId`, phải phân biệt record gửi lại với các bản sửa có revision hợp lệ. Không được bỏ mọi record lặp ID một cách mù quáng nếu nghiệp vụ cho phép update.

## 18. Bài tập vận dụng

**Bài 1 — CPU-bound.** Một worker có 6 CPU hữu dụng, công việc parse gần 100% CPU. Hãy chọn các cấu hình thử ban đầu và giải thích vì sao tăng lên 60 thread không tương đương 60 core.

**Bài 2 — Heuristic I/O.** Với `P_cpu=4`, thời gian CPU/task 15 ms và chờ I/O 45 ms, tính mức concurrency heuristic. Nếu database chỉ dành 6 connection và query bị contention sau 4 request đồng thời, có nên dùng con số heuristic không?

**Bài 3 — Little's law.** Muốn đạt 120 request/s, trung bình mỗi request ở trong stage 75 ms ở trạng thái ổn định. Tính số in-flight trung bình cần có; giải thích vì sao đó không phải kích thước executor chắc chắn đạt SLA.

**Bài 4 — Bộ nhớ.** Có 256 MiB cho in-flight payload, mỗi task dùng trung bình 10 MiB nhưng p99 dùng 30 MiB. Vì sao chỉ chia `256/10` có thể nguy hiểm? Thiết kế một byte-budget hoặc headroom để bảo vệ RAM.

**Bài 5 — Rate vs concurrency.** API quy định 300 request/phút, p50 latency 20 ms. Với 3 request đồng thời, có khả năng vượt quota không? Đề xuất token bucket và semaphore phối hợp.

**Bài 6 — Code Java.** Thử `ConcurrencyCapacityDemo` với 1, 2, 4 và 8 worker; đối chiếu tổng và số event. Bổ sung `AtomicInteger` để đo số lời gọi remote đồng thời lớn nhất và chứng minh không vượt `maxRemoteRequests`.

**Bài 7 — Shared state.** Chỉ ra race trong đoạn code `HashMap.merge` chạy bằng `parallelStream().forEach`. Đề xuất hai cách sửa: collector không chia sẻ state và keyed owner/concurrent map phù hợp.

**Bài 8 — Kết quả theo thứ tự.** Một job cần xuất bản ghi theo thứ tự event time, nhưng `CompletionService` trả task theo thứ tự hoàn thành. Làm thế nào giữ khả năng chạy song song mà vẫn có thứ tự đầu ra theo comparator/tie-break?

**Bài 9 — Backpressure.** Nguồn 8.000 event/s, sink 5.000 event/s trong năm phút. Ước lượng backlog tăng nếu không có điều tiết. Có nên tăng số thread parse trước sink hay không?

**Bài 10 — Database pool.** Có 5 instance, mỗi instance 10 connection và DB chỉ dành cho job tổng cộng 35 connection. Thiết kế phân phối ngân sách và xử lý tình huống autoscale thành 8 instance.

**Bài 11 — Hot key.** Một khách hàng chiếm 70% số sự kiện và phép cập nhật state theo thứ tự phải đúng. Tăng từ 8 lên 64 worker có giải quyết hot key không? Đề xuất thay đổi thuật toán/phân vùng an toàn.

**Bài 12 — Window và checkpoint.** Một streaming task chứa state của hàng trăm cửa sổ, watermark chậm do partition tắc. Tại sao tăng concurrency có thể làm checkpoint và state tăng? Chọn chỉ số để kiểm chứng.

**Bài 13 — Retry.** API đã nhận request ghi nhưng client timeout trước khi thấy response. Nếu 20 worker cùng retry ngay lập tức, rủi ro là gì? Thiết kế idempotency key, backoff và giới hạn tổng số retry.

**Bài 14 — Baseline đúng.** Chạy batch một luồng và batch 16 luồng với cùng dữ liệu đã dedup, nhiều currency, join nhiều-nhiều và một số record correction. Hãy mô tả cách đối soát không chỉ theo row count mà còn theo khóa cặp ghép, currency và phiên bản.

### Gợi ý bài 2 và bài 3

Với bài 2:

```text
4 × (1 + 45/15) = 16 task (heuristic ban đầu)
```

Nhưng trần connection cho job là 6 và database bắt đầu tranh chấp sau khoảng 4 truy vấn; **thử quanh 4 hoặc thấp hơn** là hợp lý hơn việc cấu hình 16 request database đồng thời.

Với bài 3:

```text
L = 120 request/s × 0,075 s = 9 request in flight trung bình
```

Đây chỉ là quan hệ trung bình trong ranh giới đo và điều kiện ổn định; vẫn cần thử nghiệm với queue, độ biến động latency và sức chứa đích.

## 19. Những sai lầm thường gặp

1. **Đồng nhất số thread với số CPU.** Thread chờ I/O không giống thread đang tính toán.
2. **Tăng concurrency chỉ vì throughput thấp.** Nút nghẽn có thể nằm ở sink, DB hoặc hot key.
3. **Dùng số core máy vật lý thay cho CPU quota của container.** Dẫn tới oversubscription và throttling.
4. **Lấy công thức `C×(1+W/C)` làm câu trả lời cuối.** Bỏ qua giới hạn đích, RAM và biến động latency.
5. **Chỉ giới hạn executor threads, để queue vô hạn.** Backlog chiếm bộ nhớ và che giấu quá tải.
6. **Coi connection pool size là năng lực tối đa của database.** Thực tế còn contention, I/O và tải khác.
7. **Nhầm rate limit với concurrency limit.** Ít request đồng thời vẫn có thể vượt QPS.
8. **Không tính ngân sách ở cấp cluster.** Nhiều pod cộng lại vượt quota.
9. **Sửa `HashMap` mutable từ nhiều thread mà không đồng bộ.** Mất cập nhật hoặc sai state.
10. **Dùng `parallelStream()` cho remote I/O blocking dài.** Khó kiểm soát pool và gây nghẽn công việc khác.
11. **Chia cùng key cần thứ tự sang nhiều worker.** Dedup/CEP/window/aggregate có thể sai.
12. **Tự động retry vô hạn khi backend quá tải.** Retry storm khiến lỗi nặng hơn.
13. **Đọc message nhanh hơn nhưng xác nhận commit sớm.** Có thể mất dữ liệu khi crash.
14. **Chỉ đo throughput trung bình, không đo p99 và queue.** Che giấu độ trễ tăng khi quá tải.
15. **Không đo checkpoint/state khi scale streaming.** Parallelism lớn chưa chắc dọn state tốt hơn.
16. **Chỉ kiểm chứng tổng count, không so kết quả theo khóa và currency.** Race và fanout có thể làm sai số liệu.

## 20. Ghi nhớ

**Số tác vụ phù hợp là điểm cân bằng giữa CPU, thời gian chờ I/O, tài nguyên đích và yêu cầu tính đúng.** Với CPU-bound, bắt đầu thử quanh số CPU hữu dụng; với blocking I/O-bound, có thể cần nhiều tác vụ hơn core, nhưng heuristic CPU/wait chỉ là ứng viên. Dùng định luật Little để ước lượng in-flight ở trạng thái ổn định; tiếp tục giới hạn theo connection pool, API rate, sink throughput, RAM, partition và keyed state.

Trong **DATA_PROCESSING**, phải giới hạn **cả thread lẫn task in-flight và queue**, dùng backpressure khi downstream không đủ công suất, và tránh shared mutable state không an toàn. Java Collections/Stream API giúp biến đổi và tổng hợp, nhưng tính đúng của dedup, join, window, checkpoint và ghi sink phải được bảo vệ riêng. Cuối cùng, đo throughput, p95/p99 latency, CPU quota, GC, queue, state và đối soát kết quả khi thay concurrency. Cấu hình tốt nhất không phải cấu hình có nhiều thread nhất, mà là cấu hình **đạt SLA với tài nguyên trong giới hạn và dữ liệu vẫn đúng sau khi chạy song song, retry hoặc khôi phục**.
