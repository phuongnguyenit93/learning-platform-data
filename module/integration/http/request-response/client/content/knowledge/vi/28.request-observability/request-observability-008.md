# Theo dõi connection pool, thread pool, event loop và hàng chờ

> **Chương:** Quan sát lời gọi  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry và quản lý kết nối. Thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.  
> **Phạm vi:** Thiết kế khả năng quan sát cho HTTP **client outbound** trong ứng dụng Java/Spring, tập trung vào **connection pool**, **thread pool**, **Reactor Netty/Netty event loop**, **queue chờ cấp connection hoặc chờ thực thi** và mối liên hệ với timeout, retry, HTTP/2, backpressure. Ví dụ hướng tới Java 17+, Spring Framework 6.1+, Apache HttpClient 5, OkHttp 4.x, Reactor Netty và Micrometer; tên meter, APIs và mặc định phải xác minh theo phiên bản/framework đang triển khai.

## 1. Vì sao HTTP request chậm không đồng nghĩa upstream chậm?

Một service Order API gọi Inventory API. Người dùng thấy HTTP client call mất 9 giây, dù Inventory API đo processing 100 ms. Một nguyên nhân có thể là:

```text
T0: request muốn gọi Inventory API
T0–T7.5s: chờ một connection/pool permit ở ứng dụng
T7.5–T7.6s: kết nối đã có, gửi request và nhận response
T7.6–T9s: decode, validate, ghi DB hoặc đợi executor downstream
```

Nếu chỉ có meter `http.client.duration=9s`, nhóm vận hành dễ kết luận “Inventory API chậm”. Nhưng thực tế phần lớn thời gian tiêu tốn **trước khi request đi ra mạng** và **sau khi response về**.

Một HTTP client đáng tin phải quan sát được ít nhất bốn lớp:

1. **Connection pool:** có bao nhiêu connection thực đang sử dụng, nhàn rỗi, tối đa và requests đang chờ cấp connection?
2. **Thread pool/executor:** có bao nhiêu worker threads đang bận, bao nhiêu tác vụ pending hoặc bị từ chối?
3. **Event loop:** các vòng lặp I/O có bị block/chiếm CPU hoặc backlog tasks tăng không?
4. **Hàng chờ (queue):** request/job đang chờ ở lớp nào, bao lâu, có timeout hay bị reject trước khi gửi HTTP?

Chúng liên hệ với nhau, nhưng **không thay thế nhau**. HTTP pool đầy không nhất thiết thread pool đầy; event loop lag có thể tăng dù upstream response vẫn nhanh; một queue đầy có thể chỉ ra admission policy quá lỏng, không phải network outage.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

- Vẽ timeline một outbound call từ logical operation, rate-limit admission, bulkhead, connection acquisition, DNS/TCP/TLS, write, response body, parsing đến downstream.
- Phân biệt **active/idle/leased/pending connections**, **in-flight requests**, **HTTP/2 streams**, **active/pending executor tasks**, **event-loop pending/lag** và **application queues**.
- Giải thích giới hạn đo lường của JDK HttpClient, Apache HC5, OkHttp, Spring RestClient và WebClient/Reactor Netty; không nhầm các transport có cùng metrics mặc định.
- Thiết kế metrics/trace/log với độ phân giải phù hợp và **low-cardinality labels**, không làm lộ URI query, credential hay tenant data.
- Biết dùng Little's Law, throughput, utilization, queue wait và percentiles để ước lượng capacity và xác định điểm nghẽn.
- Instrument connection pool/executor/gateway và phân biệt **local timeout/rejection** với upstream HTTP 429/503.
- Chẩn đoán response body không được đóng, blocking code chạy trên event loop, queue không giới hạn, retry storm và HTTP/2 multiplexing.
- Thiết kế dashboard/alert, SLO, load test và fault injection có thể lặp lại, đồng thời đề xuất mitigation an toàn.

## 2. Bản đồ resource trên đường đi của một request

```mermaid
flowchart LR
    A["Incoming call / scheduled job"] --> B["Application pending queue"]
    B --> C["Rate limiter / bulkhead"]
    C --> D["Client executor / event loop"]
    D --> E["Connection pool acquire"]
    E --> F["DNS + TCP + TLS + proxy"]
    F --> G["Write HTTP request"]
    G --> H["Origin processing"]
    H --> I["Receive headers + body"]
    I --> J["Decode / validate / downstream"]
    J --> K["Commit result / release resources"]
    E -. "pending acquire" .-> Q["Connection pending queue"]
    D -. "busy tasks" .-> R["Executor queue / event-loop backlog"]
```

**Một logical request** có thể tạo nhiều **HTTP attempts** khi retry, hoặc không tạo attempt nào nếu bị local rate limiter/bulkhead từ chối. Nó có thể đi qua proxy, service mesh, HTTP/2 connection multiplex, DNS cache và nhiều event loops. Do đó không được xem “HTTP latency” là một đại lượng đồng nhất.

### 2.1. Từ thời gian tổng tới các giai đoạn đo

```text
logical_operation_total
 ├─ application_queue_wait
 ├─ quota_or_bulkhead_admission_wait
 ├─ connection_pending_acquire
 ├─ dns_lookup
 ├─ tcp_connect + optional proxy tunnel + tls_handshake
 ├─ request_write
 ├─ wait_response_headers / time_to_first_byte
 ├─ response_body_transfer
 ├─ decode_and_validate
 └─ downstream persistence / business operation
```

Không phải transport nào cũng cung cấp từng timestamp, và các giai đoạn có thể chồng nhau (I/O multiplex, streaming, asynchronous callbacks). Những vùng trên là **mô hình phân tích**, không phải giả định mọi meter cộng lại chính xác bằng tổng latency.

### 2.2. Danh mục hàng chờ

| Queue | Vì sao phát sinh? | Dấu hiệu quan sát |
| --- | --- | --- |
| Application job queue | Nhiều business jobs hơn năng lực xử lý | Queue depth, age của job cũ nhất |
| Rate limiter queue | Không đủ quota/tokens | Permit wait, deferred/rejected |
| Bulkhead queue | Đã tới giới hạn outbound concurrency | In-flight max, waiting/rejected |
| HTTP connection pending-acquire | Không có connection/HTTP capacity sẵn | Leased/active max, pending, acquire duration |
| Executor task queue | Workers đang bận | Active threads, queued tasks, rejections |
| Event-loop task queue | I/O loop chưa xử lý kịp callbacks/tasks | Pending tasks, lag, blocked thread traces |
| OS accept/backlog/network | Network/kernel/proxy chưa phục vụ kịp | SYN retries, connect time, socket failures |
| Provider-side queue | Origin đang xếp hàng xử lý | TTFB cao, server-side traces/queue metrics |
| Downstream DB queue | Persistence sau HTTP nghẽn | Hikari pending, DB locks, ingest lag |

Một queue có thể tồn tại ngay cả khi không thấy `Thread.sleep` hay `BlockingQueue` trong business code: connection provider, event loop, driver và proxy đều có cơ chế xếp hàng riêng.

### 2.3. Thứ gì cần đo ở request, thứ gì cần đo ở resource?

| Cấp đo | Ví dụ | Tránh nhầm |
| --- | --- | --- |
| Logical operation | `order.sync.duration`, `order.sync.result` | 1 operation có thể có 3 HTTP attempts |
| HTTP attempt | `http.client.requests`, status, outcome | 1 request có thể reuse connection |
| Connection | active/idle/pending/total | 1 HTTP/2 connection phục vụ nhiều streams |
| Executor | active threads/queued tasks | Không bằng số HTTP requests |
| Event loop | pending tasks/lag/blocking | Không phải upstream processing time |
| Queue | depth/oldest age/wait duration | Depth=0 không chứng minh không từng bị chờ |
| Network | DNS/connect/TLS, bytes | Không gồm mọi business-layer delay |

## 3. Định nghĩa chính xác connection pool metrics

### 3.1. Active, idle, total và pending

Với một pool HTTP/1.1 truyền thống:

| Metric | Cách hiểu phổ biến |
| --- | --- |
| `max` / `maxConnections` | Trần connections được pool cấp theo cấu hình |
| `leased` / `active` | Connections đang được dùng bởi requests |
| `available` / `idle` | Connections có thể tái sử dụng trong pool |
| `total` | Tổng connections pool đang giữ (hoặc đang quản lý, tùy implementation) |
| `pending` | Requests đang đợi lấy connection/capacity từ pool |
| `acquire.duration` | Thời gian chờ cấp connection hoặc connection lease |
| `acquire.timeout` | Không có capacity trước thời hạn wait |
| `connect.duration` | Thời gian thiết lập kết nối mạng mới |
| `close/eviction` | Connection đóng do idle TTL, server close hoặc lỗi |

**Không mặc định** `active + idle = total` đúng mọi lúc cho mọi library: connections đang tạo, đang đóng, HTTP/2 multiplex và thống kê snapshot có thể gây khác biệt.

### 3.2. Chờ pool khác với chờ network connect

```text
connection acquire wait:  2.0s
TCP connect time:         0.020s
TLS handshake time:       0.040s
origin response time:     0.100s
```

Hãy đọc đúng timeout:

- **Connection request/pool acquire timeout:** quá lâu không lấy được connection/capacity từ pool.
- **Connect timeout:** quá lâu để kết nối tới remote endpoint.
- **TLS handshake timeout:** quá lâu cho TLS; thường được quản lý riêng hoặc theo transport.
- **Response/read timeout:** quá lâu khi chờ response headers hoặc đọc dữ liệu, ngữ nghĩa tùy library.
- **Overall deadline:** tổng thời gian logical call gồm admission, acquire, retries, body và xử lý.

Một “connection timeout” trong log không đủ để biết đó là **pool acquire** hay **TCP connect**; cần phân loại exception, phase và config tương ứng.

### 3.3. Kết nối mới không phải request mới

Một connection giữ sống (keep-alive) có thể phục vụ nhiều requests theo thời gian. Khi HTTP/1.1 connection đang bận, một số libraries không gửi request thứ hai trên cùng connection đồng thời; với HTTP/2, nhiều streams có thể chia sẻ cùng một connection.

Do đó:

```text
HTTP attempts per minute = 2000
TCP connections created  = 30
Current active sockets   = 8
```

Ba giá trị có thể đồng thời đúng. Không suy “8 active connections → chỉ có 8 requests đang xử lý”, nhất là với HTTP/2.

### 3.4. HTTP/2 multiplexing thay đổi cách hiểu pool

```text
HTTP/1.1:
  Connection 1 -> Request A
  Connection 2 -> Request B
  Connection 3 -> Request C

HTTP/2:
  Connection 1
      |- Stream A
      |- Stream B
      |- Stream C
      |- Stream D
```

Một HTTP/2 connection với 80 active streams có thể hiển thị chỉ **1 socket connection**. Bottleneck có thể là `SETTINGS_MAX_CONCURRENT_STREAMS`, stream-level flow control, bytes buffered hoặc event-loop CPU, chứ không phải số TCP sockets. Pool implementation có thể mở thêm connections hoặc chờ streams tùy client/server/settings; **không suy một policy thống nhất cho mọi HTTP/2 clients**.

### 3.5. HTTP/3 và proxy cũng làm số đếm khác đi

Nếu hạ tầng dùng HTTP/3/QUIC, khái niệm TCP socket count không còn phản ánh connection tương tự HTTP/1.1; protocol/version cụ thể quyết định metrics. Một forward proxy có thể reuse upstream connections riêng, nên application HTTP client pool đo kết nối **app→proxy**, không trực tiếp đo **proxy→origin**.

### 3.6. Ví dụ đọc snapshot pool

```text
maxConnections=32
activeConnections=32
idleConnections=0
pendingAcquires=160
pendingAcquireP95=1.8s
HTTP response P95 from origin (server side)=120ms
```

Đây là tín hiệu client-side pool saturation đáng điều tra. Nhưng nguyên nhân gốc có thể là:

- Quá nhiều requests song song.
- Response bodies không được consume/close, connections không được release.
- Upstream chậm khiến active connections không trở về pool.
- Streaming lâu giữ connection/stream.
- Pool cấu hình quá nhỏ so với workload, nhưng tăng size có thể quá tải upstream.

**Hành động đầu tiên:** xác định **vì sao** active không giảm, không tăng maxConnections mù.

## 4. Thread pool: năng lực xử lý CPU, blocking I/O và callback

### 4.1. Các số của executor

Một `ThreadPoolExecutor` có:

- `poolSize`: số threads đang tồn tại trong pool.
- `activeCount`: ước lượng threads đang thực thi tasks.
- `corePoolSize/maxPoolSize`: cài đặt capacity.
- `queue.size`: số tasks đang chờ trong executor.
- `completedTaskCount`: lượng tasks hoàn tất từ khi pool sống.
- `rejectedExecutionCount`: cần instrument ở `RejectedExecutionHandler`, không nhất thiết có sẵn counter công khai.
- Task queue wait và execution duration: cần đo riêng để biết “đợi” khác “chạy”.

Các getters của `ThreadPoolExecutor` thường trả **ước lượng tức thời**, không phải snapshot nguyên tử của một hệ thống concurrent. Dùng trend/percentile và đồng thời đo throughput, không tạo alert dựa trên một tick lẻ.

### 4.2. Executor không phải HTTP connection pool

```text
Thread pool: 16 active workers
HTTP pool:  8 active connections, 20 pending
```

Có thể 8 worker đang block HTTP, 8 worker đang decode hoặc chờ DB. Nếu tăng thread pool từ 16 lên 64, pending acquires có thể tăng mạnh hơn, nhưng throughput không thay đổi. Nút thắt đang ở connection capacity/protocol/upstream chứ không phải thiếu worker.

Ngược lại, HTTP pool có 40 idle connections nhưng executor queue tăng, active=max: workers có thể bận CPU-heavy JSON mapping, regex, JPA blocking hoặc logging sync. Tăng HTTP pool lúc này gần như vô ích.

### 4.3. Cẩn thận với unbounded queues

```java
// Dễ gây hiểu nhầm: fixed thread count nhưng queue mặc định
// có thể tăng rất lớn nếu producer nhanh hơn consumer.
java.util.concurrent.ExecutorService service =
        java.util.concurrent.Executors.newFixedThreadPool(16);
```

`newFixedThreadPool` dùng queue không giới hạn theo cấu hình thông thường, có nguy cơ tăng memory và queue age dưới tải. `newCachedThreadPool` lại có thể mở nhiều threads khi có nhiều blocking tasks, làm resource pressure khó kiểm soát. Với HTTP integration, **bounded queue + explicit admission/rejection** thường dễ dự đoán hơn.

### 4.4. Một rejection không phải origin trả HTTP 429

```text
LOCAL_EXECUTOR_REJECTED:
  Task không vào executor; chưa chắc có HTTP attempt.

LOCAL_BULKHEAD_REJECTED:
  Không được cấp concurrency permit; chưa gửi HTTP.

PROVIDER_HTTP_429:
  Một HTTP attempt thật sự nhận 429 từ origin/proxy.
```

Ba loại phải có metrics/trace attributes khác nhau. Nếu tổng hợp chúng thành `http.status=429`, dashboard sẽ báo sai là provider bị rate limit, và retry layer có thể gửi lại quá nhiều.

## 5. Event loop: tiến độ I/O phụ thuộc một số ít threads

Reactor Netty, Netty và nhiều async HTTP transports dùng event loop để xử lý sockets và scheduling callbacks. Mỗi event loop thường phục vụ **nhiều connections**, không có một dedicated thread cho mỗi HTTP request.

```mermaid
flowchart LR
    A["Event loop thread #1"] --> B["Socket A read/write"]
    A --> C["Socket B read/write"]
    A --> D["TLS + protocol frames"]
    A --> E["Scheduled tasks / callbacks"]
    E --> F["Short nonblocking handler"]
    E -. "Nếu blocking CPU/I/O" .-> G["Event-loop lag + queue buildup"]
```

### 5.1. Event-loop thread “active” không phải event-loop “khỏe”

Một loop luôn active vì đang xử lý I/O là bình thường. Cần xét:

- Callback/event-loop pending tasks.
- Event-loop scheduling delay/lag.
- Thread CPU usage và blocked/waiting stack traces.
- p99 HTTP response/connection acquire dưới tải.
- Blocking calls như `Thread.sleep`, JDBC/JPA, `Future.get`, synchronous file I/O và heavy JSON validation.
- GC pauses/system CPU throttling có thể ảnh hưởng toàn bộ loops.

Không kết luận event loop blocked chỉ vì CPU sử dụng cao; loop có thể bận xử lý lượng I/O hợp lệ. Kết hợp lag, pending tasks, CPU, flame graphs và latency để phân biệt.

### 5.2. Phản mẫu blocking trên Reactor Netty event loop

```java
public reactor.core.publisher.Mono<String> unsafe(
        org.springframework.web.reactive.function.client.WebClient client) {
    return client.get()
            .uri("/v1/items/42")
            .retrieve()
            .bodyToMono(String.class)
            .map(body -> {
                try {
                    Thread.sleep(500); // Chặn thread phát signal.
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
                return body;
            });
}
```

Nếu `map` chạy trên I/O event loop, mỗi response có thể giữ loop khoảng 500 ms; hàng trăm connections cùng chia sẻ loop này bị chậm. **Async API không đảm bảo mọi callback không block**: tính nonblocking phụ thuộc code application.

### 5.3. Offload blocking work có giới hạn

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<TrustedItem> result = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class)
        .flatMap(dto -> Mono.fromCallable(
                        () -> blockingJpaLookupAndValidate(dto))
                .subscribeOn(Schedulers.boundedElastic()));
```

`boundedElastic` phù hợp để cách ly **một phần blocking work có kiểm soát** khỏi event loop, nhưng không tạo năng lực vô hạn; chính scheduler này có thread/queue caps và có thể bị saturated. Với CPU-intensive processing, dùng pool/scheduler chuyên trách có giới hạn; giải pháp tốt hơn có thể là dùng R2DBC, nonblocking API hoặc giảm blocking work.

### 5.4. `publishOn` và `subscribeOn` không tự sửa điểm nghẽn

- `subscribeOn` ảnh hưởng vị trí subscribe/scheduling upstream theo semantics Reactor.
- `publishOn` chuyển downstream signal processing sang scheduler khác.
- Vị trí operator quyết định đoạn code nào còn chạy trên event loop.
- Tự tạo một `Scheduler`/executor mới **mỗi request** là lỗi resource/lifecycle.
- Dùng `parallel()`/`flatMap(concurrency)` bừa bãi có thể làm các HTTP attempts đồng loạt tăng và connection pool pending cao.

Giới hạn queue/concurrency ở từng boundary, không chỉ chuyển blocking từ event loop sang một thread pool vô hạn.

## 6. Queue wait, service time và Little's Law

### 6.1. Ba đại lượng

```text
λ (arrival/throughput): operations per second
W (time in system):    average time in queue + service
L (number in system):  average concurrent operations
```

Ở hệ thống ổn định và định nghĩa đo thống nhất:

\[
L \approx \lambda W
\]

Nếu 200 HTTP attempts/giây, mỗi attempt mất trung bình 100 ms (gồm thời gian in-flight được đo):

\[
L \approx 200 \times 0.1 = 20
\]

Cần khoảng 20 requests in-flight trung bình, trước tail/burst. Nếu response latency tăng từ 100 ms lên 1 giây mà arrival rate vẫn 200/s, nhu cầu concurrency tăng lên khoảng 200. Khi pool/bulkhead chỉ 32, queue dâng lên rất nhanh.

**Chú ý:** Little's Law là quan hệ trung bình trong một hệ thống ổn định; không suy p99 trực tiếp bằng cách thế p99 vào công thức và gọi đó là capacity chính xác. Với workload bursty, heavy-tail, retries, HTTP/2 hoặc workloads chồng lấn, phải load test và xem distributions.

### 6.2. Utilization không tuyến tính với queue wait

Một executor/pool có capacity cố định, khi utilization tiến sát 100%, thời gian chờ có thể tăng rất nhanh do burst và phương sai service time. Không đặt mục tiêu “pool luôn 100% busy” nếu latency SLO quan trọng. **Dự phòng capacity** cho p99, retries, GC pauses và provider jitter.

### 6.3. Queue depth và queue age khác nhau

```text
Queue A: depth=100, oldestAge=20ms, drains quickly
Queue B: depth=10,  oldestAge=30s, stalled tasks
```

Queue B có thể nghiêm trọng hơn cho SLO dù depth nhỏ. Đo:

1. Depth gauge và max.
2. Oldest pending age (nếu có).
3. Time-in-queue histogram/timer.
4. Enqueue/dequeue rate.
5. Rejections/timeouts/cancellations.
6. Work items không tiến triển (stuck leases/attempts).

Nếu chỉ đo depth tại mỗi 60 giây, queue spikes 2 giây dễ bị bỏ lỡ; queue wait timer và reject counter bắt được sự kiện ngay cả khi snapshot depth quay về 0.

### 6.4. Queueing trong nhiều lớp cộng dồn

```text
Application queue wait      500ms
Rate limiter wait           400ms
Bulkhead wait               300ms
Pool pending acquire        900ms
Origin processing           100ms
Body decode                 100ms
--------------------------------
Total                       2.3s
```

Một số giai đoạn có thể chồng nhau, nên không phải lúc nào cũng cộng trực tiếp. Nhưng decomposition này cho biết **2.2/2.3 giây không nằm ở origin**. Khi có một deadline tổng, mỗi hàng chờ phải tôn trọng **remaining budget**, không tự reset deadline từ đầu.

## 7. Bốn câu hỏi chẩn đoán trước khi tăng một pool

1. **Đang chờ ở đâu?** Application queue, executor, connection pending acquire, DNS/connect, origin TTFB hay DB sau response?
2. **Resource nào thực sự đầy?** Active HTTP connections, HTTP/2 streams, executor threads, event-loop lag, Hikari DB connections hay provider concurrency?
3. **Có leak/stuck/cancel không?** Response body không đóng, stream kéo dài, future không hoàn tất, lease không release hoặc queue task không có owner?
4. **Nếu tăng capacity, tải chuyển sang đâu?** Tăng HTTP maxConnections có thể đẩy 429/503 lên provider; tăng threads có thể làm DB/HTTP pending tăng; tăng queue có thể tăng timeout/heap pressure.

**Kết luận sơ bộ:** trước khi sửa config, phải đo **đúng tầng**, xác định root cause và kiểm tra business/traffic envelope. Tăng pool là một **giả thuyết tối ưu** cần kiểm thử, không phải xử lý mặc định cho mọi latency.

## 8. Thiết kế metric contract cho HTTP outbound

### 8.1. Bảng meters gợi ý

| Tầng | Meter gợi ý | Loại | Cách dùng |
| --- | --- | --- | --- |
| Logical call | `integration.operation.duration` | Timer | SLO của business operation qua mọi attempts |
| HTTP attempts | `integration.http.attempts` | Counter | Attempts, không nhầm logical requests |
| HTTP client | `http.client.requests` | Timer | Thời gian client call/attempt theo framework integration |
| HTTP pool | `integration.pool.active` | Gauge | Active/leased connections hoặc leases |
| HTTP pool | `integration.pool.idle` | Gauge | Idle/available connections |
| HTTP pool | `integration.pool.max` | Gauge | Max configured connections |
| HTTP pool | `integration.pool.pending` | Gauge | Pending connection acquires |
| Acquire | `integration.pool.acquire.time` | Timer | Wait duration để có capacity |
| Acquire | `integration.pool.acquire.timeout` | Counter | Không lấy được connection đúng hạn |
| Connect/TLS | `integration.http.connect.time` | Timer | Cost khi tạo network connection mới |
| Connection | `integration.http.connection.created` | Counter | Churn khi reuse không hiệu quả |
| Executor | `integration.executor.active` | Gauge | Workers đang chạy tasks |
| Executor | `integration.executor.queued` | Gauge | Tasks đang chờ |
| Executor | `integration.executor.rejected` | Counter | Tasks bị từ chối |
| Executor | `integration.executor.queue.time` | Timer | Task wait trước khi chạy |
| Event loop | `integration.eventloop.pending.tasks` | Gauge | Pending callbacks/tasks nếu instrument được |
| Event loop | `integration.eventloop.lag` | Timer/Distribution | Delay chạy scheduled callback |
| App queue | `integration.queue.depth` | Gauge | Pending business jobs |
| App queue | `integration.queue.oldest.age` | Gauge | Age oldest item |
| App queue | `integration.queue.wait` | Timer | Delay giữa enqueue và dequeue/start |
| Bulkhead | `integration.bulkhead.inflight` | Gauge | HTTP attempts đang giữ permit |
| Bulkhead | `integration.bulkhead.rejected` | Counter | Rejected/deferred local |
| Retry | `integration.http.retry.attempts` | Counter | Retry amplification |
| Cancellation | `integration.http.cancelled` | Counter | Caller/job cancel |
| Parsing | `integration.http.response.bytes` | DistributionSummary | Size của responses được nhận/xử lý |

**Tên trong bảng là mô hình thiết kế**, không phải toàn bộ meters mặc định của Micrometer, Spring, Netty hoặc OkHttp. Nếu framework đã phát một meter tương đương, **tái sử dụng** và bổ sung thiếu sót thay vì tạo hai counters trùng không đồng nghĩa (ví dụ timer của cả logical operation lại bị hiểu là per attempt).

### 8.2. Counter, gauge, timer và distribution summary

- **Counter:** số events tích lũy như retries/timeouts/rejections; tính rate bằng tốc độ tăng.
- **Gauge:** snapshot tại thời điểm scrape như active connections, pending tasks, queue depth; có thể bỏ lỡ peak ngắn.
- **Timer/histogram:** durations; quan sát phân phối p50/p95/p99, không chỉ average.
- **Distribution summary:** response bytes/records; xem p95/p99 và sum để nhận diện payload bất thường.
- **Long-task timer:** hữu ích cho jobs/chains dài, không thay tracing per attempt.

Trong hệ Prometheus, percentiles server-side từ histogram buckets cộng gộp giữa instances tốt hơn client-side percentiles không thể cộng; cấu hình buckets phải phù hợp SLO và metric cardinality/chi phí. Không lấy average của p99 nhiều pods làm p99 tổng.

### 8.3. High cardinality là lỗi vận hành và bảo mật

Phản mẫu tags:

```text
uri="/v1/orders/ord-104?token=abc..."
orderId="ord-104"
tenantId="tenant-A"
idempotencyKey="a8...x"
requestBody="{...}"
exceptionMessage="request to https://...signed..."
```

Cách tốt hơn:

```text
provider="inventory-partner"
client="inventory-write"
operation="reservation.create"
uri="/v1/reservations"
method="POST"
outcome="timeout"
error_class="response_timeout"
protocol="h2"
pool="inventory-http"
```

Route templates và fixed aliases an toàn hơn full URLs. Không đưa raw host từ user, access tokens, signed URLs, query cursors, customer IDs hoặc unbounded exception class names vào metric labels. **Không đặt một label bằng giá trị trace ID**; trace IDs nên nằm trong tracing/logs với data minimization.

### 8.4. Phân loại kết quả, không chỉ status

```text
HTTP_200                   : received response status 200
HTTP_429                   : provider/proxy replied 429
HTTP_503                   : provider/proxy replied 503
POOL_ACQUIRE_TIMEOUT       : no request sent because no pool capacity
TCP_CONNECT_TIMEOUT        : network connection did not establish in time
TLS_HANDSHAKE_FAILURE      : TLS peer/handshake failed
RESPONSE_TIMEOUT           : no complete response in configured phase
CALLER_CANCELLED           : local operation cancelled
LOCAL_RATE_LIMITED         : no HTTP attempt admitted
LOCAL_EXECUTOR_REJECTED    : no task accepted
DECODING_FAILURE           : bytes received, parse/validation failed
```

Lưu ý network timeout **không luôn chứng minh origin chưa nhận request**; nếu POST có side effects, recovery phải dùng idempotency/status lookup. Một code `IOException` có thể được wrap bởi multiple libraries; instrumentation cần unwrap **mà không log credentials**.

### 8.5. Dimensions và meter ownership

Một metric có thể được phân theo provider alias, pool name, application instance, logical operation và outcome. Không đưa mọi tags lên mọi meter:

- Connection pool gauges: `pool`, `client`, `instance` thường đủ.
- HTTP duration: `method`, `templated URI`, `status class`, `provider`.
- Executor metrics: `executor name`, `instance`, không cần endpoint IDs.
- Event-loop metrics: `loop group`/`instance`, không cần raw request URLs.
- Queue metrics: `queue type`/`priority class`, không cần queue item ID.

Meter ownership cần rõ: metrics phát từ connector/library hay application wrapper, có bị đếm đôi khi retry không, khi callback cancellation có được record không và một unit measurement cụ thể là **logical operations** hay **HTTP attempts**.

## 9. Spring Boot, Micrometer và Observation

Trong Spring Boot có Actuator/Micrometer, một `RestClient` hoặc `WebClient` được xây qua builder được quản lý bởi Boot có thể được cấu hình Observation/metrics/tracing. **Không giả định mọi client tự `new`/`create` bên ngoài Spring đều có instrumentation tương đương.**

### 9.1. Ba lớp triển khai thường có

```text
Spring logical operation / @Observed service
  -> Spring HTTP client observations (RestClient/WebClient)
  -> Transport-specific meters (Apache HC5 / Reactor Netty / custom)
  -> JVM/executor/Hikari/DB/network telemetry
```

Spring Observations bao gồm context cho timers/traces; Reactor Netty có metrics connection provider/transport riêng khi bật. Hai tầng có thể ghi **durations với start/end khác nhau**. Không cộng tất cả timers thành một con số “thời gian request”.

### 9.2. Spring RestClient từ builder có sẵn instrumentation

Ví dụ một Spring Boot configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class PartnerRestClientConfig {
    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .build();
    }
}
```

Trong Boot, inject `RestClient.Builder` do framework quản lý (khác `RestClient.builder()` tự gọi ngoài context) thường giúp các customizers/observations được áp. Tuy nhiên cần kiểm tra versions, starters, metrics registry, tracing bridge, observation conventions và HTTP request factory trước khi kỳ vọng một meter xuất hiện. Client theo tên bean/operation nên được gắn tags với **alias cố định**, không tự tạo tên pool riêng cho từng HTTP request.

### 9.3. HTTP client observation không đo đầy đủ queue wait

Nếu bạn xếp request vào một `BlockingQueue` trong 5 giây rồi worker mới gọi `RestClient`, HTTP client observation có thể chỉ đo thời gian **sau khi worker bắt đầu**. Muốn end-to-end SLO cần operation timer **bắt đầu tại ingress/submit**; muốn biết điểm nghẽn cần queue wait timer riêng.

### 9.4. Tracing và metrics là hai công cụ bổ sung

- **Metrics**: nhận biết saturation/percentiles/trends across all requests.
- **Tracing**: hiểu đường đi và phases của một hoặc một tập sampled requests.
- **Structured logs**: correlation, classified errors và quyết định retry/throttle.
- **Profiling/JFR/thread dumps**: kiểm tra event-loop blocking, allocation, CPU/GC hoặc stack traces khi có bottleneck.

Không phụ thuộc tracing sample 1% để phát hiện mọi queue spikes; không gửi raw response bodies vào spans. Nếu phải debug incident, dùng controlled targeted instrumentation và redaction.

## 10. Apache HttpClient 5 Classic: pool statistics có API rõ

Với `org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager`, bạn có thể lấy tổng pool stats và theo route. Đây là lựa chọn phổ biến khi Spring RestClient/RestTemplate dùng Apache HC5 request factory.

### 10.1. `PoolStats` và ý nghĩa

```java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

public final class ApachePoolSnapshot {
    private final PoolingHttpClientConnectionManager manager;

    public ApachePoolSnapshot(
            PoolingHttpClientConnectionManager manager) {
        this.manager = manager;
    }

    public PoolStats current() {
        return manager.getTotalStats();
    }

    public String safeSummary() {
        PoolStats stats = current();
        return "leased=" + stats.getLeased()
                + ", available=" + stats.getAvailable()
                + ", pending=" + stats.getPending()
                + ", max=" + stats.getMax();
    }
}
```

`leased` là connections đang được mượn; `available` là connections có thể reuse; `pending` là requests chờ lease; `max` là capacity theo phạm vi tổng. `getStats(HttpRoute)` cung cấp dữ liệu per route nếu cần, nhưng không tạo metric tag `route=raw untrusted URL`; dùng allowlisted route aliases.

### 10.2. Gắn gauges vào Micrometer bằng shared manager

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;

public final class ApachePoolMetrics {
    public static void register(
            MeterRegistry registry,
            String clientAlias,
            PoolingHttpClientConnectionManager manager) {
        Gauge.builder("integration.http.pool.leased",
                manager, cm -> cm.getTotalStats().getLeased())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.available",
                manager, cm -> cm.getTotalStats().getAvailable())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.pending",
                manager, cm -> cm.getTotalStats().getPending())
                .tag("client", clientAlias)
                .register(registry);
        Gauge.builder("integration.http.pool.max",
                manager, cm -> cm.getTotalStats().getMax())
                .tag("client", clientAlias)
                .register(registry);
    }
}
```

**Giả định cần giữ:** manager là singleton/shared, được dùng thực sự bởi cùng `CloseableHttpClient` mà Spring request factory sử dụng, và có vòng đời do Spring quản lý. Nếu mỗi request tạo một manager mới, gauges sẽ vô nghĩa, cache connections bị mất và có nguy cơ resource leak. Micrometer gauge thường giữ weak reference tới object được quan sát; quản lý reference/lifecycle đúng, không khởi tạo tạm chỉ để register.

### 10.3. Hai timeout không được nhầm

Với Apache HC5, khái niệm phổ biến:

- `connectionRequestTimeout` của request config: chờ lease từ pool.
- `connectTimeout`: thiết lập TCP/proxy network connection, cấu hình chi tiết tùy HC5 version/manager.
- `responseTimeout`: chờ response theo request semantics.
- Socket/read timeout, TLS và overall deadline cần xác minh theo version/transport.

Khi pool `pending` tăng và requests gặp `ConnectionRequestTimeoutException` (hoặc exception tương đương bị framework wrap), đừng quy thành “Inventory host TCP connect timeout”. Kiểm tra cause chain và **điểm fail** trong client.

### 10.4. Response body phải được consume/close

```java
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.http.io.entity.EntityUtils;

try (var response = httpClient.execute(
        new HttpGet("https://inventory.partner.example/v1/items"))) {
    if (response.getEntity() != null) {
        byte[] bytes = EntityUtils.toByteArray(
                response.getEntity());
        // Parse with explicit response-size limit in production.
    }
}
```

Ví dụ chỉ nói về lifecycle, **không an toàn cho body kích thước không giới hạn**: `EntityUtils.toByteArray` buffer response; trong production dùng bounded input processing/consumer API, đóng response đúng kể cả lỗi decode. Nếu response stream không được giải phóng, leased connections có thể giữ max, pending tăng và throughput sụt.

### 10.5. Tracing wait time của pool

`PoolStats` chỉ cho biết pending snapshot, không tự cho p99 lease wait. Cần instrumentation tại request execution/connection manager hooks hoặc proxy/test layer để đo:

```text
start: attempted pool acquire
end:   connection lease granted OR acquire failed/timed out/cancelled
metric: pool_acquire_duration{client="inventory",result="granted|timeout|cancelled"}
```

Không sửa private implementation internals tùy tiện nếu HC5 không cung cấp public hook dễ dùng; có thể dùng tracing/wrapper ở boundary có phép đo approximate và xác minh bằng integration test. Nếu có HC5 built-in metrics hoặc framework bridge ở version đang dùng, ưu tiên chúng.

## 11. OkHttp: Dispatcher queue khác connection pool

Trong OkHttp, `Dispatcher` quản lý **asynchronous call scheduling** với `maxRequests` và `maxRequestsPerHost`; `ConnectionPool` giữ sockets để tái sử dụng.

### 11.1. Đọc Dispatcher và ConnectionPool

```java
import okhttp3.ConnectionPool;
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;

public final class OkHttpSnapshot {
    public static String describe(OkHttpClient client) {
        Dispatcher dispatcher = client.dispatcher();
        ConnectionPool pool = client.connectionPool();

        return "runningCalls=" + dispatcher.runningCallsCount()
                + ", queuedAsyncCalls="
                + dispatcher.queuedCallsCount()
                + ", connections=" + pool.connectionCount()
                + ", idleConnections=" + pool.idleConnectionCount();
    }
}
```

Lưu ý:

- `queuedCallsCount()` chủ yếu phản ánh **async calls** do Dispatcher xếp hàng, không phải hàng chờ mọi synchronous `execute()`.
- `runningCallsCount()` có thể gồm synchronous và asynchronous calls đang được Dispatcher theo dõi; **không** coi nó là số sockets.
- `ConnectionPool.connectionCount()` và `idleConnectionCount()` là snapshot sockets/reuse state, không cung cấp trực tiếp pending-acquire gauge tương đương Apache HC5.
- `Dispatcher.maxRequests/maxRequestsPerHost` có semantics cho asynchronous `enqueue`; synchronous `execute` không bị dispatcher áp cùng cap theo cách tương tự. Cần thêm application-side bulkhead nếu muốn global in-flight cap cho cả sync+async.
- HTTP/2 multiplex và connection coalescing có thể khiến các số connections/host trông khác số calls.

### 11.2. Micrometer gauges cho OkHttp

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import okhttp3.OkHttpClient;

public final class OkHttpMetrics {
    public static void bind(
            MeterRegistry registry,
            OkHttpClient client,
            String alias) {
        Gauge.builder("integration.okhttp.calls.running",
                client, c -> c.dispatcher().runningCallsCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.calls.queued",
                client, c -> c.dispatcher().queuedCallsCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.connections.total",
                client, c -> c.connectionPool().connectionCount())
                .tag("client", alias).register(registry);
        Gauge.builder("integration.okhttp.connections.idle",
                client, c -> c.connectionPool().idleConnectionCount())
                .tag("client", alias).register(registry);
    }
}
```

Client nên được tái sử dụng; mỗi instance có dispatcher/pool riêng. Việc tạo `new OkHttpClient()` cho mỗi HTTP call làm thống kê phân mảnh, giảm keep-alive reuse và tăng chi phí TLS/sockets.

### 11.3. `EventListener` để đo network phases

`OkHttp EventListener` có callbacks như:

```text
callStart
dnsStart / dnsEnd
connectStart / secureConnectStart / secureConnectEnd / connectEnd
connectionAcquired / connectionReleased
requestHeadersStart / requestHeadersEnd
requestBodyStart / requestBodyEnd
responseHeadersStart / responseHeadersEnd
responseBodyStart / responseBodyEnd
callEnd / callFailed
```

Có thể lưu timestamps bằng `System.nanoTime()` trong listener **per call** rồi record durations theo safe tags. Event order và số lần gọi callbacks thay đổi khi DNS candidates, redirects, retries, connection reuse hoặc HTTP/2; không giả định callback DNS/connect xảy ra **mỗi** request. Phải xử lý call failure/cancellation để không bỏ đo hoặc leak state.

### 11.4. Response body không được close

```java
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

Request request = new Request.Builder()
        .url("https://inventory.partner.example/v1/items")
        .build();
try (Response response = client.newCall(request).execute()) {
    if (!response.isSuccessful()) {
        throw new IllegalStateException(
                "Upstream status " + response.code());
    }
    // Consume body with size bounds and decoder validation.
}
```

`try-with-resources` release response resources. Nếu code trả `Response` cho lớp khác mà không có ownership/close contract, connections có thể bị giữ; một pool nhiều idle sockets vẫn không chứng minh response bodies đang được consume đúng.

### 11.5. Số calls pending không thay provider quota

Nếu `Dispatcher.maxRequests=64`, bạn vẫn có thể gửi hàng nghìn calls/phút khi mỗi call nhanh. Đây là **concurrency cap**, không phải rate limiter. Đồng thời, một queue 1000 pending calls có thể tạo deadline violations; khi cần strict admission, đặt bounded application queue và retry policy trên cùng logical operations.

## 12. JDK HttpClient: instrument những gì public API thực sự cung cấp

JDK `java.net.http.HttpClient` có connection reuse, version negotiation, async I/O và internal executors, nhưng không có public general-purpose **per-instance pool stats API** tương đương `PoolingHttpClientConnectionManager.getTotalStats()` hoặc OkHttp `connectionPool()`.

### 12.1. Đừng bịa một `getConnectionPool()`

Phản mẫu:

```java
// Không có public API JDK HttpClient tiêu chuẩn như sau:
// httpClient.getConnectionPool().getLeasedCount();
```

Nếu cần pool metrics sâu, cân nhắc:

- Metrics tại application admission/HTTP attempts/complete/cancel.
- Instrument custom executors bạn chủ động cung cấp.
- Java Flight Recorder (JFR), thread dumps, socket/proxy telemetry và JDK HTTP client diagnostics theo JDK version.
- Reverse proxy/egress gateway có counters và connection stats.
- Lựa chọn transport có public pool metrics nếu yêu cầu quan sát là bắt buộc.

Không gọi internal JDK classes bằng reflection trong production rồi xem đó là supported API; implementation details có thể thay đổi theo JDK update.

### 12.2. Một HTTP attempt timer cho `sendAsync`

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

public final class JdkTimedClient {
    private final HttpClient client;
    private final MeterRegistry meterRegistry;

    public JdkTimedClient(
            HttpClient client, MeterRegistry meterRegistry) {
        this.client = client;
        this.meterRegistry = meterRegistry;
    }

    public CompletableFuture<HttpResponse<String>> send(
            HttpRequest request, String operationAlias) {
        Timer.Sample sample = Timer.start(meterRegistry);
        final CompletableFuture<HttpResponse<String>> result;
        try {
            result = client.sendAsync(
                    request, HttpResponse.BodyHandlers.ofString());
        } catch (RuntimeException ex) {
            sample.stop(Timer.builder("integration.jdk.attempt.time")
                    .tag("operation", operationAlias)
                    .tag("outcome", "submission_error")
                    .register(meterRegistry));
            throw ex;
        }

        return result.whenComplete((response, error) -> {
            String outcome = error != null
                    ? "failed"
                    : (response.statusCode() >= 500
                            ? "http_5xx"
                            : "response");
            sample.stop(Timer.builder("integration.jdk.attempt.time")
                    .tag("operation", operationAlias)
                    .tag("outcome", outcome)
                    .register(meterRegistry));
        });
    }
}
```

**Giới hạn quan trọng:** Timer ở `whenComplete` đo thời gian từ khi submit đến khi `sendAsync` future hoàn tất theo `BodyHandler`; với `ofString()` body thường được aggregate trước khi future hoàn tất, còn `ofInputStream()` có thể hoàn tất sớm khi headers/stream sẵn, **không** đo full body consumption. Với streaming cần timer gắn lifetime của InputStream/BodySubscriber và close/cancel. Ví dụ chưa phân loại connect vs acquire vs DNS/TLS; không gọi tổng duration là “upstream server latency”.

### 12.3. Custom executor và async callbacks

```java
import java.net.http.HttpClient;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4, 12, 30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy());

HttpClient http = HttpClient.newBuilder()
        .executor(executor)
        .build();
```

`HttpClient.Builder.executor` cung cấp executor cho tác vụ do JDK client sử dụng theo implementation contract; nó **không** trao quyền điều khiển tất cả selectors, network I/O threads hay làm mọi callbacks chạy ở đúng executor bạn mong muốn. Một executor quá nhỏ hoặc bị từ chối tasks có thể gây failures/latency khó hiểu. Phải quản lý lifecycle, kiểm thử dưới tải và đo queue/active/rejections của **executor thực**.

Với `CompletableFuture.thenApply`, callback có thể chạy trên thread hoàn tất future. Nếu CPU-heavy mapping/validation, có thể dùng `thenApplyAsync(..., boundedApplicationExecutor)` để tách CPU work và instrument chính executor đó. Không đẩy blocking DB operation lên JDK HTTP internal worker một cách vô tình.

### 12.4. JDK HTTP/2 làm pool metrics càng khó suy từ socket count

`HttpClient.Version.HTTP_2` chỉ là preference/negotiation; response `version()` cho biết negotiated protocol per exchange. Nếu HTTP/2 multiplex nhiều streams qua một connection, cần quan sát **attempt concurrency, stream delays và application pressure**, không suy capacity từ OS `ESTABLISHED sockets`.

### 12.5. Không dùng body handler chỉ để “có metric”

Một `BodyHandlers.ofString()` có thể buffer body lớn và làm memory pressure; response metric không đáng để đổi streaming download thành unbounded aggregate. Nếu body lớn, wrap bounded streaming/size checking và close lifecycle; instrument tiêu thụ body thay vì buộc full materialization.

## 13. Reactor Netty: connection provider và pool queue

`WebClient` có thể dùng Reactor Netty làm HTTP connector. Khi đó `ConnectionProvider` quản lý connection pool; Netty event loops quản lý I/O. **Micrometer-based connection provider metrics** có thể giúp phân biệt saturated pool, outbound network và application processing.

### 13.1. Cấu hình một named ConnectionProvider

```java
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryReactiveClientConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider() {
        return ConnectionProvider.builder("inventory-http")
                .maxConnections(32)
                .pendingAcquireMaxCount(128)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .metrics(true)
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            ConnectionProvider inventoryConnectionProvider) {
        HttpClient netty = HttpClient
                .create(inventoryConnectionProvider)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://inventory.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(netty))
                .build();
    }
}
```

**Đọc cấu hình cho đúng:**

- `maxConnections(32)` là giới hạn pool connections theo implementation/config; không phải “tối đa 32 concurrent HTTP requests” trong mọi protocol (HTTP/2 có multiplex).
- `pendingAcquireMaxCount(128)` là upper bound requests chờ pool permit/connection; khi vượt có thể fail local.
- `pendingAcquireTimeout(2s)` giới hạn thời gian chờ acquire, không phải TCP connect hoặc origin response.
- `metrics(true)` bật connection provider metrics nếu Micrometer/metrics recorder có sẵn ở runtime.
- `responseTimeout(5s)` là một timeout ở tầng transport response; **không bảo đảm deadline cho toàn pipeline gồm queue, retries, body decoding, DB**.
- `destroyMethod="dispose"` bảo đảm provider riêng có ownership/lifecycle; không dispose khi một HTTP request hoàn tất.

**Lưu ý về HTTP/2:** ConnectionProvider behavior, pool implementation và metrics for HTTP/2 có thể khác giữa Reactor Netty versions, nhất là metrics hoạt động ở cấp connection thay vì stream. Không diễn giải `maxConnections=32` là hard cap 32 streams.

### 13.2. Những meter names thường thấy

Khi Reactor Netty + Micrometer metrics được bật, các họ meter thường gặp ở một số phiên bản:

```text
reactor.netty.connection.provider.total.connections
reactor.netty.connection.provider.active.connections
reactor.netty.connection.provider.idle.connections
reactor.netty.connection.provider.pending.connections
reactor.netty.connection.provider.max.connections
reactor.netty.connection.provider.max.pending.connections
reactor.netty.connection.provider.pending.connections.time

reactor.netty.http.client.response.time
reactor.netty.http.client.connect.time
reactor.netty.http.client.tls.handshake.time
reactor.netty.eventloop.pending.tasks
```

**Đây là danh mục tham khảo, không phải lời hứa mọi phiên bản sẽ phát đủ các meter trên.** Một số meter chỉ xuất hiện sau khi hoạt động tương ứng diễn ra (chẳng hạn TLS handshake hoặc pending acquire), và có thể khác khi dùng metrics recorder tùy chỉnh, global registry, Spring Boot Observation hoặc Reactor Netty release. Xác minh trên `/actuator/metrics`, metrics exporter hay registry thực tế **của ứng dụng đang chạy**.

### 13.3. Hiểu `pending.connections` đúng phạm vi

Nếu metric pending connections cao:

1. Kiểm tra tên pool và tags (một ứng dụng có thể có nhiều pools).
2. Kiểm tra active và max connections cùng thời điểm.
3. Kiểm tra request protocol: HTTP/1.1 hay HTTP/2.
4. Kiểm tra connection reuse, response body consumption và client cancellation.
5. Kiểm tra origin latency; chậm downstream làm connections giữ lâu.
6. Kiểm tra retries/parallel subscriptions có làm tăng request admission.

`pending.connections` là queue ở **connection provider**; nó không đếm application jobs chờ rate limiter hoặc pending tasks ở event loop.

### 13.4. Đặt connection provider theo destination/traffic class

```text
inventory-http:
  write reservations; latency-sensitive, idempotency policy

catalog-http:
  bulk reads; high throughput, large response bodies

payments-http:
  critical operations; small concurrency budget, strict auditing
```

Mỗi pool độc lập giúp giảm **resource interference**. Tuy vậy nếu tổng các pools đều gọi cùng provider key/quota, cần một shared rate limiter ngoài pool; phân pool không có nghĩa provider cho quota riêng. Đặt tên pool ổn định, không tạo provider name theo mỗi tenant/order/request để tránh memory/cardinality explosion.

### 13.5. Tránh cấu hình pool vô hạn

Một queue pending không giới hạn có thể chứa rất nhiều HTTP work với deadline đã quá hạn. Một pool max rất lớn có thể đẩy sudden burst tới provider, làm tăng 429/503 và connections/TLS memory. Cân bằng bằng **concurrency cap, bounded pending-acquire queue, timeout và application backpressure**. Đừng dựa vào connection provider pending queue như hàng đợi durable cho jobs quan trọng.

## 14. Reactor Netty: event loop metrics và cách phát hiện blocking

### 14.1. Phân biệt loop task backlog với connection queue

```text
Event-loop pending tasks ↑
Connection provider pending ↑
Origin p95 latency normal
App CPU high
```

Có thể event loops không xử lý callbacks/connection releases kịp, khiến pool pressure tăng thứ cấp. Ngược lại:

```text
Event-loop pending tasks ~ low
Connection provider pending ↑
Origin response p99 ↑
App CPU normal
```

Có thể upstream chậm giữ connections lâu, làm pool pending. Hai triệu chứng giống nhau ở connection queue nhưng root cause khác.

### 14.2. Event-loop lag là tín hiệu riêng

Một kỹ thuật đo lag:

```text
expected callback execution time = t_expected
actual callback execution time   = t_actual
lag = max(0, t_actual - t_expected)
```

Đo bằng monotonic clock và schedule periodic **lightweight task** trên scheduler/event loop được quan sát. Nhưng tuyệt đối không tạo probe liên tục trên **mỗi request**, không spin chờ và không coi lag=0 là mọi event loop healthy. Prefer built-in Reactor Netty event-loop meters và JFR/BlockHound trong test nếu có; custom lag probe cần load test vì chính probe cũng tiêu thụ loop time.

### 14.3. BlockHound trong test, không tự ép production

BlockHound (khi tương thích với Reactor/JDK version) có thể phát hiện một số blocking calls trên nonblocking threads trong **tests**:

```java
// Test-only concept: verify library/JDK compatibility first.
// reactor.blockhound.BlockHound.install();
// A scheduled Reactor event-loop Thread.sleep(...) should be detected.
```

Đây không phải một runtime contract cho mọi project; BlockHound/agents có requirements theo JDK/modules và không phát hiện tất cả blocking APIs. Dùng thread dumps/JFR/flame graphs và counters làm bằng chứng bổ sung; đừng coi test framework là production auto-remediation.

### 14.4. Reactor Netty event loops và ThreadPoolExecutor

Netty event loop **không** chỉ là một `ThreadPoolExecutor` mà bạn có thể đo bằng `getActiveCount()` hay tăng `maxPoolSize` tùy ý. Nó chạy I/O callbacks và event queues theo Netty primitives. `reactor.netty.eventloop.pending.tasks` (nếu phát ở version của bạn) là metric về tasks còn chờ event loop, không có nghĩa số HTTP requests đang pending.

### 14.5. Khi nào cần thêm event-loop threads?

Số event-loop threads phụ thuộc CPU, workload, sharing và configuration của Reactor Netty. Tăng threads có thể giúp khi loops CPU-saturated vì **lượng nonblocking I/O hợp lệ**, nhưng không sửa:

- Blocking JPA/Thread.sleep trên event loop.
- HTTP pool max quá nhỏ.
- Origin service 10 giây phản hồi.
- Application queue vô hạn.
- Response body leak.
- External API rate limit 100 calls/min.

Ưu tiên loại bỏ blocking, giảm fan-out, giới hạn concurrency và kiểm tra GC/CPU throttling trước khi điều chỉnh loop resources. Các global Reactor Netty LoopResources có thể được shared giữa clients/server; thay đổi cần benchmark và phân tích phạm vi ảnh hưởng.

### 14.6. Event loop health trong Kubernetes/container

Một pod CPU request/limit quá thấp có thể bị CPU throttling, khiến loop scheduling lag tăng dù upstream khỏe. Theo dõi:

- Process CPU và container CPU throttling.
- GC pauses, heap/off-heap/direct buffer memory.
- Netty event-loop pending/lag.
- HTTP client response time, pool pending và application p99.
- Node network errors/packet loss khi có.

Không chẩn đoán “Netty bug” chỉ vì loop pending tăng trong một pod đang bị throttled nghiêm trọng.

## 15. Spring WebClient: subscription và số lượng HTTP attempts

Một `Mono`/`Flux` lạnh không gửi HTTP ngay khi được khai báo. Khi subscriber **subscribe**, request bắt đầu theo pipeline; nhiều subscriptions/retries có thể tạo nhiều HTTP attempts.

### 15.1. Ví dụ một publisher bị subscribe hai lần

```java
Mono<ItemDto> item = client.get()
        .uri("/v1/items/42")
        .retrieve()
        .bodyToMono(ItemDto.class);

item.subscribe(a -> processA(a));
item.subscribe(b -> processB(b));
// Với WebClient cold publisher, thường là 2 subscriptions,
// do đó 2 HTTP requests, nếu không có sharing/cache operator.
```

Không dùng `subscribe()` rời rạc trong service handler production như ví dụ trên; đó là cách minh họa multiple subscriptions. Framework nên quản lý subscription lifecycle và errors. Nếu metrics ghi **1 logical operation nhưng 2 HTTP attempts**, hãy kiểm tra duplicate subscriptions, retries, redirects và fan-out.

### 15.2. `flatMap` và concurrency

```java
Flux.fromIterable(itemIds)
        .flatMap(id -> client.get()
                        .uri("/v1/items/{id}", id)
                        .retrieve()
                        .bodyToMono(ItemDto.class),
                32);
```

`concurrency=32` chỉ giới hạn **số inner publishers active trong pipeline này**; nó không kiểm soát các HTTP calls từ jobs khác, retries bên trong mỗi inner publisher hay HTTP/2 streams toàn process. Cần global bulkhead/rate admission nếu nhiều sources dùng một provider. Với small connection pool, tăng `flatMap` từ 32 lên 1000 thường chỉ tăng queue pending.

### 15.3. `Flux.interval` không bảo đảm quota

```java
Flux.interval(Duration.ofMillis(100))
        .flatMap(tick -> callProvider(), 100);
```

Nếu `callProvider()` chậm, attempts có thể chồng nhau, queue tăng và cancellation phức tạp. Với provider quota, dùng shared rate limiter/dispatcher và bounded concurrency, không dựa vào một periodic timer trên từng replica.

### 15.4. Request body/response streaming

`Flux<DataBuffer>` có thể giữ connection/HTTP stream trong thời gian subscriber tiêu thụ dữ liệu. Nếu subscriber bị chậm, response lifecycle dài hơn dù origin đã bắt đầu gửi. Theo dõi:

- Time to response headers.
- Time to consume full body.
- Bytes read per second.
- Bounded buffers/backpressure.
- Cancellation và release/cleanup.

Không đọc `response.time` và kết luận nó luôn đo đến **byte cuối cùng được business process**, vì implementation timer boundaries khác nhau giữa HTTP client metrics và application streaming. Test trực tiếp với slow consumer.

## 16. Giới hạn timeout và cancellation theo từng hàng chờ

### 16.1. Bảng thời hạn

| Tầng | Ví dụ timeout | Sai lầm phổ biến |
| --- | --- | --- |
| Application queue | Max time chờ worker | Không có deadline, để job treo hàng giờ |
| Rate limiter | Max permit wait | Chờ quota quá lâu hơn SLA |
| Bulkhead | Max wait for in-flight slot | Giữ thread trong lúc chờ |
| HTTP connection pool | Pending acquire timeout | Nhầm với TCP connect timeout |
| DNS/TCP/TLS | Phase-specific timeouts | Chỉ cấu hình response timeout |
| Response headers | Response timeout | Nhầm với toàn bộ body download |
| Body read | Read idle/body deadline | Trickle traffic kéo dài vô hạn |
| Retry/backoff | Retry budget, Retry-After | Reset deadline mỗi attempt |
| Business operation | Overall deadline | Timeout sau commit, outcome unknown |

### 16.2. Deadline tổng xuyên mọi attempts

```text
logical deadline: 5s
application queue: 1.1s
pool acquire:     1.4s
attempt #1:       1.8s
backoff:           0.5s
remaining:         0.2s
```

Không cấp attempt #2 với response timeout 5 giây mới như thể còn toàn bộ budget. Khi remaining quá ít cho retry, dừng/defer và đưa operation vào trạng thái phù hợp. Nếu POST side effect outcome unknown, cancellation không chứng minh provider chưa xử lý.

### 16.3. Quan sát pool acquire timeout

Khi local pool acquire timeout:

- Có thể chưa có HTTP attempt nào thật sự gửi ra mạng.
- Không nên tính là origin HTTP 503/429.
- Trả **local capacity error** hoặc defer job đúng SLA.
- Ghi `pool`, `pending wait`, `inflight` và ownership của task.
- Retry ngay với zero-delay có thể làm pending queue càng đông, nên admission policy phải phối hợp.

### 16.4. Circuit breaker và pool metrics

Nếu circuit breaker open, outbound admission mới giảm; HTTP pool pending có thể giảm nhanh. Điều này **không chứng minh** provider đã phục hồi. Khi half-open, giới hạn thử nghiệm calls; không mở hàng loạt requests cùng một lúc rồi tạo spike cho pool và provider.

### 16.5. Body cleanup khi hủy

Đối với JDK `BodyHandlers.ofInputStream`, Apache response entity, OkHttp `Response` hoặc WebClient `DataBuffer` streams:

- Có contract rõ ai tiêu thụ/đóng body.
- Khi cancel, dispose/close theo API thư viện.
- Không retain references lâu không cần thiết.
- Đảm bảo in-flight semaphore permit chỉ release khi **HTTP attempt/body lifecycle** kết thúc, không chỉ khi headers tới.
- Test với server gửi body vô hạn/slow trickle và caller cancel.

Response không đóng có thể tạo **pool leak** ngay cả khi mọi exception đã được catch.

## 17. Đo executor với ThreadPoolExecutor + Micrometer

### 17.1. Tạo executor hữu hạn để đo đúng

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor ioWorkers =
        new ThreadPoolExecutor(
                8, 16, 30, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(100),
                new ThreadPoolExecutor.AbortPolicy());
```

Trong cấu hình này:

- `core=8`, `max=16`.
- Queue capacity=100.
- Khi core threads bận, `ThreadPoolExecutor` thường xếp thêm tasks vào queue **trước khi tăng threads tới max**. Khi queue đầy, nó mới cố tăng threads đến max; sau đó reject. Không suy “max=16 nên luôn chạy 16 threads khi có >8 tasks”.
- `AbortPolicy` phát `RejectedExecutionException` ở caller, **không** biến thành HTTP 429.
- Nếu dùng `CallerRunsPolicy`, task bị từ chối có thể chạy trên caller thread — nguy hiểm nếu caller là event-loop/HTTP request handler, tạo latency lan truyền.

### 17.2. Bind executor metrics

Micrometer có `ExecutorServiceMetrics` cho một số executor types:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.jvm.ExecutorServiceMetrics;
import java.util.List;
import java.util.concurrent.ExecutorService;

ExecutorService instrumented =
        ExecutorServiceMetrics.monitor(
                registry, ioWorkers,
                "partner-io-workers",
                List.of());
```

API overloads/tên meter của `ExecutorServiceMetrics.monitor` có thể khác theo Micrometer version, và instrumented executor wrapper có thể là object khác với original. Hãy submit tasks qua `instrumented` hoặc xác minh counters tương ứng, không tạo wrapper rồi tiếp tục dùng unwrapped executor mà kỳ vọng mọi task duration/rejection được đo đầy đủ.

### 17.3. Tự bind snapshot metrics khi cần

```java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import java.util.concurrent.ThreadPoolExecutor;

public final class ExecutorGauges {
    public static void bind(
            MeterRegistry registry,
            ThreadPoolExecutor executor,
            String name) {
        Gauge.builder("integration.executor.active",
                executor, e -> e.getActiveCount())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.pool.size",
                executor, e -> e.getPoolSize())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.queue.size",
                executor, e -> e.getQueue().size())
                .tag("executor", name).register(registry);
        Gauge.builder("integration.executor.queue.remaining",
                executor, e -> e.getQueue().remainingCapacity())
                .tag("executor", name).register(registry);
    }
}
```

**Lưu ý:** Metrics trên là snapshots không đồng bộ; queue remaining không áp dụng như hard admission bound nếu application có nhiều queue/submitters khác. `ThreadPoolExecutor` phải là object sống lâu, có lifecycle shutdown; metric names/tags ổn định, không register lại cho mỗi request.

### 17.4. Đo queue wait bằng wrapper task

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.Executor;

public final class TimedSubmission {
    private final Executor executor;
    private final MeterRegistry registry;
    private final Timer waitTimer;

    public TimedSubmission(
            Executor executor, MeterRegistry registry) {
        this.executor = executor;
        this.registry = registry;
        this.waitTimer = Timer.builder(
                        "integration.executor.task.queue.wait")
                .tag("executor", "partner-io-workers")
                .register(registry);
    }

    public void submit(Runnable action) {
        long queuedAt = System.nanoTime();
        executor.execute(() -> {
            long elapsed = System.nanoTime() - queuedAt;
            waitTimer.record(
                    Math.max(0, elapsed),
                    java.util.concurrent.TimeUnit.NANOSECONDS);
            action.run();
        });
    }
}
```

Đoạn code đo từ `execute` đến **lúc task bắt đầu**, không đo task duration; khi `execute` reject ngay, wrapper chưa chạy nên queue wait không được record — cần counter/rejection handler riêng. `System.nanoTime()` phù hợp elapsed trong cùng JVM. Không mở một `Timer` mới mỗi task; dùng meter đã register với safe tags.

### 17.5. Đo rejection ở boundary

```java
try {
    timedSubmission.submit(work);
} catch (java.util.concurrent.RejectedExecutionException ex) {
    registry.counter(
            "integration.executor.rejected",
            "executor", "partner-io-workers")
            .increment();
    // Defer/reject locally, do not pretend provider returned 429.
    throw ex;
}
```

Một rejection handler custom cũng có thể đo trực tiếp, nhưng tránh đếm hai lần nếu cả handler và caller catch cùng increment. **Rejected tasks không hoàn thành HTTP attempt**, vì thế không đưa vào counter network status.

## 18. Đo hàng chờ nghiệp vụ và bulkhead

### 18.1. Hàng chờ trước outbound client

Giả sử service nhận jobs từ Kafka/database rồi gọi HTTP:

```text
Broker backlog / DB outbox
  -> local bounded queue
  -> worker pool
  -> rate limiter
  -> HTTP bulkhead
  -> connection provider
  -> network
```

Mỗi queue có owner và semantics riêng. Một Kafka consumer có thể đã ACK message trước khi HTTP thực hiện; nếu local queue bị mất khi process crash, job cũng mất. **Observability không thay durability**: chọn transaction/outbox/offset commit policy theo business.

### 18.2. Đo enqueue → start

Một job có metadata:

```java
public record PendingHttpJob(
        String operationAlias,
        String operationId,
        long enqueuedAtNanos,
        Runnable action) {}
```

Khi worker bắt đầu, tính `System.nanoTime() - enqueuedAtNanos`; đo `queue.wait` và throughput. `operationId` dùng trong tracing/audit có redaction, **không** thành metric label.

### 18.3. Queue oldest age khi có nhiều partitions

Với durable queue, có thể tính age từ timestamp persisted (UTC instant), nhưng **đồng hồ giữa nodes có thể lệch**. Dùng server-assigned timestamp, kiểm tra clock skew và hệ thống timestamp semantics; đừng trộn `System.nanoTime()` giữa JVMs. Gauge oldest age có thể là số âm khi clock skew — clamp/report anomaly thay vì âm thầm coi job mới.

### 18.4. Bounded admission

```text
Max pending jobs            = 500
Max outbound HTTP attempts  = 32
Max rate                    = provider quota
Queue wait deadline         = 2s for interactive
Durable async job SLA       = 1h
```

Các con số là ví dụ. Với interactive caller, nếu queue wait dự kiến vượt SLA, trả local overloaded/deferred response thay vì nhận work không thể hoàn tất. Với durable jobs, tiếp tục giữ trạng thái trong durable store chứ không ép toàn bộ vào RAM.

### 18.5. Queue có thể cần priority và fairness

Nếu full-sync crawler đẩy 10.000 GETs vào cùng queue với payment status lookup, các operations quan trọng có thể bị starve. Phân traffic classes, reserve capacity và rate budgets theo provider quota. **Queue depth tổng thấp** không nói lên một priority class đang chờ quá lâu; cần metrics theo class có cardinality hữu hạn.

### 18.6. Bulkhead metrics khác pool metrics

`bulkhead.inflight=20` nhưng `http.pool.active=4` có thể hoàn toàn đúng nếu nhiều bulkhead callers đang chờ kết quả/streams multiplex, hoặc permits được lấy **trước** pool acquisition; đây cũng có thể là dấu hiệu **giữ permit khi chờ connection**. Đo permit wait vs hold time và xem acquire order. Không giữ bulkhead permit trong `Retry-After` nhiều phút; release sau attempt, schedule retry như work mới.

## 19. Ma trận chẩn đoán: đọc nhiều metrics cùng nhau

Một tín hiệu đơn lẻ hiếm khi chứng minh root cause. Dùng cùng time range, cùng provider/pool/client và đối chiếu traffic/attempt rate.

| Dấu hiệu | Giả thuyết ưu tiên | Cách xác minh |
| --- | --- | --- |
| HTTP pool active=max, idle=0, pending↑, origin p99↑ | Upstream chậm giữ connections | So server traces/TTFB, timeouts, HTTP stream lifetimes |
| HTTP pool active=max, pending↑, origin p99 bình thường | Connection leak hoặc app giữ response body lâu | Đếm opened/closed responses; streaming consumers; stack/JFR |
| HTTP pool total thấp, pending↑, connect errors↑ | Không tạo được connection, DNS/proxy/TLS lỗi | Connect/SSL errors, network trace, proxy metrics |
| Pool pending↑ nhưng application queue=0 | Congestion phát sinh trong HTTP transport | Xem leased/pending/acquire timeout |
| Executor active=max, queued↑, HTTP pool idle nhiều | Executor CPU/blocking saturation | Thread dumps, task queue wait, CPU/flame graphs |
| Executor queue ít, HTTP pool active thấp, latency cao | Server/network/decode/downstream | Tách TTFB/body/DB timings |
| Event-loop pending↑, lag↑, CPU cao | Blocking/heavy callback hoặc CPU throttling | Thread dump/JFR, GC, container CPU throttling |
| Event-loop pending↑, latency↑, CPU thấp | Loop bị block trong I/O/park hoặc pause | Thread dumps, blocked detection, scheduler metrics |
| Hikari pending↑, HTTP active thấp | DB bottleneck sau/bên cạnh HTTP | DB locks/connection hold, transaction spans |
| HTTP/2 1 connection, nhiều requests active | Multiplex bình thường | Stream concurrency, negotiated protocol |
| OkHttp Dispatcher queued↑, connection idle nhiều | Async maxRequests/perHost scheduling limit | Dispatcher counters/config; host partitioning |
| Local rejects↑, provider 429=0 | Admission policy quá chặt hoặc tải vượt local budget | Bulkhead/queue/executor counters |
| Provider 429↑ sau retry config change | Retry amplification/quota vượt | Attempts/logical operation, quota meters |
| Pool connections churn↑, TLS time↑ | Keep-alive không reuse hoặc server/proxy đóng | Connection created/close reasons, DNS/TLS |
| Active connections không giảm sau caller cancel | Body/stream không close hoặc cancellation không propagate | Resource lifecycle tests and connectionReleased events |
| Queue oldest age↑ nhưng depth vừa phải | Work stuck/starved | Task ownership/priority, durable leases |
| p99 tăng trong GC pauses, mọi pools bình thường | JVM GC/memory pressure | GC logs/JFR, heap/direct memory |
| CPU thấp, HTTP pending và pool max đầy | I/O wait/rate/admission chứ không thiếu CPU | Compare pool wait, TTFB, network |
| Requests/s tăng gấp đôi, operation/s không tăng | Retry/duplicate subscription/redirect | Attempt vs logical operation counters |

### 19.1. Đọc timeline hơn là một snapshot

Ví dụ 15 phút:

```text
10:00 traffic stable, HTTP pool active=10/32, pending=0
10:03 provider p99 jumps 80ms -> 4s
10:04 active reaches 32, pending=100
10:05 pending acquire timeouts begin
10:06 application retries raise attempts/operation 1.0 -> 2.3
10:07 JVM queue grows, caller p99 > 10s
```

Chuỗi này gợi ý provider latency tăng **trước**, sau đó pool saturation, retry amplification và app queue là hậu quả. Nếu chỉ nhìn metric lúc 10:07, nhóm có thể tăng threads và làm tình hình tệ hơn.

### 19.2. Reverse-causality: pool pending có thể là nguyên nhân hay hậu quả

- Pool max thấp: requests chờ acquire, origin healthy.
- Origin chậm: active leases giữ lâu, pool pending tăng.
- Event loop blocked: response callbacks/close delayed, active leases không release, pool pending tăng.
- Caller overload: quá nhiều requests được phát, pending tăng dù upstream bình thường.

Không viết rule “pending>0 → tăng maxConnections” mà không phân tích ít nhất bốn khả năng.

### 19.3. Khi metrics không có sẵn

Nếu transport không cung cấp exact pending-acquire timing:

1. Đo application submit → HTTP attempt start ở boundary.
2. Bật transport diagnostics/tracing có kiểm soát.
3. Đo server-side latency/TTFB từ test mock origin.
4. Dùng OS/JFR/HTTP client events để tìm connection waits.
5. Giữ kết luận ở mức “suspected pool wait” nếu không có timestamp chính xác.

**Không đặt một gauge giả bằng số futures đang chờ và gọi nó leased connections.** Tên và unit phải phản ánh đúng dữ liệu có thể đo.

## 20. Một dashboard nhiều lớp có thể trả lời được câu hỏi gì?

### 20.1. Dashboard “HTTP Outbound Health”

```text
ROW A: End-to-end
  operations/s, operation p50/p95/p99, success/error/cancel

ROW B: HTTP attempts
  attempts/s, attempts/operation, 2xx/4xx/429/5xx,
  DNS/connect/TLS/response timeout, bytes/attempt

ROW C: Connection pools (per named client/provider)
  active/max, idle, total, pending, acquire p95/p99,
  acquire timeout/rejected, created/closed, HTTP protocol

ROW D: Compute / event loop
  executor active/max, task queue depth, task wait p99,
  rejections, CPU throttling, event-loop pending/lag

ROW E: Application queues
  depth, oldest age, queue wait p95/p99, deferred,
  bulkhead inflight, local rate rejects

ROW F: External dependencies
  provider observed TTFB/latency (if available),
  upstream 429/503, provider quota remaining/reset,
  DB Hikari pending/DB transaction duration
```

### 20.2. Tên resource phải ổn định

Một panel theo `client=inventory-read`, `pool=inventory-http` và `service=orders-api` dễ dùng hơn panel nhận một hàng nghìn URLs/tenant IDs. Đặt `client alias` ở configuration và reuse trong meters/logs. Nếu nhiều replicas cùng name, thêm instance/pod labels qua infrastructure exporter, không nhúng dynamic pod ID vào client alias.

### 20.3. Baseline và SLO

Không có ngưỡng “HTTP pool active>80% luôn nguy hiểm” đúng cho mọi workload. Ví dụ:

```text
SLO: 99% order inventory checks complete <= 800ms
Pool max per replica: 32
Alert symptom:
  pool acquire p95 > 100ms sustained
  AND pending>0 sustained
  AND order p99 > 800ms
```

Đây chỉ là **giả định để thiết kế alert**. Với provider có p99 5 giây bình thường, thresholds và deadline khác. Tập trung vào **user impact + resource saturation** thay vì báo động mỗi khi pending=1 trong một scrape.

### 20.4. Alert nhiều tín hiệu, có action

| Alert gợi ý | Điều cần điều tra |
| --- | --- |
| Pool pending + acquire p99↑ + SLO violation | Pool/stream saturation, leaks, upstream slowness |
| Executor queue oldest age↑ + active=max | Long tasks, blocking, too-small worker pool |
| Event-loop lag p99↑ + CPU throttle↑ | Blocking callbacks hoặc container capacity |
| Rejection rate↑ + queue at cap | Admission overflow, missing backpressure |
| Attempts/operation↑ + provider 429↑ | Retry storm/quota |
| Connections created/s↑ + idle≈0 + TLS p99↑ | Low reuse, server closes/proxy config |
| Hikari pending↑ cùng outbound p99↑ | DB transaction held during network wait |
| Cancelled↑ + active connections not released | Lifecycle leak/stream cleanup |

Mỗi alert nên có **runbook**, dashboard link, owner của pool/client và mô tả mitigation an toàn; tránh overpaging do gauges jitter.

## 21. Dữ liệu HTTP/2 và stream-level telemetry

### 21.1. Phân biệt socket, connection lease, request và stream

```text
HTTP/2 TCP connection C1
  |- Stream 1: GET /catalog    active 2s
  |- Stream 3: GET /inventory  active 0.1s
  |- Stream 5: POST /reserve   active 0.2s

Observed socket connections  = 1
Observed active HTTP attempts = 3
```

Nếu một dashboard chỉ thấy active connections=1, nó có thể báo “pool rất rảnh”. Nhưng server-advertised stream concurrency, flow-control windows hoặc connection-level throughput có thể đã gần capacity. Các client libraries có thể đo streams riêng hoặc không; cần xác minh instrumentation thực tế.

### 21.2. HEADERS đến sớm, BODY rất chậm

Một HTTP/2 response trả headers trong 50 ms nhưng stream body kéo dài 30 giây. Với streaming:

- Latency time-to-headers thấp.
- Full-body completion latency cao.
- Stream giữ concurrency resource lâu.
- Backpressure của downstream có thể làm ngừng đọc từ socket.
- Nếu body unconsumed, các permits/leases có thể không được release.

Không chỉ đo `response header time` rồi tuyên bố endpoint nhanh; quan sát **stream completion** và business consumer progress.

### 21.3. HTTP/2 stream reset và cancellation

Một `RST_STREAM` hoặc cancellation có thể giải phóng một stream nhưng giữ HTTP/2 connection cho streams khác. Vì vậy số sockets không giảm sau cancel là **bình thường** nếu keep-alive connection vẫn reusable; cần xác minh in-flight stream/body ownership giảm, không đòi socket count về 0 sau mỗi request.

### 21.4. HTTP/2 max streams và connection max

Server có thể công bố concurrent streams max. Nếu client đặt maxConnections=2 nhưng mỗi connection hỗ trợ nhiều streams, tổng HTTP request concurrency có thể lớn hơn 2; ngược lại flow control và server constraints có thể bóp throughput dù pool sockets chưa đầy. Application-side bulkhead **theo HTTP attempts** thường là giới hạn rõ nhất cho provider concurrency quota, không dùng TCP connection count làm quota.

## 22. Connection churn, DNS và TLS: khi pool không thật sự reuse

### 22.1. Dấu hiệu

```text
HTTP attempts/minute       = 1800
New TCP connects/minute    = 1600
TLS handshakes/minute      = 1500
Pool idle                  = near 0
Origin p95                 = normal
Client p95                 = elevated
```

Có thể do client mỗi request tạo instance mới, keep-alive bị tắt, connection TTL quá ngắn, server/proxy đóng, route/proxy selection khác, DNS/certificate mismatches hoặc connection failures. Không chỉ “tăng pool max” — nếu mỗi request tạo new client, reuse không có cơ hội.

### 22.2. Connection reused không luôn tạo connect event

Với OkHttp `EventListener` hoặc Netty transport timers, request trên reused connection có thể không phát DNS/connect/TLS events. Vì vậy `connect.time` có thể chỉ đo **mẫu requests tạo connection mới**, không phải tất cả HTTP attempts; không suy “thiếu connect metric là lỗi instrumentation”.

### 22.3. DNS caching và proxy

Một HTTP client gọi proxy có thể đo TCP connect tới proxy; origin DNS lookup có thể do proxy thực hiện. Trong Kubernetes, DNS failure có thể thuộc app resolver, CoreDNS hoặc egress gateway. Tách hostname/proxy/cert failures, dùng **safe alias** và network metrics, không log raw sensitive target URLs.

### 22.4. Mở quá nhiều connections cũng nguy hiểm

Khi pool configured max quá cao:

- OS file descriptors/sockets tăng.
- TLS memory/CPU/handshakes tăng.
- Provider sees excessive concurrent connections.
- NAT/SNAT/ephemeral port exhaustion có thể xảy ra qua egress.
- Proxy connection limits hoặc load balancer có thể từ chối.

Quan sát `connections.created/sec`, `ESTABLISHED/TIME_WAIT` counts ở OS với privacy-safe mapping, container FD usage và provider concurrency. Tăng pool phải có capacity/load test và coordination với limits của network/provider.

## 23. Response body leaks, streaming và pool starvation

### 23.1. Typical leak pattern

```java
// Phản mẫu với OkHttp: response không được đóng.
Response response = client.newCall(request).execute();
if (response.code() != 200) {
    return null; // Response body/resource bị bỏ quên.
}
return response.body().string();
```

Ở một số code paths, `ResponseBody.string()` có thể consume/close source, nhưng không dùng behavior của một path thành bảo đảm cleanup cho **mọi lỗi, early return, streaming branch và cancelled request**. Thực hành tốt là `try (Response response = ...)`.

### 23.2. JDK BodyHandlers.ofInputStream

```java
HttpResponse<java.io.InputStream> response =
        client.send(request,
                HttpResponse.BodyHandlers.ofInputStream());
try (var input = response.body()) {
    // Process in bounded chunks; close even on parse failure.
}
```

Khi handler trả InputStream, việc nhận `HttpResponse` **không tự chứng minh body đã đọc hết**. Nếu bỏ quên đóng InputStream, connection/resource lifecycle có thể kéo dài hoặc khó reuse.

### 23.3. Apache HttpClient 5 response ownership

Với classic API, đóng `CloseableHttpResponse`/consume entity theo contract; với response handler API, đảm bảo handler áp byte limit và không ném exception trước cleanup. Nếu streaming entity trả ra ngoài service, cần xác định ai sở hữu `close()` và monitor lifetime.

### 23.4. WebClient DataBuffers

Khi xử lý raw `DataBuffer`, tuân thủ ownership và release rules của Spring codecs/Netty pooled buffers. Không tự giữ references sang async consumer không có lifecycle. Với normal `bodyToMono(MyDto.class)`, codecs quản lý decode theo framework; với custom `exchange`/raw buffering, developer phải tuân thủ API release/cancel semantics.

### 23.5. Chẩn đoán leak bằng phép thử 1 connection

Fixture:

```text
HTTP pool max = 1 connection (HTTP/1.1)
Request A -> gets connection, response stream left unclosed
Request B -> waits pending acquire
After A body closed -> B proceeds
```

Nếu `B` vượt acquire timeout dù server trả headers nhanh, hãy kiểm tra lifecycle của `A`. Đừng áp phép thử này y nguyên lên HTTP/2 multiplex; một socket có thể có nhiều streams, nên giới hạn protocol/pool semantics trong test.

### 23.6. Dấu hiệu không chứng minh leak

`active=max, pending>0` chỉ là **triệu chứng**, có thể do origin chậm hoặc streaming hợp lệ. Để chứng minh leak:

- Chụp call stacks / outstanding request IDs nội bộ (được redaction).
- Xem events `connectionAcquired` vs `connectionReleased` hoặc stream completion.
- Xem bao nhiêu responses đã kết thúc nhưng permits/stream ownership còn.
- Dùng test close/cancel, so throughput trước/sau fix.

Không đóng/force-evict connection đang chứa dữ liệu chưa đọc chỉ để làm gauge active giảm, nếu điều đó gây lỗi business hoặc mất stream data.

## 24. Backpressure và kiểm soát memory khi queue tăng

### 24.1. Hàng chờ vô hạn có chi phí

Một `RequestTask` giữ body, JSON DTO, headers và tracing context có thể tốn hàng KB đến hàng MB. 20.000 queued tasks có thể làm heap pressure/GC tăng, kéo dài pause và khiến event loops trễ — một vòng phản hồi xấu.

```text
Traffic spike -> queue expands -> heap↑ / GC↑
  -> workers/loops slower -> service time↑
  -> queue expands further -> OOM / timeout storm
```

### 24.2. Backpressure là điều kiện end-to-end

Một bounded queue chỉ có ích nếu producer **thực sự tôn trọng** reject/defer signal. Nếu producer catch `RejectedExecutionException` rồi retry ngay trong tight loop, CPU sẽ tăng và queue vẫn bị overload. Với Reactor, `onBackpressureBuffer` không có hard bound nếu cấu hình unlimited; dùng capacity/overflow policy rõ và không biến drop thành silent data loss.

### 24.3. Đọc pagination

```text
HTTP page fetch -> decode -> validate -> persist
      |                    |
      v                    v
  Provider quota       DB sink capacity
```

Nếu persistence chậm, giảm số pages đang fetch hoặc đợi commit/checkpoint trước next cursor. Không phát vô hạn request chỉ vì HTTP transport có 32 connections. Nếu một page đã về nhưng không được persist, checkpoint phải giữ trạng thái đúng; reject/drop không được thành “sync completed”.

### 24.4. Bounded retries

Một HTTP attempt timeout có thể được requeued. Nếu mỗi failure sinh 3 retries và retries lại xếp vào queue đầu, queue age của business requests mới có thể tăng đột biến. Đo:

```text
attempts / logical operation
retries queued / initial requests queued
retry wait duration and jitter
backoff window
provider 429/503
queue oldest age by priority class
```

Đặt retry budget và fairness để một provider outage không làm mất toàn bộ worker capacity.

### 24.5. Drop policy phải gắn business semantics

- Noncritical telemetry: có thể drop sampled records theo policy.
- Paginated financial data: không được silently drop pages.
- Order/payment reservation: phải durable defer hoặc trả lỗi rõ, không fire-and-forget.
- Interactive GET: có thể fail fast khi SLO không thể đạt, đưa retry guidance.

Không chọn `onBackpressureDrop()`/`onBackpressureLatest()` chỉ để metrics trông ổn khi business yêu cầu xử lý mọi item.

## 25. Kiểm thử ThreadPoolExecutor saturation không cần network

### 25.1. JUnit: khi queue đầy, task tiếp theo bị từ chối

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class ExecutorSaturationTest {
    @Test
    void rejectsThirdTaskWithOneWorkerAndOneQueueSlot()
            throws Exception {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                1, 1, 0, TimeUnit.SECONDS,
                new ArrayBlockingQueue<>(1),
                new ThreadPoolExecutor.AbortPolicy());
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            executor.execute(() -> {
                started.countDown();
                try {
                    release.await();
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                }
            });
            assertTrue(started.await(1, TimeUnit.SECONDS));

            executor.execute(() -> {
                // This task cannot start while first worker is blocked.
            });

            assertEquals(1, executor.getActiveCount());
            assertEquals(1, executor.getQueue().size());
            assertThrows(RejectedExecutionException.class,
                    () -> executor.execute(() -> {}));
        } finally {
            release.countDown();
            executor.shutdownNow();
            assertTrue(executor.awaitTermination(
                    3, TimeUnit.SECONDS));
        }
    }
}
```

Test không chờ ngẫu nhiên bằng `sleep`, dùng latch để giữ worker đầu và queue capacity=1. Nó chứng minh local executor rejection, **không tạo bất kỳ HTTP request hoặc provider 429 nào**. Test snapshot `getActiveCount` có thể bị ảnh hưởng lịch scheduling nếu first worker bất ngờ bị interrupted/hoàn tất; latch và `finally` giới hạn độ bất định, nhưng CI cần timeout hợp lý.

### 25.2. Những assertions cần thêm với meter

Nếu executor đã bind Micrometer:

```text
executor.active ~= 1
executor.queue.size = 1
executor.rejected_total increments by 1
provider_http_429_total unchanged
http_attempts_total unchanged for rejected third task
```

Không chỉ kiểm `queue.size` và quên đo rejected task; gauge tại scrape có thể bỏ lỡ sự kiện, còn counter giúp phát hiện saturation ngắn.

### 25.3. Test queue wait bằng fake clock hoặc latch

Nếu bạn đo `enqueue → taskStart`:

1. Submit task A và giữ nó bằng latch.
2. Submit task B, ghi timestamp monotonic.
3. Xác minh B không được chạy trước khi thả A.
4. Thả A, B bắt đầu và timer ghi queue wait > 0.
5. Test task C bị reject, counter tăng mà queue wait timer không tự giả có một sample thành công.

Với code timing chính xác theo nanoseconds, sử dụng injectable clock/ticker nếu implementation cho phép; không assert fixed exact ms ở CI.

## 26. Kiểm thử HTTP connection pool starvation bằng server chậm

### 26.1. Test với HTTP/1.1 max pool = 1

Fixture:

```text
HTTP client: Apache HC5 classic OR Reactor Netty
Protocol:    HTTP/1.1, no multiplexing in this test
Pool max:    1
Pending cap: 1 (if transport supports)
Server:      loopback mock HTTP server

Request A:
  server receives headers, deliberately delays response 1s
  client holds the only connection

Request B:
  starts while A still pending
  cannot acquire a new connection

Expected metrics while blocked:
  leased/active ~= 1
  pending ~= 1
  pending wait duration grows
  if acquire timeout < server delay: B fails locally
  origin receives only A until permit becomes available
```

**Kiểm tra cấu hình thật:** Ở Apache HC5, cần giới hạn cả total và per-route. Ở Reactor Netty, cấu hình maxConnections/pendingAcquireTimeout. Nếu HTTP/2 được bật, một connection vẫn có thể mở nhiều streams; ép HTTP/1.1 hoặc chọn provider/test server không multiplex để test đúng ý.

### 26.2. Test lặp với server rất nhanh

Nếu A chỉ mất 10 ms, pool max=1 vẫn có thể đáp ứng throughput có giới hạn mà không pending lâu; kết luận “pool=1 luôn chậm” không đúng. Capacity phụ thuộc arrival rate, round-trip latency, connection reuse, HTTP protocol và workload. Test với các latency distributions: 10 ms, 100 ms, 2 giây và heavy-tail.

### 26.3. Test timeout phase

Chạy ba fixtures tách biệt:

| Fixture | Expected failure | Lý do |
| --- | --- | --- |
| Pool full, origin không được gọi | Acquire timeout | Local capacity |
| Pool available, TCP SYN không hoàn tất | Connect timeout | Network/connect |
| TCP/TLS thành công, server không trả response | Response timeout | Origin/proxy/read phase |

**Không** dùng chung một mock server bình thường để giả lập TCP SYN timeout, vì một HTTP server lắng nghe rồi ngủ trước headers là **response delay**, không phải network connect timeout. Với connect timeout cần network fixture phù hợp hoặc test proxy/firewall trong isolated environment.

### 26.4. Đo full response body lifecycle

Mock server trả headers sớm nhưng body 1 MiB theo từng chunk chậm; client dùng streaming handler:

```text
time_to_headers       = 50ms
body_transfer_time    = 5s
HTTP stream lifetime  = ~5s
consumer slow reading = extra delay
```

Đo connection/stream availability trong lúc consumer chưa xong. Nếu instrumentation chỉ dừng khi headers tới, không dùng timer đó làm full-body latency. Nếu cancel giữa chừng, test release/disposal trước khi request tiếp theo.

### 26.5. Test response leak có negative và positive variant

- **Negative:** cố tình không close body stream (chỉ trong isolated test) và xác minh pending/acquire timeout sau requests lặp lại.
- **Positive:** dùng try-with-resources/cancellation cleanup và xác minh pending trở về 0, request kế tiếp thành công.
- Với HTTP/2, đo in-flight stream and resource lifetime thay vì chỉ TCP sockets.

Không để negative test leak connections qua các test cases khác: đóng client/provider và server trong `finally`, mỗi test dùng fixture tách biệt.

## 27. Reactor Netty fault injection và event-loop test strategy

### 27.1. Không dùng VirtualTime để giả toàn bộ network

`StepVerifier.withVirtualTime` hữu ích cho Reactor `delay`, backoff và scheduler-level time, nhưng không tự làm TCP/DNS/HTTP server latency trở thành virtual time. Cần:

- **VirtualTime tests** cho scheduler/backoff/queue state được thiết kế có khả năng fake time.
- **MockWebServer/WireMock/embedded Reactor Netty server** cho wire-level latency, body streaming, 429/503, reset/cancel.
- **Live JVM profiling/JFR** để phân biệt event-loop blocked và CPU throttling.
- **Integration DB tests** nếu HTTP response processing còn liên quan JDBC/Hikari pool.

### 27.2. Một thử nghiệm tạo event-loop blocking có kiểm soát

Trong test isolated:

```text
Input: 100 concurrent WebClient GETs to mock fast server
Variant 1: each response map only small pure function
Variant 2: each response map Thread.sleep(100ms)
Observe:
  event-loop pending/lag
  per-request latency p95/p99
  throughput
  thread stacks and BlockHound (if supported)
```

**Không chạy blocking injection trên production**; nó làm chậm nhiều connections chung loop. Với event-loop blocking, một callback 100 ms có thể ảnh hưởng nhiều requests đang multiplex. Offload ở variant 3 bằng scheduler có giới hạn rồi so sánh: event-loop lag có thể giảm, nhưng executor queue tăng nếu capacity thiếu.

### 27.3. Test with Reactor ConnectionProvider metrics

Đề xuất test harness:

```text
ConnectionProvider.builder("test-provider")
    .maxConnections(1)
    .pendingAcquireMaxCount(1)
    .pendingAcquireTimeout(150ms)
    .metrics(true)

HttpClient:
    protocol HTTP/1.1
    connect to local delayed server

Request 1:
    subscribe; server blocks response
Request 2:
    subscribe while request 1 holds connection

Assertions:
    pending sample > 0 at least once
    second request fails acquire before response deadline
    no HTTP response/status for second request
    after release/cancel, pending -> 0 eventually
```

Test should use proper synchronization/latches to know request 1 has reached server and holds connection. A gauge may be momentary; collect samples/await an eventually condition with a bounded timeout. Micrometer global registries can leak between test cases if attached indiscriminately; register and remove test registry in fixture teardown, dispose `ConnectionProvider`/HttpClient/server correctly.

### 27.4. Test resource cleanup after `takeUntil`/cancel

Khi WebClient response trả một `Flux<DataBuffer>` dài:

1. Subscribe, nhận vài chunks.
2. Cancel/dispose subscription.
3. Đợi connection/stream release according to transport semantics.
4. Xác minh subsequent request thành công.
5. Kiểm tra không còn in-flight permit, app queue task hoặc DataBuffer reference bị giữ.

Nếu connection vẫn nằm trong pool dưới dạng **idle keep-alive**, đó là điều tốt; không assert mọi socket đóng sau cancel.

### 27.5. Test event-loop CPU throttling

Trong container test với CPU quota thấp và traffic giống nhau:

- Đo event-loop lag, JVM process CPU và container throttling.
- Đo p99 response latency và pending queues.
- So sánh với cùng workload trên CPU budget đủ.

Không đặt một test timing cực chính xác rồi chạy trên CI shared noisy host để kết luận regressions; dùng ranges và load profiles, kết hợp stress benchmark dedicated environment khi cần.

## 28. Kiểm thử HTTP attempts và retry amplification

### 28.1. Mock provider trả 503 rồi 200

```text
Logical operation: inventory.read(item=42)

Attempt 1: HTTP 503
Backoff:   200ms + jitter
Attempt 2: HTTP 200

Expected:
  logical_operations_total = 1
  http_attempts_total = 2
  http_retry_attempts_total = 1
  provider_503_total = 1
  logical_success_total = 1
```

Một `Timer` đặt quanh whole logical operation sẽ ghi một sample; timer đặt quanh connector attempt sẽ ghi hai samples. Không so latency của hai timers như cùng một population. Kiểm tra retry nằm ở application, HTTP library và proxy; mock server request count giúp phát hiện attempts ẩn.

### 28.2. Mock provider trả 429 Retry-After

```text
Attempt 1: HTTP 429, Retry-After: 30
Caller deadline remaining: 3s

Expected:
  - mark/defer operation according to policy
  - no retry within 3s
  - release HTTP connection/bulkhead
  - do not keep 30s timer in DB transaction
  - local queue wait/THROTTLED outcome tracked separately
```

Test này xác minh resource ownership lẫn retry semantics. Không xem `Retry-After` là pool acquire timeout, và không bắn lại cùng lúc hàng nghìn pending jobs khi cooldown kết thúc.

### 28.3. Local rejection không có HTTP attempt

Cho bulkhead max=1, queue=0:

1. Request A được nhận vào gate và giữ permit.
2. Request B bị local rejected.
3. Mock server chỉ thấy request A.
4. `local_bulkhead_rejected_total` tăng 1, `provider_http_429_total` giữ 0.
5. B không được tự retry ngay vô hạn; caller/job nhận capacity signal.

### 28.4. Correlate HTTP/2 streams

Với HTTP/2 test server hỗ trợ multiplex:

```text
client TCP connections observed = 1
in-flight request spans         = 20
server concurrent streams        = 20 (if supported by settings)
```

Không viết test assert `activeConnections == httpAttemptsInFlight`. Nếu transport không expose stream count, đo attempt-level gauge tại application/bulkhead và protocol version trên response; giữ kết luận rằng socket count không tương đương attempt concurrency.

## 29. Event-loop callback không được chặn bởi logging và metrics

### 29.1. Structured logging vẫn có thể block

```java
// Không thực hiện debug log nặng / synchronized I/O trong I/O callback.
logger.info("HTTP response {}", veryLargeResponseBody);
```

Serializing response bodies, hashing giant payloads hoặc synchronous log appenders có thể giữ event-loop thread, tăng latency và rò dữ liệu. Logging pipeline cũng là một queue có memory/overflow strategy; đo dropped logs khi có thể, không xem logs là an toàn mặc định.

### 29.2. Metric recording phải đủ rẻ

Một getter đơn giản/gauge là nhẹ; custom collector duyệt hàng triệu pending tasks, query DB hoặc lấy thread dump mỗi scrape có thể tự gây slowdown. Đừng biến `MeterRegistry` callback thành network call/IO blocking. Nếu cần expensive measurements (oldest durable queue age), chạy background sampler có cadence giới hạn rồi publish snapshot.

### 29.3. Trace propagation qua executor

Khi chuyển HTTP callback sang custom executor, tracing/span context có thể không tự được propagate. Dùng framework observation/context propagation phù hợp và test link giữa inbound operation, HTTP attempt và async processing. Không lấy sự vắng mặt của child span làm bằng chứng task không chạy; đó có thể là lỗi context propagation.

### 29.4. Sampling và tail-based tracing

Request chậm do queue có thể không được sample nếu head sampling thấp; tail sampling có thể giúp bắt traces lỗi/slow calls nếu hạ tầng hỗ trợ. Dù vậy metrics histogram vẫn là nguồn chính cho SLO toàn bộ population. Không gửi raw query/body làm span attribute để “tiện debug”.

### 29.5. Theo dõi chính instrumentation overhead

Khi bật network phase metrics hoặc high-resolution histograms:

- So sánh CPU/heap và throughput trước/sau.
- Đo cardinality/series count của Prometheus.
- Kiểm tra exporter queue/backpressure và retries.
- Không enable debug wire logs toàn bộ traffic ở production lâu dài.
- Disable/limit high-cardinality attributes bằng conventions hoặc filters.

Một hệ thống observability tốt phải **không làm hỏng hệ thống đang được quan sát**.

## 30. Hai mươi lăm phản mẫu trong quan sát HTTP client

### 30.1. Chỉ đo HTTP 200/500, không đo pool wait

**Sai:** HTTP status tốt nên client khỏe.  
**Sửa:** đo pending acquire, acquire timeouts, queue wait và connection/stream lifetime. Một request có thể chờ vài giây trước khi phát HTTP.

### 30.2. Tăng max connections khi thấy pending

**Sai:** pending>0 nghĩa pool quá nhỏ.  
**Sửa:** xác định origin latency, response leaks, HTTP/2 streams, executor lag và request concurrency; tăng pool có thể đẩy overload lên provider.

### 30.3. Coi active connections bằng in-flight HTTP requests

**Sai:** “Chỉ có 2 connections nên chỉ có 2 requests đang xử lý.”  
**Sửa:** HTTP/2 multiplex cho nhiều streams; đo request-level in-flight và protocol version riêng.

### 30.4. Đặt một pool riêng cho mỗi request

```java
// Anti-pattern: creating client/pool each call.
return HttpClient.newBuilder().build().send(request, handler);
```

**Sửa:** shared, named, lifecycle-managed client/pool; theo dõi connection reuse/TLS churn. Với JDK client, tạo mới mỗi lần có thể mất reuse; không suy exact number of sockets theo implementation.

### 30.5. Chỉ đo executor threads, không đo task queue

**Sai:** active=16/max=16 là đủ thông tin.  
**Sửa:** đo queued, oldest age/task wait, throughput và rejections; saturated threads có thể kéo dài queue tới nhiều phút.

### 30.6. Dùng `newFixedThreadPool` như bounded queue

**Sai:** 16 threads nghĩa chỉ có tối đa 16 tasks trong hệ thống.  
**Sửa:** fixed pool có thể giữ queue rất lớn. Dùng bounded `ThreadPoolExecutor`/admission + rejection/defer policy.

### 30.7. Chuyển blocking việc sang boundedElastic rồi coi đã xong

**Sai:** “Không block event loop nên không còn bottleneck.”  
**Sửa:** boundedElastic có giới hạn threads/queue; theo dõi queue wait và DB pool/CPU. Ưu tiên giảm blocking và dùng bounded concurrency.

### 30.8. Gọi JPA/JDBC trong WebClient `map`

**Sai:** Reactive HTTP client bảo đảm mọi callbacks nonblocking.  
**Sửa:** không chặn event loop; offload có kiểm soát hoặc dùng reactive database client, không kéo transaction qua HTTP.

### 30.9. Dùng `Thread.sleep` trên event loop

**Sai:** sleep 200 ms chỉ ảnh hưởng một request.  
**Sửa:** event loop phục vụ nhiều sockets; sử dụng nonblocking delays hoặc worker scheduling, đo lag và pending tasks.

### 30.10. Đo event-loop pending bằng executor.queue.size

**Sai:** Netty event loop là một `ThreadPoolExecutor` thông thường.  
**Sửa:** dùng Reactor Netty/Netty metrics hoặc safe event-loop lag probe phù hợp; tách loại queue.

### 30.11. Bật `metrics(true)` rồi tin mọi meter đã tồn tại

**Sai:** Mọi phiên bản Reactor Netty sẽ phát đủ tên meter trong mọi traffic path.  
**Sửa:** xác minh qua registry/exporter thực và version; một số meters chỉ sinh sau event, dependency hoặc recorder config.

### 30.12. Sử dụng raw URL làm metric tag

**Sai:** `uri="/orders/123?apiKey=..."`.  
**Sửa:** route templates và provider aliases; tránh series explosion, PII/secret leak.

### 30.13. Đếm local executor reject thành provider HTTP 429

**Sai:** Một rejection trước gửi được gán `status=429` của origin.  
**Sửa:** phân loại `LOCAL_EXECUTOR_REJECTED`/`LOCAL_BULKHEAD_REJECTED` và `PROVIDER_HTTP_429`, metric khác nhau.

### 30.14. Đo task wait bắt đầu từ lúc HTTP exchange

**Sai:** Đánh giá end-to-end latency chỉ từ `http.client.requests` dù job đã chờ queue 10 giây.  
**Sửa:** đo từ ingress/enqueue và transport attempts riêng; đừng quy queue time thành upstream response time.

### 30.15. Không close response body

**Sai:** Chỉ kiểm status rồi early return; response stream không có owner.  
**Sửa:** `try-with-resources`, reactive release/dispose/cancel và tests phát hiện pool starvation.

### 30.16. Release bulkhead permit khi mới nhận headers

**Sai:** Với streaming response, permit được giải phóng khi body còn đang đọc.  
**Sửa:** permit lifetime theo **toàn bộ attempt/body ownership**. Test slow body/cancel.

### 30.17. `maxRequestsPerHost` của OkHttp được coi là sync-call limit

**Sai:** Dispatcher async cap tự bảo vệ mọi `execute()` calls.  
**Sửa:** hiểu semantics Dispatcher per version; có application bulkhead nếu cần global cap.

### 30.18. Đợi Retry-After trong khi giữ connection

**Sai:** Giữ response open/bulkhead/JDBC transaction rồi `Thread.sleep(30000)`.  
**Sửa:** close/release resources, durable schedule retry sau cooldown, re-enter admission gate.

### 30.19. Coi pool acquire timeout là network connect timeout

**Sai:** Một task chưa lấy được pool lease nhưng báo “host không thể kết nối TCP”.  
**Sửa:** classify acquire phase và connect phase riêng, theo underlying exception/metrics.

### 30.20. Tin rằng HTTP response timer luôn đo full body

**Sai:** `time_to_headers=50ms` chứng minh download 5 GiB đã xong trong 50 ms.  
**Sửa:** đo full-body consumption, streaming lifecycle và bytes throughput.

### 30.21. Mọi retry ghi thành logical request mới

**Sai:** Job sync một item được retry 3 lần, dashboard báo 3 business requests.  
**Sửa:** logical operation và HTTP attempts là hai populations; measure attempts/operation.

### 30.22. Tăng queue cap để xóa rejection

**Sai:** Queue lớn vô hạn sẽ làm alert rejections=0 và được xem là khỏe.  
**Sửa:** đo oldest age và deadline breaches; queue quá lớn đẩy lỗi từ rejection sang latency/OOM.

### 30.23. Đọc gauge tại một tick rồi kết luận không có spike

**Sai:** Pending=0 lúc scrape nghĩa trong phút vừa qua không có pending.  
**Sửa:** thêm acquisition wait histograms, timeout/rejection counters, high-frequency sampled windows khi phù hợp.

### 30.24. Bật wire logging toàn bộ payload production

**Sai:** Ghi Authorization, query token, cookies và body để “điều tra pool”.  
**Sửa:** structured metric/span/trace với safe tags; dùng targeted debug có redaction/TTL và quyền truy cập phù hợp.

### 30.25. Không quan sát metric của instrumentation itself

**Sai:** Histogram/tag cardinality tăng không giới hạn, exporter quá tải gây GC/CPU, nhưng nhóm cho rằng logging miễn phí.  
**Sửa:** giám sát series count, registry/exporter memory, dropped telemetry và sampling/bucketing overhead.

## 31. Bài tập tình huống và đáp án định hướng

### A — Pool max=20, active=20, pending=100, provider nhanh

Provider báo p99 xử lý 60 ms, nhưng client p99 4 giây.

**Đáp án:** Nghi pool acquire wait/response lifecycle leak hoặc client-side backlog. Đo acquire p99, body close và event-loop lag; không quy trực tiếp lỗi cho provider.

### B — WebClient dùng HTTP/2, active connections=2, concurrent requests=100

Nhóm kết luận meter sai vì active phải là 100.

**Đáp án:** HTTP/2 multiplex streams. Connections là sockets/leases theo transport, requests là streams/attempts; phải đo protocol và in-flight attempts, không yêu cầu bằng nhau.

### C — Executor active=8/8, queued=500, HTTP pool idle=30

Origin vẫn khỏe nhưng service trễ 10 giây.

**Đáp án:** Nút thắt ở executor/CPU/blocking tasks trước khi dùng HTTP pool. Đo task queue wait, thread dump/CPU và rejections; không tăng HTTP connection pool.

### D — Event-loop pending và p99 cùng tăng

Trace cho thấy callback `map` gọi JPA repository.

**Đáp án:** Blocking DB work trên event-loop. Tách JPA sang bounded worker scheduler/đổi data access design, giới hạn concurrency và theo dõi cả DB pool; kiểm thử với BlockHound/JFR nếu tương thích.

### E — OkHttp `queuedCallsCount` = 0 nhưng requests vẫn chậm

Ứng dụng chủ yếu dùng synchronous `execute()`.

**Đáp án:** OkHttp Dispatcher queued count tập trung async calls; không đo mọi sync waits. Theo dõi executor/application queue và HTTP EventListener/network events, không kết luận không có hàng chờ.

### F — JDK HttpClient không có `getPoolStats()`

Một nhóm muốn phản chiếu private classes để lấy leased count.

**Đáp án:** JDK HttpClient không có public pool stats tương đương HC5. Dùng supported instrumentation, executor/attempt metrics, JFR/network/proxy telemetry hoặc transport khác nếu yêu cầu pool telemetry bắt buộc; tránh private reflection brittle.

### G — Tăng maxConnections từ 32 lên 256 làm 429 tăng

Client pool pending giảm nhưng provider trả nhiều quota errors hơn.

**Đáp án:** Pool không phải rate limiter; tăng outbound concurrency đẩy tải quá quota. Áp shared rate admission, bulkhead và retry budget; quay lại sizing phù hợp provider.

### H — Response stream bị bỏ quên

Service GET file lớn với `BodyHandlers.ofInputStream()`, parse được headers rồi không đọc/đóng.

**Đáp án:** Stream giữ resource; đóng stream theo lifecycle, đo body completion/cancellation và test pool max=1. Không coi headers received là request hoàn tất.

### I — Client p95=1s nhưng origin p95=50ms

Metric pool acquire p95=800ms.

**Đáp án:** Delay chủ yếu ở client waiting pool. Tìm active hold durations, concurrency/retries và response close; không tăng origin CPU.

### J — `connect.time` ít samples hơn attempts

Team nghĩ event callbacks mất data.

**Đáp án:** Keep-alive reuse bỏ qua DNS/TCP/TLS connection creation cho nhiều requests. Connect timing chỉ xuất hiện khi thực sự tạo connection; xác minh phiên bản/metrics recorder.

### K — Queue depth thấp nhưng oldest age=45s

Chỉ 7 tasks pending.

**Đáp án:** Có thể tasks bị starve/stuck; đo queue age, ownership/leases, priority scheduling và worker progress. Không dựa vào depth nhỏ để tuyên bố khỏe.

### L — Executor dùng CallerRunsPolicy và WebFlux chậm

Khi worker queue đầy, rejection khiến HTTP handler chạy blocking task trên caller thread.

**Đáp án:** CallerRuns có thể chặn event-loop/request thread, gây propagation latency. Dùng explicit local overload/reject/defer và bounded workers, test callback thread ownership.

### M — 429 sau nhiều retries

Logical jobs/s không đổi, attempts/s tăng từ 100 lên 320.

**Đáp án:** Retry amplification hoặc duplicate subscriptions; đo attempt/logical ratio, proxy retries, response causes và provider quota; dùng bounded retry/jitter.

### N — Loop pending tăng trong pod bị CPU throttling

Không thấy blocking JPA hay Thread.sleep.

**Đáp án:** CPU quota/container throttling/GC có thể gây lag. So CPU throttled time, GC pauses, event-loop backlog và load; không kết luận lỗi Netty chỉ từ một metric.

### O — HTTP 200 và latency thấp nhưng DB commit rất chậm

Người dùng thấy transaction response tổng 10 giây.

**Đáp án:** Tách HTTP attempt latency và downstream DB queue/Hikari/lock time; HTTP client không phải nơi chậm. Xem transaction có mở suốt HTTP không.

### P — Retry-After 30 giây nhưng response vẫn giữ mở

Code nhận 429 và sleep trong cùng `try` trước khi close body.

**Đáp án:** Close/release response trước chờ quota; schedule retry ngoài bulkhead/connection/DB transaction. Theo dõi active not released trong cooldown.

### Q — Số sockets không giảm khi WebClient cancel

Một HTTP/2 stream bị hủy, socket keep-alive vẫn ở pool.

**Đáp án:** Có thể bình thường: HTTP/2 connection vẫn dùng được. Kiểm tra in-flight stream/body/permit release, không buộc socket close sau mỗi cancel.

### R — Một timer có 1 sample, HTTP server nhận 3 requests

Ứng dụng gọi `retryWhen` nhưng chỉ instrument outer Mono.

**Đáp án:** Timer ngoài retry scope đo logical operation một lần; cần instrument per-attempt trong connector/network boundary và phân biệt retries.

### S — Queue size không vượt 100 nhưng users timeout

Executor bounded queue 100, tasks chờ 9 giây, caller SLA 2 giây.

**Đáp án:** Bounded không đồng nghĩa đáp ứng SLA; cần queue wait deadline, old-age alerts và admission/defer policy.

### T — API tải file 2 GiB báo HTTP time=40ms

Body stream chạy 5 phút.

**Đáp án:** Meter có thể dừng khi response headers tới; đo body bytes/full consumption và stream lifetime. Không xem timer đó là end-to-end download.

### U — HC5 `pending=0`, leased=max nhưng không lỗi

Workload đúng bằng pool capacity và không có queue.

**Đáp án:** Saturation chưa chắc tạo lỗi khi arrival rate ổn và services nhanh. Theo dõi headroom, p99, queue wait trong burst; không alert chỉ vì leased=max trong một tick.

### V — Probe event-loop lag tự gây CPU spike

Nhóm schedule một timer probe trên mỗi outbound request.

**Đáp án:** Instrumentation tạo overhead, có thể tự khiến lag tăng. Dùng built-in metric hoặc lightweight periodic probe theo event loop group với cadence giới hạn; đo overhead.

### W — Prometheus có hàng triệu time series theo URL

HTTP metric tag chứa `orderId` và signed query.

**Đáp án:** Dùng URI templates, provider/operation aliases, giới hạn status/error labels; cấm raw IDs/secrets trong telemetry, rà soát retention và quyền truy cập.

### X — Hikari pending cao cùng HTTP p99 cao

Service có `@Transactional` quanh RestClient call.

**Đáp án:** Kiểm tra connection/DB transaction hold trong network wait; tách DB transactions ngắn, HTTP ngoài, có saga/outbox nếu side effects quan trọng. Không chỉ tăng Hikari max.

### Y — Pool timeout nhưng retry rất nhanh

Pool cap=4, pending timeout=100ms; application retry 10 lần ngay, pending liên tục cao.

**Đáp án:** Local acquire timeout không phải provider lỗi; retry storm làm quá tải pool. Dùng bounded admission/queue and backoff/deadline, giảm concurrency, tìm origin/stream hold root cause.

## 32. Runbook thực hành: HTTP outbound p99 tăng đột ngột

### Bước 1 — Xác minh ảnh hưởng thực

Thu thập:

```text
affected service / provider alias / operation
customer-visible SLO impact
start time and deployment/change history
logical operations per second
attempts per operation and status distribution
timeouts, local rejections and cancellations
```

Không chỉ nhìn HTTP 5xx; nhiều vấn đề pool/queue làm caller timeout **trước khi có status từ provider**.

### Bước 2 — Khoanh vùng thời gian bị chờ

So sánh:

1. Application queue wait p95/p99.
2. Rate/bulkhead admission wait.
3. Connection pending-acquire p95/p99.
4. DNS/TCP/TLS creation times nếu có.
5. Origin TTFB/response latency.
6. Body transfer/stream completion.
7. JSON decode/validation.
8. DB/other downstream processing.

Nếu không có phase metrics, dùng known clocks/traces và network fixtures để kiểm tra giả thuyết, ghi rõ **uncertainty**. Không tự bịa một số “server processing time” từ client total duration.

### Bước 3 — Đọc bốn nhóm tài nguyên

| Nhóm | Cần nhìn |
| --- | --- |
| Connection pool | active, idle, pending, max, lease wait/timeout |
| Thread/executor pool | active/max, queue depth/age, task duration, rejected |
| Event loop | pending tasks, lag, CPU/GC/throttling, blocked stacks |
| Business/backpressure queues | oldest age, class fairness, backlog growth, dropped/deferred |

Đặt cùng thời gian/instance để tránh so metric pool instance A với HTTP latency instance B rồi kết luận sai.

### Bước 4 — Tìm nguyên nhân gốc

- **Origin p99 tăng trước?** Có thể dependency slowdown.
- **Pool active max, body completions không giảm?** Kiểm tra streams/leaks.
- **Executor task wait tăng trước pool pending?** Có thể executor bottleneck.
- **Event-loop lag tăng đồng thời blocking traces?** Chuyển heavy/blocking work ra khỏi loop.
- **Retry ratio tăng trước queue?** Giảm retries, rate-limit/half-open.
- **Connection churn và TLS p99 tăng?** Kiểm tra client lifecycle, keep-alive/proxy.
- **JDBC pool pending tăng?** Kiểm tra transaction giữ DB resources trong HTTP wait.

### Bước 5 — Giảm tải an toàn trước khi tuning

Mitigation tùy business:

- Giảm concurrent outbound attempts/bulkhead.
- Tạm hoãn background/full-sync jobs có thể defer.
- Giảm retry attempts, tăng backoff/jitter và tôn trọng Retry-After.
- Duy trì bounded admission, fail fast/defer jobs vượt deadline.
- Cắt bớt response buffering/fan-out không cần thiết.
- Mở circuit breaker một cách có policy cho transient dependency failure.
- Đảm bảo stream/cancel cleanup.

**Không** kill DB transactions hàng loạt, drop critical outbox jobs hoặc replay payment POSTs với key mới chỉ để giải tỏa queue. Mọi operation outcome unknown cần reconciliation.

### Bước 6 — Kiểm chứng sau mitigation

```text
acquire p95/p99 decreases
pending queue shrinks and oldest age falls
executor rejection/lag decreases
attempts per logical operation returns toward baseline
provider 429/503 rate decreases
logical operation SLO recovers
critical jobs remain durable and complete/reconcile
```

Đừng tuyên bố đã giải quyết chỉ vì pool pending=0 nếu request rate cũng giảm xuống gần 0 hoặc toàn bộ jobs đang bị drop.

### Bước 7 — Sửa triệt để và viết regression tests

Ghi root cause, tầng chịu trách nhiệm, changes/thresholds, reproducer dưới fault injection và phạm vi SLA. Thêm dashboard panels và test cho connection leak, executor queue, event-loop blocking hoặc retry storm đúng nguyên nhân thực, không chỉ nâng một config chung.

## 33. Checklist production observability cho HTTP client

### Identity, ownership và taxonomy

- [ ] Mỗi outbound client/connection provider có **tên ổn định**.
- [ ] Biết mỗi operation là logical call hay HTTP attempt, retry được đếm thế nào.
- [ ] Có route templates, provider aliases và outcome/reason codes low-cardinality.
- [ ] Không ghi raw URI query, signed URLs, Authorization, Cookie, token, PII vào metrics/traces.
- [ ] Meter được phát một lần từ đúng owner; không đếm trùng giữa SDK, proxy và wrapper.
- [ ] Metrics có unit hợp lý (seconds, bytes, counts) và documentation cho từng timer start/end.

### Connection pool

- [ ] Đo active/leased, idle/available, max, total và pending **nếu transport hỗ trợ**.
- [ ] Biết difference giữa pool acquire, network connect, TLS và response timeouts.
- [ ] Có acquire wait histogram và acquire timeout/rejection count khi có khả năng instrument.
- [ ] Pool capacity/route limits phù hợp traffic và provider concurrency.
- [ ] HTTP/1.1, HTTP/2 (và HTTP/3 nếu dùng) được phân biệt trong phân tích.
- [ ] Không nhầm socket/connection count với in-flight HTTP/2 streams.
- [ ] Theo dõi connection creation/closure/churn, TLS handshake cost và keep-alive reuse.
- [ ] Tracing/test chứng minh response bodies được consume/close/cancel đúng lifecycle.
- [ ] HTTP client/provider được reuse, lifecycle shutdown/dispose được quản lý.

### Thread pool và executor

- [ ] Executor của blocking HTTP/client callbacks được xác định tên/owner rõ.
- [ ] Đo active/max/core, task queue depth, queue wait, task duration và rejections.
- [ ] Bounded queue/executor được sử dụng ở các producer cần bảo vệ memory.
- [ ] Hiểu max threads không nhất thiết được dùng trước khi queue đầy.
- [ ] Rejected tasks có policy local overload/defer; không được gán nhầm provider 429.
- [ ] CallerRunsPolicy không vô tình block event-loop.
- [ ] Không tạo executor mới mỗi request; shutdown khi application lifecycle kết thúc.
- [ ] Executor metrics đọc từ object **thực sự thực thi tasks**, không phải một wrapper không được sử dụng.

### Event loop và reactive clients

- [ ] Nếu dùng Reactor Netty/WebClient, có event-loop backlog/lag diagnostics phù hợp version.
- [ ] Không đặt blocking JPA, `Thread.sleep`, `Future.get`, synchronous file/logging I/O trên event-loop.
- [ ] Không dùng custom metrics probes có tần suất gây overhead.
- [ ] Theo dõi container CPU throttling, JVM GC và direct memory khi loop latency tăng.
- [ ] Khi offload blocking work, đo scheduler/executor queue và capacity mới.
- [ ] HTTP retry/duplicate subscriptions tạo đúng attempt metrics.
- [ ] Reactive cancellation/`DataBuffer` disposal được test.
- [ ] Không nhầm `Flux.flatMap(concurrency)` với global provider concurrency cap.

### Hàng chờ, deadline, backpressure

- [ ] Mỗi pending queue có capacity rõ, owner và overflow policy.
- [ ] Đo depth và **oldest age/queue wait distribution**, không chỉ snapshots.
- [ ] Application queue, rate limit queue, bulkhead wait và connection pending được phân biệt.
- [ ] Local rejects/timeout được phân biệt với upstream status.
- [ ] Một overall deadline được truyền xuyên queue, retries và body processing.
- [ ] Retry-After/backoff không giữ DB transaction, HTTP connection hoặc bulkhead permit vô ích.
- [ ] Không drop critical jobs/pages silently; deferred work có durable owner nếu cần.
- [ ] Có fairness/reserved capacity giữa interactive và background jobs.
- [ ] Queueing metrics đi cùng throughput, completed jobs và SLO.

### Spring/JDK/Apache/OkHttp

- [ ] Spring RestClient/WebClient builders thực sự nhận Observation/Micrometer customizers.
- [ ] Apache HC5 manager là shared object và `PoolStats` thuộc đúng client/route.
- [ ] OkHttp Dispatcher queued metric được hiểu là async queue, không đại diện mọi sync calls.
- [ ] OkHttp pool `connectionCount` không bị coi là số requests in flight.
- [ ] JDK HttpClient không bị giả định có public per-instance `getPoolStats`.
- [ ] JDK sendAsync timer có boundary body handler/full-stream phù hợp.
- [ ] Reactor Netty metrics names và availability đã được kiểm tra trên runtime version.
- [ ] Không dùng private reflection/undocumented internals để làm production SLO source.

### Dashboard, alerts và tests

- [ ] Dashboard chung operation latency, attempts, pool, executor, event loop và app queues.
- [ ] Có alert compound signals liên quan user SLO và queue/pool saturation.
- [ ] Histogram buckets phù hợp SLO, có cân nhắc chi phí/cardinality.
- [ ] Đo metrics exporter overhead, dropped observations và series count.
- [ ] Test executor queue full/rejection bằng latch, không rely random sleep.
- [ ] Test pool max=1 + delayed HTTP/1.1 response để xác minh pending/acquire timeout.
- [ ] Test slow-body và cancel release, phân biệt headers time và full completion.
- [ ] Test HTTP/2 streams nhiều hơn sockets, không assert active sockets=inflight requests.
- [ ] Test 503→200 attempts/operation, 429 Retry-After và local reject không tạo HTTP attempt.
- [ ] Test event-loop blocking/offload ở isolated environment, kèm CPU/GC/throttle telemetry.
- [ ] Có runbook cho pool saturation, leak, slow origin, executor backlog, event-loop stall và retry storm.

## 34. Lưu đồ quyết định khi phát hiện latency cao

```mermaid
flowchart TD
    A["Outbound operation p95/p99 tăng"] --> B{"Application/executor queue wait tăng?"}
    B -- "Có" --> C["Kiểm tra worker active/max, tasks, rejections và CPU/DB"]
    B -- "Không" --> D{"HTTP pool pending acquire tăng?"}
    D -- "Có" --> E{"Active/leased sát max?"}
    E -- "Có" --> F{"Origin TTFB/body chậm hoặc unclosed streams?"}
    F -- "Có" --> G["Kiểm tra origin latency, body ownership, cancel và retry"]
    F -- "Không" --> H["Kiểm tra HTTP/2 stream limits, pool sizing, client config"]
    E -- "Không" --> I["Kiểm tra connect/TLS failures, provider metrics và pool lifecycle"]
    D -- "Không" --> J{"Event-loop lag/pending tăng?"}
    J -- "Có" --> K["Thread dumps/JFR: blocking callback, CPU throttling, GC"]
    J -- "Không" --> L{"Network/origin TTFB hoặc response body chậm?"}
    L -- "Có" --> M["Timeout, rate limiter, provider error + network telemetry"]
    L -- "Không" --> N["Kiểm tra decode/DB/sink, unobserved queue và missing spans"]
    C --> O["Mitigate có giới hạn + đo lại operation SLO"]
    G --> O
    H --> O
    I --> O
    K --> O
    M --> O
    N --> O
```

Lưu đồ này là **công cụ định hướng**, không thay phân tích đồng thời nhiều bottlenecks. Ví dụ event-loop stall có thể **gây** connection pending tăng; trong tình huống đó cả hai nhánh cùng đúng. Luôn kiểm tra thứ tự thời gian và so signal từ nhiều instances, không chỉ một gauge.

### 34.1. Năm câu hỏi code review

1. **Metric này đo gì thật?** Connections, streams, in-flight attempts, threads, tasks hay queue jobs?
2. **Giai đoạn nào được tính trong timer?** Enqueue, acquire, headers, full body hay business commit?
3. **Nếu request bị reject/cancel/timeout trước khi gửi, metric nào ghi nhận?**
4. **Nếu có HTTP/2, retries, streaming hoặc proxy, assumptions có còn đúng không?**
5. **Khi tín hiệu xấu, runbook giúp phân biệt pool leak, origin slow, event-loop blocking và executor backlog ra sao?**

## 35. Kết luận

**Theo dõi connection pool, thread pool, event loop và hàng chờ** là cách xác định **request đang đợi tài nguyên nào**, thay vì quy mọi latency cho mạng hoặc origin. Trong HTTP client Java/Spring, các lớp này không đồng nghĩa: Apache HC5 có pool lease/pending metrics, OkHttp có Dispatcher và ConnectionPool theo semantics riêng, JDK HttpClient không có public per-instance pool stats API tương tự, còn Reactor Netty có ConnectionProvider và event-loop metrics khi được cấu hình/bổ sung runtime phù hợp.

Một mô hình quan sát hữu ích:

```text
Business operation created
   -> application queue wait
   -> rate / bulkhead admission
   -> HTTP pool acquire wait
   -> DNS / TCP / TLS / proxy
   -> outbound HTTP attempt / protocol streams
   -> response headers and complete body
   -> decode / validate / persist
   -> operation completes, fails, cancels or defers
```

Trên mỗi giai đoạn cần hiểu **loại resource, duration và queue**, ownership, timeout, cancellation và metric scope. HTTP/2 cho phép nhiều streams trên một connection, nên socket count không đo trực tiếp request concurrency. Với WebClient, nonblocking I/O chỉ hiệu quả khi callbacks không chặn event loop và các scheduler/queues downstream cũng hữu hạn. Với streaming, response nhận headers không có nghĩa body đã được consume/release. Với retries, một logical operation có thể tạo nhiều HTTP attempts và làm quota/pool pressure tăng.

**Nguyên tắc vận hành cuối:** trước khi tăng pool hoặc threads, đo đúng tầng và so queue wait, active/max, event-loop lag, actual origin latency và operation SLO; xác nhận nguyên nhân bằng delayed-network tests, executor saturation tests và resource cleanup tests. Dùng metrics low-cardinality, tracing có redaction và runbook có action rõ. Hệ thống đáng tin không chỉ có HTTP status thành công, mà còn **biết request đang chờ ở đâu, khi nào phải từ chối/hoãn an toàn và tài nguyên có được giải phóng đúng hạn hay không**.
