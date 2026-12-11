# Pool acquire timeout, thiếu thread và event loop bị chặn

## 1. Tình huống sự cố: HTTP client timeout dù downstream vẫn trả nhanh

Một dịch vụ `OrderIntegration` dùng Spring WebClient để gọi API thanh toán. Sau đợt tăng tải, dashboard có ba dấu hiệu cùng lúc:

```text
reactor.netty.internal.shaded.reactor.pool.PoolAcquireTimeoutException:
  Pool#acquire(Duration) has been pending for more than the configured timeout

reactor.netty.connection.provider.pending.connections: 0 → 120
reactor.netty.eventloop.pending.tasks: 0 → 650
```

Trong thread dump, một số `reactor-http-nio-*` threads đang đứng ở lời gọi đọc file/DB hoặc `Thread.sleep()`. Đồng thời request từ phía người dùng bắt đầu bị timeout dù phía đối tác báo p95 latency vẫn thấp.

Ba cách giải thích nghe hợp lý nhưng không thể coi như một:

- **Pool acquisition timeout:** request không thuê được connection/HTTP stream từ pool trong thời gian được phép. Nó *có thể chưa gửi HTTP request*.
- **Thiếu thread hoặc executor starvation:** tác vụ cần thread để tiến tiếp nhưng mọi worker đều bận, chờ hoặc bị block. HTTP client có thể không được gọi hoặc callback không được xử lý kịp.
- **Event loop bị chặn:** một Netty event-loop thread không quay lại xử lý network events vì thực hiện blocking work hoặc tính toán dài. Các connections đã tồn tại có thể bị chậm đồng loạt; pending acquires đôi khi là **hậu quả** của I/O không được đọc/giải phóng kịp.

Nếu on-call chỉ tăng `maxConnections` từ 20 lên 200, tải đồng thời dồn sang đối tác, file descriptors và CPU có thể tăng, trong khi event loop vẫn bị chặn. Nếu chỉ tăng `responseTimeout`, queue chờ thêm lâu nhưng không có thêm năng lực xử lý. Cần tìm **nút thắt gốc**, không điều chỉnh một con số tùy tiện.

Bài thuộc chương **Vận hành và sự cố**, module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy từ URI, method, header, response, authentication, timeout, retry, pooling và quan sát; thực hành Java 17 JDK HttpClient, Spring RestClient/WebClient và kiểm thử điều kiện mạng bất thường. Chủ đề trực tiếp là **Pool acquire timeout, thiếu thread và event loop bị chặn**.

### Mục tiêu sau bài

Người học có thể:

1. Phân biệt pool lease/acquire, TCP connect, TLS handshake, response timeout, upstream error và application deadline.
2. Giải thích quan hệ giữa số connections active/idle/pending, giới hạn queue, thời gian giữ connection và throughput.
3. Dùng `ConnectionProvider` của Reactor Netty đặt `maxConnections`, `pendingAcquireTimeout`, `pendingAcquireMaxCount` và đo metrics đúng.
4. Phân biệt thread-per-request trong ứng dụng blocking với event-loop/nonblocking model, hiểu chuyện gì xảy ra khi gọi `block()`, JDBC/blocking I/O hoặc `Thread.sleep()` trên Netty event loop.
5. Sử dụng `boundedElastic` và thiết kế gateway reactive để đưa blocking work ra khỏi event loop *có giới hạn*, không chỉ chuyển tắc nghẽn sang queue khác.
6. Chẩn đoán Apache HttpClient 5 connection-lease timeout, OkHttp Dispatcher saturation và JDK HttpClient executor starvation mà không đánh đồng APIs.
7. Nhận diện response body chưa đọc/đóng, streaming lâu, cancel không cleanup, nested calls, retry storm, CPU throttling và HTTP/2 streams.
8. Xây runbook theo các tầng: **business operation → executor → pool → network → downstream → body disposal**.
9. Viết integration tests tạo pending acquire và event-loop blocking có kiểm soát, assert signals bằng metrics và bounded timeouts.
10. Đưa ra biện pháp giảm tải an toàn, quan sát số liệu trước/sau và tránh “fix” bằng unlimited queues hay connection storms.

**Phạm vi minh họa:** Java 17, Spring Framework 6.x, Spring Boot 3.x, Reactor Core 3.x, Reactor Netty 1.2/1.3 theo dependency thực tế, Apache HttpClient 5 classic, OkHttp 4/5 và JUnit 5. Cấu hình/API là ví dụ, phải đối chiếu minor version và connection provider đang chạy thật. Các tên miền `example.invalid` chỉ phục vụ tài liệu.

## 2. Request phải qua nhiều hàng đợi trước khi nhận HTTP response

```mermaid
flowchart TD
    A["Business operation arrives"] --> B["App executor / servlet worker / reactive subscriber"]
    B --> C["Bulkhead or RateLimiter permits"]
    C --> D["HTTP client connection pool acquire"]
    D --> E{"Reusable connection or capacity?"}
    E -->|Idle connection| G["Use pooled connection"]
    E -->|Capacity available| F["DNS + TCP + TLS"]
    F --> G
    E -->|No capacity| Q["Pending acquire queue"]
    Q -->|Released in time| G
    Q -->|Timeout/queue full| X["Acquire failure; HTTP may not be sent"]
    G --> H["Request headers/body write"]
    H --> I["Upstream processing"]
    I --> J["Response headers/body read"]
    J --> K["Decode / validate / release connection"]
    K --> L["Business result and final metrics"]
```

Ở một request cụ thể, **thứ tự DNS/connect/pool chờ có thể khác** tùy client/backend, proxy, HTTP/2 multiplexing và connection reuse; sơ đồ là mô hình suy luận, không là trace bắt buộc. Một request được phục vụ từ cache ứng dụng có thể không chạm network; một HTTP/2 connection có thể chứa nhiều streams.

Ba hàng đợi thường bị đánh đồng:

| Hàng đợi/tài nguyên | Chờ cái gì? | Ví dụ signal |
|---|---|---|
| **Application executor queue** | Thread/capacity để chạy code | `activeThreads=max`, `queueSize↑`, `RejectedExecutionException` |
| **HTTP connection pool pending queue** | Connection/stream permit từ HTTP client | `pending.connections↑`, pool acquire timeout |
| **Downstream/proxy queue** | Capacity ở partner, gateway, DB phía khác | HTTP 429/503/504, server latency |
| **Reactor scheduler queue** | Worker trên `boundedElastic`/custom Scheduler | Task queue↑, scheduler saturation |
| **Event-loop task queue** | Netty event loop được quay lại xử lý events | `reactor.netty.eventloop.pending.tasks↑` |
| **OS network backlog / SYN queue** | TCP connect/listener | Connect timeout/refused, SYN retransmits |

**Không** tăng một queue vì queue khác đã đầy. Đầu tiên xác định **task đang chờ để thực hiện bước nào**.

## 3. Pool connection là giới hạn năng lực, không chỉ là cache sockets

Một pool có:
- **Active connections**: đã được cấp phát/acquired và đang sử dụng.
- **Idle connections**: socket có thể tái sử dụng.
- **Total connections**: active + idle theo định nghĩa metric/client.
- **Max connections**: giới hạn connections của provider/pool (có thể per remote address).
- **Pending acquires**: callers đang chờ một connection/stream chưa được cấp.
- **Max pending**: queue capacity.
- **Acquire timeout**: chờ lâu nhất trước khi thất bại.
- **Connection idle/lifetime**: tuổi thọ cho tái sử dụng, không phải HTTP request duration.

Các counters/gauges có thể có sampling race. Trong hệ HTTP/2, một physical connection có nhiều **logical streams**, nên active connections không bằng concurrent HTTP requests. Pool semantics còn khác giữa Reactor Netty, Apache Classic, JDK và OkHttp; phải đọc metrics có đúng đơn vị.

### 3.1. Khi nào pool acquire fail?

Ví dụ provider có:

```text
maxConnections          = 10
pendingAcquireMaxCount  = 20
pendingAcquireTimeout   = 300 ms
```

Nếu 10 connections đã busy, caller thứ 11 có thể chờ; tới 20 acquisitions có thể nằm pending queue. Call tiếp theo có thể **bị từ chối sớm vì pending queue full**. Một caller pending quá 300ms có thể **bị timeout dù đối tác chưa nhận HTTP request đó**. Những failure paths này khác connect timeout vì chưa chắc đã mở socket mới.

### 3.2. Connection có thể bị giữ lâu dù response headers đã về

Các ví dụ:
- Streaming body chưa được đọc hết hoặc không cancel/dispose đúng.
- Custom `exchange()`/low-level response handling quên consume/release body.
- Blocking code đứng giữa body chunks, áp ngược backpressure.
- Server gửi chunked body rất chậm; pool connection thuộc một request lâu dài.
- WebSocket/SSE/long polling cố ý giữ kết nối dài.
- Client quên đóng `InputStream` hoặc `CloseableHttpResponse`.
- Response body bị buffering vì downstream consumer quá chậm.

**Acquire timeout chỉ là triệu chứng:** connection không quay về pool đủ nhanh; cần tìm vì sao **hold time** tăng.

## 4. Ba dấu hiệu chính: sự khác nhau quyết định hướng xử lý

| Dấu hiệu | Dữ liệu thường thấy | Chẩn đoán ban đầu | Không nên làm ngay |
|---|---|---|---|
| Pool acquire timeout | active≈max, idle≈0, pending↑, pending time↑ | Nhiều callers chờ lease | Tăng max connections 10× |
| Pending queue full | pending≈maxPending; new callers fail fast | Concurrency admission vượt queue | Đặt pending=-1 |
| Connect timeout | active có thể thấp, new dial thất bại | TCP/TLS/network/backlog | Tăng lease timeout |
| Response/read timeout | connections đã acquired, body/headers chậm | Upstream/chậm đọc/IO stall | Đổ tại DNS |
| Event loop blocked | Netty threads trong blocking stacks; pending tasks↑; nhiều channels chậm | Nonblocking IO loop bị chiếm | Tăng socket pool |
| Servlet thread pool exhausted | request workers bận đợi HTTP/JDBC, accept backlog↑ | Blocking concurrency limit | Chỉ tăng Netty event loops |
| Executor rejected/saturated | Active=max, queue=max, rejected↑ | Không có worker capacity | Đặt unbounded task queue |
| FD/port exhaustion | `Too many open files`, connect failures | OS resource capacity | Tăng connections |
| HTTP/2 stream contention | Few TCP sockets nhưng stream pending↑ | Max concurrent streams / multiplexing | Giả định 1 socket = 1 request |
| Upstream rate limiting | HTTP 429/503 tăng, attempt count↑ | Downstream quota/capacity | Retry vô hạn |

### 4.1. Lỗi local resource không tự là HTTP 503

Nếu request bị từ chối trước network do pool/executor, **không có HTTP response từ đối tác**. Metric có thể ghi `error_type=pool_acquire_timeout` và `http.status=none`, operation outcome `failed_dependency`/`local_capacity_rejected` theo hợp đồng. Chỉ ghi HTTP 503 nếu một server/gateway thực sự trả HTTP 503.

### 4.2. Pool acquire time không phải TCP connect time

**Acquire:** chờ một slot/connection từ pool. **Connect:** mở TCP socket mới tới remote IP/port, có thể kéo theo DNS/TLS. Một `pendingAcquireTimeout(250ms)` không thay `connectTimeout(2s)`; hai budgets áp ở các phase khác nhau.

## 5. Nhận diện exception mà không dựa thông báo chữ nguyên văn

Tùy phiên bản Reactor Netty và reactor-pool:
- `PoolAcquireTimeoutException` hoặc `TimeoutException` có ngữ nghĩa pending acquire vượt thời gian.
- `PoolAcquirePendingLimitException` hoặc một pool rejection exception mang nghĩa pending queue vượt số lượng.
- `PrematureCloseException` với root cause connect timeout khi mở quá nhiều connections.
- `RejectedExecutionException` khi executor/scheduler từ chối tác vụ.
- `IllegalStateException` kiểu `block()/blockFirst()/blockLast() are blocking, which is not supported in thread ...` trên NonBlocking scheduler thread.
- `BlockHound BlockingOperationError` nếu bật công cụ phát hiện blocking operations.
- `WebClientRequestException` của Spring thường **bọc** transport/pool/connect failure.
- `ResourceAccessException` của RestClient có thể bọc Apache lease/connect/response failures.
- `OutOfMemoryError`, `Too many open files`, `unable to create native thread` có thể là resource limits; phải điều tra riêng.

**Đừng assert nguyên văn exception message** vì internal shaded packages/wording thay theo release. Tốt nhất kiểm **typed cause chain**, vị trí fail trong stack, HTTP request count ở stub, pool metrics cùng thời điểm.

### 5.1. HTTP status error vs lease failure

`WebClientResponseException.ServiceUnavailable` là HTTP 503 **có response**; pool acquire exception thường nằm trong `WebClientRequestException` **không có HTTP response**. Nếu dashboard gộp hai nhóm thành “503”, nhân viên vận hành có thể bật retry làm pool càng nghẽn.

### 5.2. Exception trong một callback không chứng minh callback đang chạy trên event loop

Một stack trace bắt nguồn từ WebClient không tự có nghĩa method hiện tại chạy trên `reactor-http-nio-*`. Reactor operators có thể thay Scheduler bằng `publishOn`/`subscribeOn`; xác định **thread name và stack tại thời điểm bị chặn**, không chỉ tên library.

## 6. Cơ chế gây ra cascade: từ upstream chậm tới nghẽn cả client

```mermaid
flowchart TD
    A["Partner p99 latency rises"] --> B["Each response holds connection longer"]
    B --> C["Active connections hit max"]
    C --> D["Pool pending acquires grow"]
    D --> E["Acquire timeouts/rejections"]
    E --> F["Client retries immediately"]
    F --> G["More attempts + more pending pressure"]
    G --> C
    C --> H["Business operation latency p99 rises"]
    H --> I["Caller cancels or timeout"]
    I --> J{"Response/connection cleanup correct?"}
    J -->|Yes| K["Capacity may recover after drain"]
    J -->|No| L["Connections held longer; leakage"]
    L --> C
```

Event-loop blocking tạo một vòng lặp tương tự: callback không đọc/write body kịp → connection hold tăng → pending tăng → retries tăng → càng nhiều callbacks/đối tượng chờ. Vì vậy **pool acquire timeout có thể là hậu quả của upstream latency, slow consumers, event-loop blocking, leak hoặc quota**, không chỉ do `maxConnections` quá nhỏ.

## 7. Little's Law: định lượng trước khi tăng pool

Ở trạng thái tương đối ổn định:

\[
L = \lambda W,
\]

với `L` là số operations/requests đồng thời trung bình, `λ` throughput (requests/s) và `W` thời gian lưu trong hệ thống (s). **Phải dùng cùng scope**:
- `λ_http × W_http_acquired` xấp xỉ số in-use HTTP exchanges/streams.
- `λ_business × W_business` xấp xỉ số business operations in-flight.
- `λ_attempt × W_attempt` cho attempts, không lấy business latency của operation nhân attempt throughput rồi gọi là network concurrency.

### 7.1. Ví dụ một HTTP/1.1 pool bị thiếu capacity

Giả sử:
- 10 connections, mỗi connection xử lý **1 HTTP/1.1 response đang giữ connection tại một thời điểm**.
- Connection hold time trung bình 200ms (0,2s), không có HTTP/2.
- Nhu cầu vào là 80 requests/s đến cùng pool.

Năng lực lý tưởng tối đa theo bình quân xấp xỉ:

\[
\mu_{\text{pool}} \approx \frac{10}{0.2} = 50 \text{ requests/s}.
\]

Tải đến 80 > 50 requests/s, queue có xu hướng tăng nếu không có admission control. Một queue chứa tối đa 20 pending requests có thể đầy rất nhanh khi backlog tăng ~30 requests/s **trong mô hình lý tưởng đơn giản**; thời gian thực phụ thuộc burst, service-time distribution, retry, cancellations và scheduler fairness.

Nếu hold time giảm còn 100ms với cùng 10 connections, năng lực lý tưởng trở thành 100 requests/s; khi đó bottleneck có thể biến mất **mà không tăng số sockets**. Trái lại, tăng pool lên 20 có thể phát 80 concurrent requests tới upstream yếu và làm W tăng thêm.

### 7.2. Mẫu số của số kết nối phụ thuộc protocol

HTTP/2 cho phép nhiều streams trên một connection, nhưng server quảng bá `SETTINGS_MAX_CONCURRENT_STREAMS` và client/provider có giới hạn stream riêng. Do đó công thức `connections / holdTime` chỉ hợp với mô hình HTTP/1.x non-multiplexed đang nêu, **không được áp nguyên xi cho HTTP/2**.

### 7.3. Latency tail và burst còn quan trọng hơn average

Chỉ lấy p50 100ms để chọn pool có thể bỏ qua p99 10s do một số requests chậm; khi load burst đến, các connections bị chiếm lâu và pending queue tăng mạnh. Cần load test theo throughput/burst và **actual hold-time distribution**, không chỉ average round-trip.

## 8. Phân biệt năm timeout quan trọng trước khi điều chỉnh

| Timeout | Bắt đầu ở đâu? | Kết thúc ở đâu? | Không bảo đảm |
|---|---|---|---|
| **Pool acquire/connection lease** | Khi xin connection/stream | Được lease hoặc hết hạn | Không giới hạn TCP connect/body time |
| **Connect** | Khi bắt đầu mở TCP connection | TCP established / kết nối fail | Không giới hạn pool queue |
| **TLS handshake** | Bắt đầu negotiate TLS | Handshake thành công/thất bại | Không bảo vệ HTTP body mãi |
| **Response/read** | Chờ nhận response theo transport semantics | Response data/chunks/timeout | Không giới hạn toàn business operation |
| **Overall operation deadline** | Lệnh business bắt đầu | Thành công/final error/cancel | Không tự bảo đảm remote side effect chưa commit |

Các phases có thể có quan hệ phụ thuộc và timeout implementations khác nhau. Ví dụ đặt mỗi attempt response timeout 5s rồi retry 3 lần kèm backoff thì operation có thể vượt 15s nếu không có **overall deadline**. Pool acquire timeout 250ms mà operation có deadline 200ms cũng vô nghĩa nếu client không hủy pending acquire khi caller đã hết budget.

### 8.1. Timeout chỉ là failure mode, không giải quyết capacity

Tăng `pendingAcquireTimeout` có thể giảm số “acquire timeout” tức thời nhưng khiến người dùng **đợi lâu hơn**, tăng in-flight memory và cuối cùng gặp caller deadline. Timeout tốt cần đủ chẩn đoán queueing nhưng vẫn ngắn hơn remaining business deadline.

### 8.2. Thời gian ở queue không phải upstream latency

Nếu request đợi 800ms trong pool, sau đó server trả response trong 100ms, operation đã tiêu ~900ms chưa kể decode/backoff. Báo `upstream_response_time=900ms` làm bạn điều tra nhầm partner. Instrument **pool pending wait** riêng với **transport response** và **end-to-end business duration**.

## 9. Tại sao “active=max” chưa đủ kết luận pool quá nhỏ?

`active=max` chỉ cho biết tại thời điểm mẫu tất cả connections được acquired. Tình trạng có thể:
1. Tải legitimate vượt capacity thiết kế.
2. Upstream phản hồi chậm khiến hold time tăng.
3. Application đọc body rất chậm do backpressure/CPU.
4. Response không được close/dispose.
5. Một vài streaming requests chiếm quá nhiều slots.
6. Requests retry đồng loạt tạo peak amplification.
7. Reactor event loop bị block nên cả I/O và release đều chậm.
8. Proxy/network/TLS stalls kéo dài hold time.
9. HTTP/2 stream limits thay đổi admission behavior.
10. Pool bị phân mảnh do tạo quá nhiều client instances/providers khác nhau.

Muốn phân biệt, cần **active, idle, pending, pending duration, response/body duration, error/timeout distribution, executor/event-loop health và outbound request rate** trong cùng cửa sổ.

### 9.1. Đơn vị và scope của metrics

Các gauge là instant snapshots, có thể dao động và không khớp count counters qua cửa sổ. Pool metrics thường có labels `id`, `name`, `remote.address`, tùy version; nếu có quá nhiều remote addresses từ untrusted input, cardinality có thể bùng nổ. **Không** sử dụng raw URL query/tenant ID làm metric labels.

## 10. Reactor Netty ConnectionProvider: cấu hình bounded pool có chủ đích

Reactor Netty hỗ trợ `ConnectionProvider.builder(name)` để đặt pool policy. Ví dụ **Spring WebClient trên Reactor Netty** với cấu hình tường minh:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
    ConnectionProvider.builder("billing-outbound")
        .maxConnections(20)
        .pendingAcquireMaxCount(40)
        .pendingAcquireTimeout(Duration.ofMillis(500))
        .maxIdleTime(Duration.ofSeconds(20))
        .maxLifeTime(Duration.ofMinutes(2))
        .metrics(true)
        .build();

HttpClient transport = HttpClient.create(provider)
    .responseTimeout(Duration.ofSeconds(3));

WebClient billing = WebClient.builder()
    .baseUrl("https://billing.partner.example.invalid")
    .clientConnector(
        new ReactorClientHttpConnector(transport))
    .build();
```

Các số là **minh họa học tập**; lựa chọn thực tế phải dựa latency/concurrency, partner quota, TLS/HTTP protocol, CPU/FD capacity, SLO và test tải. Cấu hình `maxConnections` quản lý connections của pool/provider theo key/remote endpoint; không đồng nghĩa mọi destination của service chỉ được tổng cộng 20 sockets. Đặt policy theo đúng client/connection provider.

### 10.1. Thông số cần hiểu đúng

- `maxConnections(20)`: upper bound TCP connections theo policy pool; không phải HTTP request concurrency tuyệt đối với HTTP/2.
- `pendingAcquireMaxCount(40)`: số acquisitions chờ tối đa; đặt `-1` cho không giới hạn có thể làm backlog/memory vô hạn và không nên là fix incident.
- `pendingAcquireTimeout(500ms)`: thời gian chờ thuê connection/stream, không thay connect timeout.
- `maxIdleTime`: thời gian idle trước khi connection eligible để đóng.
- `maxLifeTime`: giới hạn tuổi connection, hỗ trợ rotation/draining nhưng không tự cắt ngay mọi in-flight request.
- `metrics(true)`: bật tích hợp metrics; muốn export Prometheus cần phù hợp Micrometer registry/handlers ở runtime.
- `responseTimeout`: transport response timeout theo client semantics, không bao business deadline hay pool pending wait.

Theo tài liệu Reactor Netty, các defaults có thể phụ thuộc processor count/version; không hardcode một giá trị default rồi áp cho mọi môi trường. Kiểm **effective provider và config** trên deployment thật, kể cả Spring Boot/Netty resource auto-configuration.

### 10.2. Không dùng một pool cho hai chính sách trust khác nhau

Nếu hai partners có credentials, proxy/TLS/egress hoặc concurrency budgets khác nhau, dùng cấu hình client/provider phù hợp và tách metrics/owners. Tuy nhiên **không tạo WebClient + ConnectionProvider mới mỗi request**: làm mất pooling, tăng sockets/TLS handshakes, leaks và khó giới hạn tổng tài nguyên.

### 10.3. Lifecycle cleanup

`provider.disposeLater()` trả một `Mono`; chỉ gọi mà không subscribe/block trong lifecycle owner có thể chưa hoàn thành cleanup, trong khi `dispose()` kích hoạt disposal. Với Spring, quản lý provider qua bean lifecycle/shared resources đúng; **không dispose global Reactor Netty HttpResources khi các WebClient khác còn dùng**.

Tài liệu: [Reactor Netty connection pool](https://projectreactor.io/docs/netty/release/reference/tcp-client.html#_connection_pool), [HTTP client](https://projectreactor.io/docs/netty/release/reference/http-client.html).

## 11. Reactor Netty: đo active, idle, pending và event-loop task backlog

Theo Reactor Netty observability reference, các metrics thường có:

| Tên metric Micrometer | Loại | Câu hỏi trả lời |
|---|---|---|
| `reactor.netty.connection.provider.total.connections` | Gauge | Pool có bao nhiêu connections? |
| `reactor.netty.connection.provider.active.connections` | Gauge | Bao nhiêu connections đang acquired? |
| `reactor.netty.connection.provider.idle.connections` | Gauge | Bao nhiêu connections đang idle? |
| `reactor.netty.connection.provider.max.connections` | Gauge | Giới hạn tối đa của pool? |
| `reactor.netty.connection.provider.pending.connections` | Gauge | Bao nhiêu acquisitions còn chờ? |
| `reactor.netty.connection.provider.max.pending.connections` | Gauge | Pending limit hiện tại? |
| `reactor.netty.connection.provider.pending.connections.time` | Timer | Thời gian chờ acquire đã được quan sát? |
| `reactor.netty.connection.provider.connections.lifetime` | Timer | Tuổi thọ connection? |
| `reactor.netty.eventloop.pending.tasks` | Gauge | Có bao nhiêu tasks đang đợi Netty event loop? |
| `reactor.netty.connection.provider.pending.streams.time` | Timer | HTTP/2 pending stream time nếu protocol/instrumentation hỗ trợ? |

Tên/labels/bộ metric khả dụng cần kiểm theo **version, provider, enabled instrumentation và exporter**. `metrics(true)` trên connection provider cho pool signals, nhưng không có nghĩa mọi loại metric event-loop/HTTP2 tự động được export trong mọi Spring Boot deployment. Một số metric labels như `remote.address` có thể tạo cardinality lớn nếu cho arbitrary hosts; giới hạn partner destinations và đặt metric tags có chủ đích.

### 11.1. Bốn mẫu quan sát và diễn giải

| Active | Idle | Pending | Event loop pending tasks | Giả thuyết mạnh |
|---|---|---|---|---|
| Gần max | ~0 | Cao | Thấp | Pool thiếu capacity, response hold hoặc upstream chậm |
| Gần max | ~0 | Cao | Cao | Event-loop starvation có thể làm connection không giải phóng |
| Thấp | Cao | Cao | Cao/không | Kiểm pool fragmentation, stream limit, queue/sampling race, connector config |
| Thấp | Cao | Thấp | Cao | Event loop CPU/blocking hoặc server-side task load, chưa chắc pool |
| Thấp | Thấp | Thấp | Thấp | Xem DNS/connect/TLS/upstream/application layer khác |

**Không suy root cause từ một gauge**. Kiểm đồng thời request concurrency, response body completion, pending wait distribution, CPU, executor stacks và error types.

### 11.2. Bật metrics trên đúng provider

Nếu ứng dụng tạo provider `billing-outbound` nhưng WebClient thực tế dùng global `HttpClient.create()` ở một bean khác, dashboard của `billing-outbound` có thể trống dù ứng dụng đang timeout. Xác minh `ReactorClientHttpConnector` đang nhận **transport instance** tạo từ provider; kiểm bean lifecycle và auto-configuration. Tránh đặt `metrics(true)` ở provider không được dùng rồi kết luận pool khỏe.

### 11.3. Metrics clock/scrape window

Gauge được scrape mỗi 15–30s có thể bỏ lỡ burst 2s. Cần timer/histogram pending-acquire latency, counter error/rejection và correlation tới load-test event timeline. Một metric snapshot `pending=0` sau khi timeout hàng loạt **không** chứng minh queue chưa từng đầy.

## 12. HTTP/2: số streams mới là capacity quan trọng

HTTP/1.1 thường giữ mỗi connection phục vụ một in-flight request tại một thời điểm (không xét pipelining ít dùng). HTTP/2 multiplex nhiều streams trên cùng một TCP/TLS connection, với server-advertised `SETTINGS_MAX_CONCURRENT_STREAMS` và client limits.

```text
HTTP/1.1:
  pool = 10 sockets
  ~10 in-flight responses at a time

HTTP/2:
  pool = 2 sockets
  possibly many in-flight streams per socket
  subject to peer/client stream quotas and flow control
```

Không lấy 2 active HTTP/2 connections và kết luận chỉ có 2 requests đồng thời. Nếu pending stream wait tăng, còn TCP connections vẫn ít, bottleneck có thể là **stream concurrency**, không phải thiếu sockets theo HTTP/1.1 model.

### 12.1. HTTP/2 flow control và slow readers

Một consumer không đọc response body kịp có thể làm stream flow-control window cạn, kéo dài stream lifetime. Trong một connection multiplexed, resource usage và backpressure có thể ảnh hưởng các streams khác. Kiểm Netty HTTP2 metrics/frames/channel handler trong environment được cấp quyền, không chỉ pool socket counters.

### 12.2. Protocol negotiation không mặc định HTTP/2

HTTPS client có thể kết thúc với HTTP/1.1 hoặc HTTP/2 tùy ALPN/TLS/connector config, proxy và server. Xem **actual negotiated protocol** (client response version hoặc wire-level observation), không đưa công thức HTTP/2 vào HTTP/1.1 deployment vì “WebClient hỗ trợ HTTP/2”.

## 13. Event loop hoạt động như thế nào?

Reactor Netty dùng event loops để nhận và xử lý I/O events, không tạo một thread mới cho mỗi HTTP request. Số event-loop threads thường hạn chế, phụ thuộc configuration/runtime CPU. Một event loop phải xử lý events của **nhiều channels**; vì thế 300ms blocking work trên một event loop có thể làm nhiều connections trên loop đó trễ cùng lúc.

### 13.1. Blocking code nguy hiểm trong event loop

Ví dụ sai:

```java
WebClient client = WebClient.builder().build();

Mono<String> wrong = client.get()
    .uri("https://partner.example.invalid/v1/items")
    .retrieve()
    .bodyToMono(String.class)
    .map(body -> {
        try {
            Thread.sleep(200); // Cố ý chặn event loop: sai.
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                "Interrupted while blocking event loop", e);
        }
        return expensiveParse(body);
    });
```

Đây là **chống mẫu có xử lý InterruptedException**, không phải code để triển khai; `expensiveParse` là hàm ứng dụng giả định. `map` sau WebClient có thể chạy trên Netty event-loop thread nếu chưa có scheduler boundary, nên sleep/JDBC/file/network sync tại đây chiếm loop. `expensiveParse` nếu CPU-bound dài cũng có thể làm loop mất responsiveness dù không dùng blocking syscall.

### 13.2. Một số tác nhân chặn phổ biến

- `Mono.block()`/`Flux.blockFirst()` trong reactive handler.
- JDBC/JPA repository blocking từ `map`/`flatMap` callback chạy trên Netty loop.
- `Thread.sleep()`, synchronized lock contention, `Future.get()` hoặc `CountDownLatch.await()`.
- Reading files qua blocking `InputStream`/`Files.readAllBytes` trên loop.
- Password hashing/compression lớn hoặc JSON parser xử lý payload cực lớn trong event loop.
- Blocking OAuth token retrieval hoặc synchronous secrets/config fetch trong filter.
- Synchronous logger appender/remote logging network call/blocking disk write.
- Big GC pauses/CPU throttling làm loop không được scheduling kịp (không nhất thiết do một call block).
- Một custom WebClient `ExchangeFilterFunction` gọi blocking service, dù body pipeline bên ngoài reactive.

### 13.3. Dấu hiệu cần khẳng định bằng evidence

- Thread names `reactor-http-nio-*` / Netty event-loop group, stack đang trong `Thread.sleep`/JDBC/lock wait.
- `reactor.netty.eventloop.pending.tasks` tăng.
- Event-loop task execution latency (nếu được instrument) tăng.
- Response read/write stalls trên nhiều independent channels.
- Pool active/pending tăng thứ cấp vì bodies không complete.
- BlockHound test phát hiện blocking method khi cấu hình phù hợp.
- CPU saturation/throttling hoặc long GC pause là giả thuyết thay thế; không kết luận “blocking call” nếu thread dumps cho thấy vòng loop chạy CPU-bound.

## 14. Reactor có thể chủ động từ chối block() trên NonBlocking threads

Project Reactor đánh dấu một số scheduler threads là `NonBlocking`. Khi gọi blocking terminal operator như `Mono.block()` trên thread đó, framework có thể ném `IllegalStateException` kiểu:

```text
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
```

Đây là **cơ chế bảo vệ**, không phải lỗi HTTP status hay pool limit. Không catch lỗi rồi retry HTTP. Thay thiết kế để trả `Mono`/`Flux` và compose asynchronous operations. Đừng “sửa” bằng cách đổi thread name hoặc tắt detection.

### 14.1. Kiểm current thread để chẩn đoán, không dùng làm business policy

```java
boolean nonBlocking =
    reactor.core.scheduler.Schedulers
        .isInNonBlockingThread();

String threadName =
    Thread.currentThread().getName();
```

Dùng ở test/diagnostic nội bộ; đừng log raw business URL/credentials. Không phụ thuộc prefix thread name cố định vì LoopResources và custom scheduler có thể đổi naming. `isInNonBlockingThread()` phản ánh marker Reactor, không chứng minh **mọi** blocking operation trên mọi thread sẽ bị tự động chặn.

### 14.2. Không phải mọi blocking call đều ném exception ngay

`Thread.sleep`, JDBC driver blocking, lock wait hoặc filesystem I/O có thể vẫn chặn event loop mà không qua `Mono.block()`, do đó không ném Reactor `IllegalStateException`. Để phát hiện thêm có thể dùng BlockHound trong **test environment**, thread dumps/JFR và metrics. BlockHound không bảo đảm phát hiện tất cả loại CPU-bound hay vendor native blocking.

## 15. WebFlux handler: compose nonblocking end-to-end

**Sai:**

```java
@GetMapping("/price/{id}")
public PriceDto getPrice(@PathVariable String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class)
        .block(); // Chặn reactor-http-nio thread trong WebFlux.
}
```

**Đúng hơn:**

```java
@GetMapping("/price/{id}")
public Mono<PriceDto> getPrice(@PathVariable String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class);
}
```

`webClient` là bean đã có base URL, timeout, TLS, auth, retry policy đúng; `PriceDto` là DTO ứng dụng. Spring WebFlux subscribe/reactive response writing đúng lifecycle; không cần user code gọi `block()`. **Không** đổi một API MVC controller sang `Mono` máy móc nếu toàn stack/application contract là blocking; chọn một mô hình thực thi nhất quán.

### 15.1. Tránh subscribe thủ công trong request handler

Chống mẫu:

```java
webClient.get().uri("/v1/prices/42")
    .retrieve().bodyToMono(String.class)
    .subscribe(value -> saveToDatabase(value));

return Mono.just("accepted");
```

Request handler trả accepted khi background subscription còn chạy, mất error propagation/cancellation, dễ leak và ghi sai outcome. Muốn fire-and-forget thật cần **durable queue/outbox** có lifecycle, supervision, retry/idempotency và metrics riêng. Nếu kết quả thuộc cùng request, compose vào returned publisher.

## 16. Khi phải gọi thư viện blocking: offload trên boundedElastic

Một legacy JDBC/SDK sync có thể không có API nonblocking. Trong WebFlux, bao blocking work bằng `Mono.fromCallable(...)` rồi `subscribeOn(Schedulers.boundedElastic())`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customerFromBlockingDb(String id) {
    return Mono.fromCallable(
            () -> jdbcCustomerRepository.findById(id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

`jdbcCustomerRepository` là repository blocking do app định nghĩa. `fromCallable` trì hoãn execution tới lúc subscribe; `subscribeOn` đưa subscription/source execution sang boundedElastic, giảm khả năng chặn Netty event loop.

### 16.1. Kết hợp WebClient và JDBC không chặn event loop

```java
Mono<OrderResult> createOrder(String id) {
    return webClient.get()
        .uri("/v1/prices/{id}", id)
        .retrieve()
        .bodyToMono(PriceDto.class)
        .flatMap(price ->
            Mono.fromCallable(() ->
                    blockingOrderRepository
                        .saveFromPrice(id, price))
                .subscribeOn(Schedulers.boundedElastic())
        );
}
```

`blockingOrderRepository` cần transaction/timeout/idempotency đúng; `PriceDto`/`OrderResult` là types ứng dụng. Offload **đúng đoạn blocking** và trả Mono để cancellation/error propagate. Nếu downstream lưu order có side effects, client cancellation không đảm bảo DB transaction rollback hoặc remote POST không commit; cần durable workflow policy.

### 16.2. boundedElastic không vô hạn

`Schedulers.boundedElastic()` có **giới hạn số worker threads và số queued tasks**. Nó bảo vệ event loop bằng cách **chuyển blocking work sang một bounded pool**, nhưng nếu JDBC chậm/threads bận, boundedElastic queue vẫn tăng và operation latency/p99 vẫn xấu. Không bọc mọi CPU-bound stage hoặc network client sync trong boundedElastic mà coi là giải quyết tận gốc; cần giới hạn concurrency và monitoring.

### 16.3. subscribeOn vs publishOn

- `subscribeOn(scheduler)` ảnh hưởng nơi source subscription/request được thực thi, phù hợp offload `Mono.fromCallable` blocking source.
- `publishOn(scheduler)` chuyển execution của **downstream operators kể từ vị trí đó**, phù hợp tách một stage xử lý CPU/blocking có kiểm soát.
- Trong chain nhiều `publishOn`/`subscribeOn`, vị trí cụ thể quyết định thread; hãy test actual thread context và đừng áp quy tắc “mọi callback sau WebClient luôn Netty loop”.

Ví dụ:

```java
return webClient.get()
    .uri("/v1/items")
    .retrieve()
    .bodyToFlux(ItemDto.class)
    .publishOn(Schedulers.boundedElastic())
    .map(item -> blockingTransform(item));
```

Mẫu này có thể offload `blockingTransform`, nhưng nếu Flux lớn, prefetch/queue và concurrent operations có thể tiêu nhiều bộ nhớ. Thường tốt hơn tách API blocking thành callable ngắn + concurrency limit, hoặc thay bằng async driver. `blockingTransform` là method ứng dụng, không phải thư viện.

## 17. Đừng tạo một scheduler/executor mới cho mỗi request

Sai:

```java
// Chống mẫu: gọi mỗi HTTP request.
Scheduler scheduler =
    Schedulers.newBoundedElastic(20, 100, "temp");

return Mono.fromCallable(this::blockingCall)
    .subscribeOn(scheduler);
```

Nếu không dispose, mỗi request có thể tạo workers/threads và resource leaks; dù dispose, lifecycle per-request gây chi phí cao. **Tạo shared bounded Scheduler/Executor theo application service/adapter** (một bean), kiểm ownership và dispose khi ứng dụng đóng. Nếu dùng scheduler singleton từ Reactor, không dispose global scheduler mà nhiều components còn dùng.

### 17.1. Cấu hình dedicated scheduler cho legacy adapter

```java
@Bean(destroyMethod = "dispose")
Scheduler legacyIoScheduler() {
    return Schedulers.newBoundedElastic(
        16,      // max number of backing threads
        200,     // max queued tasks per backing thread
        "legacy-io");
}
```

Lưu ý `maxTaskQueuedPerThread` tính trên **mỗi backing thread** theo Reactor API, không phải total queue=200. Tổng backlog có thể nhiều lần con số này; đặt bổ sung Bulkhead/RateLimiter ở application level nếu partner quota thấp. Các số 16/200 chỉ minh họa; đo actual duration, operation load, DB pool và timeout budget. Nếu method gọi JPA/JDBC cũng dùng connection pool, việc tạo 16 threads không làm DB pool có thêm 16 connections.

### 17.2. CPU-bound tasks nên có chiến lược khác

Parsing/crypto/compression rất nặng không nhất thiết là **blocking I/O**, nhưng vẫn chiếm event loop quá lâu. Cân nhắc `Schedulers.parallel()` hoặc dedicated bounded CPU executor theo CPU quota, đo CPU usage/throttling và size of payload. Không dùng `parallel()` cho JDBC/blocking I/O để không chiếm CPU workers.

## 18. Một response body không tiêu thụ hết có thể giữ connection

Cơ chế khác nhau theo HTTP client và API, nhưng nguyên tắc chung: **response body lifecycle gắn với khả năng tái sử dụng hoặc giải phóng connection**.

### 18.1. WebClient retrieve + bodyToMono thường quản lý lifecycle

```java
Mono<PriceDto> price = webClient.get()
    .uri("/v1/prices/42")
    .retrieve()
    .bodyToMono(PriceDto.class);
```

WebClient biết cách decode body và giải phóng resources theo subscriber completion/cancellation theo contract. Điều này **không có nghĩa** application được bỏ qua cleanup khi dùng low-level APIs.

### 18.2. exchangeToMono giúp quản lý body branches

```java
Mono<PriceDto> result = webClient.get()
    .uri("/v1/prices/42")
    .exchangeToMono(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToMono(PriceDto.class);
        }

        return response.createException()
            .flatMap(Mono::error);
    });
```

Spring WebClient `exchangeToMono` có lifecycle release behavior cho body không được consumer lấy sau khi returned publisher kết thúc. Không dùng `ClientResponse` giữ lại rồi đọc body ở một subscriber khác sau khi callback đã hoàn tất. Trong `exchangeToFlux` cần xử lý streaming/cancellation đúng; test với actual transport.

### 18.3. Low-level DataBuffer phải được quản lý

Nếu dùng `DataBuffer` trực tiếp, Netty pooled buffers có thể yêu cầu `DataBufferUtils.release(...)` khi application sở hữu buffer bị bỏ/không tiêu thụ. Đừng release một buffer mà codec khác vẫn sở hữu hoặc đọc sau release; tuân đúng Spring DataBuffer ownership. Với streaming cancellation, áp `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` khi operator có thể discard và bạn chịu trách nhiệm buffer lifecycle. Test leak detection/pool active về baseline, không chỉ assert response status.

### 18.4. SSE/long-lived streams không nên chung budget với short calls

Nếu một SSE/WebSocket/long polling stream giữ resource lâu, tách connection provider/pool hoặc concurrency budget với short-lived REST calls khi architecture yêu cầu. Một pool của 20 connections bị 20 streams chiếm trong vài phút làm các GET ngắn pending, dù partner khỏe và event loop không block.

## 19. Response timeout, timeout operator và cancel: đừng nghĩ tương đương

Trong Reactor:
- `HttpClient.responseTimeout(...)` là transport timeout theo Netty semantics.
- `Mono.timeout(Duration)` là **operator-level timeout** kể từ subscription tới event mong đợi theo vị trí operator.
- `pendingAcquireTimeout` là thời gian chờ pool.
- Overall business deadline phải bao toàn transaction nếu policy yêu cầu.

```java
Mono<PriceDto> operation = webClient.get()
    .uri("/v1/prices/{id}", id)
    .retrieve()
    .bodyToMono(PriceDto.class)
    .timeout(Duration.ofSeconds(2));
```

Nếu đây là một GET hoàn chỉnh như trên, timeout operator sẽ hủy subscription khi quá 2s không có item/completion phù hợp, có thể xảy ra **khi đang chờ pool acquire**, chưa gửi network. Phân loại operator timeout khác pool timeout bằng source/cause/metrics. Với `Flux` nhiều items, `timeout` có semantics cho gap giữa events tùy overload; không gọi nó universal “2s download deadline” khi cần tổng thời lượng streaming.

### 19.1. Khi caller cancel trong pending acquire

Một cancellation đúng nên remove pending acquisition hoặc ngăn nó sử dụng network resource sau khi caller không còn cần. Nhưng cancellation có race với pool allocation/HTTP send. Test:
- Pending queue giảm sau cancel.
- Không còn leaked active connections.
- Không ghi HTTP request “sent” khi stub chưa thấy request.
- Nếu request đã gửi, không khẳng định remote side effect chưa xảy ra.
- Final operation outcome là `cancelled`/`timed_out` theo contract.

### 19.2. RetryWhen có thể khuếch đại sự cố pool

`retryWhen(Retry.backoff(2,...))` cho tối đa **hai retries thêm**, không phải hai attempts tổng. Nếu source fail do pool pending timeout, retry ngay có thể đưa chính request trở lại queue đang quá tải. Chỉ retry transient network/upstream exceptions khi còn deadline, có jitter/budget và không tăng tải vượt khả năng.

## 20. Kết hợp concurrency control và pool sizing

Trước khi điều chỉnh `maxConnections`, phải trả lời:
- Upstream giới hạn concurrent requests và QPS thế nào?
- Client chủ yếu HTTP/1.1 hay HTTP/2?
- Hold-time p50/p95/p99 theo endpoint?
- Service có fan-out hoặc retries chồng tầng không?
- Inbound concurrency và maximum outstanding operations?
- Pool is shared by which downstreams/tenants?
- RateLimiter/Bulkhead có áp ở operation level hay attempt level?
- CPU, threads, file descriptors, ephemeral ports có còn capacity?
- Có streaming/SSE dùng cùng pool không?
- Có pending queue ở app executor trước HTTP client không?

### 20.1. Một bounded admission policy

```text
Caller concurrency limit / Bulkhead
          ↓
HTTP client pending queue, bounded
          ↓
Pool connections or HTTP/2 streams
          ↓
Upstream quota/latency
```

Phải chọn giới hạn giữa các layers **có phối hợp**, tránh ba queue độc lập mỗi cái chứa 10.000 tasks dẫn tới timeout dây chuyền. Có thể chủ động fail-fast hoặc trả 429/503 từ **application server** khi upstream capacity không đủ theo contract; điều này khác “nhận HTTP 503 từ đối tác”.

### 20.2. Queue càng dài, p99 càng tệ

Tăng pendingAcquireMaxCount từ 40 lên 4.000 không tạo thêm sockets/streams hay CPU; chỉ giữ thêm 3.960 callers trong memory với cơ hội vượt deadline. **Bounded queue + backpressure/rate limiting + early rejection** thường an toàn hơn “unbounded pending=-1”.

## 21. Apache HttpClient 5 Classic: connection lease timeout khác connect timeout

Nếu Spring RestClient/RestTemplate dùng `HttpComponentsClientHttpRequestFactory`, underlying Apache HttpClient 5 Classic có `PoolingHttpClientConnectionManager`. Đây là **blocking HTTP transport**, pool quản lý connections tổng và theo route; khi tất cả slots đang sử dụng, caller có thể chờ lease.

### 21.1. Cấu hình minh họa Apache HC5

```java
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.core5.util.Timeout;

PoolingHttpClientConnectionManager manager =
    PoolingHttpClientConnectionManagerBuilder.create()
        .setMaxConnTotal(100)
        .setMaxConnPerRoute(20)
        .setDefaultConnectionConfig(
            ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofSeconds(2))
                .build())
        .build();

RequestConfig requests = RequestConfig.custom()
    .setConnectionRequestTimeout(
        Timeout.ofMilliseconds(400))
    .setResponseTimeout(Timeout.ofSeconds(3))
    .build();

CloseableHttpClient apache =
    HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requests)
        .build();
```

Với Spring Framework 6.x:

```java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient partner = RestClient.builder()
    .requestFactory(
        new HttpComponentsClientHttpRequestFactory(apache))
    .baseUrl("https://partner.example.invalid")
    .build();
```

**Lưu ý:**
- `setMaxConnTotal(100)` giới hạn tổng across routes.
- `setMaxConnPerRoute(20)` giới hạn mỗi route; **100 total không có nghĩa một partner được 100 slots**.
- `setConnectionRequestTimeout(400ms)` là **thời gian xin connection từ manager**; quá hạn có thể báo connection-request/lease timeout.
- `ConnectionConfig#setConnectTimeout` giới hạn connect khi tạo socket mới; `RequestConfig#setResponseTimeout` kiểm thời gian chờ response theo HC5 transport semantics.
- Nếu manager dùng shared/default route config, proxy route có thể làm key khác host string; kiểm `HttpRoute` thật.
- Không tự động dùng `HttpClientBuilder.setConnectionManagerShared(true)` trừ khi đã xác định lifecycle owner.
- `CloseableHttpClient` và manager cần được đóng ở bean application shutdown; đừng tạo và quên chúng mỗi request.

Theo Apache HttpClient 5.6 docs, `RequestConfig.Builder.setConnectTimeout` bị deprecated; hãy cấu hình connect timeout ở `ConnectionConfig.Builder` trong version phù hợp. Đọc [Apache HttpClient 5 connection management](https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html) và [RequestConfig.Builder](https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html).

### 21.2. Đo pool manager ở Apache Classic

`PoolingHttpClientConnectionManager` có `getTotalStats()` và `getStats(HttpRoute)` trả `PoolStats` với các khái niệm leased, available, pending, max. Metric publisher có thể dùng gauges bounded theo **approved route/partner alias**, không đưa raw arbitrary hostname/url.

Ví dụ logic giám sát:

```java
PoolStats total = manager.getTotalStats();

int leased = total.getLeased();
int available = total.getAvailable();
int pending = total.getPending();
int max = total.getMax();
```

`PoolStats` từ `org.apache.hc.core5.pool.PoolStats`. Snapshot không bảo đảm atomic across all stats và không cho biết ai giữ connection lâu. Ghép với thread dump, response close patterns, total request rate và request duration.

### 21.3. Thời gian chờ connection có thể tiêu hết servlet thread

Với blocking Apache HC5, request từ Spring MVC/worker thread chờ connection lease **chiếm thread đang gọi**. Nếu 200 servlet threads đều chờ lease của pool 20 route slots, hệ thống có thể vừa báo lease timeout vừa thiếu server request threads. Không chỉ tăng Tomcat maxThreads; đo caller concurrency và upstream response hold.

## 22. Apache response body chưa đọc/đóng làm giữ lease

Ở API thấp của Apache Classic, nếu application giữ `CloseableHttpResponse` mà không consume/close body đúng, connection có thể không về pool tái sử dụng. Cách an toàn hơn là **response handler** đóng lifecycle theo library contract:

```java
ClassicHttpRequest req =
    new HttpGet(
        "https://partner.example.invalid/v1/health");

String body = apache.execute(req, response -> {
    int status = response.getCode();

    if (status != 200) {
        throw new IllegalStateException(
            "Partner response not successful");
    }

    HttpEntity entity = response.getEntity();
    return entity == null
        ? ""
        : EntityUtils.toString(entity);
});
```

`ClassicHttpRequest`, `HttpGet`, `HttpEntity`, `EntityUtils` cần imports Apache HttpComponents 5; `apache.execute(request, responseHandler)` theo HC5 Classic API giúp quản lý response lifecycle. Đây là ví dụ **bounded small body**; đối với file lớn không dùng `EntityUtils.toString` để nạp tất cả vào heap, mà stream với try-with-resources/consume trong callback có giới hạn.

### 22.1. Spring RestClient có thể giải phóng body tự động, nhưng custom code vẫn có thể leak

`retrieve().body(MyDto.class)` thông thường decode/close theo Spring request factory, nhưng custom `exchange((req,response) -> ...)`, InputStream callback hoặc wrapper giữ raw response có thể cần explicit consumption/closing. Không tự suy “Spring luôn giải phóng mọi stream cho tôi” nếu code đã đi xuống low-level API.

### 22.2. Đọc nhầm error body cũng giữ connection

Một error handler bỏ qua `4xx/5xx` nhưng vẫn giữ reference tới response/stream mà không release có thể làm pool đầy sau một đợt upstream errors. Khi incident, kiểm tỉ lệ response-error và holders trong thread dumps; test 1000 error responses và assert leased connections quay về baseline.

### 22.3. Connection manager có thể bị đóng trong lúc app đang dùng

Nếu shared manager bị dispose khi một bean bị recreate/reload, request có thể fail khác lease timeout (pool shut down/connection closed). Kiểm lifecycle owner và bean graph; không cứ thấy `ResourceAccessException` là tăng max connections.

## 23. Spring MVC/Servlet: cạn request worker threads trước khi tới HTTP client

Một ứng dụng Spring MVC với Tomcat/Jetty dùng blocking request handling: servlet worker thread thường bị giữ từ lúc vào controller tới khi trả response (trừ async dispatch). Controller gọi `RestClient` synchronous cũng chiếm thread trong thời gian pool lease, connect, read và decode.

```text
Inbound 200 concurrent HTTP requests
   → ~200 servlet worker threads
      → RestClient execute()
         → Apache pool max per route 20
            → 20 network requests
            → 180 threads may wait for lease
```

Tăng Tomcat `maxThreads` lên 1.000 khi Apache per-route vẫn 20 có thể biến 180 waiting threads thành 980 waiting threads, tăng heap/stack/GC/context switches mà không cải thiện downstream throughput.

### 23.1. Tín hiệu thread pool bị cạn

- Tomcat Micrometer metrics `tomcat.threads.busy`, `tomcat.threads.config.max`, request backlog.
- Jetty/Undertow executor metrics tương ứng nếu đó là servlet container thật.
- Thread dump có nhiều `http-nio-*` threads ở `RestClient`/Apache pool lease/JDBC/lock wait.
- Request queue/accept latency tăng trước khi ghi trace application.
- CPU có thể thấp dù request latency rất cao nếu threads chủ yếu WAITING/TIMED_WAITING.
- Đối tác chỉ thấy vài chục requests/s dù clients đang xếp hàng hàng trăm.

### 23.2. Bounded concurrency tốt hơn vô hạn threads

Giới hạn concurrent dependency calls bằng semaphore/bulkhead per partner, trả fail-fast hoặc dùng bounded async queue phù hợp contract. Đặt pool size, servlet max threads, JDBC pool và per-partner budget cân đối với downstream quota. Nếu request cần thực hiện nhiều partner calls tuần tự, **whole operation deadline** phải bao cả thời gian chờ lease.

### 23.3. Java 17 chưa có virtual threads GA

Bài đang tham chiếu Java 17. **Virtual threads chính thức khả dụng từ Java 21**, nên đừng viết hướng dẫn Java 17 dựa trên `Executors.newVirtualThreadPerTaskExecutor()`. Ngay cả khi chuyển sang Java 21+/Spring Boot support phù hợp, virtual threads giảm chi phí blocking thread nhưng **không làm pool/DB/upstream có thêm capacity**; vẫn cần bounded admission và timeout.

## 24. Java 17 HttpClient: executor starvation khác Apache pool lease

`java.net.http.HttpClient` có `Builder.executor(Executor)` cho asynchronous/dependent tasks. Nếu không đặt, JDK tạo default executor cho client. API Java 17 **không** cung cấp cùng kiểu `PoolingHttpClientConnectionManager#getTotalStats()` và `RequestConfig#setConnectionRequestTimeout` của Apache Classic.

### 24.1. Dùng sendAsync mà không block ngay

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient jdk = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

HttpRequest req = HttpRequest.newBuilder(
        URI.create(
            "https://partner.example.invalid/v1/health"))
    .timeout(Duration.ofSeconds(5))
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> future =
    jdk.sendAsync(
        req, HttpResponse.BodyHandlers.ofString());
```

`sendAsync` trả future, caller không phải giữ một servlet thread chờ network theo cách `send` sync. Nhưng:
- Tasks completions/callbacks vẫn cần executor/CPU.
- Không tự giới hạn số operations in-flight; phải đặt bulkhead/rate limiter khi cần.
- `HttpRequest.timeout` không thay tất cả queue/retry/deadline budgets bên ngoài.
- Một `CompletableFuture` future chưa complete có thể do network hoặc scheduler/callback bị nghẽn, không chắc do connection pool.
- `BodyHandlers.ofInputStream` khác `ofString` về response consumption/lifetime: input stream cần close sau đọc.

### 24.2. Executor riêng có thể là bottleneck

```java
ExecutorService callbacks = Executors.newFixedThreadPool(4);

HttpClient limited = HttpClient.newBuilder()
    .executor(callbacks)
    .connectTimeout(Duration.ofSeconds(2))
    .build();
```

Nếu callback tasks chạy blocking DB/file operations quá lâu trên bốn threads, future completions và dependent tasks có thể bị delay. Cấu hình này là ví dụ **để nhận diện starvation**, không phải khuyến nghị đặt fixed pool 4 cho mọi HttpClient. Không dùng cùng small executor cho nhiều loại task blocking/CPU mà không tính capacity. Lifecycle owner phải `callbacks.shutdown()` khi app dừng; Java 17 HttpClient không có general `close()` API.

### 24.3. CompletionStage callbacks cũng có execution policy

`thenApply` có thể chạy trên thread hoàn thành stage; `thenApplyAsync` có thể dùng commonPool nếu không chỉ định executor. Nếu callback chứa blocking work, nó vẫn có thể chặn client/task executor hoặc commonPool. Dùng dedicated bounded executor cho blocking callbacks và kiểm cancellation/error propagation. Đừng cài `.join()` ngay sau `sendAsync` trên WebFlux event loop và tin rằng đó là nonblocking.

### 24.4. Java 17 HttpClient send() và InterruptedException

`send` blocking có thể bị interrupt; JDK cố cancel HTTP exchange nhưng không bảo đảm remote chưa nhận request. Đừng retry POST sau interruption/read timeout mà không có idempotency/reconciliation. `CompletableFuture.orTimeout` hoặc `completeOnTimeout` không nên bị hiểu là chắc chắn network connection đã đóng; test cancellation và transport lifecycle theo JDK provider behavior.

Tài liệu: [Java 17 HttpClient.Builder.executor](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html), [HttpClient.send/sendAsync](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html).

### 24.5. Spring RestClient trên JDK transport không dùng Apache lease API

Trong một ứng dụng Spring RestClient, request factory có thể là **JDK HttpClient** thay vì Apache. Ví dụ:

```java
java.net.http.HttpClient transport =
    java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

RestClient rest = RestClient.builder()
    .requestFactory(
        new JdkClientHttpRequestFactory(transport))
    .baseUrl("https://partner.example.invalid")
    .build();
```

`RestClient`/`JdkClientHttpRequestFactory` là Spring Framework 6.x; `Duration` từ java.time. Khi dùng request factory này, không có `PoolingHttpClientConnectionManager` để điều chỉnh `setMaxConnPerRoute` hoặc `setConnectionRequestTimeout` như Apache HC5. Nếu on-call thấy `ResourceAccessException`, đọc cause/transport diagnostics và caller executor; **đừng gắn một metric Apache pool vào bean đang dùng JDK**. Spring Boot SSL bundle/request factory auto-configuration có thể thay backend; kiểm actual bean ngay trong integration test.

## 25. OkHttp: Dispatcher queue khác ConnectionPool idle cache

OkHttp thường có:
- `Dispatcher.maxRequests`: giới hạn đồng thời cho **asynchronous enqueued calls**.
- `Dispatcher.maxRequestsPerHost`: giới hạn async calls theo hostname.
- `Dispatcher.queuedCallsCount()/runningCallsCount()`: queue và running snapshots.
- `ConnectionPool`: giữ connections **idle** để tái sử dụng; giới hạn maxIdleConnections **không phải** concurrent requests cap.
- `Call.execute()`: **synchronous** blocking API, không được điều phối qua async queue giống `Call.enqueue()`.

### 25.1. Cấu hình minh họa

```java
import okhttp3.Dispatcher;
import okhttp3.OkHttpClient;
import java.util.concurrent.TimeUnit;

Dispatcher dispatcher = new Dispatcher();
dispatcher.setMaxRequests(64);
dispatcher.setMaxRequestsPerHost(8);

OkHttpClient client = new OkHttpClient.Builder()
    .dispatcher(dispatcher)
    .callTimeout(5, TimeUnit.SECONDS)
    .connectTimeout(2, TimeUnit.SECONDS)
    .readTimeout(3, TimeUnit.SECONDS)
    .build();
```

Các số minh họa. Nếu 100 async calls `enqueue()` tới một host với per-host max 8, phần lớn chờ Dispatcher dù pool có idle sockets hoặc upstream còn capacity. Điều tra `dispatcher.queuedCallsCount()` và `runningCallsCount()`; không nhìn Reactor Netty pool metrics cho một OkHttp backend.

### 25.2. Synchronous execute() vẫn có thể cạn caller threads

`Call.execute()` chạy trên caller thread, nên 100 servlet threads có thể block trong calls mà không nhất thiết tăng `Dispatcher.queuedCallsCount()` như async `enqueue()`. Tính toán concurrency phải dựa **API được gọi thật**; đừng đọc async Dispatcher limits như universal outbound concurrency cap.

### 25.3. Response.close là bắt buộc khi tự xử lý

```java
Request req = new Request.Builder()
    .url("https://partner.example.invalid/v1/health")
    .get()
    .build();

try (Response response =
        client.newCall(req).execute()) {

    if (!response.isSuccessful()) {
        throw new IOException(
            "Unexpected HTTP status " + response.code());
    }

    String body = response.body().string();
}
```

Ở OkHttp, luôn close `Response`/`ResponseBody` khi xong, kể cả error/cancel paths, để tránh connection leak. `body().string()` đọc toàn body vào memory: chỉ dùng cho small bounded response; streaming file cần xử lý bounded InputStream trong try-with-resources. Nếu call dùng `enqueue()`, callback `onResponse` cũng chịu trách nhiệm close response.

### 25.4. Call timeout không bằng dispatcher wait metric

OkHttp `callTimeout` đặt deadline cho call lifecycle theo implementation, có thể bao DNS/connect/write/server/read/redirect; **đừng suy nó là pool acquire timeout** vì OkHttp không dùng API Reactor `pendingAcquireTimeout`. Đo `EventListener` (DNS/connect/connectionAcquired/request/response phases) và Dispatcher queue riêng; kiểm exact version/transport semantics.

Tài liệu: [OkHttp Dispatcher API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/), [OkHttp connection pooling](https://square.github.io/okhttp/features/connections/), [OkHttp EventListener](https://square.github.io/okhttp/features/events/).

## 26. So sánh nhanh các HTTP clients khi bị “thiếu thread / thiếu connection”

| Client/layer | Hàng đợi hoặc giới hạn | Metrics/diagnostics đúng | Điểm dễ hiểu nhầm |
|---|---|---|---|
| Reactor Netty WebClient | ConnectionProvider pending acquires, HTTP/2 streams | Pool gauges/timers, event-loop pending tasks | Nonblocking không có nghĩa không có queue |
| Apache HC5 Classic RestClient | Pool lease total/per route; calling thread waits | PoolStats leased/available/pending/max, thread dump | Lease timeout ≠ TCP connect timeout |
| JDK HttpClient.send (Java 17) | Caller thread + internal transport capacity | Thread dumps, executor, latency and server-side evidence | Không có HC5 pool stats API công khai |
| JDK HttpClient.sendAsync | Executor/dependent task scheduling + transport | CompletableFuture, executor metrics, transport diagnostics | Async callback blocking vẫn gây starvation |
| OkHttp.enqueue | Dispatcher global/per-host async queue | queued/running calls, EventListener | Dispatcher cap không giống idle ConnectionPool |
| OkHttp.execute | Calling thread blocks | Caller thread pool, per-call timing | Async Dispatcher queue không phản ánh mọi synchronous wait |
| Spring MVC inbound | Servlet workers | Tomcat/Jetty worker busy/queue, request traces | Tăng servlet threads không tạo upstream connections |
| WebFlux inbound | Event loops + reactive schedulers | Netty event-loop tasks, blocking stack, scheduler queue | `Mono.block`/JDBC trên loop hại nhiều channels |
| Resilience4j Bulkhead | Concurrent calls/permitted queue | Bulkhead permitted/rejected/pending metrics | Bulkhead reject trước HTTP không là remote HTTP 503 |
| HTTP/2 peer | Max concurrent streams/flow control | Pending streams, stream/connection metrics | Sockets ít không nghĩa requests ít |
| Service mesh/proxy | Connection/stream/upstream circuit limits | Proxy pending/active/retry/overflow metrics | App pool đầy có thể là downstream proxy slow |

### 26.1. Spring Cloud OpenFeign/RestTemplate không có một timeout chung

Một Feign client có thể dùng JDK, Apache, OkHttp hoặc load-balanced transport theo dependencies/config; Spring RestTemplate/RestClient cũng có request factory khác. Khi on-call thấy `RetryableException`/`ResourceAccessException`, phải xác minh **actual backend** để chọn đúng pool/executor metrics. Không sửa `reactor.netty` settings nếu service thật dùng Apache HC5.

## 27. Thread starvation do nested calls, circular waits và đồng bộ hóa

Pool thiếu thread có thể là **deadlock/starvation**, không chỉ tải cao.

### 27.1. Một deadlock kinh điển của bounded executor

```text
Executor size = 4
Task 1..4 each:
    submit nested task to same executor
    call nestedFuture.get()
All 4 workers now WAITING.
Nested tasks are QUEUED but no worker is free.
```

Một executor queue có thể đầy trong khi CPU thấp và upstream không hề nhận request. Dùng thread dump để xác nhận tất cả workers bị khóa ở `Future.get`/`CountDownLatch.await`/`CompletableFuture.join` trong cùng executor; không tăng HTTP connection pool để chữa kiểu deadlock này.

### 27.2. Bài học cho reactive và blocking bridge

Chống mẫu:

```java
Mono<String> dangerous = Mono.fromCallable(() ->
    webClient.get().uri("/health")
        .retrieve().bodyToMono(String.class)
        .block()
).subscribeOn(tinySharedScheduler);
```

Ngay cả khi `block()` nằm trên non-event-loop worker, nhiều tasks cùng chờ WebClient network completions có thể **chiếm hết shared worker pool**. Nếu callbacks, filters hoặc downstream tasks cũng cần pool này, hệ thống có thể starvation. Thiết kế nonblocking composition là tốt nhất; offload chỉ **thư viện thực sự không có async API**, dùng bounded admission.

### 27.3. Synchronized locks có thể kéo dài event loop latency

`synchronized(cacheLock)` hoặc `ReentrantLock.lock()` trong `map`/filter có thể chặn event loop khi một thread khác đang giữ lock để đọc disk/call DB. Thread dump phải chỉ ra lock owner và contested monitors, không quy mọi WAITING tới Netty bug.

## 28. Retry amplification: mỗi retry là một lời gọi xin pool mới

Khi đối tác 503/read timeout hoặc pool acquire fail, policy retry có thể tạo thêm HTTP attempts. Mỗi attempt mới tranh connections/threads/cpu như các requests khác.

Giả sử:
- 100 business operations/s.
- 50% operations retry đúng một lần.
- Dự kiến **150 HTTP attempt invocations/s** tới cùng partner.
- Pool HTTP/1.1 có 20 connections, mỗi acquired request giữ trung bình 200ms.

Năng lực pool lý tưởng ~`20/0.2 = 100 attempts/s`. Nếu upstream không nhanh hơn, backlog tăng dù **original business workload chỉ 100 operations/s**. Tăng retry có thể tạo feedback loop:

```mermaid
flowchart LR
  A["Upstream slow / pool busy"] --> B["Acquire timeout / 503"]
  B --> C["Retry scheduled"]
  C --> D["More attempt QPS"]
  D --> E["Connection pool + executor pressure"]
  E --> B
```

### 28.1. Retry an toàn trong incident

- Tách `retry_scheduled` khỏi `retry_executed`; caller cancel trong backoff có thể ngăn attempt mới.
- Chỉ retry lỗi transient/eligible, không retry `pool_acquire_timeout` mù khi local queue đang bão hòa.
- Exponential backoff + jitter và partner-aware retry budget; tôn trọng 429 `Retry-After`.
- Áp **overall deadline** trước mỗi retry, tránh gửi attempt mới khi caller đã timeout.
- Đặt RateLimiter/Bulkhead đúng tầng (attempts nếu quota per HTTP request).
- Audit nested HTTP client/proxy/mesh retries; đừng chỉ kiểm `@Retry` ở service.
- POST có side effects cần idempotency key/replayable body/reconciliation, không “thử lại vì timeout”.
- CircuitBreaker không là cách thay thế đo năng lực pool/executor; phân loại local saturation khác upstream unavailable.

### 28.2. 503 từ service của bạn khác 503 từ đối tác

Một service có thể trả **HTTP 503 cho inbound caller** vì Bulkhead/overload chính nó, dù chưa có outbound HTTP request; đó là application load shedding. Trên telemetry ghi `local_admission_rejected` khác `upstream_503`. Nếu metric không tách, người trực sẽ mở incident nhầm ở partner.

## 29. Chọn giới hạn concurrency theo dependency và theo loại công việc

Một hệ thống tích hợp có thể cần ba policies khác nhau:

| Dependency | Tính chất | Giới hạn ưu tiên |
|---|---|---|
| Catalog GET | Read-only, nhanh, HTTP/2 | Concurrent streams + request QPS, cache |
| Billing POST | Side effect, partner quota nhỏ | Strict per-operation Bulkhead + idempotency |
| File export | Streaming lâu, phản hồi lớn | Separate pool/concurrency, read idle timeout |
| Legacy JDBC/JPA | Blocking, DB pool cố định | Dedicated boundedElastic/executor + DB capacity |
| OAuth token endpoint | Shared auth dependency | Dedicated HTTP client/token cache, tránh recursive starvation |

Không dùng một global permit=1000 cho tất cả partners rồi giả rằng downstream đều chịu được. Limit nên thấp hơn **khả năng thực và quota** của từng service; cần dự phòng cho health checks/circuit recovery và backup dependencies.

### 29.1. Reactor flatMap concurrency: hữu ích nhưng không là global Bulkhead

```java
Flux<PriceDto> results =
    Flux.fromIterable(productIds)
        .flatMap(
            id -> priceWebClient.get()
                .uri("/v1/prices/{id}", id)
                .retrieve()
                .bodyToMono(PriceDto.class),
            8 // at most 8 inner subscriptions for THIS outer flux
        );
```

`flatMap(...,8)` giới hạn **inner concurrency của một subscription/chain**. Nếu 100 inbound callers mỗi người có một Flux như vậy, tổng có thể tới 800 concurrent inner calls. Muốn bảo vệ **toàn client/partner**, áp shared Bulkhead/RateLimiter/connection policy ở service level. `productIds` nên bounded; tránh prefetch/buffering vô hạn.

### 29.2. Backpressure không bằng request admission cho mọi boundary

Reactive backpressure điều tiết demand qua publisher operators, nhưng remote HTTP server đã nhận request có thể vẫn gửi data hoặc commit side effect. Đừng coi backpressure là network quota; cần bounded concurrency và cancellation/timeout đúng, đặc biệt với POST.

## 30. Chọn pool sizing và timeouts từ SLO, không từ “CPU × N” đơn giản

Một quy trình sizing:
1. Xác định **per-dependency expected QPS** gồm retry amplification/fan-out.
2. Đo connection/stream hold-time distribution dưới tải đại diện.
3. Xác định server/provider max connections/streams, rate limits và TCP/TLS overhead.
4. Từ Little’s Law ước lượng concurrency trung bình, sau đó load-test bursts/p95/p99.
5. Đặt bounded pending queue và timeout **nhỏ hơn remaining operation deadline**.
6. Đặt HTTP response/handshake/connect timeouts riêng.
7. Giới hạn caller concurrency bằng shared Bulkhead nếu cần.
8. Monitor pool active/idle/pending/rejections, downstream throughput, queue wait, cpu/memory/fds.
9. Chạy test fault injection: 429/503/slow body/cancel và upstream pauses.
10. Kiểm operation SLO trước/sau; không đánh đổi một timeout error lấy p99 tăng dài.

### 30.1. Định lượng queue wait lý tưởng

Pool 10 HTTP/1.1 connections, mỗi request giữ 200ms. Nếu có burst 30 requests đồng thời mà 10 slots phục vụ đều lý tưởng, lô đầu vào ngay, lô tiếp theo đợi ~200ms và lô cuối ~400ms. Với `pendingAcquireTimeout=250ms`, một phần lô cuối có thể timeout **trước khi được gửi**. Đây là mô hình đơn giản để hiểu cơ chế; server processing variance, retries và FIFO/LIFO leasing có thể làm thứ tự khác.

### 30.2. Chọn timeout ngắn không tạo capacity

Đặt pendingAcquireTimeout=10ms có thể giảm memory/latency chờ nhưng làm fail trong bursts hợp lệ. Đặt 10s có thể tăng chance request cuối cùng được serve nhưng vi phạm client 2s deadline. **Policy phải dựa end-to-end SLO và queueing model**.

## 31. Kubernetes và OS: CPU, memory, thread, file descriptors và ephemeral ports

Một application có thể trông như “thiếu thread” vì resource limits/throttling:

| Tài nguyên | Triệu chứng | Evidence |
|---|---|---|
| CPU throttling của container | Event loop/callback không được scheduling thường xuyên | Container CPU throttled periods, cgroup stats, CPU pressure |
| Heap/GC pauses | Nhiều channels chậm đồng loạt, throughput giảm | JFR/GC pause metrics |
| Native thread limit | `unable to create native thread`, executor không spawn | JVM thread count, `pids.max`/OS limits |
| File descriptor limit | `Too many open files`, connect/accept failures | `/proc/<pid>/fd`, `ulimit -n` |
| Ephemeral port exhaustion | Outbound connect failures/`EADDRNOTAVAIL` | Socket states/TIME_WAIT/port range |
| Direct buffer memory | Netty memory pressure/OOM/cancellations | ByteBuf allocator metrics, JVM native memory |
| Node network limits | High SYN retries or packet loss | OS TCP stats, network policy, proxy telemetry |
| DNS delays | Request chưa tới connect | DNS resolver metrics/traces |
| Upstream saturation | Response hold tăng; pool active=max | HTTP server/proxy p95/p99 and 429/503 |

Không kết luận “CPU còn 20%” nghĩa event loop khỏe: CPU average across cores có thể thấp nhưng một loop thread đang chạy CPU-bound hoặc container bị CFS throttling theo quota. Ngược lại, `pending.tasks` cao có thể do CPU throttling, GC hoặc blocking call; đối chiếu multiple signals.

### 31.1. Không nhân event loop threads bằng CPU visible sai

Runtime trong container có thể thấy processor count chịu ảnh hưởng cgroup, version JDK/Netty. Cấu hình Reactor Netty `LoopResources`/`ioWorkerCount` có tác động toàn transport dùng resource ấy; không tăng hàng trăm event-loop threads chỉ vì queue cao. Kiểm container CPU limits, allocation và policy trước khi tuning. **Event loops không thích blocking**, tăng loop count chỉ che tạm root cause.

### 31.2. Đừng quên leak ngoài pool

Một HTTP client hoặc Netty provider được tạo mới **mỗi request** có thể tạo vô số pools/threads/FDs. Metrics của từng pool nhỏ có thể không báo active=max nhưng tổng OS connections vượt limits. Kiểm singleton/shared client lifecycle và số connection provider instances, không chỉ một pool name.

## 32. Thread dump, JFR và BlockHound: tìm điểm nghẽn thực

### 32.1. JDK thread dump

Trong một environment được cấp quyền, Java 17 `jcmd` có thể chụp thread dumps:

```bash
# PID 1234 chỉ là ví dụ; không chạy bừa trên host lạ.
jcmd 1234 Thread.print -l
```

Tìm:
- `reactor-http-nio-*` hoặc custom Netty event-loop threads trong `Thread.sleep`/JDBC/`Future.get`/locks.
- `http-nio-*-exec-*` servlet workers WAITING tại Apache pool lease.
- `boundedElastic-*` threads bận I/O, queued work tăng.
- `ForkJoinPool.commonPool-*` threads đang blocked trong callback.
- Cyclic nested dependencies/executor deadlock.
- Thread count tăng qua thời gian do tạo client/scheduler per request.

Một thread dump chỉ là snapshot; lấy 2–3 dumps trong khoảng ngắn và so xem stack có tiến triển. Khi sản xuất tải cao, ưu tiên công cụ observability đã có và giới hạn quyền/chi phí lấy dump.

### 32.2. JFR cho scheduling, park, socket và CPU

Java Flight Recorder có thể ghi `ThreadPark`, `JavaMonitorEnter`, socket events, allocation, GC và CPU samples theo profile. Lệnh **minh họa** chỉ khi nhóm vận hành có quyền:

```bash
jcmd 1234 JFR.start name=outbound-incident settings=profile duration=60s filename=/tmp/outbound-incident.jfr
```

JFR có thể chứa method/class names, network hosts và dữ liệu vận hành nhạy cảm; file `.jfr` cần access control và retention/cleanup. Sampling có overhead tùy workload/JDK, không dùng JFR để thay metrics request/pool liên tục. Nếu incident là CPU throttling, JFR cần đối chiếu container CPU metrics.

### 32.3. BlockHound trong test, không mặc nhiên production

BlockHound có thể instrument blocking operations và phát `BlockingOperationError` khi chạy trên thread đánh dấu `NonBlocking`. Đây là kiểm thử hữu ích cho codepath WebFlux, nhưng:
- Cần dependency/compatibility setup phù hợp JDK/Reactor/ByteBuddy, đôi khi JVM instrumentation flags.
- Không bảo đảm phát hiện mọi blocking API, network/native call hoặc CPU-bound calculation.
- Có thể cần allowlist có kiểm soát cho thư viện framework, nhưng đừng allowlist JDBC/block() do app.
- Có thể làm test suite ảnh hưởng global instrumentation; ưu tiên isolated fork khi setup yêu cầu.
- Không triển khai BlockHound production chỉ vì một bài test mà chưa đánh giá overhead/support.

### 32.4. Khi không có shell/quyền JFR

Dùng Micrometer Reactor Netty pool metrics, Actuator endpoints có quyền, traces/exception cause, HTTP stub counts và logs sanitized. Không yêu cầu operator tắt security controls để chụp dump. Không upload raw thread dump/JFR có secrets vào public ticket.

## 33. Observability: đếm đúng các tầng của một request

```text
Business operation started
  → executor / scheduler queue wait
  → bulkhead permit wait
  → HTTP client pool pending acquire
  → (DNS / connect / TLS if new)
  → HTTP request sent
  → HTTP response headers
  → body read/decode/validate
  → connection returned
Business operation final outcome
```

Khi operation fail trước HTTP send do pool pending, **outbound HTTP status không tồn tại**. Ghi `operation.outcome=local_capacity_rejected` và `error_type=pool_acquire_timeout` nếu policy phù hợp; đừng tạo `http.response.status_code=503` giả.

### 33.1. Bounded metric tags

| Metric | Low-cardinality tags | Tránh |
|---|---|---|
| `integration.operation.duration` | partner, operation, outcome | orderId, customerId |
| `integration.operation.total` | partner, outcome enum | arbitrary URL/query |
| `reactor.netty.connection.provider.*` | approved pool name, known destination | attacker-controlled host |
| `integration.pool.acquire.errors` | partner, error_type enum | exception.getMessage() |
| `integration.scheduler.rejected` | scheduler alias, work_type | raw user ID |
| `integration.retry.executed` | partner, retry policy | traceId in label |
| `http.client.requests` | URI template, method, status/outcome | raw full URL, bearer token |
| `tomcat.threads.busy` | connector alias | per-request identifiers |
| `reactor.netty.eventloop.pending.tasks` | loop group name | per-task ID |

Trace/span can hold correlation IDs as sensitive metadata with access controls and sampling, **không** được dùng sampled trace span counts làm business SLO denominator. Với HTTP/2, thêm stream metrics nếu runtime hỗ trợ.

### 33.2. Dashboards nên có ba hàng tương quan

**Hàng 1 — user impact:** operation throughput, final success/failure, p50/p95/p99, cancel/timeout.

**Hàng 2 — HTTP client resource:** active/idle/max/pending connections, pending acquire p95/p99, rejections, HTTP attempt error classes, HTTP/2 stream pending.

**Hàng 3 — compute/downstream:** event-loop pending tasks, scheduler queue/thread active/rejected, servlet workers busy, CPU throttling, GC, fds, upstream 429/503 and response duration.

Chỉ nhìn `http.client.requests` hoặc một `maxConnections` snapshot không đủ tìm nguyên nhân.

## 34. PromQL mẫu: quan sát pool và event loop, không biến gauge thành rate

Giả sử Spring Boot/Micrometer Prometheus exporter xuất các **tên đã được xác minh** tương tự sau (dấu chấm Micrometer thường biến thành underscores; tên/labels thay theo version):

```text
reactor_netty_connection_provider_active_connections
reactor_netty_connection_provider_max_connections
reactor_netty_connection_provider_pending_connections
reactor_netty_connection_provider_pending_connections_time_seconds_bucket
reactor_netty_eventloop_pending_tasks
http_client_requests_seconds_count
```

### 34.1. Tỷ lệ sử dụng pool

```promql
sum by (name) (
  reactor_netty_connection_provider_active_connections
)
/
sum by (name) (
  reactor_netty_connection_provider_max_connections
)
```

Chỉ hợp lệ khi grouping `name` không gộp pool khác scope/remote; trong deployment multi-instance, giữ `instance/pod` hoặc aggregate có logic. Ratio >1 do aggregation thiếu labels không chứng minh oversubscription thật.

### 34.2. Pending queue theo pool

```promql
sum by (name, instance) (
  reactor_netty_connection_provider_pending_connections
)
```

Đây là **gauge hiện tại**, không dùng `rate(pending_connections[5m])` như một counter. Với burst ngắn, scrape gauges có thể bỏ lỡ; thêm rejection counters và pending latency histograms.

### 34.3. p95 pool acquire wait

Nếu exporter cấu hình histograms/buckets cho pending timer:

```promql
histogram_quantile(
  0.95,
  sum by (le, name) (
    rate(
      reactor_netty_connection_provider_pending_connections_time_seconds_bucket[5m]
    )
  )
)
```

Tên histogram phụ thuộc metric/exporter; **không giả định** luôn có `_bucket` nếu chưa bật percentile histogram/SLO buckets. Cần xét timeout attempts không đi vào completed latency measurements tùy instrumentation; ghi riêng rejects/timeouts.

### 34.4. Event-loop backlog

```promql
max by (instance, name) (
  reactor_netty_eventloop_pending_tasks
)
```

Đây cũng là **gauge**, không chứng minh thread block nếu thiếu thread dump/JFR. Có thể phân biệt một event loop “stuck” với high CPU/GC/OS throttling bằng các signals bổ sung.

### 34.5. Một warning không phải toàn incident

Ví dụ:
- `pending > 0` trong burst 100ms: có thể bình thường.
- `pending > 0` kéo dài 5 phút và acquire p99 > deadline: nghiêm trọng.
- `active≈max` nhưng pending=0 và p99 ổn: pool đang được dùng hiệu quả.
- `eventloop.pending.tasks` tăng cùng CPU throttling: kiểm container resources trước khi tăng pool.
- `tomcat.threads.busy≈max` cùng Apache pending tăng: có thể dependency wait đang giữ servlet workers.

Ngưỡng alert phải có minimum traffic, sustained window và business impact; không đặt global warning một số bất kỳ.

## 35. Quy trình triage: xác định “thiếu cái gì” trước khi đổi cấu hình

```mermaid
flowchart TD
  A["Alert: outbound timeout / high p99"] --> B["Record business impact + exception class"]
  B --> C{"HTTP response from partner?"}
  C -->|No| D{"Pool acquire failure?"}
  C -->|Yes| E["Upstream status, response/body latency"]
  D -->|Yes| F["Pool active/idle/pending, pending time"]
  D -->|No| G["Executor, connect/TLS, event loop, cancellation"]
  F --> H{"Event-loop backlog/stuck threads?"}
  H -->|Yes| I["Block()/JDBC/locks, CPU throttling, GC"]
  H -->|No| J["Upstream response hold, body cleanup, capacity limits"]
  E --> J
  G --> I
  I --> K["Safely remove blocking or offload with bounds"]
  J --> L["Bound concurrency, body lifecycle, timeout/retry budget"]
  K --> M["Validate with controlled load/fault injection"]
  L --> M
  M --> N["Confirm SLO + pending + resource metrics recover"]
```

### 35.1. Thu thập dữ liệu tối thiểu trước mitigation

- Thời gian UTC, app version/config rollout, JVM/Netty/Apache versions và affected pods.
- Business operation final outcomes/latency, inbound QPS, outbound attempt QPS.
- Pool provider name, route/remote scope, active/idle/max/pending/pending latency.
- Event-loop pending tasks, thread names/dumps (trong quyền cho phép).
- Servlet/Executor/BoundedElastic active/queue/rejections.
- Upstream 429/503/response p95/p99, HTTP version và streaming patterns.
- Connection pool owner/lifecycle, response body close codepaths.
- Retry config max attempts/budget/backoff/deadline.
- CPU throttling, GC, memory, native thread/file descriptor/port counts.
- Security-sensitive data redaction: không log auth/cookies/raw PII URLs.

**Đừng vội tăng pool hoặc restart Pod trước khi có một baseline đủ để so với after change.**

## 36. Ca sự cố A: body streaming bị giữ, pool tưởng như quá nhỏ

**Triệu chứng:**
- WebClient HTTP/1.1 pool có 20 connections.
- Partner trả headers `200 OK` khá nhanh, nhưng 20 connections active liên tục.
- `pending.connections` tăng, sau đó acquire timeout.
- 20 người dùng tải file lớn; vài người hủy nhưng active count giảm chậm.

**Giả thuyết:** application dùng `exchangeToFlux`/raw `DataBuffer` để stream file nhưng không tiêu thụ/release buffer/response đúng, hoặc streaming thực sự kéo dài theo tốc độ downstream consumer. Pool bị giữ connection cho tới khi stream complete/cancel/cleanup.

### 36.1. Bằng chứng cần thu thập

1. P99 response **headers** của partner so với p99 **body completion**; đừng đo chỉ TTFB.
2. Pool active/idle/pending và số streaming subscriptions còn sống.
3. DataBuffer/netty ByteBuf allocation, direct memory/heap, leak detection.
4. Khi caller disconnect, subscriber có được cancel và connection có close/release không?
5. Response handlers có nhánh errors/`4xx/5xx` bỏ quên body không?
6. Streams dài có dùng chung provider với GET ngắn không?
7. Đã có `maxInMemorySize`/max payload policy, file download size/throughput limits chưa?

### 36.2. Cách giảm tải và sửa đúng

- Sửa pipeline để consume, discard và release body theo Spring contract.
- Trả `Flux<DataBuffer>` hoặc stream đúng lifecycle, không buffer toàn bộ file vào `byte[]`.
- Bảo đảm cancel/timeout terminate subscription và release connection.
- Tách concurrency/pool policy cho long-lived streaming nếu cần.
- Dùng bounded per-client streaming concurrency, deadline/idle timeouts phù hợp.
- Test 1000 downloads/error/cancellations và kiểm active/pending/direct memory trở baseline.
- **Không** chỉ tăng `maxConnections` từ 20 lên 500, vì có thể che leak và làm tăng memory/FD pressure.

### 36.3. Sau khi fix phải nhìn gì?

- Connection hold duration phân bố giảm đúng với expected streaming duration.
- Pending acquire p99 và timeout count giảm.
- API short calls p95/p99 phục hồi.
- Direct memory/FD usage ổn định qua nhiều vòng test.
- Cancellation không để lại active requests lâu hơn giới hạn chính sách.

## 37. Ca sự cố B: chặn event loop bằng JDBC bên trong WebClient map

**Triệu chứng:** sau một refactor, CPU không cao bất thường nhưng `reactor.netty.eventloop.pending.tasks` tăng, nhiều outbound responses hoàn thành muộn; pool pending cũng bắt đầu tăng. Thread dump cho thấy `reactor-http-nio-2` ở driver JDBC hoặc `Thread.sleep`.

**Mẫu code lỗi:**

```java
return webClient.get()
    .uri("/v1/prices")
    .retrieve()
    .bodyToMono(PriceDto.class)
    .map(price -> blockingRepository.save(price));
```

Không có `publishOn` hoặc offload quanh `blockingRepository.save`, nên callback có thể chạy ngay trên event loop Netty.

### 37.1. Sửa trên cùng operation lifecycle

```java
return webClient.get()
    .uri("/v1/prices")
    .retrieve()
    .bodyToMono(PriceDto.class)
    .flatMap(price ->
        Mono.fromCallable(() ->
                blockingRepository.save(price))
            .subscribeOn(Schedulers.boundedElastic()));
```

Kết quả:
- Netty event loop không phải đợi JDBC `save`.
- JDBC vẫn dùng blocking thread và DB connection; **nếu DB pool 10 và boundedElastic 100 tasks**, vẫn có queue/timeout.
- Phải có DB timeout, bounded concurrency, transaction isolation, idempotency và completion/error propagation.
- Tối ưu dài hạn có thể chuyển sang async/reactive DB access nếu tương thích business/transaction contract.

### 37.2. Test ngăn tái diễn

- Kiểm `Schedulers.isInNonBlockingThread()` trong đoạn blocking adapter nếu muốn assert nó **không** chạy trên NonBlocking thread.
- Chạy BlockHound integration test trong process hỗ trợ instrumentation.
- Chạy concurrent HTTP requests tới một local server và đo event-loop responsiveness trong lúc giả lập JDBC latency.
- Assert business operation p95 và pool pending dưới ngưỡng sau fix.
- Không pass test chỉ vì tắt BlockHound hoặc chuyển mọi thứ sang một executor có queue vô hạn.

## 38. Ca sự cố C: Apache route pool 10 khiến 200 servlet threads chờ

**Cấu hình:**

```text
Spring MVC Tomcat maxThreads = 200
Apache HttpClient 5 maxConnTotal = 100
Apache maxConnPerRoute = 10
Connection lease timeout = 3 seconds
Partner p95 response duration = 1.5 seconds
Inbound burst = 180 requests at once
```

Nếu mỗi inbound request gọi cùng partner một lần:
- Tối đa 10 connections/requests HTTP/1.1 tại cùng route.
- Nhiều servlet threads còn lại đợi Apache lease.
- Pool `getStats(route).getPending()` tăng.
- Tomcat `threads.busy` xấp xỉ max.
- Một số callers lease-timeout **trước khi gửi HTTP**, trong khi phía đối tác không thấy 180 requests đồng thời.

### 38.1. Chẩn đoán trước khi tăng threads

Xác minh proxy route/`HttpRoute` và connection reuse, response body release, actual latency. Có thể source of bottleneck là `maxConnPerRoute=10` nhưng tăng lên 100 chỉ hợp lý nếu partner có capacity và user deadline/FD/concurrency vẫn đáp ứng.

### 38.2. Mitigation theo thứ tự rủi ro

1. Đặt admission control/bulkhead để tránh 200 threads đồng loạt chờ.
2. Kiểm throughput/response hold, xác minh body cleanup.
3. Tối ưu partner response latency/timeout if applicable.
4. Tăng per-route limit **nhỏ, có canary** nếu partner quota cho phép.
5. Tạo load test có 180 simultaneous requests, theo dõi pending/leased/Servlet busy.
6. Thiết kế async MVC/composition nếu request workloads phù hợp, nhưng không chuyển lỗi từ servlet queue sang shared unbounded executor.

**Không** đồng thời tăng Tomcat threads, Apache connections và retry attempts rồi tuyên bố chữa được một nguyên nhân.

## 39. Ca sự cố D: retries làm cạn pool dù downstream ban đầu chỉ chậm nhẹ

**Mô hình:**

```text
100 operations/s
↓
50% first-attempt timeout
↓
retry once immediately without jitter
↓
150 HTTP attempt invocations/s
↓
pool capacity ~100/s
↓
pending grows, local acquire failures
↓
more retries, request spikes, errors
```

### 39.1. Dấu hiệu telemetry

- Operation QPS gần như không đổi, nhưng HTTP attempt QPS tăng mạnh.
- `retry.scheduled/executed` tăng trùng với `pending.connections`.
- Upstream 429/503/latency tăng, hoặc chỉ local pool acquire timeout mà upstream vẫn nhanh.
- Business final success ban đầu chưa giảm nhiều nhưng p99 vượt deadline.
- Pool active/max cao kéo dài và cancellation/timeout tăng.
- Nhiều calls lồng Feign/Apache/mesh retries tạo nhân số network sends.

### 39.2. Khắc phục

Giảm/disable unsafe retries theo change plan, bật bounded retry budget, exponential backoff+jitter, respect 429 Retry-After và áp rate limiter theo **actual attempt traffic**. Với HTTP 503 do upstream quá tải, giảm load thường giúp recovery nhanh hơn tăng kết nối. POST side effects phải có idempotency; pool acquire thất bại trước HTTP send khác read timeout sau POST có thể đã commit.

## 40. Integration test thực: một pool connection đang giữ, request thứ hai acquire timeout

Mẫu sau dùng **local Reactor Netty HttpServer** không trả body cho request `/hold`, giúp giữ một client connection đang acquired. Test thực sự đi qua TCP loopback + ConnectionProvider, không chỉ mock `WebClient.exchangeFunction`.

```java
@Test
void secondRequestTimesOutWaitingForPoolLease() {
    CountDownLatch firstReceived =
        new CountDownLatch(1);
    AtomicInteger serverRequests =
        new AtomicInteger();

    DisposableServer server = HttpServer.create()
        .host("127.0.0.1")
        .port(0)
        .handle((req, res) -> {
            serverRequests.incrementAndGet();
            firstReceived.countDown();

            // Server giữ response mở, không phát data.
            return res.sendString(
                Mono.<String>never()).then();
        })
        .bindNow();

    ConnectionProvider provider =
        ConnectionProvider.builder("pool-test")
            .maxConnections(1)
            .pendingAcquireMaxCount(1)
            .pendingAcquireTimeout(
                Duration.ofMillis(200))
            .build();

    HttpClient netty =
        HttpClient.create(provider)
            .responseTimeout(
                Duration.ofSeconds(10));

    WebClient web = WebClient.builder()
        .baseUrl(
            "http://127.0.0.1:" + server.port())
        .clientConnector(
            new ReactorClientHttpConnector(netty))
        .build();

    Disposable held = null;

    try {
        held = web.get()
            .uri("/hold")
            .retrieve()
            .bodyToMono(String.class)
            .subscribe(
                ignored -> {},
                error -> {});

        assertTrue(
            firstReceived.await(
                3, TimeUnit.SECONDS));

        Mono<String> second = web.get()
            .uri("/hold")
            .retrieve()
            .bodyToMono(String.class);

        StepVerifier.create(second)
            .expectErrorMatches(
                error -> isPoolAcquireFailure(error))
            .verify(Duration.ofSeconds(3));

        assertEquals(
            1, serverRequests.get());

    } finally {
        if (held != null) {
            held.dispose();
        }

        provider.disposeLater()
            .block(Duration.ofSeconds(3));
        server.disposeNow();
    }
}
```

Các imports gồm `reactor.netty.http.server.HttpServer`, `reactor.netty.DisposableServer`, `reactor.netty.resources.ConnectionProvider`, `reactor.netty.http.client.HttpClient`, Spring `ReactorClientHttpConnector`/`WebClient`, `StepVerifier`, Reactor `Disposable/Mono` và Java `CountDownLatch/AtomicInteger/Duration/TimeUnit`. `isPoolAcquireFailure(Throwable)` là **helper do test triển khai**: unwrap `WebClientRequestException` và các causes, nhận biết typed timeout/acquire exception theo exact Netty/pool version, không so chuỗi message nguyên văn.

**Điểm cần test chắc chắn:**
- `firstReceived.await` xác nhận server đã nhận request đầu **trước khi** phát request thứ hai, nên pool slot đang được chiếm.
- `maxConnections=1`, `pendingAcquireTimeout=200ms`; request thứ hai phải fail **trước khi đến server**.
- `serverRequests==1` là bằng chứng không có outbound HTTP thứ hai.
- Test có deadline; không dùng `Thread.sleep` trên Netty event loop.
- `held.dispose()` và provider/server cleanup nằm trong `finally`.
- `.block(...)` cleanup chỉ chạy trên **JUnit test thread**, không phải production reactive handler.
- Nếu CI contention, tăng latch/test timeouts có giới hạn hoặc kiểm exact server state; không assert mili-giây tuyệt đối.

### 40.1. Helper cause-chain mang ý nghĩa pool, không tìm message tùy tiện

```java
static boolean isPoolAcquireFailure(Throwable error) {
    Throwable current = error;

    for (int depth = 0;
         current != null && depth < 24;
         depth++, current = current.getCause()) {

        String name =
            current.getClass().getSimpleName();

        if (name.contains("PoolAcquire")
                || name.contains("PendingAcquire")) {
            return true;
        }
    }
    return false;
}
```

Đây là **test compatibility helper** để minh họa, chưa phải production classifier vì class simple name khác nhau theo version. Trong production, ưu tiên exact known exception types và normalized error categories; log cause class sanitized, không message raw. Nếu test backend/version thay đổi exception wrappers, điều chỉnh predicate theo library dependency, **không** nới test thành `expectError()` bất kể nguyên nhân.

### 40.2. Đối chứng: tăng lease timeout không làm server đáp nhanh

Nếu first response giữ mãi, đặt second pending timeout 5s chỉ khiến request thứ hai đợi lâu rồi fail khi server không nhả slot, trừ khi client first bị cancel/dispose trước. Một test khác có thể `release` first response bằng `Sinks.One<String>` rồi assert second được serve trước deadline — **giúp phân biệt pool đúng cơ chế** với network failure.

### 40.3. Test queue full khác acquire timeout

Với `maxConnections=1`, `pendingAcquireMaxCount=1`:
- First request chiếm connection.
- Second request được queued.
- Third có thể bị từ chối **ngay** vì pending queue đầy.

Không assert cùng exception/time pattern cho second và third. Đếm server requests; trước khi release first, server vẫn nhận một request. Test này khác test connect timeout vì HTTP server đang reachable.

## 41. Test event loop blocked và boundedElastic offload

Một test Reactor core đơn giản có thể bắt lỗi dùng blocking terminal operator trên nonblocking scheduler:

```java
@Test
void blockOnParallelSchedulerIsRejected() {
    Mono<Long> incorrect =
        Mono.fromCallable(() ->
            Mono.delay(Duration.ofSeconds(1))
                .block()
        ).subscribeOn(Schedulers.parallel());

    StepVerifier.create(incorrect)
        .expectError(IllegalStateException.class)
        .verify(Duration.ofSeconds(3));
}
```

`Schedulers.parallel()` được Reactor đánh dấu NonBlocking. Test này chứng minh terminal `block()` không hợp trên marked scheduler; nó **không thay** Netty event-loop integration test hoặc BlockHound test cho JDBC/`Thread.sleep`.

### 41.1. Test chứng minh blocking adapter được offload

```java
@Test
void blockingCallableRunsOutsideNonBlockingScheduler() {
    Mono<Boolean> offloaded =
        Mono.fromCallable(() ->
                Schedulers.isInNonBlockingThread())
            .subscribeOn(Schedulers.boundedElastic());

    StepVerifier.create(offloaded)
        .expectNext(false)
        .verifyComplete();
}
```

Test này chỉ kiểm thread marker, không bảo đảm DB pool/CPU/throughput được tối ưu. Muốn kiểm release/timeout, dùng fake blocking API có latch và bounded deadline, đồng thời test 100 concurrent subscribers trên dedicated scheduler/Bulkhead.

### 41.2. BlockHound theo đúng environment

Một integration test bổ sung có thể bật BlockHound trước khi khởi tạo schedulers và cố ý chạy `Thread.sleep` trong Reactor NonBlocking thread, expect `BlockingOperationError`. Với Java 17/21 + Reactor/ByteBuddy, instrumentation compatibility/flags có thể khác; dùng isolated test JVM để không làm biến đổi instrumentation toàn suite. **Không** bật một process-wide agent trong mọi production Pod mà chưa đánh giá.

### 41.3. Kiểm WebClient cancellation làm active/pending giảm

Test HTTP stub trả body streaming chậm, dùng `StepVerifier.thenCancel` rồi theo dõi pool metrics theo eventual consistency. Assert connection/provider không giữ request mãi và không tiếp tục retry sau cancel. Không assert active=0 **ngay cùng microsecond** sau cancellation vì network cleanup bất đồng bộ; dùng bounded polling deadline thay vì sleep trên event loop.

### 41.4. Dùng MockWebServer kiểm Apache HC5/RestClient và OkHttp

Ngoài Reactor Netty local `HttpServer` ở mục 40, có thể dùng **OkHttp MockWebServer** với `Dispatcher` test fixture để giữ response HTTP/1.1 đến khi test thread phát tín hiệu. Đây là cách kiểm actual Apache HC5 connection lease hoặc OkHttp call queue mà không gọi partner production.

```java
CountDownLatch requestArrived = new CountDownLatch(1);
CountDownLatch allowResponse = new CountDownLatch(1);

MockWebServer server = new MockWebServer();

server.setDispatcher(
    new okhttp3.mockwebserver.Dispatcher() {
        @Override
        public MockResponse dispatch(
                RecordedRequest request)
                throws InterruptedException {

            requestArrived.countDown();

            // Chỉ block THREAD CỦA MOCK TEST SERVER,
            // không chạy trên Netty event loop của app.
            allowResponse.await(
                5, TimeUnit.SECONDS);

            return new MockResponse()
                .setResponseCode(200)
                .setBody("ok");
        }
    });

server.start();

// Trong test body:
// 1. Khởi tạo RestClient dùng Apache maxConnPerRoute=1.
// 2. Gửi request #1 trên test executor khác.
// 3. assertTrue(requestArrived.await(...)).
// 4. Gửi request #2, assert lease timeout.
// 5. Assert server.getRequestCount()==1 trước release.
// 6. finally allowResponse.countDown(),
//    close Apache/MockWebServer/executors.
```

`MockWebServer`, `MockResponse` và `RecordedRequest` ở ví dụ tương ứng **MockWebServer 4.x**; OkHttp 5 có packaging/test API thay đổi. Cần viết test fixture cleanup thật bằng `try/finally` — các bước chú thích trên là **khung integration test**, không phải một method biên dịch độc lập. Đừng nhầm `okhttp3.mockwebserver.Dispatcher` của **test server** với `okhttp3.Dispatcher` của **OkHttp client**; chúng điều khiển hai phía hoàn toàn khác nhau.

Nếu muốn test trực tiếp OkHttp async queue, dùng `OkHttpClient.Builder.dispatcher(...)`, `Call.enqueue(...)` và quan sát `queuedCallsCount`/`runningCallsCount` trong lúc test server cố ý chưa release response. Với synchronous `execute()`, quan sát caller thread pool thay vì kết luận từ async queue. Luôn đóng `Response` trong callback, dọn client/HTTP stub lifecycle theo version.


## 42. Ma trận kiểm thử những failure modes liên quan pool và thread

| ID | Kịch bản test | Expected evidence | Không được kết luận nhầm |
|---|---|---|---|
| POOL-01 | Một connection active, second waits rồi times out | Pending metric tăng; stub chỉ thấy first request | Không phải upstream HTTP 503 |
| POOL-02 | Pending queue max=1, third arrives | Third rejected early; no third stub request | Queue full khác pending timeout |
| POOL-03 | First response complete, second pending | Second được lease sau release | Không phải TCP routing |
| POOL-04 | Slow upstream response | Active hold time/pending↑, response p99↑ | Tăng pool không giải quyết upstream |
| POOL-05 | 100 HTTP 500 error bodies not consumed in custom handler | Leased connections có thể không trả | Need response release |
| POOL-06 | 1000 small 200 responses consumed | Active/pending trở baseline | Không leak |
| POOL-07 | Cancel streaming response | Connection released/closed theo contract | Không giả định synchronous immediate release |
| POOL-08 | SSE stream shared with short GET | GET pending khi SSE chiếm slots | Tách policy theo traffic |
| POOL-09 | 2 clients vô tình tạo 2 providers | Metrics/tổng FD tăng | Check client lifecycle |
| POOL-10 | Pool disposed while requests active | Defined shutdown/rejection behavior | Không gọi là DNS issue |
| POOL-11 | HTTP/2 server max streams reached | Pending streams, few TCP sockets | Stream capacity khác connections |
| POOL-12 | Connection pool configured but builder overwritten | Metrics của pool target = 0 | Actual connector không dùng provider |
| LOOP-01 | `block()` trên marked Reactor thread | `IllegalStateException` | Không phải HTTP response |
| LOOP-02 | `Thread.sleep` trong Netty callback | Loop stalls; BlockHound/thread dump evidence | Không giải quyết bằng socket pool |
| LOOP-03 | JDBC blocking trong WebClient `map` | Event-loop pending tasks↑ | Offload đúng stage |
| LOOP-04 | JDBC offload tới boundedElastic | Loop responsive, blocking queue observable | Offload không tăng DB capacity |
| LOOP-05 | CPU-bound body parser trên event loop | High task latency/CPU, no Thread.sleep stack | Không phải luôn blocking syscall |
| LOOP-06 | GC long pause | Latency spikes + JFR GC evidence | Không blame individual callback |
| LOOP-07 | Container CPU throttling | Event-loop pending↑ + throttled periods | Không tự tăng event loops |
| THREAD-01 | Tomcat 200 workers, Apache route 10 | Many servlet WAITING on lease | Tăng servlet threads không tăng route cap |
| THREAD-02 | Fixed executor 4 tasks wait nested futures | No progress; nested tasks queued | Executor deadlock/starvation |
| THREAD-03 | JDK sendAsync callback blocking executor | Futures/callbacks lag, executor queue↑ | Không phải Apache lease |
| THREAD-04 | OkHttp.enqueue per-host limit 8 | Dispatcher queued↑ | Không phải idle connection pool thiếu |
| THREAD-05 | OkHttp.execute synchronous | Caller threads blocked, async queue may be 0 | Async Dispatcher không bảo vệ sync calls giống nhau |
| THREAD-06 | Too many native threads | JVM OS/pids error | Không phải HTTP 429 |
| THREAD-07 | FD exhaustion | Too many open files; connect failures | Không chỉ tăng maxConnections |
| RETRY-01 | Pool acquire timeout triggering immediate retry | Attempts/s and pending↑ | Retry storm local |
| RETRY-02 | Cancel during retry backoff | No executed next attempt | Scheduled khác executed |
| RETRY-03 | HTTP 429 Retry-After | Delay within deadline | Not blind retry |
| RETRY-04 | POST read timeout after request send | Unknown remote outcome | Không auto retry |
| REACTIVE-01 | Cold Mono never subscribed | 0 HTTP request | Không đo network khi dựng Mono |
| REACTIVE-02 | Same Mono subscribed twice | Often 2 HTTP calls | Subscription semantics |
| REACTIVE-03 | bodyToMono decode error after 200 | HTTP attempt success, op failure | Không chỉ dựa HTTP status |
| REACTIVE-04 | DataBuffer manually discarded | Must release owned pooled buffer | Không double release |
| HTTP2-01 | Two TCP connections serve 100 streams | Stream metrics/capacity | 2 sockets≠2 HTTP requests |
| HTTP2-02 | Flow-control blocked reader | Stream hold↑, other streams possibly affected | Check bytes/read demand |
| SECURITY-01 | Arbitrary URL creates many pool keys | High cardinality/FDs risk | SSRF and bounded destination policy |
| SECURITY-02 | TLS/proxy change rebuilds connector | Pool/timers different | Validate actual factory/connector |

### 42.1. Định nghĩa test PASS tốt

Một test chỉ nhìn `assertThrows(TimeoutException.class)` chưa đủ:
- Phải biết timeout xảy ra ở **pool acquire** hay **response**.
- HTTP server stub nên ghi count/headers/body nếu request đã đến.
- Metrics pool active/pending phải được đo khi thực sự saturate.
- Cancellation/cleanup được kiểm eventual-within-deadline.
- Assertion không dựa message nguyên văn thay đổi giữa versions.
- Test không dùng production partner để cố ý giữ 100 connections.
- Test có timeout test-level và cleanup ở `finally`.
- Nếu stress test có concurrency races, assertion phải tách deterministic invariants và statistical distribution.

### 42.2. Unit test scheduler khác integration test socket

`StepVerifier.withVirtualTime` tốt để test operator retry/backoff timers, nhưng **không** làm TCP connection acquisition/Netty pool wall-clock chạy theo virtual time mặc định. Khi cần kiểm `pendingAcquireTimeout` thật, chạy integration test với local HTTP listener, deterministic latch và bounded real timeout như mục 40. **Không** coi test virtual time không chạy socket là proof pool healthy.

## 43. Những hiểu lầm và anti-pattern quan trọng

1. **“Pool acquire timeout là connect timeout.”** Khác phase và config.
2. **“Acquire timeout chắc chắn request đã tới partner.”** Có thể chưa gửi.
3. **“Không có HTTP status nghĩa upstream trả 503.”** Không.
4. **“Active=max chứng minh maxConnections quá nhỏ.”** Có thể hold time/leak/blocked loop.
5. **“Pending=0 trong một scrape nghĩa chưa từng pending.”** Burst có thể bị bỏ lỡ.
6. **“Tăng maxConnections luôn tăng throughput.”** Có thể làm upstream/FD/CPU quá tải.
7. **“Tăng pendingAcquireMaxCount tạo thêm capacity.”** Chỉ thêm queue.
8. **“pending=-1 an toàn vì request sẽ được chờ.”** Rủi ro unbounded backlog.
9. **“Tăng pendingAcquireTimeout làm end-to-end nhanh hơn.”** Có thể làm p99 chậm hơn.
10. **“Response timeout giới hạn cả thời gian chờ pool.”** Không.
11. **“connectTimeout đồng nghĩa TLS handshake timeout.”** Có thể khác theo backend.
12. **“Operation timeout bao tự động mọi retries và database.”** Tùy vị trí/contract.
13. **“HTTP 200 là client operation thành công.”** DTO/body validation có thể fail.
14. **“Headers arrived là connection đã trở về pool.”** Body còn đang đọc/stream.
15. **“Spring luôn release mọi DataBuffer mà custom code sở hữu.”** Không mặc nhiên.
16. **“Quên close OkHttp Response không ảnh hưởng pool.”** Có thể leak.
17. **“Apache CloseableHttpResponse không cần close.”** Phải quản lý lifecycle.
18. **“HTTP/2 một socket chỉ phục vụ một request.”** Có nhiều streams.
19. **“maxConnections=20 nghĩa tối đa 20 WebClient operations với HTTP/2.”** Không.
20. **“SSE và short GET có cùng hold-time profile.”** Không.
21. **“Event loop là thread pool cho blocking work.”** Dành cho I/O events.
22. **“WebFlux tạo một thread mới cho mỗi request.”** Không.
23. **“block() trong WebFlux controller là an toàn nếu timeout=1s.”** Nó block event loop.
24. **“block() ném IllegalStateException nghĩa server đã trả 500.”** Local operator failure.
25. **“Thread.sleep trên event loop luôn bị Reactor phát hiện.”** Không mặc nhiên.
26. **“Không dùng block() thì không có event-loop starvation.”** JDBC/locks/CPU parser vẫn có.
27. **“BlockHound chắc chắn bắt mọi lỗi event loop.”** Có giới hạn instrumentation.
28. **“CPU trung bình thấp chứng minh event loop không block.”** Thread specific/blocking.
29. **“eventloop.pending.tasks cao chứng minh JDBC blocking.”** Có thể CPU throttling/GC.
30. **“Tăng số event loops là fix cho JDBC blocking.”** Cần loại bỏ/offload blocking.
31. **“publishOn và subscribeOn là cùng một phép chuyển thread.”** Scopes khác.
32. **“Mono.fromCallable chạy khi method được gọi.”** Chạy khi subscribe.
33. **“boundedElastic là unlimited threads.”** Có bounds và queue.
34. **“Offload 1000 JDBC calls làm DB chịu 1000 concurrency.”** DB pool vẫn giới hạn.
35. **“Tạo scheduler mỗi request tối ưu isolation.”** Thread/resource leak.
36. **“Schedulers.parallel() dành cho blocking JDBC.”** Dành cho CPU-oriented work.
37. **“flatMap(...,8) là global max 8 outbound requests.”** Per subscription/chain.
38. **“Reactive backpressure tự đảm bảo upstream QPS quota.”** Không.
39. **“Người dùng cancel là remote operation rollback.”** Không bảo đảm.
40. **“Retry on acquire failure luôn khắc phục lỗi.”** Có thể khuếch đại overload.
41. **“Retry scheduled nghĩa request đã gửi.”** Không, có cancel/backoff.
42. **“Resilience4j maxAttempts=3 cho ba retries thêm.”** Bao gồm initial.
43. **“Reactor Retry.backoff(2) cho tổng hai attempts.”** Hai retries thêm.
44. **“Một HTTP/1.1 pool 10×200ms có thể phục vụ 100 req/s.”** Năng lực lý tưởng ~50/s.
45. **“Tăng Tomcat maxThreads sẽ tạo thêm Apache route connections.”** Không.
46. **“Spring RestClient luôn dùng Reactor Netty pool.”** Phụ thuộc request factory.
47. **“Feign RetryableException có nghĩa thiếu thread.”** Có thể nhiều nguyên nhân.
48. **“OkHttp maxIdleConnections là maximum active concurrency.”** Không.
49. **“OkHttp Dispatcher maxRequests áp giống nhau cho enqueue và execute.”** Không.
50. **“Số async Dispatcher queued=0 chứng minh sync calls không bị nghẽn.”** Không.
51. **“JDK HttpClient 17 có Apache lease timeout knob.”** Không cùng API.
52. **“Java 17 có virtual threads GA.”** Java 21.
53. **“Virtual threads tăng upstream capacity vô hạn.”** Không.
54. **“CompletableFuture.orTimeout chứng minh request bị cancel ở network.”** Không mặc nhiên.
55. **“Thread dump một lần luôn đủ xác định deadlock.”** Cần nhiều snapshots/owner locks.
56. **“JFR artifacts có thể đăng public không sao.”** Có nội dung nội bộ nhạy cảm.
57. **“Gauge pending phải dùng rate như counter.”** Không.
58. **“Một Timer.find theo tên là tổng mọi tag series.”** Không.
59. **“Metric HTTP span/error ratio thay business SLO.”** Một operation có nhiều attempts.
60. **“Chỉ cần sửa pool, không cần kiểm response body lifecycle.”** Có thể leak liên tục.
61. **“Tăng connections không tạo FD/ephemeral port pressure.”** Có.
62. **“Restart Pod luôn sửa pool acquire timeout.”** Có thể che leak tạm và gây cold start.
63. **“Cùng maxConnections nhưng không biết HTTP version vẫn sizing chính xác.”** Không.
64. **“A single WebClient builder config chắc chắn là connector runtime.”** Builder có thể bị replace.
65. **“Một lỗi resource từ client nên ghi HTTP 503 do partner.”** Không có HTTP response.
66. **“Gỡ bỏ timeout giúp điều tra dễ hơn.”** Tăng rủi ro treo/deadline violation.
67. **“Nhiều requests đang pending chứng minh server nhận chúng.”** Chưa acquired.
68. **“Tắt tracing/security/retries bừa là mitigation.”** Change cần owner/rollback.
69. **“Pool active=0 nhưng all requests slow chắc chắn network khỏe.”** Có thể executor starvation trước pool.
70. **“Incident đóng khi một GET 200.”** Cần SLO/pool/threads/cancel/retry evidence liên tục.

## 44. Checklist đưa giải pháp vào production

### 44.1. Phân tầng và timeout

- [ ] Dùng đúng backend/connector: Reactor Netty, Apache HC5, OkHttp hoặc JDK.
- [ ] Phân biệt pool acquire, connect, TLS, response và overall operation deadlines.
- [ ] Có error_type enum cho local pool/rejection/event-loop/TCP/TLS/HTTP.
- [ ] Không tạo HTTP 503 giả nếu chưa có HTTP response.
- [ ] Có total operation timeout bao pending, backoff, decoding, business validation.
- [ ] Retry budget và max attempts theo idempotency/partner contract.
- [ ] Không retry pool acquire timeout vô hạn.
- [ ] Có bounded queues/concurrency/permits và load shedding policy.
- [ ] Streaming/SSE download có riêng hold-time/concurrency policy nếu cần.
- [ ] Response body có consume/cancel/close/release đúng ở mọi paths.

### 44.2. Reactor/WebClient/event loop

- [ ] ConnectionProvider name, maxConnections và per-destination scope có tài liệu.
- [ ] pendingAcquireMaxCount bounded (không -1 trừ khi có rationale và guard).
- [ ] pendingAcquireTimeout nhỏ hơn remaining business deadline.
- [ ] Response timeout/connection idle/lifetime policy được load-test.
- [ ] WebClient thật dùng connector/provider đã config, không builder bị replace.
- [ ] Micrometer/Reactor Netty pool metrics export đúng version.
- [ ] Theo dõi active/idle/max/pending/pending duration/rejections.
- [ ] Theo dõi event-loop pending tasks và CPU throttle/GC context.
- [ ] Không `block()`/JDBC/Thread.sleep/file I/O trên Netty event loop.
- [ ] Blocking adapters được offload bằng fromCallable + subscribeOn.
- [ ] BoundedElastic/dedicated schedulers có giới hạn và lifecycle owner.
- [ ] Không new Scheduler/ConnectionProvider/WebClient mỗi request.
- [ ] publishOn/subscribeOn operator placement được test.
- [ ] Cancellation sau timeout không giữ connection vô hạn.
- [ ] HTTP/2 stream limits/flow control được đo nếu bật HTTP/2.
- [ ] DataBuffer pooled ownership/discard handling đúng.
- [ ] Long-lived stream và short request resource isolation được review.

### 44.3. Blocking stacks/threads/resources

- [ ] Apache HC5 total/per-route limits phù hợp traffic.
- [ ] ConnectionRequestTimeout khác connect/response timeout.
- [ ] PoolStats leased/available/pending/max có instrumentation.
- [ ] Response handler/CloseableHttpResponse được close.
- [ ] Tomcat/Jetty request workers, queue/backlog được monitor.
- [ ] Worker pool size/queue/rejections có metrics.
- [ ] Không có nested future.get()/join() deadlock trên cùng executor nhỏ.
- [ ] JDK HttpClient executor customization có lifecycle/async callback review.
- [ ] OkHttp Dispatcher metrics phân biệt enqueue vs execute.
- [ ] OkHttp Response/ResponseBody close trên success/error/cancel.
- [ ] CPU quota/throttling, heap/GC, direct memory, FDs, native threads được kiểm.
- [ ] Không coi Java 17 có virtual threads support như Java 21.
- [ ] HTTP clients không tự spawn unlimited pools/schedulers do bean lifecycle.

### 44.4. Tests/operations/security

- [ ] Integration test maxConnections=1 + pending acquire timeout.
- [ ] Test pending queue full/fail fast khác acquire timeout.
- [ ] Test first response release cho second request hoàn thành.
- [ ] Test 1000 status 4xx/5xx responses không leak connection.
- [ ] Test streaming cancellation và buffer release.
- [ ] BlockHound/NonBlocking test cho codepath WebFlux khi khả thi.
- [ ] Test 100 concurrent callers, pool/threads/p99/error bounds.
- [ ] Test Apache per-route=1 và Tomcat worker saturation separately.
- [ ] Test JDK async executor starvation và recovery.
- [ ] Test OkHttp Dispatcher per-host queue vs sync execute.
- [ ] Test HTTP/2 max streams khi production dùng HTTP/2.
- [ ] Test retry storm/cancel/backoff/429 Retry-After.
- [ ] Test POST unknown outcome/idempotency.
- [ ] No test sends stalled requests to production dependency.
- [ ] Thread dump/JFR có quyền, sanitize, retention và cleanup.
- [ ] Metric labels không chứa tenantId/orderId/raw URLs/token.
- [ ] Pool/connector version upgrades regression tests and metrics naming.
- [ ] Incident runbook có baseline, mitigation canary, rollback, post-validation.
- [ ] Change owner và upstream capacity/quotas được xác nhận.
- [ ] Business success/p95/p99 và dependency signals phục hồi sau fix.

## 45. Câu hỏi và bài tập tự kiểm tra

1. Pool acquire timeout và TCP connect timeout khác nhau ở điểm nào?
2. Nếu request pending rồi timeout, partner có chắc đã nhận HTTP headers chưa?
3. Vì sao `active=max, idle=0, pending↑` chưa chứng minh cần tăng maxConnections?
4. Pending queue full và pending acquire timeout có thể xảy ra đồng thời không?
5. `pendingAcquireMaxCount(-1)` có tác động gì tới memory và p99?
6. `pendingAcquireTimeout(500ms)` có giới hạn thời gian đọc response body không?
7. Một response 200 headers đã về nhưng body chưa đọc hết thì connection có idle chưa?
8. Tại sao response streams lâu có thể làm short GET bị nghẽn?
9. Với 10 HTTP/1.1 connections, hold time 200ms, tính năng lực lý tưởng (requests/s).
10. Với nhu cầu 80 requests/s nhưng pool có năng lực 50/s, backlog tăng xấp xỉ bao nhiêu mỗi giây trong mô hình lý tưởng?
11. Little's Law áp trên operations, attempts và HTTP streams khác nhau thế nào?
12. Tại sao không lấy business operation p99 nhân HTTP attempt QPS để ra concurrency?
13. HTTP/2 làm thay đổi giả định “một connection = một request” ra sao?
14. `SETTINGS_MAX_CONCURRENT_STREAMS` ảnh hưởng pending streams thế nào?
15. Reactor Netty metrics nào cho biết active, idle, max và pending connections?
16. `pending.connections.time` là timer hay gauge? Dùng PromQL gì để tính p95 nếu có bucket?
17. `reactor.netty.eventloop.pending.tasks` cho biết điều gì? Nó có tự chứng minh blocking call không?
18. Tại sao một event loop thread bị block có thể ảnh hưởng nhiều HTTP connections?
19. `Mono.block()` trên Netty marked NonBlocking thread có thể ném ngoại lệ gì?
20. Vì sao `Thread.sleep()`/JDBC trên Netty event loop có thể không ném Reactor `IllegalStateException` ngay?
21. BlockHound giúp phát hiện loại vấn đề gì và có giới hạn nào?
22. `Schedulers.isInNonBlockingThread()` có đủ làm production security policy không?
23. Sửa WebFlux controller dùng `block()` như thế nào?
24. `Mono.fromCallable(...).subscribeOn(boundedElastic)` khác `Mono.just(blockingCall())` ra sao?
25. `publishOn` khác `subscribeOn` về vị trí tác động thế nào?
26. Tại sao `boundedElastic` không phải unlimited capacity?
27. Vì sao tạo `newBoundedElastic` mỗi HTTP request là resource leak risk?
28. `Schedulers.parallel()` có phù hợp cho JDBC blocking không?
29. Nếu DB pool=10 mà boundedElastic có 100 workers, nghẽn sẽ chuyển sang đâu?
30. `flatMap(...,8)` giới hạn concurrency trong một stream hay toàn service?
31. Khi nào cần shared Bulkhead thay vì mỗi publisher tự dùng flatMap concurrency?
32. Thế nào là “long-running stream” và tại sao không nên dùng chung budget short calls?
33. Spring `exchangeToMono` giúp manage response body lifecycle ra sao?
34. Khi tự xử lý `DataBuffer`, điều kiện nào phải release?
35. Vì sao cancel một `Flux` không thể coi là remote side effect rollback?
36. Apache HC5 `maxConnTotal` và `maxConnPerRoute` khác nhau thế nào?
37. `RequestConfig#setConnectionRequestTimeout` đo phần chờ nào?
38. `ConnectionConfig#setConnectTimeout` đo phần nào?
39. Apache `PoolStats#getLeased/getAvailable/getPending/getMax` giúp chẩn đoán gì?
40. Vì sao `HttpComponentsClientHttpRequestFactory` khác Reactor Netty connector?
41. Nếu 200 servlet threads chờ Apache pool 10 slots, tăng Tomcat maxThreads có thể có tác động gì?
42. Dùng `jcmd Thread.print` xác minh pool lease wait và nested executor deadlock thế nào?
43. JDK HttpClient `sendAsync` có bỏ mọi nhu cầu thread/executor không?
44. `HttpClient.Builder.executor` của JDK 17 có thể trở thành bottleneck thế nào?
45. Vì sao `CompletableFuture.orTimeout` không chứng minh network request đã bị hủy?
46. OkHttp `Dispatcher.maxRequestsPerHost` chủ yếu điều tiết async hay sync calls?
47. `OkHttp.ConnectionPool.maxIdleConnections` có phải max concurrent requests không?
48. Nếu quên `Response.close()` trong OkHttp, hệ quả với connection reuse thế nào?
49. Vì sao `OkHttp.execute()` vẫn làm cạn caller servlet threads dù Dispatcher queuedCalls thấp?
50. Retry pool acquire timeout ngay lập tức có thể gây vòng lặp tự khuếch đại thế nào?
51. 100 ops/s với 50% retry một lần tạo bao nhiêu attempt invocations/s?
52. Nếu pool capacity ~100 attempts/s mà traffic 150/s, cần thay retry/concurrency policy như thế nào?
53. Tại sao 429 Retry-After phải được giới hạn bởi overall deadline?
54. Pool acquire reject trước network có nên ghi `http.response.status_code=503` không?
55. Phân biệt `retry_scheduled` và `retry_executed` khi caller cancel trong backoff.
56. Một GET có HTTP 200 nhưng body decode fail thuộc success hay failure theo business operation?
57. Metrics nào phân biệt event-loop block với upstream response thật sự chậm?
58. CPU cgroup throttling có thể khiến event-loop pending tasks tăng dù không có JDBC call không?
59. Khi nào nên lấy JFR thay vì chỉ thread dump, và phải bảo vệ file JFR thế nào?
60. Một Docker/Kubernetes Pod bị `Too many open files`: tăng maxConnections có phải remediation đúng không?
61. Trong test pool max=1, làm sao chứng minh second request chưa đến server khi timeout?
62. Vì sao test virtual time không đủ chứng minh Netty connection pool timeout thực?
63. Cần test cleanup/cancellation với bounded polling deadline thay vì assert active=0 tức thời như thế nào?
64. Đề xuất 3 signal phân biệt CPU-bound parser, blocking JDBC và slow upstream.
65. Tại sao app-level admission rejection có thể trả inbound HTTP 503 dù chưa outbound HTTP request?
66. Phân biệt một WebClient bean được cấu hình pool đúng với actual runtime connector thật.
67. Khi nào HTTP/2 stream contention khác pool socket exhaustion?
68. Vì sao chọn pendingAcquireMaxCount lớn không thay thế backpressure/concurrency budget?
69. Trong production, khi nào tăng per-route cap là hợp lý và cần kiểm partner quota nào?
70. Có cần thay pool settings để giải quyết deadlock khi 4 executor tasks cùng wait nestedFuture.get() không?

### 45.1. Bài tập A — tính dung lượng, queue và latency

Cho dữ liệu:

```text
HTTP protocol       = HTTP/1.1
Pool maxConnections = 12
Mean hold time      = 300 ms
Incoming QPS        = 75 requests/s
Pending capacity    = 24
Acquire timeout     = 400 ms
P99 upstream time   = 900 ms
```

**Yêu cầu:**
- Tính năng lực lý tưởng trung bình: `12 / 0.3 = 40 requests/s`.
- Tính excess arrival intensity: `75 - 40 = 35 requests/s` khi không có feedback/variance.
- Giải thích vì sao queue có thể đầy ngay cả trước khi một số requests hết acquire timeout.
- Phân tích tại sao p99 upstream 900ms có thể làm burst capacity tệ hơn mean.
- Đề xuất data cần thu trước khi tăng pool từ 12 lên 24.
- Thiết kế per-partner admission control/timeout policy trong overall deadline 2s.
- Nêu hai rủi ro khi tăng pool mà upstream quota chỉ cho 40 requests/s.

**Tiêu chí:** phép tính đúng nhưng không coi mô hình `connections / average hold time` là dự báo chính xác cho mọi burst/service-time distribution.

### 45.2. Bài tập B — viết test pool acquisition như mục 40

Tạo local HTTP server giữ một response bằng `Mono.never()` hoặc một controlled latch. Dùng Reactor Netty `ConnectionProvider.maxConnections(1)`, `pendingAcquireMaxCount(1)` và timeout 200ms.

Test ba requests:
1. First request arrives; server count=1; response kept open.
2. Second request waits/timeout; no second server request.
3. Third request ở thời điểm second còn pending bị rejected vì queue full.

Sau đó release/cancel first và verify provider returns resources. **Phải làm thứ tự có latch/controlled timing**; test dùng random sleep để “chắc queue đã đầy” dễ flaky. Đối chiếu cause chain với exact version; không assert arbitrary exception message.

### 45.3. Bài tập C — cứu event loop khỏi JDBC blocking

Cho code:

```java
public Mono<PriceDto> getPrice(String id) {
    return webClient.get().uri("/price/{id}", id)
        .retrieve().bodyToMono(PriceDto.class)
        .map(dto -> {
            jdbcAuditRepository.save(dto);
            return dto;
        });
}
```

**Yêu cầu:**
- Chỉ ra blocking stage.
- Viết lại với `flatMap` + `Mono.fromCallable` + `subscribeOn(boundedElastic)`.
- Thêm Bulkhead hoặc shared semaphore sao cho số JDBC operations đồng thời không vượt DB capacity.
- Test error/cancel không ghi operation success giả.
- Benchmark p95/p99, pool pending, eventloop.pending.tasks, DB pool waits trước/sau.
- Giải thích vì sao chỉ tăng `ioWorkerCount` không phải solution gốc.

### 45.4. Bài tập D — Apache HC5 và Tomcat bị nghẽn

Một Spring MVC deployment:
- Tomcat max workers 200.
- Apache HC5 maxConnTotal 120, maxConnPerRoute 12.
- Partner p99 response 2s, business deadline 1s.
- Burst 150 callers cùng đợi.

Hãy lập bảng **bằng chứng → giả thuyết → thử nghiệm → mitigation/rollback** cho lease timeout, body leak và upstream latency. Có test HTTP stub trả body chậm với limit per route. Đề xuất data cần thiết trước khi thay `setMaxConnPerRoute`, và giải thích vì sao business deadline 1s không phù hợp nếu dependency p99 2s.

### 45.5. Bài tập E — OkHttp và JDK HttpClient không giống Reactor Netty

Tạo hai nhóm tests:
- **OkHttp:** một host có nhiều `enqueue()`; đo `queuedCallsCount` và `runningCallsCount` khi `Dispatcher.maxRequestsPerHost=2`. Sau đó thử `execute()` từ nhiều caller threads và ghi sự khác biệt.
- **JDK 17:** dùng `sendAsync` với custom bounded executor và một completion callback chậm, đo queue/latency. Thử `send()` trên servlet worker và so behavior.

Không thay `ConnectionPool.maxIdleConnections` rồi tuyên bố đã giới hạn all OkHttp concurrency. Bảo đảm `Response.close()` và HTTP local stub cleanup.

### 45.6. Bài tập F — incident runbook 15 phút đầu

Giả định dashboard hiển thị:

```text
partner = catalog
business success 99.9% → 94.0%
operation p99 500 ms → 9 s
Netty active connections 20 / max 20
Netty pending connections 0 → 80
Netty eventloop pending tasks 0 → 300
CPU average only 30%
partner p95 response headers = 80 ms
```

Hãy xây runbook gồm:
- **0–3 phút:** protected business operations, error classification và blast radius.
- **3–5 phút:** verify actual connection provider/HTTP protocol/pool scope.
- **5–8 phút:** thread dumps/JFR, event loop stacks, response body completion và CPU throttle.
- **8–10 phút:** kiểm retry amplification và backoff/cancellation.
- **10–13 phút:** canary mitigation (remove blocking code/offload có bounds, limit concurrency); rollback nếu xấu.
- **13–15 phút:** xác minh end-to-end business SLO, pool pending/rejections, eventloop tasks, upstream load và resource cleanup.

Mốc phút là bài tập điều phối incident, không cam kết giải quyết mọi root cause trong 15 phút. Với payment side effects, ưu tiên ngăn ghi trùng và reconciliation hơn “tăng throughput bằng mọi giá”.

## 46. Tài liệu chính thức, API và nguồn đối chiếu

### 46.1. Reactor Netty, Spring WebClient và Project Reactor

- **Reactor Netty — TCP Client / Connection Pool:** `ConnectionProvider`, `maxConnections`, `pendingAcquireMaxCount`, `pendingAcquireTimeout`, idle/lifetime và metrics. https://projectreactor.io/docs/netty/release/reference/tcp-client.html
- **Reactor Netty — HTTP Client:** `HttpClient.create(provider)`, response timeout, pooling, metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Reactor Netty — Observability:** ConnectionProvider active/idle/pending, pending acquire timer, event-loop pending tasks và HTTP/2 stream metrics. https://projectreactor.io/docs/netty/release/reference/observability.html
- **Reactor Netty — ConnectionProvider Javadoc:** builder/configuration, disposal và ownership. https://projectreactor.io/docs/netty/release/api/reactor/netty/resources/ConnectionProvider.html
- **Project Reactor — Reference Guide:** scheduling/threading, reactive flows, blocking workaround `Mono.fromCallable(...).subscribeOn(boundedElastic())`. https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html
- **Project Reactor — Mono API:** `block`, `timeout`, `doFinally`, `retryWhen`, `fromCallable`. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Project Reactor — Schedulers API:** `isInNonBlockingThread`, `newBoundedElastic`, `boundedElastic`. https://projectreactor.io/docs/core/release/api/reactor/core/scheduler/Schedulers.html
- **Project Reactor — Testing:** `StepVerifier`, controlled publishers, virtual time and reactive assertions. https://projectreactor.io/docs/core/release/reference/testing.html
- **Spring Framework — WebClient:** `retrieve`, `exchangeToMono`, body consumption and error mapping. https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html
- **Spring Framework — WebClient exchange:** response lifecycle and resource handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebFlux Controller:** Mono/Flux return types, nonblocking request handling. https://docs.spring.io/spring-framework/reference/web/webflux/controller/ann-methods/return-types.html
- **Spring Framework — Data Buffers and Codecs:** pooled DataBuffer ownership, `DataBufferUtils.release` và discard hooks. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Spring Boot — Metrics / Actuator:** Micrometer instrumentation, Prometheus and HTTP observations. https://docs.spring.io/spring-boot/reference/actuator/metrics.html
- **BlockHound project:** blocking operation detection in Reactor-marked nonblocking threads. https://github.com/reactor/BlockHound

### 46.2. Apache HttpClient 5 và Spring blocking clients

- **Apache HttpClient 5 — Connection management:** Classic/async pooling, per route/total connections và reuse. https://hc.apache.org/httpcomponents-client-5.6.x/connection-management.html
- **Apache HC5 — PoolingHttpClientConnectionManagerBuilder:** limits and connection configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManagerBuilder.html
- **Apache HC5 — RequestConfig.Builder:** `setConnectionRequestTimeout` vs deprecated connect timeout. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.Builder.html
- **Apache HC5 — ConnectionConfig.Builder:** `setConnectTimeout`/socket configuration. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/ConnectionConfig.Builder.html
- **Apache HC5 — PoolStats:** leased/available/pending/max counters. https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/pool/PoolStats.html
- **Spring Framework — REST Clients:** RestClient, RestTemplate, request factories and lifecycle. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HttpComponentsClientHttpRequestFactory:** Apache HC5 transport adapter. https://docs.spring.io/spring-framework/docs/6.2.10/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html

### 46.3. JDK 17, OkHttp, diagnostics và HTTP protocol

- **Java SE 17 — HttpClient.Builder:** `executor(Executor)`, connectTimeout, redirect policy. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.Builder.html
- **Java SE 17 — HttpClient:** `send`, `sendAsync`, interruption/cancellation and BodyHandlers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — CompletableFuture:** `orTimeout` và asynchronous dependent stages. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- **Java SE 17 — jcmd:** JVM thread dump và JFR control. https://docs.oracle.com/en/java/javase/17/docs/specs/man/jcmd.html
- **Java Mission Control / JFR:** profiling/flight recorder and Java thread activity. https://docs.oracle.com/javacomponents/jmc/
- **OkHttp — Dispatcher API:** async maxRequests/maxRequestsPerHost/queuedCalls/runningCalls. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-dispatcher/
- **OkHttp — Connection Pool API:** idle connection reuse and maxIdleConnections. https://square.github.io/okhttp/5.x/okhttp/okhttp3/-connection-pool/
- **OkHttp — Connections:** connection lifecycle and pooling. https://square.github.io/okhttp/features/connections/
- **OkHttp — EventListener:** DNS/connect/TLS/connectionAcquired, request and response events. https://square.github.io/okhttp/features/events/
- **RFC 9113 — HTTP/2:** stream multiplexing, flow control and SETTINGS_MAX_CONCURRENT_STREAMS. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** status, safe/idempotent methods, Retry-After and errors. https://www.rfc-editor.org/rfc/rfc9110
- **Prometheus — Histograms and Summaries:** rates, histogram_quantile and aggregation considerations. https://prometheus.io/docs/practices/histograms/

### 46.4. SLO, concurrency và vận hành

- **Resilience4j — Retry:** `maxAttempts`, retry policy, wait/backoff and events. https://resilience4j.readme.io/docs/retry
- **Resilience4j — Bulkhead:** concurrent request limits and waiting policy. https://resilience4j.readme.io/docs/bulkhead
- **Micrometer — Timer:** request/operation duration and histogram semantics. https://docs.micrometer.io/micrometer/reference/concepts/timers.html
- **OpenTelemetry — HTTP spans:** HTTP client attempts, request errors and status semantics. https://opentelemetry.io/docs/specs/semconv/http/http-spans/
- **Kubernetes — Resource Management:** CPU/memory limits and requests. https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/
- **OWASP — Logging Cheat Sheet:** secrets/PII redaction in thread dumps/logs/error handling. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

## 47. Kết luận: một timeout phải được đặt đúng hàng đợi và đúng thread

Khi thấy **pool acquire timeout, thiếu thread hoặc event loop bị chặn**, hãy trả lời năm câu hỏi:

1. **Request đang chờ cái gì?** Chờ servlet/worker thread, Reactor scheduler, pool connection/HTTP2 stream, TCP connect, TLS handshake hay response body? Chỉ có thể “sửa” đúng nếu biết phase.
2. **Ai đang giữ tài nguyên và trong bao lâu?** Active/pending/idle pool, body streaming/cleanup, executor blocked stacks, JDBC/DB pool, event-loop pending tasks và CPU/GC pressure.
3. **Có tải khuếch đại không?** Retry attempts, fan-out, nested policies, synchronous blocking, high-cardinality clients/providers hoặc pooled connection reuse sai?
4. **Can thiệp có an toàn không?** Bounded queue/admission, correct cancellation, total deadline, offload blocking work, restore response release; không tăng sockets/threads/retries mà bỏ qua downstream quota và FD/CPU limits.
5. **Làm sao chứng minh đã phục hồi?** Business success + p95/p99, pool pending/rejections/hold time, event-loop tasks, worker pool queue, upstream load, resource cleanup và HTTP stub tests chứng minh request nào thực sự được gửi.

**Ghi nhớ:** Một request hết hạn **khi xin connection** có thể chưa hề gửi HTTP; một response đã có headers vẫn có thể **giữ connection vì body chưa được tiêu thụ**; một Netty event loop bị block có thể làm **nhiều connections chậm đồng thời**, tạo ra pool acquire timeout thứ cấp. **Giải quyết nguyên nhân giữ tài nguyên và queueing trước, sau đó mới sizing pool/threads theo SLO, protocol và upstream capacity.** Đây là cách tránh biến một sự cố hiệu năng cục bộ thành retry storm hoặc outage dây chuyền.





