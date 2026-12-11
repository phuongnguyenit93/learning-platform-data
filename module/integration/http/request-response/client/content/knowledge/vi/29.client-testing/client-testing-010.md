# Kiểm thử hủy, giải phóng body và cạn connection pool

Một HTTP client có thể nhận `200 OK` nhưng vẫn làm hệ thống mất khả năng phục vụ request tiếp theo. Nếu response body không được đọc hoặc đóng đúng cách, connection/stream có thể tiếp tục bị giữ; các request sau chờ lấy connection, pending queue dài ra rồi timeout. Với reactive client, quên release pooled `DataBuffer` còn có thể làm bộ nhớ native tăng dù heap nhìn vẫn ổn. Vì vậy, kiểm thử HTTP client cần xác minh **lifecycle của response và tài nguyên**, không chỉ assert status code.

Bài thuộc chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy từ URI, headers, methods và response đến authentication, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Trọng tâm là **kiểm thử cancellation, body release và connection pool exhaustion** trên JDK HttpClient, Apache HttpClient 5, Spring RestClient/WebClient và các transport thường dùng.

> **Nguyên tắc:** Mỗi response body có một lifecycle và một owner. Đường thành công phải consume/close body theo contract; đường lỗi, timeout và cancellation cũng phải đóng/cancel đúng. Một test tốt chứng minh **pool lease/pending/buffer được giải phóng sau cả success và failure**, và chứng minh request thứ hai có thể tiếp tục chạy sau khi request thứ nhất bị hủy.

Ví dụ dùng Java 17+/21, JUnit 5, OkHttp MockWebServer 4.x, Apache HttpClient 5 và Reactor Netty. Code cấu hình có thể khác nhẹ theo minor version; các đoạn được ghi rõ khi là skeleton/pseudocode. Không cần chạy tải thật trên production để chứng minh lifecycle.

## 1. Vì sao HTTP 200 vẫn có thể làm cạn connection pool?

Giả sử pool tới Inventory chỉ cho phép một connection trên route:

1. Request A nhận response headers `200`.
2. Body A vẫn đang mở, client không consume hoặc close.
3. Connection vẫn leased cho A (hoặc HTTP/2 stream vẫn chiếm một stream slot).
4. Request B cần connection nhưng không có slot khả dụng.
5. B chờ trong pending queue.
6. Pending acquire timeout xảy ra; throughput giảm dù Inventory vẫn khỏe.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant P as Connection pool (max=1)
    participant S as Inventory
    participant B as Request B
    A->>P: acquire connection
    P->>S: GET /slow-body
    S-->>A: 200 headers + body stream
    Note over A,P: A giữ lease, body chưa consume/close
    B->>P: acquire connection
    Note over P,B: pending acquire, không còn slot
    P-->>B: acquire timeout
    A->>P: close/cancel response body
    Note over P: release lease / stream capacity
~~~

### 1.1. Các tài nguyên có thể bị giữ

| Tài nguyên | Khi nào bị giữ | Dấu hiệu |
| --- | --- | --- |
| Connection lease (HTTP/1.1) | Response body chưa hoàn tất hoặc response chưa close | Pool leased tăng, pending tăng |
| HTTP/2 stream slot | Stream chưa kết thúc/cancel | Concurrent streams tăng, request chờ |
| Pooled DataBuffer | Buffer không được release sau read/error/cancel | Native memory/leak detector báo |
| InputStream/file descriptor | Stream chưa close | Open file/socket tăng |
| Pending acquire waiter | Request đang chờ pool | Pending count/queue latency tăng |
| Worker thread | Blocking read không timeout/cancel | Thread dump có nhiều blocked threads |
| Retry task | Backoff/scheduler không bounded | Queue và attempts tăng |

Không phải mọi client đều có cùng một “connection pool”. Một số dùng connection manager rõ ràng; JDK HttpClient quản lý connections nội bộ và không cung cấp public API để cấu hình/đọc pool capacity như Apache. HTTP/2 còn multiplex nhiều streams trên một connection, vì thế **connection count và concurrent request capacity không phải cùng một số**.

### 1.2. Connection reuse phụ thuộc body lifecycle

Nếu body được consume hết và response được đóng theo contract, transport thường có cơ hội tái sử dụng connection. Nếu client dừng giữa body và đóng sớm, transport có thể hủy stream hoặc loại bỏ connection thay vì tái sử dụng. **Đóng body luôn quan trọng; tái sử dụng connection là quyết định của transport/protocol**, không được giả định rằng close sớm sẽ luôn giữ socket trong pool.

## 2. Phân biệt consume, close, cancel và release

Các từ này có liên quan nhưng không đồng nghĩa:

| Hành động | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Consume | Đọc body tới EOF hoặc để body handler xử lý hoàn tất | Đọc JSON, ghi file |
| Close | Đóng resource/response body handle | `InputStream.close()`, `Response.close()` |
| Cancel | Yêu cầu dừng một operation đang chạy | `CompletableFuture.cancel`, Reactor `Subscription.cancel` |
| Release | Trả buffer/lease/resource về owner/allocator/pool theo contract | `DataBufferUtils.release`, connection manager release |
| Drain/discard | Đọc/loại bỏ phần body còn lại | Consume entity không cần dùng |

### 2.1. Không phải lúc nào cancel cũng đồng nghĩa remote operation dừng

Client cancel có thể:

- Dừng việc client tiếp tục đọc/ghi body.
- Gửi tín hiệu cancel/reset stream tới transport.
- Đóng connection trong một số tình huống.
- Ngừng chờ một future/publisher ở phía caller.

Nhưng server có thể đã nhận request và đang xử lý business logic. **Cancel ở client không rollback database, không thu hồi payment đã commit và không đảm bảo server ngừng xử lý**. Các side effects cần idempotency, cancellation protocol hoặc compensation riêng.

### 2.2. Khi nào consume, khi nào close?

- Body nhỏ cần parse: consume qua decoder/body handler, đóng response theo API.
- Body lớn cần lưu: stream có quota, đọc/ghi, kiểm EOF, close khi hoàn tất.
- Body không cần dùng: drain/discard có giới hạn hoặc close/cancel theo transport policy.
- Body quá lớn hoặc server độc hại: dừng sớm và close/cancel; không đọc hết hàng GB chỉ để giữ connection reusable.
- Timeout/cancellation: đảm bảo response/stream/buffers được release ở mọi nhánh.

Đừng dùng `EntityUtils.consume`/drain một body không giới hạn nếu attacker có thể gửi vô hạn bytes. Đôi khi đóng và loại connection an toàn hơn việc cố consume hết.

## 3. Các timeout và giới hạn cần tách biệt

~~~text
Application deadline
  + wait for connection-pool lease
  + DNS / TCP connect
  + TLS handshake
  + wait for response headers
  + read response body (idle/read timeout)
  + decode / write / business processing
~~~

| Timeout/budget | Bảo vệ | Nếu thiếu |
| --- | --- | --- |
| Pool acquire timeout | Thời gian chờ connection/stream slot | Pending request đợi vô hạn |
| Connect timeout | DNS/TCP connect (phạm vi phụ thuộc client) | Connect treo |
| TLS handshake timeout | Thiết lập TLS | Handshake kéo dài |
| Response/header timeout | Đợi response headers | Server im lặng |
| Read-idle timeout | Khoảng thời gian không nhận bytes | Slow-drip/slowloris |
| Overall deadline | Tổng thời gian operation | Các giai đoạn riêng cộng dồn quá lâu |
| Body size limit | Số bytes thực nhận | Body vô hạn hoặc quá lớn |
| Pending queue limit | Số requests đang chờ pool | Queue memory/thread tăng không giới hạn |

Một số clients không expose riêng read-idle timeout hoặc pool acquire timeout; phải hiểu API/version cụ thể và có application deadline làm lớp bảo vệ. Đừng đặt mọi thứ thành một giá trị `timeout=5s` rồi cho rằng toàn bộ lifecycle đã được giới hạn.

## 4. Các invariant cần chứng minh bằng tests

Một test suite tốt nên chứng minh:

1. Response thành công: body được consume/close; lease trở về pool khi transport có thể reuse.
2. Status lỗi: error body được đọc có giới hạn hoặc release; request tiếp theo vẫn chạy.
3. Cancel trước response headers: exchange bị dừng theo best-effort và không giữ waiter/lease mãi.
4. Cancel sau response headers: body stream được close/cancel, buffers được release.
5. Read timeout/reset giữa body: không để resource ở trạng thái leased mãi.
6. Pool max nhỏ: khi giữ response A, request B bị pending; khi A close/cancel, B có thể tiến hành.
7. Lặp lại hàng trăm lần: leased/pending/native buffers không tăng đơn điệu.
8. Concurrency vượt capacity: queue và acquire timeout hoạt động theo policy, không làm cạn thread/heap.
9. Client shutdown: requests đang chạy được cancel/close theo lifecycle của ứng dụng.
10. Business semantics: cancel client không bị diễn giải nhầm thành rollback remote operation.

## 5. JDK HttpClient: InputStream response phải được đóng

`BodyHandlers.ofInputStream()` trả response sau khi headers đến; body được đọc qua stream. Caller chịu trách nhiệm đóng stream:

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpResponse<InputStream> response = client.send(
        HttpRequest.newBuilder(
                URI.create("https://inventory.example/large"))
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build(),
        HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        // Consume error body theo giới hạn hoặc close ngay.
    }
    throw new IllegalStateException(
            "Unexpected status " + response.statusCode());
}

try (InputStream body = response.body()) {
    // Stream theo chunks; không giữ response body ngoài scope.
    copyWithLimit(body, destination, 10L * 1024 * 1024);
}
~~~

`copyWithLimit` là helper của ứng dụng, phải đếm bytes trước khi ghi vượt cap. Ví dụ minh họa **body lifecycle**, không phải một downloader hoàn chỉnh. Nếu body được trả ra caller, caller phải sở hữu và đóng stream; không được để response stream sống lâu hơn component đã tạo request.

### 5.1. Không đọc body rồi bỏ quên close

~~~java
// ANTI-PATTERN
HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());
return response.body(); // caller không có contract rõ ràng để close
~~~

Nếu API cần trả stream cho caller, trả một abstraction `AutoCloseable` có ownership rõ và document rằng caller phải đóng; tốt hơn là component download tự consume vào file/storage rồi trả kết quả đã hoàn tất.

### 5.2. `ofString()` và `ofByteArray()` không phù hợp body không giới hạn

Hai handlers này buffer toàn bộ body trong memory. Chúng hữu ích cho payload nhỏ có cap/contract, nhưng không dùng cho response lớn/không tin cậy. Dùng stream handler và hard byte limit; test cả header Content-Length thiếu và body chunked vượt limit.

### 5.3. `sendAsync()` và cancel

~~~java
var future = client.sendAsync(
        request,
        HttpResponse.BodyHandlers.ofString());

// Trong timeout/cancellation handler:
boolean cancellationRequested = future.cancel(true);
~~~

`CompletableFuture.cancel(true)` yêu cầu hủy exchange nếu transport còn có thể hủy. Nó **không bảo đảm** server dừng xử lý, và nếu body handler đã hoàn thành thì future đã hoàn tất; cancellation không thay thế close response body. Nếu dùng `ofInputStream` với async send, khi future đã trả response và stream còn mở, vẫn phải close stream.

### 5.4. JDK HttpClient không có public pool-size knob

JDK `HttpClient` quản lý connections nội bộ; public API không cung cấp cấu hình max total/per-route connections và pool leased/pending metrics tương tự Apache PoolingHttpClientConnectionManager. Vì thế:

- Không viết test giả định cấu hình được `maxConnections=1` trên JDK HttpClient.
- Kiểm body close/cancel, server thấy disconnect khi phù hợp và khả năng request tiếp theo.
- Nếu cần bulkhead, đặt semaphore/admission control ở application layer.
- Quan sát socket/server/OS hoặc dùng client có connection manager metrics nếu cần pool-level diagnostics.

## 6. Apache HttpClient 5 classic: response là resource closeable

Apache HttpClient 5 classic dùng `CloseableHttpResponse`; đóng response là một phần quan trọng để trả connection lease:

~~~java
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.core5.http.io.entity.EntityUtils;

HttpGet request = new HttpGet(
        "https://inventory.example/api/stocks/SKU-42");

try (CloseableHttpResponse response =
             client.execute(request)) {
    int status = response.getCode();
    if (status == 200) {
        // Parse/consume entity trong scope.
        String json = EntityUtils.toString(
                response.getEntity());
        return parseStock(json);
    }
    // Error body có thể chứa dữ liệu không tin cậy.
    // Chỉ consume theo limit hoặc đóng response.
    throw new IllegalStateException("HTTP " + status);
}
~~~

`CloseableHttpResponse` phải được đóng dù parse thành công hay exception. `EntityUtils.toString` buffer body; chỉ dùng với response nhỏ đã có size limit. Với file lớn, stream entity vào destination theo bounded copy rồi đóng response.

### 6.1. Pool stats của Apache

Với `PoolingHttpClientConnectionManager`, có thể quan sát:

- `leased`: connections đang được requests giữ.
- `available`: connections idle có thể được lease.
- `pending`: requests đang chờ lease.
- `max`: capacity pool.

Ví dụ:

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.core5.pool.PoolStats;

PoolStats total = connectionManager.getTotalStats();
System.out.printf(
        "leased=%d available=%d pending=%d max=%d%n",
        total.getLeased(),
        total.getAvailable(),
        total.getPending(),
        total.getMax());
~~~

`PoolStats` là snapshot tại thời điểm đọc; không dùng một lần sample để khẳng định không có leak. Quan sát theo thời gian, sau khi requests hoàn tất và sau khi chờ connection idle cleanup.

### 6.2. Connection manager có giới hạn rõ ràng

~~~java
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;

PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(20)
                .setMaxConnPerRoute(5)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .evictExpiredConnections()
        .build();
~~~

Đây là cấu hình Apache HttpClient 5 classic. Cần cấu hình thêm pool lease timeout, connect/response timeouts, TLS, proxy và idle eviction theo version/SLA. Khi manager được share, lifecycle đóng client/manager phải do một component sở hữu; không close manager sau mỗi request.

## 7. Spring RestClient: consume body trong response lifecycle

`RestClient.retrieve()` với `body`/`toEntity` để Spring đọc body qua message converters; không giữ raw response ngoài scope:

~~~java
OrderDto order = restClient.get()
        .uri("/api/orders/{id}", id)
        .retrieve()
        .body(OrderDto.class);
~~~

Với `exchange()`, callback nhận response trực tiếp và framework đóng response khi callback hoàn tất. Đọc/consume body bên trong callback:

~~~java
return restClient.get()
        .uri("/api/files/{id}", id)
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                // Đọc error body có giới hạn hoặc trả lỗi.
                throw new IllegalStateException(
                        "Unexpected status "
                                + response.getStatusCode());
            }
            try (var in = response.getBody()) {
                return copyToStaging(in);
            }
        });
~~~

Không return `InputStream` từ callback rồi đọc sau khi callback hoàn tất; response có thể đã đóng. Nếu cần stream file, copy/validate trong callback hoặc dùng một API chuyên streaming với resource lifetime được quản lý rõ.

### 7.1. Test body lifecycle của RestClient

Dùng fake HTTP server trả:

- `200` + body nhỏ, assert decoder/copy nhận đủ bytes.
- `500` + error body, assert response đóng sau khi handler xử lý.
- Body delay rồi disconnect, assert exception được truyền và lần gọi tiếp theo không bị kẹt.
- Body lớn hơn cap, assert copy dừng và staging cleanup.

Spring request factory có thể dùng JDK, Apache, Jetty hoặc một transport khác; **pool behavior thuộc request factory thực tế**, không suy ra chỉ từ API RestClient. Nếu cần pool stats, expose/inspect underlying connection manager.

## 8. Spring WebClient: cancellation và DataBuffer ownership

`WebClient` là reactive client. Một publisher chỉ thực hiện I/O khi được subscribe; khi subscriber cancel, Reactor/connector có thể propagate cancellation tới HTTP exchange. Cần kiểm tra **subscription lifecycle và pooled buffer release**, đặc biệt khi dùng `DataBuffer` trực tiếp.

### 8.1. Dùng bodyToMono/bodyToFlux cho decoding thông thường

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

Khi caller subscribe và nhận kết quả, WebClient/codec quản lý body decoding. Nếu downstream operator cancel trước khi body hoàn tất, connector phải nhận tín hiệu cancel; tests cần xác minh exchange không tiếp tục giữ stream/connection vô hạn.

### 8.2. Xử lý status lỗi bằng exchangeToMono

~~~java
Mono<StockDto> result = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .exchangeToMono(response -> {
            if (response.statusCode().isError()) {
                return response.releaseBody()
                        .then(Mono.error(
                                new IllegalStateException(
                                        "Inventory returned "
                                                + response.statusCode())));
            }
            return response.bodyToMono(StockDto.class);
        });
~~~

`releaseBody()` chủ động consume/release body khi application không cần đọc. `exchangeToMono` cũng có cơ chế release body chưa consume sau khi publisher do callback trả về kết thúc; tuy nhiên nếu code tự quản lý buffers hoặc response stream, vẫn phải tuân ownership contract. Không trả một raw `DataBuffer` hoặc InputStream ra khỏi callback rồi để response lifecycle đóng trước khi consumer đọc.

### 8.3. DataBuffer write tới OutputStream

Khi cần ghi body streaming qua `OutputStream`, `DataBufferUtils.write` có overload trả về publisher các buffers đã ghi; caller cần release buffers theo contract của overload đó:

~~~java
Flux<DataBuffer> body = response.bodyToFlux(DataBuffer.class);

Mono<Void> write = DataBufferUtils.write(body, outputStream)
        .doOnNext(DataBufferUtils::release)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release)
        .then();
~~~

Đoạn này là **phần thân pipeline**, không phải lifecycle hoàn chỉnh. Caller còn phải đóng `OutputStream` trên success/error/cancel (ví dụ bằng `usingWhen` hoặc một resource abstraction), enforce byte cap trước khi ghi và xử lý partial file. Với overload ghi ra `Path`, semantics release có thể khác theo API/version; đọc Javadoc đúng overload thay vì copy quy tắc từ OutputStream overload.

### 8.4. Pooled DataBuffer: không release hai lần

Với Netty, một số buffers được reference-counted. Đọc xong buffer mà không release có thể leak direct memory; release quá sớm trước khi writer hoàn tất có thể gây use-after-release. Chỉ release theo ownership contract:

- Nếu codec đã consume và quản lý buffer, không release lần nữa.
- Nếu ứng dụng nhận `DataBuffer` raw, xác định component nào sở hữu nó.
- Khi buffer đã được write xong, release tại đúng boundary.
- Khi queued buffers bị discard do error/cancel, dùng `doOnDiscard` phù hợp.
- Không gọi `retain` trừ khi thực sự chuyển ownership qua asynchronous boundary; nếu retain thì phải có release tương ứng.

### 8.5. Cancel reactive subscription

~~~java
Disposable subscription = webClient.get()
        .uri("/api/slow")
        .retrieve()
        .bodyToMono(String.class)
        .subscribe(
                value -> handle(value),
                error -> record(error));

// Khi request owner không còn cần kết quả:
subscription.dispose();
~~~

`dispose()` hủy subscription; không đồng nghĩa server đã rollback business operation. Nếu response headers đã tới và body đang stream, connector phải kết thúc/cancel stream và release resources. Test phải đợi đến khi pool metrics trở lại baseline, không chỉ assert `subscription.isDisposed()`.

## 9. Reactor Netty: giới hạn connection pool và quan sát metrics

Khi WebClient dùng Reactor Netty, có thể cấu hình `ConnectionProvider` với max connections, pending queue và acquire timeout:

~~~java
import java.time.Duration;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-pool")
                .maxConnections(10)
                .pendingAcquireMaxCount(20)
                .pendingAcquireTimeout(Duration.ofSeconds(2))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .metrics(true)
                .build();

HttpClient http = HttpClient.create(provider);

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();
~~~

Các builder methods phụ thuộc phiên bản Reactor Netty; xác nhận API version đang dùng. `maxConnections` là giới hạn connection trong provider, không phải số request tổng quát cho mọi HTTP/2 stream; HTTP/2 multiplexing và remote SETTINGS ảnh hưởng concurrency. `pendingAcquireMaxCount` giới hạn queue chờ lease; `pendingAcquireTimeout` giới hạn thời gian đợi.

### 9.1. Metrics cần theo dõi

Khi `metrics(true)` được bật và Micrometer registry được kết nối, quan sát các series tương ứng với:

- Active connections.
- Idle connections.
- Pending connections/acquires.
- Max connections.
- Acquire time và pending time.
- Connections created/closed.
- Errors/timeouts.

Tên meter chính xác phụ thuộc Reactor Netty version và registry. Không hardcode dashboard theo tên metric chưa xác minh; kiểm danh sách meters tại runtime/test.

### 9.2. Pool config không thay thế bulkhead nghiệp vụ

Pool cap bảo vệ transport, nhưng một tenant có thể chiếm hết slots bằng downloads dài. Có thể thêm bulkhead/admission control theo dependency, tenant hoặc operation; pending queue phải hữu hạn. Đừng tăng max connections liên tục để che việc body không được release.

## 10. Kiểm thử pool exhaustion với Apache HttpClient 5

Apache connection manager phù hợp cho test deterministic vì có public pool stats và giới hạn max total/per-route. Đặt max connections = 1, giữ response body đầu tiên mở, rồi gửi request thứ hai.

### 10.1. Dựng manager một connection

~~~java
PoolingHttpClientConnectionManager manager =
        PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(1)
                .setMaxConnPerRoute(1)
                .build();

CloseableHttpClient client = HttpClients.custom()
        .setConnectionManager(manager)
        .build();
~~~

Trong test, cấu hình connection-request timeout ngắn bằng `RequestConfig` của Apache HttpClient 5. Tên builder và duration types tùy minor version; điều cần assert là **lease waiter hết hạn** khi không có connection slot, không phải phụ thuộc exact exception message.

### 10.2. Giữ response đầu tiên để tạo pending acquire

~~~java
CloseableHttpResponse first =
        client.execute(new HttpGet(serverUrl + "/slow"));

// Chưa đọc/đóng entity body của first.
PoolStats stats = manager.getTotalStats();
assertEquals(1, stats.getLeased());

// Thread khác gửi request thứ hai tới cùng route.
Future<Integer> second = executor.submit(() -> {
    try (CloseableHttpResponse response =
                 client.execute(new HttpGet(serverUrl + "/next"))) {
        return response.getCode();
    }
});

// Chờ có pending waiter bằng latch/poll có deadline.
assertEventually(() ->
        manager.getTotalStats().getPending() == 1);
~~~

`assertEventually` là helper của test: poll có deadline ngắn và fail rõ ràng; không dùng `Thread.sleep` dài tùy tiện. Mock server phải giữ body/response đầu tiên mở để connection lease thực sự còn bị chiếm.

### 10.3. Đóng response rồi xác minh request thứ hai tiến hành

~~~java
first.close();

assertEquals(200, second.get(3, TimeUnit.SECONDS));
assertEventually(() -> {
    PoolStats current = manager.getTotalStats();
    return current.getLeased() == 0
            && current.getPending() == 0;
});
~~~

Test cần dọn executor, client, manager và mock server trong `finally`/try-with-resources. Nếu server đóng connection khi body chưa consume, client có thể **không reuse socket cũ** nhưng vẫn phải release lease để request tiếp theo có thể acquire connection mới. Assertion quan trọng là no stuck lease/pending, không bắt buộc cùng một TCP socket được reuse.

### 10.4. Một anti-pattern gây pool exhaustion

~~~java
// ANTI-PATTERN: response không được đóng.
CloseableHttpResponse response =
        client.execute(new HttpGet(serverUrl + "/slow"));
return response.getCode();
~~~

Đường code này bỏ quên body và response; sau nhiều calls, leased connections có thể chạm max. Sửa bằng try-with-resources và consume/close entity.

## 11. Kiểm thử pending acquire timeout

Một test khác chủ động chứng minh pool từ chối request chờ quá lâu:

1. Pool max total/per-route = 1.
2. Request A nhận headers nhưng body chưa hoàn tất, response vẫn mở.
3. Request B được submit và chờ acquire.
4. Acquire timeout nhỏ hơn overall test deadline.
5. Assert B thất bại với loại exception timeout/connection-request timeout của client version.
6. Đóng response A.
7. Assert pool leased/pending trở về 0.
8. Gửi request C và assert thành công.

**Không** chỉ assert request B timeout; nếu không kiểm bước 6–8, test chưa chứng minh được pool đã phục hồi.

### 11.1. Phân biệt acquire timeout với response timeout

| Kết quả | Nguyên nhân |
| --- | --- |
| B timeout trước khi server nhận request | Không acquire được connection/slot |
| B đã được server nhận nhưng không có headers | Response/header timeout |
| B nhận headers nhưng body ngừng gửi | Read-idle/overall timeout |
| B đã có response, caller cancel | Cancellation/lifecycle |

Test server nên ghi nhận request arrival để xác định timeout xảy ra trước hay sau khi gửi request. Exception message một mình không đủ nếu client wrap exceptions.
## 12. JUnit + MockWebServer: cancel sau khi nhận headers

Để kiểm body stream lifecycle, dựng server trả body chậm; client nhận headers, đọc một phần rồi close stream. Sau đó gửi request mới để chứng minh client vẫn tiến hành được.

~~~java
import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkBodyCancellationIT {
    @Test
    void closingPartialBodyAllowsNextRequest() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            byte[] slowBody = new byte[1024 * 1024];
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/octet-stream")
                    .setBody(new Buffer().write(slowBody))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("next-ok"));
            server.start();

            HttpClient client = HttpClient.newHttpClient();
            HttpRequest firstRequest = HttpRequest.newBuilder(
                    server.url("/slow").uri()).GET().build();

            HttpResponse<InputStream> first = client.send(
                    firstRequest,
                    HttpResponse.BodyHandlers.ofInputStream());
            assertEquals(200, first.statusCode());

            try (InputStream body = first.body()) {
                assertTrue(body.read() >= 0);
                // Close trước EOF để hủy phần body còn lại.
            }

            HttpResponse<String> second = client.send(
                    HttpRequest.newBuilder(
                            server.url("/next").uri())
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());

            assertEquals(200, second.statusCode());
            assertEquals("next-ok", second.body());
            assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));
            assertNotNull(server.takeRequest(2, TimeUnit.SECONDS));
        }
    }
}
~~~

Test chứng minh **request kế tiếp hoàn thành sau khi đóng body**, không chứng minh transport phải reuse đúng TCP socket của response đầu tiên. Nếu close sớm khiến connection bị loại khỏi pool, client vẫn phải giải phóng tài nguyên và mở connection mới được.

### 12.1. Cancel trước response headers

~~~java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class JdkRequestCancellationIT {
    @Test
    void cancelPendingExchangeAndContinueUsingClient()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setSocketPolicy(SocketPolicy.NO_RESPONSE));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("ok"));
            server.start();

            HttpClient client = HttpClient.newHttpClient();
            CompletableFuture<HttpResponse<String>> pending =
                    client.sendAsync(
                            HttpRequest.newBuilder(
                                    server.url("/never").uri())
                                    .GET().build(),
                            HttpResponse.BodyHandlers.ofString());

            assertNotNull(server.takeRequest(
                    2, TimeUnit.SECONDS));
            assertTrue(pending.cancel(true));
            assertTrue(pending.isCancelled());

            HttpResponse<String> next = client.send(
                    HttpRequest.newBuilder(
                            server.url("/next").uri())
                            .GET().build(),
                    HttpResponse.BodyHandlers.ofString());
            assertEquals(200, next.statusCode());
            assertEquals("ok", next.body());
        }
    }
}
~~~

`NO_RESPONSE` tạo request đang chờ response; cancel future yêu cầu JDK transport dừng exchange nếu có thể. Không assert rằng server chắc chắn dừng mọi business work: MockWebServer chỉ kiểm soát socket/test response, không mô phỏng một database transaction đã commit.

## 13. WebClient cancellation và Reactor Netty pool recovery

Ví dụ integration test dùng pool một connection để tạo pressure rõ ràng. Response đầu tiên stream chậm; test cancel sau chunk đầu, rồi gọi endpoint thứ hai.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class WebClientCancellationIT {
    @Test
    void cancellingBodyReleasesPoolCapacity() throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            byte[] payload = new byte[1024 * 1024];
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(new Buffer().write(payload))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("next-ok"));
            server.start();

            ConnectionProvider provider =
                    ConnectionProvider.builder("test-one-slot")
                            .maxConnections(1)
                            .pendingAcquireMaxCount(2)
                            .pendingAcquireTimeout(
                                    Duration.ofSeconds(2))
                            .metrics(true)
                            .build();

            try {
                WebClient client = WebClient.builder()
                        .baseUrl(server.url("/").toString())
                        .clientConnector(
                                new ReactorClientHttpConnector(
                                        HttpClient.create(provider)))
                        .build();

                Flux<DataBuffer> body = client.get()
                        .uri("/slow")
                        .exchangeToFlux(response ->
                                response.bodyToFlux(DataBuffer.class));

                Flux<Integer> firstChunk = body
                        .doOnNext(DataBufferUtils::release)
                        .doOnDiscard(
                                DataBuffer.class,
                                DataBufferUtils::release)
                        .map(ignored -> 1)
                        .take(1);

                StepVerifier.create(firstChunk)
                        .expectNext(1)
                        .verify(Duration.ofSeconds(3));

                StepVerifier.create(
                                client.get()
                                        .uri("/next")
                                        .retrieve()
                                        .bodyToMono(String.class))
                        .expectNext("next-ok")
                        .verify(Duration.ofSeconds(3));
            } finally {
                provider.disposeLater().block(Duration.ofSeconds(3));
            }
        }
    }
}
~~~

Đây là integration-test skeleton cần dependency `reactor-test` và phiên bản Reactor Netty/Spring tương thích. `take(1)` cancel upstream sau chunk đầu; `doOnNext` release chunk đã nhận, `doOnDiscard` xử lý buffers bị loại. Nếu pipeline thêm operators hoặc retain buffers, phải xem lại ownership để tránh double release. Test cần có deadline để không treo CI.

### 13.1. Test cancel thủ công bằng Disposable

~~~java
Disposable subscription = client.get()
        .uri("/slow")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .doOnNext(DataBufferUtils::release)
        .doOnDiscard(DataBuffer.class, DataBufferUtils::release)
        .subscribe();

// Sau khi test quan sát ít nhất một chunk:
subscription.dispose();
~~~

Trong test thực tế, dùng `CountDownLatch`/sink/test publisher để biết chắc chunk đầu đã đến trước khi dispose; không dùng sleep cố định để đoán thời điểm. Sau cancel, chờ pool metrics trở về baseline và gửi request tiếp theo.

## 14. Kiểm thử lỗi giữa body: disconnect và read timeout

Dựng server gửi một phần response rồi đóng socket:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBody("partial-body")
        .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));
~~~

Kỳ vọng:

- Body decoder/copy nhận exception hoặc cancellation signal theo transport.
- File/staging output không được công bố như một kết quả hoàn chỉnh.
- Response/stream và buffers được release.
- Request kế tiếp không bị pending vĩnh viễn.
- Metrics phân biệt `response body interrupted` với HTTP 5xx (vì có thể đã nhận 200 headers).

### 14.1. Slow response không phải lúc nào cũng là pool leak

Server gửi một byte mỗi giây có thể giữ connection hợp lệ nhưng lâu. Nếu test chỉ thấy leased=1 trong lúc body còn đang gửi, chưa đủ kết luận leak. Cần:

1. Đặt read-idle/overall timeout.
2. Cancel hoặc close sau deadline.
3. Chờ lease/pending giảm.
4. Xác minh request kế tiếp được phục vụ.

### 14.2. Timeout phải có owner

Timeout ở application layer có thể cancel future/publisher, nhưng nếu code bỏ qua response stream đã trả ra thì lease vẫn có thể bị giữ. Đảm bảo timeout handler đóng **đúng resource handle** đang sở hữu body. Không chỉ timeout caller-facing CompletableFuture rồi quên stream bên trong.

## 15. Apache pool exhaustion test: pending waiter phải được giải phóng

Đây là test tập trung vào pool lease, không chỉ vào exception. Giả sử MockWebServer trả response body chậm, Apache manager có max total/per-route bằng 1.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.CloseableHttpResponse;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.client5.http.classic.methods.HttpGet;
import org.apache.hc.core5.util.Timeout;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ApachePoolRecoveryIT {
    @Test
    void closingFirstResponseReleasesPendingLease()
            throws Exception {
        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody(new Buffer().write(new byte[1024 * 1024]))
                    .throttleBody(1024, 100, TimeUnit.MILLISECONDS));
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setBody("second"));
            server.start();

            PoolingHttpClientConnectionManager manager =
                    PoolingHttpClientConnectionManagerBuilder.create()
                            .setMaxConnTotal(1)
                            .setMaxConnPerRoute(1)
                            .build();

            RequestConfig requestConfig = RequestConfig.custom()
                    .setConnectionRequestTimeout(
                            Timeout.ofSeconds(3))
                    .build();

            try (CloseableHttpClient client =
                         HttpClients.custom()
                                 .setConnectionManager(manager)
                                 .setDefaultRequestConfig(requestConfig)
                                 .build();
                 ExecutorService executor =
                         Executors.newSingleThreadExecutor()) {

                CloseableHttpResponse first =
                        client.execute(new HttpGet(
                                server.url("/slow").toString()));
                assertEquals(200, first.getCode());
                assertEquals(1, manager.getTotalStats().getLeased());

                Future<Integer> second = executor.submit(() -> {
                    try (CloseableHttpResponse response =
                                 client.execute(new HttpGet(
                                         server.url("/next").toString()))) {
                        return response.getCode();
                    }
                });

                assertEventually(
                        () -> manager.getTotalStats().getPending() == 1);
                first.close();

                assertEquals(200, second.get(4, TimeUnit.SECONDS));
                assertEventually(() ->
                        manager.getTotalStats().getLeased() == 0
                                && manager.getTotalStats().getPending() == 0);
            }
        }
    }
}
~~~

Đoạn trên dùng Java 19+ để `ExecutorService` có thể được quản lý bằng try-with-resources; nếu target là Java 17, gọi `shutdownNow()` trong `finally`. `assertEventually` là helper poll có deadline của test suite. Nếu server/transport có behavior khác ở HTTP/2, giữ test này ở HTTP/1.1 để chứng minh connection lease rõ ràng và viết test HTTP/2 riêng cho stream concurrency.

### 15.1. Test pending acquire timeout rồi pool phục hồi

Biến thể:

1. Request A giữ response open.
2. Request B dùng connection-request timeout 200–500 ms.
3. Assert B thất bại vì lease timeout, không phải HTTP response status.
4. Close A.
5. Request C thành công và pool stats trở về baseline.

Nếu B timeout nhưng `pending` vẫn tăng sau khi future hoàn tất, có thể request waiter chưa được dọn; kiểm tra pool/client version và cancellation behavior.

## 16. Reactor Netty pool acquire timeout và cancellation

Với `ConnectionProvider.maxConnections(1)`, giữ một exchange sống lâu rồi gửi request thứ hai. Request thứ hai phải chờ hữu hạn và có thể nhận `PoolAcquireTimeoutException` theo connector/version.

~~~java
Mono<String> holdResponse = webClient.get()
        .uri("/hold")
        .exchangeToMono(response -> Mono.never());

Disposable first = holdResponse.subscribe();
// Chờ fake server xác nhận /hold đã đến.

StepVerifier.create(
                webClient.get()
                        .uri("/next")
                        .retrieve()
                        .bodyToMono(String.class))
        .expectError()
        .verify(Duration.ofSeconds(3));

first.dispose();

StepVerifier.create(
                webClient.get()
                        .uri("/after-cancel")
                        .retrieve()
                        .bodyToMono(String.class))
        .expectNext("recovered")
        .verify(Duration.ofSeconds(3));
~~~

Đây là pseudocode cho phần thân test; fake server phải giữ response đầu tiên chưa hoàn tất và enqueue response cho `/after-cancel`. Không assert exception class bằng tên tuyệt đối nếu Reactor Netty version khác nhau; assert cause chain là acquire timeout theo contract đã chọn.

**Điểm cần chứng minh:** sau `first.dispose()`, subscription cancel làm exchange được giải phóng, request thứ ba được cấp slot. `Mono.never()` chỉ là cách giữ callback publisher chưa complete trong test; không dùng pattern này trong production response handler.

## 17. HTTP/1.1 và HTTP/2: pool exhaustion không giống nhau

| Khía cạnh | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Đơn vị concurrency thường quan sát | Connection per active exchange | Stream trên một connection |
| Response body còn mở | Thường giữ connection lease | Giữ stream/flow-control capacity |
| Cancel giữa body | Có thể đóng/discard connection | Thường reset/cancel stream, connection vẫn dùng cho streams khác |
| Pool metric | Leased/available/pending connections | Connections + active streams/stream limits |
| Test đúng | Một connection, hai requests cạnh tranh | Một connection, stream concurrency limit/cancel |

HTTP/2 server có `SETTINGS_MAX_CONCURRENT_STREAMS` và transport có giới hạn riêng. Vì vậy, không dùng assertion “một response body chưa close thì connection count phải tăng lên hai” cho mọi protocol. Test phải biết request đang dùng HTTP/1.1 hay HTTP/2.

### 17.1. Multiplexing không loại bỏ body lifecycle

HTTP/2 cho phép nhiều streams cùng connection, nhưng body chưa consume/cancel vẫn có thể giữ:

- Một stream slot.
- Receive flow-control window.
- Pooled DataBuffers/direct memory.
- Subscriber/worker state.

Nhiều streams chậm có thể chặn progress hoặc làm flow control bị cạn dù chỉ có một socket. Close/cancel và buffer release vẫn cần thiết.

### 17.2. ALPN và test protocol

Nếu test TLS/HTTP2, xác minh protocol thực sự được negotiate. Không suy luận HTTP/2 chỉ từ URL HTTPS. Có thể assert `HttpResponse.version()` của JDK hoặc transport metadata tương ứng. Giữ một test HTTP/1.1 deterministic cho pool leases và một test HTTP/2 riêng nếu production dùng multiplexing.

## 18. Kiểm tra connection pool metrics và phục hồi sau nhiều vòng

Một snapshot `leased=0` sau một request chưa đủ chứng minh không leak. Thực hiện nhiều vòng:

~~~text
baseline: leased=0, pending=0

repeat 100 times:
  start response
  read a few bytes
  cancel/close response
  send a small follow-up request
  assert follow-up succeeds

after loop:
  wait for idle cleanup
  assert leased=0
  assert pending=0
  assert no unbounded native-memory growth
~~~

### 18.1. Các chỉ số cần quan sát

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Leased/active | Số connections/streams đang dùng | Tiến sát max lâu bất thường |
| Available/idle | Connections có thể reuse | Luôn 0 khi load cao có thể cần sizing |
| Pending | Requests chờ lease | Tăng liên tục hoặc không về 0 |
| Acquire latency | Thời gian lấy slot | p95/p99 tăng |
| Acquire timeout count | Không lấy được slot trong deadline | Spike sau deploy |
| Body read duration | Thời gian consume response | Body stream quá chậm |
| Cancellation count | Caller dừng exchange | Tăng bất thường có thể do timeout |
| Active DataBuffers/native memory | Memory ngoài heap/pooled | Leak detector/allocator pressure |
| Connection create/close rate | Churn của transport | Tăng mạnh sau early close/retry |
| Worker blocked count | Thread đang đợi network/pool | Saturation |

Tên metric phụ thuộc transport; đừng map một meter tên `active.connections` của Reactor Netty sang `leased` của Apache mà không kiểm semantics.

### 18.2. Phân biệt leak với load hợp lệ

Pool leased cao **không tự động là leak**. Trong peak load, mọi connections có thể đang phục vụ request thật. Bằng chứng leak mạnh hơn là:

- Requests đã complete/cancel nhưng leased không giảm về baseline.
- Pending không giảm dù workload đã ngừng.
- Mỗi batch request làm leased/native memory tăng thêm và không hồi phục.
- Thread dump cho thấy response reads/lease waits bị giữ sau deadline.
- Repeated test với concurrency thấp vẫn cạn pool.

## 19. Leak detection cho Netty DataBuffers

Trong môi trường test có thể bật Netty leak detector:

~~~text
-Dio.netty.leakDetection.level=paranoid
~~~

`paranoid` có overhead lớn; chỉ bật trong test/debug scope, không dùng mặc định cho production traffic. Dùng log detector như bằng chứng bổ sung, không coi “không có leak warning” là chứng minh mọi buffers được release.

### 19.1. Test buffer ownership

Một test raw `DataBuffer` nên xác định:

1. Ai nhận buffer từ decoder/connector?
2. Ai consume/read bytes?
3. Ai release sau khi write?
4. Nếu operator filter/map/drop buffer, discard hook có release không?
5. Nếu cancel/error xảy ra giữa chunks, queued buffers còn lại được xử lý thế nào?
6. Có `retain()` không? Nếu có, release matching ở đâu?

### 19.2. Không double-release

`DataBufferUtils.release(buffer)` có thể trả false nếu buffer không reference-counted hoặc đã được release; không dùng return value đó làm lý do gọi release lần hai. Khi framework/codec đã sở hữu và release buffer, ứng dụng không được release lại. Viết test ownership theo đúng overload và connector thay vì sao chép một `doOnDiscard` vào mọi pipeline.

## 20. Test shutdown: đóng client trong khi requests đang chạy

Client/connection provider thường là application-scoped resource. Khi service shutdown:

- Ngừng nhận requests mới.
- Chờ in-flight requests trong grace period nếu policy cho phép.
- Cancel/close những requests vượt deadline.
- Đóng response bodies/streams đang sở hữu.
- Dispose connection provider/client sau khi requests đã kết thúc hoặc bị cancel.
- Xác minh thread pools/event loops dừng và không còn pending acquires.

Không tạo một HttpClient/ConnectionProvider cho từng request rồi không đóng; cũng không đóng singleton shared client sau mỗi method. Ownership của resource phải theo lifecycle của application.

### 20.1. Graceful shutdown test

~~~text
1. Start server with one slow response.
2. Start client request and wait until server receives it.
3. Trigger application shutdown lifecycle.
4. Assert no new requests are accepted.
5. Wait grace deadline.
6. Assert in-flight request completes or is cancelled by policy.
7. Assert pool/provider disposed and pending=0.
8. Assert no non-daemon worker/event-loop threads remain.
~~~

Đây là lifecycle integration test; không chỉ gọi `client.close()` ở unit test rồi kết luận Spring context shutdown đúng.

## 21. Test helper: poll trạng thái pool có deadline

Không nên dùng `Thread.sleep(500)` rồi giả định một request đã vào pending queue. Dùng latch để xác nhận server nhận request và helper poll có deadline cho pool state:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import org.junit.jupiter.api.Assertions;

static void assertEventually(
        BooleanSupplier condition,
        Duration timeout,
        String description) throws InterruptedException {

    long deadline = System.nanoTime() + timeout.toNanos();
    while (System.nanoTime() < deadline) {
        if (condition.getAsBoolean()) {
            return;
        }
        TimeUnit.MILLISECONDS.sleep(10);
    }
    Assertions.fail("Timed out waiting for: " + description);
}
~~~

Helper này chỉ poll **state quan sát được**, không thay latch điều khiển server. Với race-sensitive test, dùng:

- MockWebServer `takeRequest(timeout)` để biết request đã tới.
- `CountDownLatch`/barrier để đồng bộ test threads.
- PoolStats để biết pending/leased.
- Overall test deadline để không treo CI.

Không dùng sleep dài để đoán body đã bị cancel; hãy đồng bộ theo signals có thể quan sát.

## 22. Load test nhỏ: phát hiện leak theo số vòng

Một regression test hữu ích là chạy 100–500 exchanges ở concurrency vừa phải, cố ý cancel một tỷ lệ response:

~~~text
pool max total = 4
concurrent workers = 8
iterations = 200

for each iteration:
  issue GET with slow/large body
  read first chunk
  cancel/close body
  issue follow-up GET with small body
  assert follow-up completes within deadline

after all workers finish:
  wait for idle cleanup
  assert leased == 0
  assert pending == 0
  assert no unbounded native memory growth
~~~

Chạy test với pool nhỏ để bug lộ rõ, nhưng tránh hàng nghìn requests không cần thiết khiến CI flaky. Chọn deterministic server throttling và giới hạn overall duration.

### 22.1. Đo cả success, error và cancellation

| Tỷ lệ test | Body behavior | Kết quả |
| --- | --- | --- |
| 50% | Consume body tới EOF | Success và lease release |
| 20% | HTTP 4xx/5xx, consume/close error body | Error được phân loại, lease release |
| 20% | Cancel sau chunk đầu | Cancel và lease/stream release |
| 10% | Disconnect/read timeout | Failure và cleanup |

Tỷ lệ chỉ là fixture minh họa; chọn theo workload thật. Điều quan trọng là mọi nhánh terminal đều được test, không chỉ happy path.

### 22.2. Kiểm tra recovery sau khi load dừng

Sau khi workers hoàn thành, tiếp tục gửi request nhỏ trong vài giây. Nếu pending vẫn tăng hoặc requests mới vẫn timeout, điều tra:

- Response/Entity không đóng.
- DataBuffer chưa release.
- Pool lease timeout quá dài.
- Connection bị stale/half-closed.
- DNS/TLS/remote server errors bị nhầm với pool exhaustion.
- Retry task hoặc executor còn hoạt động ngoài test scope.

## 23. Chẩn đoán pool exhaustion trong production

Khi thấy request timeout, xác định nó **chờ pool**, **chờ connect**, **chờ headers** hay **đang đọc body**.

### 23.1. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân có thể | Bằng chứng tiếp theo |
| --- | --- | --- |
| Apache leased = max, pending tăng | Responses chưa close hoặc workload vượt capacity | Thread dump, response ownership, request duration |
| Leased thấp, pending vẫn cao | Route-specific max, connection creation/TLS chậm, stale pool | Per-route stats, acquire latency |
| Pending timeout, server không nhận request | Acquire timeout trước khi gửi | Server access log/fake capture |
| Server trả 200 nhưng client không complete | Body stream chậm/decoder blocked | Body read progress, read-idle timeout |
| Reactor Netty active connections cao, pending tăng | Pool max/stream capacity hoặc body không cancel | Connection provider meters, event-loop state |
| Heap ổn, direct memory tăng | Pooled DataBuffer leak hoặc native transport pressure | Netty leak detector, direct memory metrics |
| Pool chỉ cạn sau lỗi 5xx | Error response body không consume/release | Error handler paths |
| Pool cạn sau timeout | Caller future timeout nhưng response stream vẫn mở | Resource ownership, cancellation hooks |
| Connections create/close tăng đột biến | Close sớm, server resets, idle eviction, retry churn | Transport logs, server resets |
| Một dependency cạn, dependencies khác khỏe | Per-route hot spot/slow upstream | Route stats và per-dependency bulkhead |

### 23.2. Một thứ tự điều tra thực tế

1. Xác định client engine/request factory thực tế.
2. Đọc pool stats theo total và route/host.
3. Xác định leased, available, pending và acquire latency.
4. Tìm các requests giữ response body lâu nhất.
5. Kiểm mọi nhánh success/error/timeout/cancel có close/release không.
6. Kiểm read-idle và overall deadline.
7. Kiểm retry amplification và queue size.
8. Kiểm server latency/reset/TLS/DNS để tránh chẩn đoán nhầm.
9. Chạy regression test tái tạo đúng body lifecycle.
10. Điều chỉnh pool size/bulkhead sau khi ownership và timeout đã đúng.

Tăng pool size có thể giảm triệu chứng trong peak load hợp lệ, nhưng nếu body bị leak thì chỉ trì hoãn thời điểm cạn pool và tăng số tài nguyên bị giữ.

## 24. Anti-patterns và cách sửa

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| JDK `ofInputStream` rồi không close | Response body giữ tài nguyên | try-with-resources hoặc ownership abstraction |
| Apache `CloseableHttpResponse` không close | Connection lease không được trả | try-with-resources |
| Đọc `getCode()` rồi return, bỏ entity | Response chưa hoàn tất | Consume/discard có giới hạn hoặc close |
| Dùng `ofByteArray/ofString` cho body không giới hạn | Heap/OOME | Stream handler + byte cap |
| Chỉ cancel future, quên stream đã trả | Body còn mở | Close InputStream/response handle |
| Cho rằng cancel client rollback server | Sai business outcome | Idempotency/compensation/read-after-write |
| Drain body vô hạn để reuse connection | Request bị giữ quá lâu | Cap drain; close/cancel khi vượt |
| Dùng một pool không giới hạn | Queue/resource exhaustion | Max connections + pending cap + acquire timeout |
| Chỉ tăng max pool khi pending cao | Che body leak/slow upstream | Điều tra lease lifecycle trước |
| Pending queue không có giới hạn | Memory/latency tăng không kiểm soát | Bounded pending queue và fail fast |
| Không tách acquire timeout khỏi response timeout | Khó chẩn đoán | Metrics/error types theo từng phase |
| WebClient raw DataBuffer không release | Direct memory leak | Ownership + release/doOnDiscard |
| Release DataBuffer trước khi writer đọc | Use-after-release | Release sau consume đúng boundary |
| Release DataBuffer hai lần | Reference-count corruption | Một owner chịu trách nhiệm |
| Quên cleanup buffers khi cancel | Leak khi request bị dừng | Discard/cancel hooks theo contract |
| Dùng `Mono.never()` trong production response handler | Giữ exchange/stream vô thời hạn | Chỉ dùng trong test hoặc luôn có deadline |
| Đọc ThreadLocal để biết cancel state | Scope không đáng tin qua threads | Subscription/request context rõ |
| Test chỉ assert future.isCancelled | Không chứng minh resource release | Pool stats + follow-up request |
| Test chỉ assert pending timeout | Không chứng minh pool phục hồi | Close first response rồi request C |
| Dùng sleep cố định để đồng bộ test | Flaky theo CI load | Latch, takeRequest, poll deadline |
| Test không xác minh HTTP version | Sai giả định connection/stream capacity | Assert negotiated protocol |
| Dùng một socket reuse làm tiêu chí duy nhất | Early close hợp lệ có thể loại connection | Assert lease release và next request success |
| Đóng shared client sau mỗi request | Mất pool reuse, connection churn | Client/provider application-scoped |
| Không dispose client/provider khi shutdown | Event loop/thread/resource leak | Lifecycle bean/application rõ |
| Coi leased=max luôn là leak | False positive khi peak traffic | So với concurrency, latency và post-load baseline |
| Coi không có Netty leak warning là chắc chắn sạch | Leak detector không phát hiện mọi bug | Pool/memory tests và ownership review |

### 24.1. Checklist code review

- [ ] Mỗi response body có owner được xác định?
- [ ] JDK InputStream được close trên success/error/cancel?
- [ ] Apache CloseableHttpResponse/Entity được consume hoặc close?
- [ ] RestClient exchange callback không trả stream sống ra ngoài callback?
- [ ] WebClient body publisher được consume/release đúng lifecycle?
- [ ] DataBuffer raw có release đúng một lần, gồm error/discard/cancel?
- [ ] Cancellation truyền tới transport và test được resource cleanup?
- [ ] Client cancel không bị hiểu nhầm là server rollback?
- [ ] Pool có max connections, pending queue cap và acquire timeout?
- [ ] Có connect/response/read-idle/overall deadlines phù hợp?
- [ ] Pool stats/metrics được quan sát theo route/dependency?
- [ ] Tests cover HTTP 200, 4xx/5xx, disconnect, slow body, cancel và timeout?
- [ ] Pool recovery test gửi request mới sau cleanup?
- [ ] Tests biết HTTP/1.1 hay HTTP/2 đang chạy?
- [ ] Client/provider được đóng đúng application lifecycle?

## 25. Bài thực hành: chứng minh client không làm cạn pool

**Đề bài:** xây một test suite cho Orders gọi Inventory qua HTTP client có pool giới hạn. Inventory trả response body chậm, có thể disconnect; test phải chứng minh cancellation/close trả tài nguyên và request tiếp theo vẫn được xử lý.

### 25.1. Contract của test fixture

~~~text
Inventory mock:
  GET /slow        -> 200, 1 MiB body, throttle chunks
  GET /disconnect  -> 200 headers, disconnect during body
  GET /never       -> no response
  GET /next        -> 200 "ok"

Client:
  pool max total/per route = 1 (Apache or Reactor Netty)
  pending acquire max = 2
  acquire timeout = 500 ms
  overall test deadline = 5 s
~~~

Các con số là **test fixture**, không phải production sizing. JDK HttpClient không expose pool-size setting công khai; nếu kiểm pool exhaustion với JDK, test body lifecycle/next request và dùng application bulkhead hoặc transport có pool metrics cho phần capacity.

### 25.2. Chặng A — Happy path và body release

1. Gọi `GET /next` và consume toàn body.
2. Với Apache, assert leased trở về 0 sau response close.
3. Với Reactor Netty, quan sát active/idle metrics về baseline sau exchange.
4. Gọi tiếp `GET /next` và assert thành công.
5. Lặp nhiều vòng để phát hiện leak tích lũy.

### 25.3. Chặng B — Cancel sau headers

1. Gọi `GET /slow`.
2. Chờ server ghi nhận request và client nhận 200 headers.
3. Đọc một phần body.
4. Close InputStream/response hoặc cancel reactive subscription.
5. Assert leased/pending không còn giữ slot sau deadline.
6. Gọi `GET /next` và assert thành công.
7. Ghi lại body bytes đã nhận và reason cancellation.

### 25.4. Chặng C — Pool exhaustion có kiểm soát

1. Cấu hình Apache hoặc Reactor Netty pool max=1.
2. Giữ response A chưa consume.
3. Gửi request B và chờ pending count = 1.
4. Assert B chưa tới server nếu đang chờ acquire.
5. Đóng/cancel A; B phải được lease hoặc fail đúng acquire timeout.
6. Gửi request C; assert thành công và pending=0.
7. Lặp test với acquire timeout ngắn để chứng minh fail-fast.

### 25.5. Chặng D — Disconnect và timeout

- Server disconnect giữa body: assert body incomplete, temp output cleanup, pool recovery.
- Server không gửi response: cancel exchange; assert follow-up request success.
- Slow-drip body: read-idle/overall deadline; assert cancellation và resource release.
- HTTP 500 với error body lớn: error handler không buffer vô hạn, response được release.
- TLS/connect failure: phân biệt transport error với pool acquire timeout.

### 25.6. Chặng E — Reactive buffers và cancellation

1. Stream `DataBuffer` qua WebClient.
2. Release buffers sau khi consume/write.
3. Cancel giữa stream và cấu hình discard cleanup.
4. Bật Netty leak detector trong test.
5. Chạy nhiều subscriptions đồng thời với pool max nhỏ.
6. Assert follow-up request thành công và provider dispose sạch.
7. Không double-release hoặc retain không có release matching.

### 25.7. Báo cáo kết quả

| Test | Expected | Observed | PASS/FAIL |
| --- | --- | --- | --- |
| Full body success | Body consumed, lease released | *(điền)* | *(điền)* |
| Error response | Body bounded/closed | *(điền)* | *(điền)* |
| Cancel before headers | Exchange cancelled best-effort | *(điền)* | *(điền)* |
| Cancel after headers | Body/stream released | *(điền)* | *(điền)* |
| Disconnect during body | Incomplete result, cleanup | *(điền)* | *(điền)* |
| Pool max=1, hold A | Leased=1 | *(điền)* | *(điền)* |
| Request B while A held | Pending=1 or acquire timeout | *(điền)* | *(điền)* |
| Close A | Pending/leased recovers | *(điền)* | *(điền)* |
| Request C after close | HTTP success | *(điền)* | *(điền)* |
| 100 cancellation loops | No monotonic lease/buffer growth | *(điền)* | *(điền)* |
| Reactor DataBuffer cancel | No leak warning, provider recovers | *(điền)* | *(điền)* |
| Shutdown in-flight request | Graceful complete/cancel | *(điền)* | *(điền)* |

### 25.8. Tiêu chí nghiệm thu

- Tất cả response paths có consume/close/release rõ.
- Cancellation trước và sau response headers đều được kiểm thử.
- Một pool có giới hạn thực sự bị đưa vào trạng thái pending bằng test deterministic.
- Sau close/cancel, pending/leased trở về baseline hoặc connection bị loại có kiểm soát và pool tạo connection thay thế.
- Follow-up request thành công sau khi tài nguyên được release.
- Có test cho disconnect/slow body/read timeout và lỗi HTTP.
- Không có buffer ownership ambiguity hoặc double-release.
- Pool acquire timeout/pending queue được giới hạn.
- Test không giả định JDK HttpClient expose pool-size/metrics public.
- Không diễn giải cancellation thành rollback business operation.

**Kết quả cần chứng minh:** không chỉ request đầu tiên bị cancel, mà **client vẫn khỏe sau cancellation** — không còn lease/pending/buffer bị giữ vô hạn và request tiếp theo hoàn tất trong deadline.

## 26. Câu hỏi tự kiểm tra

1. Vì sao HTTP 200 không chứng minh response body đã được giải phóng?
2. Phân biệt consume, close, cancel, release và drain/discard.
3. Trong HTTP/1.1, response body chưa đọc hết có thể ảnh hưởng connection lease ra sao?
4. Trong HTTP/2, một body chưa cancel có thể giữ tài nguyên nào dù socket vẫn multiplex?
5. Vì sao connection count không tương đương concurrent request capacity?
6. Vì sao close body sớm không bảo đảm transport reuse chính TCP socket đó?
7. Client cancellation có thể dừng những phần nào và không bảo đảm điều gì ở server?
8. Vì sao cancel request không rollback một payment đã commit?
9. Pool acquire timeout khác connect timeout thế nào?
10. Response/header timeout khác read-idle timeout ra sao?
11. Overall deadline bảo vệ điều gì khi nhiều timeout riêng cộng dồn?
12. Vì sao pending queue cần giới hạn số lượng?
13. JDK `BodyHandlers.ofInputStream` trả body ở thời điểm nào?
14. Ai chịu trách nhiệm close InputStream của JDK HttpClient?
15. Vì sao `ofString`/`ofByteArray` không phù hợp body không giới hạn?
16. `sendAsync().cancel(true)` có bảo đảm server ngừng xử lý request không?
17. Nếu future đã hoàn tất và response body là InputStream còn mở, caller phải làm gì?
18. JDK HttpClient có public API cấu hình max total/per-route pool connections không?
19. Vì sao không nên viết test JDK HttpClient giả định maxConnections=1?
20. Apache `CloseableHttpResponse` cần được quản lý như thế nào?
21. `EntityUtils.toString` có phù hợp file lớn/response không tin cậy không?
22. PoolStats `leased`, `available`, `pending` và `max` biểu thị gì?
23. Vì sao cần xem pool stats theo route thay vì chỉ tổng pool?
24. `ConnectionRequestTimeout` khác response timeout thế nào?
25. Trong Spring RestClient `exchange()`, vì sao không return InputStream ra ngoài callback?
26. Spring WebClient `exchangeToMono`/`exchangeToFlux` xử lý body chưa consume sau callback thế nào?
27. Khi dùng `DataBufferUtils.write` tới OutputStream, ai release DataBuffers theo contract?
28. Vì sao release DataBuffer quá sớm có thể gây use-after-release?
29. Vì sao retain DataBuffer phải có release matching?
30. `doOnDiscard` giúp xử lý trường hợp nào trong reactive pipeline?
31. `Disposable.dispose()` của Reactor chứng minh điều gì và chưa chứng minh điều gì?
32. Vì sao một pool max=1 giúp test pool exhaustion deterministic?
33. Tại sao test cần giữ response A mở trước khi gửi request B?
34. Sau khi close A, tiêu chí đúng cho B/C là gì?
35. Vì sao không bắt buộc request C phải reuse cùng TCP socket?
36. Trong HTTP/2, cancellation một stream khác gì đóng cả connection?
37. Vì sao phải assert negotiated HTTP version trong test multiplexing?
38. Khi server disconnect giữa body, response có thể đã có status 200 nhưng business operation vẫn fail như thế nào?
39. Vì sao leased=1 khi body đang được gửi chậm chưa đủ chứng minh pool leak?
40. Những metric nào giúp phân biệt pool exhaustion với server latency?
41. Netty leak detector ở mức `paranoid` phù hợp môi trường nào?
42. Vì sao không có leak warning không chứng minh buffer lifecycle hoàn toàn đúng?
43. Làm sao phân biệt connection leak với peak load hợp lệ?
44. Vì sao tăng pool size có thể chỉ trì hoãn pool exhaustion do body leak?
45. Khi client shutdown, thứ tự dừng nhận request, chờ in-flight và dispose provider nên ra sao?
46. Vì sao không tạo một shared HttpClient/ConnectionProvider mới cho mỗi request?
47. Test cancellation cần kiểm tra những gì ngoài `future.isCancelled()` hoặc `subscription.isDisposed()`?
48. Vì sao cần follow-up request sau mỗi cancellation/timeout test?
49. Một test pending acquire timeout cần kiểm tra pool recovery thế nào?
50. Làm sao chứng minh một client không còn giữ leases, pending waiters hoặc buffers sau 100 vòng cancel?
51. Khi nào nên drain error body và khi nào nên close/cancel ngay?
52. Vì sao drain một body không giới hạn có thể nguy hiểm hơn việc discard connection?
53. Tại sao test phải dùng latch/observable signals thay vì sleep cố định?
54. Pool exhaustion ở một dependency có thể ảnh hưởng những dependency khác như thế nào?
55. Vì sao metrics names giữa Apache và Reactor Netty không thể được coi là cùng semantics?

## 27. Tài liệu tham khảo chính thức

- [JDK 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): các body handlers, gồm `ofInputStream`, `ofString` và `ofByteArray`.
- [JDK 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): status, headers, response body và HTTP protocol version.
- [JDK 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): send/sendAsync, cancellation và client lifecycle.
- [Apache HttpClient 5 — PoolingHttpClientConnectionManager](https://hc.apache.org/httpcomponents-client-5.3.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/io/PoolingHttpClientConnectionManager.html): pool total/per-route limits và pool statistics.
- [Apache HttpClient 5 — PoolStats](https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/pool/PoolStats.html): leased, available, pending và max.
- [Apache HttpClient 5 — RequestConfig](https://hc.apache.org/httpcomponents-client-5.3.x/current/httpclient5/apidocs/org/apache/hc/client5/http/config/RequestConfig.html): connection-request/connect/response timeout configuration.
- [Apache HttpClient 5 — EntityUtils](https://hc.apache.org/httpcomponents-core-5.3.x/current/httpcore5/apidocs/org/apache/hc/core5/http/io/entity/EntityUtils.html): consume và chuyển đổi entity; chú ý body size/stream lifecycle.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient retrieve/exchange và response lifecycle.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive response body, exchangeToMono/exchangeToFlux và cancellation.
- [Spring Framework — DataBufferUtils Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html): write/release/join/takeUntilByteCount và buffer lifecycle.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html): pooled DataBuffer ownership, release và memory considerations.
- [Reactor Netty — Connection Provider](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pool configuration, pending acquire, timeout và metrics.
- [Reactor Core — Cancellation](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html): subscription/disposable lifecycle và cancel.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): deterministic verification cho reactive publishers.
- [OkHttp MockWebServer](https://square.github.io/okhttp/4.x/mockwebserver/okhttp3.mockwebserver/): fake HTTP server, delayed/chunked bodies và socket fault policies.
- [Netty — Resource Leak Detection](https://netty.io/wiki/reference-counted-objects.html): reference-counted buffers và leak detection.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP response semantics, message bodies và protocol behavior.

**Kết luận:** Cancellation chỉ an toàn khi nó kết thúc đúng lifecycle ở phía client: response body được consume hoặc close, stream được cancel, DataBuffers được release và connection lease/pending waiter được trả theo contract của transport. Pool exhaustion phải được kiểm thử bằng cách **giữ một response có kiểm soát, tạo request chờ, giải phóng response rồi chứng minh request tiếp theo thành công**. Dùng metrics để phân biệt leased, pending, acquire latency, body duration và cancellation; đặt pool/pending limits cùng timeout hữu hạn. JDK HttpClient không expose pool-size controls công khai như Apache/ Reactor Netty, nên chọn test phù hợp transport. Quan trọng nhất, test phải chứng minh client phục hồi sau success, error, timeout và cancel — không chỉ chứng minh caller đã nhận tín hiệu cancellation.
