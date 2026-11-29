# Chọn giới hạn kết nối và hàng đợi theo dung lượng thực

Khi Apache Tomcat phải phục vụ lưu lượng cao, một phản ứng thường gặp là tăng `maxThreads`, `maxConnections` hoặc `acceptCount` cho đến khi không còn thấy request bị từ chối. Cách này nguy hiểm: mỗi thông số giới hạn **một loại tài nguyên hoặc hàng đợi khác nhau**, và hàng đợi lớn hơn chỉ có thể làm request chờ lâu hơn trước khi timeout nếu bottleneck thực sự là CPU, cơ sở dữ liệu hoặc dịch vụ bên ngoài.

Trong hệ thống Java web production, **dung lượng thực** là lượng công việc mà **toàn chuỗi** (load balancer → Tomcat Connector/Executor → Servlet → JDBC pool → database/downstream) có thể xử lý với latency, error rate và mức dùng tài nguyên chấp nhận được. Một Connector nhận 10.000 socket không có nghĩa JVM xử lý đồng thời 10.000 request. Một pool có 400 thread cũng không có nghĩa database thực thi 400 giao dịch hiệu quả.

Bài học này hướng dẫn cách **đo trước, tính ngân sách, chọn giới hạn, thử tải rồi kiểm chứng** trên Tomcat; phân biệt hàng đợi TCP ở hệ điều hành với hàng đợi tác vụ của Executor và hàng chờ connection ở JDBC pool; xử lý overload có kiểm soát thay vì tích lũy độ trễ vô hạn. Các ví dụ chỉ minh họa phương pháp, **không phải giá trị tối ưu mặc định cho mọi ứng dụng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt số socket đang mở, số request đang xử lý, số worker thread và số request đang chờ.
2. Giải thích vai trò của `maxConnections`, `acceptCount`, `maxThreads` và `Executor.maxQueueSize`.
3. Hiểu vì sao HTTP keep-alive, HTTP/2, WebSocket và Servlet async làm méo trực giác “một kết nối = một request = một thread”.
4. Dùng quan hệ lưu lượng – thời gian xử lý – độ đồng thời (Little's Law) để ước lượng mức tải ban đầu.
5. Định cỡ theo CPU, JDBC pool, database, bộ nhớ, deadline và tail latency.
6. Xác định nơi đặt giới hạn nhận thêm công việc và hàng đợi hữu hạn để bảo vệ downstream.
7. Đọc chỉ số qua JMX, log và proxy để biết đang nghẽn ở lớp nào.
8. Thiết kế load test có ramp, steady state, burst, soak và failure injection được kiểm soát.
9. Lập kế hoạch rollout, autoscaling, canary và rollback cấu hình Tomcat.
10. Tránh anti-pattern: tăng mọi giới hạn, retry vô hạn hoặc dùng một giá trị “chuẩn” không đo đạc.

## 2. Chuỗi hàng đợi của một HTTP request

Một request có thể phải đi qua nhiều “cửa” trước khi chạy logic Servlet.

```mermaid
flowchart LR
    C[Client] --> L[CDN / Load Balancer]
    L --> B[OS TCP listen backlog]
    B --> K[Tomcat Connector: open connections]
    K --> Q[Executor task queue]
    Q --> W[Worker thread / Servlet]
    W --> J[JDBC pool wait queue]
    J --> D[(Database)]
    W --> S[Downstream API]
```

Mỗi tầng có một giới hạn và điều kiện chờ riêng:

| Vị trí | Tài nguyên/hàng đợi | Ví dụ kiểm soát |
|---|---|---|
| Client/proxy | Số request in-flight, retry và timeout | Proxy/LB concurrency, rate limit, upstream timeout |
| Kernel TCP | Kết nối đang chờ được accept hoặc hoàn thành bước xử lý phù hợp | Listen backlog; `acceptCount` là tham số Tomcat đưa cho OS |
| Connector | Các kết nối được Tomcat giữ/nhận | `maxConnections` của Connector |
| Executor/worker | Tác vụ thực thi Java đồng thời | `maxThreads`; shared `Executor` |
| Executor queue | Tác vụ chờ worker rảnh | `maxQueueSize` nếu Executor hỗ trợ |
| JDBC pool | Các request chờ database connection | `maxTotal`/`maxActive`/`maximumPoolSize` và borrow timeout |
| Database | Transaction/SQL, lock, I/O | DB connection quota, CPU, statement/transaction timeout |

**Không cộng các con số của các tầng để suy ra “tổng khả năng xử lý”.** Hàng đợi không tự tăng throughput khi tài nguyên phục vụ phía sau đã đạt giới hạn.

## 3. Bốn đại lượng cần đo riêng

| Đại lượng | Câu hỏi được trả lời | Đơn vị |
|---|---|---|
| **Open connections** | Tomcat hiện giữ bao nhiêu kết nối mạng? | Connections |
| **In-flight requests** | Có bao nhiêu request đang được xử lý/chưa hoàn tất? | Requests |
| **Busy worker threads** | Bao nhiêu worker đang thực thi tác vụ? | Threads |
| **Queued tasks** | Bao nhiêu tác vụ đã được nhận nhưng chưa có worker xử lý? | Tasks |

Những đại lượng này chỉ gần nhau trong mô hình HTTP/1.1 blocking đơn giản. Với HTTP/1.1 keep-alive, một socket idle có thể chiếm slot connection nhưng không chiếm worker. Với Servlet asynchronous/nonblocking, một request có thể tồn tại lâu mà không giữ worker suốt thời gian. Với HTTP/2, nhiều stream/request có thể dùng **một kết nối**. Với WebSocket, một connection sống hàng giờ nhưng số message cần xử lý thay đổi theo thời gian.

Do đó, **không được lấy `maxConnections` làm con số max concurrent requests** hoặc lấy `maxThreads` làm con số max users.

## 4. `maxConnections`: giới hạn kết nối của Connector

Trong nhiều HTTP Connector của Tomcat, `maxConnections` giới hạn số kết nối mà Connector sẽ chấp nhận/quản lý đồng thời theo semantics của implementation. Ví dụ:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="2000" />
```

Khi giới hạn connection đạt tới mức được Connector áp dụng, Tomcat có thể tạm ngừng nhận thêm kết nối ở lớp ứng dụng; các kết nối mới có thể chờ tại tầng hệ điều hành trong giới hạn tương ứng hoặc bị từ chối/timeout theo tình trạng thực tế.

**Điểm cần nhớ:**

- `maxConnections=2000` không đồng nghĩa 2.000 request đang dùng worker.
- Connection keep-alive không có request đang chạy vẫn có thể tiêu thụ connection slot.
- Connection WebSocket hoặc HTTP/2 có đặc tính khác HTTP/1.1; cần đo đúng protocol và bản Connector.
- Cách đếm và giá trị mặc định phụ thuộc phiên bản/protocol/implementation, kể cả NIO/NIO2 và Connector khác.
- Nếu proxy mở nhiều backend connections trên nhiều node, cần phân biệt số TCP connection phía **proxy–Tomcat** và số client connections phía ngoài.

Giá trị thích hợp phải dựa trên **số kết nối hoạt động/idle đo thực tế, memory budget, protocol mix và khả năng xử lý request**, không dựa vào tổng số người dùng đăng ký.

## 5. `acceptCount`: TCP backlog không phải hàng đợi Servlet

`acceptCount` liên quan độ dài backlog mà Tomcat yêu cầu hệ điều hành cho server socket:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           acceptCount="100" />
```

Về mặt vận hành, backlog giữ **những kết nối TCP đang chờ được ứng dụng accept** trong phạm vi cơ chế của OS. Khi Tomcat ngừng accept hoặc không accept kịp, các kết nối đến có thể chờ, timeout hoặc bị từ chối tùy kernel/proxy và tải.

**Không nhầm `acceptCount` với:**

- Số HTTP requests đang chờ Servlet chạy.
- `Executor.maxQueueSize` — hàng đợi tác vụ Java.
- `maxConnections` — kết nối Tomcat đang quản lý.
- Số SYN chưa hoàn thành TCP handshake (một hàng đợi kernel khác).
- Request queue tại CDN/Nginx/Ingress.

Giá trị backlog có thể bị hệ điều hành giới hạn bởi cấu hình listen backlog như `net.core.somaxconn` trên Linux, và cách thực thi phụ thuộc nền tảng. `acceptCount=5000` không đảm bảo kernel thực sự giữ chính xác 5.000 kết nối chờ, cũng không đảm bảo mọi kết nối sẽ đi vào ứng dụng.

Một backlog rất lớn đôi khi chỉ làm các TCP connections chờ lâu hơn trước khi bị client/proxy timeout. Cần đo cả **accept latency, connect error, retries và tail latency** thay vì chỉ nhìn số lần connection refused.

## 6. `maxThreads`: năng lực thực thi của worker

Với HTTP/1.1 Connector dùng thread pool nội bộ của Tomcat, `maxThreads` là một giới hạn quan trọng cho số worker thực hiện các tác vụ tương ứng:

```xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxThreads="140"
           minSpareThreads="20" />
```

Nhưng một worker thread đang bận có thể đang:

- Thực thi CPU-bound Java code.
- Chờ connection từ JDBC pool.
- Chờ SQL hoặc database lock.
- Gọi API downstream chậm.
- Đọc/ghi dữ liệu theo đường I/O blocking.
- Thực thi Filter, Servlet, Listener hoặc framework middleware.

Tăng `maxThreads` chỉ có ích khi bottleneck thực sự là thiếu worker **và downstream còn capacity**. Nếu database chậm, 400 worker có thể tạo 400 tác vụ chờ DB và tăng heap/context switching mà không tăng throughput.

`minSpareThreads` liên quan số worker dự phòng được duy trì theo cơ chế thread pool; không phải quota request và cũng không phải bảo đảm “luôn có từng ấy thread rảnh”.

## 7. Shared Executor có thể thay thế thread pool Connector

Tomcat cho phép đặt `Executor` dưới `Service` rồi cho nhiều Connector dùng chung. Khi Connector trỏ đến Executor, các thông số quản lý worker như `maxThreads` trên Connector có thể **không còn là nơi quyết định giới hạn thực**.

Ví dụ:

```xml
<Service name="Catalina">
    <Executor name="sharedWorkers"
              namePrefix="tomcat-worker-"
              maxThreads="140"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="sharedWorkers"
               maxConnections="2000"
               acceptCount="100" />
</Service>
```

Đoạn trên là **một phần cấu hình minh họa**; trong `server.xml` thật, Service còn các thành phần như Engine/Host và các Connector khác. Không thay thế cả Service bằng snippet.

Ý nghĩa:

- `Executor.maxThreads`: giới hạn worker theo implementation Executor được chọn.
- `Executor.maxQueueSize`: giới hạn hàng đợi task nếu Executor tương ứng hỗ trợ thuộc tính này.
- `Connector.maxConnections`: giới hạn connection của Connector vẫn có phạm vi riêng.
- `Connector.acceptCount`: backlog ở tầng TCP.
- Nếu hai Connector cùng dùng `sharedWorkers`, chúng cạnh tranh worker/queue của **cùng Executor**, không có mỗi Connector 140 worker riêng.

**Đừng đặt `maxThreads` trên Connector rồi tin giá trị đó đang được áp dụng** khi Connector đã có `executor="..."`. Kiểm tra cấu hình hiệu lực, JMX Executor metrics và thử tải để xác minh.

## 8. Hàng đợi tác vụ Executor khác TCP backlog

Một tác vụ có thể đã được Tomcat chấp nhận nhưng chưa có worker rảnh. Một `StandardThreadExecutor` có thể có hàng đợi công việc theo cơ chế thread pool. Thuộc tính như `maxQueueSize` (khi được hỗ trợ) giúp giới hạn số tác vụ **được giữ chờ**.

Ví dụ:

```xml
<Executor name="boundedWorkers"
          namePrefix="bounded-"
          maxThreads="140"
          minSpareThreads="20"
          maxQueueSize="100" />
```

Lưu ý:

- Không phải mọi Executor implementation có cùng property/semantics; `StandardVirtualThreadExecutor` và custom Executor có mô hình concurrency khác.
- Khi queue đầy, hành vi từ chối, đóng kết nối hoặc phản hồi HTTP cần được đo/kiểm tra theo phiên bản/Connector — không mặc định Tomcat sẽ trả đúng `503`.
- Hàng đợi task “vô hạn” có thể giúp hệ thống **trông ổn trong vài giây** nhưng làm memory và thời gian chờ tăng đến mức thảm họa khi burst kéo dài.
- Một queue bounded nhỏ hơn giúp phát hiện overload sớm hơn, nhưng cần phối hợp timeout, proxy retry, rate limit và response policy của ứng dụng.

**Giới hạn hàng đợi cần dựa trên delay budget**, không phải đặt một con số lớn cho “an toàn”.

## 9. Đừng nhầm với hàng chờ lấy connection ở JDBC pool

Tầng database thường có một hàng chờ riêng:

```mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat worker
    participant J as JDBC pool
    participant DB as Database
    C->>T: HTTP request
    T->>J: dataSource.getConnection()
    Note over J: Pool max reached, worker waits
    J-->>T: Connection after delay
    T->>DB: Execute SQL
    DB-->>T: Result
    T-->>C: HTTP response
```

Khi JDBC pool đã cạn, worker vẫn có thể **bận** chỉ vì chờ `getConnection()`. Tomcat `currentThreadsBusy` cao, nhưng số request thực sự thực thi SQL có thể bị giới hạn bởi `maxTotal`/`maxActive`/`maximumPoolSize` của pool.

Ví dụ: 140 Tomcat workers, 12 JDBC connections, 50 request vào đồng thời cần DB. Phần lớn có thể xếp hàng **ở JDBC pool**; tăng worker lên 280 không tự giúp database xử lý 24 query đồng thời. Thậm chí lượng request chờ tăng, kéo dài thời gian response và tăng xác suất client retry.

Đặt **borrow timeout** phù hợp request deadline; kiểm tra database CPU/locks và connection usage trước khi nâng cả thread pool lẫn JDBC pool.

## 10. HTTP keep-alive: nhiều socket nhưng ít request đang chạy

HTTP/1.1 thường giữ TCP connection sau khi gửi response để tái sử dụng. Một browser/proxy có thể giữ nhiều keep-alive connections nhưng chỉ gửi request thỉnh thoảng.

Ví dụ:

```text
Open TCP connections tới Tomcat: 1.200
Concurrent requests active:       70
Busy worker threads:              65
```

Điều này không tự cho biết hệ thống quá tải. 1.200 idle/mostly-idle connections có thể được NIO Connector quản lý mà không cần 1.200 worker chờ.

Những timeout/tham số liên quan cần phân biệt:

| Tham số | Vai trò |
|---|---|
| `connectionTimeout` | Thời gian chờ kết nối/request ở những trạng thái được Connector hỗ trợ |
| `keepAliveTimeout` | Thời gian chờ request tiếp theo trên kết nối keep-alive theo Connector |
| `maxKeepAliveRequests` | Số request tối đa trên một connection keep-alive trước khi đóng theo chính sách |
| `maxConnections` | Giới hạn connection theo Connector |
| Proxy upstream keep-alive | Số/tuổi connection proxy giữ tới Tomcat theo cấu hình proxy |

Đặt keep-alive quá ngắn làm tăng TCP/TLS overhead và connection churn; quá dài có thể giữ nhiều idle connections, tăng socket/FD/memory pressure. Tối ưu dựa vào **tỷ lệ reuse, open connections, backend connection setup cost, timeout giữa proxy và Tomcat**, không chỉ dùng một số giây lấy từ môi trường khác.

## 11. HTTP/2 thay đổi quan hệ connection và request

Với HTTP/2, một TCP/TLS connection có thể mang **nhiều request streams đồng thời**. Một server có 500 HTTP/2 connections có thể xử lý số request in-flight rất khác 500 HTTP/1.1 connections.

Các yếu tố cần đo:

- Số physical connections.
- Số concurrent HTTP/2 streams.
- Stream/request concurrency limit theo endpoint.
- Request rate và thời gian xử lý từng stream.
- Shared Executor và CPU/JDBC saturation.
- Proxy có terminate H2 rồi chuyển thành HTTP/1.1 tới Tomcat hay không.

Khi public edge dùng HTTP/2 nhưng backend Tomcat dùng HTTP/1.1, `maxConnections` trên Tomcat phản ánh **số kết nối backend**, không phải số kết nối client H2. Không dùng client-side H2 connection count để suy ra chính xác server-side H1 connection budget.

Các tham số HTTP/2 như concurrent streams có thể tạo một lớp giới hạn bổ sung. Chúng cần được kiểm tra theo version và protocol thực tế, không giả định NIO Connector với H1 và H2 có cùng mối quan hệ giữa request/thread/connection.

## 12. WebSocket và Servlet async giữ connection lâu

WebSocket thường giữ một kết nối trong thời gian dài. Với ứng dụng realtime, một node có thể có hàng nghìn WebSocket connections nhưng chỉ thực thi vài chục message handlers tại một thời điểm.

Servlet async cũng có thể có request chưa kết thúc trong khi worker được giải phóng giữa các lần xử lý. Vì vậy:

- Open connections không bằng busy workers.
- Busy workers không bằng số request/stream/session chưa hoàn tất.
- WebSocket connection limit phải xét file descriptors, buffers, TLS và heartbeat.
- Message rate/buffer/backpressure của WebSocket phải có quota riêng.
- Async request timeout và task executor riêng của ứng dụng cũng cần được giới hạn.

Nếu trộn WebSocket với HTTP API trên cùng Connector/node, một lượng kết nối dài hạn có thể ảnh hưởng connection headroom hoặc memory budget tùy implementation. Đo số WebSocket sessions và loại connection bằng metric riêng; đừng mở `maxConnections` quá lớn chỉ vì thấy nhiều idle sockets mà bỏ qua heap/direct memory.

## 13. CPU core, quota và context switching

Số thread tối ưu phải phù hợp workload:

**CPU-bound:** nhiều worker vượt số CPU cores hiệu dụng không tạo thêm CPU. Context switching, garbage collection và contention có thể khiến throughput giảm.

**I/O-bound:** nhiều worker có thể hiệu quả nếu nhiều thời gian nằm ở network/DB wait, nhưng chỉ khi dependency chịu được độ đồng thời và memory đủ.

Trong container/Kubernetes, `availableProcessors()` và thực tế CPU limit/quota có thể ảnh hưởng kết quả. Cần đo:

- CPU utilization và throttling theo cgroup/container.
- GC CPU, runnable threads và context switches.
- Request CPU time so với wall-clock time.
- JDBC/downstream wait time.
- Hiệu năng khi tăng concurrency từng bước.

**Ví dụ:** một pod được cấp 2 vCPU nhưng cấu hình 500 worker không có nghĩa nó có thêm năng lực CPU. Nếu mỗi request dùng 20 ms CPU, công suất CPU lý thuyết trước overhead là khoảng 100 request/s trên 2 CPU, bất kể thread count. Nếu request chủ yếu chờ DB thì công thức CPU khác; cần đo cả DB.

## 14. Bộ nhớ và file descriptors là giới hạn quan trọng

Mỗi kết nối và task có chi phí:

- OS file descriptor và kernel socket buffers.
- JVM heap objects đại diện connection/request/session.
- Direct/native buffers của NIO/TLS.
- Thread stacks nếu có nhiều platform threads.
- Queued tasks giữ tham chiếu request, header, body, security context, trace context.
- Servlet async/WebSocket state và outbound queues.
- Classloader/resource của các WAR/Context đang chạy.

Một hàng đợi 10.000 task với 40 KiB retained memory trung bình cho mỗi task có thể giữ khoảng **390 MiB** trước khi tính memory khác. Đây chỉ là ví dụ mô hình; chi phí thực phải đo bằng heap profiler/JFR/load test.

Đặt queue tối đa quá lớn có thể gây memory pressure, long GC pauses và thậm chí `OutOfMemoryError`. Tính **memory budget per connection + per queued task + active request state**, cộng native memory và headroom cho GC.

## 15. Dung lượng thực không phải một con số RPS duy nhất

**Capacity** phụ thuộc điều kiện tải và tiêu chí thành công:

| Đặc tính tải | Vì sao ảnh hưởng |
|---|---|
| GET cache hit vs POST ghi DB | CPU/DB và transaction cost khác nhau |
| JSON 1 KiB vs upload 20 MiB | I/O, bộ nhớ, timeout khác nhau |
| HTTP keep-alive vs kết nối mới | TCP/TLS overhead và open sockets khác |
| H1 vs H2 vs WebSocket | Multiplexing và connection lifetime khác |
| 50% traffic tại endpoint chậm | Tail latency/worker residency tăng |
| DB khỏe vs DB lock | Thời gian giữ worker/connection khác |
| Warm JVM vs mới khởi động | JIT, class loading, connection pool warm-up |
| Một pod vs 20 pod sau LB | Shared DB capacity và connection storm |

Vì thế công bố capacity cần có điều kiện: **ví dụ “600 request/s cho traffic mix X, p95 dưới 250 ms, error dưới 0,5% trong 30 phút, DB/CPU đủ headroom”**. Chỉ đo RPS cực đại trong 10 giây không chứng minh production capacity.

## 16. Little's Law: ước lượng concurrency ban đầu

Với hệ thống ở trạng thái tương đối ổn định, quan hệ cơ bản:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số công việc trung bình **đang ở trong hệ thống**.
- \(\lambda\): throughput hoàn tất (đơn vị request/giây).
- \(W\): thời gian trung bình một request ở trong phạm vi hệ thống đã chọn (giây).

Ví dụ 600 request/s với thời gian xử lý trung bình 150 ms:

\[
L \approx 600 \times 0{,}150 = 90
\]

Tức trung bình khoảng **90 request** đồng thời trong phạm vi đo. **Không tự suy ra `maxThreads=90`:** nếu `W` là end-to-end latency gồm proxy queue/async, không phải toàn bộ thời gian worker bị giữ, thì số busy workers khác.

Cách ước lượng worker concurrency tốt hơn là đo **worker occupancy time** (khoảng thời gian thực sự chiếm worker theo implementation) và throughput. Với workload sync/blocking, thời gian request gắn với worker tương đối gần wall time; với async/H2/WebSocket thì không.

## 17. Dùng trung bình để mở đầu, dùng p95/p99 để ra quyết định

Little's Law giúp kiểm tra tính hợp lý ở mức trung bình, nhưng một pool có thể gặp burst/tail latency dù average còn đẹp.

Ví dụ:

```text
Trung bình: 600 req/s × 0.150 s = 90 in-flight
Trong burst: 900 req/s, thời gian phục vụ có thể tăng 0.300 s
=> 270 in-flight theo phép ước lượng trong trạng thái tương ứng.
```

Không coi phép nhân này là kết quả mô phỏng queueing hoàn chỉnh: khi quá tải, throughput hoàn tất có thể **khác offered load** và thời gian chờ tăng phi tuyến. Cần load test để biết **knee point** — nơi tăng concurrency gần như không tăng throughput mà p95/p99, lỗi và queue tiếp tục tăng.

Một số quan sát quan trọng:

- Arrival rate khác completed throughput nếu có queue/drop/retry.
- Median ổn có thể che p99 rất tệ.
- Burst kéo dài có thể gây thread/DB pool exhaustion.
- Retry từ client/proxy có thể làm offered load tăng thêm sau timeout.
- Slow downstream có thể tăng worker occupancy dù incoming RPS không đổi.

## 18. Một ví dụ sizing có đo đạc

Giả sử một Tomcat node staging có traffic mix được đo:

| Thông số đo | Giá trị minh họa |
|---|---:|
| Peak offered load mục tiêu | 600 requests/s |
| Mean time từ worker nhận task tới hoàn thành | 120 ms |
| Observed p95 request latency | 280 ms |
| CPU container ở peak | 65% |
| Concurrent DB operations | 8–12 |
| JDBC pool max per node | 16 |
| Backend open TCP connections (bao gồm idle) | 1.100 |
| Memory/FD headroom | Đủ cho việc tăng vừa phải, cần kiểm chứng |

Ước lượng busy worker trung bình:

\[
600 \times 0{,}120 \approx 72
\]

Có thể **bắt đầu thử** một cấu hình như:

```text
Connector maxConnections = 2000
Connector acceptCount    = 100
Executor maxThreads      = 140
Executor maxQueueSize    = 100
JDBC pool maximum        = 16
```

**Các con số chỉ là giả thuyết cho load test**, không phải “công thức Tomcat production”. Nếu DB chỉ xử lý bền vững 12 concurrent operations, tăng worker lên 280 có thể không tăng throughput. Nếu 1.100 open sockets chỉ là snapshot ngắn mà peak thực 4.000, `maxConnections=2000` có thể gây giới hạn không cần thiết. Nếu mỗi request giữ worker lâu hơn trong lỗi downstream, queue 100 có thể không đủ hoặc vẫn quá lớn theo SLA.

Sau đó thay **một nhóm giới hạn tại một thời điểm**, đo lại throughput/p99/errors/queue/CPU/DB để chọn cấu hình thật.

## 19. Chọn độ sâu queue theo ngân sách chờ đợi

Một queue chỉ hữu ích để hấp thụ **burst ngắn**. Nếu backend không thể phục vụ nhanh hơn incoming load trong thời gian dài, queue sẽ tiếp tục tăng đến giới hạn rồi timeout/drop.

Một cách ước lượng sơ bộ cho **hàng đợi tác vụ** trong tình huống ổn định:

```text
Queue wait budget = 150 ms
Observed completed throughput khi phục vụ bình thường = 600 tasks/s

Nominal queued tasks ≈ 600 × 0.150 = 90
```

Đây là cách diễn giải Little's Law cho hàng chờ **nếu throughput và thời gian chờ có ý nghĩa tương ứng trong trạng thái ổn định**. Nó **không phải công thức chọn `acceptCount`** vì TCP backlog lưu connections, không phải Servlet tasks, và không mô hình hóa burst/fairness/scheduling của Executor.

Bước tiếp theo là load test burst với hàng đợi quanh mức thử nghiệm, đo **queue wait p95/p99**, rejected tasks, request timeout và heap. Cần điều chỉnh theo SLO: nếu request deadline 500 ms nhưng DB đã tiêu 400 ms, cho task chờ ở Executor 150 ms sẽ không thể đáp ứng deadline.

## 20. Vì sao hàng đợi quá sâu có thể làm lỗi nặng hơn?

Giả sử Tomcat xử lý bền vững 500 requests/s nhưng load vào là 800 requests/s trong 20 giây.

```text
Arrival rate  = 800 rps
Service rate  = 500 rps
Excess load   = 300 rps

Nếu không giảm tải:
Backlog tăng khoảng 300 × 20 = 6000 công việc trong 20 giây.
```

Nếu hàng đợi đủ sâu để giữ 6.000 request, người dùng có thể vẫn bị timeout, nhưng hệ thống phải giữ hàng nghìn object/connection và tiếp tục xử lý request **đã không còn client chờ**. Đó là **queueing collapse**.

Một queue bounded cùng overload policy rõ ràng có thể tốt hơn:

- Từ chối sớm tại edge khi đã vượt ngân sách concurrency.
- Gửi trạng thái HTTP phù hợp, ví dụ `503 Service Unavailable` hoặc `429 Too Many Requests` **từ tầng có khả năng quyết định**.
- Dùng `Retry-After` khi có thể cung cấp khoảng retry hợp lý.
- Client retry với exponential backoff, jitter và giới hạn số lần.
- Không retry những thao tác ghi không idempotent nếu thiếu idempotency key.
- Áp deadline end-to-end, hủy bỏ tác vụ không còn hữu ích nếu có cơ chế an toàn.

Tomcat hoặc kernel có thể **không** tạo ra HTTP 503 trong mọi trạng thái queue đầy; có trường hợp kết nối bị từ chối/reset/timeout trước khi tạo được response. Vì vậy cần chính sách overload ở proxy/gateway và ứng dụng, không chỉ kỳ vọng `acceptCount` làm rate limiter.

## 21. Chọn `acceptCount` theo hành vi kết nối, không theo RPS

TCP listen backlog quan trọng khi các kết nối mới đến nhanh hơn tốc độ accept, đặc biệt trong burst connection creation hoặc khi Connector đạt ngưỡng connection.

Điều nên đo:

1. New TCP connections/s tới backend.
2. Connection setup latency ở proxy.
3. TCP connect timeout/refused/reset counters.
4. OS listen queue occupancy và listen overflows/drops nếu hệ điều hành cung cấp.
5. Số Connector connections và tỷ lệ keep-alive reuse.
6. Proxy upstream pool reuse, retry, health-check và connection churn.
7. Backlog thực tế chịu giới hạn kernel (ví dụ `somaxconn` trên Linux).
8. Hiệu năng Tomcat khi nhiều connection idle nhưng worker không nghẽn.

Không được lấy “peak 2.000 RPS” rồi đặt `acceptCount=2000` chỉ vì các số trông tương ứng. Một HTTP/1.1 keep-alive connection có thể phục vụ nhiều request; một burst 1.000 kết nối mới có thể chứa ít request.

Nếu connect timeout tăng trong khi worker pool còn rảnh, có thể là OS/network/acceptor constraint thay vì thiếu `maxThreads`.

## 22. Proxy/LB cũng có queue và retry riêng

Trong triển khai phổ biến:

```mermaid
flowchart LR
    U[Users] --> L[Load Balancer / Nginx]
    L -->|Backend connection pool| T1[Tomcat node 1]
    L --> T2[Tomcat node 2]
    T1 --> DB[(Shared DB)]
    T2 --> DB
```

Cấu hình proxy ảnh hưởng trực tiếp số connection mà Tomcat quan sát:

- Proxy có thể giữ nhiều upstream keep-alive sockets dù client đóng kết nối.
- Load balancer có thể chọn node mới cho mỗi request hoặc dựa trên cookie/stickiness.
- Retry một request tới node khác có thể làm **tăng tải** trong sự cố.
- Timeout của proxy có thể hết trước deadline bên trong Tomcat; task tiếp tục chạy nhưng client đã bỏ.
- Một số proxy/gateway cho phép giới hạn concurrent upstream requests hoặc request rate; đây là nơi tốt để giảm tải sớm.
- HTTP/2 client-facing có thể chuyển thành HTTP/1.1 backend, thay đổi connection/request ratio.

Không chỉ tăng `maxConnections` của Tomcat nếu thực tế proxy mở quá nhiều idle backend connections do cấu hình keep-alive. Cũng không đẩy mọi request sang node mới đang warm-up khi DB chung đã quá tải.

## 23. Cấu hình Connector HTTP/1.1 minh họa

Ví dụ Tomcat HTTP NIO Connector cho ứng dụng sau một reverse proxy đáng tin:

```xml
<Connector address="127.0.0.1"
           port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           maxConnections="2000"
           acceptCount="100"
           maxThreads="140"
           minSpareThreads="20"
           connectionTimeout="10000"
           keepAliveTimeout="15000"
           maxKeepAliveRequests="100" />
```

**Đây là mẫu thử trên staging**, không phải khuyến nghị cố định. `address=127.0.0.1` chỉ hợp lệ khi proxy và Tomcat ở **cùng máy/network namespace**. Nếu khác host, bind vào interface private được phép và chặn truy cập bằng firewall/NetworkPolicy.

Những gì mẫu trên **không** đảm bảo:

- Không đảm bảo 140 requests/s hay 140 concurrent HTTP requests.
- Không bảo đảm backlog kernel chính xác 100.
- Không giới hạn số queue tasks của custom/shared Executor.
- Không giới hạn JDBC connection pool hoặc database.
- Không bảo đảm mỗi request hoàn tất trước `connectionTimeout`.
- Không xử lý chính sách overload ở proxy/client.

Nếu Connector sử dụng `executor="..."`, đặt `maxThreads` ở Connector có thể không điều khiển actual Executor capacity; nên cấu hình tại Executor tương ứng.

## 24. Cấu hình shared Executor và kiểm chứng runtime

Ví dụ một `StandardThreadExecutor` với hàng đợi hữu hạn:

```xml
<Service name="Catalina">
    <Executor name="workerPool"
              namePrefix="catalina-worker-"
              maxThreads="140"
              minSpareThreads="20"
              maxQueueSize="100" />

    <Connector address="127.0.0.1"
               port="8080"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               executor="workerPool"
               maxConnections="2000"
               acceptCount="100"
               connectionTimeout="10000"
               keepAliveTimeout="15000" />

    <!-- Engine/Host và các thành phần Service khác phải có ở config thật. -->
</Service>
```

Cần thực hiện:

1. Xác định bản Tomcat và implementation Executor thực sự được tạo.
2. Kiểm tra tên `executor` trên Connector trỏ đúng `Executor.name`.
3. Xác nhận `maxQueueSize` được hỗ trợ và được áp như dự kiến.
4. Đọc MBean ThreadPool và Executor; nhận ra MBean nào phản ánh busy/queue đúng.
5. Chạy bài test sát ngưỡng để biết hành vi khi hàng chờ đầy.
6. Kiểm tra HTTP status/connect errors, không giả định queue full luôn là 503.
7. Xác minh các Connector dùng chung Executor có thể tranh tài nguyên và ảnh hưởng nhau.

Việc tạo queue bounded không tự thêm fairness theo route/tenant; một endpoint slow có thể chiếm worker và hàng đợi của endpoint khác. Cần thêm isolation hoặc bulkhead khi SLA yêu cầu.

## 25. Timeout policy phải đồng bộ giữa các tầng

Một request có thể hết hạn tại nhiều nơi:

| Timeout | Phạm vi | Câu hỏi |
|---|---|---|
| Client deadline | Người dùng/API consumer | Client còn chờ phản hồi bao lâu? |
| LB/proxy connect timeout | Kết nối tới Tomcat backend | Mất bao lâu để mở socket? |
| Proxy read timeout | Chờ phản hồi từ upstream | Request bị coi quá chậm lúc nào? |
| Tomcat connection/keep-alive timeout | Các trạng thái connection Connector | Socket bị đóng khi nào? |
| Executor queue wait | Chờ worker rảnh | Task có hết ý nghĩa trước khi chạy? |
| JDBC borrow timeout | Chờ lấy DB connection | Thời gian chờ DB lease tối đa? |
| SQL/socket/transaction timeout | Làm việc với database | Query hoặc transaction chạy quá lâu? |
| Servlet async timeout | Vòng đời async request | Async operation được hoàn tất/hủy ra sao? |

Đặt mỗi tầng timeout tùy tiện có thể tạo trạng thái: client đã timeout ở giây thứ 2, Tomcat chờ DB connection tới giây thứ 15, rồi SQL chạy tiếp. Điều này lãng phí worker/connection và làm overload kéo dài.

Thiết kế theo **end-to-end deadline**, phân bổ ngân sách giữa queue, DB, downstream và response. Khi client ngắt kết nối, chỉ hủy công việc nếu việc hủy an toàn đối với transaction/side effects; không giả định client disconnect luôn tự hủy SQL đang chạy.

## 26. Đo khả năng database trước khi tăng Tomcat threads

Đặc biệt với ứng dụng dùng JDBC, cần đo:

- Pool maximum, active, idle, waiting/pending.
- Connection acquisition p50/p95/p99.
- Transaction duration.
- SQL execution p95/p99 và lock waits.
- DB CPU, I/O throughput, memory, max connections.
- Tỷ lệ timeout/errors của database.
- Số Tomcat nodes và WAR versions tạo pool đồng thời.

Ví dụ hệ thống có 3 Tomcat nodes, mỗi node JDBC pool tối đa 16; số physical DB connections riêng nhóm đó có thể lên tới 48, chưa tính batch jobs hoặc parallel WAR versions.

Nếu DB chỉ có khả năng phục vụ bền vững khoảng 300 transaction/s nhưng Tomcat/proxy nhận 900 request/s, nâng worker từ 150 lên 500 không tạo thêm database throughput. Cần caching, cải thiện query/index, giảm thời gian giữ connection, scaling DB hoặc **admission control**.

## 27. CPU quota, direct memory và GC khi tăng concurrent connections

Tăng `maxConnections` có thể tăng số socket, kernel buffers và các đối tượng Connection/Processor được giữ. Tăng `maxThreads` có thể tăng thread stack/native memory và context switching. Tăng queue có thể giữ nhiều request objects.

Các tín hiệu cần đối chiếu:

| Tài nguyên | Dấu hiệu quá tải |
|---|---|
| CPU | Utilization cao, cgroup throttling, run queue dài |
| Heap | Live-set tăng, GC overhead tăng, OOM |
| Native/direct memory | Direct buffer/native allocation pressure, OOM ngoài heap |
| Threads | Thread count tăng, stack memory và context switching cao |
| File descriptors | Too many open files, accept/socket errors |
| Network | Packet drops, retransmits, saturation |
| Database | Connection wait, lock wait, query latency tăng |
| Proxy | Upstream connect/read timeout, 502/503/504 |

Không chỉ tăng heap để “sửa” hàng đợi lớn. Nếu queue giữ request đã hết deadline, tăng bộ nhớ chỉ cho phép tích tụ thêm công việc vô ích.

## 28. JMX, proxy và hệ điều hành: đo đúng từng lớp

Những MBeans thường dùng:

- `Catalina:type=ThreadPool,*`: `currentThreadsBusy`, `currentThreadCount`, `maxThreads` tùy Connector.
- `Catalina:type=Executor,*`: tình trạng shared Executor nếu có và các attribute mà implementation cung cấp.
- `Catalina:type=GlobalRequestProcessor,*`: `requestCount`, `errorCount`, `processingTime`, `bytesReceived`, `bytesSent`.
- `java.lang:type=Threading`: JVM thread count.
- `java.lang:type=Memory`, `GarbageCollector,name=*`: heap/GC.
- JDBC DataSource MBeans theo implementation.

Bổ sung:

- Proxy: requests/s, upstream connect time, upstream response time, 5xx, retries, active backend sockets.
- OS: process open FDs, TCP listen backlog, connection states, CPU throttling.
- Application: p95/p99 latency theo route, in-flight requests, concurrency limits, rejected/deadline-exceeded requests.
- DB: active connections, locks, SQL latency, pool wait.

`GlobalRequestProcessor.requestCount` là counter tích lũy; dùng delta/rate thay vì coi là requests/s trực tiếp. `processingTime` thường chỉ hỗ trợ average theo tăng trưởng, không phải p95/p99; cần histogram/timer tại ứng dụng/proxy.

## 29. Thiết kế load test: tăng tải có kiểm soát

Trước khi chỉnh cấu hình cần có baseline trên **staging gần giống production** với dữ liệu giả và giới hạn rõ:

1. **Warm-up:** JVM JIT, class loading, connection pool, cache và DB được làm ấm.
2. **Ramp:** tăng offered load từ thấp lên gần mức mục tiêu theo nhiều bậc.
3. **Steady state:** giữ mỗi bậc đủ lâu để quan sát GC, queue và DB latency.
4. **Burst:** thử một đỉnh ngắn hơn nhu cầu dự báo, theo policy đã được phê duyệt.
5. **Soak:** giữ mức tải bền vững để phát hiện leak, socket churn và queue growth.
6. **Failure scenario:** cho DB chậm có kiểm soát hoặc một downstream lỗi trong lab.
7. **Recovery:** giảm tải, xác minh queue/xử lý hồi phục, không còn task cũ chiếm tài nguyên.
8. **Repeatability:** lưu tool version, traffic mix, dataset, node count và cấu hình.

Cần định nghĩa ngưỡng dừng: ví dụ error rate vượt mức cho phép, p99 quá deadline, GC pause quá cao, CPU/DB đạt giới hạn hoặc queue tiếp tục tăng. **Không stress test production khi chưa được cấp quyền và lập kế hoạch**, vì những bài test này có thể làm gián đoạn người dùng thật.

## 30. Ví dụ một kịch bản tải có kiểm soát

Giả sử dùng k6 trong lab (cần cài công cụ riêng, đây không phải lệnh sẽ tự chạy trong tài liệu):

```javascript
import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  stages: [
    { duration: "1m", target: 20 },
    { duration: "3m", target: 50 },
    { duration: "1m", target: 0 }
  ],
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<500"]
  }
};

export default function () {
  const response = http.get("https://staging.example.internal/health");
  check(response, { "health status 200": (r) => r.status === 200 });
  sleep(1);
}
```

Đây là **test health endpoint nhẹ** chỉ để minh họa ramp và ngưỡng; số virtual users không chuyển trực tiếp thành RPS nếu thời gian chờ thay đổi. Test capacity thực cần traffic mix mô phỏng API đọc/ghi, cache misses, JDBC, payload sizes, think time và authentication state theo cách an toàn.

Không lấy kết quả benchmark `/health` để khẳng định capacity của endpoint xử lý đơn hàng hoặc báo cáo tài chính.

## 31. Closed-loop và open-loop load test khác nhau

Trong closed-loop test, virtual user thường chờ response rồi mới gửi request tiếp theo. Khi server chậm, công cụ có thể **tự giảm offered request rate**, khiến hệ thống quá tải có vẻ “ổn” hơn mong đợi.

Trong open-loop/arrival-rate test, số request đến theo mục tiêu độc lập hơn với thời gian phản hồi, nên có thể phát hiện hiện tượng queue tăng và tail latency/timeout khi arrival rate vượt service capacity.

Cần đo đồng thời:

- **Offered requests/s** từ load generator.
- **Completed requests/s** được hệ thống xử lý.
- Error/rejected/timeout rates.
- Latency p50/p95/p99 end-to-end.
- Number of in-flight requests và queue size.
- CPU/GC/DB contention và proxy retries.

Nếu offered 800 rps nhưng completed chỉ 500 rps, phần còn lại đang queue, bị drop hoặc timeout. Không thể gọi 800 rps là **sustainable throughput** của Tomcat.

## 32. Tìm knee point của hệ thống

```mermaid
flowchart TD
    A[Tăng tải theo các bậc] --> B[Đo completed throughput và p95/p99]
    B --> C{Throughput còn tăng, SLO đạt?}
    C -->|Có| D[Tiếp tục tới bậc tải kế tiếp]
    C -->|Không| E[Đã gần capacity/knee point]
    E --> F[Phân tích CPU, DB, Executor queue, accept backlog]
    F --> G[Chọn giới hạn, test lại, giữ headroom]
```

Dấu hiệu đã qua knee point:

- RPS hoàn tất gần như không tăng dù arrival rate tăng.
- p95/p99 tăng nhanh, queue wait kéo dài.
- Worker busy/max chạm cao hoặc JDBC waiters tăng.
- Proxy bắt đầu có upstream timeout/502/503/504.
- CPU throttling, GC overhead hoặc DB lock contention tăng.
- Client retry làm tải đến **cao hơn lượng thao tác nghiệp vụ ban đầu**.

Nên vận hành dưới knee point với headroom cho burst, failover và deploy. Cần xác định mức headroom theo SLO và sự biến động tải, không có một tỷ lệ 20% hay 30% đúng cho mọi hệ thống.

## 33. Overload: từ chối sớm thay vì xếp hàng vô hạn

Một hệ thống khỏe không nhất thiết xử lý **mọi request ngay khi được gửi**. Khi chạm giới hạn, phản hồi sớm có thể giữ phần lớn người dùng được phục vụ với latency ổn định hơn.

Các biện pháp:

1. Rate limiting theo principal/API key/IP đáng tin ở edge; tránh khóa nhầm nhiều user sau NAT.
2. Bounded in-flight requests tại gateway/ứng dụng.
3. Bounded Executor queue theo khả năng implementation.
4. Bulkhead tách endpoint chậm, background job và request quan trọng.
5. Deadline/cancellation được truyền tới downstream khi hỗ trợ an toàn.
6. Trả `429` hoặc `503` ở tầng có khả năng kiểm soát overload, với response nhỏ và quy tắc retry rõ.
7. Exponential backoff + jitter ở client; không retry vô hạn.
8. Cache, degrade gracefully hoặc xử lý bất đồng bộ qua durable queue với nghiệp vụ phù hợp.

Không coi `acceptCount` là một “HTTP request rate limiter”: khi TCP backlog đầy, client có thể gặp connect timeout/reset thay vì HTTP status đã được ứng dụng phát ra.

## 34. Retry storms và tác động của timeout

Nếu dịch vụ có capacity 500 request/s nhưng nhận 650 request/s, một số request có thể timeout. Nếu mỗi client retry ngay 3 lần, load mới có thể cao hơn nhiều so với 650 request/s. Hàng đợi lớn khiến timeout xảy ra **muộn**, khi request đã giữ tài nguyên ở nhiều tầng, rồi retry thêm một bản công việc mới.

Chống retry storm:

- Giới hạn tổng số attempts trên toàn đường đi.
- Retry chỉ khi endpoint phù hợp và có idempotency key với thao tác ghi.
- Đặt backoff ngẫu nhiên, có retry budget.
- Xem `Retry-After` nếu server cung cấp thông tin đáng tin.
- Dùng circuit breaker khi downstream lỗi lặp lại.
- Không để nhiều proxy/service tự retry cùng một request ở mọi tầng.
- Đo **original requests và retry attempts** riêng.

Một batch job có thể giảm concurrency hiệu quả hơn tăng `maxThreads` của Tomcat. Khi DB chậm, giới hạn số giao dịch đang chạy là cơ chế bảo vệ.

## 35. Load balancing, rolling update và tổng dung lượng cluster

Giả sử cluster có 4 node, mỗi node xử lý bền vững 450 requests/s cho traffic mix đo được:

```text
Nominal cluster capacity ≈ 4 × 450 = 1800 requests/s.
```

Nhưng đây **không phải con số được đảm bảo**, vì:

- Mọi node có thể dùng chung một DB chỉ chịu được 1.000 transactions/s.
- Một node có thể bị rút khỏi load balancer khi deploy.
- Sticky sessions có thể khiến tải phân bố không đều.
- JVM warm-up sau restart làm capacity node mới thấp trong ngắn hạn.
- H2/WebSocket long-lived connections không tự chuyển sang node khác.
- Sidecar/proxy/network cũng có giới hạn.

Nếu muốn an toàn khi **mất một node**, hãy đo khả năng xử lý của 3 node còn lại cùng DB. Không định cỡ `maxConnections` và `maxThreads` của từng node theo tổng peak cluster mà không kiểm tra mức tải khi failover/scale-in.

Rolling deployment có thể tạm tăng số pool connections tới DB vì hai WAR versions chạy cùng lúc; capacity DB phải tính cả giai đoạn này.

## 36. Autoscaling không thay thế admission control

Autoscaling thêm Tomcat pods/nodes giúp tăng năng lực khi bottleneck **có thể scale ngang**. Nhưng:

1. Scale-out có thời gian trễ: container start, JIT warm-up, readiness, connection pool warm-up.
2. Nếu DB là bottleneck, tăng pods có thể tăng tổng JDBC connections và làm DB sập nhanh hơn.
3. K8s CPU throttling hoặc HPA lấy CPU trung bình có thể không nhìn thấy JDBC wait saturation.
4. WebSocket/long-lived requests gây lệch phân phối kết nối.
5. Proxy connection reuse có thể tiếp tục gửi traffic tới node đã rút.
6. Scale-in cần drain và xử lý in-flight/async requests có kiểm soát.

Hãy kết hợp **queue bounded + concurrency limits + safe autoscaling + load shedding** thay vì coi autoscale sẽ luôn kịp phản ứng với burst.

## 37. Triệu chứng phổ biến và cách phân biệt nút nghẽn

| Triệu chứng | Giả thuyết cần kiểm tra | Dữ liệu cần xem |
|---|---|---|
| New connections timeout/refused | Connector nhận chậm, backlog/kernel/network | Listen queue, accept drops, maxConnections, proxy connect time |
| Open connections gần max nhưng busy thấp | Nhiều keep-alive/WS/async connections | Idle ratio, H1/H2/WS mix, FD/memory |
| Busy workers gần max, CPU rất cao | CPU-bound hoặc GC contention | CPU throttling, JVM/thread profiling |
| Busy workers gần max, CPU thấp | DB/downstream wait hoặc blocking I/O | Thread dump, JDBC wait, external API latency |
| Executor queue tăng | Producer > worker service rate | Queue size, task wait, completed throughput |
| DB pool active=max và waiters tăng | SQL chậm/lock/leak | DB locks, borrow latency, transaction duration |
| p99 tăng nhưng throughput không tăng | Đã vượt knee point | Arrival vs completions, queue, CPU/DB |
| Proxy 502/504 nhưng Tomcat log ít lỗi | Lỗi trước request processing hoặc upstream timeout | Proxy logs, connection/accept state |
| Memory tăng theo burst | Queued tasks/connection buffers/body retention | Heap/native profile, queue length |
| GC tăng sau tăng maxThreads | Nhiều live objects/queued tasks hoặc allocation | Heap after GC, allocation rate, queues |
| LB retries tăng khi node lỗi | Retry amplification, thiếu admission control | Retry counters, per-node offered/completed |
| Một node quá tải, node khác rảnh | Sticky sessions/WS/connection reuse | Per-node load, session/connection distribution |

**Không suy nguyên nhân chỉ từ một metric.** Phải đối chiếu thời điểm, traffic mix và các tầng cùng tham gia xử lý request.

## 38. Quy trình tuning từng bước

1. **Inventory:** ghi Tomcat/JDK/version, Connector, Executor, proxy protocol, DB pool và số node.
2. **Baseline:** đo traffic mix, request/connection rate, open sockets, busy workers, p95/p99, errors, CPU/GC, DB.
3. **Chọn SLO/deadline:** ví dụ p95 dưới 250 ms và p99 dưới 800 ms cho endpoint phù hợp; xác định error budget.
4. **Xác định capacity thật:** load test theo nhiều bậc và tìm knee point; đo cả steady state/burst.
5. **Tính sơ bộ concurrency:** dùng throughput × worker occupancy time, không nhầm với open connections.
6. **Chọn worker limit:** theo CPU, blocking ratio, DB capacity và hiệu ứng context switching.
7. **Chọn queue budget:** theo acceptable queue delay và test bounded behavior; không chọn queue vô hạn.
8. **Chọn connection limit:** theo socket usage, keep-alive/H2/WS mix, FD và memory headroom.
9. **Chọn accept backlog:** theo new connection bursts, OS listen queue và proxy connect behavior.
10. **Điều chỉnh timeout:** đồng bộ client/proxy/Connector/JDBC/downstream deadlines.
11. **Canary:** thay một thông số/nhóm liên quan tại một node, giám sát latency/reject/GC.
12. **Rollout:** cập nhật IaC/config management, deploy theo node, so sánh cùng baseline.
13. **Rollback:** hoàn nguyên giới hạn và xác minh queue/connection/CPU hồi phục.
14. **Học lại từ production:** cập nhật capacity model khi traffic mix, Java version, DB hoặc protocol thay đổi.

Thay đổi `server.xml`/Executor/Connector thường yêu cầu restart tương ứng; một lệnh reload WAR **không mặc định** áp lại toàn bộ giới hạn cấp container.

## 39. Bài thực hành 1: định cỡ từ tải thấp đến knee point

Dùng Tomcat staging và database test riêng, giới hạn concurrency để không tác động dịch vụ thật.

1. Tạo một endpoint sync xử lý một ít CPU và một query DB được phép.
2. Triển khai Tomcat với Connector NIO; ghi `maxThreads`, `maxConnections`, `acceptCount` và JDBC pool max.
3. Thu request rate/latency, JMX ThreadPool/Executor, TCP connections và DB pool active/waiters.
4. Warm-up rồi tăng tải theo các bậc, mỗi bậc đủ thời gian quan sát.
5. Tại mỗi bậc ghi offered/completed RPS, p95/p99, error, CPU, heap/GC, busy threads, DB.
6. Tìm bậc khi completed throughput gần như đứng yên còn p99 tăng — đó là dấu hiệu knee point.
7. Giảm tải, xem hệ thống hồi phục và queue có xả hết không.
8. Chỉ khi DB/CPU còn headroom và busy workers là nút nghẽn thực, thử tăng `maxThreads` ở mức nhỏ.
9. Lặp lại, xem throughput có tăng **mà vẫn đạt SLO** không.
10. Ghi lại kết quả: cấu hình, môi trường, traffic mix, giá trị tối đa bền vững và điều kiện dừng.

Không kết luận từ một bậc chỉ kéo dài vài giây: JIT/GC, DB cache và connection pool warm-up có thể làm kết quả sai lệch.

## 40. Bài thực hành 2: phân biệt accept backlog và Executor queue

Dựng lab gồm proxy và Tomcat, không dùng public production.

1. Đặt `maxConnections` vừa phải theo khả năng máy lab và xác định load generator chỉ gửi vào staging.
2. Tạo workload nhiều **kết nối mới** để quan sát TCP connect latency, OS listen queue và proxy upstream connect errors.
3. Ghi `acceptCount` và giới hạn listen backlog của OS; kiểm tra hành vi khi giới hạn bị chạm.
4. Tạo workload khác giữ **một số ít TCP connections** nhưng nhiều request/tasks để quan sát Executor busy/queue.
5. Đặt `maxQueueSize` hữu hạn trên Executor hỗ trợ, kiểm chứng rejection/timeout behavior.
6. So sánh hai tình huống: connection establishment failure khác task queue wait.
7. Thử lại với HTTP keep-alive từ proxy, ghi sự thay đổi new connections/s và open connections.
8. Giảm tải, xác nhận các connection/task/queue không bị kẹt và Tomcat vẫn healthy.
9. Đối chiếu proxy 502/503/504 với Tomcat logs; biết lỗi phát sinh **trước hay sau** Connector nhận request.
10. Lưu kết quả thành regression test cho cấu hình và Tomcat version.

Phải có ngưỡng dừng và quyền kiểm thử rõ; không flood TCP hoặc saturation-test mạng dùng chung ngoài phạm vi được phê duyệt.

## 41. Bài thực hành 3: slow database và chính sách overload

1. Trên DB staging, tạo một transaction được phép giữ lock trong khoảng rất ngắn có kiểm soát.
2. Gửi request staging sử dụng SQL phụ thuộc lock đó ở tải thấp.
3. Đo Tomcat busy threads, JDBC active/waiters và p95/p99.
4. Xác minh CPU có thể **không cao** dù request latency tăng mạnh.
5. Bật borrow timeout hợp lý và bounded concurrency ở application/gateway.
6. Quan sát request bị từ chối/timeout sớm, thay vì giữ worker vô hạn.
7. Giảm thời gian giữ lock hoặc sửa query, kiểm tra throughput/latency hồi phục.
8. Thử retry có backoff/jitter với request idempotent trong lab, quan sát không tạo retry storm.
9. Trả database về trạng thái ổn định, rollback cấu hình test và cleanup.
10. Viết runbook giải thích vì sao tăng maxThreads không phải remediation mặc định.

Không làm chậm hay khóa database đang phục vụ người dùng thật để thực hiện bài lab.

## 42. Checklist production

- [ ] Biết phiên bản Tomcat/JDK, Connector NIO/NIO2, Executor và protocol H1/H2/WS.
- [ ] Hiểu rõ `maxConnections` giới hạn connection chứ không phải concurrent HTTP requests.
- [ ] Hiểu `acceptCount` liên quan TCP listen backlog, không phải Servlet Executor queue.
- [ ] Biết `maxThreads` đang có hiệu lực ở Connector hay shared Executor.
- [ ] Nếu dùng `maxQueueSize`, đã xác minh implementation hỗ trợ và hành vi queue full.
- [ ] Không mặc định mọi trạng thái overload đều trả HTTP 503; kiểm tra connect reset/timeout.
- [ ] Đã đo keep-alive reuse, idle connection và backend open sockets.
- [ ] Đã đo CPU quota/throttling, heap/native memory, direct buffers, threads và FDs.
- [ ] Có thống kê offered/completed RPS, p50/p95/p99 và error rate theo traffic mix.
- [ ] Dùng Little's Law đúng phạm vi; không quy đổi trực tiếp số connection thành worker.
- [ ] Worker/concurrency limit tương thích JDBC pool và sức xử lý DB/downstream.
- [ ] Queue size được chọn theo latency budget và có policy overload/rejection.
- [ ] Proxy/LB có rate/concurrency limit, timeout và retry budget phù hợp.
- [ ] Có bảo vệ chống retry storm, không retry vô hạn các thao tác ghi.
- [ ] Timeout client/proxy/Connector/JDBC/transaction được xem xét như một chuỗi.
- [ ] Metrics Tomcat JMX, Executor, OS listen queue, proxy và DB được đối chiếu.
- [ ] Capacity test gồm warm-up, ramp, steady, burst, soak và recovery.
- [ ] Đã tìm knee point theo SLO và giữ headroom cho failover/rolling deployment.
- [ ] Có canary rollout, runbook rollback và kiểm tra hiệu lực config sau restart.
- [ ] Cấu hình đồng nhất giữa các node qua IaC/config management.
- [ ] Không dùng một con số maxThreads/maxConnections copy từ môi trường khác mà không kiểm thử.

## 43. Câu hỏi tự kiểm tra

1. Vì sao `maxConnections=5000` không có nghĩa Tomcat xử lý đồng thời 5.000 HTTP requests?
2. `acceptCount` kiểm soát hàng đợi nào? Nó khác `Executor.maxQueueSize` ra sao?
3. Nếu Connector dùng shared Executor, `maxThreads` tại đâu có hiệu lực?
4. Vì sao HTTP keep-alive làm số socket đang mở lớn hơn số busy workers?
5. HTTP/2 multiplexing làm cách đọc `maxConnections` thay đổi thế nào?
6. WebSocket và Servlet async tác động ra sao đến connection lifetime và worker residency?
7. Vì sao nhiều worker hơn có thể làm SQL/DB lock contention tệ hơn?
8. Little's Law nói gì? Khi nào có thể dùng `throughput × worker occupancy time`?
9. Vì sao không nên dùng average latency làm tiêu chí capacity duy nhất?
10. Dùng `acceptCount=2000` có bảo đảm 2.000 HTTP requests đang chờ không? Vì sao?
11. Hàng đợi quá sâu có thể gây queueing collapse và client retry storm như thế nào?
12. Khi CPU thấp nhưng currentThreadsBusy/max cao, những nguyên nhân nào cần kiểm tra?
13. Những chỉ số nào giúp phân biệt TCP backlog saturation với Executor task queue saturation?
14. Một cluster 4 node với DB chung phải tính capacity/failover như thế nào?
15. Vì sao autoscaling Tomcat không giúp khi database là bottleneck?
16. Khi nào nên trả `429` hoặc `503`, và tại sao không được trông chờ Tomcat tự trả các mã này ở mọi overload?
17. Một load test chỉ đánh `/health` có đủ để chọn maxThreads cho API giao dịch không?
18. Offered throughput và completed throughput khác nhau thế nào trong một hệ thống đang queue?
19. Hãy thiết kế thử nghiệm tách riêng ảnh hưởng `maxThreads`, `maxConnections` và `maxQueueSize`.
20. Sau khi đổi `server.xml`, cần kiểm tra gì để chắc cấu hình đã có hiệu lực?

## 44. Kết luận

**Chọn giới hạn kết nối và hàng đợi theo dung lượng thực** là quá trình đo tải và điều chỉnh cả chuỗi xử lý, không phải việc nâng vài tham số Tomcat đến mức rất lớn. `maxConnections` kiểm soát kết nối, `acceptCount` liên quan **TCP listen backlog**, `maxThreads` hoặc **Executor** giới hạn worker, còn `maxQueueSize` (khi được hỗ trợ) giới hạn **tác vụ chờ**. Chúng khác với hàng chờ JDBC pool và hàng đợi tại proxy. HTTP keep-alive, HTTP/2, WebSocket và Servlet async khiến mối quan hệ connection–request–thread không còn một-một.

Phương pháp bền vững là dùng throughput và thời gian xử lý để ước lượng concurrency, tìm **knee point** qua tải thực tế, giữ headroom cho CPU/GC/database, giới hạn queue theo deadline, áp **admission control/backpressure** trước khi bộ nhớ và latency vượt SLO, rồi canary rollout với metrics đầy đủ. Một Tomcat hoạt động tốt không nhất thiết nhận được **mọi** kết nối trong mọi burst; nó phải phục vụ **khối lượng công việc được chấp nhận** với latency và độ tin cậy kiểm soát được, đồng thời phục hồi nhanh sau overload trong production.

