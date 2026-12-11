# Read timeout, response timeout và request chưa được hủy thật sự

Một dịch vụ thanh toán gọi HTTP POST tới đối tác. Sau ba giây, client ghi log **Read timeout** và trả lỗi cho người dùng. Nhưng phía đối tác vẫn hoàn tất giao dịch ở giây thứ tư. Một worker khác lập tức retry, tạo thêm giao dịch thứ hai. Trong dashboard, mọi thứ trông như “client đã timeout rồi”, song điều đó không chứng minh **request đã bị hủy ở server**, không chứng minh body đã ngừng truyền, và càng không chứng minh side effect chưa xảy ra.

Tình huống khác: ứng dụng gọi GET để tải một body lớn. Provider trả headers sau 100 ms, rồi truyền 1 KiB mỗi 400 ms. Bộ đếm **read idle timeout 500 ms** không bao giờ hết hạn vì vẫn có bytes đến đều đặn, nhưng toàn bộ request kéo dài hàng chục giây, vượt SLA năm giây. Một phép đo response time chỉ tới headers vẫn báo “nhanh”.

Vấn đề của chương **Vận hành và sự cố** này là phân biệt ba câu hỏi độc lập:

1. **Đồng hồ nào đã hết hạn?** Thời gian chờ connection, headers, một lần đọc body, toàn bộ response hay end-to-end operation?
2. **Ai đã ngừng chờ và điều gì thật sự bị hủy?** Future, subscription, task, HTTP exchange, TCP connection hay server-side business transaction?
3. **Hậu quả cần kiểm soát là gì?** HTTP request có thể vẫn chạy, resource có thể vẫn bị giữ, hoặc một lệnh có side effect có thể đã được commit dù caller không nhận được response.

Bài học thuộc module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client Java tin cậy cho tích hợp dịch vụ từ URI, header, method và response đến authentication, timeout, retry, connection pooling, observability và kiểm thử mạng bất thường. Ví dụ dùng **JDK HttpClient**, **Spring RestClient**, **Spring WebClient**, **Reactor Netty**, JUnit 5 và HTTP test server. Không có SPECIAL_NOTE bổ sung.

Sau khi học, bạn có thể:

- Tách **connect timeout, pool acquisition timeout, response-header timeout, read idle timeout, body-read timeout, request timeout và overall operation deadline**.
- Phân biệt **HTTP 408/504** với timeout phát sinh trong chính client, và phân biệt timeout với caller cancellation.
- Hiểu semantics cụ thể của JDK HttpRequest.timeout, HTTP BodyHandlers, RestClient request factory, Reactor Netty responseTimeout và Reactor Mono.timeout.
- Giải thích tại sao **canceled Future / reactive subscription** chỉ là tín hiệu hủy, không phải bảo đảm server rollback.
- Thiết kế **deadline propagation, retry budget, idempotency key, reconciliation và bounded resources**.
- Viết tests để chứng minh server có thể xử lý lệnh sau khi client timeout hoặc cancel.
- Xây dựng dashboard, alert và incident runbook phân biệt nghẽn pool, upstream chậm headers, body stall, slow trickle và detached/background requests.

> **Giới hạn ví dụ:** Java 21+, Spring Framework 6.x, Reactor Core/Netty tương thích BOM, JUnit Jupiter 5. Tên API và method signatures cần đối chiếu phiên bản thư viện ứng dụng đang dùng trước khi đưa vào production. Các deadlines, thời gian và số liệu trong bài là **giả định minh họa**, không phải kết quả benchmark. Các ví dụ HTTP loopback dùng dữ liệu giả; tuyệt đối không thay production TLS/hostname verification hoặc token security bằng cấu hình test.

## 1. Mô hình thời gian thực của một outbound HTTP request

### 1.1. Một lời gọi có nhiều giai đoạn

~~~mermaid
flowchart LR
    A["Logical request arrival"] --> B["Queue / bulkhead"]
    B --> C["Pool acquire"]
    C --> D["DNS / TCP / TLS"]
    D --> E["Write request headers + body"]
    E --> F["Wait response headers"]
    F --> G["Read response body chunks"]
    G --> H["Decode + validate"]
    H --> I["Commit result / reply"]
~~~

Không phải mọi request đi qua đúng các bước một cách tuần tự: connection reuse bỏ qua TCP/TLS cho một lượt; HTTP/2 multiplex nhiều streams trên một connection; request body có thể được upload đồng thời với response; client asynchronous có nhiều callbacks. Tuy vậy, sơ đồ giúp xác định **timer bắt đầu ở đâu và dừng ở đâu**.

### 1.2. Bốn mốc cần log hoặc trace

| Mốc | Ý nghĩa | Vì sao quan trọng |
| --- | --- | --- |
| **Logical start** | Khi application nhận công việc. | Tính SLA thực gồm cả queue. |
| **Request transmitted** | Khi HTTP request đã được gửi một phần/toàn phần. | Sau mốc này side effect có thể xảy ra. |
| **Response headers received** | Client đã biết HTTP status. | Chưa đồng nghĩa đã đọc/giải mã xong body. |
| **Body consumed / operation completed** | Caller có kết quả hợp lệ hoặc failure. | Đo end-to-end duration. |

Với một API có status 200 nhưng body nhận sau mười giây, **time-to-first-byte** có thể nhỏ còn **time-to-last-byte** rất lớn. Nếu chỉ đo status/headers, bạn có thể kết luận sai rằng upstream nhanh.

### 1.3. Công thức budget nên áp dụng

~~~text
T_end_to_end =
  T_admission_wait
  + T_pool_wait
  + T_resolve_connect_tls
  + T_request_upload
  + T_wait_headers
  + T_response_body
  + T_decode_and_business
  + T_backoff_and_retries
~~~

Đây là **mô hình các khoảng thời gian** trên critical path của một operation. Một số giai đoạn có thể chồng lắp hoặc xảy ra nhiều lần khi retry; không cộng các metrics con không cùng ranh giới đo rồi cho rằng bằng chính xác tổng. Cần một **deadline tuyệt đối từ logical start** để chặn mọi giai đoạn và retries trong cùng ngân sách.

### 1.4. Một ví dụ timeline có sự cố

~~~text
00:00.000  Application nhận yêu cầu tạo đơn.
00:00.050  Được cấp bulkhead permit.
00:00.140  Lấy được connection.
00:00.160  POST bắt đầu gửi.
00:00.240  Provider nhận và ghi đơn vào DB.
00:02.000  Client không nhận thêm bytes; idle read timeout.
00:02.015  Application trả 504 cho caller.
00:02.050  Caller retry POST với request ID mới.
00:03.200  Provider commit/hoàn tất đơn ban đầu.
00:03.350  Provider bắt đầu xử lý POST thứ hai.
~~~

Đồng hồ của client chỉ chứng minh rằng **client không thể chờ tiếp**. Nó không chứng minh provider đã hủy transaction đầu tiên. Nếu người dùng nhận lỗi, trạng thái nghiệp vụ có thể là **UNKNOWN / PENDING RECONCILIATION**, không phải chắc chắn FAILED.

## 2. Bản đồ timeout: tên gần giống nhưng phạm vi khác

### 2.1. Không tồn tại một “HTTP timeout” duy nhất

| Loại | Bắt đầu tính từ đâu? | Kết thúc/kích hoạt khi nào? | Điều nó **không** bảo đảm |
| --- | --- | --- | --- |
| **Admission timeout** | Logical request chờ bulkhead/worker queue. | Chưa được nhận vào xử lý trong budget. | Không biết upstream đã được gọi nếu cấu hình ranh giới sai. |
| **Pool acquire timeout** | Đợi connection/HTTP2 stream slot. | Không lấy được slot trước hạn. | Không đồng nghĩa DNS/connect chậm. |
| **DNS resolution timeout** | Resolver được gọi. | Resolver không cho kết quả trong limit. | Không tự kiểm soát mọi DNS stack qua một connect timeout. |
| **Connect timeout** | Bắt đầu tạo TCP connection. | TCP không được thiết lập kịp. | Không giới hạn response/body duration. |
| **TLS handshake timeout** | Bắt đầu handshake. | Không hoàn thành TLS handshake trước hạn. | Không bảo đảm chứng thư được trust hay server trả nhanh. |
| **Request write timeout** | Gửi headers/body. | Không gửi được đủ bytes do peer chậm/socket stall. | Không bao thời gian server xử lý sau upload. |
| **Response-header timeout** | Gửi request và chờ status/headers theo client policy. | Headers không đến kịp. | Không giới hạn toàn bộ response body. |
| **Read idle timeout** | Trong giai đoạn đọc response. | Không có network read tiến triển trong một khoảng liên tục. | Slow trickle bytes có thể reset timer mãi. |
| **Full-body timeout** | Bắt đầu body consumption hoặc deadline bao body. | Body không hoàn tất trước hạn. | Không hủy side effect server. |
| **Per-attempt timeout** | Mỗi HTTP attempt. | Attempt vượt budget của nó. | Nhiều retries có thể vượt SLA tổng. |
| **Overall deadline** | Khi logical operation bắt đầu. | Hết ngân sách toàn operation. | Không tự rollback side effect đã commit. |

Tên gọi có thể khác giữa transport và framework. **Read timeout** trong một request factory blocking thường là thời gian chờ dữ liệu từ socket, nhưng semantics cụ thể phụ thuộc implementation; **responseTimeout** của Reactor Netty có phạm vi được mô tả trong tài liệu Reactor Netty; **Mono.timeout** là operator ở mức publisher. Không dùng cùng số “3000 ms” rồi giả định ba thiết lập tương đương.

### 2.2. Response-header timeout khác full-response timeout

~~~text
GET /report
  t=0 ms: request sent
  t=100 ms: 200 OK + headers received
  t=110 ms: body chunk 1
  t=210 ms: body chunk 2
  t=310 ms: body chunk 3
  ...
  t=30 s: final body chunk
~~~

Response headers tới sau **100 ms**; một timer dừng ở headers có thể báo tốt. Nhưng ứng dụng cần full JSON mới xử lý được nên thực tế latency là **30 giây**. Nếu SLA năm giây, cần thêm **overall deadline hoặc full-body budget**, không chỉ time-to-first-byte.

### 2.3. Read idle timeout khác tổng thời gian đọc

Nếu giới hạn “không có bytes mới trong 500 ms”, server gửi **1 byte mỗi 400 ms** thì mỗi lần đọc vẫn tiến triển. Sau 1000 bytes, total elapsed có thể tới khoảng 400 giây. Kết quả: **read idle timeout không nổ**, nhưng SLA đã vượt xa. Đây là lý do phải kết hợp idle timeout với **total deadline**.

### 2.4. HTTP 408 và 504 không phải client-side timeout

- **HTTP 408 Request Timeout:** Server báo không nhận được toàn bộ request message trong thời gian sẵn sàng chờ, theo HTTP semantics.
- **HTTP 504 Gateway Timeout:** Gateway/proxy báo không nhận được response kịp từ upstream của nó.
- **Client-side TimeoutException / SocketTimeoutException / responseTimeout:** Client tự ngừng chờ theo cấu hình; có thể **chưa từng nhận HTTP response/status**.

Không ghi **httpStatus=504** chỉ vì Java ném TimeoutException. Nếu không có status line, metadata nên là **httpStatus=null** và **timeoutStage** có giá trị. Ngược lại, nhận status **504** có nghĩa client đã nhận **một HTTP response**; body có thể rỗng hoặc chứa error metadata.

### 2.5. Deadline tuyệt đối so với duration tương đối

Một ngân sách request tổng năm giây từ lúc bắt đầu cần chạy qua nhiều bước. Nếu mỗi bước được cấp năm giây riêng:

~~~text
queue 5 s + connect 5 s + headers 5 s + body 5 s
  = có thể kéo dài 20 s trước khi báo lỗi
~~~

Đúng hơn là tính một deadline:

~~~text
deadline = logical_start_monotonic_time + 5 seconds
remaining = deadline - now

before each potentially blocking stage:
  if remaining <= 0: reject/timeout
  else cap stage budget by remaining
~~~

Dùng **monotonic time** cho durations trong một process. Nếu truyền deadline qua các dịch vụ khác máy, clock skew cần được xử lý: có thể truyền remaining timeout/budget và gắn timestamp quan sát cho tracing, thay vì tin tuyệt đối vào wall-clock của một peer.

## 3. Cancellation là tín hiệu, không phải cam kết rollback

### 3.1. Các mức “đã hủy”

~~~mermaid
flowchart TD
    A["Caller timeout / disconnect"] --> B["Application stops waiting"]
    B --> C["Task or subscription receives cancel"]
    C --> D["HTTP client attempts exchange cancellation"]
    D --> E["Socket close / HTTP2 reset / resource release"]
    E --> F["Server may notice disconnect upon I/O"]
    F --> G{"Business side effect already committed?"}
    G -->|Có| H["Reconcile; network cancel cannot rollback"]
    G -->|Chưa| I["Server may still proceed without cooperative cancellation"]
~~~

Không phải mọi bước đều xảy ra. Có thể caller disconnect nhưng application vẫn chạy một fire-and-forget task, không gửi cancellation xuống HTTP client. Client cũng có thể đóng stream/TCP connection mà server đang xử lý DB transaction không kiểm tra socket nữa. **Chấm dứt kết nối mạng không tương đương rollback cơ sở dữ liệu**.

### 3.2. Phân biệt bốn nhận định

| Nhận định | Có thể kiểm chứng bằng gì? | Kết luận không được suy |
| --- | --- | --- |
| **Caller không còn chờ** | Request controller/future timeout log. | Server đã ngừng. |
| **Cancellation đã được yêu cầu** | CompletableFuture.cancel, Reactor CANCEL signal. | TCP đã đóng ngay. |
| **Transport đã ngắt** | Socket/HTTP2 stream close/reset telemetry. | Provider chưa commit. |
| **Provider xác nhận không commit hoặc rollback** | Provider transaction/status API, idempotency record, reconciliation. | Không thể suy chỉ từ client timeout. |

### 3.3. Cancellation có thể đến từ nhiều nguồn

- **User hủy thao tác:** UI cancel hoặc client connection disconnect.
- **Deadline gateway:** API gateway hết hạn chờ application.
- **Application timeout:** CompletableFuture/Reactor timeout operator.
- **Worker/job cancellation:** Shutdown, redeploy, scheduler cancel, distributed job abort.
- **Bulkhead/load shedding:** Reject trước khi tạo outbound request.
- **Circuit breaker:** Fail fast trước khi gửi request; không đồng nghĩa hủy những requests đã đi.

Mỗi nguồn cần biết **outbound request đã bắt đầu chưa**. Nếu bulkhead reject trước send, không cần reconcile upstream. Nếu POST đã được truyền đủ, outcome khi timeout có thể **UNKNOWN**.

### 3.4. Không thể đảm bảo “cancel thật sự” chỉ qua log local

Một dòng:

~~~text
request_timeout: 3000 ms, canceled=true
~~~

chỉ là **công bố của application**. Để kết luận chính xác, cần correlation tới client exchange, connection close/stream reset, provider logs và (nếu nghiệp vụ có side effect) query trạng thái giao dịch. Một server có thể tiếp tục công việc sau khi client đã rời đi, đặc biệt nếu nó ghi DB trước khi gửi response hoặc chuyển việc vào queue nội bộ.

### 3.5. HTTP/1.1 và HTTP/2 có cơ chế hủy khác nhau

Với HTTP/1.1, hủy một request đang dùng connection có thể khiến client phải **đóng connection** thay vì reuse, tùy client/transport/body stage. Với HTTP/2, client có thể hủy **một stream** bằng reset mà vẫn giữ TCP connection phục vụ streams khác. Nhưng HTTP/2 RST_STREAM không hủy side effect nghiệp vụ của server đã xảy ra. Đừng suy **closed socket count** là số operation đã hủy khi dùng HTTP/2 multiplexing.

### 3.6. Hủy task nhưng request vẫn chạy trong detached work

~~~java
// Anti-pattern: tạo một yêu cầu không còn thuộc vòng đời caller.
CompletableFuture.runAsync(
    () -> paymentClient.charge(command));

return "request accepted";
~~~

Nếu không có hệ thống queue/durable job/trace và ownership rõ, request có thể tiếp tục sau khi caller timeout, mất correlation, không có retry budget và không có nơi lấy kết quả. Không dùng “fire-and-forget” để giải quyết latency. Với công việc thật sự asynchronous, dùng **durable job ID, state machine, idempotency và reconciliation**, không để một task vô chủ chạy im lặng.

## 4. JDK HttpClient: đồng bộ, bất đồng bộ và body consumption

### 4.1. HttpRequest.timeout không thay thế mọi timer

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;

HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
            URI.create("https://inventory.example.test/v1/items/SKU-7"))
        .timeout(Duration.ofSeconds(3))
        .header("Accept", "application/json")
        .GET()
        .build();
~~~

- **connectTimeout** của HttpClient liên quan đến thiết lập kết nối mới, không phải thời gian chờ response của một connection được reuse.
- **HttpRequest.timeout** là timeout được định nghĩa cho HTTP request bởi JDK. Khi hết hạn, call có thể phát **HttpTimeoutException**; tùy giai đoạn và body handler, cần kiểm tra thực tế phạm vi cover của call.
- Với **BodyHandlers.ofString() / ofByteArray()**, send thường chờ body được nhận/ghép theo handler, nhưng dùng chúng với response cực lớn có thể gây memory pressure.
- Với **BodyHandlers.ofInputStream()**, send có thể trả về khi headers đã đến và response body được cung cấp như **InputStream đọc sau đó**; đừng mặc định request timeout bảo vệ mọi thao tác đọc stream kéo dài phía sau.

### 4.2. Ví dụ body được đọc sau khi send đã trả về

~~~java
import java.io.InputStream;
import java.net.http.HttpResponse;

HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

int status = response.statusCode(); // Có thể đã có headers.
try (InputStream body = response.body()) {
    byte[] firstBytes = body.readNBytes(4096);
    // Một response lớn có thể còn rất nhiều bytes sau firstBytes.
}
~~~

Việc có status sau send **không có nghĩa đã tải xong body**, và **đóng InputStream** cần làm ngay cả khi parser/validator fail. Tùy JDK implementation, close có thể khiến connection không được reuse nếu body chưa đọc hết; nhưng đó là lựa chọn tốt hơn việc giữ stream/connection lease treo.

### 4.3. Phân biệt response timeout với body-read timeout trong log

~~~text
Case A:
  send(...) đợi response headers quá hạn
  -> HttpTimeoutException / connect timeout subtype tùy giai đoạn.

Case B:
  send(...) đã trả HttpResponse<InputStream>
  -> sau đó body.read(...) đứng chờ
  -> read deadline/cancel riêng phải bảo vệ.

Case C:
  send(...) trả status 504
  -> Đây là HTTP response, không phải exception do client timeout.
~~~

Vì exception type phụ thuộc JDK/connector/version, incident classifier phải thu thập **stage, actual status nếu đã nhận, cause chain, duration và cancellation source**. Không tự gán cả ba vào cùng loại SOCKET_TIMEOUT.

### 4.4. sendAsync trả CompletableFuture và cancel là best effort

~~~java
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;

CompletableFuture<HttpResponse<byte[]>> inFlight =
        http.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

// Khi caller đã bỏ yêu cầu:
boolean accepted = inFlight.cancel(true);
// accepted nói về trạng thái future, không chứng minh server rollback.
~~~

JDK HttpClient hỗ trợ nỗ lực hủy các exchange từ CompletableFuture của sendAsync. Tuy vậy, cancellation **có thể không có hiệu lực ngay**, có thể đóng/không reuse connection tùy protocol, và **không thể undo thao tác đã gửi tới server**. Java Future.cancel trả boolean theo semantics Future, không phải xác nhận từ provider rằng request chưa được xử lý.

### 4.5. Đặt overall deadline có nỗ lực cancel

Một cách kiểm soát từ caller, phù hợp cho test responses nhỏ:

~~~java
import java.time.Duration;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static HttpResponse<byte[]> fetchWithBudget(
        HttpClient http,
        HttpRequest request,
        Duration remaining)
        throws InterruptedException, ExecutionException,
               TimeoutException {
    if (remaining.isZero() || remaining.isNegative()) {
        throw new TimeoutException("No remaining operation budget");
    }

    CompletableFuture<HttpResponse<byte[]>> exchange =
            http.sendAsync(
                    request, HttpResponse.BodyHandlers.ofByteArray());
    try {
        return exchange.get(
                remaining.toNanos(), TimeUnit.NANOSECONDS);
    } catch (TimeoutException ex) {
        exchange.cancel(true); // Best-effort transport cancellation.
        throw ex;
    } catch (InterruptedException ex) {
        exchange.cancel(true);
        Thread.currentThread().interrupt();
        throw ex;
    }
}
~~~

Đây là **mẫu điều phối deadline cho small response**: timeout của get áp vào việc caller đợi **CompletionStage của toàn body**, vì BodyHandlers.ofByteArray() chỉ hoàn thành khi body đã được tạo theo handler. Không dùng ofByteArray() vô hạn cho bodies không tin cậy; cần bounded BodySubscriber/streaming decoder, per-connection/per-read policy và tổng deadline bao việc tiêu thụ dữ liệu. **Future.get(timeout)** chỉ giới hạn thời gian caller chờ; lệnh cancel là nỗ lực hủy asynchronous exchange, không phải cam kết network/server dừng.

### 4.6. Cạm bẫy CompletableFuture.orTimeout

~~~java
CompletableFuture<HttpResponse<byte[]>> pending =
        http.sendAsync(
                request, HttpResponse.BodyHandlers.ofByteArray());

pending.orTimeout(3, TimeUnit.SECONDS);
~~~

Operator **orTimeout** đặt thời hạn exceptional completion lên CompletableFuture, nhưng việc future hoàn thành với TimeoutException **không tự chứng minh underlying HTTP exchange đã bị hủy ở transport hoặc server**. Không đồng nhất exceptional completion với socket close; khi cần hủy, gắn cancellation path rõ ràng và xác minh connector behavior bằng test. Tránh tạo một detached timeout future rồi bỏ qua reference tới HTTP exchange gốc.

### 4.7. Dấu vết cần thu cho JDK

| Dữ kiện | Ví dụ |
| --- | --- |
| Operation | GET inventory, POST charge |
| Request attempt number | 1/2 |
| Time until headers | 120 ms hoặc none |
| HTTP status | 200, 503 hoặc null |
| Body fully consumed | true/false |
| Timeout stage | CONNECT, WAIT_HEADERS, BODY_READ, OVERALL |
| Cancellation requested | true/false + source |
| Result classification | HTTP_ERROR, CLIENT_TIMEOUT, CANCELLED, UNKNOWN_EFFECT |
| Provider correlation | Request ID/idempotency key đã sanitize |

Không log Authorization, cookies, full payload, query secrets hoặc raw body khi chỉ cần phân tích timeout.

## 5. Spring RestClient: timeout phụ thuộc request factory

### 5.1. RestClient không tạo một timeout thống nhất

**Spring RestClient** cung cấp API đồng bộ với builder, retrieve và exchange. Nhưng connect/read timeout được thực thi bởi **ClientHttpRequestFactory** phía dưới, ví dụ SimpleClientHttpRequestFactory, JdkClientHttpRequestFactory hoặc HttpComponentsClientHttpRequestFactory. Không có lý do để suy rằng cấu hình timeout trên factory A tương đương timeout của factory B về DNS, connection leasing, TLS handshake, response headers hoặc body read.

Một service có thể chuyển dependency rồi nhận request factory khác do classpath/auto-configuration. Khi điều tra incident, phải ghi **factory đang thực sự sử dụng**. Nếu có proxy, keep-alive và pooling, cấu hình connection/request timeout ở tầng Apache/Netty/JDK còn quan trọng hơn tên RestClient.

### 5.2. SimpleClientHttpRequestFactory ví dụ

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(1500);    // milliseconds

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
~~~

Ví dụ trên dùng setter kiểu số milliseconds của Spring Framework 6.x. **Read timeout ở factory này là cấu hình đọc underlying connection**, không phải lời hứa “toàn bộ HTTP operation hoàn tất trong 1500 ms”. Nếu response tiến triển từng chunk ở khoảng cách dưới read timeout, body có thể kéo dài lâu hơn 1500 ms. Thời gian chờ executor, bulkhead và business work bên ngoài RestClient cũng không nằm dưới read timeout đó.

### 5.3. Apache HttpComponents: thêm connection request timeout

Khi dùng Apache HttpClient 5 qua Spring request factory, có thể cần **connection request timeout** cho lease từ pool, connect timeout và response/socket timeout. Các APIs builder/settings thay đổi theo phiên bản Spring/HttpClient; nên kiểm tra chính xác BOM. Một schematic configuration:

~~~text
connectionRequestTimeout: budget chờ lease từ pool
connectTimeout:           budget thiết lập connection mới
response/socketTimeout:  budget chờ response/read theo transport
overallDeadline:         application tự bao toàn logical operation
~~~

Nếu pool chỉ có 20 connections và có 200 blocking operations, thời gian **chờ lease** có thể lớn dù provider trả rất nhanh khi được gọi. Log “read timeout” mà không có pool metrics sẽ dẫn hướng điều tra sai. Đừng cộng connect timeout với pool wait rồi giả định đã giới hạn overall deadline.

### 5.4. RestClient.retrieve và exchange là đường xử lý status khác nhau

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

InventoryDto inventory = client.get()
        .uri("/v1/inventory/{sku}", "SKU-7")
        .retrieve()
        .onStatus(HttpStatusCode::isError,
                (request, response) -> {
                    int status = response.getStatusCode().value();
                    throw new IllegalStateException(
                            "Upstream HTTP status " + status);
                })
        .body(InventoryDto.class);
~~~

Với **retrieve()**, Spring áp default hoặc custom status handlers cho 4xx/5xx. Nếu dùng **exchange()**, code application chịu trách nhiệm kiểm tra status/body theo API semantics của exchange. **Một HTTP 504 đã nhận** không giống read timeout trong factory; ở đây status handler thấy **504**. Nếu thực sự connect/read timeout, thường không có response status để handler chạy; exception từ request factory hoặc wrapper cần được phân loại.

### 5.5. Không biến read timeout thành “không có inventory”

~~~java
// Sai nếu mọi failure được xem là resource không tồn tại.
try {
    return client.get()
            .uri("/v1/inventory/{sku}", sku)
            .retrieve()
            .body(InventoryDto.class);
} catch (Exception ignored) {
    return null;
}
~~~

Đoạn trên che mất DNS/TLS lỗi, 401, 503, JSON malformed, pool starvation và timeout. Một API trả 404 có thể được ứng dụng map sang NotFound theo contract; **read timeout không phải bằng chứng SKU không tồn tại**.

### 5.6. Một blocking method không tự hủy khi caller rời đi

Nếu một Servlet handler gọi RestClient blocking trên một worker, gateway ngừng chờ sau hai giây **không tự chứng minh worker đang chặn đã bị interrupt**. Worker có thể tiếp tục cho tới khi underlying request factory timeout hoặc body hoàn tất. Với Servlet async request hoặc Spring MVC configured virtual threads, cancellation propagation còn phụ thuộc cách orchestration triển khai. Cần:

- Operation deadline từ ingress đến outbound.
- Tín hiệu cancel/interrupt xuống task khi framework hỗ trợ.
- HTTP request factory có timeouts tương thích.
- Thước đo active workers sau ingress disconnect.
- Test server tiếp tục xử lý phía upstream khi response tới muộn.

Một **Thread.interrupt()** không phải cơ chế chắc chắn buộc mọi blocking I/O native hoặc JDBC ngừng; kiểm chứng theo library version và resource cleanup.

## 6. Reactor Netty responseTimeout: khoảng lặng giữa network reads

### 6.1. Response timeout ở tầng transport

Reactor Netty HttpClient cung cấp **responseTimeout(Duration)**. Theo mô tả của Reactor Netty, đây là duration tối đa **giữa các hoạt động đọc mức network** trong quá trình đọc response, không phải một đồng hồ tuyệt đối tính tổng thời gian tất cả chunks cộng lại.

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;

HttpClient nettyHttp = HttpClient.create()
        .responseTimeout(Duration.ofSeconds(2));
~~~

Vì vậy, cần phân biệt:

~~~text
headers rồi không có body bytes trong 3 s
  -> Có thể bị responseTimeout(2 s).

response truyền bytes đều mỗi 1 s suốt 30 s
  -> Từng khoảng lặng dưới 2 s;
     responseTimeout không phải tổng 2 s.
~~~

**Điểm mấu chốt:** responseTimeout là transport-level protection cho response inactivity, còn **Mono.timeout** có thể được dùng làm application-level whole publisher timeout. Không cấu hình responseTimeout=2 s rồi cho rằng mọi GET phải xong sau hai giây.

### 6.2. Cấu hình Reactor Netty: pool, connect, response

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool = ConnectionProvider.builder(
        "inventory-outbound")
        .maxConnections(50)
        .pendingAcquireMaxCount(100)
        .pendingAcquireTimeout(Duration.ofMillis(600))
        .build();

HttpClient http = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
        .responseTimeout(Duration.ofSeconds(2))
        .followRedirect(false);

WebClient webClient = WebClient.builder()
        .baseUrl("https://inventory.example.test")
        .clientConnector(
                new ReactorClientHttpConnector(http))
        .build();

// Khi ứng dụng shutdown và không còn in-flight operations:
pool.dispose();
~~~

**pool pendingAcquireTimeout=600ms** khác **TCP connect timeout=1000ms** và **responseTimeout=2s**. Một request có thể hết hạn vì queue chờ connection dù HTTP server chưa hề nhìn thấy nó. Nếu dùng HTTP/2, connection count và active stream count không tương đương; pool/stream limits phải được quan sát riêng. Nếu cấu hình SSL handshake timeout, wiretap, resolver hoặc proxy, thêm ranh giới đó vào breakdown.

### 6.3. Không nhầm Reactor Netty responseTimeout với Reactor Mono.timeout

| Thuộc tính | Reactor Netty responseTimeout | Reactor Core Mono.timeout |
| --- | --- | --- |
| **Tầng** | HTTP client transport/Netty pipeline. | Reactive publisher signals. |
| **Đơn vị quan sát** | Read inactivity theo transport. | Thời gian tới tín hiệu publisher hoặc thời gian giữa tín hiệu tùy operator. |
| **Bao body trọn vẹn?** | Không phải absolute total elapsed budget. | Có thể, nếu đặt trên Mono chỉ hoàn tất khi body được consume. |
| **Có tự biết queue upstream service không?** | Không; chỉ phạm vi Netty exchange. | Có nếu publisher bao queue/pool/decode từ subscription. |
| **Hủy được side effect server?** | Không. | Không. |

Một **Flux.timeout** có semantics theo signals của Flux và có thể reset giữa elements; nếu cần absolute deadline cho cả một streaming operation, dùng một overall budget/cancellation controller riêng, không gắn mỗi-element idle timeout rồi tưởng là tổng.

### 6.4. ResponseTimeout không đồng nhất với server request timeout

Một API gateway có thể tự timeout sau 5 s và gửi HTTP 504; trong khi Netty responseTimeout=2s có thể kết thúc trước khi gateway kịp gửi 504. Khi ấy client thấy **local timeout**, không có HTTP status. Nếu Netty responseTimeout=8s, client có thể nhận HTTP 504 ở giây thứ năm, là **HTTP_ERROR(504)**. Hai log này có thể cùng nguồn root cause nhưng khác quan sát và cách retry.

### 6.5. Lỗi khác nhau khi đọc body

Một body nhận một phần rồi connection reset có thể phát premature close/IOException/codec error tùy transport. Nếu status 200 đã nhận, failure diagnostic nên gồm:

~~~text
actualHttpStatus = 200
bodyCompleted = false
failureStage = RESPONSE_BODY
transportCause = connection_reset
~~~

Không đánh đồng với **200 JSON null**, cũng không coi là **success** chỉ vì headers đã đến. Đọc body đầy đủ, checksum/schema validation khi cần, và cleanup connection/stream trên failure.

## 7. Spring WebClient: timeout publisher và propagation cancellation

### 7.1. Đặt timer ở đúng vị trí trong reactive chain

Ví dụ WebClient GET yêu cầu full JSON:

~~~java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

public final class InventoryReactiveClient {
    private final WebClient webClient;

    public InventoryReactiveClient(WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<InventoryDto> get(String sku) {
        return webClient.get()
                .uri("/v1/inventory/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .exchangeToMono(response -> {
                    int status = response.statusCode().value();
                    if (status != 200) {
                        return response.releaseBody().then(
                                Mono.<InventoryDto>error(
                                    new IllegalStateException(
                                        "HTTP " + status)));
                    }
                    return response.bodyToMono(InventoryDto.class)
                            .switchIfEmpty(Mono.error(
                                    new IllegalStateException(
                                        "Empty inventory response")))
                            .doOnNext(InventoryDto::validate);
                })
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Tại đây **Mono<InventoryDto>** chỉ hoàn tất khi bodyToMono đã giải mã dữ liệu và validate; do đó **Mono.timeout(3s)** có thể áp cho khoảng từ subscription tới value/error/complete của toàn chain này. Nếu đặt timeout chỉ lên một publisher đã hoàn thành khi headers đến và body được xử lý ở nơi khác, nó không bảo vệ **full body consumption**.

Lưu ý **3 giây kể từ subscription không bao gồm thời gian nằm ngoài publisher**: ingress queue, chờ submit job trước khi subscribe, các blocking transforms sau stage timeout hoặc retries nằm ngoài chain đều có thể vượt overall logical deadline. Cần timer từ lúc logical operation bắt đầu và truyền remaining budget vào chain.

### 7.2. Mono.timeout phát error và yêu cầu hủy upstream subscription

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

Mono<InventoryDto> upstream =
        inventoryReactiveClient.get("SKU-7")
                .doFinally(signal -> {
                    if (signal == SignalType.CANCEL) {
                        // Ghi metric application cancel requested.
                    }
                });

Mono<InventoryDto> guarded = upstream
        .timeout(Duration.ofSeconds(2));
~~~

Khi timeout operator hết hạn, nó phát **TimeoutException** xuống downstream và hủy upstream subscription theo Reactor semantics. Nhưng điều đó chỉ xác nhận cancellation **đã được phát tới publisher chain**. Việc HTTP connector có đóng một channel hay hủy stream, và provider có dừng processing hay không, là những bước độc lập cần test.

**Cẩn thận nơi đặt doFinally:** Nếu đo signal ở phía **sau** timeout operator, downstream nhìn thấy **ON_ERROR** (timeout) chứ không nhất thiết CANCEL. Để xác minh hủy subscription gốc, đặt doFinally **phía trước** timeout operator như ví dụ. Nếu bạn đặt timeout hai lần (một trong get và một ngoài), phải biết timer nào thắng; test nên chọn một tầng rõ để không nhầm failure source.

### 7.3. Không tạo detached subscription trong WebClient filter/adapter

~~~java
// Sai: request được subscribe độc lập khỏi publisher caller.
webClient.post()
        .uri("/v1/payments")
        .bodyValue(command)
        .retrieve()
        .bodyToMono(String.class)
        .subscribe();

return Mono.just("accepted");
~~~

Caller cancel publisher trả về **không hủy được subscription do code tự tạo**. HTTP POST có thể tiếp tục trong background, và lỗi chỉ xuất hiện trong reactor hooks/logs thay vì flow nghiệp vụ. Nếu muốn asynchronous job, phải có **queue/durable state/idempotency**, không giấu một detached subscribe trong adapter.

### 7.4. Timeout không phải một dạng response HTTP 504

~~~java
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .bodyToMono(InventoryDto.class)
        .timeout(Duration.ofSeconds(3))
        .onErrorMap(java.util.concurrent.TimeoutException.class,
                ex -> new DependencyDeadlineExceeded(
                        "Inventory deadline elapsed", ex));
~~~

**DependencyDeadlineExceeded** là một exception riêng của ứng dụng cần định nghĩa. Đoạn này minh họa cách phân loại **local deadline**. Khi provider trả HTTP 504, WebClient.retrieve thường phát **WebClientResponseException** với status 504, không tự trở thành TimeoutException. Đừng map mọi WebClientResponseException hoặc 504 thành timeout local rồi bỏ status.

### 7.5. Cancellation khi caller disconnect không tự động xuyên mọi tầng

Nếu WebFlux handler return một Mono được tạo đúng và framework cancel subscription khi connection tới caller bị đóng, cancellation **có thể** đi xuống WebClient. Nhưng nếu handler:

- subscribe() thủ công.
- Đưa command sang queue/ExecutorService mà không giữ cancel handle.
- Biến Mono thành CompletionStage không nối cancellation.
- Bắt lỗi và trigger retry ở publisher khác không cùng lifecycle.
- Chạy blocking JDBC/CPU work ngoài publisher không hợp tác cancellation.

thì outbound call có thể vẫn chạy. Cần test **đúng ingress framework/connector code path**. Không khẳng định mọi browser disconnect luôn dừng request upstream.

### 7.6. Timeout trên Flux stream cần khác Mono JSON

Một HTTP stream:

~~~java
Flux<InventoryEvent> events = webClient.get()
        .uri("/v1/inventory/events")
        .retrieve()
        .bodyToFlux(InventoryEvent.class)
        .timeout(Duration.ofSeconds(2));
~~~

Trong Flux, timeout operator thường giám sát **khoảng thời gian tới tín hiệu tiếp theo**, nên stream đều đặn có thể tồn tại rất lâu. Nếu business operation phải kết thúc trong 30 giây bất kể số events, cần **absolute total deadline** hoặc giới hạn số records/duration. **InventoryEvent** là DTO ví dụ.

### 7.7. Không retry sau cancellation

Một chain có **retryWhen** phải được kiểm soát:

~~~java
return upstreamCall()
        .retryWhen(retryPolicy)
        .timeout(overallRemaining);
~~~

Đây là schematic code: **upstreamCall**, **retryPolicy**, **overallRemaining** được định nghĩa ở application. Với timeout nằm ngoài retryWhen, overall operator có thể hủy toàn bộ retry chain khi hết budget. Với timeout nằm trong retryWhen, **mỗi attempt** có timeout riêng và retries có thể làm tổng vượt deadline. Cần test scheduling/cancellation và số network attempts thực, không suy từ thứ tự operators mà bỏ qua behavior cụ thể của retries.

## 8. Vì sao đã cancel mà network/server vẫn đang làm?

### 8.1. Một ví dụ có nhiều tầng không hợp tác

~~~mermaid
sequenceDiagram
    participant UI as Caller
    participant GW as Gateway
    participant APP as App
    participant HC as HTTP Client
    participant API as Provider
    participant DB as Provider DB
    UI->>GW: POST createCharge
    GW->>APP: Request
    APP->>HC: send POST
    HC->>API: HTTP POST
    API->>DB: Commit charge
    Note over GW: Gateway deadline elapsed
    GW-->>UI: 504 timeout
    Note over APP: Application may still wait
    API-->>HC: Response after caller left
    HC-->>APP: 201 Created (possibly discarded)
    Note over DB: Charge already committed
~~~

Nếu gateway timeout nhưng App không nhận cancellation, HTTP client vẫn xử lý và server vẫn commit. Nếu App nhận cancel, **DB đã commit trước** vẫn là kết quả không thể thu hồi bằng TCP close. Bởi vậy cần trace cùng logical operation, idempotency key và provider transaction reference.

### 8.2. Năm nguyên nhân thường gặp

| Nguyên nhân | Biểu hiện | Cách xác minh |
| --- | --- | --- |
| **Timeout chỉ ở ingress gateway** | Gateway 504 trước khi app log HTTP completion. | Ghép trace của gateway-app-upstream. |
| **Detached task / subscribe()** | HTTP attempts vẫn tăng sau caller cancel. | Tìm tasks không có parent lifecycle/cancel handle. |
| **Body stream chưa bị đóng** | Pool leases active, TCP read tiếp tục. | HTTP client/connection pool metrics, stream lifecycle. |
| **Cancellation không hỗ trợ/cooperative** | Future canceled nhưng blocking method/DB vẫn chạy. | Thread dump/JFR/provider status. |
| **Server đã commit side effect** | Payment/order tồn tại dù client timeout. | Reconciliation API và idempotency record. |

### 8.3. Tại sao server có thể không nhận biết disconnect ngay?

Server có thể đang:

1. Xử lý dữ liệu CPU trong memory.
2. Chờ một DB transaction hoặc broker acknowledgment.
3. Ghi side effect rồi mới serialize response.
4. Đưa command vào internal queue không còn gắn với HTTP socket.
5. Không có I/O nào tới client cho tới khi cố viết response.

Socket đã đóng phía client không bắt buộc làm server nhận một interrupt đúng lúc đang trong CPU/DB work. Server có thể chỉ phát hiện broken pipe khi ghi response; tại thời điểm đó action đã hoàn tất.

### 8.4. Cơ chế cooperative cancellation của provider

Nếu provider cung cấp **cancel job API** hoặc idempotent operation state machine, client có thể gửi cancellation request riêng. Nhưng:

- Lệnh cancel và operation có thể chạy đua; cancel có thể đến sau commit.
- Một cancel response 202 có thể chỉ là **yêu cầu hủy đã nhận**, không phải state ROLLED_BACK.
- Cần query terminal status: CANCELED, SUCCEEDED, FAILED, UNKNOWN.
- Không thể giả định side effect rollback trừ khi provider contract cam kết.

Đối với financial operations hoặc shipping, **compensation** (refund, void, cancel shipment) có thể là operation nghiệp vụ riêng, không phải rollback transport.

### 8.5. Định nghĩa trạng thái nghiệp vụ không chắc chắn

Một model hữu ích cho side-effecting POST:

~~~text
NEW
  -> SENT
  -> CONFIRMED_SUCCESS
  -> CONFIRMED_FAILURE
  -> UNKNOWN / PENDING_RECONCILIATION
  -> RECONCILED_SUCCESS or RECONCILED_FAILURE
~~~

Không chuyển **TIMEOUT → CONFIRMED_FAILURE** nếu chưa có bằng chứng provider reject/rollback. Người dùng có thể nhận response “đang xác minh” cùng operation ID, hoặc job được enqueue để reconcile, theo contract của ứng dụng.

### 8.6. Mô hình exactly-once thực tế

HTTP transport không bảo đảm exactly-once side effect. Để đạt hiệu ứng nghiệp vụ gần exactly-once, thường cần:

- Stable business operation ID / idempotency key.
- Provider hỗ trợ deduplication theo key và retention rõ.
- Same key khi retry cùng logical operation, không tạo key mới.
- Status query/reconciliation khi response thất lạc.
- Idempotent consumer, deduplication và transaction state ở phía ứng dụng.

Nếu provider không hỗ trợ idempotency và không có status query, timeout sau khi gửi POST là tình huống có rủi ro khó giải quyết; thiết kế cần quyết định rõ manual reconciliation thay vì blind retry.

## 9. Thiết kế deadline propagation và timeout budget

### 9.1. Một nguồn deadline cho logical operation

Giả sử SLA từ khi application nhận lệnh là **5 giây**, client cần giữ một deadline xuyên qua:

~~~text
0 ms       logical operation starts
0–200 ms   queue/bulkhead wait
200–400 ms pool acquire/connect
400–1700ms HTTP attempt 1
1700–1900ms retry backoff (nếu an toàn)
1900–4300ms HTTP attempt 2
4300–5000ms reserve for validation/persistence/result
5000 ms    overall deadline
~~~

Đây là kế hoạch minh họa, không phải mặc định bắt buộc. Mỗi attempt phải kiểm tra **remaining time**, không dùng lại nguyên timeout 5 giây. Với giao dịch có side effect, policy có thể **không được retry** cho dù còn ngân sách.

### 9.2. Helper deadline dùng monotonic time trong process

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;

public final class OperationDeadline {
    private final long startedNanos = System.nanoTime();
    private final long budgetNanos;

    public OperationDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "budget must be positive");
        }
        this.budgetNanos = budget.toNanos();
    }

    public Duration remainingOrThrow()
            throws TimeoutException {
        long elapsed = System.nanoTime() - startedNanos;
        long remaining = budgetNanos - elapsed;
        if (remaining <= 0L) {
            throw new TimeoutException(
                    "Logical operation deadline exceeded");
        }
        return Duration.ofNanos(remaining);
    }
}
~~~

Đoạn này phù hợp ngân sách nhỏ (giây/phút), không dùng Duration cực lớn gây overflow khi chuyển nanoseconds. **System.nanoTime()** dùng để đo elapsed trong cùng JVM, không phải timestamp để truyền qua HTTP header. Nếu task nằm trong hàng chờ trước khi helper được tạo, nó đã **bỏ qua admission wait**; tạo deadline tại điểm logical operation bắt đầu.

### 9.3. Truyền remaining budget xuống HTTP client

~~~java
OperationDeadline deadline =
        new OperationDeadline(Duration.ofSeconds(5));

// Đã chờ admission; khi chuẩn bị gọi HTTP:
Duration remaining = deadline.remainingOrThrow();

HttpRequest request = HttpRequest.newBuilder(uri)
        .timeout(remaining)
        .GET()
        .build();
~~~

Đây là cách đặt request timeout cho một attempt theo ngân sách còn lại, **không tự bảo vệ mọi body stream** trong JDK HttpClient. Cần áp overall control lên toàn asynchronous task/body decoding và response completion, như phần 4. Với Spring blocking client, kiểm tra read timeout của underlying request factory không thể linh hoạt thay đổi per-request ở mọi implementation; có thể cần operation-level executor deadline và transport timeout an toàn.

### 9.4. Không cộng các stage timeouts vượt overall deadline

~~~text
connectTimeout = min(configuredConnectTimeout, remaining)
poolAcquireTimeout = min(configuredAcquireTimeout, remaining)
responseIdleTimeout = configuredIdleTimeout
bodyCompletionDeadline = remaining after headers
retryBackoff = min(policyDelay, remaining budget)
~~~

Response idle timeout có thể giữ giá trị riêng (ví dụ 2s giữa reads), trong khi **absolute overall deadline vẫn bắt buộc**. Nếu remaining nhỏ hơn delay, không đợi để retry ngay; báo timeout/defer job theo policy.

### 9.5. Downstream service không nên nhận một timeout mới đầy đủ

Ví dụ Service A có SLA 5s, gọi Service B sau khi đã tốn 4s. Nếu B nhận header “timeout=5s”, toàn chain có thể kéo dài thêm 5s và vi phạm deadline của caller. Cần truyền remaining budget (sau network overhead), hoặc thông tin deadline với clock skew policy. Không tin một header từ caller bên ngoài để kéo dài tài nguyên vô hạn; luôn clamp với server-side maximum.

### 9.6. Retry policy phải gắn với budget và idempotency

| Trường hợp | Retry quyết định khởi điểm |
| --- | --- |
| GET idempotent, connect fail trước headers, còn 2s | Có thể retry một lần với bounded jitter. |
| GET nhận HTTP 503 + Retry-After 10s, còn 2s | Không chờ 10s trong synchronous SLA; trả failure/defer. |
| POST payment timeout sau khi gửi body | Reconcile trước; chỉ retry cùng idempotency key nếu provider hỗ trợ. |
| POST body chưa gửi được byte nào vì fail trước connect | Vẫn kiểm tra policy; có thể retry an toàn hơn nhưng cần biết request stage. |
| PATCH version conflict HTTP 412 | Không retry cùng payload/ETag mù quáng. |
| Caller đã cancel | Không retry trên canceled operation. |
| Unknown exception/cause | Không mặc định retry không giới hạn. |

### 9.7. Bao nhiêu timeout là đủ?

Một cấu hình ví dụ cho operation GET với SLA 5s:

~~~text
admission wait        max 200 ms
pool acquire          max 300 ms
TCP connect           max 1 s
TLS handshake         max 1 s (if new TLS connection)
response read idle    max 1.5 s between network reads
overall deadline      5 s from logical arrival
max attempts          2 only for replay-safe GET
retry total budget    bounded by same 5 s deadline
~~~

Các limits này không nhất thiết cộng lại thành 5s vì có overlap và reused connections. Chọn bằng **latency budget/SLO** của từng dependency; không copy nguyên ví dụ sang production. Với chậm body nhưng bytes đều đặn, chỉ **overall** mới giới hạn tổng.

## 10. Resource lifecycle sau timeout và cancellation

### 10.1. Đóng body là một phần của timeout hygiene

Khi code đã nhận headers, có thể đã có socket/connection pool lease và body stream. Trên error:

~~~java
HttpResponse<InputStream> response =
        http.send(request, HttpResponse.BodyHandlers.ofInputStream());
try (InputStream body = response.body()) {
    if (response.statusCode() != 200) {
        // Lấy status + bounded error body nếu cần.
        throw new UpstreamHttpFailure(response.statusCode());
    }
    return parseBoundedBody(body);
}
~~~

**UpstreamHttpFailure** và **parseBoundedBody** là code ứng dụng cần định nghĩa. Bất kể parser ném lỗi hay response status 503, try-with-resources đóng body. Không cần đọc body vô hạn chỉ để reuse connection; đối với error body lớn, giới hạn bytes rồi close và chấp nhận transport có thể không reuse connection.

### 10.2. Release WebClient body nếu bỏ qua

~~~java
return webClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchangeToMono(response -> {
            int status = response.statusCode().value();
            if (status == 204) {
                return response.releaseBody()
                        .thenReturn(new EmptyResult());
            }
            if (status != 200) {
                return response.releaseBody().then(
                        Mono.error(new UpstreamHttpFailure(status)));
            }
            return response.bodyToMono(InventoryDto.class);
        });
~~~

**EmptyResult** là DTO minh họa; trong business API thực, 204 chỉ là success nếu endpoint contract cho phép. Khi tự dùng low-level **DataBuffer**, phải tuân theo ownership/ref-count/release của Reactor Netty/Spring, không bỏ buffers sau cancel/error. **exchangeToMono** hỗ trợ lifecycle xử lý response nhưng custom streaming subscriptions vẫn cần thiết kế đúng cancellation/cleanup.

### 10.3. Pool exhaustion sau client timeouts

Một triệu lỗi timeout có thể tạo nhiều tasks/futures chờ, nhưng symptom production thường thực tế hơn:

~~~text
active connections = maxConnections
pendingAcquire queue = maxPending
pending acquire latency p99 tăng
GET mới bị acquire timeout dù provider gần như idle
~~~

Một nguyên nhân là body streams không được consume/release; nguyên nhân khác là provider chậm, slow trickle chiếm slots, hoặc pool quá nhỏ so với in-flight concurrency. Không kết luận tất cả là “Netty bug”; dùng metrics và thread dumps/traces để xác định lease ownership.

### 10.4. Khi cancellation đến sau HTTP response headers

Nếu body đang stream, connector có thể hủy subscription và đóng/reset stream; những bytes đã đến có thể đang nằm trong buffers. Đừng giả định:

- Không còn bytes mới sau cancellation request ngay lập tức.
- Tất cả pooled connections luôn reusable.
- Provider sẽ không ghi thêm side effects.
- Response body sẽ tự free nếu application tự retain DataBuffer.

Test **cancellation during body**, sau đó gọi thêm requests và đo pool queue/active leases để phát hiện leak.

### 10.5. Shutdown service với requests đang chạy

Graceful shutdown cần:

1. Ngừng nhận **new work**.
2. Cho phép in-flight read-only requests hoàn tất trong budget hữu hạn.
3. Gửi cancellation cho tasks còn lại theo policy.
4. Với side-effecting operations đang UNKNOWN, ghi durable reconciliation records.
5. Dispose HTTP clients/ConnectionProvider và đóng executors.
6. Không ghi “all payments aborted” chỉ vì JVM đã tắt.

Trong Java 21, ExecutorService có AutoCloseable support; đóng executor có thể chờ các tasks hoàn thành theo semantics. Khi cần hard shutdown, thiết kế deadline/interrupt policy rõ để không bị giữ lâu do blocking I/O không hợp tác.

### 10.6. Bulkhead và queue phải hữu hạn

Virtual threads nhẹ và reactive async không ngăn một triệu request đồng thời làm:

~~~text
1,000,000 logical operations
  -> 1,000,000 context/timeout objects
  -> bounded 50 HTTP connection slots
  -> 999,950 operations waiting/queued
~~~

Không nhận tất cả requests chỉ vì có virtual threads hay publishers. Đặt **admission limit**, bounded waiting queue và reject sớm khi quá tải. Một pending acquire timeout chỉ chặn thời gian chờ tại pool, không thay thế overall deadline hoặc upstream quota.

## 11. Quan sát sự cố: logical operation khác HTTP attempt

### 11.1. Instrument cả user-visible deadline và network attempt

~~~text
logical_operation_id = order-1287
incoming_request_id = ingress-abc
outbound_attempt_id = attempt-1
upstream_request_id = partner-req-foo
idempotency_key = operation-1287
retry_attempt = 1
~~~

Một logical operation có thể sinh nhiều network attempts (retry, redirects, token refresh), mỗi attempt có pool lease và timeout riêng. Nếu metric chỉ đếm HTTP attempts, có thể thấy request rate tăng nhưng số business operations hoàn thành không tăng. **Correlation IDs** và **idempotency keys** là hai mục đích khác nhau: trace một request không tự cung cấp deduplication semantics.

### 11.2. Cách đặt outcome không mơ hồ

| Outcome | HTTP status | Timeout stage | Cancellation source | Side effect certainty |
| --- | --- | --- | --- | --- |
| HTTP 504 từ gateway | 504 | Gateway/upstream của gateway | none local | UNKNOWN với POST đã gửi |
| Client connect timeout | null | CONNECT | local timeout | thường request chưa truyền; xác minh stage |
| Pool acquisition timeout | null | POOL_ACQUIRE | local timeout | upstream chưa gọi qua attempt đó |
| Response idle timeout | có thể null hoặc headers status đã biết | WAIT_HEADERS/BODY_READ | transport timeout | UNKNOWN sau POST |
| Mono.timeout | có thể null hoặc status đã biết | OVERALL_PUBLISHER | timeout operator | UNKNOWN sau POST |
| User disconnect | tùy stage | none/unknown | CALLER_DISCONNECTED | UNKNOWN nếu request đã gửi |
| Future.cancel(true) | tùy stage | none/unknown | APPLICATION_CANCEL | Không biết chỉ từ boolean cancel |

Nếu đã nhận HTTP status 200 nhưng body bị reset sau đó, vẫn lưu **actualHttpStatus=200** và **bodyCompleted=false**. Nếu không có status, không giả 500/504. Với HTTP 408/504, giữ status gốc là dữ kiện protocol.

### 11.3. Metrics cơ bản

| Metric hoặc dimension gợi ý | Ý nghĩa |
| --- | --- |
| **outbound.logical.duration** | End-to-end latency từ logical arrival. |
| **outbound.attempt.duration** | Duration từng HTTP attempt. |
| **outbound.pool.acquire.duration** | Thời gian chờ connection/stream. |
| **outbound.response.headers.duration** | TTFB/headers latency nếu connector đo được. |
| **outbound.body.read.duration** | Full body consumption latency. |
| **outbound.timeout.count{stage}** | Timeout theo CONNECT, POOL, RESPONSE_IDLE, BODY, OVERALL. |
| **outbound.cancel.requested.count{source}** | Số lần caller/application yêu cầu cancel. |
| **outbound.cancel.transport_confirmed.count** | Chỉ nếu có telemetry transport đủ chắc. |
| **outbound.inflight / pool.pending / pool.active** | Có requests và leases bị tích tụ không? |
| **outbound.retry.attempts / rate_limited.count** | Retry storm/quota pressure. |
| **business.operation.unknown.count** | Side effects chờ reconciliation. |

Đây là **tên metrics minh họa**, không phải chỉ số mặc định do mọi JDK/Netty/Spring version xuất ra. Chọn labels có cardinality thấp: upstream, operation template, stage, status family, cancellation source. Không đưa raw URL, token, business ID hoặc correlation ID ngẫu nhiên thành metric labels.

### 11.4. Structured log an toàn

~~~json
{
  "event": "outbound_operation_timed_out",
  "upstream": "payment-provider",
  "operation": "createCharge",
  "logicalOperation": "synthetic-op-17",
  "attempt": 1,
  "httpStatus": null,
  "timeoutStage": "RESPONSE_BODY",
  "elapsedMs": 3000,
  "cancelRequested": true,
  "cancelSource": "OVERALL_DEADLINE",
  "sideEffectState": "UNKNOWN",
  "traceId": "synthetic-trace-17"
}
~~~

Không ghi JSON body chứa payment data, Authorization, Cookie, access token, signed URL, raw query chứa PII hoặc exception message chứa payload. Log source/request IDs cần sanitize chống CR/LF injection và có retention/access control. Bảng log không nên được dùng làm cơ chế lưu trạng thái reconciliation duy nhất.

### 11.5. Trace spans nên phản ánh các giai đoạn

~~~mermaid
flowchart TD
    A["logical createCharge span"] --> B["admission wait"]
    A --> C["outbound attempt 1"]
    C --> D["pool acquire"]
    C --> E["connect / TLS"]
    C --> F["request write"]
    C --> G["response headers"]
    C --> H["body read"]
    A --> I["reconcile if UNKNOWN"]
~~~

Không phải mọi instrumentation tự tạo đủ spans con; có thể dùng Micrometer/OTel instrumentation và custom events. Cần phân biệt **client span ended due to timeout** và **provider span still running**; parent span kết thúc không chứng minh child ở hệ thống khác bị hủy.

### 11.6. Đọc p99 cùng active requests

Nếu response headers p95 thấp nhưng full-body p99 cao, nghi **slow body / streaming**. Nếu pool acquire wait p99 cao, nghi **pool saturation/leak**. Nếu logical duration cao nhưng HTTP attempt duration thấp, nghi **admission queue, retry backoff hoặc CPU decode**. Nếu active in-flight vẫn tăng sau caller disconnect, nghi **missing cancellation propagation**.

## 12. Incident runbook: chẩn đoán timeout theo triệu chứng

### 12.1. Điều tra đầu tiên: có HTTP status hay chưa?

~~~mermaid
flowchart TD
    A["Alert: outbound timeout / slow request"] --> B{"Client nhận HTTP status?"}
    B -->|Có| C{"Status 408 / 504 / 429 / 5xx?"}
    C -->|Có| D["HTTP_ERROR; preserve status, headers, provider trace"]
    C -->|Không| E["Check body incomplete / decoder / local deadline"]
    B -->|Không| F["No HTTP response; classify stage"]
    F --> G{"Pool acquire / connect / TLS?"}
    G -->|Có| H["Check pool, DNS, network, TLS"]
    G -->|Không| I["Check request write, wait headers, read idle, overall"]
    D --> J["Correlate with upstream / gateway"]
    E --> J
    H --> J
    I --> J
    J --> K{"Side-effecting request sent?"}
    K -->|Có| L["Stop blind retry; reconcile / idempotency"]
    K -->|Không| M["Apply bounded retry or safe failure"]
~~~

Thứ tự này giúp tránh sai lầm phổ biến: thấy chữ “timeout” rồi mặc định chỉnh **read timeout** hoặc tăng connection pool. Cần biết request bị chặn ở giai đoạn nào, HTTP status đã xuất hiện chưa, có body stream đang mở không và caller đã hủy chưa.

### 12.2. Triệu chứng: mọi requests đều timeout sau cùng một khoảng

Kiểm tra:

1. API gateway/inbound deadline có đúng cùng giá trị không?
2. Outbound client có timeout chung 2s/3s không?
3. Có Mono.timeout ở ngoài toàn chain hay ở từng HTTP attempt?
4. Có forward deadline/remaining budget từ ingress không?
5. HTTP status có null hay 504 thật?
6. Server logs có hoàn tất sau client timeout không?

Nếu mọi client đều thấy timeout đúng giây 3.000 nhưng upstream hoàn tất 3.200 ms, có thể application deadline quá ngắn hoặc upstream vừa chậm. **Không tăng timeout mù quáng**: xem SLA, queue/latency distributions và downstream capacity. Nếu request có side effect, dừng retry tự động trước khi kiểm tra duplication.

### 12.3. Triệu chứng: response headers nhanh nhưng request treo lâu

Dấu hiệu:

~~~text
headers received at 100 ms
first body byte at 120 ms
last body byte after 30 s
HTTP status 200
~~~

Hướng điều tra:

- Server có stream/chunked/gzip body liên tục không?
- Đã có **full-body deadline** chưa?
- Read idle timeout có bị reset bởi small chunks không?
- Body buffering/JSON decoder có đang chờ full document không?
- Có backpressure/downstream consumer chậm khiến read không tiến triển không?
- Body quá lớn hoặc CPU decompression/validation chậm không?

Nếu upstream có stream hợp lệ dài vô hạn (SSE), không áp cứng thời gian hoàn thành như JSON document; thay bằng **stream-specific lifetime/idle policy**, heartbeat, record count và bounded subscription ownership.

### 12.4. Triệu chứng: CPU thấp nhưng pool pending acquire cao

Khả năng:

- MaxConnections thấp hơn in-flight concurrency.
- Một số responses không được consume/release/close.
- Read-idle timeout cao, slow trickle chiếm slots.
- Nhiều client instances dùng cùng upstream quota làm server phản hồi chậm.
- HTTP/2 stream limit bị chạm dù TCP connection count ít.

Hành động:

1. Đo active/idle connections, pending leases và p99 acquire wait.
2. Đo open response bodies và number of cancellations.
3. Đối chiếu request attempts/s với provider successful throughput.
4. Kiểm tra leak qua test lỗi liên tiếp rồi request recovery.
5. Thử tuning pool **có giới hạn và có bảo vệ upstream**, không mở vô hạn.

### 12.5. Triệu chứng: request vẫn xử lý sau khi caller rời đi

Kiểm tra vòng đời:

~~~text
ingress disconnect
  -> app handler cancellation
  -> task/subscription cancellation
  -> HTTP exchange cancel requested
  -> transport close/reset
  -> provider stop/commit status
~~~

Tại mỗi mũi tên, hỏi có instrumentation và test chứng minh không. Tìm **subscribe() không được quản lý**, CompletableFuture không giữ reference, async executor tasks không có interrupt/cancel, callback tiếp tục retry, HTTP body stream chưa đóng, blocking driver không hợp tác. **Không rollback cơ sở dữ liệu** chỉ vì closed socket.

### 12.6. Triệu chứng: duplicate payments/orders sau một đợt timeout

Ưu tiên an toàn nghiệp vụ:

1. **Dừng blind retries** cho side-effecting POST/PATCH có outcome UNKNOWN.
2. Correlate logical operation IDs/idempotency keys tới provider transaction IDs.
3. Truy vấn trạng thái provider; xác định pending, committed, rejected.
4. Nếu cần compensation, thực hiện business workflow được cho phép (void/refund/cancel), không gửi raw duplicate POST.
5. Làm sạch các reconciliation records chưa kết thúc.
6. Chỉnh idempotency/retry policy và bổ sung fault tests mất response sau commit.

Thay đổi response timeout từ 3s lên 10s có thể giảm số timeouts nhìn thấy nhưng **không chữa race/duplication** khi mạng vẫn có thể mất response bất kỳ lúc nào.

### 12.7. Triệu chứng: sau khi đã timeout, HTTP attempts vẫn tăng

Khả năng:

- RetryWhen nằm **ngoài** overall deadline và tiếp tục subscribe attempts.
- Timer chỉ làm wrapper CompletableFuture exceptionally complete nhưng underlying operation còn chạy.
- Detached task/subscription.
- Scheduler đã enqueue retry, không kiểm tra cancellation/deadline trước khi thực hiện.
- Caller timeout ở proxy không được propagate vào service.

Kiểm tra attempt IDs và timestamps. Một useful invariant:

~~~text
After logical operation CANCELLED/EXPIRED:
  no new application-level attempts for that logical operation;
  in-flight cancellation must be requested;
  resources must converge back to baseline;
  side-effect state may remain UNKNOWN pending reconciliation.
~~~

Không đánh dấu side-effect state CONFIRMED_FAILED chỉ vì attempts đã ngừng.

### 12.8. Quy trình incident 15 phút đầu

| Thứ tự | Hành động | Output mong đợi |
| --- | --- | --- |
| 1 | Xác định upstream/operation/tenant phạm vi sự cố. | Blast radius và error budget. |
| 2 | Tách HTTP status 408/504 khỏi local timeout. | Correct failure category. |
| 3 | Xem phân phối pool/connect/headers/body/overall timings. | Stage bottleneck. |
| 4 | Kiểm tra retries, offered attempts, 429/503. | Retry amplification có/không. |
| 5 | Xem in-flight/pending pools/threads/event loops. | Resource exhaustion có/không. |
| 6 | Với POST/PATCH, kiểm tra idempotency/reconciliation. | Ngăn duplicate side effects. |
| 7 | Dùng trace từ client tới provider. | Xác nhận server có tiếp tục xử lý không. |
| 8 | Chọn biện pháp tạm: rate limit/load shed/disable retry/rollback. | Hạn chế thiệt hại. |

Đây là **runbook kỹ thuật**, không thay quy trình incident management, security response hoặc yêu cầu phê duyệt nghiệp vụ. Khi thay retry/timeout trong production, phải theo change control và monitor p99/error budgets.

## 13. Ma trận tình huống kiểm thử mạng bất thường

Ma trận này là danh sách **expected outcomes**, không phải khẳng định exception subclass giống nhau trên mọi JDK/Spring/Netty phiên bản.

| # | Tình huống | Quan sát chính | Cách phân loại/điều cần assert |
| --- | --- | --- | --- |
| 1 | Request bị reject trước bulkhead permit. | Chưa gửi HTTP. | ADMISSION_REJECTED, no upstream attempt. |
| 2 | Pool hết connection, pendingAcquireTimeout. | Không lấy được lease. | POOL_ACQUIRE_TIMEOUT, không gán network read. |
| 3 | DNS hostname không phân giải. | Chưa connect. | DNS_FAILURE, status null. |
| 4 | TCP connection tới IP không phản hồi. | Connect budget hết. | CONNECT_TIMEOUT, status null. |
| 5 | TLS handshake bị treo/hết hạn. | TCP có thể đã kết nối. | TLS_HANDSHAKE_TIMEOUT, không giả HTTP 504. |
| 6 | Server đọc request body quá chậm. | Request upload stall. | WRITE_TIMEOUT/cancellation, side effect stage tùy evidence. |
| 7 | Server không trả headers. | Chờ status line. | RESPONSE_HEADERS_TIMEOUT. |
| 8 | Headers 200 nhanh, body delay 10s. | Status có, body chưa hoàn tất. | FULL_BODY_DEADLINE/READ_IDLE tùy cấu hình. |
| 9 | Headers 200, chunks đều dưới idle threshold. | Body chưa xong, idle không nổ. | OVERALL_DEADLINE giới hạn tổng. |
| 10 | Headers 200, body ngừng hoàn toàn 3s. | Idle gap vượt threshold. | RESPONSE_READ_IDLE_TIMEOUT. |
| 11 | Headers 200, body JSON bị cắt nhưng HTTP framing hoàn chỉnh. | Parser fail. | DECODE_ERROR, status=200. |
| 12 | Content-Length lớn hơn bytes thực, socket đóng. | Transport incomplete. | BODY_READ_FAILURE, status=200 nếu đã biết. |
| 13 | HTTP 503 + body rỗng. | Có actual status 503. | HTTP_ERROR(503), không client timeout. |
| 14 | HTTP 504 từ proxy. | Có actual status 504. | HTTP_ERROR(504), không gán local TimeoutException. |
| 15 | HTTP 408 từ server. | Có actual status 408. | HTTP_ERROR(408), không DNS timeout. |
| 16 | HTTP 429 + Retry-After 5. | Quota signal. | RATE_LIMITED, bounded retries. |
| 17 | Client timeout 2s, server response 200 sau 3s. | Caller ngừng trước response. | Local deadline, server may finish. |
| 18 | Client cancel Future trước request send. | No headers/body sent. | CANCELLED, no business side effect nếu xác nhận chưa gửi. |
| 19 | Client cancel Future sau POST body sent. | Provider đã nhận command. | CANCELLED locally; business status UNKNOWN. |
| 20 | WebClient Mono.timeout sau 2s. | Downstream TimeoutException. | Upstream cancellation requested; server may continue. |
| 21 | WebClient doFinally trước timeout. | SignalType.CANCEL có thể quan sát. | Chỉ chứng minh reactive subscription cancel. |
| 22 | WebClient doFinally sau timeout. | SignalType.ON_ERROR. | Không kết luận transport did not cancel. |
| 23 | WebClient subscribe() tách rời parent. | POST tiếp tục sau caller cancel. | Detached operation, lifecycle bug. |
| 24 | Gateway timeout nhưng app blocking worker vẫn đợi. | HTTP request tiếp tục. | Missing cancellation propagation. |
| 25 | Slow JSON decode sau full body read. | Network đã xong, CPU còn chạy. | CPU/DECODE_DELAY, not read timeout. |
| 26 | Body read phát lỗi, stream chưa close. | Pool pending queue tăng. | Resource leak test. |
| 27 | Error 503 được parse nhưng body chưa release. | Pool starvation. | Cleanup failure. |
| 28 | HTTP/2 stream reset riêng. | TCP connection còn dùng được. | Distinguish stream cancel vs socket close. |
| 29 | Retry GET khi còn budget. | 2 attempts, one success. | Bounded attempt count/elapsed. |
| 30 | Retry POST sau timeout với new idempotency key. | Có thể duplicate charge. | Test phải từ chối behavior này. |
| 31 | POST timed out nhưng server đã commit. | Provider state success. | UNKNOWN -> RECONCILED_SUCCESS. |
| 32 | POST timed out và server rollback verified. | Provider state failed. | UNKNOWN -> RECONCILED_FAILURE. |
| 33 | Caller cancels while waiting for pool. | No HTTP sent. | Pending queue removed, no leakage. |
| 34 | Caller cancels after headers, before body end. | Partially read body. | In-flight closes/releases and no success DTO. |
| 35 | Service graceful shutdown with active POST. | Task may be interrupted. | Durable reconciliation record; no blind replay. |
| 36 | Retry-After 60s, deadline còn 2s. | Cannot wait safely. | No retry in current synchronous operation. |
| 37 | Pool acquisition time 1s but response 20ms. | Slow total. | Pool bottleneck, not provider latency. |
| 38 | Servlet user disconnect triggers no handler cancel. | Worker still active. | Framework lifecycle test, not assumption. |
| 39 | Reactive pipeline maps cancel to empty result. | False success possible. | No silent success on cancellation. |
| 40 | Provider idempotent POST returns old result on retry same key. | No duplicate mutation. | Contract-specific verified behavior. |

### 13.1. Cách chia test suites

- **Timeout taxonomy:** pool/connect/TLS/headers/body/overall và HTTP 408/504.
- **Publisher/future cancellation:** before send, after headers, during body, after commit.
- **Body read semantics:** delayed body, slow trickle, incomplete framing, malformed JSON.
- **Resource lifecycle:** stream close, pool lease release, HTTP/2 stream reset.
- **Business safety:** idempotency key, UNKNOWN state, reconciliation và compensation.
- **Operational behavior:** retry counts, logs/traces, alerts, ingress disconnect.

Đừng nhét mọi kịch bản vào một test 90 giây rồi chỉ assert “timeout happened”. Các tests ngắn, deterministic, một oracle rõ ràng sẽ giúp chẩn đoán tốt hơn.

## 14. JUnit: chứng minh server đã có side effect sau khi client cancel

Đây là **bài test trọng tâm** của chủ đề. Thay vì chỉ assert Future.isCancelled, nó dùng **HTTP server thực chạy trên loopback**, một side-effect counter, và hai **CountDownLatch** để giữ response cho tới khi test yêu cầu cancel. Vì server đã tăng counter **trước** khi gửi response, test có thể xác nhận sự thật quan trọng: **future đã canceled nhưng hành động phía server vẫn đã xảy ra**.

### 14.1. JDK HttpServer test không phụ thuộc sleep

~~~java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class CancellationAfterCommitTest {
    @Test
    void canceledClientFutureDoesNotUndoServerSideEffect()
            throws Exception {
        AtomicInteger committed = new AtomicInteger();
        CountDownLatch serverCommitted = new CountDownLatch(1);
        CountDownLatch releaseResponse = new CountDownLatch(1);

        ExecutorService serverWorkers =
                Executors.newCachedThreadPool();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);
        server.setExecutor(serverWorkers);

        server.createContext("/payments", exchange -> {
            try {
                // Server thực sự nhận request body.
                exchange.getRequestBody().readAllBytes();

                // Đây là side effect giả để kiểm chứng.
                committed.incrementAndGet();
                serverCommitted.countDown();

                // Tạm chưa gửi HTTP response.
                if (!releaseResponse.await(
                        5, TimeUnit.SECONDS)) {
                    return;
                }

                byte[] payload = "{\"payment\":\"created\"}"
                        .getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().set(
                        "Content-Type", "application/json");
                exchange.sendResponseHeaders(201, payload.length);
                exchange.getResponseBody().write(payload);
            } catch (IOException | InterruptedException ex) {
                // Client cancel có thể khiến write gặp IOException.
                // Điều đó KHÔNG đảo ngược committed.incrementAndGet().
                if (ex instanceof InterruptedException) {
                    Thread.currentThread().interrupt();
                }
            } finally {
                exchange.close();
            }
        });

        server.start();
        try {
            URI uri = URI.create(
                    "http://127.0.0.1:"
                            + server.getAddress().getPort()
                            + "/payments");
            HttpClient client = HttpClient.newBuilder()
                    .connectTimeout(Duration.ofSeconds(1))
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(
                            "{\"operationId\":\"synthetic-17\"}"))
                    .build();

            CompletableFuture<HttpResponse<String>> future =
                    client.sendAsync(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            assertTrue(serverCommitted.await(
                    3, TimeUnit.SECONDS),
                    "Provider must receive and commit first");
            assertEquals(1, committed.get());

            // Hủy future trước khi server gửi response.
            assertTrue(future.cancel(true));
            assertTrue(future.isCancelled());

            // Không kết luận request chưa được xử lý:
            assertEquals(1, committed.get());
        } finally {
            releaseResponse.countDown();
            server.stop(0);
            serverWorkers.shutdownNow();
        }
    }
}
~~~

**Giải thích:**

- Một HTTP request POST thực được truyền tới loopback HttpServer.
- Handler đọc body, tăng **committed** và phát tín hiệu **serverCommitted**.
- Test chỉ cancel sau khi đã xác nhận side effect xảy ra, trước khi server trả response.
- Future có thể đạt trạng thái canceled, nhưng committed vẫn là **1**.
- Khi server cố gửi response sau cancellation, nó có thể gặp IOException hoặc viết thành công tùy timing/transport; test **không assert socket close phải xảy ra tức thì**.

Thử nghiệm này chứng minh **cancellation không rollback side effect đã xảy ra**. Nó không chứng minh mọi provider đều tiếp tục sau cancel, không mô phỏng DB transaction rollback thật, và không kiểm tra network cancellation implementation của từng JDK/connector. Nó là safety regression test để ngăn giả định sai.

### 14.2. Vì sao không test bằng Thread.sleep tùy tiện?

Nếu chỉ dùng:

~~~text
server sleeps 500 ms
client waits 300 ms
client cancels
assert server processed
~~~

thì test có thể bị race: server chưa hề nhận request trước khi cancel, hoặc quá tải CI làm các timings đổi thứ tự. **CountDownLatch** ép trình tự logic rõ hơn:

~~~text
Server committed -> signal
Test observed signal -> cancel future
Test asserts committed
~~~

Delay có giới hạn vẫn hữu ích cho response timeout tests; nhưng **latch** thích hợp hơn khi cần chứng minh thứ tự side effect và cancel.

### 14.3. Nâng cấp test thành idempotency regression

Mở rộng server giả lưu một map:

~~~text
idempotencyKey -> paymentResult
~~~

Gửi cùng key qua hai attempts (attempt 1 bị cancel sau commit, attempt 2 gửi lại). Assert:

- Số HTTP requests có thể là **2**.
- Số business mutations **chỉ 1**.
- Cả hai attempts dùng **cùng idempotency key**.
- Attempt 2 trả result của attempt 1 theo provider contract đã mô phỏng.

Nếu retry với key mới, test phải phát hiện **số mutations thành 2** và fail policy. Đây là lý do retry safety không thể đo chỉ bằng HTTP status/timeouts.

### 14.4. Test cần quan sát response ở đúng giai đoạn

Một test chỉ assert **cancel(true) trả true** kiểm tra Future lifecycle. Muốn kiểm tra transport cancel:

1. Gắn transport metrics/tracing để biết exchange bị abort hay stream reset.
2. Kiểm tra connection reuse sau cancel theo protocol/JDK.
3. Kiểm tra provider có thấy client disconnect khi cố ghi response.
4. Không khẳng định provider hủy nghiệp vụ chỉ vì disconnect.

Với HTTP/2, có thể reset stream còn TCP connection tiếp tục phục vụ request khác. Với HTTP/1.1, client có thể đóng connection sau cancel. Hai behaviors đều không thay đổi kết luận về **already-committed side effects**.

## 15. JUnit + MockWebServer + Reactor Test: timeout và cancellation

### 15.1. Gửi response headers chậm qua HTTP thực

MockWebServer có thể trì hoãn việc gửi response headers, mô phỏng upstream giữ request nhưng chưa trả status. Code ví dụ:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.SignalType;
import reactor.test.StepVerifier;

class ReactiveCancellationTest {
    @Test
    void timeoutRequestsCancelOfOriginalSubscription()
            throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "text/plain")
                    .setHeadersDelay(2, TimeUnit.SECONDS)
                    .setBody("late response"));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();
            CountDownLatch canceled = new CountDownLatch(1);

            var source = client.get()
                    .uri("/slow-headers")
                    .retrieve()
                    .bodyToMono(String.class)
                    .doFinally(signal -> {
                        if (signal == SignalType.CANCEL) {
                            canceled.countDown();
                        }
                    });

            StepVerifier.create(
                    source.timeout(Duration.ofMillis(150)))
                    .expectError(TimeoutException.class)
                    .verify(Duration.ofSeconds(4));

            assertTrue(canceled.await(
                    2, TimeUnit.SECONDS),
                    "Underlying reactive subscription was canceled");
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test này dùng HTTP socket thật để kiểm tra **Mono.timeout phát TimeoutException** và **cancellation signal tới original upstream publisher** (vì doFinally được đặt trước timeout). **Nó không chứng minh provider đã hủy DB/CPU work**, và không assert connection close trong một số milliseconds nhất định. Test thời gian thực có scheduling jitter; nếu CI flakey, tăng khoảng cách timeout vs delay hoặc thêm latch ghi nhận request received trước khi bắt đầu timer.

### 15.2. Slow trickle: idle gap timeout không đồng nghĩa overall timeout

Một kiểm thử thuần Reactor, không dựa trên network timing, minh họa signal semantics:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class ReactiveTimeoutSemanticsTest {
    @Test
    void frequentElementsAvoidIdleTimeoutButNotTotalDeadline() {
        StepVerifier.withVirtualTime(() ->
                Flux.interval(Duration.ofMillis(100))
                    .take(100)
                    .timeout(Duration.ofMillis(250))
                    .collectList()
                    .timeout(Duration.ofMillis(450)))
                .thenAwait(Duration.ofMillis(500))
                .expectError(TimeoutException.class)
                .verify();
    }
}
~~~

- Mỗi element đến sau 100 ms; timeout 250 ms **giữa elements** không bị kích hoạt.
- collectList đợi đủ 100 elements (khoảng 10 giây virtual time).
- Mono.timeout 450 ms bao **total collectList completion** và dừng stream.

Đây là test **Reactor operator semantics**, không phải test transport responseTimeout của Netty. Virtual time không làm MockWebServer, DNS, TCP hay SSL handshake trôi nhanh. Muốn test Netty responseTimeout theo khoảng cách network reads, dùng server throttle body trên socket thật và quan sát loại exception/response cancellation phù hợp với connector version.

### 15.3. Test 504 là HTTP status, không phải local TimeoutException

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;

class GatewayTimeoutStatusTest {
    @Test
    void http504IsAReceivedResponse() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(504)
                    .setHeader("Content-Type", "text/plain")
                    .setBody("gateway timeout"));

            HttpRequest request = HttpRequest.newBuilder(
                    server.url("/inventory/SKU-7").uri())
                    .GET()
                    .build();
            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

            assertEquals(504, response.statusCode());
            assertEquals("gateway timeout", response.body());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Test này chứng minh client đã nhận HTTP 504. **Không** assert timeout local xảy ra vì headers/body hoàn chỉnh đã được server trả. Với JSON error body không hợp schema, giữ actual HTTP status=504 trước khi parse vendor details.

### 15.4. Test body chậm hơn response headers

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(100, TimeUnit.MILLISECONDS)
        .setBodyDelay(2, TimeUnit.SECONDS)
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":10}"));
~~~

Đây là fixture bổ sung trong test có server đã khởi tạo. Nếu dùng JDK HttpClient **BodyHandlers.ofInputStream()**, call send có thể trả sau headers rồi body.read vẫn chờ; đo riêng **time to headers vs full body completion** và kiểm tra body-read/overall deadline. Nếu dùng BodyHandlers.ofByteArray(), completion bao phần body theo handler. Với WebClient bodyToMono, Mono chỉ hoàn tất sau decoding cả body.

### 15.5. Test cancellation trong lúc đọc body

Một fixture có thể gửi body nhỏ từng phần:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":10}")
        .throttleBody(1, 200, TimeUnit.MILLISECONDS));
~~~

Khi client timeout/cancel trong lúc body chưa đủ:

- Không tạo InventoryDto thành công từ partial JSON.
- Không phát thêm network retries sau cancellation.
- Body resources phải được release/close.
- Một request bình thường tiếp theo vẫn hoạt động trong deadline.
- Nếu HTTP status 200 đã biết, giữ metadata status=200/bodyIncomplete=true.

**Không assert exact exception text** của premature close. Netty/JDK/mock server version, HTTP/1.1 framing và OS scheduling có thể cho cause classes khác nhau. Test theo application failure category và resource convergence.

### 15.6. Đọc body mỗi 200ms trong hàng chục giây

Nếu Netty responseTimeout=500ms nhưng server gửi một ít bytes mỗi 200ms, response idle timer có thể liên tục được reset. Đây là **test slow trickle** quan trọng: dù inactivity protection hoạt động đúng, **overall deadline** vẫn phải kết thúc request theo SLA. Trong test, chọn body đủ dài để không hoàn tất trước deadline và đo:

~~~text
response headers arrival
first byte arrival
bytes received before cancellation
overall elapsed
timeout classification
pool in-flight cleanup after cancellation
~~~

Một test chỉ chờ hai giây và mong SocketTimeoutException khi body đang tiến triển đều đặn là **đang kiểm tra sai loại timer**.

### 15.7. Không nhầm timeout của server giả với timeout của client

MockWebServer shutdown, test runner timeout hoặc JUnit timeout guard cũng có thể hủy test. Khi test fail, đọc stack/cause stage trước khi nói rằng HTTP client responseTimeout đã kích hoạt. Chọn tất cả clocks/budgets trong test sao cho:

~~~text
client timeout << server deliberate response delay << JUnit safety timeout
~~~

nhưng không dùng wall-clock equality assertions rất sát nhau. Với test cần kiểm chứng thứ tự commit/cancel, ưu tiên latch như phần 14.

## 16. Những incident điển hình và cách xử lý đúng

### 16.1. Gateway timeout nhưng Spring MVC worker vẫn đang gọi REST

~~~text
Ingress gateway timeout = 2 s
Spring MVC RestClient read timeout = 10 s
Upstream response time = 5 s
~~~

Khách hàng nhận 504 ở giây thứ hai, nhưng application thread có thể vẫn chờ RestClient đến giây thứ năm. Nếu mỗi request giữ một platform worker, tải tăng sẽ làm worker pool bão hòa dù traffic nhìn từ gateway đã được trả lỗi. Chuyển sang virtual threads có thể giảm platform worker occupancy nhưng **không** sửa vấn đề cancellation/operation budget; hàng nghìn virtual threads vẫn có thể giữ HTTP connections và bộ nhớ.

**Hướng xử lý:** Chốt overall logical deadline tối đa hai giây hoặc một budget tương ứng với SLA, cấu hình outbound timeout thấp hơn gateway deadline (có khoảng dự trữ để trả response), truyền cancellation xuống HTTP exchange khi có thể, và đặt bounded admission. Với side-effecting POST, phải lưu state UNKNOWN và reconcile.

### 16.2. WebClient báo TimeoutException nhưng Netty pending pool vẫn cao

~~~text
WebClient .timeout(2s) ở application.
Reactor Netty pool maxConnections=20, pending=200.
500 logical requests đến cùng lúc.
~~~

Một số subscriptions có thể hết hai giây **trước khi lấy được HTTP connection**. Đây không phải provider response chậm; upstream có thể chưa hề thấy request đó. Sau timeout, kiểm tra pending queue có giảm theo cancellation không. Nếu không, có thể là connector/lifecycle issue hoặc instrumentation không phản ánh đúng.

**Hướng xử lý:** Giới hạn admission/flatMap concurrency gần capacity, đo pendingAcquireTime, set pool acquisition timeout và overall deadline hợp lý, reject sớm khi queue quá tải. Không tăng responseTimeout để chữa pool acquire queue.

### 16.3. Slow trickle download không nổ read timeout

~~~text
responseTimeout = 1 s idle
server sends 256 bytes every 800 ms
total response size = 2 MiB
~~~

Server vẫn tạo network read đều đặn, nên idle timeout có thể không nổ, nhưng total download có thể kéo dài rất lâu. Nếu ứng dụng dùng BodyHandlers.ofInputStream() và đọc cho tới EOF không có end-to-end watchdog, worker có thể giữ stream/connection lease đến khi user đã rời đi.

**Hướng xử lý:** Absolute deadline trên full body, max response size, streaming consumer backpressure, bounded buffers và cancellation. Nếu stream được thiết kế dài lâu (SSE), dùng policy riêng cho lifetime/idle/heartbeat chứ không áp JSON document deadline chung.

### 16.4. HTTP 504 thật bị log thành Java timeout local

Một proxy trả:

~~~http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json

{"status":504,"title":"Origin did not respond in time"}
~~~

Nếu application bắt mọi exception và log **SOCKET_TIMEOUT**, operator có thể tìm sai nguyên nhân. Với response này, JDK HttpClient và WebClient có **actual HTTP status=504**; proxy đã chủ động phát response. Có thể upstream origin đang chậm, nhưng client không hết deadline trước proxy.

**Hướng xử lý:** Tách **received_http_error** khỏi **local_client_timeout** trong metrics; giữ status 504, gateway identifiers đã sanitize và trace context. Retry theo idempotency và budget, không suy phương thức POST an toàn.

### 16.5. Hủy Future nhưng quên cancel exchange gốc

~~~java
CompletableFuture<HttpResponse<String>> raw =
        http.sendAsync(request,
                HttpResponse.BodyHandlers.ofString());

CompletableFuture<String> transformed =
        raw.thenApply(HttpResponse::body);

// Nếu caller chỉ giữ transformed mà không quản lý raw,
// cancellation behavior của dependent stage cần được kiểm chứng.
transformed.cancel(true);
~~~

Không giả định cancel một dependent CompletableFuture **tự truyền** cancellation xuống future gốc và socket. Một CompletionStage graph có thể cho downstream exceptional completion nhưng underlying raw HTTP request vẫn chạy. Thiết kế **ownership** rõ: giữ reference tới HTTP exchange gốc và propagate cancel khi caller bỏ operation. Kiểm thử bằng server latch/correlation, không suy từ isCancelled của transformed.

### 16.6. Reactive chain tạo task blocking ngoài cancellation scope

~~~java
return httpMono.flatMap(response ->
        Mono.fromCallable(() -> blockingRepository.save(response))
                .subscribeOn(Schedulers.boundedElastic()));
~~~

Đoạn này cô lập blocking repository khỏi event loop, nhưng cancellation của publisher không có nghĩa database transaction đã rollback. Nếu method đang ghi DB sau khi save bắt đầu, kết quả có thể vẫn được commit. Lệnh thực sự có side effect cần operation ID và reconciliation/compensation policy ngay cả khi HTTP call trước đó là reactive.

### 16.7. HTTP/2 stream reset nhưng connection vẫn còn khỏe

Một request HTTP/2 bị cancel và stream riêng bị reset; các streams khác trên cùng TCP connection vẫn hoàn tất bình thường. Operator nhìn **TCP connection count không giảm**, tưởng cancellation không xảy ra. Đây có thể là behavior bình thường của HTTP/2 multiplexing.

**Hướng xử lý:** Quan sát stream lifecycle/reset/error và active streams cùng với connection count. Đừng yêu cầu mọi HTTP/2 cancellation phải đóng toàn bộ TCP connection; điều đó có thể làm mất hiệu năng và gây ảnh hưởng requests khác.

### 16.8. Read timeout sau header 201 nhưng trước body xác nhận

Một API trả HTTP 201 Created và body chứa transaction ID, nhưng connection reset ngay sau headers. Client đã biết status 201, song thiếu provider reference cần cho use case. Nó không thể kết luận toàn bộ operation success theo application contract, cũng không thể giả thất bại không side effect.

**Hướng xử lý:** Giữ **actualHttpStatus=201, bodyCompleted=false**, query bằng idempotency key/merchant reference, và trả trạng thái UNKNOWN nếu chưa xác minh. Không mất status, không tạo POST mới tự động.

### 16.9. Tăng read timeout nhưng lỗi chỉ chuyển thành memory exhaustion

Một upstream chậm body có 20.000 concurrent requests. Tăng read timeout từ 2s lên 30s làm requests ở lại lâu hơn, giữ body buffers, connection leases và virtual threads/subscriptions. Throughput thành công có thể không tăng, nhưng heap/GC và p99 tăng.

**Hướng xử lý:** Đo sustainable capacity, bounded in-flight, response size, overall deadline và upstream rate. Không tăng timeout mà không tính **concurrency × duration × memory per operation**.

### 16.10. Error path không đóng response stream

~~~java
HttpResponse<InputStream> response =
        http.send(request, BodyHandlers.ofInputStream());
if (response.statusCode() >= 400) {
    throw new RuntimeException("upstream failed");
}
~~~

Khi ném exception trước khi close body, stream/connection lease có thể bị giữ, gây pool starvation dưới tải lỗi. Mọi path có response body — cả 200, 404, 503, decode fail và cancel — đều phải xử lý resource lifecycle rõ. Sửa bằng try-with-resources hoặc response.releaseBody/consumer đúng framework.

## 17. Thiết kế hệ thống ngăn “request ma” và retry trùng

### 17.1. Đặt một chủ sở hữu cho mỗi logical operation

Mỗi outbound operation nên có:

~~~text
owner = inbound request / job ID / durable workflow ID
deadline = absolute or remaining budget
cancelHandle = Future / Subscription / task scope
idempotencyKey = stable logical operation ID if side-effecting
attemptCounter = bounded
state = IN_PROGRESS / SUCCEEDED / FAILED / UNKNOWN
cleanup = close stream, release permit, cancel scheduled retries
~~~

Nếu owner biến mất, phải có quyết định rõ: cancel transient GET, hay chuyển durable async job và tiếp tục có kiểm soát. Không âm thầm chuyển request synchronous thành detached fire-and-forget khi caller timeout.

### 17.2. Structured concurrency và lifecycle ownership

Java hiện đại có **structured concurrency APIs đang phát triển qua các JEP/preview theo phiên bản**; không giả định chúng là API final và giống nhau trên mọi JDK 21–26. Dù dùng plain ExecutorService, structured task scope hay Reactor Mono, nguyên tắc vẫn là:

- Parent operation biết các child tasks/subscriptions.
- Parent deadline có thể yêu cầu hủy children.
- Không spawn child “mồ côi” không được theo dõi.
- Parent trả result khi children cần thiết đã hoàn thành hoặc failure được phân loại.
- Cancellation/exception không bỏ quên resource cleanup.

Đối với job có side effect cần tiếp tục sau caller disconnect, ownership phải chuyển sang **durable workflow/queue** có operation ID, không phụ thuộc vòng đời HTTP request ban đầu.

### 17.3. Cancelable request handles không đủ

Giả sử bạn có:

~~~java
interface CancelableCall<T> {
    java.util.concurrent.CompletionStage<T> completion();
    void cancel();
}
~~~

API này giúp application propagate cancellation nhưng **không cho biết server transaction đã rollback hay chưa**. Nên tách:

~~~java
enum TransportLifecycle {
    NOT_STARTED, SENT, RESPONSE_STARTED,
    COMPLETED, CANCEL_REQUESTED, ABORTED
}

enum BusinessOutcome {
    CONFIRMED_SUCCESS, CONFIRMED_FAILURE,
    UNKNOWN_PENDING_RECONCILIATION
}
~~~

Ví dụ transport CANCEL_REQUESTED có thể đồng thời với business CONFIRMED_SUCCESS. Không gộp hai enums thành một trạng thái duy nhất “CANCELLED” rồi báo sai cho người dùng.

### 17.4. Lưu reconciliation record trước khi quên request

Với side-effecting POST đã được gửi:

~~~text
operationId: order-789
provider: payment
idempotencyKey: order-789
sentAt: ...
lastAttempt: 1
transportOutcome: TIMEOUT_AFTER_SEND
businessOutcome: UNKNOWN_PENDING_RECONCILIATION
nextCheckAt: ...
~~~

Lưu trữ phải phù hợp security/PII retention; không ghi raw card data, access tokens hoặc full request payload. Reconciliation worker query provider bằng safe reference và chỉ chuyển sang terminal state khi provider contract cung cấp bằng chứng. Nếu provider chưa phản hồi trạng thái, giới hạn recheck attempts và alert manual intervention.

### 17.5. Cancellation và rate limit trong môi trường nhiều replicas

Một instance cancel local task không thu hồi quota mà HTTP request đã tiêu thụ ở upstream. Nếu 20 instances mỗi cái retry 429/503 cùng lúc, tổng network attempts có thể làm sự cố nặng hơn. Dùng shared quota coordinator hoặc fair rate limiter theo API key/tenant, jitter và per-upstream retry budget. Không chỉ giới hạn số virtual threads hoặc Reactor flatMap concurrency ở một instance.

### 17.6. Deadline expiry khác server-side operation expiry

Một HTTP request có deadline 5s nhưng server đã enqueue background job 10 phút. Khi client hết 5s, **HTTP waiting operation** kết thúc; **business job** vẫn có lifecycle độc lập. Contract nên trả 202 Accepted + job ID nếu không thể hoàn tất đồng bộ và cung cấp status/cancel API rõ. Không trả 200/201 hư cấu vì việc enqueue đã xong mà nghiệp vụ chưa hoàn tất, trừ khi API contract định nghĩa rõ.

### 17.7. Khi nào có thể tự retry?

| Điều kiện | Có giúp retry an toàn? | Ghi chú |
| --- | --- | --- |
| GET read-only, replay-safe | Thường có | Vẫn phải có budget/rate limit. |
| Connection failed trước khi request gửi | Có thể | Cần evidence về stage và body replayability. |
| POST có provider-guaranteed idempotency key | Có điều kiện | Same key, same logical operation, bounded attempts. |
| POST timeout sau khi request gửi, không có status query | Không đủ bằng chứng | Reconcile/manual review. |
| HTTP 429 Retry-After | Chỉ là delay hint | Không cho phép replay side effect. |
| HTTP 503 | Thường transient nhưng không chắc | Phân loại theo operation/provider contract. |
| Caller canceled | Không | Không phát attempts mới sau cancel. |
| Malformed JSON 200 | Không mặc định | Có thể deterministic contract defect. |

### 17.8. Loại bỏ “request ma” ở hai tầng

**Transport-layer hygiene:** cancellation propagation, deadline, bounded queue, pool release, no detached subscriptions, per-attempt tracing. **Business-layer hygiene:** idempotency key, durable operation state, reconciliation, provider status query và compensation. Phải có **cả hai**; một lớp không thay thế lớp kia.

## 18. Phân loại exception và hợp đồng xử lý failure

### 18.1. Không map mọi exception thành SocketTimeoutException

Một integration failure tốt nên giữ:

~~~text
upstream / operation
logicalOperationId
attemptId
actualHttpStatus (nullable)
timeoutStage (nullable)
transportFailureKind (nullable)
bodyComplete (true/false/unknown)
cancelRequested (true/false)
cancelSource (nullable)
retryDisposition
businessOutcomeConfidence
cause (internal only)
~~~

Ví dụ **HTTP 504** có status nhưng không nhất thiết có timeoutStage local. Một **pool acquire timeout** không có status, không phải read timeout. Một **Mono.timeout** phát TimeoutException nhưng underlying client có thể đã nhận status 200 trước đó; nếu instrumentation lưu status, giữ nó làm diagnostic.

### 18.2. Error taxonomy minh họa

~~~java
public enum OutboundFailureKind {
    ADMISSION_TIMEOUT,
    POOL_ACQUIRE_TIMEOUT,
    DNS_FAILURE,
    CONNECT_TIMEOUT,
    TLS_FAILURE,
    REQUEST_WRITE_TIMEOUT,
    RESPONSE_HEADERS_TIMEOUT,
    RESPONSE_READ_IDLE_TIMEOUT,
    RESPONSE_BODY_FAILED,
    OVERALL_DEADLINE_EXCEEDED,
    HTTP_ERROR,
    DECODE_ERROR,
    CALLER_CANCELLED,
    UNKNOWN_TRANSPORT_FAILURE
}

public enum BusinessCertainty {
    NOT_SENT,
    CONFIRMED_SUCCESS,
    CONFIRMED_FAILURE,
    UNKNOWN_AFTER_SEND
}
~~~

Đây là taxonomy tham khảo, không phải Java/Spring enums có sẵn. Không thể luôn xác định **NOT_SENT** chỉ từ một generic IOException; đôi khi bytes đã rời client trước khi lỗi được phát. Nếu không có evidence đủ rõ, chọn **UNKNOWN_AFTER_SEND** cho side-effecting operations.

### 18.3. Dùng status fact và failure kind tách biệt

~~~java
public record OutboundFailure(
        String upstream,
        String operation,
        Integer httpStatus,
        OutboundFailureKind kind,
        BusinessCertainty businessCertainty,
        boolean cancellationRequested,
        String safeMessage) {

    public OutboundFailure {
        if (upstream == null || operation == null
                || kind == null || businessCertainty == null
                || safeMessage == null) {
            throw new IllegalArgumentException(
                    "Failure details are required");
        }
        if (httpStatus != null
                && (httpStatus < 100 || httpStatus > 599)) {
            throw new IllegalArgumentException(
                    "Invalid actual HTTP status");
        }
    }
}
~~~

**httpStatus=null** nghĩa chưa nhận HTTP response hoặc không có status đáng tin. Nếu status 201 đã nhận nhưng body bị reset, giữ **201** và failureKind=RESPONSE_BODY_FAILED; side-effect certainty có thể UNKNOWN_AFTER_SEND vì ứng dụng thiếu dữ liệu để xác minh. **CancellationRequested=true** không tự biến businessCertainty thành CONFIRMED_FAILURE.

### 18.4. Phân biệt hai JDK timeout exceptions có quan hệ kế thừa

~~~java
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpTimeoutException;

try {
    return http.send(request,
            HttpResponse.BodyHandlers.ofString());
} catch (HttpConnectTimeoutException ex) {
    // Nỗ lực connect mới đã hết hạn.
    throw classifyConnectTimeout(ex);
} catch (HttpTimeoutException ex) {
    // Timeout của HTTP request; xem stage/timing.
    throw classifyRequestTimeout(ex);
}
~~~

**HttpConnectTimeoutException** kế thừa **HttpTimeoutException**; catch subtype phải đặt **trước** parent type. Các helper classify* do ứng dụng định nghĩa và trả exception phù hợp. Đừng map Connection refused, UnknownHostException, SSLHandshakeException và HTTP 504 vào cùng HttpTimeoutException chỉ để giảm số nhánh.

### 18.5. CancellationException có nghĩa khác TimeoutException

~~~java
try {
    return future.get(remainingNanos, TimeUnit.NANOSECONDS);
} catch (java.util.concurrent.TimeoutException ex) {
    future.cancel(true);
    throw classifyDeadlineExceeded(ex);
} catch (java.util.concurrent.CancellationException ex) {
    throw classifyCallerOrAppCancelled(ex);
}
~~~

Một Future có thể bị cancel **do caller**, **do service shutdown**, hoặc do timeout controller. **isCancelled** và CancellationException không cho biết nguồn; lưu cancel source từ boundary thực thi, không suy ngược chỉ từ exception class.

### 18.6. WebClient và Reactor Netty exception wrapping

WebClient có thể phát **WebClientRequestException** cho network-level issues, **WebClientResponseException** khi retrieve() xử lý status lỗi, còn timeout/cancellation/codec issues tùy operator/connector có types khác nhau. **OnErrorMap** hoặc một classifier nên:

1. Kiểm tra error ở tầng application trước.
2. Giữ status nếu error từ HTTP response.
3. Xác định root cause chain có giới hạn để tìm DNS/TLS/connect/pool/read stage.
4. Không nuốt cancellation thành business success.
5. Giữ diagnostic cause nội bộ, không expose raw payload.

Nếu xảy ra timeout ở per-attempt operator, phải biết nó phát sinh **trước hay sau** HTTP headers. Type matching độc lập với stage telemetry có thể sai. Cần test theo connector version production.

### 18.7. Tránh catch-all rồi retry

~~~java
// Anti-pattern: mọi lỗi đều được xem là transient.
catch (Exception ex) {
    return retrySamePostCommand();
}
~~~

Lỗi có thể là invalid credential, 409 conflict, 422 payment rejected, JSON contract violation, caller cancellation hoặc payment đã commit nhưng response bị mất. Retry decision phải tách riêng theo **method, idempotency, failure kind, provider code, deadline và attempts budget**.

### 18.8. Public HTTP response không nhất thiết copy upstream timeout

Khi ứng dụng cung cấp public API, có thể map local dependency timeout sang public HTTP 503/504 hoặc một trạng thái asynchronous 202 tùy API contract. Nhưng public 504 không chứng minh upstream đã trả 504. Structured logs/traces nội bộ nên giữ hai trường:

~~~text
publicHttpStatus = 504
upstreamActualHttpStatus = null
upstreamFailureKind = OVERALL_DEADLINE_EXCEEDED
~~~

Public response không nên tiết lộ private DNS hostnames, network routes, auth tokens, provider stack trace hoặc raw response body.

## 19. Anti-patterns: timeout được báo đúng nhưng request không được kiểm soát

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| **Một timeout chung được coi như bao mọi giai đoạn.** | Admission/pool/body có thể vượt SLA. | Stage-specific guards + overall deadline từ logical start. |
| **Read idle timeout được coi là tổng thời gian download.** | Slow trickle giữ request lâu. | Full-body deadline/max size. |
| **Đo response time chỉ tới headers.** | 200 nhanh nhưng JSON hoàn tất rất muộn. | Ghi TTFB lẫn full-body completion. |
| **JDK ofInputStream: send trả là coi body xong.** | Body.read có thể chờ vô hạn. | Body-read watchdog, close stream. |
| **Dùng CompletableFuture.get(timeout) rồi bỏ Future.** | Underlying request có thể vẫn chạy. | Giữ original exchange future và gọi cancel best-effort. |
| **orTimeout exceptional completion = network abort.** | Detached HTTP exchange không được theo dõi. | Instrument cancellation path và transport behavior. |
| **Future.cancel(true) = server rollback.** | Duplicate side effects hoặc report sai state. | Reconciliation/idempotency và provider state. |
| **Client disconnect = server task canceled.** | Detached work tiếp tục. | Test propagation qua ingress/framework/task/connector. |
| **Subscribe() trong WebClient adapter.** | Subscription rời parent lifecycle. | Return publisher cho owner hoặc durable job. |
| **Timeout operator đặt trong retryWhen từng attempt.** | Mỗi retry được cấp mới budget, vượt SLA tổng. | Overall deadline bao retry chain. |
| **RetryWhen không kiểm tra cancel/deadline.** | Attempts mới sau caller timeout. | Bounded policy và cancellation-aware scheduling. |
| **Retry-After là quyền được retry POST.** | Duplicate charge. | Idempotency contract và budget. |
| **HTTP 504 = Java TimeoutException.** | Bỏ mất actual HTTP status/gateway diagnostics. | Separate received status vs local timeout. |
| **HTTP 408 = client connect timeout.** | Incident classifier sai. | HTTP status fact độc lập timeout stage. |
| **Gán httpStatus=500 cho DNS failure.** | Sai semantics và SLO. | Status=null, failureStage=DNS. |
| **Netty responseTimeout là total deadline.** | Slow trickle không nổ idle timeout. | Mono/operation overall deadline. |
| **Flux.timeout bảo đảm stream hoàn tất trong N giây.** | Heartbeat/elements reset idle timer. | Explicit total stream lifetime policy. |
| **WebClient .block() trên Netty event loop.** | Event-loop starvation và deadline cascade. | Reactive end-to-end hoặc bounded offload. |
| **RestClient readTimeout bảo vệ pool acquire wait.** | Pool queue chờ lâu. | Separate acquire timeout và admission. |
| **Tăng readTimeout khi lỗi do pool exhaustion.** | Giữ lease lâu hơn, heap/queue tăng. | Đo pool active/pending và response cleanup. |
| **Mở maxConnections vô hạn vì nhiều timeouts.** | Provider overload, sockets/memory tăng. | Capacity planning, quota, bounded limits. |
| **Body 503 không release.** | Pool/stream lease leak. | try-with-resources/releaseBody. |
| **Stop reading HTTP body rồi giữ InputStream mở.** | Connection không được reclaim. | Close stream và xử lý reuse policy. |
| **Cancel HTTP/2 stream là đóng TCP connection.** | Hiểu sai telemetry/ảnh hưởng streams khác. | Theo dõi reset streams riêng. |
| **Server write failure nghĩa business transaction rollback.** | Reconciliation sai. | Query DB/provider operation status. |
| **Timeout sau POST được map thành PAYMENT_DECLINED.** | Status có thể SUCCESS/UNKNOWN. | UNKNOWN + reconcile. |
| **Generate idempotency key mới ở mỗi retry.** | Deduplication thất bại. | Same key for same logical operation. |
| **Coi mọi HTTP retry là idempotent vì method POST hỗ trợ Retry-After.** | Side effect duplicate. | Provider contract thực sự phải hỗ trợ replay safety. |
| **Xem canceled future là số business operations hủy.** | Báo cáo sai và ẩn duplicate charge. | Separate transport and business state metrics. |
| **Không phân biệt logical request và HTTP attempts.** | Retry storm trông như throughput tăng. | Hai counters và per-attempt spans. |
| **Log full request/response để debug.** | Rò credential/payment/PII. | Safe fields, redaction và controlled access. |
| **Dùng trace ID ngẫu nhiên làm metric label.** | Cardinality bùng nổ. | Low-cardinality labels; trace IDs ở logs/traces. |
| **Test socket cancel bằng một sleep không đồng bộ.** | CI race/flaky, không chứng minh side effect stage. | Latches và bounded waits. |
| **Unit-test Mono.timeout rồi tuyên bố đã test socket close.** | Không kiểm tra transport layer. | HTTP integration test và connector telemetry. |
| **Test HTTP 504 rồi expect TimeoutException.** | Sai primary outcome. | Assert received HTTP response status. |
| **Không test slow trickle.** | Idle-only policy vượt SLA. | Real socket throttling + absolute deadline. |
| **Không test resource cleanup sau errors.** | Pool cạn dưới tải lỗi. | Failure burst rồi healthy request recovery. |
| **Graceful shutdown chỉ đóng executor.** | UNKNOWN side effects bị quên. | Durable operation/reconciliation state. |
| **Không giới hạn queue vì virtual threads nhẹ.** | Heap và in-flight requests tăng. | Bounded admission và load shedding. |
| **Không giới hạn Flux buffer vì reactive backpressure.** | Buffers vẫn có thể tăng khi consumer chậm. | Bounded demand/buffer và streaming design. |
| **Assume Thread.interrupt luôn hủy blocking I/O.** | Task/transaction vẫn chạy. | Library-specific cancellation tests. |
| **Làm external API cancel để che thiếu idempotency.** | Cancel đến muộn sau commit. | Cancel chỉ cooperative; vẫn reconcile. |

### 19.1. Một incident cần hỏi đủ những câu nào?

1. **Ai đặt timeout**: gateway, application, transport, retry controller hay server?
2. Timeout bắt đầu đếm từ **logical start**, subscription hay network read?
3. Có **actual HTTP response/status** không?
4. Đã nhận **headers**, **bao nhiêu bytes body**, body hoàn tất chưa?
5. Có chờ **admission**, **connection pool** hoặc **TLS handshake** không?
6. Cancellation đã được yêu cầu **ở tầng nào**?
7. Có telemetry chứng minh stream/socket đóng/reset không?
8. Có **detached task, subscribe() hoặc retry** tiếp tục sau cancel không?
9. Provider đã **commit side effect** chưa, có status query không?
10. Retry có sử dụng **same idempotency key** và còn deadline không?
11. Pool/threads/virtual threads/event loops có **trở về baseline** không?
12. Logs/metrics có giữ stage, status, attempt ID và trace correlation đúng không?

### 19.2. Kiểm tra nguyên nhân bằng thử nghiệm nhỏ

Nếu nghi timeout không hủy thật sự, đừng điều tra bằng cách spam production provider. Dựng **HTTP test server loopback** có latch:

~~~text
server receives POST
server records synthetic side effect
server waits without sending response
client cancel/timeout
server released
test confirms synthetic side effect == 1
~~~

Kết hợp với unit test cancellation signal và integration test sau cancel request, có thể xác định **điểm thiếu propagation** mà không gây rủi ro giao dịch thật.

### 19.3. Một phương án sửa có thể tạo rủi ro mới

| Thay đổi | Rủi ro mới | Điều kiện an toàn |
| --- | --- | --- |
| Giảm overall deadline. | Tăng UNKNOWN outcomes cho POST. | Reconciliation/idempotency trước. |
| Tăng read idle timeout. | Kéo dài lease/heap, p99 xấu. | Body-size/absolute deadline và capacity measurement. |
| Tăng HTTP pool connections. | Provider quá tải/quota cao. | Upstream capacity và rate coordination. |
| Bật retries thêm. | Retry storm, duplicate side effects. | Operation-specific retry budget/idempotency. |
| Cancel Futures sớm hơn. | Có thể bỏ kết quả thành công đã commit. | UNKNOWN business state handling. |
| Chuyển blocking sang virtual threads. | In-flight/memory tăng nếu không giới hạn. | Bounded admission/cancellation test. |
| Chuyển RestClient sang WebClient. | Event-loop blocking, detached subscriptions. | Reactive ownership/cleanup và connector parity tests. |
| Chặn tất cả HTTP/2 connections khi cancel stream. | Ảnh hưởng requests khác. | Stream-level lifecycle hiểu đúng. |

**Bài học vận hành:** Timeout thường là triệu chứng của hệ thống chậm/quá tải hoặc sai budget, không phải một thao tác “xóa” request khỏi thế giới. Sửa đúng cần kiểm soát trạng thái tài nguyên và trạng thái nghiệp vụ cùng lúc.

## 20. Checklist triển khai, bài tập và câu hỏi tự kiểm tra

### 20.1. Checklist timeout và deadline

1. **Xác định SLA từ logical arrival**, không chỉ thời điểm HTTP send/subscribe.
2. **Tách admission, pool acquisition, DNS, connect, TLS, request write, response headers, body read và overall timeout**.
3. **Không coi read idle timeout là giới hạn tổng thời gian download**.
4. **Có absolute deadline cho full JSON/HTTP operation**, kể cả slow trickle.
5. **Không tính lại full deadline ở mỗi retry**; dùng remaining budget.
6. **Đặt per-attempt timeout theo remaining budget và provider latency**, không vượt overall SLA.
7. **Có connect/pool acquisition limits** phù hợp connection reuse và HTTP version.
8. **Cấu hình RestClient request factory tường minh**, biết semantics connect/read/pool timeout.
9. **Biết JDK BodyHandlers.ofInputStream** có body consumption sau khi send trả response.
10. **Biết Reactor Netty responseTimeout** là protection cho khoảng đọc network, không phải total duration.
11. **Biết Reactor Mono.timeout và Flux.timeout** giám sát publisher signals với phạm vi tùy operator.
12. **Ghi actual HTTP status nếu có**, không tạo status 504 từ local exception.
13. **Phân biệt HTTP 408/504** với client-side connect/read/overall timeout.
14. **Body/JSON validation** phải hoàn tất trước khi coi operation thành công.
15. **Tách timeout do queue/pool starvation với provider response chậm** bằng metrics.

### 20.2. Checklist cancellation và resource lifecycle

16. **Gắn mỗi outbound call với một parent owner**: inbound request hoặc durable job.
17. **Không tạo detached subscribe()/runAsync task** không có lifecycle/cancel handle.
18. **Khi caller cancel**, yêu cầu hủy task/subscription và original HTTP exchange khi library hỗ trợ.
19. **Không dùng Future.isCancelled để chứng minh server rollback**.
20. **Không giả định Thread.interrupt hủy mọi blocking I/O hay DB transaction**.
21. **Đóng JDK InputStream** cả khi HTTP status lỗi, parser lỗi hoặc caller cancel.
22. **Release WebClient body / DataBuffers đúng API** trên success/error/cancel.
23. **Kiểm thử HTTP/2 stream reset riêng TCP connection close**.
24. **Giới hạn concurrent requests và queue lengths**, kể cả virtual threads/reactive.
25. **Theo dõi in-flight operations, HTTP pool active/pending và cancelled subscriptions**.
26. **Graceful shutdown** phải xử lý durable UNKNOWN operations và cleanup clients/executors.
27. **Không retry sau cancellation** hoặc sau khi remaining deadline hết.
28. **Lưu cancellation source và stage**, không chỉ boolean canceled.

### 20.3. Checklist an toàn side effects và vận hành

29. **Phân biệt transport lifecycle với business outcome** trong state model.
30. **POST/PATCH có side effect sau timeout có thể UNKNOWN**, không gắn CONFIRMED_FAILURE tùy tiện.
31. **Sử dụng idempotency key ổn định** cho retries khi provider hỗ trợ.
32. **Có provider status query/reconciliation**, manual review khi chưa thể kết luận.
33. **Không gửi POST mới với key mới** chỉ vì response của POST cũ bị mất.
34. **Kiểm tra Retry-After và tổng retry budget** cho replay-safe operations.
35. **Ngăn retry amplification** bằng bounded attempts, jitter và shared quota.
36. **Ghi trace per logical operation và per network attempt**, không dùng chung request ID mù quáng.
37. **Đo headers latency và full-body completion riêng**.
38. **Ghi metrics timeout theo stage và cancel theo source**, labels low cardinality.
39. **Redact Authorization, cookies, PII, raw error body và idempotency keys khi cần**.
40. **Có runbook cho duplicate side effects, pool exhaustion, slow trickle và detached requests**.
41. **Có load shedding/circuit breaker/bulkhead** khi upstream quá tải; không tăng timeout vô hạn.
42. **Cùng một policy trong tests và production adapter** hoặc ghi rõ khác biệt.

### 20.4. Bài tập A — cùng một response, hai timer khác nhau

Dùng HTTP test server trả headers ngay, sau đó gửi một byte mỗi 200 ms trong năm giây. Cấu hình:

~~~text
response idle timeout = 500 ms
overall operation deadline = 1 s
~~~

Kỳ vọng idle timeout **không nhất thiết nổ** vì reads vẫn có tiến triển dưới 500 ms, nhưng overall deadline phải kết thúc operation. Đo response status, bytes nhận được, elapsed, cancellation signal và resource release. Sau đó đổi fixture thành body đứng yên 1,5s để thấy read idle timeout.

### 20.5. Bài tập B — JDK ofInputStream sau headers

Tạo server trả 200 headers ngay nhưng delay body hai giây. Gọi:

~~~java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
~~~

Đo thời gian send trả response và thời gian body.readAllBytes hoàn tất. Kiểm tra body-read watchdog/overall deadline. Thử cố ý ném parser exception giữa read rồi xác nhận InputStream được close.

### 20.6. Bài tập C — Future cancellation và side effect

Dùng test JDK HttpServer ở phần 14:

1. Server nhận POST và tăng side-effect counter.
2. Client thấy serverCommitted latch.
3. Client gọi cancel(true) trước khi nhận response.
4. Assert future canceled; side-effect counter vẫn là 1.
5. Lặp lại attempt với **same idempotency key** trong server có deduplication.
6. Assert số mutations vẫn là 1.

Viết báo cáo hai kết luận riêng: **transport cancellation status** và **business outcome**. Không đưa dữ liệu thật vào test.

### 20.7. Bài tập D — RestClient và WebClient cùng timeout stage

Dùng một MockWebServer có response headers delay:

- RestClient với request factory/readTimeout, kiểm tra exception và stage.
- WebClient với Reactor Netty responseTimeout, kiểm tra network inactivity.
- WebClient bodyToMono cùng Mono.timeout, kiểm tra publisher deadline/cancel signal.
- HTTP 504 đầy đủ, kiểm tra đó là **status**, không phải timeout local.

Không ép ba exceptions phải cùng Java subclass. Map kết quả về application taxonomy có cùng intended semantics nhưng giữ source/time stage chính xác.

### 20.8. Bài tập E — giả lập incident gateway timeout

Giả lập:

~~~text
Gateway deadline = 2s
App outbound read timeout = 10s
Provider completes after 4s
~~~

Theo dõi: ingress response đã hết hạn, app worker còn chạy hay không, HTTP request được cancel hay không, provider side effect và business state. Sửa bằng overall deadline propagation, cancellation ownership và reconciliation. Sau đó kiểm tra queue/pool active trở lại baseline.

### 20.9. Bài tập F — runbook sau retry storm

Controlled server trả 503 cho một phần attempts. Tạo hai policies:

1. Retry vô hạn/không jitter để quan sát anti-pattern trong sandbox.
2. Retry tối đa hai attempts với budget, jitter và idempotency.

Đo logical operations/s, actual HTTP attempts/s, timeout ratio, pool pending và p99. Với side-effecting POST, không chạy blind retry với provider thật; thay bằng synthetic test và reconciliation simulation.

### 20.10. Câu hỏi tự kiểm tra

1. **Read idle timeout** và **overall deadline** khác nhau thế nào?
2. Vì sao stream gửi 1 byte mỗi 400 ms có thể vượt SLA 5s dù read timeout 500 ms?
3. Connect timeout có bảo vệ pool acquisition wait hoặc body read không?
4. JDK BodyHandlers.ofInputStream thay đổi ranh giới hoàn tất của send như thế nào?
5. Khi nào CompletableFuture.get(timeout) chỉ làm caller ngừng chờ?
6. Vì sao Future.cancel(true) không chứng minh server dừng?
7. Khi nào orTimeout có thể để underlying exchange chưa được xác nhận đã hủy?
8. HTTP 408 và 504 khác timeout exception local ở điểm gì?
9. Một HTTP 201 đã nhận headers nhưng body bị cắt nên ghi trạng thái gì?
10. Vì sao RestClient readTimeout phụ thuộc ClientHttpRequestFactory?
11. Pending acquire timeout của Reactor Netty xảy ra ở đâu?
12. Reactor Netty responseTimeout có phải giới hạn tổng download time không?
13. Mono.timeout khác Flux.timeout ở loại signals cần chờ thế nào?
14. Vì sao đặt Mono.timeout sau bodyToMono khác timeout ở publisher chỉ đọc headers?
15. doFinally trước và sau timeout operator có thể nhìn thấy tín hiệu gì?
16. Caller ngắt kết nối có tự động cancel một subscribe() thủ công không?
17. Khi nào server chỉ biết socket đã đóng sau khi đã commit DB?
18. HTTP/2 RST_STREAM có rollback side effect không? Có nhất thiết đóng TCP connection không?
19. Khi POST payment timeout sau send, vì sao outcome không chắc FAILED?
20. Idempotency key phải giữ ổn định qua attempts như thế nào?
21. Reconciliation khác HTTP retry ra sao?
22. Vì sao timeout operator nằm trong retryWhen có thể vượt overall SLA?
23. Tại sao cần lưu cancellation source bên cạnh boolean canceled?
24. Điều gì phân biệt pool starvation với provider response-header delay?
25. Vì sao phản hồi 503 body chưa release có thể gây read/connection timeouts tiếp theo?
26. Test latch trong phần 14 chứng minh điều gì và **không chứng minh** điều gì?
27. Virtual time có thể mô phỏng real TCP socket cancellation không?
28. Có thể dùng số closed TCP connections để đếm canceled HTTP/2 operations không?
29. Metrics logical operations và network attempts giúp phát hiện retry storm thế nào?
30. Khi thấy 2s timeout ở gateway nhưng 5s response ở provider, bạn sẽ điều tra ba điểm nào trước?

**Kết luận:** **Timeout không đồng nghĩa request đã được hủy thật sự.** Read timeout thường bảo vệ khoảng không có tiến triển đọc, response-header timeout bảo vệ giai đoạn chờ phản hồi ban đầu, còn **overall deadline** giới hạn toàn bộ công việc từ lúc logical operation bắt đầu, bao queue, pool, network, body, decode và retries. Một **Future canceled** hoặc **Reactor CANCEL signal** chỉ chứng minh cancellation đã được yêu cầu ở một tầng; connection/HTTP2 stream có thể chưa đóng, và provider có thể đã commit side effect từ trước. Vận hành HTTP client tin cậy đòi hỏi **stage-aware timeouts, bounded admission, cancellation propagation, response resource cleanup, per-attempt observability, idempotency và reconciliation**. Kiểm thử trên socket thật với server giữ response sau khi commit giúp thấy được ranh giới quan trọng nhất: **client không còn chờ ≠ server chưa xử lý**.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — status 408/504, HTTP methods, retry và semantics của response.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, connection handling và incomplete body.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — stream reset, flow control và multiplexing.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — client connect timeout, send/sendAsync, async cancellation.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html) — request timeout và request builders.
- [Java SE 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — ofInputStream, ofString và ofByteArray.
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html) — completion, cancel, orTimeout.
- [Java SE 21 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpTimeoutException.html) — HTTP request timeout exception.
- [Java SE 21 — HttpConnectTimeoutException](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpConnectTimeoutException.html) — connect timeout subtype.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient retrieve/exchange và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — exchangeToMono, body decoding và reactive HTTP cancellation lifecycle.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — responseTimeout, connection provider, SSL/TCP settings và HTTP/2.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — timeout, cancellation, error handling và schedulers.
- [Reactive Streams Specification](https://www.reactive-streams.org/) — subscribe/request/cancel signals và backpressure.
- [Java SE 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/java-flight-recorder-api.html) — tracing JVM execution/locks/calls.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — parent/child spans, events và context propagation.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — low-cardinality metrics và observation.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — secret redaction, log integrity và access control.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — không tiết lộ exception/body details nhạy cảm.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — scripted HTTP response timing và socket-fault tests.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — timeout budgeting, retries và load amplification.
