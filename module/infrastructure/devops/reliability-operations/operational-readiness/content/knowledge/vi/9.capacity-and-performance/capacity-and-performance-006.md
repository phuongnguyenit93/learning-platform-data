# Đánh giá pool kết nối, số luồng và mức cạnh tranh tài nguyên

Một dịch vụ có thể vượt qua kiểm thử chức năng nhưng vẫn suy giảm nghiêm trọng khi tải production tăng. Nguyên nhân thường không nằm ở một thành phần riêng lẻ mà ở cách dịch vụ sử dụng các tài nguyên có giới hạn: kết nối database, kết nối HTTP đến dependency, thread xử lý request, worker, CPU, bộ nhớ, I/O và lock dùng chung. Khi một pool cạn, các request bắt đầu xếp hàng; khi hàng đợi không có giới hạn, độ trễ và bộ nhớ tiếp tục tăng cho đến khi hệ thống mất khả năng phục vụ.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, đánh giá pool kết nối, số luồng và mức cạnh tranh tài nguyên là một phần của việc chứng minh dịch vụ đủ năng lực vận hành trước production. Module xem xét quyền sở hữu, SLI/SLO, năng lực hệ thống, cảnh báo, runbook và ứng phó sự cố; vì vậy nhóm cần xác định giới hạn tài nguyên, đo hành vi khi tải tăng, nhận biết điểm nghẽn và chuẩn bị biện pháp điều tiết tải. Operational Readiness Review (ORR) cần có bằng chứng cho thấy cấu hình pool và concurrency phù hợp với năng lực dependency, giới hạn hạ tầng và mục tiêu chất lượng.

Mục tiêu không phải tăng tối đa số kết nối hoặc thread. Pool lớn hơn có thể làm database quá tải; thread nhiều hơn có thể tăng context switching, bộ nhớ và tranh chấp lock; queue dài hơn có thể che giấu quá tải cho đến khi request hết deadline. Cấu hình phù hợp là cấu hình cho phép dịch vụ đạt throughput cần thiết với latency có thể dự đoán, tài nguyên nằm trong giới hạn và hệ thống vẫn phục hồi được khi một dependency chậm hoặc lỗi.

## 1. Hiểu các tài nguyên có giới hạn

Một request có thể sử dụng nhiều tài nguyên theo chuỗi: nhận socket, chiếm một slot xử lý, lấy connection từ pool, đọc/ghi database, gọi HTTP dependency, chờ lock và serialize response. Mỗi tài nguyên có giới hạn và thời gian giữ khác nhau.

| Tài nguyên | Được sử dụng bởi | Dấu hiệu cạn hoặc tranh chấp |
|---|---|---|
| Database connection | Request, transaction, worker, batch | Pool wait tăng, acquisition timeout, DB connection limit |
| HTTP/client connection | Gọi provider hoặc service nội bộ | Pending acquire tăng, connect timeout, socket exhaustion |
| Thread/platform thread | Request handler, executor, scheduler | Thread pool active chạm max, queue tăng, thread starvation |
| Worker/concurrency slot | Consumer, job, async task | Backlog tăng, processing lag, task chờ lâu |
| CPU | Parse, tính toán, compression, encryption, GC | CPU saturation, run queue, throttling, latency tăng |
| Heap/native memory | Object, buffer, thread stack, runtime | GC pause, allocation pressure, OOM, memory growth |
| Disk/network I/O | Database, log, storage, message broker | I/O wait, queue depth, throughput hoặc bandwidth chạm trần |
| Lock/semaphore | Đồng bộ trạng thái hoặc bảo vệ tài nguyên | Lock wait, contention, deadlock, critical section kéo dài |
| File descriptor/socket | Network client, file, connection | Too many open files, socket state tăng bất thường |

Đánh giá cần nhìn toàn bộ đường đi. Một database pool có thể chưa cạn nhưng request vẫn chậm vì thread bị giữ trong lúc chờ một HTTP provider. Một thread pool có thể còn slot nhưng tất cả worker đều chờ lock. Một pod có CPU trung bình thấp nhưng bị CPU limit throttling trong các khoảng ngắn khiến p99 latency tăng.

## 2. Xác định workload và ranh giới đo

Trước khi chọn kích thước pool, cần hiểu loại tải dịch vụ nhận và tài nguyên mỗi loại công việc sử dụng.

### 2.1. Phân loại workload

| Loại workload | Đặc điểm | Tài nguyên thường nhạy cảm |
|---|---|---|
| Request trực tuyến | Nhiều request ngắn, latency có SLO | Thread/request slot, DB/HTTP pool, CPU |
| Request dài | Giữ tài nguyên trong thời gian dài | Thread, connection, memory và deadline |
| Consumer/event | Tải đến theo burst, xử lý nền | Worker concurrency, broker, DB pool, queue |
| Batch/job định kỳ | Có thể đọc/ghi khối lượng lớn | DB connection, I/O, CPU, memory và lock |
| Streaming | Kết nối dài, dữ liệu liên tục | Socket, buffer, event loop, memory |
| Scheduled maintenance | Chạy ít thường xuyên nhưng có thể nặng | I/O, DB lock, CPU và cạnh tranh với traffic trực tuyến |

Không nên dùng một pool hoặc executor chung cho mọi loại workload nếu một loại có thể chiếm hết tài nguyên của loại khác. Ví dụ, job đối soát chạy song song hàng trăm tác vụ có thể làm cạn DB pool dùng chung với API tạo đơn. Có thể cần pool riêng, concurrency limit, quota hoặc lịch chạy tách biệt.

### 2.2. Xác định đơn vị tải

Ghi rõ các đại lượng cần thiết:

- Request đến mỗi giây (arrival rate), peak rate và burst duration.
- Số request đồng thời và phân phối thời gian xử lý.
- Số lần gọi database/dependency trên mỗi request.
- Thời gian giữ connection, không chỉ thời gian query thực thi.
- Số task được tạo cho mỗi request và cách task hoàn tất.
- Tỷ lệ đọc/ghi, transaction duration và kích thước dữ liệu.
- Tải nền, lịch batch, consumer replay và các tác vụ vận hành.
- Mức tăng tải dự kiến, seasonality và tốc độ scale.

Phân biệt throughput với concurrency. Throughput là số công việc hoàn tất trong một đơn vị thời gian; concurrency là số công việc đang hoạt động cùng lúc. Hai hệ thống có throughput giống nhau có thể cần concurrency rất khác nhau nếu thời gian giữ tài nguyên khác nhau.

### 2.3. Đo thời gian chờ và thời gian sử dụng riêng biệt

Với một pool, thời gian một request chờ lấy tài nguyên khác với thời gian nó giữ tài nguyên sau khi lấy được. Ví dụ, request có thể chờ DB connection 150 ms, giữ connection 20 ms để chạy query và sau đó chờ HTTP provider 500 ms. Nếu chỉ đo tổng request duration, nhóm khó biết pool nào đang tạo hàng đợi.

Đối với từng pool, cần đo:

- Thời gian acquire/wait.
- Thời gian sử dụng (hold/lease duration).
- Thời gian thực thi công việc khi đang giữ tài nguyên.
- Số lượng đang active, idle, pending và tổng số được cấp.
- Số lần acquire timeout, validation failure hoặc connection reset.

Tách các đại lượng này giúp xác định pool quá nhỏ, dependency quá chậm, connection bị giữ quá lâu hay ứng dụng tạo quá nhiều tác vụ đồng thời.

## 3. Dùng định luật Little để ước lượng concurrency

Định luật Little mô tả quan hệ giữa số lượng công việc trung bình trong một hệ thống, tốc độ đến và thời gian trung bình ở trong hệ thống:

\[
L = \lambda W
\]

Trong đó:

- `L` là số công việc trung bình đang ở trong hệ thống.
- \(\lambda\) là throughput/arrival rate trung bình, tính theo công việc mỗi giây.
- `W` là thời gian trung bình một công việc ở trong hệ thống, tính bằng giây.

Ví dụ, một dịch vụ nhận trung bình 250 request/giây và mỗi request giữ một database connection trong trung bình 40 ms. Concurrency connection trung bình ước tính là:

\[
L_{db}=250\times0.040=10
\]

Kết quả 10 connection là mức occupancy trung bình theo giả định trên. Nó không phải khuyến nghị đặt pool bằng 10. Khi thiết kế còn phải xét peak traffic, burst, phân phối thời gian giữ connection, số query trên mỗi request, transaction, công việc nền, thời gian chờ, headroom và giới hạn của database.

Nếu chỉ 60% request cần database, hoặc mỗi request có nhiều giai đoạn lấy connection khác nhau, phải tính theo số lần acquire thực tế và thời gian giữ từng lần. Không lấy tổng request duration làm `W` của DB connection nếu request còn chờ network hoặc xử lý CPU sau khi đã trả connection.

### 3.1. Từ occupancy đến kích thước pool

Pool phải đủ lớn để hấp thụ concurrency cần thiết mà không tạo queueing quá mức, nhưng tổng connection từ mọi replica phải nằm trong ngân sách database. Cần kiểm tra cả:

- Average occupancy và peak occupancy.
- P95/P99 connection hold time.
- Arrival burst và thời gian kéo dài của burst.
- Số replica tối đa khi autoscaling.
- Connection của migration, admin, monitoring, backup và các service khác.
- Giới hạn connection thực tế của database và phần dự phòng cho failover.

Không thể chọn pool chỉ bằng một công thức dựa trên CPU cores hoặc request rate. Hãy dùng phép tính để tạo giả thuyết ban đầu, sau đó đo trong load test và xác nhận bằng telemetry của database.

### 3.2. Xác định ngân sách connection toàn hệ thống

Tính tổng connection tối đa có thể mở khi tất cả replica và workload cùng hoạt động:

\[
C_{total}=\sum_{i=1}^{n}(R_i\times P_i)+C_{other}
\]

Trong đó `R_i` là số replica tối đa của workload `i`, `P_i` là max pool size mỗi replica và `C_other` là connection từ các nguồn ngoài các pool đã tính.

Ví dụ, một service có thể scale tối đa 6 replica, mỗi replica có pool DB tối đa 20 connection. Service đó có thể tạo 120 connection. Nếu database có giới hạn 180 connection, vẫn cần dành chỗ cho các service khác, job, migration, monitoring và operator. Đặt pool 20 chỉ dựa trên cấu hình mỗi pod sẽ bỏ qua tổng tải toàn hệ thống.

Một cách lập ngân sách minh họa:

| Nhóm sử dụng | Connection dự kiến tối đa |
|---|---:|
| Order API: 6 replica × 20 | 120 |
| Reconciliation worker | 15 |
| Reporting job | 10 |
| Monitoring/admin/migration | 10 |
| Headroom/failover reserve | 25 |
| **Tổng** | **180** |

Đây là phép chia ngân sách giả định, không phải khuyến nghị cho một database cụ thể. Cần xác nhận giới hạn server, memory per connection, workload profile và khả năng chịu tải của database. Nếu tổng ngân sách vượt giới hạn, giảm concurrency, tách workload, dùng proxy/pooling phù hợp hoặc tăng năng lực database theo đánh giá.

## 4. Đánh giá database connection pool

Database pool tái sử dụng các kết nối đã mở để tránh chi phí tạo kết nối mới cho từng query. Pool cũng là cơ chế giới hạn số thao tác đồng thời từ ứng dụng đến database. Một pool quá nhỏ tạo hàng đợi ở ứng dụng; một pool quá lớn có thể làm database mất khả năng phục vụ.

### 4.1. Các tham số quan trọng

| Tham số | Ý nghĩa | Câu hỏi vận hành |
|---|---|---|
| `maximumPoolSize` | Số connection tối đa trong pool | Tổng trên mọi replica có vượt DB budget không? |
| `minimumIdle` | Số connection idle mục tiêu/tối thiểu theo implementation | Có giữ quá nhiều connection không dùng? |
| `connectionTimeout` | Thời gian tối đa chờ acquire connection | Có phù hợp với request deadline không? |
| `idleTimeout` | Thời gian connection idle trước khi có thể bị loại bỏ | Có phù hợp với DB/proxy idle policy không? |
| `maxLifetime` | Tuổi tối đa của connection trong pool | Có tránh connection bị server/proxy đóng trước không? |
| `validationTimeout` | Thời gian kiểm tra connection | Có gây chậm acquire khi DB suy giảm không? |
| Leak detection | Phát hiện connection giữ quá lâu | Ngưỡng có giúp tìm leak mà không tạo cảnh báo giả? |
| Initialization/fail-fast | Hành vi khi pool khởi tạo hoặc DB chưa sẵn sàng | Service retry/backoff và readiness thế nào? |

Tên và semantics tham số khác nhau theo pool implementation. Ví dụ HikariCP, Apache DBCP và pool của driver có thể xử lý idle connection, lifetime và validation khác nhau. Dùng tài liệu của phiên bản đang chạy để xác nhận.

### 4.2. Connection acquisition timeout

Khi pool đã đạt max size, request mới phải chờ connection được trả về. Nếu chờ quá lâu, acquire timeout xảy ra. Timeout quá dài khiến request và thread bị giữ, làm hàng đợi lan sang các lớp khác. Timeout quá ngắn có thể từ chối request trong các burst ngắn mà hệ thống vẫn có thể hấp thụ.

Chọn acquisition timeout trong ngân sách deadline của request. Nếu request có deadline tổng 2 giây, không thể để nó chờ pool 2 giây rồi mới bắt đầu query. Cần dành thời gian cho xử lý, dependency khác và response. Với worker bất đồng bộ, deadline có thể khác request trực tuyến nhưng vẫn cần giới hạn tuổi công việc.

### 4.3. Connection leak và giữ connection quá lâu

Connection leak xảy ra khi ứng dụng lấy connection nhưng không trả lại đúng cách. Dùng try-with-resources hoặc cơ chế quản lý transaction/framework để bảo đảm connection được đóng/return trong mọi nhánh thành công và lỗi.

Một số trường hợp không phải leak thật nhưng có tác động tương tự:

- Transaction mở trong lúc gọi HTTP provider.
- Cursor/ResultSet đọc chậm trong khi giữ connection.
- Query bị block bởi lock hoặc I/O.
- Thread bị pause lâu trong lúc connection vẫn được giữ.
- Exception path bỏ qua cleanup.
- Batch giữ một connection xuyên suốt quá nhiều bản ghi.

Theo dõi connection hold duration, leak detection, transaction duration và stack trace của connection được giữ lâu. Tránh bật leak detection với ngưỡng quá thấp trong production nếu nó tạo log noise và overhead.

### 4.4. Pool không thể tăng năng lực database vô hạn

Khi database đã bão hòa CPU, I/O hoặc lock, tăng pool thường làm nhiều query chạy đồng thời hơn và tranh chấp nặng hơn. Throughput có thể không tăng trong khi latency và timeout tăng mạnh. Hãy xác định điểm bão hòa bằng load test, rồi đặt pool/concurrency quanh vùng throughput ổn định có headroom.

Nếu workload có query rất khác nhau, có thể cần tách pool hoặc workload class để truy vấn báo cáo dài không chiếm hết connection của API giao dịch. Cần kiểm soát tổng ngân sách trên database và tránh mỗi pool độc lập tự đặt max mà không phối hợp.

## 5. Đánh giá HTTP và các connection pool khác

Ứng dụng thường có nhiều loại pool ngoài database: HTTP client, gRPC channel, Redis, broker producer/consumer, LDAP hoặc storage client. Mỗi loại có lifecycle và semantics khác nhau.

### 5.1. HTTP client pool

Với HTTP client, theo dõi:

- Maximum total connections và maximum per route/host.
- Pending acquire count và acquire timeout.
- Connect, TLS handshake, response/read timeout.
- Keep-alive và idle connection eviction.
- Connection reuse ratio và connection churn.
- Retry, redirect, proxy và circuit breaker.

Nếu mọi request đều gọi cùng một provider, per-host limit có thể là điểm nghẽn dù total pool còn nhiều slot. Ngược lại, total pool quá lớn có thể tạo quá nhiều socket và request đồng thời đến provider, vượt quota của họ.

### 5.2. gRPC và connection reuse

gRPC thường dùng HTTP/2 multiplexing trên một hoặc một số channel. Một TCP connection có thể mang nhiều stream; vì vậy số channel không tương đương số request đồng thời. Cần xem giới hạn concurrent streams, flow control, channel lifecycle và load balancing. Mở một channel cho mỗi request có thể tạo connection churn và TLS overhead.

### 5.3. Redis, broker và storage client

Với Redis, đánh giá max clients, pool wait, command latency, pipeline/batch size và thời gian giữ connection. Với broker, phân biệt producer connection, consumer connection, consumer concurrency và partition assignment. Với object storage, xem connection reuse, multipart concurrency, retry và bandwidth.

Không áp dụng một con số pool chung cho các client khác nhau. Đọc semantics của thư viện, protocol và server limit; đo tải từ ứng dụng đến dependency thật hoặc môi trường tương đương.

## 6. Đánh giá thread pool và mô hình xử lý

Thread pool giới hạn số công việc có thể chạy đồng thời trên một executor. Kích thước pool cần dựa trên loại công việc, thời gian CPU, thời gian chờ I/O, giới hạn tài nguyên và deadline.

### 6.1. CPU-bound và I/O-bound

**CPU-bound** là công việc chủ yếu tiêu thụ CPU như mã hóa, nén, xử lý ảnh, tính toán hoặc serialize dữ liệu lớn. Tăng số thread vượt quá khả năng CPU thường làm tăng context switching và cạnh tranh CPU, không làm throughput tăng tương ứng.

**I/O-bound** là công việc thường xuyên chờ database, HTTP, file hoặc broker. Có thể cần nhiều công việc đồng thời hơn số CPU cores vì một số thread đang chờ I/O. Tuy nhiên, số thread lớn không làm dependency xử lý nhanh hơn; nó có thể tăng số connection, memory và áp lực lên downstream.

Không dùng công thức “số thread bằng số core” cho mọi executor. Đối với CPU-bound, số worker gần số core khả dụng là điểm bắt đầu để đo. Với I/O-bound, ước lượng theo tỷ lệ thời gian chờ và thời gian CPU, sau đó kiểm thử. Luôn giới hạn concurrency theo dependency và memory.

### 6.2. Platform thread và virtual thread

Platform thread thường gắn với tài nguyên hệ điều hành và có chi phí bộ nhớ/điều phối đáng kể. Virtual thread trong Java cho phép tạo nhiều luồng nhẹ hơn cho các tác vụ blocking phù hợp, nhưng không làm tăng CPU, database connection, file descriptor hoặc năng lực downstream.

Khi dùng virtual thread:

- Vẫn giới hạn concurrency với database và provider bằng pool, semaphore hoặc bulkhead.
- Kiểm tra các thao tác blocking và thư viện native/monitor có thể làm pin carrier thread theo phiên bản runtime.
- Không tạo hàng triệu tác vụ cùng lúc nếu chúng giữ payload/buffer lớn.
- Theo dõi heap, native memory, pinned thread, scheduler và thời gian chờ resource.
- Kiểm thử trên đúng JDK và framework version dự kiến production.

Virtual thread có thể giảm chi phí thread cho I/O blocking, nhưng không thay thế backpressure hoặc giới hạn tài nguyên.

### 6.3. Event loop và reactive runtime

Event loop xử lý nhiều sự kiện trên một số ít thread. Nếu chạy blocking call hoặc công việc CPU dài trên event-loop thread, các request khác cùng loop có thể bị trì hoãn. Với reactive stack, phải chuyển blocking work sang scheduler phù hợp và giới hạn concurrency ở boundary.

Đánh giá:

- Event loop thread count và utilization.
- Pending task/queue và scheduling delay.
- Blocking call detection.
- Bounded elastic/worker scheduler size và queue limit.
- Connection pool và downstream concurrency.
- Backpressure được truyền qua pipeline hay bị mất ở adapter.

Không nên tăng event loop thread chỉ để xử lý một blocking dependency. Cần tìm blocking path và đặt nó trên executor phù hợp.

## 7. Queue, executor và backpressure

Thread pool thường đi kèm queue chứa task đang chờ. Queue không giới hạn có thể khiến hệ thống nhận nhiều công việc hơn khả năng xử lý, tăng memory và kéo dài latency.

### 7.1. Chọn queue bounded

Với mỗi executor, ghi:

- Core/max thread count.
- Queue type và capacity.
- Rejection policy khi queue đầy.
- Task timeout/deadline và cách hủy task đã quá hạn.
- Shutdown behavior và cách drain task.
- Task priority/fairness nếu có.
- Metrics cho active thread, queue size, wait time và rejected count.

Queue capacity nên gắn với thời gian chờ tối đa mà nghiệp vụ chấp nhận. Nếu queue đầy, hệ thống cần từ chối sớm, throttle, trả lỗi có thể retry hoặc chuyển công việc sang durable queue theo hợp đồng. Không nên âm thầm giữ task vô hạn.

### 7.2. Rejection policy

Các chính sách thường gặp gồm từ chối ngay, chạy task trên caller thread, loại task cũ hoặc loại task mới. Mỗi chính sách có tác động khác nhau. Chạy trên caller thread có thể tạo backpressure nhưng cũng làm request thread bị kéo vào công việc nền; loại task cũ có thể làm mất công việc quan trọng; từ chối ngay cần có response/error semantics rõ.

Với công việc nghiệp vụ cần đảm bảo không mất, không dùng queue in-memory làm nơi lưu duy nhất nếu process restart có thể làm mất task. Dùng durable queue hoặc database-backed job store và định nghĩa retry/DLQ.

### 7.3. Backpressure xuyên suốt

Backpressure chỉ hiệu quả khi giới hạn được truyền đến nguồn tạo tải. Nếu API nhận request không giới hạn rồi đẩy vào executor bounded, executor đầy nhưng heap vẫn có thể chứa hàng triệu request hoặc payload. Cần giới hạn từ ingress/API, semaphore, queue, broker producer và consumer.

Xác định cách phản hồi khi đạt giới hạn:

- HTTP 429/503 với retry guidance phù hợp.
- Từ chối message publish hoặc dùng producer flow control.
- Giảm consumer concurrency để bảo vệ downstream.
- Giới hạn batch size hoặc tốc độ replay.
- Tạm dừng chức năng không thiết yếu khi hệ thống quá tải.

Không retry ngay lập tức khi nhận overload response; cần backoff và jitter để tránh tạo burst mới.

## 8. Phân tích cạnh tranh tài nguyên

Contention xảy ra khi nhiều công việc cùng cần một tài nguyên có giới hạn hoặc một vùng dữ liệu dùng chung. Có thể xảy ra dù CPU trung bình thấp.

### 8.1. CPU contention

Dấu hiệu gồm CPU utilization cao kéo dài, run queue tăng, throttling, context switch nhiều và latency tăng. Trên container, CPU limit có thể gây throttling theo quota dù node còn CPU ở thời điểm khác. Kiểm tra cả usage, limit, throttled time và node-level contention.

Giải pháp có thể là giảm concurrency CPU-bound, tối ưu thuật toán, tăng CPU request/limit theo capacity model, tách workload hoặc điều chỉnh batch. Tăng replica mà không tính tổng downstream connection có thể chuyển nghẽn từ CPU sang database.

### 8.2. Memory contention và garbage collection

Thread, queue, request body, response buffer, cache và connection pool đều tiêu thụ memory. Queue lớn giữ nhiều task/payload; thread nhiều có thể tăng stack/native memory; pool lớn giữ buffer và state. Heap pressure làm GC thường xuyên hoặc pause dài; native memory pressure có thể gây OOM dù heap chưa đầy.

Theo dõi heap occupancy, allocation rate, GC pause/frequency, native memory, thread count, direct buffer, queue size và container memory. Kiểm tra peak memory trong burst và rollout, không chỉ steady state.

### 8.3. Lock contention và deadlock

Lock contention xảy ra khi nhiều thread tranh chấp cùng monitor, mutex, row lock hoặc advisory lock. Deadlock xảy ra khi các tác vụ chờ vòng tròn tài nguyên.

Dấu hiệu gồm thread dump có nhiều thread BLOCKED/WAITING trên cùng lock, DB lock wait/deadlock tăng, transaction duration dài và throughput giảm dù CPU không cao.

Giảm contention bằng cách rút ngắn critical section, tránh network call trong lúc giữ lock/transaction, giảm phạm vi khóa, dùng optimistic concurrency khi phù hợp, chuẩn hóa thứ tự lấy lock và phân vùng dữ liệu. Không thay lock bằng retry vô hạn; retry transaction cần giới hạn và idempotency.

### 8.4. I/O và network contention

Disk throughput, IOPS, fsync latency, network bandwidth, packet loss và connection tracking có thể giới hạn năng lực. Database có thể chậm do storage latency dù query plan không đổi. Telemetry exporter hoặc log volume tăng có thể tranh chấp network/disk với workload chính.

Tách metric ứng dụng với metric nền tảng: query latency, storage latency, I/O wait, network retransmit, packet drops, bandwidth, file descriptor và socket state. Tách workload nặng hoặc giới hạn logging/telemetry nếu chúng ảnh hưởng traffic chính, nhưng vẫn giữ đủ tín hiệu vận hành cần thiết.

## 9. Cô lập workload và bảo vệ dependency

Một nhóm công việc không nên chiếm toàn bộ tài nguyên của dịch vụ nếu có thể làm gián đoạn hành vi quan trọng hơn.

Các cơ chế thường dùng:

- **Bulkhead:** tách executor/pool hoặc concurrency budget cho các dependency/workload khác nhau.
- **Semaphore:** giới hạn số thao tác đồng thời đến một tài nguyên.
- **Rate limit:** giới hạn tốc độ request hoặc công việc theo caller/tenant.
- **Circuit breaker:** ngừng tạm thời gọi dependency đang lỗi liên tục.
- **Queue partition/priority:** tách công việc theo loại hoặc mức quan trọng.
- **Resource quota:** giới hạn CPU, memory, connection và storage theo workload.
- **Admission control:** chỉ nhận thêm công việc khi còn năng lực xử lý trong deadline.

Ví dụ, API giao dịch và batch báo cáo dùng chung database. Có thể giới hạn batch ở 5 connection và chạy trong cửa sổ ít tải, trong khi API có pool riêng trong ngân sách đã phân bổ. Cần bảo đảm tổng connection của hai pool cộng với workload khác vẫn dưới DB budget. Pool riêng không tạo thêm năng lực database; nó chỉ ngăn một workload chiếm hết phần tài nguyên đã dành cho workload khác.

## 10. Đặt cấu hình pool và thread trong ngân sách tổng

Một dịch vụ có thể có nhiều pool và executor. Cần lập bảng tổng hợp để tránh cấu hình từng thành phần độc lập.

| Thành phần | Max mỗi replica | Replica tối đa | Tổng concurrency tiềm năng | Giới hạn bên ngoài |
|---|---:|---:|---:|---|
| JDBC pool | 20 | 6 | 120 DB connections | DB connection budget |
| HTTP provider A | 30 | 6 | 180 connections/requests theo client semantics | Provider quota/concurrency |
| Worker executor | 40 | 6 | 240 tasks | CPU, memory, DB pool và queue |
| Reconciliation executor | 5 | 2 | 10 tasks | DB lock và provider quota |
| Telemetry exporter | Theo SDK config | 6 | Theo batch/queue | Collector capacity và network |

Các con số minh họa, không phải khuyến nghị. Cần phân biệt connection với concurrent request: HTTP/2 có thể multiplex nhiều stream trên một connection; broker có thể dùng một connection cho nhiều channel; worker task có thể chờ mà chưa giữ connection. Hãy dùng đúng đơn vị của từng thư viện.

### 10.1. Autoscaling làm thay đổi tổng pool

Khi số replica tăng, tổng pool connection và thread cũng tăng. Nếu mỗi pod có pool max 30 và autoscaler tăng từ 3 lên 12 pod, khả năng mở connection tăng từ 90 lên 360. Database có thể bị quá tải chính trong lúc autoscaling nhằm xử lý traffic tăng.

Đánh giá phải dùng replica tối đa và surge replica trong rollout, không chỉ replica bình thường. Nếu rollout cho phép chạy đồng thời old/new ReplicaSet, tính cả connection của hai phiên bản. Cân nhắc connection proxy, pool nhỏ hơn mỗi pod, giới hạn autoscaling, admission control hoặc ngân sách pool động theo replica count.

### 10.2. Startup storm và connection churn

Khi nhiều pod khởi động cùng lúc, pool có thể tạo connection đồng loạt, làm database hoặc identity provider quá tải. Nếu minIdle cao, startup có thể tạo burst lớn. Khi pod scale down, connection đóng đồng thời và transaction đang chạy có thể bị ảnh hưởng.

Dùng staggered startup, connection initialization có giới hạn, retry có backoff/jitter và readiness chỉ thành công khi dependency thiết yếu sẵn sàng. Không để liveness probe restart hàng loạt pod chỉ vì dependency tạm thời chậm; phân biệt readiness với liveness.

## 11. Đo lường và dashboard

Dashboard cần cho biết pool đang được sử dụng đến đâu, request chờ bao lâu và dependency có khả năng xử lý thêm tải không.

### 11.1. Metric cho connection pool

- Active, idle, total và pending/waiting connection.
- Acquire latency theo percentile.
- Connection usage/hold duration.
- Acquire timeout, validation failure và connection creation error.
- Connection leak warning.
- Database active session, max connection, query latency, lock wait và transaction duration.

### 11.2. Metric cho thread/executor

- Active thread, current/max pool size và thread creation.
- Queue depth, queue wait time và task age.
- Rejected task, cancelled task và task timeout.
- Task execution duration theo loại công việc.
- Thread state, blocked time, deadlock và context switch nếu có.
- Event-loop scheduling delay và blocking call nếu dùng reactive runtime.

### 11.3. Metric cho tài nguyên

- CPU usage, throttling, run queue và node pressure.
- Heap, native memory, allocation rate và GC pause.
- Disk IOPS/latency, I/O wait và filesystem capacity.
- Network throughput, retransmit, packet drop, socket/file descriptor.
- Container restart, OOM kill và readiness failure.

### 11.4. Kết nối với SLI/SLO

Pool wait, thread queue time và CPU là chỉ báo chẩn đoán. SLI chính vẫn nên phản ánh hành vi người dùng như success rate, latency, completion deadline hoặc processing lag. Ví dụ, alert pool wait tăng cần được đánh giá cùng API p95/p99 latency và error rate để xác định tác động thực tế.

Dashboard nên phân đoạn theo service, operation, dependency, replica/region và workload class. Tránh label có cardinality quá cao như request ID hoặc user ID. Ghi rõ đơn vị, aggregation và giới hạn metric để người trực diễn giải chính xác.

## 12. Thiết lập cảnh báo và ngưỡng hành động

Không có một ngưỡng phần trăm pool hoặc thread phù hợp cho mọi hệ thống. Ngưỡng cần dựa trên tải bình thường, headroom, SLO, thời gian phản ứng và mức độ ảnh hưởng khi pool cạn.

Các tín hiệu đáng xem xét:

- Pending connection acquire kéo dài hoặc tăng liên tục.
- Connection acquisition timeout vượt ngưỡng.
- Active connection duy trì sát max trong khi latency tăng.
- Thread executor queue age vượt deadline.
- Rejected task hoặc task timeout tăng.
- CPU throttling hoặc memory pressure kéo dài.
- DB lock wait/deadlock, connection usage hoặc query latency tăng.
- Consumer lag và oldest message age tăng.
- Một workload làm ảnh hưởng SLI của workload ưu tiên cao.

Alert cần có owner, severity, dashboard và runbook. Một pool utilization cao trong vài giây có thể là burst bình thường; pending acquire kéo dài cùng request latency tăng là tín hiệu có ý nghĩa hơn. Dùng duration, rate of change và kết hợp nhiều metric để giảm false positive.

## 13. Quy trình capacity test và contention test

Đánh giá cấu hình cần dựa trên tải đại diện và thử nghiệm có thể lặp lại.

### 13.1. Chuẩn bị test

- Chọn workload mix phản ánh traffic production, gồm request trực tuyến, consumer và batch.
- Xác định target throughput, latency percentile, error rate và thời gian chạy.
- Dùng dữ liệu có kích thước và phân phối tương tự thực tế.
- Mô phỏng số replica tối đa hoặc tính chính xác tổng concurrency.
- Cấu hình dependency gần production nhất có thể.
- Thu thập metrics ở application, pool, database, runtime và hạ tầng.
- Xác định tiêu chí dừng để tránh gây hại cho môi trường chia sẻ.

### 13.2. Các loại thử nghiệm

| Test | Mục tiêu | Điều cần quan sát |
|---|---|---|
| Load test | Đánh giá tải dự kiến | Throughput, latency, pool occupancy, CPU/memory |
| Stress test | Tìm điểm bão hòa và failure mode | Queue growth, timeout, rejection, recovery |
| Spike test | Kiểm tra burst đột ngột | Startup/connection storm, autoscaling lag, backpressure |
| Soak test | Phát hiện leak và suy giảm dài hạn | Pool/thread/memory trend, connection churn, GC |
| Dependency degradation | Mô phỏng DB/provider chậm hoặc lỗi | Pool hold time, retry amplification, bulkhead |
| Contention test | Tạo tranh chấp lock/CPU/I/O có kiểm soát | Lock wait, throttling, throughput collapse |
| Recovery test | Khôi phục sau khi bỏ tải hoặc dependency phục hồi | Queue drain, pool recovery, SLI return to normal |

### 13.3. Thay đổi từng biến có kiểm soát

Khi thử pool size hoặc thread count, thay đổi từng yếu tố hoặc dùng ma trận thử nghiệm có kiểm soát. Ghi lại config revision, replica count, data size và dependency condition. Nếu đồng thời tăng pool, thread, CPU và replica, sẽ khó biết thay đổi nào tạo ra cải thiện hoặc suy giảm.

Đánh giá không chỉ tại peak throughput. Xem xét vùng hoạt động ổn định trước điểm bão hòa, khả năng chịu burst, thời gian phục hồi và tác động khi một dependency chậm. Một cấu hình đạt throughput mục tiêu nhưng có p99 latency tăng đột biến và không còn headroom có thể không phù hợp production.

## 14. Ví dụ phân tích điểm nghẽn

Giả sử một API có 6 replica. Mỗi replica có JDBC pool max 20, HTTP client pool max 30 và executor tối đa 50 thread. Khi traffic tăng, API p99 latency tăng từ 300 ms lên 4 giây; active DB connections gần 120; pending acquire tăng; database CPU ở mức cao và lock wait cũng tăng.

Không nên kết luận ngay rằng JDBC pool 20 quá nhỏ. Dữ liệu cho thấy toàn bộ 120 connection đang được dùng và database đã có CPU/lock pressure. Tăng pool lên 40 mỗi replica có thể làm tổng connection lên 240 và tăng contention. Cần điều tra query plan, transaction duration, lock, batch workload và thời gian giữ connection. Nếu connection bị giữ trong khi gọi provider, rút ngắn transaction có thể cải thiện đáng kể mà không cần tăng pool.

Một cách phân tích:

1. So sánh request rate, số lần DB acquire trên mỗi request và connection hold duration.
2. Xác định pending acquire tăng trước hay sau khi DB query latency tăng.
3. Kiểm tra active sessions, lock wait, slow query và DB CPU/I/O.
4. Kiểm tra thread dump xem thread đang chờ DB, HTTP provider hay lock nội bộ.
5. Xác định batch hoặc consumer có dùng chung pool và có tạo burst không.
6. Thử giảm concurrency batch, rút ngắn transaction hoặc tối ưu query trong môi trường kiểm thử.
7. Đo lại throughput, p95/p99, pool wait và DB headroom.

Nếu DB đã bão hòa, giảm concurrency có thể làm throughput hoàn tất tăng lên vì giảm contention và thời gian chờ. Nếu DB còn headroom nhưng pool nhỏ gây pending acquire trong khi DB active session thấp, tăng pool có kiểm soát có thể hợp lý. Cần dùng bằng chứng để phân biệt hai trường hợp.

## 15. Ví dụ cấu hình minh họa

Ví dụ sau minh họa cách đặt pool và timeout trong một ứng dụng Java dùng HikariCP. Các giá trị cần được thay bằng kết quả capacity test và ngân sách database của hệ thống thực tế.

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 1000
      validation-timeout: 500
      idle-timeout: 600000
      max-lifetime: 1800000
      pool-name: order-api-db
```

Không sao chép các giá trị mẫu mà không xét số replica và DB budget. `connection-timeout` phải phù hợp với deadline request; `max-lifetime` cần thấp hơn giới hạn lifetime của DB/proxy nếu có; `minimum-idle` ảnh hưởng startup connection burst và số connection giữ nhàn rỗi. Tham số chính xác và đơn vị phải được xác minh theo HikariCP version.

Một executor bounded có thể được cấu hình theo nguyên tắc tương tự:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    60,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(200),
    threadFactory,
    new ThreadPoolExecutor.AbortPolicy()
);
```

Ví dụ chỉ minh họa bounded queue và rejection policy. Core/max thread, queue capacity và chính sách từ chối phải dựa trên workload, deadline và tài nguyên. Khi queue đầy, caller cần xử lý `RejectedExecutionException` theo hợp đồng; không để exception bị nuốt hoặc trả thành công giả.

## 16. Runbook khi pool cạn hoặc thread starvation

Runbook cần giúp người trực xác định pool nào cạn, công việc nào giữ tài nguyên và dependency nào gây nghẽn.

Trình tự điều tra tham khảo:

1. Xác định SLI bị ảnh hưởng, operation, region và thời điểm bắt đầu.
2. Kiểm tra request rate, throughput, p95/p99 và error/timeout rate.
3. Xác định pool có pending acquire hoặc active chạm max.
4. Kiểm tra hold duration, query latency, dependency latency và timeout.
5. Lấy thread dump hoặc executor metrics để phân loại RUNNABLE, BLOCKED và WAITING.
6. Kiểm tra CPU throttling, heap/native memory, GC, I/O và network.
7. Kiểm tra DB sessions, lock wait, deadlock, slow query và connection limit.
8. Xác định batch, consumer hoặc retry storm đang chiếm tài nguyên.
9. Áp dụng biện pháp giảm tải an toàn: throttle, giảm worker concurrency, pause batch, shed noncritical load hoặc mở rộng tài nguyên đã được kiểm chứng.
10. Xác minh SLI phục hồi, queue drain và pool có headroom trở lại.
11. Ghi lại config/scale change, thời hạn và kế hoạch hoàn nguyên.

Không tăng pool hoặc thread ngay khi thấy timeout. Nếu dependency đang bão hòa, tăng concurrency có thể làm sự cố nặng hơn. Mọi thay đổi khẩn cấp cần theo quyền vận hành, có audit và được rà soát sau sự cố.

### 16.1. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| DB pool pending cao, DB active thấp | Pool quá nhỏ, connection leak, app giữ connection | Hold duration, leak detection, acquire path |
| DB pool pending cao, DB CPU/lock cao | Database bão hòa hoặc query chậm | Slow query, lock, I/O, concurrency và batch |
| HTTP pool pending cao | Provider chậm, per-host limit thấp, response body không được đóng | Provider latency, pool per route, connection reuse |
| Executor queue tăng, active=max | Task chậm hoặc concurrency thiếu | Task duration, blocking dependency, rejection |
| Thread count cao, CPU thấp | Nhiều thread chờ I/O/lock hoặc pool không giới hạn | Thread dump, blocked/waiting, queue age |
| CPU cao, throughput không tăng | CPU saturation, context switching hoặc lock contention | Run queue, profile, throttling, critical section |
| Memory tăng theo thời gian | Queue/payload giữ lâu, leak, thread/native buffer | Heap dump/profile, queue size, GC, native memory |
| Latency tăng sau autoscale | Tổng pool vượt dependency budget, startup storm | Replica count, total connections, startup metrics |
| Batch làm API chậm | Tài nguyên/pool dùng chung, lock hoặc I/O contention | Workload isolation, DB budget, scheduling |

## 17. Đưa đánh giá pool và contention vào ORR

Reviewer cần xác nhận cấu hình được chọn dựa trên tải và giới hạn thực tế, có headroom, có cơ chế điều tiết và có thể quan sát khi quá tải.

| Câu hỏi ORR | Bằng chứng cần xem |
|---|---|
| Workload và peak/burst đã được mô tả? | Traffic profile, workload mix, forecast và capacity model |
| Pool size được tính trên tổng replica? | Connection budget, autoscaling max, rollout surge và dependency limit |
| Connection acquire/hold được đo? | Pool metrics, DB session metrics, trace và load test |
| Thread/executor có giới hạn? | Runtime config, bounded queue, rejection behavior và thread metrics |
| CPU-bound và I/O-bound workload được phân biệt? | Profiling, thread dump, load test và runtime model |
| Batch/consumer có làm ảnh hưởng API quan trọng? | Bulkhead/quota, concurrency limit và mixed workload test |
| Có backpressure khi quá tải? | Rate limit, admission control, queue cap và overload test |
| Resource contention đã được kiểm thử? | Stress/soak/spike/lock test và recovery evidence |
| SLI/SLO có phản ánh tác động? | Dashboard, latency/error/completion SLI và alert |
| Runbook có hướng dẫn khi pool cạn? | Runbook, on-call ownership, quyền thao tác và diễn tập |
| Cấu hình có owner và quy trình thay đổi? | Config inventory, change record, rollback và config revision |

Các điều kiện có thể chặn phát hành gồm: tổng pool vượt giới hạn dependency, queue không giới hạn, thread starvation dưới tải dự kiến, thiếu backpressure, không có cách nhận biết pool exhaustion hoặc batch có thể làm gián đoạn traffic nghiệp vụ quan trọng. Ngoại lệ cần có người chấp nhận rủi ro đúng thẩm quyền, phạm vi, biện pháp giảm thiểu và thời hạn.

## 18. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chọn pool theo một replica | Tổng connection vượt DB budget khi scale | Tính theo replica tối đa và mọi workload |
| Tăng pool khi DB đã bão hòa | Tăng contention và latency | Xác định DB headroom, lock và query trước khi tăng |
| Chọn thread count theo số core cho mọi tác vụ | I/O workload bị giới hạn hoặc CPU workload oversubscribe | Phân loại workload và đo thời gian CPU/wait |
| Queue không giới hạn | Memory tăng và latency kéo dài | Bounded queue, deadline và rejection/backpressure |
| Dùng pool chung cho API và batch | Batch chiếm tài nguyên traffic quan trọng | Bulkhead, pool/concurrency budget riêng |
| Giữ connection trong lúc gọi network | Connection hold time tăng, pool cạn | Commit/return connection trước khi gọi dependency khi semantics cho phép |
| Không đo acquire wait và hold duration | Không phân biệt pool nhỏ với dependency chậm | Instrument riêng các giai đoạn |
| Dựa vào CPU trung bình | Bỏ qua throttling, lock và tail latency | Theo dõi run queue, throttling, lock và percentile |
| Cho rằng virtual thread giải quyết mọi giới hạn | DB/socket/CPU vẫn có thể cạn | Giới hạn downstream concurrency và memory |
| Autoscale không tính pool tổng | Scale-out làm quá tải database/provider | Tính max replicas, surge và connection budget |
| Không kiểm thử soak/recovery | Leak hoặc backlog dài hạn bị bỏ sót | Chạy soak, spike và recovery test |

## 19. Tiêu chí hoàn thành đánh giá

Đánh giá có thể đưa ra ORR khi đáp ứng các điều kiện sau:

1. Workload mix, peak rate, burst, concurrency và dependency calls được mô tả.
2. Connection pool được tính theo thời gian giữ tài nguyên, replica tối đa và ngân sách dependency.
3. Các tham số acquire timeout, idle, lifetime, validation và leak detection có lý do cấu hình.
4. Thread/executor có giới hạn, queue bounded, deadline và rejection behavior rõ.
5. CPU-bound, I/O-bound, event-loop và blocking work được phân loại đúng.
6. Pool/concurrency được cô lập khi workload có thể ảnh hưởng lẫn nhau.
7. CPU, memory, GC, I/O, network và lock contention có telemetry phù hợp.
8. Có backpressure, admission control hoặc load shedding khi đạt giới hạn.
9. Đã kiểm thử load, stress, spike, soak, dependency degradation và recovery theo mức rủi ro.
10. Dashboard/alert liên kết được pool saturation với SLI/SLO và có runbook xử lý.
11. Tổng concurrency khi autoscaling/rollout vẫn nằm trong giới hạn đã phê duyệt.
12. Owner, config revision, bằng chứng test và quy trình rollback được ghi nhận.

Khi pool, thread và tài nguyên được đánh giá như một ngân sách tổng, nhóm có thể dự báo điểm nghẽn trước khi production, giữ workload quan trọng hoạt động khi tải tăng và tránh khuếch đại sự cố do concurrency không kiểm soát. Bằng chứng đo lường và thử nghiệm giúp ORR quyết định triển khai dựa trên năng lực thực tế của dịch vụ và các dependency.
