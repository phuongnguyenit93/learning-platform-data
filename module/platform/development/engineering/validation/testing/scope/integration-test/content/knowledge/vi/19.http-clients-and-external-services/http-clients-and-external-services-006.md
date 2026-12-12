# Connection timeout, response timeout và phản hồi không hoàn chỉnh

> **Chương:** HTTP client và dịch vụ ngoài  
> **Phạm vi module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài; thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để có bộ test ổn định trong CI.

## 1. Mục tiêu học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **DNS resolution**, đợi connection pool, **TCP connection timeout**, **TLS handshake timeout**, **response timeout**, read-idle timeout và **deadline tổng** của một HTTP exchange.
2. Phân biệt **HTTP error response** (ví dụ 429, 503, 504) với **transport failure** (connection refused, connection timeout, broken connection, timeout khi nhận body).
3. Nhận diện một phản hồi **không hoàn chỉnh**: đã có status/headers nhưng body thiếu byte, chunked response không đóng đúng, JSON bị cắt, hoặc stream dừng bất thường.
4. Viết integration test sử dụng JUnit Jupiter, Spring WebClient/Reactor Netty và HTTP stub chạy **socket thật**, kiểm tra cả request và tín hiệu lỗi, không chỉ mock method Java.
5. Thiết kế timeout budget, retry, idempotency, fallback và circuit breaker để không nhân đôi side effect khi kết quả remote operation chưa rõ.
6. Kiểm tra luồng API → HTTP dependency → service → PostgreSQL Testcontainers, xác minh transaction/fixture và kết quả **đã commit** sau lỗi.
7. Chẩn đoán lỗi mạng trên CI bằng request ID, mốc thời gian, nguyên nhân gốc, connection pool metrics và timeout có giới hạn.

## 2. Tình huống xuyên suốt: đặt hàng cần báo giá từ dịch vụ ngoài

Ứng dụng nhận `POST /orders`. Trước khi lưu đơn, service cần gọi Pricing Provider:

~~~http
GET /prices/BOOK-73?currency=USD
Accept: application/json
X-Correlation-Id: it-...
~~~

Phản hồi hợp lệ dự kiến:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","priceMinorUnits":1995,"currency":"USD","version":12}
~~~

*Lưu ý:* phản hồi minh họa lược bỏ header framing. Khi triển khai test thật phải để HTTP server tính `Content-Length` phù hợp, dùng chunked framing đúng giao thức, hoặc cơ chế đóng connection hợp lệ theo phiên bản HTTP. Test phản hồi bị cắt ở phần sau cố ý làm dữ liệu nhận không khớp framing.

Sau khi nhận giá, ứng dụng kiểm tra hợp đồng và ghi `orders` + `outbox_events` trong một PostgreSQL transaction. Ba dạng sự cố dễ bị nhầm:

- Pricing Provider chưa nhận được kết nối TCP và hết thời hạn **connect**.
- Kết nối đã thành công nhưng server chậm gửi status/headers hoặc body; client hết thời hạn **response/read**.
- Server gửi `HTTP 200` và một phần JSON, rồi đóng kết nối giữa chừng; phản hồi **không hoàn chỉnh** dù status là thành công.

Mỗi trường hợp có hậu quả khác nhau đối với log, loại exception, retry và khả năng remote system đã thực hiện side effect.

~~~mermaid
flowchart LR
    User[HTTP client] --> API[Order API]
    API --> O[Order coordinator]
    O --> H[HTTP Pricing Client]
    H -->|TCP/TLS/HTTP| P[Pricing Provider hoặc stub]
    O --> W[Transactional order writer]
    W --> DB[(PostgreSQL)]
    W --> OB[(Outbox)]
    OB --> K[Publisher / Kafka]
~~~

**Ranh giới bài học:** HTTP stub thay thế Pricing Provider nhưng sử dụng server socket và HTTP protocol thật. PostgreSQL Testcontainers được giữ thật khi cần kiểm chứng tác động dữ liệu. Test này **không tự chứng minh** Kafka consumer đã xử lý event, trừ khi broker/consumer nằm trong một test riêng có oracle tương ứng.

## 3. Timeline thực tế của một request HTTP

Một request có nhiều mốc chờ khác nhau:

~~~mermaid
flowchart LR
    A[Request bắt đầu] --> B[Pool acquire]
    B --> C[DNS lookup]
    C --> D[TCP connect]
    D --> E[TLS handshake nếu HTTPS]
    E --> F[Write request]
    F --> G[Wait status + headers]
    G --> H[Read body chunks]
    H --> I[Decode + validate]
    I --> J[Complete publisher]
~~~

Thứ tự nội bộ có thể thay đổi theo client, connection reuse và proxy. Ví dụ một connection đã keep-alive trong pool **không cần TCP connect mới**, nên connect timeout có thể không chạy trên request đó. Với HTTP/2, nhiều stream có thể chia sẻ một TCP/TLS connection. Không diễn giải một timeout property như đồng hồ bao phủ mọi bước khi tài liệu client không nói như vậy.

| Giai đoạn | Chờ điều gì? | Timeout hoặc lỗi thường gặp | Điều không thể suy luận |
|---|---|---|---|
| Pool acquire | Lấy connection khả dụng từ pool | Pending acquire timeout / quá giới hạn pool | Không phải TCP connect timeout |
| DNS | Resolve hostname thành IP | DNS lookup timeout, `UnknownHostException`, DNS failure | Không chắc TCP SYN đã được gửi |
| TCP connect | Hoàn tất bắt tay TCP đến địa chỉ/port | Connect timeout, refused, unreachable | Chưa có nghĩa TLS/HTTP hoạt động |
| TLS handshake | Thương lượng TLS, kiểm tra certificate | TLS handshake timeout/certificate error | Không phải HTTP response 4xx/5xx |
| Request write | Gửi headers/body đi | Write timeout, broken pipe, reset | Không biết server đã xử lý bao nhiêu byte |
| First response | Nhận status và headers | Response/first-byte timeout tùy client | Không chắc request chưa được server xử lý |
| Response body | Đọc phần thân, nhiều chunk | Read-idle timeout, premature close, decode failure | `200` không bảo đảm JSON đầy đủ |
| Tổng request | Toàn bộ exchange trong ngân sách | Overall deadline/`Mono.timeout` | Không tự hủy side effect đã xảy ra ở remote |

### 3.1. Định nghĩa timeout phải gắn với thư viện và version

Trong Spring WebClient sử dụng Reactor Netty:

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` cấu hình timeout của thao tác **TCP connection establishment** trong Netty, không tự bao trùm DNS, pool acquire, TLS handshake và đọc body.
- `HttpClient.responseTimeout(Duration)` cấu hình giới hạn khi **đọc response**, được Reactor Netty áp dụng dưới dạng timeout đọc trên response I/O. Nó không nên bị trình bày như **deadline tuyệt đối** cho tất cả request có body rất dài hoặc được trickle từng chunk.
- `ConnectionProvider` có chính sách số connection và pending acquire timeout riêng.
- Một timeout tổng bổ sung như Reactor `Mono.timeout(Duration)` bao phủ subscription tới lúc publisher phát tín hiệu theo vị trí operator, nhưng **không thay cho** các socket timeouts hoặc bảo đảm hủy công việc phía server.

Với `RestClient`, `RestTemplate`, JDK `HttpClient`, Apache HttpClient hoặc OkHttp, tên/semantics của connect, read, response, call, request và pool timeouts có khác nhau. Khi cấu hình thật, phải xem **HTTP client implementation đang được Spring dùng** và API đúng version. Không copy một cấu hình của WebClient sang RestClient rồi cho rằng thời gian chờ giống nhau.

### 3.2. Timeout không phải HTTP status

~~~text
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
...
~~~

Đây là **một response HTTP hoàn chỉnh** do gateway trả; WebClient `retrieve()` thường ánh xạ 4xx/5xx thành `WebClientResponseException` (nếu không tùy biến `onStatus`). Nó khác với việc client **không nhận được status line** vì TCP connect hoặc response timed out.

Một test có `server.enqueue(HTTP 504)` kiểm tra xử lý **HTTP 504**, không chứng minh `connectTimeout`, `responseTimeout` hoặc socket cancellation đúng. Phải có case riêng.

## 4. Ba kiểu phản hồi không hoàn chỉnh

Một status thành công không có nghĩa payload hoàn chỉnh.

### 4.1. `Content-Length` khai báo lớn hơn dữ liệu thực nhận

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120

{"sku":"BOOK-73","priceMinorUnits":1995}
[server đóng socket trước khi gửi đủ 120 byte]
~~~

Client hiểu rằng còn byte phải đọc nhưng connection đã đóng. Một HTTP client tuân thủ framing có thể báo premature close hoặc lỗi đọc. **Không được** chuyển lỗi này thành `QuoteResponse` thành công chỉ vì JSON phần đầu trông có vẻ hợp lệ.

### 4.2. Chunked response bị mất chunk cuối

~~~text
HTTP/1.1 200 OK
Transfer-Encoding: chunked

... một số chunk hợp lệ ...
[connection ngắt trước chunk kết thúc 0]
~~~

Với HTTP/1.1 chunked, marker kết thúc là một phần framing. Nếu server đóng trước khi stream hoàn chỉnh, client có thể báo lỗi transport/protocol. Kiểu lỗi và thời điểm exception phụ thuộc decoder và cách consumer đọc stream.

### 4.3. Body đủ theo framing nhưng JSON không hợp lệ

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"BOOK-73","priceMinorUnits":
~~~

Ở đây response có thể **hoàn tất hợp lệ theo framing** nhưng body không parse được. Đây là **decode/schema failure**, không nhất thiết là socket close bất thường. Test cần phân biệt:

| Dạng lỗi | Tầng phát hiện | Oracle phù hợp |
|---|---|---|
| Socket đóng sớm, chưa đủ bytes | HTTP transport/framing | Request không được coi thành công; lỗi có nguyên nhân network/close |
| Chunked stream thiếu terminator | HTTP parser/transport | Pipeline báo lỗi, không trả object đã hoàn tất |
| JSON bị cắt nhưng framing kết thúc | JSON decoder | Không deserialize thành domain hợp lệ |
| JSON cú pháp đúng nhưng thiếu `currency` | Contract validation | Từ chối payload thiếu field bắt buộc |
| JSON cú pháp đúng nhưng `priceMinorUnits = -1` | Domain validation | Từ chối semantic invalid data |
| Response stream dài không bao giờ kết thúc | Read-idle hoặc overall deadline | Không treo vô hạn |

### 4.4. `204 No Content` là một hợp đồng khác

Một `204` có body rỗng **không phải truncated JSON** nếu endpoint cho phép `204`. Ngược lại, nếu Pricing API bắt buộc `200 + QuoteResponse`, trả `200` với body rỗng phải được phân loại theo contract, không mặc định là giá bằng 0. Test cần viết rõ expected status/body cho từng endpoint.

**Điểm phân biệt quan trọng:** khi không có `Content-Length` và không có chunked framing, một số HTTP/1.1 response cũ dùng connection close để kết thúc body hợp lệ. Không được suy rằng “server đóng socket” lúc nào cũng là lỗi; phải xét framing và protocol thực tế.

## 5. Hợp đồng của Pricing Client và quyết định lỗi nghiệp vụ

Giả định service cần một báo giá đã kiểm chứng:

~~~json
{
  "sku": "BOOK-73",
  "priceMinorUnits": 1995,
  "currency": "USD",
  "version": 12
}
~~~

Các bất biến tối thiểu:

- SKU của response phải trùng SKU được yêu cầu; không dùng quote của sản phẩm khác.
- `priceMinorUnits` là số nguyên không âm; currency là mã được hỗ trợ và còn nguyên ý nghĩa.
- `version` được dùng theo hợp đồng giá; thiếu trường bắt buộc không được coi là version 0.
- `200` chỉ được coi là thành công **sau khi đọc đủ body, deserialize và validate xong**.
- Khi client không có báo giá đáng tin cậy, luồng tạo order không được tự chọn giá 0 hoặc dùng một DTO nhận được từ body chưa đầy đủ.
- Nếu service có thể fallback sang cache báo giá đã được chấp thuận, giới hạn tuổi/version và việc dùng fallback phải được công bố, không làm âm thầm.

### 5.1. Mẫu phân loại kết quả

| Outcome | Ví dụ | Hành động ứng dụng có thể chọn |
|---|---|---|
| **Success** | `200` + quote hợp lệ | Tạo order với quote/version đã kiểm chứng |
| **Business not found** | `404` cho SKU không tồn tại | Ánh xạ lỗi nghiệp vụ theo API contract |
| **Remote rate limit** | `429` + `Retry-After` hợp lệ | Retry có ngân sách hoặc báo tạm thời không sẵn sàng |
| **Remote unavailable** | `503`/`502`/`504` | Retry nếu an toàn, circuit breaker/fallback |
| **Transport error** | Connect/read timeout/reset | Kết quả remote có thể chưa rõ; không tự suy luận chưa xử lý |
| **Invalid contract** | `200` nhưng JSON sai/thiếu field | Reject/quarantine, cảnh báo provider mismatch |
| **Partial response** | `200` headers, body bị cắt | Không tạo báo giá thành công; quan sát lỗi transport |

Để kiểm tra đúng, mỗi hàng cần một test/fault injection cụ thể. Không gom tất cả thành `catch (Exception) { return defaultPrice; }` khiến API báo thành công với giá tùy ý.

## 6. Mô hình điều phối giữ transaction PostgreSQL ngắn

Giữ database transaction mở trong lúc chờ HTTP dependency hàng giây có thể khóa row, chiếm connection và làm giảm throughput. Với bài toán báo giá, một hướng thiết kế là:

~~~mermaid
sequenceDiagram
    participant C as Checkout API
    participant G as Pricing Gateway
    participant S as OrderWriter @Transactional
    participant DB as PostgreSQL
    C->>G: Fetch + validate Quote
    G-->>C: Complete validated quote
    C->>S: Persist quote + order + outbox
    S->>DB: BEGIN
    S->>DB: INSERT order + outbox
    S->>DB: COMMIT
    S-->>C: Committed order
~~~

Nếu Pricing Gateway timeout/truncated body trước khi writer được gọi, **không có transaction tạo đơn nào được bắt đầu**. Khi writer bắt đầu, order + outbox cần dùng **một physical DB transaction**; lỗi insert phải rollback cả hai.

**Giới hạn:** không phải mọi workflow đều tách được HTTP ra trước transaction; đôi khi cần kiểm tra tồn kho và quote cùng những điều kiện khác. Trong mọi trường hợp, một PostgreSQL transaction **không tự rollback** tác dụng đã xảy ra ở Pricing Provider, Payment Gateway hoặc Kafka.

### 6.1. Idempotency key không phải correlation ID

`X-Correlation-Id` giúp trace một chuỗi request. `Idempotency-Key` giúp remote endpoint nhận diện **cùng một ý định ghi** khi caller retry. Hai giá trị có thể liên quan nhưng không nên tráo lẫn:

- GET quote thuần thường không tạo side effect đáng kể, có thể retry theo chính sách HTTP/provider.
- POST charge/payment có thể đã commit ở remote dù caller bị response timeout.
- Khi retry POST, cần provider hỗ trợ idempotency key hoặc một cơ chế reconcile/lookup trạng thái trước khi tạo side effect mới.

**Không có response ≠ không có side effect.** Đây là nguyên tắc phải được kiểm chứng khi thiết kế retry sau response timeout hoặc connection reset.

## 7. Cấu hình WebClient có timeout theo từng tầng

Ví dụ dưới đây sử dụng Spring WebClient với **Reactor Netty**. Nó phù hợp cho ứng dụng Spring Boot có `spring-boot-starter-webflux` (hoặc dependency WebClient + Reactor Netty tương đương), dù API bên ngoài có thể là Spring MVC imperative.

### 7.1. Khởi tạo client rõ connect và response budget

~~~java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

public final class PricingHttpClientFactory {

    private PricingHttpClientFactory() {}

    public static WebClient create(String baseUrl) {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
            .responseTimeout(Duration.ofMillis(900));

        return WebClient.builder()
            .baseUrl(baseUrl)
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
~~~

Giá trị **500 ms** và **900 ms** là ví dụ để minh họa các clock khác nhau, **không phải SLA mặc định**. Production cần xác định timeout theo phân phối latency, service-level objective, số hop mạng, môi trường deployment và ngân sách request tổng.

Nếu cần giới hạn connection pool:

~~~java
import java.time.Duration;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider = ConnectionProvider.builder("pricing-http")
    .maxConnections(40)
    .pendingAcquireTimeout(Duration.ofMillis(250))
    .build();

HttpClient netty = HttpClient.create(provider)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
    .responseTimeout(Duration.ofMillis(900));
~~~

`pendingAcquireTimeout` bảo vệ thời gian chờ trong pool, **không** phải connect timeout. Khi tạo custom `ConnectionProvider` trong ứng dụng, phải quản lý vòng đời/`dispose()` khi context đóng, tránh leak event loops/connections. Các giới hạn pool và retry nên được đặt theo **từng dependency**, không dùng một pool quá nhỏ chia cho tất cả provider có SLA khác nhau.

### 7.2. TLS và DNS cần ngân sách riêng

Với HTTPS, TLS handshake diễn ra **sau** TCP connect. Một TCP connection thành công không chứng minh TLS certificate, truststore, SNI hoặc handshake đã thành công. Reactor Netty có SSL provider configuration riêng để đặt handshake timeout nếu cần; cách tạo `SslProvider`/`secure(...)` phụ thuộc API version.

DNS lookup cũng không nhất thiết chịu `CONNECT_TIMEOUT_MILLIS`. Khi hostname resolution bị chậm, cần resolver configuration/deadline tổng và observability thích hợp. Một test đến `127.0.0.1` loại bỏ DNS, nên **không** dùng nó để tuyên bố DNS timeout policy đã được kiểm chứng.

### 7.3. Deadline tổng để chống phản hồi “nhỏ giọt”

~~~java
Mono<PriceQuote> quote = pricingGateway.fetchQuote(sku, correlationId)
    .timeout(Duration.ofSeconds(3));
~~~

`Mono.timeout` ở đây bảo đảm publisher phải phát tín hiệu trước hạn theo vị trí operator. Với `Mono<PriceQuote>` được tạo từ **toàn bộ JSON response body**, tín hiệu thành công chỉ xuất hiện sau khi body được decode. Nhưng nếu pipeline trả một item sớm rồi sau đó vẫn chờ completion, `Mono.timeout` không nên được giả định là đồng hồ cho các hoạt động xảy ra **sau item đầu**; cần kiểm tra đúng cấu trúc publisher/cancellation.

**Tổng ngân sách** là một deadline cho cả operation, không phải đơn giản cộng từng timeout. Ví dụ user-facing request chỉ có 2 giây thì không thể đặt response timeout 5 giây và retry ba lần không giới hạn rồi mong toàn hệ thống đáp ứng SLA.

## 8. PricingGateway: chỉ trả quote khi body hoàn chỉnh và hợp lệ

### 8.1. DTO và kiểm tra hợp đồng

~~~java
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record PriceQuote(
    String sku,
    Long priceMinorUnits,
    String currency,
    Integer version
) {}

public final class InvalidPricingResponseException
        extends RuntimeException {
    public InvalidPricingResponseException(String message) {
        super(message);
    }
}
~~~

Các field là boxed `Long`/`Integer` để payload **thiếu field** không âm thầm biến thành `0`. Ví dụ chọn cho phép unknown field để minh họa forward-compatible schema; việc chấp nhận unknown field phải theo contract thực, không phải lúc nào cũng an toàn. Nếu provider đổi ý nghĩa `priceMinorUnits` nhưng giữ JSON number, parser vẫn đọc được; validation và version/contract tests phải phát hiện.

### 8.2. Gateway sử dụng HTTP protocol thật

~~~java
import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PricingGateway {
    private final WebClient client;

    public PricingGateway(WebClient client) {
        this.client = client;
    }

    public Mono<PriceQuote> fetchQuote(
            String sku, String correlationId) {
        return client.get()
            .uri(uri -> uri
                .path("/prices/{sku}")
                .queryParam("currency", "USD")
                .build(sku))
            .accept(MediaType.APPLICATION_JSON)
            .header("X-Correlation-Id", correlationId)
            .retrieve()
            .bodyToMono(PriceQuote.class)
            .switchIfEmpty(Mono.error(
                new InvalidPricingResponseException(
                    "Pricing response body is empty")))
            .map(body -> validate(body, sku))
            // Tổng timeout theo contract gateway.
            .timeout(Duration.ofSeconds(3));
    }

    private static PriceQuote validate(PriceQuote quote, String sku) {
        if (quote == null ||
            !sku.equals(quote.sku()) ||
            quote.priceMinorUnits() == null ||
            quote.priceMinorUnits() < 0 ||
            !"USD".equals(quote.currency()) ||
            quote.version() == null ||
            quote.version() <= 0) {
            throw new InvalidPricingResponseException(
                "Invalid pricing contract for requested SKU");
        }
        return quote;
    }
}
~~~

**Vì sao không đặt `onErrorResume(error -> Mono.just(defaultQuote))`?** Một socket timeout hoặc JSON decode failure không cung cấp chứng cứ rằng giá của sản phẩm bằng 0 hoặc quote cũ còn hợp lệ. Mọi fallback phải có source, tuổi dữ liệu, currency, version và policy được xác định; dùng mặc định tùy ý có thể tạo đơn sai tiền.

**Vì sao không tự `subscribe()` trong gateway?** Gateway cần trả publisher để caller/test có thể quan sát `onNext`, `onComplete` hoặc `onError`. Detached subscription làm tách lifetime/exception khỏi request và gây khó bảo đảm transaction boundary.

### 8.3. Phân biệt các exception thường gặp

Với `retrieve()`, một **HTTP 503 hoàn chỉnh** thường trở thành `WebClientResponseException`, có thể đọc status và body lỗi. Lỗi trước khi có response hoàn chỉnh có thể được bọc bởi `WebClientRequestException`; bên dưới là `ConnectTimeoutException`, `ReadTimeoutException`, `PrematureCloseException`, SSL hoặc I/O error tùy phiên bản và lúc phát sinh.

`Mono.timeout` tự phát `TimeoutException` của Reactor/Java khi deadline hết, có thể khác exception do Netty read timeout. Còn JSON decode có thể phát `DecodingException` hoặc exception wrapper từ codec.

**Đừng đặt test bằng cách so sánh chuỗi exception message** hoặc nhất quyết tên exception Netty của một phiên bản, nếu mục tiêu nghiệp vụ chỉ yêu cầu phân loại `PRICING_UNAVAILABLE`. Với phép kiểm infrastructure riêng, mới cần assert nguyên nhân được giữ trong cause chain và khớp phase.

## 9. HTTP stub chạy socket thật với MockWebServer

MockWebServer của OkHttp là một lựa chọn đơn giản cho **consumer integration test**: server chấp nhận kết nối TCP thật, đọc request HTTP thật và có thể điều khiển status, header delay, body delay hoặc đóng socket bất thường.

Dependency Gradle minh họa:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver'
}
~~~

Version của MockWebServer, Kotlin/OkHttp và API `MockResponse`/`SocketPolicy` cần được đồng bộ bằng dependency management. Ví dụ sau chọn **API MockWebServer 4.x ở package `okhttp3.mockwebserver`**; bản mới có thể thay package hoặc API. Mục tiêu chính là cách thiết kế fault injection, không phải cố tái sử dụng source byte-for-byte giữa mọi major version.

### 9.1. Dựng gateway trong JUnit test thread

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class PricingGatewayHttpIT {
    private MockWebServer provider;
    private PricingGateway gateway;

    @BeforeEach
    void startProvider() throws IOException {
        provider = new MockWebServer();
        provider.start();
        gateway = new PricingGateway(
            PricingHttpClientFactory.create(
                provider.url("/").toString()));
    }

    @AfterEach
    void stopProvider() throws IOException {
        provider.shutdown();
    }

    // Các @Test được minh họa ở những phần tiếp theo.
}
~~~

Việc tạo gateway trực tiếp ở ví dụ nhỏ này **không kiểm chứng Spring DI/proxy**, nhưng có **WebClient, TCP socket, HTTP response/framing và Jackson decoding thật**. Để kiểm tra cùng gateway khi Spring inject và transaction đi qua application, dùng `@SpringBootTest` ở phần sau. Không gọi test này là full application integration nếu controller/service/repository chưa được khởi tạo.

### 9.2. HTTP thành công: oracle cho request và payload

~~~java
@Test
void completeResponseIsDecodedAndValidated() throws Exception {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-corr-1"))
        .assertNext(quote -> {
            assertThat(quote.sku()).isEqualTo("BOOK-73");
            assertThat(quote.priceMinorUnits()).isEqualTo(1995L);
            assertThat(quote.currency()).isEqualTo("USD");
            assertThat(quote.version()).isEqualTo(12);
        })
        .verifyComplete();

    RecordedRequest request =
        provider.takeRequest(2, TimeUnit.SECONDS);
    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getPath())
        .isEqualTo("/prices/BOOK-73?currency=USD");
    assertThat(request.getHeader("X-Correlation-Id"))
        .isEqualTo("it-corr-1");
}
~~~

Để dùng đoạn `@Test` trên trong `PricingGatewayHttpIT`, cần imports `MockResponse`, `StepVerifier`, `assertThat` và những class JUnit/HTTP đã nêu. Nếu thêm error mapping riêng, hãy kiểm tra cả các header bắt buộc của provider, body size limit và status contract.

### 9.3. Assertion kết quả phải chờ publisher hoàn tất

Với WebClient/reactive, chỉ tạo `Mono<PriceQuote>` **không gửi request**. `StepVerifier.verifyComplete()` subscribe và quan sát completion. Không chỉ:

~~~java
Mono<PriceQuote> pending =
    gateway.fetchQuote("BOOK-73", "it-corr");
assertThat(pending).isNotNull(); // KHÔNG chứng minh HTTP đã chạy.
~~~

Với REST client imperative (`RestClient`/`RestTemplate`), lời gọi thường thực thi tại thời điểm method, nhưng vẫn phải đọc response body đầy đủ và kiểm tra status/contract. Cách xác định timeout không thể chỉ dựa vào tên hàm API; phải theo implementation.

## 10. JUnit: connection đã có nhưng server chậm gửi phản hồi

Trong `PricingGatewayHttpIT`, mô phỏng server nhận request, sau đó trì hoãn gửi status/headers lâu hơn response timeout của Reactor Netty:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.test.StepVerifier;

@Test
void headersArriveTooLateSoGatewayFails() throws Exception {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(2, TimeUnit.SECONDS)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-delay-headers"))
        .expectErrorSatisfies(error -> {
            // Không có HTTP status hợp lệ trước khi timeout.
            assertThat(error).isNotNull();
            assertThat(error)
                .isNotInstanceOf(WebClientResponseException.class);
        })
        .verify(Duration.ofSeconds(5));

    var req = provider.takeRequest(2, TimeUnit.SECONDS);
    assertThat(req).isNotNull();
    assertThat(req.getPath())
        .isEqualTo("/prices/BOOK-73?currency=USD");
}
~~~

Điểm chứng minh:

1. MockWebServer đã nhận HTTP request qua **socket TCP thật**.
2. Kết nối đã được thiết lập; sự chậm trễ ở **response headers**, không phải connect.
3. Publisher phát lỗi thay vì tự biến thành một `PriceQuote` thành công.
4. Test có deadline hữu hạn; không cần `Thread.sleep` chờ thủ công.

**Chú ý độ tin cậy:** ví dụ đặt header delay 2 giây, response read timeout 900 ms và overall timeout 3 giây. Trong CI tải quá cao, scheduling có thể gây loại lỗi khác trước khi server thực sự gửi header; với phép kiểm theo pha chính xác, kiểm tra cause-chain/instrumentation Netty. Đây là bài test **response delay**, không phải bằng chứng cho `CONNECT_TIMEOUT_MILLIS`.

### 10.1. Body đến muộn sau khi headers đã có

~~~java
@Test
void bodyStartsTooLateAfterSuccessfulHeaders() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBodyDelay(2, TimeUnit.SECONDS)
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,
             "currency":"USD","version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-delay-body"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // Tránh nhầm: đã nhận HTTP 200 headers
            // không bảo đảm body đã hoàn tất.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Trong ví dụ này server đã bắt đầu response bằng `200` nhưng trì hoãn body. Gateway dùng `bodyToMono(PriceQuote.class)` nên không thể phát quote hợp lệ khi body còn chờ. Test độc lập với cách Netty bọc exception cụ thể, nhưng nếu muốn khẳng định **đúng read-idle timeout** thay vì overall timeout, phải giữ khoảng cách cấu hình và inspect root cause/Netty metrics.

### 10.2. Một byte mỗi vài chục mili-giây: deadline tổng vẫn cần thiết

Một server có thể đều đặn gửi rất ít byte để tránh bị coi là **idle**:

~~~java
String largeJson =
    "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":1995," +
    "\"currency\":\"USD\",\"version\":12," +
    "\"padding\":\"" + "x".repeat(800) + "\"}";

provider.enqueue(new MockResponse()
    .setResponseCode(200)
    .setHeader("Content-Type", "application/json")
    .setBody(largeJson)
    .throttleBody(1, 80, TimeUnit.MILLISECONDS));
~~~

Ở đây body dài và chỉ gửi 1 byte/80 ms. Nếu client timeout chỉ dựa trên **khoảng im lặng giữa các lần đọc**, từng byte đến đều đặn có thể tránh timeout read-idle, dù toàn body cần rất lâu. Gateway có overall `timeout(Duration.ofSeconds(3))` nên phải ngừng trước khi chờ hết body. Bài test hoàn chỉnh cần `StepVerifier` với verify timeout, cleanup socket và xác nhận **không có PriceQuote thành công**.

**Không coi throttle chính xác từng byte là clock deterministic:** cách MockWebServer chia frame, TCP buffering, event loop scheduling có thể khác giữa OS. Với mục tiêu kiểm tra deadline, đặt payload đủ lớn, tổng thời gian lý thuyết vượt xa deadline và ghi nhận loại tín hiệu (deadline vs socket error) thay vì so sánh elapsed time từng mili-giây.

## 11. JUnit: phản hồi HTTP 200 bị cắt giữa body

Trong một response hoàn chỉnh, Jackson phải có đủ dữ liệu để parse object. Với body bị cắt giữa chừng, không được chỉ dựa vào `200` rồi tiếp tục quy trình thanh toán.

### 11.1. Fault injection bằng SocketPolicy

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void prematureCloseDuringBodyMustNotProduceAValidQuote() {
    // Đặt các field quan trọng ở đầu, thêm payload dài phía sau
    // để mô phỏng response có vẻ hợp lệ trước khi bị cắt.
    String body =
        "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":1995," +
        "\"currency\":\"USD\",\"version\":12," +
        "\"padding\":\"" + "x".repeat(1000) + "\"}";

    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(body)
        .setSocketPolicy(
            SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-truncated"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // Có thể là transport premature close hoặc decode error
            // tùy framing/driver và điểm socket bị đóng.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Với MockWebServer 4.x, `setBody(body)` tạo một response body có framing/length tương ứng; `DISCONNECT_DURING_RESPONSE_BODY` buộc đóng giữa phần thân. Kiểu exception có thể thay đổi theo HTTP codec và phiên bản Reactor Netty. Quan trọng là gateway **không phát QuoteResponse thành công** từ nội dung đã nhận dở.

**Lưu ý chất lượng test:** nếu muốn chứng minh chính xác protocol-framing error, dùng một HTTP test server cho phép điều khiển raw bytes hoặc `Content-Length` sai, ghi nhận số byte server thực gửi và check root cause. SocketPolicy là fault injection hữu ích nhưng không thay thế mọi kiểu lỗi HTTP/1.1, HTTP/2 hay TLS truncation.

### 11.2. Body hoàn tất nhưng JSON bị lỗi

~~~java
@Test
void completeHttpResponseWithMalformedJsonFailsDecode() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody(
            "{\"sku\":\"BOOK-73\",\"priceMinorUnits\":"));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-malformed-json"))
        .expectErrorSatisfies(error -> {
            assertThat(error).isNotNull();
            // HTTP framing hoàn tất; JSON decode không thành công.
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Không thể ghi nhận trường hợp này là **response timeout**. Nó là **invalid payload** ở tầng codec. Khi ứng dụng chuyển lỗi thành API `502 Bad Gateway` hoặc mã `PRICING_BAD_RESPONSE`, test tại HTTP boundary phải assert chính xác mapping và không lưu đơn.

### 11.3. JSON parse được nhưng thiếu contract field

~~~java
@Test
void structurallyValidJsonMissingCurrencyIsRejected() {
    provider.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"BOOK-73","priceMinorUnits":1995,"version":12}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-missing-currency"))
        .expectError(InvalidPricingResponseException.class)
        .verify(Duration.ofSeconds(5));
}
~~~

Trường hợp này khác malformed JSON và socket close: Jackson có thể dựng `PriceQuote(currency = null)`, nhưng `validate` bác bỏ. Đây là một ví dụ nơi integration test phải kiểm tra **ngữ nghĩa dữ liệu**, không chỉ parser “không ném lỗi”.

### 11.4. HTTP `200` không phải mốc hoàn thành đủ

Với HTTP client hỗ trợ streaming (`Flux<DataBuffer>` hoặc streaming response), nếu code chủ động `take(1)` hoặc cancel ngay sau chunk đầu, nó có thể thấy dữ liệu ban đầu nhưng **chưa chứng minh response hoàn chỉnh**. Nếu nghiệp vụ yêu cầu toàn bộ JSON object, hãy dùng decoder tiêu thụ đầy đủ, xác minh `onComplete` và validate DTO; đừng build order từ một fragment.

## 12. JUnit: HTTP status `503` khác lỗi transport

~~~java
import org.springframework.web.reactive.function.client
    .WebClientResponseException;

@Test
void http503IsARealResponseNotATcpTimeout() {
    provider.enqueue(new MockResponse()
        .setResponseCode(503)
        .setHeader("Content-Type", "application/problem+json")
        .setBody("""
            {"type":"about:blank",
             "title":"Pricing unavailable",
             "status":503}
            """));

    StepVerifier.create(
            gateway.fetchQuote("BOOK-73", "it-503"))
        .expectErrorSatisfies(error -> {
            assertThat(error)
                .isInstanceOf(WebClientResponseException.class);
            var responseError =
                (WebClientResponseException) error;
            assertThat(responseError.getStatusCode().value())
                .isEqualTo(503);
        })
        .verify(Duration.ofSeconds(5));
}
~~~

Một HTTP `504 Gateway Timeout` được stub trả tương tự bằng `setResponseCode(504)`. Khi có đầy đủ HTTP response, ứng dụng có thể dùng `Retry-After`, response body hoặc status để phân loại. Khi **TCP connection timeout**, không có HTTP status để phân tích; tạo `WebClientResponseException(504)` giả chỉ để test timeout là một sai lầm.

### 12.1. Khi HTTP status lại là `200` nhưng downstream thất bại

Nếu API của chúng ta nhận `200` từ Pricing Provider rồi không insert được order vì unique/FK violation, lỗi thuộc **database transaction** của ứng dụng chứ không phải HTTP client. Ngược lại, một response `503` nhận **sau khi** đã gửi remote POST payment có thể là kết quả của một thao tác remote đã commit; không được kết luận từ `503` rằng side effect chắc chắn chưa xảy ra.

### 12.2. Retry-After và 429 cần hợp đồng riêng

`429 Too Many Requests` có thể chứa `Retry-After` theo định dạng delay-seconds hoặc HTTP-date; nếu áp retry, client phải áp dụng parsing và ngân sách theo policy. Một giá trị quá lớn không có nghĩa caller được chờ vô hạn. Test cần kiểm chứng:

- Tối đa bao nhiêu lần retry?
- Timeout tổng của request có bao gồm backoff không?
- Có giữ connection/thread/DB transaction trong lúc chờ không?
- Có phân biệt lỗi rate limit với invalid payload và unauthorized không?
- Có gửi idempotency key khi request có side effect không?

## 13. Connection timeout: kiểm thử đúng pha, không đánh tráo tình huống

### 13.1. Connection refused không phải connect timeout

Khi gửi TCP SYN tới port **đóng ngay trên localhost**, hệ điều hành thường trả RST nhanh chóng: đó là **connection refused**. Không có quãng chờ đến hết `CONNECT_TIMEOUT_MILLIS` nên test kiểu “lấy port trống rồi connect và đòi timeout” thường không hợp lệ.

Nếu DNS của hostname sai, client có thể nhận `UnknownHostException` trước khi đến TCP connect. Nếu TLS certificate không hợp lệ, kết nối TCP có thể đã thành công nhưng thất bại ở SSL handshake. Phân loại đúng giúp tránh test đánh dấu PASS với sai loại sự cố.

| Fault setup | Kết quả có thể | Có kiểm chứng TCP connect timeout không? |
|---|---|---|
| Port localhost không có listener | `Connection refused` | **Không**, thường fail ngay |
| Hostname không resolve được | DNS failure | **Không** |
| Server nhận TCP nhưng không gửi HTTP status | Response/read timeout | **Không** |
| Server chậm gửi body sau headers | Response read-idle/overall timeout | **Không** |
| Server gửi `HTTP 504` | `WebClientResponseException` có status | **Không** |
| Firewall/controlled network silently drops SYN | TCP connect có thể hết timeout | **Có thể**, nếu kết nối mới và setup được kiểm soát |

### 13.2. Cách tạo connect timeout có thể kiểm soát

Một integration test cho **TCP connect timeout** cần một môi trường mạng có thể tạo **blackhole** ở thời điểm lập connection mới: ví dụ network fault proxy/namespace/container networking cho phép DROP TCP SYN mà không gửi RST. Điều kiện:

1. Client mở **new connection**, không reuse connection keep-alive có sẵn.
2. DNS được giải quyết ổn định trước (hoặc dùng địa chỉ được chọn có chủ đích) để không đo DNS thay TCP.
3. Chặn trong **phase SYN/connect**, không chỉ chặn response sau khi socket đã accept.
4. Mốc timeout đến từ connect policy; kiểm tra root cause hoặc metrics đủ để chứng minh.
5. Fault injection có cleanup, không phá network Docker của suite hoặc request khác.

Tránh dùng một địa chỉ Internet “chắc không trả lời” như một phép thử chuẩn trên mọi laptop/CI. Routing, firewall, VPN, transparent proxy và NAT có thể trả `Network unreachable`/RST ngay hoặc thay đổi hành vi bất chợt. Với module học tập, nếu không có hạ tầng network-fault ổn định, hãy tách **unit/config test connect timeout option** và **transport integration test cho refused/response timeout**, rồi ghi rõ TCP connect timeout chưa được chứng minh end-to-end.

### 13.3. Phân biệt connection pool acquire timeout

Khi pool đã đủ connection đang được sử dụng, request mới có thể fail **trước khi thử TCP connect**. Để kiểm tra:

- Dùng một client/pool riêng với `maxConnections` cố định.
- Giữ một request đủ lâu để chiếm connection bằng stub có kiểm soát.
- Cho request khác chờ pool, áp `pendingAcquireTimeout` ngắn.
- Assert nguyên nhân/counter thuộc **pool acquire**, không được nhãn là connect timeout.
- Dùng barrier và deadline thay vì sleep; cleanup tất cả subscriptions/sockets.

Nếu Spring WebClient nói connection timeout nhưng thực ra queue chờ pool bị nghẽn, tăng `CONNECT_TIMEOUT_MILLIS` không sửa vấn đề.

### 13.4. TLS handshake cần bài riêng

Một test HTTPS có thể tạo server với certificate tự ký hoặc handshake bị treo, nhưng lỗi certificate validation không phải handshake timeout. Cần cấu hình test truststore hợp lệ, rồi cố ý kéo dài/từ chối handshake tại đúng pha nếu đó là mục tiêu. **Không tắt certificate verification trong production để test dễ chạy.** Với các bài HTTP stub thường dùng `http://127.0.0.1`, hãy ghi rõ không có bằng chứng về TLS.

## 14. Integration test API → HTTP dependency → PostgreSQL thật

Các test ở phần 9–13 xác minh HTTP gateway. Để kiểm chứng tác động lên nghiệp vụ, cần đưa gateway vào **Spring-managed application flow**, rồi quan sát dữ liệu thực trong PostgreSQL sau khi request kết thúc.

### 14.1. Hợp đồng của một flow đồng bộ minh họa

Giả sử ứng dụng **Spring MVC** có:

1. `POST /orders` nhận `requestKey` và `sku`.
2. `CheckoutCoordinator` gọi PricingGateway qua HTTP stub trước khi mở database transaction.
3. Nếu nhận quote hoàn chỉnh/hợp lệ, coordinator gọi `TransactionalOrderWriter` — một **bean khác có `@Transactional`** — để ghi order/outbox cùng transaction.
4. Nếu pricing timeout/truncated/malformed, coordinator trả lỗi theo API contract; writer không được gọi, không có order/outbox.
5. Nếu DB insert order/outbox lỗi, transaction của writer rollback cả hai row; HTTP provider GET không có side effect cần rollback.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant MVC as Spring MVC
    participant P as PricingGateway
    participant M as HTTP MockWebServer
    participant W as TransactionalOrderWriter
    participant DB as PostgreSQL
    C->>MVC: POST /orders
    MVC->>P: fetchQuote(sku)
    P->>M: GET /prices/SKU
    alt Response complete và hợp lệ
        M-->>P: 200 + PriceQuote
        P-->>MVC: Validated quote
        MVC->>W: persist order+outbox
        W->>DB: BEGIN + INSERTs + COMMIT
        W-->>MVC: orderId
        MVC-->>C: HTTP 201
    else Timeout, partial hoặc payload lỗi
        M--xP: Transport/decoder failure
        P--xMVC: Pricing failure
        MVC-->>C: HTTP error theo contract
        Note over DB: Không có INSERT order/outbox
    end
~~~

Một service WebFlux không nên copy cách gọi `block()` từ ví dụ MVC vào Netty event-loop. Với WebFlux, hãy **compose Mono/Flux** đến controller, dùng R2DBC hoặc đặt công việc blocking trên scheduler phù hợp. Phân tích về timeout/partial payload và oracle sau commit vẫn áp dụng, nhưng transaction context có thể khác JDBC thread-bound.

### 14.2. PostgreSQL migration minh họa

~~~sql
create table checkout_orders (
    id uuid primary key,
    request_key varchar(120) not null unique,
    sku varchar(120) not null,
    price_minor_units bigint not null
        check (price_minor_units >= 0),
    currency varchar(3) not null,
    pricing_version integer not null
);

create table checkout_outbox (
    id uuid primary key,
    order_id uuid not null references checkout_orders(id),
    event_type varchar(100) not null,
    correlation_id varchar(120) not null
);
~~~

Schema này phục vụ bài học, không phải kết quả truy xuất một repository cụ thể. Trong ứng dụng thật, migration và domain model phải được triển khai tương ứng; nếu có bảng inventory/customer FK, cần fixture bổ sung parent row và cleanup đúng thứ tự.

### 14.3. Bean writer giữ transaction riêng

~~~java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalOrderWriter {
    private final JdbcTemplate jdbc;

    public TransactionalOrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID persist(String requestKey, PriceQuote quote) {
        UUID orderId = UUID.randomUUID();

        jdbc.update(
            "insert into checkout_orders(" +
            "id, request_key, sku, price_minor_units, " +
            "currency, pricing_version) values (?, ?, ?, ?, ?, ?)",
            orderId,
            requestKey,
            quote.sku(),
            quote.priceMinorUnits(),
            quote.currency(),
            quote.version());

        jdbc.update(
            "insert into checkout_outbox(" +
            "id, order_id, event_type, correlation_id) " +
            "values (?, ?, ?, ?)",
            UUID.randomUUID(),
            orderId,
            "OrderCreated",
            requestKey);

        return orderId;
    }
}
~~~

`TransactionalOrderWriter` được inject vào coordinator qua **Spring bean**, không tự tạo bằng `new`. Nếu tự tạo writer, `@Transactional` trong proxy mode có thể bị bỏ qua; một insert thành công trước insert khác lỗi sẽ không tự rollback nguyên tử. Test riêng nên kích hoạt một SQL failure sau insert order và assert không còn order/outbox để chứng minh transaction.

### 14.4. Điều phối HTTP trước transaction

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CheckoutCoordinator {
    private final PricingGateway pricing;
    private final TransactionalOrderWriter writer;

    public CheckoutCoordinator(
            PricingGateway pricing,
            TransactionalOrderWriter writer) {
        this.pricing = pricing;
        this.writer = writer;
    }

    public UUID place(String requestKey, String sku) {
        final PriceQuote quote;
        try {
            // Chỉ phù hợp ở Spring MVC/blocking request thread;
            // tuyệt đối không block Netty event-loop.
            quote = pricing.fetchQuote(sku, requestKey)
                .block(Duration.ofSeconds(4));
        } catch (RuntimeException ex) {
            throw new PricingDependencyException(
                "Pricing quote unavailable or invalid", ex);
        }

        if (quote == null) {
            throw new PricingDependencyException(
                "No pricing quote", null);
        }
        return writer.persist(requestKey, quote);
    }
}

class PricingDependencyException extends RuntimeException {
    PricingDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}
~~~

Đây là **một skeleton của ứng dụng MVC minh họa**. Nó map nhiều loại lỗi pricing thành một domain exception để đơn giản hóa bài API–DB; trong production nên phân loại HTTP `404`, `429`, `503`, connect/response timeout, incomplete body và contract violation theo chính sách riêng. Giữ `cause` để có log chẩn đoán mà không phải lộ chi tiết socket ra HTTP response.

Ngân sách `block(Duration.ofSeconds(4))` ở boundary MVC là một giới hạn phòng thủ bổ sung; gateway đã có `Mono.timeout(3s)`. Hai timeout không được đặt mâu thuẫn khiến caller hết hạn bất ngờ hoặc giữ servlet thread quá lâu. Một ứng dụng chịu tải cao có thể ưu tiên WebFlux end-to-end hoặc MVC client phù hợp và request concurrency limit.

### 14.5. Controller và error mapping minh họa

~~~java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

record CheckoutRequest(String requestKey, String sku) {}
record CheckoutResponse(UUID orderId) {}

@RestController
@RequestMapping("/orders")
class CheckoutController {
    private final CheckoutCoordinator checkout;

    CheckoutController(CheckoutCoordinator checkout) {
        this.checkout = checkout;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    CheckoutResponse create(@RequestBody CheckoutRequest request) {
        return new CheckoutResponse(
            checkout.place(request.requestKey(), request.sku()));
    }
}

@RestControllerAdvice
class CheckoutErrors {
    @ExceptionHandler(PricingDependencyException.class)
    @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String, String> pricingFailure(
            PricingDependencyException error) {
        return Map.of("code", "PRICING_UNAVAILABLE");
    }
}
~~~

Mapping mọi lỗi pricing thành `503` chỉ là **contract giản lược trong bài thực hành**. Khi áp dụng, nên cho lỗi JSON/schema sai một mã `BAD_UPSTREAM_RESPONSE`/`502` nếu hợp đồng yêu cầu; `404` của provider có thể là SKU không tồn tại; `429` cần rate-limit policy. Hạn chế dùng một mapper chung nếu nó che rủi ro nghiệp vụ.

### 14.6. Khởi động PostgreSQL Testcontainers bằng service connection

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class PgCheckoutITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Ví dụ giả định Spring Boot **3.1+** với `spring-boot-testcontainers` và PostgreSQL JDBC driver, migration đã được chạy. Với phiên bản cũ, `@ServiceConnection` chưa có; dùng `@DynamicPropertySource` và lifecycle Testcontainers được quản lý phù hợp.

### 14.7. Stub HTTP được Spring quản lý cùng ApplicationContext

~~~java
import okhttp3.mockwebserver.MockWebServer;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Primary;

@TestConfiguration(proxyBeanMethods = false)
class PricingStubITConfig {

    @Bean(initMethod = "start", destroyMethod = "shutdown")
    MockWebServer pricingStub() {
        return new MockWebServer();
    }

    @Bean(name = "pricingGatewayForIntegrationTests")
    @Primary
    PricingGateway pricingGatewayForIt(MockWebServer pricingStub) {
        return new PricingGateway(
            PricingHttpClientFactory.create(
                pricingStub.url("/").toString()));
    }
}
~~~

Ở đây `@Primary` đưa một **PricingGateway thật sử dụng WebClient và HTTP socket thật** vào coordinator, chỉ thay **Pricing Provider bên ngoài** bằng stub. Nếu ứng dụng đang có một `PricingGateway` bean production, tên bean test phải khác để tránh override name không chủ ý; cấu hình injection/qualifier của ứng dụng cũng phải cho phép chọn bean test. Một cách khác là giữ production gateway bean và override **chỉ base URL** qua `@DynamicPropertySource`, nhưng phải quản lý startup và Spring TestContext cache lifecycle của server tường minh.

Việc để MockWebServer là Spring bean với init/destroy theo context giúp giảm lỗi “static server đã stop nhưng datasource/context vẫn được cache” khi nhiều test class tái sử dụng context. Đừng coi đây là lý do được dùng chung **queued HTTP responses** tùy tiện giữa test methods: mỗi scenario phải có request/response riêng, kiểm tra số request và dọn state stub phù hợp.

### 14.8. JUnit kiểm chứng timeout và không có dữ liệu commit

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.status;

import java.util.UUID;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.SocketPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import({PgCheckoutITConfig.class, PricingStubITConfig.class})
class CheckoutPricingFailureIT {

    @Autowired MockMvc mvc;
    @Autowired MockWebServer pricingStub;
    @Autowired JdbcTemplate jdbc;

    private long ordersFor(String requestKey) {
        return jdbc.queryForObject(
            "select count(*) from checkout_orders " +
            "where request_key = ?",
            Long.class, requestKey);
    }

    private long outboxFor(String requestKey) {
        return jdbc.queryForObject(
            "select count(*) from checkout_outbox " +
            "where correlation_id = ?",
            Long.class, requestKey);
    }

    private void submit(String key, String sku) throws Exception {
        String request = """
            {"requestKey":"%s","sku":"%s"}
            """.formatted(key, sku);

        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content(request))
            .andExpect(status().isServiceUnavailable())
            .andExpect(jsonPath("$.code")
                .value("PRICING_UNAVAILABLE"));
    }

    @Test
    void responseTimeoutDoesNotCommitOrderOrOutbox()
            throws Exception {
        String key = "it-timeout-" + UUID.randomUUID();
        pricingStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeadersDelay(2, TimeUnit.SECONDS)
            .setBody(
                "{\"sku\":\"BOOK-73\"," +
                "\"priceMinorUnits\":1995," +
                "\"currency\":\"USD\",\"version\":12}"));

        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();

        // Khi provider timeout, coordinator KHÔNG gọi DB writer.
        submit(key, "BOOK-73");

        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();
        assertThat(pricingStub.takeRequest(2, TimeUnit.SECONDS))
            .isNotNull();
    }

    @Test
    void truncatedBodyDoesNotCommitOrderOrOutbox()
            throws Exception {
        String key = "it-truncated-" + UUID.randomUUID();
        String body =
            "{\"sku\":\"BOOK-73\"," +
            "\"priceMinorUnits\":1995," +
            "\"currency\":\"USD\",\"version\":12," +
            "\"padding\":\"" + "x".repeat(800) + "\"}";

        pricingStub.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeader("Content-Type", "application/json")
            .setBody(body)
            .setSocketPolicy(
                SocketPolicy.DISCONNECT_DURING_RESPONSE_BODY));

        submit(key, "BOOK-73");

        // Oracle nằm ở DB đã commit, TRƯỚC cleanup.
        assertThat(ordersFor(key)).isZero();
        assertThat(outboxFor(key)).isZero();
        assertThat(pricingStub.takeRequest(2, TimeUnit.SECONDS))
            .isNotNull();
    }
}
~~~

**Giới hạn của ví dụ:** đây là một minh họa hoàn chỉnh về **đường đi được thiết kế**, không phải một project độc lập. Nó cần Spring Boot application scan đúng các bean, migration tạo bảng, dependency và driver tương ứng. Nếu có background publisher Kafka, không để publisher xử lý/xóa outbox ngay khi case cần quan sát trực tiếp, trừ khi scope của test bao gồm publisher và có oracle riêng.

### 14.9. Vì sao cần test lỗi sau khi DB transaction đã bắt đầu?

Hai case trên chủ động fail **trước** khi writer được gọi, nên chứng minh flow không ghi order/outbox khi chưa có quote đáng tin. Chúng **chưa chứng minh** transaction rollback khi SQL đã ghi một phần.

Một case bổ sung phải tạo lỗi **sau insert order nhưng trước commit**, chẳng hạn violation có chủ đích ở bước insert outbox hoặc fault injection trước khi writer kết thúc. Sau khi caller nhận lỗi, query `checkout_orders` và `checkout_outbox` theo `requestKey`; cả hai phải không có row. Không dùng cleanup để tạo ra kết quả mong đợi.

Nếu POST từ API đã gửi HTTP call **sau** insert SQL, một timeout không tự hủy transaction trừ khi exception được propagate và rollback rule áp dụng. Một lỗi bị `catch` rồi return success có thể khiến transaction **commit ngoài ý muốn**.

### 14.10. Bài HTTP stub không bảo đảm provider thật tương thích

MockWebServer cho phép kiểm soát HTTP protocol/transport và body, nhưng response mẫu là giả định do test viết. Muốn xác minh provider thật hiểu path/header, TLS, authentication, schema và idempotency, cần contract test hoặc integration với sandbox/provider phù hợp. Test client → stub **không chứng minh** upstream production luôn hoạt động giống stub.

## 15. Retry sau timeout: ranh giới an toàn và rủi ro nhân đôi thao tác

### 15.1. Retry GET và POST không thể áp một chính sách duy nhất

| Request | Có thể retry khi transport error? | Điều kiện bắt buộc |
|---|---|---|
| GET báo giá thuần | Thường có thể xem xét | Endpoint thực sự read-only, bounded retries, deadline tổng |
| GET có side effect ẩn | Không được mặc nhiên retry | Hợp đồng provider phải nói rõ idempotency |
| POST tạo payment/charge | Rủi ro rất cao khi retry mù quáng | Provider hỗ trợ idempotency key/reconciliation |
| PUT đặt resource theo ID cố định | Về ý nghĩa HTTP có thể idempotent nếu server triển khai đúng | Kiểm chứng cả version/conditional update và side effect |
| DELETE theo resource ID | Có thể idempotent về trạng thái cuối | Cần phân biệt kết quả 404/204, side effect event/audit |
| POST với `Idempotency-Key` | Có thể retry theo hợp đồng provider | Same key + same semantic request; test dedup thật |

Đừng suy từ HTTP method rồi bỏ qua hợp đồng thực: có API dùng GET để kích hoạt hành động, hoặc POST có idempotency được thiết kế rõ. Chính sách retry phải dựa trên **side effect thực và contract**, không chỉ mã status.

### 15.2. Remote đã xử lý nhưng response bị timeout

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant P as Payment Provider
    participant DB as Payment DB
    O->>P: POST /charges, Idempotency-Key=K
    P->>DB: COMMIT charge K
    P-->>O: Response body bị trễ/mất
    Note over O: Response timeout, không biết kết quả
    O->>P: Retry POST cùng K
    P->>DB: Lookup existing result by K
    P-->>O: Cùng charge outcome
~~~

Nếu provider **không** hỗ trợ dedup, request thứ hai có thể tạo charge thứ hai. Với Payment Service, sau timeout nên dùng một trong các phương án được hợp đồng hóa:

- Retry với **cùng idempotency key** và payload tương đương.
- Truy vấn trạng thái theo key/operation ID trước khi thử tạo lại.
- Đưa kết quả vào trạng thái `UNKNOWN/PENDING_RECONCILIATION` rồi đồng bộ bằng callback/webhook.
- Chỉ dùng compensation khi có thiết kế và bằng chứng để hoàn tác side effect.

**Không** biến response timeout thành “thanh toán chưa xảy ra” và tự động tạo request mới bằng key khác. Tương tự, rollback PostgreSQL transaction của Order Service **không hủy** remote payment đã commit.

### 15.3. Bộ test idempotency cần kiểm tra trạng thái phía provider

Một HTTP stub chỉ enqueue hai response giống nhau **không chứng minh provider có deduplication**. Để kiểm tra idempotency thật, test cần một fake provider có state hoặc sandbox/provider integration:

~~~gherkin
Scenario: Charge đã commit ở provider nhưng client mất response
  Given Payment Provider chưa có charge cho key K
  When Order Service gửi POST /charges với key K
    And provider commit đúng một charge
    And response bị cắt trước khi client nhận đủ
    And Order Service retry với cùng K
  Then provider có đúng một charge logic cho K
    And các request retry có cùng payload có ý nghĩa
    And kết quả order/payment không tạo side effect trùng
~~~

Mốc quan sát cuối phải là **đếm charge đã commit bên provider** hoặc fake stateful với contract rõ. Chỉ assert số lần gửi POST bằng 2 chưa chứng minh idempotency đúng.

### 15.4. Retry có thời gian backoff và ngân sách tổng

Ví dụ Reactor:

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<PriceQuote> retried =
    gateway.fetchQuote("BOOK-73", "it-retry")
        .retryWhen(
            Retry.backoff(2, Duration.ofMillis(150))
                .jitter(0.5)
                .filter(this::isRetryablePricingError)
        )
        .timeout(Duration.ofSeconds(3));
~~~

`isRetryablePricingError` là **policy do ứng dụng định nghĩa**; phải phân loại `429`, `502/503/504`, một số transport errors và những lỗi **không retry** như invalid JSON, sai currency, credential không hợp lệ hoặc data validation. Code này là skeleton cần khai báo method tương ứng. `Retry.backoff(2, ...)` cho phép tối đa hai lần retry sau lần đầu; phần backoff cũng tiêu thụ ngân sách deadline tổng.

**Chú ý vị trí operator:** trong `PricingGateway.fetchQuote` ở phần 8 đã có `timeout(3s)` cho **từng subscription**. Timeout nằm **ngoài toàn bộ retry** trong ví dụ trên giúp chặn tổng thao tác; không nhầm timeout per-attempt với total deadline. Nếu caller dùng HTTP request timeout khác, deadline thực của request còn phụ thuộc boundary ngoài và cancellation.

### 15.5. Không retry lỗi dữ liệu như lỗi mạng

JSON có cú pháp sai, body thiếu required field hoặc `priceMinorUnits < 0` là **provider contract violation**. Retry ngay cùng request có thể chỉ tạo thêm tải; nếu provider đang trong rolling deployment không đồng nhất, có thể lựa chọn retry theo policy có căn cứ nhưng phải báo lỗi rõ và không che việc contract đã hỏng.

Với `429`, xử lý `Retry-After` nếu được công bố và trong ngân sách. Với `404` SKU không tồn tại, đa số sản phẩm nên chuyển thành lỗi nghiệp vụ thay vì retry nhiều lần. Với `401/403` cần kiểm tra auth/permissions, không đổi thành lỗi timeout giả.

## 16. Timeout budget cho một luồng API nhiều dependency

Giả sử API có SLO phản hồi trong một ngân sách 2 giây ở phần trăm yêu cầu đã định. Một kế hoạch minh họa:

~~~text
Deadline tổng của request                 2000 ms
  Connection pool acquire cho Pricing      150 ms
  TCP connect cho Pricing                  300 ms
  TLS handshake (nếu HTTPS)                400 ms
  Response read idle                       500 ms
  Database write + commit                  350 ms
  Margin cho application/scheduling        còn lại
~~~

Các dòng không nên đọc thành phép cộng cứng: một số bước dùng connection reuse, một số timeout chạy song song hoặc áp trên mỗi attempt, retry làm phát sinh thêm chu kỳ. Ngân sách thật phải được đo và **cấp phát theo deadline còn lại** ở từng bước.

### 16.1. Hai bẫy deadline

**Bẫy 1 — timeout cục bộ lớn hơn deadline chung.** Nếu gateway có `responseTimeout=5s` nhưng reverse proxy hủy request ở `1s`, caller sẽ không nhận được status mong muốn từ app; app có thể vẫn chiếm tài nguyên thêm nếu cancellation không được lan đúng.

**Bẫy 2 — tổng thời gian retry vượt SLA.** Ba attempts, mỗi attempt timeout 1s và backoff vài trăm ms sẽ vượt ngân sách một request 2s nếu không có total deadline. Hãy tránh retry ở nhiều tầng cùng lúc (*retry amplification*): API gateway, service và HTTP client đều retry có thể làm số request nhân lên.

### 16.2. Read timeout không phải giới hạn kích cỡ body

Một provider có thể gửi hàng trăm MB nhanh hơn read-idle timeout. Client vẫn cần **body size limit**, giới hạn số phần tử/stream và policy decompression, nếu không sẽ tiêu thụ RAM. Với WebClient/Jackson, cấu hình `maxInMemorySize` của codec theo contract; một response vượt limit phải bị từ chối, không xem là thành công một phần.

### 16.3. Khi request bị cancel

Caller hủy WebClient publisher có thể làm client đóng connection/stream và giải phóng tài nguyên theo implementation. Điều này **không chứng minh provider đã dừng xử lý** hay database từ xa đã rollback. Với HTTP/2, hủy một stream khác với đóng cả TCP connection; với server buffering, request body có thể đã được nhận đủ trước khi client cancel.

Nếu test cần xác minh cancellation, đặt mốc rõ:

- Client đã nhận/báo cancellation ở publisher nào?
- Server đã bắt đầu xử lý chưa, đã commit side effect chưa?
- Có event/webhook xác nhận trạng thái cuối không?
- Connection/pool có trở lại trạng thái dùng được cho request tiếp theo không?

## 17. Những phản hồi lỗi phải được phân loại chính xác

| Dấu hiệu | Phân loại đúng | Oracle khi test |
|---|---|---|
| `UnknownHostException` trước TCP | DNS error | Không có HTTP response; không ghi nhận là connect timeout |
| TCP connection refused | Connect failure tức thời | Không có status; không coi đã chờ hết timeout |
| TCP SYN bị drop đến deadline | Connection timeout | Chứng minh connect phase/Netty cause trong môi trường được kiểm soát |
| TCP thành công, TLS handshake fail | TLS error | Trust/certificate/handshake phase có chẩn đoán |
| Socket đang kết nối nhưng chưa có headers | Response timeout | Stub nhận request, client không có HTTP status |
| Headers 200, body im lặng | Response body read timeout | Không có QuoteResponse thành công |
| Headers 200, body bị cắt | Partial/protocol failure | Không tạo order/quote thành công |
| HTTP 504 đầy đủ | HTTP response từ gateway | Client có status 504, không tạo exception connect timeout |
| HTTP 429 đầy đủ | Rate-limit response | Retry-After + budget được xử lý đúng |
| HTTP 200, JSON hỏng | Decode/contract failure | Không rơi về giá mặc định |
| HTTP 200, `currency=null` | Semantic contract failure | Validate DTO, trả lỗi theo contract |
| Pool hết connection | Pool acquire timeout | Đếm pending acquisition; không nhầm lỗi TCP |
| Remote đã commit nhưng response mất | Ambiguous outcome | Idempotency/reconciliation, không retry mù quáng |

Khi phân loại, **giữ cause chain** và những mốc như “đã nhận response headers chưa?”, “đã gửi request body bao nhiêu?”, “request có idempotency key không?”. Đừng chỉ tìm chuỗi `timeout` trong exception message rồi coi tất cả giống nhau.

## 18. Ma trận integration test tối thiểu

| Case | Fault injection/đầu vào | Boundary thật | Then cần kiểm chứng |
|---|---|---|---|
| HTTP-01 | `200` JSON hợp lệ | WebClient → HTTP stub | DTO đúng, request path/header đúng |
| HTTP-02 | Server delay headers quá read timeout | WebClient → socket thật | Request đã gửi, publisher lỗi; không QuoteResponse |
| HTTP-03 | Server delay body sau `200` | WebClient → socket thật | Không chấp nhận incomplete quote |
| HTTP-04 | Trickle body lâu hơn total deadline | WebClient → socket thật | Hết deadline, không treo vô hạn |
| HTTP-05 | Disconnect trong body với Content-Length | HTTP framing + decoder | Báo lỗi; không dùng partial object |
| HTTP-06 | `200` JSON hỏng | JSON codec | Decode failure, không dùng default quote |
| HTTP-07 | `200` JSON hợp lệ thiếu currency | Contract validation | InvalidPricingResponseException |
| HTTP-08 | `503`/`504` hoàn chỉnh | HTTP status handling | Phân loại HTTP status, không giả connect timeout |
| HTTP-09 | DNS/connection refused | Transport | Phân loại đúng, không gán connect timeout |
| HTTP-10 | SYN blackhole kiểm soát, connection mới | TCP connect | Root cause là connect timeout theo policy |
| HTTP-11 | Pool cạn | ConnectionProvider | Pending acquire timeout có giới hạn |
| HTTP-12 | Pricing timeout khi tạo order | API → stub → PostgreSQL | HTTP lỗi; không có order/outbox đã commit |
| HTTP-13 | Pricing body bị cắt | API → stub → PostgreSQL | HTTP lỗi; không có order/outbox đã commit |
| HTTP-14 | Lỗi SQL sau insert order | Spring transaction → PostgreSQL | Rollback order + outbox nguyên tử |
| HTTP-15 | POST payment đã commit nhưng mất response | Stateful provider/sandbox | Retry cùng idempotency key, đúng một side effect |
| HTTP-16 | 429 + Retry-After | Retry policy + stub | Bounded retry, đúng header và deadline |
| HTTP-17 | Stream lớn hơn body size limit | HTTP codec | Fail có kiểm soát, không OOM |
| HTTP-18 | Chạy nhiều request/test song song | Pool + stub + DB fixture | Không nhầm response, không lẫn request IDs |

Tách các case theo mục tiêu thay vì khởi động PostgreSQL/Kafka cho mọi test. HTTP client integration test với MockWebServer thường **không cần Docker**; API–DB integration test cần PostgreSQL Testcontainers. Case DNS/TCP SYN blackhole phải chạy ở hạ tầng network-fault được kiểm soát, không cố biến nó thành test flaky bắt buộc trên mọi laptop.

## 19. Chẩn đoán một HTTP failure trong CI

### 19.1. Các thông tin nên thu thập

Một log/trace hữu ích cho outbound call có:

~~~text
correlationId=it-...
dependency=pricing
method=GET
uriTemplate=/prices/{sku}
requestKey=...
attempt=1
connectionReused=true/false
phase=waiting_response_headers
elapsedMs=...
configuredConnectTimeoutMs=...
configuredResponseTimeoutMs=...
totalDeadlineMs=...
httpStatus=(none)
exceptionClass=...
rootCauseClass=...
outcome=PRICING_UNAVAILABLE
~~~

Đây là **mẫu thông tin chẩn đoán mong muốn**, không phải output mặc định của WebClient. Nếu không instrument được `phase` chính xác, đừng log một giá trị suy đoán như thể được driver xác nhận. Có thể bắt đầu từ request ID, metrics của connection pool và cause chain rồi mở rộng instrument theo capability của thư viện.

**An toàn dữ liệu:** không log access token, `Authorization`, toàn bộ request body thanh toán hoặc PII chỉ để debug timeout. URI log nên dùng template hoặc loại bỏ query parameter chứa bí mật. Không viết URL arbitrary do user cung cấp thành external HTTP destination mà không có SSRF guard; provider base URL nên được kiểm soát bằng cấu hình và allowlist.

### 19.2. Một playbook xử lý theo thứ tự

~~~mermaid
flowchart TD
    A[HTTP integration test thất bại] --> B{MockWebServer nhận request?}
    B -->|Không| C[Kiểm tra URI, DNS, pool acquire, TCP connect, client chưa subscribe]
    B -->|Có| D{Có nhận HTTP status/headers?}
    D -->|Không| E[Kiểm tra header delay, response timeout, server handler]
    D -->|Có| F{Body hoàn tất theo framing?}
    F -->|Không| G[Premature close, chunked, read timeout, total deadline]
    F -->|Có| H{Body parse và validate được?}
    H -->|Không| I[Codec/schema/currency/version/missing field]
    H -->|Có| J{Order và outbox commit đúng?}
    J -->|Không| K[Transaction manager, DB constraints, rollback rules]
    J -->|Có| L[Kiểm tra retry/idempotency và consumer nếu thuộc phạm vi]
~~~

Không kết luận “timeout của HTTP client” khi JUnit chỉ báo `Future.get`/test-level timeout: có thể test bị treo do lock PostgreSQL, thread pool bị cạn hoặc Docker container không ready. Cần đối chiếu **đúng mốc** nơi thời gian đã tiêu thụ.

### 19.3. Dấu hiệu và hướng tìm nguyên nhân

| Dấu hiệu | Khả năng | Kiểm tra tiếp |
|---|---|---|
| Không có request trong stub | Client không subscribe, sai base URL, DNS/connect/pool failure | Client configuration, connection metrics, trace |
| Stub đã nhận request nhưng không thấy response | Headers delay/server stall | Response timeout phase, stub enqueue đúng |
| HTTP `200` đã thấy, bodyToMono vẫn fail | Body truncated, malformed JSON, codec/data buffer limit | Socket policy, framing, decode exception |
| Timeout khi tải cao, bình thường thì không | Pool exhaustion, thread starvation, GC pause | Pending acquire, event loop, server latency |
| Request lỗi sau lần retry thứ hai | Retry budget/backoff không hợp contract | Attempts, `Retry-After`, total deadline |
| HTTP `503` nhưng DB đã có row | Transaction commit đã xảy ra ở ranh giới khác hoặc client chỉ mất response | Query theo requestKey, idempotency/reconcile |
| Test standalone PASS, CI FAIL | Time budget quá sát, Docker thiếu tài nguyên, server static đã dừng | Isolation, context lifecycle, stable fault injection |
| `Connection refused` lặp lại | Stub chưa start hoặc endpoint sai | Init order, mapped port, server lifecycle |
| TLS lỗi nhưng test HTTP localhost PASS | Test chưa có HTTPS/PKI boundary | Sandbox HTTPS/certificate integration |
| Chỉ test response JSON PASS, provider thật lỗi | Stub không phản ánh contract thật | Consumer-driven contract, sandbox/provider test |

### 19.4. Connection reuse làm thay đổi lớp lỗi

Trong HTTP keep-alive pool, một request mới có thể reuse socket bị peer đóng giữa lúc idle. Caller gặp lỗi “premature close BEFORE response” hoặc connection reset dù connect timeout được đặt. Khi cần test những gì xảy ra trên **connection mới**, thiết lập client/pool hoặc network fixture bảo đảm không reuse; khi cần test stale pooled connection, cố ý reuse/close connection theo kế hoạch. Không gộp hai trường hợp.

## 20. Giữ phép kiểm ổn định khi chạy song song và trên CI

### 20.1. Quy tắc cho HTTP stub

- Mỗi scenario sở hữu request ID/correlation ID riêng, response queue riêng hoặc mock server được reset đúng lúc.
- Dùng port do OS chọn (`MockWebServer.start()`), không hard-code `localhost:8081` làm hai test tranh port.
- Khi dùng Spring TestContext cache, server lifetime phải khớp context lifetime; tránh static stub tắt sau class trong khi application context còn cached.
- Nếu có retry, enqueue **đủ phản hồi cho số attempts mong đợi** và assert request count; nếu queue cạn, MockWebServer có thể khiến test treo vì chờ phản hồi kế tiếp.
- Không dùng `Thread.sleep` để đoán server đã nhận request; dùng `takeRequest(timeout)`, latch, event hoặc condition-based polling.
- Với fault injection delay, giữ khoảng cách timeout đủ lớn so với scheduling noise nhưng không đặt test timeout vô hạn.
- Phải đóng socket/server và release connection resources khi test kết thúc; giữ diagnostics trên failure.

### 20.2. Quy tắc cho PostgreSQL Testcontainers

- Test API–DB cần DB/migration thật, không thay bằng mock `JdbcTemplate` rồi tuyên bố rollback.
- Seed fixture đã commit trước API request khi server thread cần đọc nó.
- Query/cleanup theo `requestKey`/`orderId` của đúng scenario, child outbox trước parent order.
- Không `@Transactional` trên JUnit test nếu mục tiêu là quan sát service commit và listener sau commit.
- Không dùng `TRUNCATE` bảng chung khi JUnit parallel; với container chia sẻ, cleanup có owner.
- Nên cấu hình Docker runner rõ ràng, kiểm tra image/network/driver và test discovery của `*IT`.
- Khi database có FK/ràng buộc nghiệp vụ khác, seed đầy đủ; không bỏ constraint để test timeout trông “dễ” hơn.

### 20.3. Tránh các chỉ số kiểm tra quá mong manh

| Assertion yếu | Vấn đề | Oracle tốt hơn |
|---|---|---|
| “Response dưới 300 ms” | CI scheduler/GC/network jitter | Phân loại tín hiệu timeout và mốc kiểm soát |
| “Có exception” | Không biết HTTP 503 hay socket error | Kiểm tra status/cause theo phase |
| “Có `HTTP 200` headers” | Body có thể bị cắt | Decode toàn body và validate contract |
| “Request được stub nhận” | Chưa chắc server trả response đúng | Kiểm tra body/headers và tín hiệu client |
| “Method repository không được gọi” (mock) | Không chứng minh trạng thái DB | SQL probe thật sau transaction |
| “Order count = 0 sau cleanup” | Test có thể đã xóa lỗi trước assertion | Query DB trước teardown |
| “Retry đúng hai lần” | Provider có thể tạo hai charge | Assert idempotent side effect ở provider |
| “Timeout tổng = connect timeout” | Pool/DNS/TLS/read đều có thể tiêu thời gian | Metrics từng phase + total deadline |

### 20.4. Tách nhóm test theo mức độ hạ tầng

| Suite | Chạy gì? | Nên đặt ở đâu? |
|---|---|---|
| DTO/timeout policy unit | Validation, classifier, backoff tính toán | Mọi commit, không Docker |
| HTTP socket integration | WebClient/RestClient + MockWebServer | CI thông thường |
| API–DB integration | Spring MVC/WebFlux + stub + PostgreSQL Testcontainers | CI có Docker |
| Network fault integration | Controlled SYN drop, packet loss, TLS interruption | Runner/namespace cô lập phù hợp |
| Provider contract/sandbox | Provider thật hoặc sandbox hỗ trợ | Pipeline theo rủi ro/credentials |
| End-to-end messaging | API, DB, outbox, broker/consumer | Job chuyên biệt có correlation probe |

Nếu environment không hỗ trợ Docker, không để integration suite bắt buộc silently skip rồi đánh dấu hệ thống đã được kiểm chứng. Tách job rõ và bảo đảm các job bắt buộc có hạ tầng phù hợp.

## 21. Bài tập thực hành

### Bài tập A — Phân loại đúng 8 trường hợp

Hãy phân loại từng sự kiện theo **DNS / pool / TCP connect / TLS / HTTP response / read body / contract / total deadline**:

| Hiện tượng | Nhóm chính | Có HTTP status hợp lệ không? |
|---|---|---|
| Tên miền không resolve | DNS | Không |
| Pool max connection, pending acquire hết hạn | Pool | Không phải từ request mới |
| Port localhost đóng trả RST ngay | TCP connect failure (refused) | Không |
| SYN tới host bị DROP đến connect deadline | TCP connect timeout | Không |
| Certificate hết hạn | TLS validation | Không phải HTTP status |
| Gateway trả đầy đủ `504` | HTTP response | Có, `504` |
| HTTP `200` rồi ngắt socket giữa JSON | Partial response / transport | Đã có `200` headers, nhưng body không hoàn tất |
| HTTP `200` JSON hợp lệ nhưng thiếu currency | Contract validation | Có, `200` |

**Câu hỏi mở:** một server gửi 1 byte mỗi 100 ms và không bao giờ kết thúc body có thể vượt qua read-idle timeout không? **Có thể**, nếu timeout chỉ giới hạn khoảng im lặng giữa các lần đọc; cần deadline tổng cho operation.

### Bài tập B — Sửa test đánh tráo connect timeout

Một test:

~~~java
provider.enqueue(new MockResponse()
    .setResponseCode(504)
    .setBody("Gateway Timeout"));

assertThatThrownBy(() -> client.call())
    .hasMessageContaining("timeout");
~~~

Vì sao test này không chứng minh `CONNECT_TIMEOUT_MILLIS`?

**Hướng giải:** stub đã gửi một **HTTP status 504**, nên TCP connection và HTTP exchange có thể hoạt động hoàn toàn bình thường. Muốn test connect timeout phải tạo connection mới và fault khiến phase TCP connect chưa hoàn tất; một stub HTTP gửi status không thể thay thế. Test `504` nên assert status 504 và error mapping đúng.

### Bài tập C — Giữ tính nguyên tử sau response timeout

Cho:

~~~text
POST /orders
  → INSERT checkout_orders
  → HTTP POST /payments
  → HTTP response timeout
  → catch exception, return HTTP 503
~~~

Hãy trả lời:

1. Nếu transaction của Order Service rollback, payment remote có chắc bị rollback không?
2. Có thể có order row còn trong DB nếu exception đã bị catch bên trong transaction rồi return bình thường không?
3. Nếu retry `POST /payments`, provider cần contract gì để tránh thu hai lần?
4. Test cần quan sát trạng thái nào của PostgreSQL và của Payment Provider?
5. Nếu kết quả remote không rõ, nên dùng trạng thái/luồng reconciliation nào thay vì tự tuyên bố thất bại?

**Gợi ý:** một transaction PostgreSQL không quản lý remote payment. Response timeout có thể xảy ra **sau khi provider đã commit**. Dùng idempotency key, reconcile và một workflow có thể phục hồi; kiểm tra cả DB đã commit và side effect remote.

### Bài tập D — Kiểm tra response bị cắt mà không dùng sleep

Viết JUnit integration test với HTTP stub:

1. Server trả `200` và `Content-Type: application/json`.
2. Server bắt đầu body chứa `sku`, `priceMinorUnits`, `currency` và `version`.
3. Server ngắt kết nối trước khi framing báo đủ body.
4. Client dùng `bodyToMono(PriceQuote.class)` với response timeout và overall deadline hữu hạn.
5. Test assert **không có `onNext PriceQuote` thành công**.
6. Trong một API–DB test riêng, xác minh không có order/outbox commit sau request bị lỗi.

**Nâng cao:** so sánh với case HTTP framing hoàn chỉnh nhưng body là JSON sai cú pháp. Hai case đều không được tạo đơn, nhưng nguyên nhân ở **transport** và **codec** khác nhau.

### Bài tập E — Xây timeout budget có deadline chung

Giả sử API có ngân sách 1.800 ms để gọi Pricing Provider và commit order. Hãy đề xuất:

- Pool acquire timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Response read timeout và total deadline.
- Số lần retry/backoff cho GET quote khi lỗi transient.
- Ngân sách dành cho database commit và safety margin.
- Điều kiện không retry khi invalid payload, `404` hoặc lỗi business validation.

Không có một dãy số đúng cho mọi hệ thống. Hãy giải thích bằng **p95/p99 latency, failure mode, khả năng reuse connection và tổng ngân sách**. Test phải có margin cho CI scheduling và không dựa vào chênh lệch mili-giây mong manh.

### Bài tập F — Thiết kế CI test matrix

Hãy chia các case sau cho các suite phù hợp: JSON invalid, HTTP `503`, response delay, partial chunked body, TCP SYN blackhole, PostgreSQL rollback, payment idempotency, Kafka consumer side effect.

**Đáp án định hướng:**

- JSON/HTTP delay/partial body: HTTP socket integration với stub có fault injection.
- PostgreSQL rollback: Spring integration + PostgreSQL Testcontainers.
- TCP SYN blackhole: runner network-fault cô lập; không dùng public IP không đáng tin.
- Payment idempotency: stateful provider mock có contract thật hoặc sandbox/provider integration.
- Kafka consumer: broker + consumer + downstream DB riêng.

## 22. Checklist trước khi chấp nhận bài integration test

- [ ] Test nêu rõ mục tiêu là pool, DNS, TCP connect, TLS, response headers, body read, contract decode hay overall deadline.
- [ ] Có deadline cho publisher/request và timeout hữu hạn cho mọi latch/stub probe.
- [ ] Không đồng nhất HTTP 503/504 với TCP connect timeout.
- [ ] Không dùng port localhost từ chối kết nối như bằng chứng SYN timeout.
- [ ] Biết client đang dùng Reactor Netty, JDK HttpClient, Apache, OkHttp hay implementation khác và semantics timeout của đúng version.
- [ ] Với connection reuse, biết request đã dùng socket mới hay pooled connection.
- [ ] Với HTTP `200`, chỉ coi thành công khi body đọc đầy đủ, decode và validation qua contract.
- [ ] Có test malformed JSON, missing field và response body bị cắt; không chỉ kiểm tra status.
- [ ] Có test slow response/trickle và tổng deadline, phân biệt per-read-idle với end-to-end.
- [ ] Retry chỉ áp cho trường hợp được phép; có attempt budget, backoff và total timeout.
- [ ] Với POST có side effect, dùng idempotency key/reconciliation và test side effect thực sự.
- [ ] Lỗi remote không bị chuyển thành giá mặc định hoặc object giả hợp lệ.
- [ ] Khi scope gồm DB, dùng PostgreSQL Testcontainers, query row sau boundary commit/rollback.
- [ ] Không để `@Transactional` test wrapper che trạng thái committed hoặc after-commit behavior.
- [ ] Fixture có requestKey/correlation riêng, không dùng dữ liệu lẫn từ test khác.
- [ ] HTTP stub dùng port động, lifecycle khớp Spring context, không để response queue từ case trước.
- [ ] Fault injection không phá server/container dùng chung hoặc môi trường Docker toàn suite.
- [ ] Test logging có root cause/phase/correlation mà không lộ token, PII hoặc payment secrets.
- [ ] CI thực sự chạy `*IT` và có Docker/network runner phù hợp với case hạ tầng.
- [ ] Không dùng thời gian phản hồi tuyệt đối trên CI làm bằng chứng duy nhất của timeout semantics.

## 23. Tổng kết

**Connection timeout**, **response timeout** và **phản hồi không hoàn chỉnh** xảy ra ở các ranh giới khác nhau. TCP connect timeout bảo vệ việc thiết lập connection mới; response/read timeout bảo vệ việc chờ dữ liệu khi connection đã có; deadline tổng giới hạn một operation kể cả nhiều bước và retry. Một `HTTP 504` hoàn chỉnh là **HTTP status**, không phải lỗi TCP. Và một `HTTP 200` với body bị cắt, JSON sai hoặc thiếu trường bắt buộc **chưa phải kết quả nghiệp vụ thành công**.

Kiểm thử tích hợp đáng tin phải dùng fault injection đúng pha trên HTTP server/socket thật, quan sát tín hiệu WebClient và root cause, sau đó kiểm tra **trạng thái PostgreSQL đã commit** nếu thao tác tác động dữ liệu. Khi remote endpoint có side effect, timeout không cho biết chắc remote đã rollback; cần idempotency, retry budget và reconciliation theo hợp đồng. Kết hợp JUnit, Spring TestContext, PostgreSQL Testcontainers, fixture có ownership và timeout/diagnostics rõ ràng sẽ giúp bộ test phát hiện lỗi giao tiếp HTTP mà vẫn ổn định trong CI.
