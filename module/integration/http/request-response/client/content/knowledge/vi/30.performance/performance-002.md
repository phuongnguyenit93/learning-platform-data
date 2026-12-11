# So sánh client với cùng timeout, pool, TLS và chính sách retry

## 1. Bối cảnh: vì sao một benchmark HTTP client rất dễ sai?

Bài thuộc chương **Hiệu năng** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module này tập trung thiết kế HTTP client tin cậy cho tích hợp dịch vụ: từ URI, header, HTTP method, response, xác thực đến timeout, retry, connection pooling, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.

Một nhóm đang cân nhắc chọn giữa:

- `java.net.http.HttpClient` của JDK 17;
- Apache HttpClient 5 dùng trực tiếp hoặc phía dưới Spring `RestClient`;
- Spring `RestClient` dùng JDK request factory;
- Spring `WebClient` với Reactor Netty.

Báo cáo ban đầu ghi:

```text
JDK HttpClient:      22 ms/request
Spring RestClient:   35 ms/request
Spring WebClient:    14 ms/request
```

Nhìn qua, người đọc dễ kết luận WebClient nhanh nhất. Nhưng chưa có thông tin:

- JDK dùng HTTP/1.1, WebClient dùng HTTP/2 hay cùng HTTP/1.1?
- Có TLS thật không? Có tái sử dụng kết nối và TLS session không?
- Kích thước request/response, body decode, JSON mapper có giống nhau?
- Connect/read/request timeout được đặt ở đâu? Timeout đó có thực sự cùng ý nghĩa?
- Apache có pool tối đa 20 connections, Reactor Netty 100, JDK không giới hạn tổng concurrent connections tương ứng?
- Một bên tắt retry còn một bên thử ba lần khi HTTP 503?
- Thời gian báo cáo được đo đến response headers hay đọc xong body?
- Mức tải đồng thời, độ dài warm-up, JVM flags và hệ thống chạy benchmark có giống nhau?
- Đã đo p95/p99, lỗi, số request vật lý và server load hay chỉ trung bình thành công?

Nếu các điều kiện chưa tương đương thì **đây không phải so sánh client công bằng**. Nhiệm vụ của bài là thiết kế benchmark có thể tái lập, xác định rõ giới hạn tương đương và đọc kết quả dựa trên dữ liệu thay vì chọn “thư viện nhanh nhất” bằng một con số.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt **API facade** (`RestClient`, `WebClient`) với **HTTP transport implementation** (JDK, Apache 5, Reactor Netty).
2. Định nghĩa cùng request workload, protocol, TLS, timeout/deadline, connection/retry budgets và mức đồng thời.
3. Giải thích vì sao **pool size không phải một đại lượng tương đương** giữa HTTP/1.1 và HTTP/2, hoặc giữa JDK/Apache/Reactor Netty.
4. Đo latency p50/p95/p99, throughput, error ratio, retry amplification, CPU, memory, GC và connection behavior với cách lấy mẫu rõ.
5. Xây baseline **retry off**, sau đó chạy cùng retry policy cho những operation đủ điều kiện.
6. Kiểm tra handshake, keep-alive, warm vs cold connections, concurrency và saturation.
7. Phân biệt timeout chưa nhận HTTP status với HTTP 408/429/502/503/504 thực sự.
8. Viết một phép thử có kiểm soát với local test server; hiểu khi nào cần benchmark ngoài JVM, load generator độc lập và fault injection.
9. Phát hiện coordinated omission, latency measurement scope sai, pool starvation và ảnh hưởng của logging/tracing.
10. Trình bày một kết luận có giới hạn: client nào đáp ứng **SLO và năng lực vận hành của workload cụ thể**, không khẳng định “nhanh nhất mọi hoàn cảnh”.

**Phạm vi kỹ thuật:** Java 17+, Spring Framework 6.x / Spring Boot 3.x, Apache HttpClient 5, JDK HttpClient và Reactor Netty. Cấu hình transport chính xác thay đổi theo phiên bản, đặc biệt TLS, connection pool và timeout. Các đoạn mã là mẫu minh họa để xây benchmark; những con số đo trong bài đều là **giả lập**, không đại diện kết quả của sản phẩm thực tế.

## 2. Chọn đúng thứ đang so sánh: facade khác transport

`RestClient` và `WebClient` là APIs của Spring để xây HTTP request, deserialize response và tích hợp với ứng dụng. Thời gian mạng/connection behavior phần lớn do **transport phía dưới** quyết định.

| Cấu hình | API cấp ứng dụng | Transport thường dùng | Kiểu thực thi |
|---|---|---|---|
| JDK HttpClient | `HttpClient.send` / `sendAsync` | JDK HTTP implementation | Blocking hoặc future-based async |
| Apache HttpClient 5 | `CloseableHttpClient.execute` | Apache HttpComponents 5 classic | Blocking HTTP request |
| RestClient + Apache 5 | Spring `RestClient` | `HttpComponentsClientHttpRequestFactory` | Đồng bộ |
| RestClient + JDK | Spring `RestClient` | `JdkClientHttpRequestFactory` | Đồng bộ |
| WebClient + Reactor Netty | Spring `WebClient` | `ReactorClientHttpConnector` | Reactive/nonblocking |
| WebClient + connector khác | Spring `WebClient` | Tùy `ClientHttpConnector` | Phụ thuộc connector |

**So sánh `RestClient` và `WebClient` một cách chung chung là thiếu thông tin.** Một `RestClient` dùng Apache sẽ khác `RestClient` dùng JDK. Một `WebClient` tạo bằng builder mặc định có thể khác WebClient dùng connector do ứng dụng cấu hình; phiên bản Spring Boot có thể thay đổi auto-configuration.

Cần ghi nhãn benchmark với **transport thật**:

```text
jdk17-httpclient-h1
restclient-apache5-h1
restclient-jdk-h1
webclient-reactornetty-h1
```

Chạy HTTP/2 thành **một nhóm benchmark riêng**. Không kết luận RestClient “chậm” chỉ vì nó dùng transport có pool nhỏ hơn.

### 2.1. So sánh hai tầng: transport và trải nghiệm lập trình

Một kế hoạch tốt có **hai lớp**:

**Lớp A — transport-oriented:** request có body giống nhau, nhận bytes cùng lượng, không map JSON phức tạp; xác định network I/O, pool, TLS, protocol overhead.

**Lớp B — application-oriented:** dùng các client đúng như production (interceptors, auth, Jackson, compression, metrics, retries) và đo tới khi DTO/domain validation hoàn tất.

Nếu A tương đương nhưng B chênh lệch, có thể do converters, operator chains, body buffering, thread scheduling hoặc instrumentation. Nếu chỉ đo B sẽ khó biết nguyên nhân; nếu chỉ đo A sẽ thiếu chi phí thật của ứng dụng.

### 2.2. Blocking và nonblocking không đồng nghĩa nhanh/chậm tuyệt đối

WebClient nonblocking có thể phục vụ nhiều in-flight I/O mà không giữ một thread chặn cho mỗi request, nhưng không tự làm giảm network RTT hoặc thời gian xử lý của server.

RestClient blocking có thể rất hiệu quả với độ đồng thời vừa và response nhỏ. Khi concurrency cao, thread count/memory/scheduler contention có thể là yếu tố quan trọng. Cần đo đồng thời:

- Latency của operation, bao gồm cả queue để xin phép phát request.
- Số threads đang chạy, memory, CPU và GC.
- Số kết nối đang mở, pending acquire và utilization.
- Backpressure hay backlog khi tải tăng.
- Error rate và hoàn thành đúng deadline.

**Không chạy `WebClient.block()` trên event loop của chính Netty.** Nếu một phép so sánh đồng bộ cần block ở thread load generator, dùng bounded worker threads tách biệt và ghi rõ đây là chế độ “WebClient được chờ đồng bộ”, không phải hiệu năng reactive thuần.

## 3. Định nghĩa câu hỏi benchmark và tiêu chí thành công

Một benchmark nên trả lời câu hỏi cụ thể:

> Với HTTPS, HTTP/1.1, response JSON 2 KiB, mức đồng thời 64, không retry, deadline tổng 2 giây và cùng workload, client nào đạt ít nhất 1.000 successful requests/s với p99 operation latency dưới 250 ms, error ratio dưới 0,1% và không vượt CPU/memory budget?

Đây là ví dụ SLO do nhóm tự đặt, **không phải ngưỡng tiêu chuẩn** cho mọi tích hợp.

### 3.1. Cố định các biến độc lập

| Biến | Cách khóa trong benchmark |
|---|---|
| URL target | Cùng test server / cùng endpoint |
| Method/path/query | Cùng request-target và canonical query semantics |
| Request headers | Cùng Accept/Content-Type/Auth giả; không khác cookies/extra tracing |
| Request body | Cùng bytes hoặc cùng JSON semantics tùy lớp test |
| Response body | Cùng size, content type, compression policy |
| Protocol | HTTP/1.1 trước, HTTP/2 thành kịch bản riêng |
| TLS | Cùng CA, peer identity, TLS version/cipher policy và session mode đã kiểm chứng |
| Redirect | Cùng chính sách, thường tắt cho baseline |
| Proxy | Cùng proxy/no-proxy, cùng DNS và routing |
| Connection reuse | Cùng policy keep-alive, max idle/TTL khi có thể |
| Pool/concurrency | Cùng *max in-flight* bên ngoài và giới hạn transport gần nhất, ghi khác biệt |
| Timeout/deadline | Cùng objective ở tầng app + giới hạn per-phase gần tương đương |
| Retry | Tắt baseline; cùng policy và attempts trong kịch bản retry |
| Authentication | Dùng token giả; tránh OAuth refresh trong baseline |
| JSON | Cùng parser/DTO và semantics validation |
| Instrumentation | Logging/tracing/metrics đồng nhất hoặc tắt ở baseline |
| JVM/runtime | Cùng JDK patch, heap, GC, CPU affinity/quota và OS settings |
| Warm-up | Cùng quy trình JIT/class loading/connection warm-up |
| Load generator | Cùng schedule arrivals hoặc concurrency; không thay đổi giữa candidates |

Có những biến **không thể khóa hoàn hảo** vì transports quản lý nội bộ khác nhau. Hãy ghi rõ “không tương đương” thay vì khai báo “cùng pool size = 64” khi đó không phải sự thật.

### 3.2. Chọn workload đại diện

Không một benchmark duy nhất mô tả mọi endpoint. Có thể lập bốn nhóm:

1. **GET nhỏ:** 200 B request headers, response 1–2 KiB JSON, connection reuse nhiều.
2. **POST có JSON body:** request 5 KiB, response 2 KiB, không retry khi chưa chứng minh idempotency.
3. **Response lớn:** 2–20 MiB JSON/file, đo full-body consumption và memory.
4. **Mạng bất thường:** delayed headers, slow body, 429/503, reset, TLS failure và pool saturation.

Với mỗi nhóm, đo *cold start* riêng (first request) và *steady state* (connections đã warm). Đừng gộp cold handshake với warm p50 rồi nói kết quả đại diện cả hai.

## 4. Chuẩn hóa request và response trước khi đo

Hợp đồng mẫu:

```http
GET /api/v1/items?category=BOOK&limit=25 HTTP/1.1
Host: bench.example.test
Accept: application/json
Authorization: Bearer fixture-benchmark-token
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"item-1","available":true}],"nextCursor":null}
```

Test server phải trả cùng bytes/status cho các candidates. Nếu thử compression, quy định `Accept-Encoding` và so sánh cùng representation *đã giải nén* lẫn lượng bytes trên dây. Nếu một client tự bật gzip và một client không bật, throughput có thể khác do băng thông lẫn CPU codec chứ không phải HTTP client.

### 4.1. Assertions bắt buộc trước khi benchmark

Trước khi lấy số đo, dùng local test server để assert:

- Đúng method, path, query và headers.
- Không forward cookies/Authorization của upstream khác.
- Đúng `Content-Type` và body length/JSON semantics.
- Response được consume đầy đủ hoặc đóng đúng ownership.
- Redirect không làm thay host/protocol ngoài policy.
- Thực tế dùng HTTP/1.1 trong nhóm h1 và HTTP/2 trong nhóm h2.
- TLS đã verify hostname/trust đúng (không tắt verification).
- Candidate không tự retry ngoài policy và không cache result một cách khác.
- Số physical outbound attempts và logical operations được ghi riêng.

**Nếu một client đã không gửi cùng request hoặc không đọc cùng response, dừng benchmark và sửa cấu hình trước.** Những số đo sinh ra khi input khác nhau không đáng tin.

### 4.2. Đảm bảo mọi candidate thực hiện cùng công việc

Ví dụ test không công bằng:

```java
// Candidate A: đọc và parse toàn body JSON.
MyDto a = restClient.get()
        .uri("/api/v1/items")
        .retrieve()
        .body(MyDto.class);

// Candidate B: chỉ nhận response headers rồi trả về.
Mono<ClientResponse> b = webClient.get()
        .uri("/api/v1/items")
        .exchangeToMono(Mono::just);
```

Hai codepaths không làm cùng công việc. Trong WebClient, khi sử dụng `exchangeToMono` phải bảo đảm body được consume/release theo lifecycle; không trả `ClientResponse` ra một scope nơi response đã bị release. Đo tương đương là `bodyToMono(MyDto.class)`, validate DTO, và ghi end time khi publisher hoàn tất.

Trong JDK, `BodyHandlers.ofInputStream()` có thể trả stream khi chưa đọc hết; để so full-body cần đọc, kiểm tra số bytes rồi đóng stream trước khi ghi completion.

## 5. Timeout: cùng con số chưa chắc cùng phạm vi

### 5.1. Bốn timeout phải phân biệt

| Timeout | Tác dụng | Lỗi nếu bỏ qua |
|---|---|---|
| **Pool acquire / pending acquire** | Giới hạn chờ được cấp connection | Request kẹt trong pool, chưa bắt đầu network |
| **Connect** | Giới hạn thiết lập TCP connection, phụ thuộc stack và TLS phase | Chờ connect quá lâu |
| **Response/read** | Chờ headers hoặc khoảng đọc dữ liệu theo transport | Upstream treo, đọc stream vô hạn |
| **End-to-end operation deadline** | Giới hạn tổng từ admission đến body/decode/validation, gồm retry/backoff | Client vượt budget dù mỗi attempt không timeout |

Không nhầm HTTP `408 Request Timeout`/`504 Gateway Timeout` là cùng một cơ chế với client-side timeout. Chúng là **HTTP response statuses** nếu thực sự đã nhận, còn client timeout có thể không có status nào.

### 5.2. Ví dụ budget chung

Đặt:

```text
overall operation deadline  = 2.0 seconds
pool acquire limit          = 0.25 seconds
connect limit               = 0.50 seconds
per-attempt response budget = 1.20 seconds
reserve for decode/return   = 0.10 seconds
max in-flight operations    = 64
max retry attempts          = 1 (baseline)
```

Đây là mục tiêu **tại tầng benchmark/application**, không phải tuyên bố mọi HTTP library có một API “response budget = 1,2 s” giống nhau. Với implementation, cần map từng timeout sang transport và **đo lại** bằng fake server.

Khi có retry, giới hạn tổng phải là chốt cuối:

```text
remaining = overall_deadline - monotonic_now
attempt_budget = min(configured_attempt_budget, remaining - response_reserve)
```

Nếu `remaining` không đủ, **không bắt đầu attempt mới**. Timeout của một request có thể chỉ hủy chờ ở client; upstream side effect có thể vẫn diễn ra.

### 5.3. Không giả định semantics giống nhau

- **JDK HttpClient:** `HttpClient.Builder.connectTimeout` đặt connect timeout; `HttpRequest.Builder.timeout` quy định request timeout theo JDK API. Không có một cấu hình “pool acquire timeout” công khai tương đương Apache 5.
- **Apache HttpClient 5:** connection request timeout (đợi pool), connect timeout (tại connection configuration/transport) và response/socket timeout là các khái niệm riêng; chính xác ở đâu phụ thuộc version và request config.
- **Reactor Netty:** `ConnectionProvider.pendingAcquireTimeout`, Netty connect timeout option và Reactor Netty `responseTimeout` có các điểm bắt đầu/kết thúc riêng; operator `Mono.timeout` ở tầng WebClient có thể bao cả decode/downstream nhưng không phải thay thế mọi per-phase timeout.
- **Spring RestClient:** `RestClient` là facade. Timeout thực tế do `ClientHttpRequestFactory` quản lý, không nên so `RestClient` với JDK mà bỏ qua request factory.

Một benchmark công bằng cần **fault injection để xác nhận** candidate nào timeout ở phase nào, chứ không chỉ đọc các con số trên builder.

### 5.4. Cùng deadline tổng quan trọng hơn cùng tên setter

Nếu thư viện A có `readTimeout=1s` giữa các lần đọc, thư viện B có tổng `responseTimeout=1s`, một server “trickle” 1 byte mỗi 500 ms có thể khiến A chờ rất lâu, B ngừng sớm — **dù cả hai ghi cấu hình 1s**.

Cách xử lý:

1. Định nghĩa deadline tổng ở tầng ứng dụng.
2. Đặt per-phase timeouts gần tương đương nhất có thể.
3. Dùng fake server tạo delay headers, trickle body, pool starvation, connection failure.
4. Ghi lại **thời gian thực tế đến khi bị hủy** và lý do.
5. Nêu giới hạn khác biệt API/transport trong báo cáo.

Không ghi “same timeout” chỉ vì hai setter dùng `Duration.ofSeconds(1)`.

## 6. Pool và giới hạn concurrency: hiểu đúng kiểu giao thức

### 6.1. HTTP/1.1: connection reuse và pool capacity

Một connection HTTP/1.1 thường phục vụ tuần tự một request đang active tại một thời điểm trong kiểu triển khai thông dụng; nhiều requests đồng thời thường cần nhiều connections. Connection keep-alive có thể giảm chi phí TCP/TLS handshakes, nhưng quá nhiều idle connections giữ tài nguyên ở cả client/server.

Các thông số thường cần quan sát:

- Số kết nối đang leased/active.
- Số kết nối idle và TTL/idle eviction.
- Pending acquire queue và acquire wait p95/p99.
- Max total/max per-route.
- Số connections mới/s và reuse ratio.
- Server-side connection limit/backlog.
- TLS handshakes/s và session reuse.

### 6.2. HTTP/2: một connection có thể mang nhiều streams

HTTP/2 hỗ trợ multiplexing, nên `maxConnections=64` không tương đương “64 requests tối đa” nếu một connection mang nhiều concurrent streams. Số streams chịu giới hạn bởi cấu hình/protocol (ví dụ server `SETTINGS_MAX_CONCURRENT_STREAMS`) và flow control; performance chịu thêm ảnh hưởng của stream scheduling và head-of-line ở TCP.

**So sánh cùng HTTP version trước**, sau đó đo HTTP/2 như một lựa chọn protocol riêng. Không dùng “số connections” làm đơn vị duy nhất để kết luận client A và B có cùng năng lực parallelism.

### 6.3. JDK HttpClient không có pool knobs tương đương Apache

JDK `HttpClient` có connection pooling/reuse nội bộ nhưng không công bố một public API dễ dùng để đặt **max total active connections** và **max per-route leased connections** như Apache 5. Một số system properties liên quan kích thước idle pool, nhưng chúng **không phải** bản tương đương của `PoolingHttpClientConnectionManager.setMaxConnTotal`.

Vì vậy với JDK:

- Sử dụng **một shared HttpClient instance**, không tạo mới cho mỗi request.
- Giới hạn **số logical in-flight requests** bằng semaphore/bounded executor bên ngoài.
- Ghi rõ đây là **application concurrency gate**, không cam kết số socket = N.
- Đo số TCP connections thực tế qua transport/server/netstat/OS telemetry, thay vì tự khẳng định pool bằng semaphore.

Với Apache 5/Reactor Netty, có thể đặt pool bounds và đồng thời dùng external concurrency gate. Phải báo cáo **cả hai giới hạn** khi kết luận.

### 6.4. Bounded concurrency chung cho các candidates

Một thiết kế có thể cấp tối đa 64 permits trước khi gọi bất kỳ candidate nào:

```java
Semaphore inFlight = new Semaphore(64, true);

void runOne(Callable<Void> call) throws Exception {
    boolean acquired = inFlight.tryAcquire(
            250, TimeUnit.MILLISECONDS);

    if (!acquired) {
        throw new RejectedExecutionException(
                "Benchmark in-flight gate saturated");
    }

    try {
        call.call();
    } finally {
        inFlight.release();
    }
}
```

Đây là **gating minh họa**: permit phải giữ đến khi body/decode hoàn tất. Trong reactive pipeline, permit phải được release trên **complete, error và cancel**, không release ngay khi `subscribe()` hoặc khi chỉ nhận headers. Nếu concurrent runner dùng 64 threads và mỗi task giữ permit, cũng cần log queue wait trước permit để đo end-to-end.

Fair semaphore giảm một số bias khi chờ, nhưng fairness và hàng đợi của semaphore cũng có chi phí. Nếu đo throughput tối đa, có thể chọn unfair gate và ghi rõ policy. Dù dùng loại nào, mọi candidate cần cùng logic.

## 7. TLS: phần chênh lệch rất dễ bị “đổ lỗi” cho client

### 7.1. Cold connection khác warm connection

Một request HTTPS có thể gồm:

```text
DNS -> TCP handshake -> TLS handshake -> HTTP request -> headers/body
```

Khi giữ connection, các requests tiếp theo có thể bỏ qua TCP/TLS handshake. TLS 1.3, certificate chain, SNI, hostname verification, session resumption, ALPN, TLS provider (JSSE hay Netty/native OpenSSL) và cipher suites đều có thể ảnh hưởng CPU/latency.

Đo riêng:

- **Cold:** kết nối chưa được thiết lập; đo DNS/TCP/TLS establishment.
- **Warm:** connection đã thiết lập và reuse ổn định; đo HTTP exchange.
- **Reconnect/churn:** server đóng idle connection, proxy rotate, TLS session resumption hoặc cold spikes.

Không trộn cả ba thành một số duy nhất mà không nói tỷ trọng.

### 7.2. Chính sách TLS phải tương đương **và an toàn**

Cùng policy tối thiểu:

1. Cùng endpoint HTTPS, certificate chain và trust anchors được kiểm soát.
2. Hostname verification luôn bật.
3. Cùng allowed TLS protocol versions/ciphers nếu stack hỗ trợ; nếu không, ghi chênh lệch.
4. Cùng proxy/SNI/ALPN expectation.
5. Tách nhóm HTTP/1.1, HTTP/2 và session resumption.
6. Không tắt certificate validation, không dùng trust-all `X509TrustManager` hoặc `NoopHostnameVerifier` chỉ để “giảm overhead”.
7. Thống kê TLS provider và các option liên quan offload/native crypto.

**TLS hoạt động đúng là điều kiện bắt buộc, không phải thứ được hy sinh để có p99 đẹp.** Nếu JDK dùng JSSE còn Reactor Netty dùng native OpenSSL, benchmark đang so **cả TLS provider**, không chỉ Java API facade. Muốn cô lập TLS cost, chạy thêm baseline HTTP nội bộ không mã hóa trong môi trường kiểm thử riêng; tuyệt đối không suy từ đó rằng production có thể bỏ TLS.

### 7.3. Kiểm chứng bằng đối tác nhận request

Test server/gateway có thể log:

- Protocol negotiated (HTTP/1.1 hay h2).
- TLS version và cipher.
- SNI/server name và certificate identity.
- New vs reused TCP connections.
- Remote endpoint/connection IDs.
- Handshake failures và resumption khi có telemetry.

Đây là metadata kiểm thử; không đưa private keys, tokens hoặc payload thật vào log. Với TLS truststore test, dùng CA/certificate test do nhóm kiểm soát và trust them **đúng cách**, không vô hiệu hóa verification.

## 8. Retry: một khác biệt nhỏ có thể đảo ngược mọi kết luận

### 8.1. Bắt đầu bằng retry disabled

Một số transports hoặc wrapper có cơ chế automatic retry cho request được xem là idempotent, một số khác không; Spring layer/Resilience4j cũng có thể retry. Để đo một attempt thuần:

- Tắt retry tự động ở tất cả các tầng mà có thể cấu hình.
- Bảo đảm gateway, proxy và server không tạo/ẩn thêm attempts.
- Kiểm tra số physical requests tại test server.
- Báo cáo `attempts_per_operation`; baseline mong đợi ≈ 1, trừ trường hợp đặc biệt đã ghi.
- Tắt redirects cho baseline để không có hidden second requests.

**“Một method call” không nhất thiết bằng “một HTTP attempt”** nếu có retries ở transport/gateway.

### 8.2. Sau baseline, áp cùng retry policy ở tầng orchestration

Ví dụ policy chỉ dành cho GET hoặc operation idempotent đã được xác minh:

```text
retryable status: 429, 502, 503, 504 (theo API contract)
retryable transport: một số transient connection failures
maxAttempts: 3 (lần đầu + tối đa 2 lần thử lại)
backoff: exponential + full jitter
Retry-After: tôn trọng khi hợp đồng cho phép
overallDeadline: 2 seconds
perAttemptTimeout: min(remaining, configured cap)
idempotencyKey: giữ nguyên cho cùng business operation
```

Không retry mặc định tất cả POST, PATCH hoặc error decoding. Nếu POST đã được xử lý nhưng response mất, một retry có thể tạo side effect trùng; cần provider idempotency key + status lookup/reconciliation.

### 8.3. Dùng cùng bộ điều khiển retry

Để so transport, tốt nhất đặt retry logic tại **cùng một lớp gọi** áp lên các adapters, thay vì client A dùng Resilience4j, B dùng Netty retry operator mặc định và C có Apache automatic retries.

Chỉ nên cho adapter thực hiện **một attempt**, không tự thêm backoff. Bộ orchestration quyết định có retry sau status/error, giữ deadline và cùng policy cho mọi adapter.

### 8.4. Đo retry amplification và success thực

```text
logical_operations = 1,000
physical_attempts = 1,350
retry_amplification = 1350 / 1000 = 1.35
```

Throughput quan trọng gồm:

- **Successful logical operations/s** — giá trị có ích với người dùng.
- **Physical HTTP attempts/s** — tải tạo lên upstream.
- **Attempt success/error** và **final operation success/error**.
- **Operation latency** gồm tất cả attempt time + backoff + pool wait.
- **Deadline miss** và số operations kết thúc với outcome chưa rõ.

Nếu một candidate báo 2.000 req/s do đếm attempts trong khi chỉ 1.000 operations hoàn tất, không thể kết luận nó nhanh gấp đôi.

### 8.5. Đồng nhất retry chưa chắc làm mọi kết quả bằng nhau

Dù chung orchestration, mỗi transport có error categories, cancellation semantics và automatic connection reuse khác nhau. Nên chuẩn hóa outcome classification (`connect_timeout`, `response_timeout`, `http_5xx`, `decode_error`, `cancelled`), và kiểm chứng với fake server từng lỗi thực tế.

Một điều bắt buộc: **khi tổng deadline sắp hết, không bắt đầu một retry không đủ budget để hoàn thành**.


## 9. Thiết kế môi trường benchmark có thể tái lập

### 9.1. Sơ đồ phép thử

```mermaid
flowchart LR
    L[Load driver / scheduler] --> C[Adapter HTTP client]
    C --> P[Connection pool / transport]
    P --> N[Network / loopback]
    N --> S[HTTP benchmark server]
    S --> N
    C --> O[Latency + outcome recorder]
    S --> M[Server-side connections, status, latency]
    L --> R[Report p50 p95 p99 throughput errors CPU GC]
    O --> R
    M --> R
```

Có thể chạy **local loopback benchmark** để đo overhead tương đối và **remote/LAN benchmark** để đo tình huống vận hành. Hai môi trường có mục tiêu khác nhau:

- Loopback giảm biến thiên mạng, có thể làm chi phí scheduling, allocation và codec hiện rõ hơn. Server cùng máy sẽ **tranh CPU/GC/network stack** với client, phải tách process và đo cả hai.
- LAN/remote gần production mô tả DNS, TLS, routing, RTT, proxy và egress thực tế hơn. Nhưng noise từ máy khác, autoscaling và network khiến việc quy nguyên nhân khó hơn.
- Không chạy benchmark trực tiếp vào Partner production nếu chưa có sandbox/quota/cho phép rõ. POST có side effect cần fake/sandbox và idempotency đúng.

**Test server cần có đủ công suất** để không tạo bottleneck khác nhau theo client. Nếu server chạm 100% CPU hoặc max connections, bạn đang đo **cả server saturation**, không chỉ client. Server saturation vẫn là tín hiệu hữu ích ở bài capacity testing nhưng phải gắn nhãn đúng.

### 9.2. Cấu hình phải được ghi cùng báo cáo

Ví dụ manifest thử nghiệm:

```yaml
experiment: outbound-http-client-comparison-h1
runtime:
  java: "17.x (ghi patch version cụ thể)"
  spring: "6.x (ghi patch version cụ thể)"
  httpcomponents: "5.x (ghi patch version cụ thể)"
  reactor_netty: "1.x (ghi patch version cụ thể)"
  os: "Linux x86_64, kernel version"
  cpu_limit: "4 logical CPUs"
  heap: "2 GiB"
  gc: "G1"
transport:
  protocol: "HTTP/1.1"
  tls: "TLS 1.3, certificate verification enabled"
  keep_alive: true
  redirects: false
  compression: false
budget:
  operation_deadline_ms: 2000
  connect_timeout_ms: 500
  pool_acquire_budget_ms: 250
  response_budget_ms: 1200
  max_in_flight: 64
  retry_max_attempts: 1
workload:
  request: "GET /api/v1/items?category=BOOK&limit=25"
  response_size_bytes: 2048
  warmup: "60s"
  measurement: "180s"
  repetitions: 5
```

Đây là **manifest mô tả**, không phải file được tạo trong module. Các phiên bản phải được điền từ dependency thực của dự án; không báo “Java 17.x” khi chia sẻ benchmark chính thức mà không có patch version.

### 9.3. Kịch bản tải

Nên chạy tối thiểu:

| Kịch bản | Mục tiêu | Mức tải minh họa |
|---|---|---|
| Low load | Overhead không bão hòa | 1 in-flight |
| Moderate load | Reuse/pool và scheduling | 16–32 in-flight |
| Near saturation | Throughput và p99 tail | 64–128 in-flight |
| Beyond capacity | Backpressure, queue wait, rejection | Tăng arrival rate quá mức xử lý |
| Cold TLS | Handshake và startup latency | Fresh client/connection theo thiết kế |
| Idle reconnect | TTL/keep-alive/remote close | Pause lâu rồi gửi tiếp |
| HTTP error | Status mapping không bị bỏ sót | 429/503 theo xác suất |
| Network faults | Deadline/cancellation correctness | Delay, stall, reset, abort body |

**Không lấy chỉ một mức concurrency** rồi tuyên bố client X có hiệu năng tốt nhất. Một client có p50 thấp ở concurrency 1 nhưng p99 kém khi 200 in-flight vẫn có thể không phù hợp SLO production.

### 9.4. Chạy xen kẽ để giảm bias

Nếu chạy ứng viên A hết buổi sáng rồi B buổi chiều, máy có thể khác nhiệt độ CPU, background load, caches hoặc network conditions. Nên:

1. Warm up ứng viên A, đo một block.
2. Warm up B, đo một block.
3. Lặp lại theo thứ tự luân phiên hoặc randomized block.
4. Thực hiện ít nhất vài repetitions độc lập.
5. Báo median/confidence interval hoặc range qua runs, không chỉ một lần chạy.
6. Kiểm tra version/config/CPU throttle/GC giữa các runs.
7. Không gộp cùng JVM process nếu ứng viên trước để lại background thread/connection pool làm sai phép thử sau.

## 10. JDK HttpClient: một adapter rõ giới hạn pool

Ví dụ cấu hình cho Java 17, protocol HTTP/1.1, HTTPS verification mặc định (truststore production/test phải được cấu hình đúng):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

HttpClient jdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://bench.example.test/api/v1/items"
              + "?category=BOOK&limit=25"))
        .timeout(Duration.ofMillis(1200))
        .header("Accept", "application/json")
        .header("Authorization", "Bearer fixture-benchmark-token")
        .GET()
        .build();

CompletableFuture<HttpResponse<byte[]>> future =
        jdkClient.sendAsync(
                request,
                HttpResponse.BodyHandlers.ofByteArray());
```

**Vấn đề cần hiểu:**

- `HttpClient` được tái sử dụng cho nhiều requests; không tạo mới trong mỗi benchmark iteration.
- `BodyHandlers.ofByteArray()` đọc hết response body (bounded workload), nên completion của future bao gồm body receipt. Với response rất lớn phải dùng streaming để tránh allocation lệch.
- `HttpRequest.timeout` không phải knob tương đương một-một với Apache `responseTimeout` hay Netty `responseTimeout`; muốn công bằng, đo thực tế dưới fault injection và có outer deadline.
- `connectTimeout` chỉ áp khi kết nối mới cần thiết, không làm request đã reuse chậm hơn một cách tuyến tính.
- JDK HttpClient không có public max-total/max-per-route pool controls tương đương Apache 5; benchmark dùng bounded application concurrency và đo connection reuse thực.
- `HttpClient.Builder.version` biểu diễn protocol version preference; server cũng phải hỗ trợ/negotiated đúng. Ghi protocol nhận được ở server, không chỉ tin builder.
- Với TLS, không thay hostname verifier thành no-op. Nếu benchmark dùng private CA, cấu hình truststore/SSLContext có trust anchors được kiểm soát cho test.

### 10.1. Thời gian bao quanh sendAsync

Đo như sau:

```java
long startNanos = System.nanoTime();

CompletableFuture<HttpResponse<byte[]>> future =
        jdkClient.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

future.whenComplete((response, failure) -> {
    long elapsedNanos = System.nanoTime() - startNanos;
    Integer status = response == null
            ? null : response.statusCode();

    // Ghi vào recorder/histogram có giới hạn dung lượng.
    recorder.recordAttempt(
            elapsedNanos, status, failure == null);
});
```

`recorder` là một thành phần benchmark do nhóm triển khai. Khi `failure` không null, phân loại bằng exception types; không log message/raw URI. `whenComplete` chạy theo completion semantics của future; cần kiểm tra overhead của callback khi microbenchmark. Với deadline tổng, nếu user cancel future hoặc timeout ở ngoài, ghi cancellation/timeout và không nhận outcome thành công chỉ vì có status trước khi body hoàn tất.

### 10.2. Benchmark JDK synchronous send cũng có ý nghĩa

`send` và `sendAsync` là hai modes khác nhau:

```java
HttpResponse<byte[]> response = jdkClient.send(
        request, HttpResponse.BodyHandlers.ofByteArray());
```

Chạy mode blocking riêng với bounded executor nếu ứng dụng thực tế dùng blocking code. Đừng đem throughput blocking `send` ở 8 threads so với nonblocking WebClient ở 128 in-flight rồi nói chênh lệch do “HTTP client”.

## 11. Spring RestClient + Apache HttpClient 5: pool có giới hạn rõ

Một cấu hình minh họa với Apache HttpComponents 5 classic:

```java
import java.time.Duration;

import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;

import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(64)
                .setMaxConnPerRoute(64)
                .setDefaultConnectionConfig(
                        ConnectionConfig.custom()
                                .setConnectTimeout(
                                        Timeout.ofMilliseconds(500))
                                .setSocketTimeout(
                                        Timeout.ofMilliseconds(1200))
                                .build())
                .build();

RequestConfig requestConfig = RequestConfig.custom()
        .setConnectionRequestTimeout(
                Timeout.ofMilliseconds(250))
        .setResponseTimeout(
                Timeout.ofMilliseconds(1200))
        .build();

CloseableHttpClient apacheClient = HttpClients.custom()
        .setConnectionManager(manager)
        .setDefaultRequestConfig(requestConfig)
        .disableAutomaticRetries()
        .disableRedirectHandling()
        .build();

HttpComponentsClientHttpRequestFactory factory =
        new HttpComponentsClientHttpRequestFactory(apacheClient);

RestClient restClient = RestClient.builder()
        .baseUrl("https://bench.example.test")
        .requestFactory(factory)
        .build();
```

**Chú ý tương thích:** API của `ConnectionConfig`, socket timeout, TLS strategy và request factory có thể thay đổi giữa các minor versions Apache HttpClient 5/Spring Framework. Ví dụ thể hiện khái niệm và những knob chính; khi chạy thật phải khóa dependency và biên dịch với BOM dự án, rồi kiểm thử fault behavior.

Ý nghĩa:

- `maxConnTotal=64`: giới hạn connection pool của Apache manager.
- `maxConnPerRoute=64`: giới hạn cho route cụ thể.
- `connectionRequestTimeout=250ms`: thời gian chờ lấy connection từ pool.
- `connectTimeout=500ms`: thời gian kết nối.
- `responseTimeout/socketTimeout`: ràng buộc thời gian theo semantics Apache; **không khẳng định** chúng cộng lại thành deadline 1,2 giây cho toàn operation.
- `disableAutomaticRetries()`: baseline không để Apache âm thầm retry ngoài orchestration.
- `disableRedirectHandling()`: baseline không phát request thứ hai do redirect.

**Một khác biệt quan trọng:** Mặc dù pool Apache có giới hạn chính xác, với JDK chỉ có in-flight gate bên ngoài, không nên ghi cả hai là “pool 64 connections”. Trong bảng kết quả ghi rõ **Apache max total 64** và **JDK app in-flight gate 64 (internal pool unbounded/not configured equivalently)**.

### 11.1. Sử dụng cùng response handling

Ở baseline transport, nên xử lý status và body trong callback `exchange` để không để `retrieve` mặc định ném exception khi status 4xx/5xx:

```java
record AttemptResult(int httpStatus, int bodyBytes) {}

AttemptResult invokeOnce(RestClient client) {
    return client.get()
            .uri("/api/v1/items?category=BOOK&limit=25")
            .header("Accept", "application/json")
            .header("Authorization", "Bearer fixture-benchmark-token")
            .exchange((request, response) -> {
                try (var stream = response.getBody()) {
                    byte[] bytes = stream.readAllBytes();
                    return new AttemptResult(
                            response.getStatusCode().value(),
                            bytes.length);
                }
            });
}
```

`response.getBody()` ở đây là InputStream thuộc vòng đời callback, **không trả stream ra ngoài**. Với response lớn, dùng bounded streaming counter thay vì `readAllBytes`. Nếu có biến thể JSON decode, deserialize cùng DTO/ObjectMapper và validate giống nhau trên mọi candidates.

`exchange` cố tình tránh automatic status exception của `retrieve()`, bởi benchmark baseline muốn đo **response HTTP được nhận** thay vì class exception/mapping logic khác nhau. Khi đo full application usage, dùng API production thực tế và ghi rõ status handling khác.

### 11.2. Quản lý lifecycle

`CloseableHttpClient` và connection manager có lifecycle đóng/evict idle connections. Benchmark cần:

1. Tạo client/manager **một lần** trước warm-up.
2. Chờ warm-up/measurement kết thúc và các in-flight operations hoàn tất.
3. Đóng client/manager theo ownership, không mở lại cho mỗi iteration.
4. Không đóng pool trước khi response body được consume.
5. Quan sát leased/available/pending connections trong quá trình đo.

Nếu warm-up mở sẵn 64 connections, báo cáo là **warm steady state**; nếu first request tạo pool, đó là cold test.

## 12. Spring RestClient + JDK request factory: cô lập chi phí facade

Để biết phần chi phí do Spring RestClient thay vì transport, chạy thêm `RestClient` dựa trên **cùng một JDK HttpClient style**:

```java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient sharedJdkClient = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(sharedJdkClient);

factory.setReadTimeout(Duration.ofMillis(1200));

RestClient restClientOverJdk = RestClient.builder()
        .baseUrl("https://bench.example.test")
        .requestFactory(factory)
        .build();
```

Đây là một **cặp so sánh hữu ích**:

- JDK HttpClient direct, nhận byte[] rồi parse.
- RestClient qua JdkClientHttpRequestFactory, đọc byte[]/DTO tương đương.

Nhưng hai codepaths vẫn có thêm message converters, interceptors hoặc request factory decisions. Cần kiểm tra transport có dùng `HttpRequest.timeout` tương ứng và đo timeout thực tế, không coi `setReadTimeout` là một-một với trực tiếp JDK request timeout.

Không tạo `new RestClient.Builder` trong một loop mỗi request. Sử dụng cùng construction/lifecycle policy giữa candidates.

## 13. WebClient + Reactor Netty: pool, event loop và body consumption

Ví dụ Reactor Netty HTTP/1.1 + Spring WebClient:

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.HttpProtocol;
import reactor.netty.resources.ConnectionProvider;
import reactor.netty.http.client.HttpClient;

import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("bench-h1")
        .maxConnections(64)
        .pendingAcquireTimeout(Duration.ofMillis(250))
        .pendingAcquireMaxCount(512)
        .maxIdleTime(Duration.ofSeconds(30))
        .build();

HttpClient reactorClient = HttpClient.create(provider)
        .protocol(HttpProtocol.HTTP11)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofMillis(1200))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://bench.example.test")
        .clientConnector(
                new ReactorClientHttpConnector(reactorClient))
        .build();
```

Lưu ý:

- HTTPS được kích hoạt cho request tới `https://` endpoint; nhưng chính sách truststore, hostname, TLS version và native provider cần kiểm chứng riêng. Nếu dùng test CA, cấu hình trust anchors đúng trên Reactor Netty và các transports khác.
- `protocol(HTTP11)` nhằm chạy nhóm HTTP/1.1; server logs phải xác nhận negotiated protocol.
- `maxConnections(64)` giới hạn pool Reactor Netty; `pendingAcquireMaxCount(512)` là số yêu cầu có thể **đợi connection**, không phải 512 connections mới.
- `pendingAcquireTimeout(250ms)` chỉ áp cho pool pending acquisition, không thay operation deadline.
- `responseTimeout(1200ms)` không mặc định tương đương `HttpRequest.timeout(1200ms)` của JDK; đo bằng slow-headers/slow-body scenarios.
- Event loop và connection pool có thể được chia sẻ với các HTTP clients khác khi dùng global Reactor Netty resources. Benchmark phải cô lập process/resources hoặc ghi rõ chia sẻ đó.
- Khi kết thúc, dispose connection provider và các loop resources **theo đúng ownership**; không dispose global resource đang phục vụ ứng viên khác.

### 13.1. Đọc toàn body bằng WebClient cho baseline

Để trả một normalized `AttemptResult` mà không tự ném exception cho 4xx/5xx:

```java
record AttemptResult(int httpStatus, int bodyBytes) {}

Mono<AttemptResult> invokeOnce(WebClient client) {
    return client.get()
            .uri("/api/v1/items?category=BOOK&limit=25")
            .header("Accept", "application/json")
            .header("Authorization", "Bearer fixture-benchmark-token")
            .exchangeToMono(response -> {
                int status = response.statusCode().value();
                return response.bodyToMono(byte[].class)
                        .defaultIfEmpty(new byte[0])
                        .map(bytes ->
                                new AttemptResult(status, bytes.length));
            });
}
```

Điểm kết thúc của `Mono` nằm sau khi body được aggregate. Với response lớn hơn giới hạn codec, `DataBufferLimitException` có thể xuất hiện; benchmark này chỉ dùng body nhỏ nên phải đặt `maxInMemorySize` đủ và **giống về giới hạn resource đã công bố**. Khi so streaming, không dùng aggregate byte[] cho file nhiều MB/GB.

**Không làm:**

```java
// Đo đến lúc nhận ClientResponse, bỏ qua body và cleanup.
return webClient.get()
        .uri("/api/v1/items")
        .exchangeToMono(Mono::just);
```

Thay vào đó, consume/release body trong scope hợp lệ. API `exchangeToMono` quản lý vòng đời response sau khi Mono hoàn tất; trả ClientResponse ra ngoài để đọc body về sau là sai lifecycle.

### 13.2. Đừng block event loop chỉ để đồng bộ giao diện benchmark

Dùng:

```java
Mono<AttemptResult> resultMono = invokeOnce(webClient);
CompletableFuture<AttemptResult> future = resultMono.toFuture();
```

Một bộ driver đồng bộ có thể `future.get()` từ thread riêng, **không phải event loop Netty**. Nhưng khi muốn đo tính mở rộng nonblocking, dùng một **asynchronous load driver** thay vì cấp một blocking thread cho mỗi future; nếu không, bạn có thể làm mất ưu thế memory/thread efficiency trong môi trường tải lớn.

Ngoài throughput, ghi:

- JVM thread count, event-loop CPU utilization.
- Netty connection pool active/idle/pending.
- Pending acquire timeout count.
- Buffer allocations và DataBufferLimit exceptions.
- Response cancellation và body release.
- Backpressure và thói quen subscribe/retry của reactive pipeline.

## 14. Chuẩn hóa adapter để đo cùng một đơn vị công việc

Một phép so sánh dễ đọc dùng interface ở tầng benchmark:

```java
import java.util.concurrent.CompletionStage;

record AttemptResult(int httpStatus, int bodyBytes) {}

interface BenchmarkClient {
    CompletionStage<AttemptResult> executeOnce();
}
```

Các implementations:

- **JDK async:** `sendAsync(...ofByteArray()).thenApply(...)`.
- **RestClient + Apache/JDK:** gọi blocking `exchange(...)` từ **bounded executor**, bọc bằng `CompletableFuture.supplyAsync(...)`. Đo cả thời gian chờ executor nếu SLO bao gồm queueing.
- **WebClient:** `invokeOnce(...).toFuture()`, không gọi `block()` trên event loop.

Cả ba phải:

1. Gửi cùng HTTP request logic.
2. Đọc hết cùng response representation.
3. Trả status thực (không chuyển tất cả 4xx/5xx thành exception trong baseline).
4. Phát error khi transport/decode thực sự lỗi.
5. Có cleanup/cancellation và quota in-flight chung.
6. Không tự retry khi baseline chạy.

### 14.1. Ví dụ RestClient adapter blocking qua executor riêng

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;

final class RestClientBenchmarkAdapter implements BenchmarkClient {

    private final RestClient client;
    private final ExecutorService blockingWorkers;

    RestClientBenchmarkAdapter(
            RestClient client, ExecutorService blockingWorkers) {
        this.client = client;
        this.blockingWorkers = blockingWorkers;
    }

    @Override
    public CompletableFuture<AttemptResult> executeOnce() {
        return CompletableFuture.supplyAsync(
                () -> client.get()
                        .uri("/api/v1/items?category=BOOK&limit=25")
                        .header("Accept", "application/json")
                        .header("Authorization",
                                "Bearer fixture-benchmark-token")
                        .exchange((request, response) -> {
                            try (var in = response.getBody()) {
                                byte[] bytes = in.readAllBytes();
                                return new AttemptResult(
                                        response.getStatusCode().value(),
                                        bytes.length);
                            }
                        }),
                blockingWorkers);
    }
}
```

`AttemptResult`/`BenchmarkClient` được định nghĩa ở trên; code cần imports cho `RestClient`. Đặt `blockingWorkers` đủ nhưng bounded theo kịch bản, ví dụ 64 threads và queue size có giới hạn. `Executors.newFixedThreadPool` có queue không giới hạn, vì vậy nếu cần kiểm tra overload hãy dùng `ThreadPoolExecutor` với bounded queue/rejection policy.

**Không đo một ứng viên với executor 8 threads và ứng viên khác 64 threads** rồi diễn giải chênh lệch hoàn toàn là do transport. Nếu câu hỏi là “ứng dụng đồng bộ vs reactive tốn tài nguyên bao nhiêu?” hãy so ở **cùng target throughput/success SLO**, ghi rõ thread overhead là một phần của giải pháp.

### 14.2. Test adapter trước khi load

Trước khi chạy benchmark, fake server cần trả 200/429/503 và valid/invalid body để xác nhận:

- Adapter trả chính xác status, size và error.
- Không bỏ body hoặc đọc chỉ headers.
- `executeOnce` không tạo thêm attempts.
- Không để connection/stream rò khi exception.
- Không thay đổi request headers giữa candidates.
- `CompletionStage` kết thúc trên cancellation/deadline như thiết kế.
- Logical request count và physical attempt count hợp lý.

Không dùng output time series từ một adapter chưa qua contract test để đưa ra quyết định sản phẩm.

## 15. Thiết kế load driver: closed-loop và open-loop khác nhau

### 15.1. Closed-loop: fixed concurrency

Trong closed-loop, N virtual users/worker slots mỗi slot chỉ phát request tiếp theo sau khi request hiện tại kết thúc:

```text
worker 1: request -> response -> request -> response
worker 2: request -> response -> request -> response
...
worker N: request -> response -> request -> response
```

Ưu điểm: dễ tạo/kiểm soát bounded concurrency, đo pool saturation. Nhược điểm: khi service chậm, **tốc độ phát request cũng chậm theo**, nên tail latency quan sát được có thể trông “đỡ xấu” dưới load thật.

### 15.2. Open-loop: fixed arrival rate

Trong open-loop, load generator cố phát requests theo lịch độc lập với thời gian phản hồi:

```text
t=0 ms    request #1
t=5 ms    request #2
t=10 ms   request #3
t=15 ms   request #4
... ngay cả khi các request trước đang chậm
```

Ưu điểm: phản ánh tốc độ traffic từ bên ngoài và hiện rõ backlog/tail khi saturation. Nhược điểm: cần scheduler chính xác và hàng đợi/bounded rejection để không tạo load vô hạn trong bộ sinh tải.

**Không thay closed-loop bằng open-loop giữa hai ứng viên mà không ghi lại cách phát traffic.** Hai kiểu mô hình trả lời hai câu hỏi khác nhau.

### 15.3. Coordinated omission: lỗi benchmark nguy hiểm

Giả sử server bị đứng 500 ms. Closed-loop load driver ngừng gửi request mới vì đang chờ, rồi báo một vài requests chậm. Trong thực tế, user requests vẫn đến trong 500 ms và xếp hàng, nên nhiều requests đáng lẽ phải chịu chờ rất lâu. Việc không sinh các samples cho những arrivals bị “bỏ qua” được gọi là **coordinated omission**.

Cách giảm bias:

- Đo open-loop với scheduled arrivals và báo queue delay.
- Nếu dùng histogram library như HdrHistogram, tìm hiểu chức năng coordinated-omission correction và giới hạn giả định của nó.
- Ghi **scheduled start**, **actual admission**, **attempt start**, **completion**; đừng chỉ ghi duration bắt đầu sau khi pool đã chờ xong.
- Khi load generator quá tải, ghi số arrivals bị bỏ lỡ/rejected thay vì xóa chúng khỏi mẫu.
- Không dùng “p99 của successful requests” làm thước đo duy nhất trong khi requests timed out hoặc rejected biến mất khỏi tập dữ liệu.

### 15.4. Mức đồng thời không phải request rate

```text
Throughput khả thi ≈ concurrent in-flight operations / average latency
```

Đây là phép xấp xỉ theo Little's Law khi hệ thống tương đối ổn định. Ví dụ có 64 in-flight và trung bình 80 ms, throughput lý tưởng khoảng 800 operations/s, **không tính lỗi, queueing và CPU bottleneck**.

Nếu target cần 2.000 ops/s nhưng pool chỉ có 16 connections HTTP/1.1 và server mỗi request mất 50 ms, ceiling đơn giản khoảng 320 ops/s trong mô hình tuần tự. Khi saturation, tăng load có thể chỉ tăng queue wait và timeout.

### 15.5. Không bỏ qua latency của admission

Nếu operation đang chờ slot 200 ms, sau đó HTTP exchange mất 80 ms, báo latency chỉ 80 ms là sai nếu người dùng đã chờ **280 ms**. Đo riêng:

```text
request_arrival_to_completion_ms
gate_queue_ms
pool_acquire_ms
network_and_body_ms
decode_ms
retry_and_backoff_ms
```

Một số transports không xuất đầy đủ từng số đo, nhưng benchmark phải công bố scope và không gọi duration tới headers là “full request latency”.


## 16. Đo và báo cáo: throughput, latency, lỗi và tài nguyên

### 16.1. Định nghĩa số đo trước khi thu thập

| Chỉ số | Định nghĩa nên công bố | Sai lầm cần tránh |
|---|---|---|
| **Logical operation throughput** | Operations hoàn tất thành công / measurement seconds | Đếm retry attempts là operations mới |
| **Attempt throughput** | HTTP attempts gửi đi / measurement seconds | Nhầm với successful business throughput |
| **p50 latency** | Trung vị elapsed time từ mốc start đến end được định nghĩa | Chỉ đo tới headers rồi gọi “full” |
| **p95/p99 latency** | Phân vị 95/99 của **cùng một quần thể** requests | Bỏ hết timeout/rejections khỏi report |
| **Error ratio** | Failed logical ops / total accepted logical ops | Đếm HTTP 404 business outcome là network error |
| **Deadline miss ratio** | Operations vượt budget / total admitted | Dùng riêng transport timeout để thay overall SLO |
| **Retry amplification** | Physical attempts / logical ops | Quên auto-retry của HTTP transport |
| **CPU cores used** | CPU utilization theo process/container | So 4-core quota với unlimited host |
| **Allocations/op** | Bytes allocated / operation ở layer được đo | Cho một client decode JSON, bên kia chỉ đọc bytes |
| **Heap/GC** | Live heap, GC frequency/pause và allocation pressure | Chỉ so peak RSS không rõ TLS/native memory |
| **Thread count** | Peak/live threads, blocking workers, event loops | So async không cùng target load |
| **Connection count** | Active/idle/new sockets và handshake rate | Nhầm pending acquire với active connections |
| **Pool queue wait** | Duration chờ connection/permit | Bỏ queue wait khỏi latency user |
| **Completed body bytes** | Received+consumed payload size | Kết thúc timer khi headers tới |
| **Cancellation/timeout** | Number + phase + response status nếu có | Gộp mọi kết quả thành HTTP 500 |
| **Fairness** | Throughput/latency theo tenant/route nếu có | Một job type chiếm hết pool |

Đối với một HTTP status 503, `status=503` là response thật. Đối với DNS failure hay connect timeout trước khi nhận HTTP response, dùng `status=null` và `error_category=dns/connect_timeout`. Nếu HTTP 200 đã nhận nhưng body read/decoder fail, operation vẫn thất bại; không gán success chỉ vì status 200.

### 16.2. Phân vị p99 phải có đủ mẫu

p99 là **giá trị mà khoảng 99% samples không vượt quá** (theo convention chọn), không phải “99% các requests tốt nhất” được lọc sau khi bỏ lỗi. Với 100 samples, p99 có độ phân giải rất thô; tail analysis cần nhiều samples và repetitions.

Nên:

- Sử dụng histogram có dải đo/độ chính xác phù hợp (ví dụ HdrHistogram hoặc metrics histogram được cấu hình).
- Ghi **success latency distribution** và **all admitted operation outcomes**; báo số timeouts/rejections tách rõ.
- Nếu timed-out requests được ngừng đo tại deadline, ghi chúng là censored/timeout samples rõ ràng thay vì cho rằng latency thật bằng deadline.
- Báo sample counts theo mỗi run và số repetitions.
- Không gộp p99 bằng cách lấy trung bình đơn giản các p99 của từng run; xem cả phân bố hoặc range qua runs.
- Phân biệt p99 per-attempt với p99 per-logical-operation.
- Đừng chỉ lấy p99 khi đã loại 5% errors, vì có thể ứng viên nhanh hơn “trên requests thành công” nhưng thất bại nhiều hơn.

### 16.3. Thời gian đo nên dùng nanoTime

```java
long started = System.nanoTime();

CompletionStage<AttemptResult> future =
        candidate.executeOnce();

future.whenComplete((value, error) -> {
    long elapsed = System.nanoTime() - started;

    // Dữ liệu đẩy vào bounded histogram/metrics sink.
    // Không ghi mỗi sample vào console hoặc list vô hạn.
    latencyRecorder.recordNanos(elapsed);

    if (error == null) {
        resultRecorder.acceptStatus(value.httpStatus());
    } else {
        resultRecorder.acceptErrorClass(
                classifyWithoutExceptionMessage(error));
    }
});
```

`candidate`, `latencyRecorder` và `resultRecorder` là abstractions của benchmark, phải có implementation thread-safe. Trong benchmark baseline, nếu method `executeOnce` block lúc tạo future, đặt timer **trước lời gọi**, không chỉ đặt sau khi return. Nếu future hoàn tất sớm trước khi callback được scheduled, callback scheduling cũng có thể ảnh hưởng sample nhẹ; đo và ghi overhead ở benchmark chính xác hơn nếu cần.

**Không print/log mỗi request** ở phép đo throughput cao: console/file I/O có thể trở thành bottleneck và thay đổi ranking. Aggregate trong histogram/counters, export cuối run. Nếu muốn đo instrumentation overhead thật, chạy nhóm riêng có logging/tracing cùng sampling policy.

### 16.4. Tài nguyên và GC

Một client có thể đáp ứng cùng throughput và p99 nhưng dùng:

- Nhiều hơn hàng trăm blocking worker threads.
- Nhiều native/direct buffers hoặc direct-memory pressure.
- Nhiều heap allocations cho strings/JSON representations.
- Nhiều TLS handshakes/s do không reuse.
- Nhiều CPU dành cho codecs hoặc retries.
- Nhiều sockets tạo connection churn.

Do đó kết luận performance phải xét **headroom CPU/memory**, không chỉ latency. Khi có JVM/container, quan sát heap vs RSS/native memory, GC pauses, allocation rate và thread count. Event loop nonblocking vẫn có thể gây pressure ở Netty ByteBuf/direct memory; không suy “heap thấp = memory tổng thấp”.

### 16.5. Phân biệt benchmark client với server limit

Giả sử client A và B đều đạt khoảng 1.000 ops/s, p99 bắt đầu tăng tại đúng 1.000 ops/s, và server CPU giữ 100%. Nhiều khả năng server là bottleneck, **chưa có bằng chứng** client A/B có ceiling bằng 1.000 ops/s. Có thể chạy server khỏe hơn hoặc endpoint trả response đơn giản hơn để xác định client overhead, rồi quay lại realistic service test.

Ngược lại, nếu server CPU thấp nhưng client pending acquires/threads/GC tăng mạnh thì client/driver/pool có thể là bottleneck. Cần cả client-side và server-side telemetry.

## 17. Một closed-loop runner đơn giản để hiểu cơ chế

Đoạn sau là **khung thử nghiệm** cho Java 17. Nó tạo số workers cố định, mỗi worker phát một operation rồi đợi kết quả trước khi phát operation tiếp theo. Điều này giúp minh họa bounded concurrency và cách ghi samples.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.atomic.LongAdder;

record AttemptResult(int httpStatus, int bodyBytes) {}

interface BenchmarkClient {
    CompletionStage<AttemptResult> executeOnce();
}

interface LatencyRecorder {
    // Histogram thread-safe với dải đo và precision đã cấu hình.
    void recordNanos(long elapsedNanos);
}

record RunResult(
        long operations,
        long httpSuccesses,
        long httpErrors,
        long exceptions,
        long deadlineMisses
) {}

public final class ClosedLoopDriver {

    public static RunResult run(
            BenchmarkClient candidate,
            LatencyRecorder latencyRecorder,
            int concurrency,
            Duration measurement,
            Duration waitLimit) throws Exception {

        if (concurrency < 1
                || measurement.isZero() || measurement.isNegative()
                || waitLimit.isZero() || waitLimit.isNegative()) {
            throw new IllegalArgumentException("Invalid workload");
        }

        ExecutorService drivers =
                Executors.newFixedThreadPool(concurrency);

        CountDownLatch ready = new CountDownLatch(concurrency);
        CountDownLatch start = new CountDownLatch(1);

        LongAdder operations = new LongAdder();
        LongAdder successes = new LongAdder();
        LongAdder httpErrors = new LongAdder();
        LongAdder exceptions = new LongAdder();
        LongAdder deadlineMisses = new LongAdder();

        try {
            List<Future<?>> workers = new ArrayList<>();

            for (int index = 0; index < concurrency; index++) {
                workers.add(drivers.submit(() -> {
                    ready.countDown();
                    start.await();

                    long endAt = System.nanoTime()
                            + measurement.toNanos();

                    while (System.nanoTime() < endAt
                            && !Thread.currentThread().isInterrupted()) {

                        long started = System.nanoTime();

                        CompletableFuture<AttemptResult> future =
                                candidate.executeOnce()
                                        .toCompletableFuture();

                        operations.increment();

                        try {
                            AttemptResult result = future.get(
                                    waitLimit.toNanos(),
                                    TimeUnit.NANOSECONDS);

                            if (result.httpStatus() >= 200
                                    && result.httpStatus() < 400) {
                                successes.increment();
                            } else {
                                httpErrors.increment();
                            }

                        } catch (TimeoutException e) {
                            deadlineMisses.increment();
                            // Cancel future; remote side effect có thể vẫn chạy.
                            future.cancel(true);

                        } catch (ExecutionException e) {
                            exceptions.increment();

                        } finally {
                            latencyRecorder.recordNanos(
                                    System.nanoTime() - started);
                        }
                    }
                    return null;
                }));
            }

            if (!ready.await(10, TimeUnit.SECONDS)) {
                throw new TimeoutException("Load driver startup timeout");
            }
            start.countDown();

            for (Future<?> worker : workers) {
                worker.get();
            }

            return new RunResult(
                    operations.sum(),
                    successes.sum(),
                    httpErrors.sum(),
                    exceptions.sum(),
                    deadlineMisses.sum());
        } finally {
            start.countDown();
            drivers.shutdownNow();
        }
    }
}
```

**Giới hạn có chủ ý của khung này:**

1. Đây là **closed-loop**, có một worker thread giữ `future.get()` cho mỗi slot. Nó không đo năng lực *fully nonblocking* của WebClient ở mức concurrency vượt số threads.
2. `future.cancel(true)` không bảo đảm server dừng xử lý; cần kiểm chứng cancellation/cleanup thật trong mỗi adapter. Ứng dụng production phải tránh retry side-effectful calls không rõ outcome.
3. `candidate.executeOnce()` có thể ném exception ngay khi được gọi trước `try`; một harness production cần bao cả exception đồng bộ và count nó đúng, đồng thời vẫn record sample.
4. Bắt `InterruptedException` đúng cách và khôi phục interrupt flag/thoát khi muốn graceful shutdown; ví dụ đơn giản để lộ cơ chế.
5. Tạo worker threads một lần cho mỗi benchmark run, không tạo mỗi request.
6. `latencyRecorder` phải là thread-safe/bounded và **không ghi từng sample thành log**.
7. Measurement window dừng **bắt đầu requests mới** sau deadline, nhưng các requests đang chạy có thể hoàn tất sau đó; cần báo drain time.
8. Không tự động loại timeout khỏi mẫu. Để báo response p99 đúng với arrival process, cần open-loop measurements và timed-out/rejected counts.
9. `waitLimit` là timeout của load driver; nó không tự biến thành per-phase HTTP timeout giống nhau cho mọi transport.
10. Bài này không yêu cầu chạy benchmark thật hoặc tạo file Java; code giúp học viên hiểu cách tổ chức phép đo.

### 17.1. Chỉnh runner để dùng trong phép thử chính thức

Một bộ benchmark nghiêm túc cần:

- Bao `executeOnce()` bằng try/catch và record synchronous errors.
- Quản lý interrupt/cancellation và drain outstanding requests có giới hạn.
- Warm-up riêng trước measurement, không trộn samples.
- Dùng một scheduled-arrival driver cho open-loop test.
- Capture latency tại scheduled arrival, admission, pool acquire, headers, body complete và logical completion.
- Phân biệt outcome 2xx/3xx/4xx/5xx theo endpoint contract; không coi mọi 3xx success nếu redirects disabled.
- Quan sát số physical attempts thực tế tại server.
- Đảm bảo load driver chưa CPU-bound; nếu CPU driver bị bão hòa, chạy client driver/process tách khỏi server.
- Bảo đảm coordinator không dùng cùng event loop/blocking pool của candidate.
- Không tự sinh credential/token mới hay log raw body mỗi iteration.
- Gắn run ID cố định an toàn và báo đầy đủ config.

### 17.2. Dùng JMH cho đúng mục đích

JMH hữu ích khi đo các đoạn Java microbenchmark như:

- Chi phí tạo `HttpRequest`, encode URI và headers.
- Jackson serialization/deserialization cùng DTO.
- Chi phí phân loại status, mapping exceptions, hashing.
- Allocation/CPU của một operator chain không có network.

Nhưng JMH **không tự loại bỏ noise của mạng, TLS, server queue và remote scheduling**. Đừng dùng một vòng JMH gọi HTTP thật rồi coi số ns/op là hiệu năng network production chính xác, đặc biệt khi request I/O và async completion không được đo đúng. Dùng HTTP load testing có kiểm soát cho end-to-end, và JMH cho CPU/alloc micro-cost sau khi đã khoanh vùng bottleneck.

## 18. Fault injection để xác minh cùng timeout và retry

Một benchmark có thể “trông công bằng” trong 200 OK nhưng khác nhau hoàn toàn khi mạng lỗi. Hãy tạo các fault scenarios bằng fake HTTP server/proxy:

| Tình huống | Test setup | Điều phải assert |
|---|---|---|
| Delay trước headers | Server giữ request 1,5 s rồi trả 200 | Timeout đúng scope; không ghi 200 nếu chưa nhận |
| Slow body/trickle | Mỗi 500 ms gửi một ít bytes | Read/inactivity timeout khác total deadline như thế nào |
| HTTP 503 | Server trả 503 nhanh | Status 503 thật; baseline không retry |
| HTTP 429 + Retry-After | Thử lại hợp lệ sau delay | Same policy và total deadline khi retry bật |
| Connection refused | Đích port không listen | Lỗi connect; status=null |
| DNS failure | Host không resolve trong test env kiểm soát | Classify DNS, no HTTP status |
| TLS invalid cert | Test CA không được trust | Handshake phải fail; không tự disable trust |
| TLS valid cert | CA test được trust, hostname đúng | TLS handshake thành công |
| Hostname mismatch | Certificate SAN không khớp | Phải fail validation |
| Server close idle keep-alive | Warm connection bị đóng trước request tiếp | Reconnect/recovery; không duplicate side effect |
| Connection reset before headers | Cắt socket sớm | Outcome transport error, status=null |
| Reset after POST body | Side effect có thể đã commit | UNKNOWN/reconcile, không retry mù |
| Reset during response body | Status có thể đã nhận 200 | Full-body failure, connection released |
| Pool exhausted | Bận hết pool slots, tạo requests thêm | Acquire wait/timeout/rejection đo đúng |
| Retry storm | 503 liên tục với maxAttempts=3 | Bounded attempts và jitter/backoff |
| Redirect cross-host | 302/307 tới host khác | Baseline không follow; không forward auth |
| HTTP/2 stream limit | Server hạ max concurrent streams | Không coi connection count là request cap |
| JSON invalid after 200 | HTTP success, decode fails | Operation failure, không báo success chỉ vì headers |
| Large body | Response lớn hơn codec limit | Bounded memory hoặc streaming, cleanup |
| Cancellation | Caller hủy giữa body | Permit/pool release, log cancelled, remote may continue |
| Half-open/slow socket | Server chậm không đóng | Deadline tổng cắt chờ, không hang vô hạn |

### 18.1. Baseline timeout test đúng đơn vị

Giả sử objective là “operation kết thúc trước 2 giây”. Test:

1. Khởi tạo client với cấu hình timeout đã công bố.
2. Server trì hoãn headers trong 5 giây.
3. Caller đặt deadline tổng 2 giây ở tầng application.
4. Đo từ lúc operation được accepted vào driver.
5. Assert lỗi/timeout gần budget với sai số hệ thống hợp lý.
6. Verify physical attempts đúng 1 khi retry disabled.
7. Verify cancellation/response cleanup không làm pool bị kẹt.
8. Không giả định upstream request đã bị hủy khi client hết hạn.

Chạy tương tự cho slow body, pool wait và delayed connection. Một client có thể giữ connection do response body chưa đóng; benchmark kết quả “pool chậm” khi thực chất là **resource leak**.

### 18.2. Test retry cùng semantics

Kịch bản:

```text
Attempt 1: GET -> 503
Retry delay: 150 ms (theo policy có jitter)
Attempt 2: GET -> 200
Final operation: success
```

Assert:

- Max attempts không vượt cấu hình.
- Retry chỉ xảy ra với status/errors thuộc allowlist.
- Request method/path/query/auth không đổi sai.
- Deadline tổng gồm cả backoff.
- `Retry-After` được dùng khi policy/format hợp lệ.
- Lỗi cuối vẫn ghi đúng nếu tất cả attempts failed.
- Physical attempt count ở fake server bằng số đo.
- Không retry một POST không idempotent chỉ để làm success rate đẹp hơn.

### 18.3. Kiểm tra connection reuse

Fake server có thể ghi TCP connection IDs hoặc new accept count. Trong warm benchmark:

- Nếu client tạo một kết nối mới mỗi request, pool/keep-alive config có thể sai.
- Nếu server đóng idle và client bị connection reset, cần phân loại retry/close behavior.
- Nếu HTTP/2, một connection có thể phục vụ nhiều streams; cùng number of sockets không nghĩa cùng capacity.
- Nếu connection TTL/idle policy khác nhau giữa candidates và không thể chỉnh giống nhau, công bố khác biệt thay vì bỏ qua.

## 19. Phân tích một báo cáo **giả lập**, không phải số đo thực tế

Giả sử mục tiêu:

```text
Target load:   1,000 logical operations/s
p99 SLO:       < 250 ms (end-to-end, body included)
Error SLO:     < 0.5% failed operations
CPU budget:    < 3 cores of a 4-core quota
Protocol:      HTTPS / HTTP/1.1
Concurrency:   fixed external gate 64
Retry:         disabled
```

Một bảng **số giả định để tập đọc kết quả**:

| Candidate | Successful ops/s | p50 | p95 | p99 | Error % | CPU cores | Kết luận với SLO giả định |
|---|---:|---:|---:|---:|---:|---:|---|
| JDK direct async | 1.080 | 52 ms | 155 ms | 225 ms | 0,2% | 2,0 | Đạt |
| RestClient + JDK | 1.030 | 56 ms | 160 ms | 240 ms | 0,2% | 2,2 | Đạt, headroom p99 ít |
| RestClient + Apache 5 | 1.100 | 58 ms | 175 ms | 255 ms | 0,1% | 2,1 | Chưa đạt p99 |
| WebClient + Reactor Netty | 1.230 | 50 ms | 190 ms | 390 ms | 0,8% | 2,4 | Chưa đạt p99 và error |

**Bảng này hoàn toàn do tác giả giả lập**, không chứng minh client nào nhanh hơn. Mục đích là chỉ ra: throughput cao nhất **không đủ** khi p99 và error ratio không đáp ứng SLO. Một ứng viên có p50 đẹp nhưng tail 390 ms có thể không phù hợp checkout dù throughput cao.

### 19.1. Bảng chưa đủ để kết luận thư viện nào tốt hơn

Trước khi khuyến nghị, cần hỏi:

- Candidate có cùng HTTP protocol và TLS provider chưa?
- `successful ops/s` được tính trên cùng arrival rate hay mỗi candidate chạy tới bão hòa riêng?
- CPU budget của driver và server có bị bão hòa không?
- Timeout/errors có được đưa vào sample/outcome đúng không?
- Có cùng connection reuse và request/response bytes không?
- `RestClient + Apache` đã bị giới hạn pool chặt hơn một cách vô tình chưa?
- p99 có bao gồm chờ admission/pool và body completion không?
- Cùng number of in-flight slots nhưng threads/event loops khác nhau có tạo bias không?
- Số repetitions và variability giữa runs thế nào?
- Nếu tăng tải thêm 10%, candidate nào có degradation mềm hơn?
- Có observability/auth/TLS overhead production chưa?

Một báo cáo có trách nhiệm sẽ giữ raw run configuration, charts/metrics và mô tả giới hạn, không chỉ ghi “WebClient nhanh nhất”.

### 19.2. Biểu diễn saturation bằng đường cong

Thay vì chỉ một điểm, vẽ:

- X: offered load (ops/s) hoặc external concurrency.
- Y1: **successful logical ops/s**.
- Y2: p95/p99 **operation latency**.
- Y3: error/deadline miss ratio.
- Y4: CPU, pool pending và active connections.

Giai đoạn thường thấy:

1. **Low load:** throughput tăng gần tuyến tính, p99 ổn định.
2. **Near knee:** pool pending/CPU bắt đầu tăng, p99 tăng nhanh.
3. **Saturation:** throughput thành plateau, queue wait và timeouts tăng.
4. **Overload:** success throughput có thể giảm, error rate tăng mạnh.

Kết luận tốt thường là **tải tối đa trước knee mà vẫn đạt SLO**, không phải số req/s cao nhất tại overload.

## 20. Những yếu tố gây nhiễu kết quả

### 20.1. JVM/JIT/GC warm-up

- Class loading và JIT compilation tạo cold latency spikes.
- Allocation/GC từ JSON decoder và data buffers ảnh hưởng p99.
- Warm-up phải đủ để ổn định JIT, connection reuse và lazy initialization.
- Có thể chạy cold-start scenario riêng, nhưng **không loại nó khỏi báo cáo** nếu production thường scale-to-zero/cold starts.

### 20.2. Logging, tracing và profiler

- Wiretap, DEBUG logging toàn request/response, stack trace trên mỗi error có thể làm méo throughput.
- Tracing sampling khác nhau tạo chênh CPU/network/storage.
- Profiling sampling thấp thường có ít overhead hơn instrument mọi method, nhưng vẫn cần ghi profile setup.
- So cả `observability off` (để cô lập transport) và `observability production-like` (để quyết định kiến trúc).

Không vô hiệu TLS hoặc auth validation để “giảm noise” trong production-like scenario. Giảm telemetry không đồng nghĩa giảm security.

### 20.3. DNS, OS và network

- DNS cache TTL và negative caching có thể thay cold start.
- Port exhaustion/TIME_WAIT do tạo quá nhiều connections làm client fail.
- TCP backlog, ephemeral ports, kernel TCP buffers và proxy limits tạo bottleneck.
- CPU frequency scaling, thermal throttling và container CPU quotas gây biến động.
- Bandwidth và network latency có thể che khác biệt client ở payload lớn.
- Server dùng keep-alive settings hoặc max concurrent streams khác nhau giữa runs tạo bias.

Kiểm tra OS/client/server telemetry để phân biệt.

### 20.4. Body parsing và byte limits

- Đọc String có conversion charset khác đọc byte[].
- Jackson mapping record với validations khác bỏ qua body.
- `WebClient.bodyToMono(byte[].class)` aggregate payload vào memory; `RestClient.exchange` với `readAllBytes` cũng tương tự cho nhỏ, nhưng allocator khác.
- Response size 20 MiB nên dùng streaming test riêng, có byte limits và cùng checksum.
- Compression tự động của transport phải được kiểm soát và báo cáo.

Một phép thử 1 KiB JSON không dự đoán chính xác throughput tải file 1 GiB.

### 20.5. Retries và side effects làm metric “đẹp giả”

Nếu retry enabled, candidate có thể đạt final success rate cao hơn nhưng:

- Physical attempts tăng gấp đôi, gây thêm tải upstream.
- Operation latency p99 tăng vì backoff.
- Retry POST không idempotent có thể tạo duplicates.
- 429/503 dưới overload có thể dẫn tới retry storm.

Báo **cả success rate, attempt count, amplified load và deadline misses**. Không “tối ưu” bằng cách ẩn mọi failed attempts khỏi thống kê.

## 21. Bảo mật và nguyên tắc vận hành khi benchmark

Một phép thử không được làm tổn hại dữ liệu hay hệ thống thật:

1. Sử dụng **local fake/sandbox server**, không bắn tải vào Partner production vô ý.
2. Dùng token giả hoặc token sandbox có scope tối thiểu, không hardcode live credentials.
3. Kiểm tra TLS chain và hostname; **không tắt certificate verification** để tăng tốc.
4. Không gửi PII/payment data thật vào request fixtures hoặc logs.
5. Kiểm soát redirects, target host, DNS và proxy; không biến benchmark thành SSRF scanner.
6. Giới hạn offered load, concurrency, memory, số attempts và thời gian chạy.
7. Nếu dùng POST, bảo đảm sandbox idempotency, cleanup side effects và data retention.
8. Không ghi full URI/query/body/token vào metrics labels, tracing spans hoặc artifact logs.
9. Tránh tạo hàng triệu connections/timers gây cạn ephemeral ports trên máy dùng chung.
10. Dùng allowlist test target và xác nhận server thật ở URL đích trước khi chạy tải.

**Performance tốt không thể là lý do bỏ bảo mật.** Một client đạt thêm vài phần trăm throughput nhờ bỏ TLS verification hoặc retry không giới hạn là sai mục tiêu thiết kế.

## 22. Ma trận test so sánh công bằng trước khi công bố

| Trường hợp | Cách kiểm chứng công bằng |
|---|---|
| Cùng HTTP request | Fake server assert method/path/query/headers/body |
| Cùng response | Serve same body bytes/status và verify full consumption |
| Cùng HTTP version | Server log negotiated HTTP/1.1 hoặc h2 |
| Cùng TLS peer | Truststore, hostname, certificate và cipher/version được verify |
| Cold vs warm | Tách runs và ghi TLS handshakes/new sockets |
| Keep-alive | Đếm reused connections và idle closes |
| Pool bound | Báo max total/per-route hoặc JDK không có knob tương đương |
| External gate | Cùng max in-flight và admission timing |
| Pool acquire | Apache/Netty timed pending; JDK external gate được ghi khác |
| Connect timeout | Local fault test, duration thực tới error |
| Slow headers | Cùng deadline objective, không chỉ cùng setter number |
| Slow/trickle body | Total body/deadline behavior và cleanup |
| HTTP 503 baseline | Đúng 1 physical attempt, không auto-retry |
| HTTP 429 with Retry-After | Retry policy/budget/attempt count giống |
| POST outcome unclear | Không tự retry nếu thiếu idempotency/reconciliation |
| Redirect | Disabled baseline, không forward auth sai host |
| Response 200, invalid JSON | Operation decode failure ở application layer |
| Stream cancelled after 200 | Không ghi success sai, release connection |
| Response 10 MiB | Cùng streaming/aggregate scope và memory limits |
| Queue/pool overload | Bounded pending wait, rejection metrics |
| Closed loop | Cùng N slots, đo queue/latency chính xác |
| Open loop | Cùng offered rate/scheduled arrivals |
| Coordinated omission | Không bỏ arrivals/timed-out operations khỏi báo cáo |
| CPU budget | Cùng container/quota/host affinity và GC flags |
| Warm-up | Cùng thời gian và ổn định JIT/pool |
| Logging | Tắt đồng nhất hoặc production-like đồng nhất |
| Sampling | p50/p95/p99 counts/interval đúng |
| No body leak | Test secret redaction trong logs/metrics |
| Resource shutdown | Không bỏ lại threads/pools giữa runs |
| Driver saturation | Driver đủ capacity, không trở thành bottleneck |
| CI reproducibility | Ghi versions/config/runs và sai số |

## 23. Bài thực hành: chọn HTTP client cho Order Service

**Bối cảnh:** Order Service tích hợp Inventory API qua HTTPS. Đội ngũ đang chọn giữa JDK HttpClient, RestClient dùng Apache 5, RestClient dùng JDK và WebClient dùng Reactor Netty. SLO operation: p99 không quá 250 ms ở 1.000 successful operations/s, error rate dưới 0,5% và chi phí CPU phù hợp 4-core container.

Inventory API hỗ trợ GET đọc trạng thái, POST giữ hàng theo idempotency key và HTTP/1.1/HTTP/2. Đôi lúc trả 429/503 hoặc chậm response body.

### Yêu cầu thực hành

1. Chọn **một request contract chuẩn** cho GET và POST: method, path, query, headers, body schema, response bytes.
2. Tạo fake HTTPS server có certificate test CA và server-side logging cho HTTP version, connections, status, request count.
3. Triển khai bốn adapters với shared lifetime và cùng output `AttemptResult` (status, consumed body bytes, outcome).
4. Giới hạn cùng 64 logical in-flight operations; ghi rõ JDK không có max-total pool knob tương đương Apache/Reactor.
5. Đặt `connect timeout=500ms`, response/read gần `1.2s`, pool wait ≤ `250ms` khi transport có hỗ trợ và **outer deadline=2s`. Dùng fault tests để xác minh semantics thực.
6. Chạy baseline HTTPS HTTP/1.1, retry disabled và redirects disabled; assert physical attempts = logical operations.
7. Warm up 60s; đo 180s; lặp tối thiểu 5 runs xen kẽ ứng viên, ghi JDK/OS/GC/heap/quota.
8. Chạy closed-loop ở concurrency 1, 16, 64, 128 và open-loop ở arrival rates quanh target.
9. Ghi p50/p95/p99 đến **full-body complete**, successful ops/s, error/deadline miss, CPU, GC, threads, active connections và pending wait.
10. So cold TLS/handshake với warm keep-alive; kiểm tra hostname verification vẫn bật.
11. Chạy HTTP/2 ở kịch bản riêng; không dùng 64 connections làm proxy cho 64 streams.
12. Bổ sung `GET 503→200` retry policy tối đa 3 attempts, jitter, Retry-After, deadline tổng; báo retry amplification.
13. Với POST, chỉ bật retry khi Partner fake hỗ trợ idempotency key và status lookup; test reset sau side effect không tạo duplicate.
14. Fault test slow headers, slow body, DNS/TLS error, server close idle, pool acquire saturation và cancellation.
15. Kiểm tra WebClient không block event loop, RestClient executor bounded, JDK reusable HttpClient.
16. Không in mọi request vào log trong measurement; nếu so overhead observability, chạy cùng sampling/redaction.
17. Vẽ throughput-vs-load, p99-vs-load và error-vs-load; chọn client thỏa SLO với **headroom**, không chỉ điểm throughput tối đa.
18. Viết báo cáo gồm limitations: protocol/TLS provider khác nhau, không tương đương hoàn toàn về pool, sai số giữa runs, chi phí vận hành/mức quen thuộc của nhóm.

**Tiêu chí đạt:** Mọi candidate gửi cùng request và consume cùng response, timeout/retry/deadline được kiểm chứng bằng faults, kết quả có phân vị và resource metrics, không trộn HTTP/1.1 với HTTP/2 hoặc cold với warm, và quyết định dựa trên SLO của workload thay vì benchmark một con số.

## 24. Sai lầm thường gặp

- **“Đều set timeout 1 giây nên timeout giống nhau.”** Connect, socket/read, pending acquire và request deadline có semantics khác.
- **“Cùng pool size 64 nên JDK và Apache có 64 active connections.”** JDK không cung cấp knob tương đương và HTTP/2 multiplexing làm phép so càng sai.
- **“WebClient nhanh hơn RestClient vì không block.”** Nonblocking tiết kiệm worker threads ở tải cao, không tự giảm network RTT.
- **“RestClient là một transport độc lập.”** RestClient là facade; phải nêu JDK/Apache request factory.
- **“HTTP/2 và HTTP/1.1 so chung một bảng không sao.”** Protocol ảnh hưởng multiplexing/connection model.
- **“Tắt TLS là benchmark công bằng hơn.”** Chỉ có ích ở baseline cô lập; production-like phải giữ TLS verification.
- **“Self-signed certificate thì tắt hostname verification.”** Sai; dùng test CA/certificate đúng host.
- **“Pool 64, pendingAcquire 512 nghĩa là 576 connections.”** Pending là hàng chờ, không phải socket.
- **“Benchmark tạo HttpClient mới mỗi request cho thật độc lập.”** Làm đo cold handshake/object construction thay vì steady state reuse.
- **“Đo tới headers là đủ cho response streaming.”** Body/download có thể mất hàng giây hoặc fail giữa chừng.
- **“Status 200 nghĩa operation thành công.”** Decode, checksum, body consumption và domain validation có thể thất bại.
- **“Cùng p50 thì performance tương đương.”** Tail p95/p99 và deadline miss quan trọng.
- **“Chỉ tính latency requests thành công.”** Che timeouts, errors và overload.
- **“Đo p99 từ vài chục samples là chắc chắn.”** Tail statistical error lớn, cần counts và repetitions.
- **“Max throughput ở overload là con số nên chọn.”** Cần chọn knee trước khi p99/errors vượt SLO.
- **“Closed-loop có p99 tốt thì production open-loop cũng tốt.”** Coordinated omission có thể giấu backlog.
- **“1000 req/s là 1000 giao dịch thành công/s.”** Attempts có thể bao gồm retries và failures.
- **“Retry giúp tỉ lệ thành công tốt nên cứ bật ba lần.”** Khuếch đại tải, tăng latency và nguy cơ duplicate side effects.
- **“Client timeout thì Partner chắc chưa xử lý POST.”** Side effect có thể đã commit; cần idempotency/reconciliation.
- **“Thêm logger/wiretap để debug trong mọi measurement.”** Logging có thể trở thành bottleneck; cần nhóm so riêng.
- **“JMH gọi HTTP là benchmark mạng đáng tin.”** JMH chủ yếu hữu ích cho micro-cost; I/O cần workload/load driver riêng.
- **“Cứ có semaphore 64 thì có 64 TCP connections.”** Semaphore giới hạn logical operations, không chứng minh socket count.
- **“Dùng cùng test server là đủ.”** Còn phải cùng request, protocol, TLS, decoder, load schedule và status policy.
- **“Server CPU 100% nhưng client không đạt 2000 ops/s nên client chậm.”** Có thể server là bottleneck.
- **“Chỉ chạy một lần rồi chọn winner.”** Noise/JIT/GC/nhiệt độ/CPU throttling tạo sai lệch, cần repetitions.
- **“Nonblocking không tiêu thụ memory.”** Direct buffers, event loops, queue và decoder vẫn tốn tài nguyên.
- **“Không cần cleanup pool sau mỗi candidate.”** Background threads/connections làm nhiễu runs tiếp theo.

## 25. Tổng kết và câu hỏi tự kiểm tra

**Ghi nhớ:** So sánh hiệu năng các HTTP clients phải bắt đầu từ **cùng công việc và cùng giới hạn nghiệp vụ**, không bắt đầu từ tên thư viện. Phải phân biệt facade với transport, protocol HTTP/1.1 với HTTP/2, timeout phase với deadline tổng, external concurrency gate với connection pool thật, cold TLS với warm reuse, retry attempt với logical operation và headers completion với full-body completion.

Một kết luận đáng tin cần có request contract tests, fault injection cho timeout/retry, load schedule rõ, warm-up, nhiều repetitions, p50/p95/p99, error/deadline miss rate, successful throughput, CPU/GC/memory, pool telemetry và mô tả giới hạn không tương đương giữa các implementations. **Chọn client đáp ứng SLO ở workload thực tế với độ ổn định, bảo mật và khả năng vận hành**, không chỉ client có microbenchmark nhanh nhất.

### Câu hỏi tự kiểm tra

1. Vì sao `RestClient` dùng Apache 5 và RestClient dùng JDK phải được xem là hai cấu hình khác nhau?
2. Vì sao WebClient không block không đồng nghĩa network round-trip chắc chắn nhanh hơn?
3. Cùng `Duration.ofSeconds(1)` ở hai setters đã chứng minh “same timeout” chưa? Cần kiểm thử gì?
4. Vì sao JDK HttpClient không thể được coi có max 64 active connections chỉ bằng một semaphore?
5. HTTP/2 multiplexing làm thay đổi phép so sánh “số kết nối” như thế nào?
6. Vì sao cần tách cold TLS và warm keep-alive? Có được tắt hostname verification để giảm noise không?
7. Khi Apache có connection request timeout còn JDK không có public knob tương đương, báo cáo nên ghi thế nào?
8. Vì sao chỉ đo `sendAsync` tới thời điểm nhận headers có thể sai khi download file?
9. Tại sao cần đo cả physical HTTP attempts và logical operations khi bật retry?
10. HTTP 503 khác connect timeout ở trường `http_status` thế nào?
11. Coordinated omission là gì và nó khiến closed-loop p99 có thể bị lạc quan ra sao?
12. Một ứng viên có throughput cao hơn nhưng p99 và error ratio vượt SLO có thực sự tốt hơn không?
13. Khi server CPU đã đạt 100%, có thể kết luận client là bottleneck không?
14. Vì sao không nên dùng `new HttpClient` mỗi request trong steady-state benchmark?
15. Khi nào dùng JMH, và khi nào dùng HTTP load test với server riêng?
16. Nếu WebClient và RestClient dùng các JSON codecs khác nhau, cần kiểm soát tầng nào để so sánh công bằng?
17. Với POST bị reset sau khi server đã tạo shipment, có được retry tự động không?
18. Cần ghi những thông tin môi trường nào để người khác có thể lặp lại benchmark?
19. Vì sao latency p99 chỉ trên successful requests là chưa đủ khi timeout/rejections cao?
20. Làm thế nào tách tác động của connection pooling, TLS, serialization, retry và scheduling khi performance thay đổi?
