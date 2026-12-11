# Interceptor, filter và trách nhiệm của từng lớp mở rộng

## 1. Bài toán: một HTTP client có mười cross-cutting concerns

Một dịch vụ Java tích hợp hệ thống thanh toán, vận chuyển và danh mục sản phẩm. Mỗi outbound HTTP request có thể phải đi qua mười chức năng: xác thực OAuth2, gắn correlation ID, giới hạn concurrency, điều tiết rate limit, retry có backoff, circuit breaker, timeout, ghi metrics, phân loại lỗi và lọc dữ liệu khỏi log. Trong dự án ban đầu, cả mười thứ được đặt trong một `ClientHttpRequestInterceptor` hoặc `ExchangeFilterFunction`.

Một thay đổi nhỏ gây sự cố dây chuyền:

- Interceptor tự retry POST tạo đơn hàng, server nhận **hai đơn**, vì không có idempotency contract.
- Filter lấy body response để log, lớp decoder sau thấy **body rỗng** hoặc Netty pooled buffers bị leak.
- Singleton HTTP client lấy token từ mutable field `currentUserToken`, nên request user A gửi credential của user B.
- Interceptor cho rằng `try/finally` sau `next.exchange(...)` đo toàn HTTP exchange, trong khi WebClient chỉ mới tạo `Mono` và chưa subscribe.
- Filter thêm header `Authorization` cho mọi URI, sau redirect có thể phát credential sang origin khác.
- Retry ở HTTP client, filter và business service nhân số attempts; metrics đếm *logical call* nhưng không thấy *network attempts*.
- Gắn `requestFactory`/`clientConnector` mới sau khi cấu hình interceptor làm mất pooling, TLS, proxy hoặc instrumentation đang hoạt động.

Vấn đề không phải thiếu interceptor, mà là **đặt sai trách nhiệm**. Một tầng mở rộng tốt phải có một mục đích rõ, biết mình ở trước/sau bước nào, hiểu request/response lifecycle, tự quản lý resource nếu mình tiêu thụ, và không can thiệp vào semantics nghiệp vụ ngoài hợp đồng.

Bài này thuộc chương **Thiết kế tầng tích hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu module là thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method, response, xác thực, timeout/retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Bài tập trung **interceptor, filter và trách nhiệm của từng lớp mở rộng**; không gộp mọi chính sách thành một “magic interceptor”.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt gateway/adapter nghiệp vụ, HTTP client facade, interceptor/filter, decorator, codecs, connector, connection pool và network policy.
2. Xác định lớp sở hữu *URI*, *authentication*, *idempotency*, *retry*, *deadline*, *error mapping*, *tracing*, *redaction* và *resource cleanup*.
3. Đọc vòng gọi trước/sau và tác động của việc thay đổi thứ tự interceptors/filters.
4. Viết `ClientHttpRequestInterceptor` cho Spring RestClient/RestTemplate và `ExchangeFilterFunction` cho Spring WebClient theo đúng lifecycle.
5. Phân biệt request initializer/default headers, `retrieve().onStatus(...)`, `exchangeToMono(...)` và transport hooks.
6. Hiểu cách Apache HttpClient 5 protocol/exec-chain interceptors, OkHttp application/network interceptors và Spring Cloud OpenFeign RequestInterceptor khác nhau.
7. Tránh logging/retry làm tiêu thụ one-shot bodies, leak `DataBuffer` hoặc tạo duplicate POST.
8. Thiết kế trách nhiệm observability, metrics cardinality, credentials isolation, redirects/SSRF và cancellation.
9. Kiểm thử thứ tự chain, error paths, redaction, một request/multiple attempts và concurrency bằng HTTP server stub.

**Ngữ cảnh phiên bản:** Java 17; Spring Framework 6.2.x/Boot 3.x; Spring Security 6.x khi có OAuth2 client; Project Reactor 3.x; Apache HttpClient 5.x; OkHttp 4.x/5.x. Một số APIs/overloads khác nhau theo phiên bản. Hostnames `example.invalid` và domain DTO trong ví dụ chỉ là placeholders, không dùng để gọi thực tế.

## 2. Các thuật ngữ không đồng nghĩa

| Khái niệm | Trách nhiệm chính | Có thể nhìn thấy gì? | Không nên làm gì? |
|---|---|---|---|
| **Integration gateway/adapter** | Định nghĩa operation, contract, DTO, validation và business error | Business input/output, upstream contract | Ẩn mọi retry/idempotency trong transport |
| **Client facade** (`RestClient`/`WebClient`/`HttpClient`) | Dựng HTTP request, chọn URI/method/body, nhận status/headers | Request/response ở HTTP abstraction | Tự quyết business authorization |
| **Interceptor** (blocking) | Bọc một execution đồng bộ; sửa metadata/quan sát result | Request headers, body representation, response | Giữ state của user khác trong singleton |
| **Exchange filter** (reactive) | Biến đổi/short-circuit `Mono<ClientResponse>` | ClientRequest/ClientResponse và reactive lifecycle | Block, đọc body rồi bỏ không release |
| **Decorator** | Bọc gateway/operation với policy | Operation inputs, attempts, business result | Vô tình thay semantics side effects |
| **Request initializer** | Thiết lập request mặc định trước execution | Request object/header | Bắt HTTP response hoặc retry |
| **Status/error handler** | Chuyển HTTP response thành lỗi có kiểu | Status, headers, error payload | Giấu 429/503 thành 200 |
| **Codec/message converter** | Encode/decode JSON/CBOR/text/byte stream | Body bytes ↔ DTO | Gắn token, retry |
| **Connector/request factory** | Quản lý HTTP transport và resource | Connections, TLS/proxy, pool, wire IO | Quyết định “409 là duplicate order” |
| **Connection pool** | Tái sử dụng/giới hạn connection | Socket/HTTP2 streams/lease | Làm cookie/session cache |
| **HTTP server filter** | Xử lý inbound requests tại server | Incoming servlet/WebFlux exchange | Giả sử nó tự áp lên outbound HTTP client |
| **Service mesh/egress proxy** | Network policy, mTLS, routing, telemetry theo hop | Network flows/proxy headers | Thay application auth/authorization |

**Một nguyên tắc quan trọng:** từ “filter” trong Spring có thể là `WebFilter` (inbound server-side) hoặc `ExchangeFilterFunction` (outbound WebClient). `OncePerRequestFilter`/Servlet `Filter` không tự can thiệp outbound `RestClient`. Chọn đúng API theo chiều lưu lượng.

## 3. Sơ đồ trách nhiệm: nghiệp vụ đến TCP/TLS

```mermaid
flowchart TD
    B["Business service: createOrder"] --> G["PartnerOrderGateway: DTO/contract/idempotency"]
    G --> P["Operation policies: deadline, retry, circuit breaker"]
    P --> H["RestClient or WebClient: request, response"]
    H --> F["Request interceptors / exchange filters"]
    F --> C["Codecs and status mapping"]
    C --> T["HTTP request factory / connector"]
    T --> N["Transport: DNS, TCP, TLS, proxy, pool, HTTP/2"]
    N --> S["Partner API"]
    O["Micrometer Observation / tracing"] -. "Cross-cutting observations" .-> H
    Q["Security: destination allowlist and identity"] -. "Enforced at correct boundaries" .-> G
    Q -. "Enforced at connect/redirect" .-> T
```

Sơ đồ là **mô hình trách nhiệm** chứ không cam kết đúng thứ tự gọi internals của mọi framework. Chẳng hạn JSON encoding có thể xảy ra trong giai đoạn chuẩn bị request body, trong interceptor chain hoặc khi subscribe tới connector tùy client/backend. Khi cần quan sát chính xác byte-level timing, kiểm implementation và test trên transport thực.

### 3.1. Một concern có thể cần hai lớp hợp tác

Ví dụ OAuth2:
- **Gateway** xác định tenant/user, scopes và đối tác được phép gọi.
- **Auth component** lấy token từ `OAuth2AuthorizedClientManager` và refresh/renew theo policy.
- **Interceptor/filter** gắn bearer token cho request tới **đích hợp lệ**.
- **Connector/TLS layer** bảo đảm kênh TLS, hostname verification và không leak token qua redirects.
- **Business service** không log secret, kiểm quyền đầu vào trước khi gọi gateway.

Đặt toàn bộ vào một `filter` không tự bảo đảm các quyền khác đã được kiểm.

### 3.2. Lựa chọn extension point theo dữ liệu có sẵn

Hỏi bốn câu:
1. Tác vụ cần biết **business meaning** (ví dụ “tạo đơn hàng có thể retry?”)? Nếu có, đặt ở gateway/operation decorator.
2. Tác vụ chỉ cần **HTTP headers/status/URI**? Interceptor/filter là ứng viên.
3. Tác vụ cần **byte-level IO, connection, TLS, pooled buffer**? Cấu hình transport/connector.
4. Tác vụ cần **network/destination enforcement** vượt quá application? Egress proxy/firewall/hostname verification.

## 4. Bảng quyền sở hữu theo concern

| Concern | Lớp chủ trì | Interceptor/filter nên làm | Không nên để extension làm |
|---|---|---|---|
| URI, method, API version | Partner gateway | Gắn headers kỹ thuật nếu cần | Tự đổi host sang nơi không allowlist |
| Request/response DTO | Gateway + converter | Không sửa business payload ngầm | Deserialize rồi mutate bất kỳ JSON |
| OAuth2 Bearer | Credential provider + auth filter | Gắn token đúng user/client-registration | Một token global cho mọi users |
| Trace/correlation | Observation/tracing | Propagate standardized headers | Dùng raw session ID làm trace ID |
| Idempotency key | Business operation | Chuyển key đã tạo **một lần** vào header | Tạo UUID mới mỗi network attempt |
| Retry | Operation resilience policy | Chỉ kích hoạt retry có điều kiện/hợp đồng | Retry mọi POST/401/429 vô hạn |
| Rate limiter | Partner/attempt policy | Chặn hoặc delay trước outbound attempt | Giữ permit vô hạn khi cancel |
| Bulkhead | Partner capacity policy | Giới hạn concurrent calls/attempts | Dùng pool size như business quota |
| Circuit breaker | Partner dependency boundary | Bảo vệ upstream, phân loại failure | Coi lỗi validation 422 như outage |
| Timeout/deadline | Operation + transport | Propagate remaining budget | Một `Mono.timeout` thay DNS/connect/TLS timeouts |
| HTTP error mapping | Gateway/error decoder | Chuyển status thành typed technical errors | Gộp 404/409/429 thành “unknown 500” |
| Metrics/logging | Observation + redaction | Ghi method, route template, status, latency | Log bearer/cookie/body/file/PII |
| Request compression/encoding | Codec/transport config | Có thể set Accept-Encoding/negotiation | Tự nén body hai lần |
| HTTP cache | Cache-aware transport / app policy | Quan sát hit/miss theo scope | Cache user A result cho user B |
| Cookie jar | Identity-scoped store | Không copy Set-Cookie sang request mù | Share user session trong singleton |
| TLS/mTLS/proxy/pool | Connector/request factory | Không đụng trust-all/protocol internals | Vượt hostname verification |
| Redirect | Transport + destination policy | Có thể từ chối/định hướng | Forward Authorization sang origin khác |
| Cancellation/body cleanup | Layer **sở hữu** resource | Truyền cancellation và release khi tiêu thụ | Bỏ response body không drain/release |

**Thiết kế tốt:** lớp càng thấp càng biết ít về business, lớp càng cao càng ít đụng bytes/connection internals. Tồn tại ngoại lệ khi cần request signing/hashing byte-level; đó phải là extension chuyên dụng có hợp đồng replayability/resource rõ.

## 5. Chuỗi interceptor/filter là một ngăn xếp gọi

Giả sử có ba extensions:

```text
A = correlation / observation
B = authentication
C = wire metadata / custom policy
T = transport
```

Thứ tự lý thuyết (ví dụ A là outermost):

```text
request phase:  A -> B -> C -> T
response phase: T -> C -> B -> A
exception:      T throws -> C handles/propagates -> B -> A
```

```mermaid
sequenceDiagram
    participant S as Service
    participant A as Filter A
    participant B as Filter B
    participant C as Filter C
    participant T as Transport
    S->>A: request
    A->>B: next
    B->>C: next
    C->>T: execute
    T-->>C: response
    C-->>B: response
    B-->>A: response
    A-->>S: response
```

### 5.1. Vì sao thứ tự ảnh hưởng chức năng?

- **Authentication trước signing:** request signing cần nhìn thấy những headers nằm trong canonical signature, nhưng bearer token có thể **không** được phép ký hoặc log. Quyết định theo partner contract.
- **Rate limiter trong retry:** mỗi HTTP attempt phải chiếm quota nếu upstream tính requests; nếu limiter ở ngoài retry loop, một logical call với 3 attempts có thể chỉ tốn một permit.
- **Observation outer vs inner retry:** outer đo một logical call; inner đo từng HTTP attempt. Dùng tên metric khác để không cộng nhầm.
- **Logging ngoài/ trong auth:** logger ngoài auth có thể không nhìn thấy token, nhưng không phụ thuộc vào vị trí đó để bảo mật; **luôn redact**.
- **Cache ngoài token exchange:** một cache ở sai tầng có thể trả cached response dù user đã mất quyền.
- **Timeout ở outer operation:** bao gồm backoff và multiple attempts; per-attempt transport timeout chỉ giới hạn từng attempt.

### 5.2. Request header “của ai” được thắng?

Nếu có nhiều extensions cùng gọi `headers.set("X-Request-ID", ...)`, kết quả phụ thuộc thứ tự. Định nghĩa **một owner duy nhất** của header quan trọng. Đừng dựa vào “interceptor cuối cùng sẽ sửa đúng” khi thêm một library auto-configured sau này.

### 5.3. Không giả định retry gọi lại toàn bộ chain

Retry nằm tại **vị trí nào** trong chain sẽ gọi lại các lớp ở phía **bên trong** nó; lớp ở ngoài có thể chỉ chạy một lần. Với WebClient/Reactor, `retryWhen` resubscribe tới publisher upstream tương ứng, nên semantics còn phụ thuộc publisher cold/hot và thời điểm request/token/body được tạo.

Test phải đếm actual calls ở mỗi extension và tại HTTP stub, không chỉ đọc config order.

## 6. Quy tắc thiết kế một extension nhỏ

Một interceptor/filter nên đáp ứng:

1. **Một nhiệm vụ dễ giải thích** bằng một câu.
2. **Trật tự rõ** trong chain, không phụ thuộc implicit registration bí mật.
3. **Không giữ state mutable của request** trong singleton object.
4. **Bảo toàn semantics** của method, URI, content-type, idempotency key và body nếu không được giao quyền sửa.
5. **Không log secrets**, kể cả khi xử lý exception.
6. **Không nuốt lỗi** thành success giả.
7. **Không tự retry POST/PUT** khi business layer chưa cho phép.
8. **Không tiêu thụ response body** nếu không trả lại một response được xây đúng và release resources.
9. **Không block event loop** trong reactive filter.
10. **Không thay transport owner/lifecycle** hoặc đóng pooled connection mình không sở hữu.
11. **Cancellation/timeout** được truyền và cleanup đúng.
12. **Có tests độc lập** cho success, 4xx, 5xx, I/O failure, cancellation và concurrency.
13. **Composition** với extensions khác cho kết quả dự đoán được.
14. **Chỉ dùng low-cardinality metrics tags** và bounded log fields.
15. **Không bypass allowlist/TLS/authorization** vì “đây chỉ là interceptor”.

## 7. Spring RestClient: ClientHttpRequestInterceptor là gì?

Spring Framework 6.2 sử dụng interface:

```java
@FunctionalInterface
public interface ClientHttpRequestInterceptor {
    ClientHttpResponse intercept(
        HttpRequest request,
        byte[] body,
        ClientHttpRequestExecution execution)
        throws IOException;
}
```

`RestClient.Builder.requestInterceptor(...)` đưa một interceptor vào cuối chain; `requestInterceptors(Consumer<List<...>>)` cho phép inspect/sửa thứ tự. `RestTemplate` cũng dùng interface này.

Với một request, interceptor có thể:
- Đọc URI/method/headers.
- Thêm header bằng `request.getHeaders().set(...)` khi mutable theo wrapper.
- Gọi `execution.execute(request, body)` **đúng một lần** trong trường hợp không có chính sách khác.
- Nhận `ClientHttpResponse` và xem status/headers.
- Ném `IOException` hoặc technical exception.
- Trả response để framework tiêu thụ/đóng theo lifecycle đúng.

**Điều cần nhớ:** tham số body là `byte[]` theo contract interceptor. Không dùng interceptor kiểu này để chứng minh file upload 5 GiB là zero-copy/unbuffered. Cấu hình buffering/streaming cụ thể tùy Spring version và request factory; custom body logging/hashing có thể gây memory pressure nghiêm trọng.

## 8. RestClient interceptor: request ID và thời gian exchange

Ví dụ sau không đọc body, không log secret và chỉ gọi `execution.execute` một lần:

```java
public final class PartnerRequestMetadataInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution)
            throws IOException {

        // Mỗi HTTP attempt tự có một technical request ID.
        // Business operation ID/idempotency key do gateway sở hữu.
        request.getHeaders().set(
            "X-Client-Attempt-ID", UUID.randomUUID().toString());

        long started = System.nanoTime();
        try {
            ClientHttpResponse response =
                execution.execute(request, body);

            long durationNanos =
                System.nanoTime() - started;

            // Ghi metric theo method + sanitized route template,
            // tránh raw URI/query chứa PII/token.
            recordStatusAndDuration(
                request.getMethod(),
                response.getStatusCode().value(),
                durationNanos);
            return response;

        } catch (IOException | RuntimeException ex) {
            recordFailureAndDuration(
                request.getMethod(),
                ex.getClass().getSimpleName(),
                System.nanoTime() - started);
            throw ex;
        }
    }

    private void recordStatusAndDuration(
            HttpMethod method, int status, long nanos) {
        // App-owned metrics adapter, only bounded tags.
    }

    private void recordFailureAndDuration(
            HttpMethod method, String error, long nanos) {
        // No token/body logging.
    }
}
```

**Hạn chế đo lường:** thời gian từ `execution.execute` đến response có thể **không bao gồm việc lớp ngoài đọc và deserialize toàn bộ response body** vì `ClientHttpResponse` còn được xử lý sau khi interceptor trả về. Nếu SLO cần end-to-end body consumption, instrument ở client observation/operation decorator. Không gọi metric trên trước rồi tự khẳng định đã đo “download hoàn tất”.

### 8.1. Có nên tạo UUID mới ở mỗi interceptor?

Một `X-Client-Attempt-ID` có thể là ID **mỗi HTTP attempt** để debug. Nó khác `Idempotency-Key`, vốn phải cố định **qua retries của cùng logical operation**. Không tạo `Idempotency-Key` trong request interceptor mỗi lần gọi `execute` nếu API dùng key để chống duplicate.

### 8.2. Đừng close response trước khi caller đọc

`ClientHttpResponse` thuộc lifecycle tiêu thụ của `RestClient`. Nếu interceptor viết:

```java
try (ClientHttpResponse response =
         execution.execute(request, body)) {
    return response; // SAI: response đã bị đóng khi return!
}
```

lớp decoder sau sẽ gặp body stream đóng. Trả response nguyên vẹn; nếu interceptor **tự short-circuit** hoặc ném exception sau khi nhận response mà không chuyển nó ra, nó phải đóng/cleanup response theo API contract.

## 9. Cấu hình RestClient theo đối tác

```java
@Configuration(proxyBeanMethods = false)
public class PartnerRestClientConfig {

    @Bean
    RestClient inventoryRestClient(
            RestClient.Builder builder,
            ClientHttpRequestFactory inventoryRequestFactory,
            ObservationRegistry observationRegistry) {

        return builder.clone()
            .baseUrl(
                "https://inventory.partner.example.invalid")
            .requestFactory(inventoryRequestFactory)
            .requestInterceptor(
                new PartnerRequestMetadataInterceptor())
            .observationRegistry(observationRegistry)
            .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

**Giải thích:**
- `RestClient.Builder` có thể do Spring Boot cung cấp với Micrometer, converters, customizers và SSL bundle settings; dùng bản sao khi muốn adapter-specific config.
- Request factory là nơi cấu hình **pool, connect/response timeouts, TLS/mTLS, proxy và redirect policy**. Nó không phải nơi đặt DTO mapping.
- `ObservationRegistry` tạo HTTP client observations theo Spring/Micrometer; không tự điền business tags giá trị vô hạn.
- `defaultHeader` cho header ít biến đổi theo partner; bearer token/user cookie không phải default chung cho singleton multi-user.
- Nếu muốn giới hạn **partner host allowlist**, kiểm ở gateway và tại connector/redirect boundary; `baseUrl` riêng không đủ khi caller được dùng arbitrary absolute URI.

`RestClient.Builder.clone()` được hỗ trợ trong Spring 6.x; nếu môi trường dependency khác, kiểm chính Javadoc trước khi dùng. Không dùng chung mutable Builder giữa nhiều cấu hình được sửa đồng thời.

### 9.1. Cấu hình bean factory cũng cần bảo vệ

Không trộn một RestClient có `requestFactory` được tạo bằng JDK client với một SSL bundle customization sau đó **thay request factory**, làm mất config pooling/proxy/redirect đã kiểm. Khi Boot/customizers thay transport, hãy integration-test kết nối, certificate hostname, timeouts và metrics bằng backend thực.

## 10. Request initializer, defaultRequest và interceptor khác nhau

`RestClient.Builder.requestInitializer(ClientHttpRequestInitializer)` dùng để khởi tạo request metadata trước execution. `defaultRequest(Consumer<RestClient.RequestHeadersSpec<?>>)` cung cấp defaults cho request fluent spec (API/generic type theo Spring version). `requestInterceptor` tham gia thực sự vào execution chain và có thể xem `ClientHttpResponse`.

| Điểm mở rộng | Khi chạy | Có access response? | Sử dụng phù hợp |
|---|---|---|---|
| `defaultHeader` | Builder/request setup | Không | Accept/User-Agent cố định |
| `defaultRequest` | Trước khi gửi request | Không | Defaults trên request spec |
| `requestInitializer` | Khi ClientHttpRequest được tạo | Không | Header kỹ thuật/initial settings |
| `requestInterceptor` | Khi HTTP execution | **Có**, qua `execution.execute` | Correlation, trace, policies không cần body semantics |
| `defaultStatusHandler` | Khi nhận response theo `retrieve` | Response status/body theo handler | Map 4xx/5xx |
| `retrieve().onStatus(...)` | Riêng operation | Status/headers/body | Partner-specific error mapping |
| `exchange(...)` | Direct low-level callback | Full client response theo API | Custom read/error logic, explicit ownership |
| `ClientHttpRequestFactory` | Transport creation/execution | Socket-level/implementation | Pool, TLS, proxy, timeout |

**Đừng thay `defaultStatusHandler` bằng interceptor chỉ vì muốn map 404 thành `ProductNotFound`.** Gateway biết business contract hơn generic interceptor. Cũng không đặt mandatory destination security check chỉ trong một per-request optional `onStatus`.

## 11. RestClient error mapping: tách status khỏi cross-cutting interceptor

Ví dụ API inventory quy định 404 là không tìm thấy sản phẩm, 409 là xung đột version, 429 là rate limited:

```java
public ProductDto getProduct(String id) {
    return inventoryRestClient.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
            status -> status.value() == 404,
            (request, response) -> {
                throw new ProductMissingException(id);
            })
        .onStatus(
            status -> status.value() == 429,
            (request, response) -> {
                throw new PartnerRateLimitedException(
                    response.getHeaders()
                        .getFirst(HttpHeaders.RETRY_AFTER));
            })
        .body(ProductDto.class);
}
```

`ProductMissingException` và `PartnerRateLimitedException` là application exceptions cần được định nghĩa; code là ví dụ về trách nhiệm, không phải một adapter hoàn chỉnh. Đối với 429, parse `Retry-After` chuẩn (delay seconds hoặc HTTP-date), cap deadline, không auto retry ngay trong status handler.

### 11.1. defaultStatusHandler khác exchange callback

Với Spring RestClient, `retrieve()` áp status handlers; `exchange(...)` cho người viết callback quyền xử lý response trực tiếp và status handlers của `retrieve()` không tự áp lên `exchange` theo API. Nếu đổi một gateway từ `retrieve` sang `exchange` để đọc headers mà quên error mapping, 404 có thể bị coi là success. Test cả hai đường.

### 11.2. Không nuốt error response body

Nếu handler đọc body lỗi để extract partner error code, đặt size limit và xử lý charset/JSON parse. Không đọc 2 GiB error body vào memory. Với `ClientHttpResponse`, cleanup phải do handler/framework thực hiện đúng; không consume rồi cố đưa nguyên input stream đã hết cho decoder khác.

## 12. RestClient interceptor: vì sao body logging nguy hiểm?

Một interceptor nhận `byte[] body` dễ khiến người viết:

```java
// Chống mẫu: lộ credentials/PII, tăng heap/copy cost.
logger.debug("Request body: {}", new String(
    body, StandardCharsets.UTF_8));
```

Rủi ro:

- `body` có thể là JSON password/token, PII, file upload hoặc tài liệu mật.
- Binary bytes chuyển thành String vừa sai encoding vừa mở thêm copies.
- HTTP client/request factory có thể phải materialize request body để interceptor nhìn thấy; một file lớn gây OOM.
- Header `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization` và signed query cũng có thể bị lộ nếu log URL/headers.
- Logging ở từng retry có thể nhân dữ liệu bí mật ra nhiều logs.
- Response body thường là one-shot InputStream; đọc để log làm caller không còn bytes để decode nếu không thiết kế buffering/wrapper đúng.

**Khuyến nghị:** log method, sanitized endpoint *template*, HTTP status, request/attempt ID, elapsed time và bounded error class. Chỉ bật payload diagnostics trong môi trường kiểm soát với fixtures **không nhạy cảm**, size limit, access controls và retention policy. Không dùng full-body wiretap trong production.

### 12.1. Header redaction phải có default denylist/allowlist

Nên dùng allowlist những metadata **được phép log** thay vì log mọi header rồi chỉ xóa `Authorization`:

```text
Allowed:
  method=GET
  route=/v1/products/{id}
  upstream=inventory
  status=200
  duration_ms=...
  retry_attempt=2

Never log raw:
  Authorization, Cookie, Set-Cookie,
  Proxy-Authorization, X-API-Key,
  signed URL query, request/response body,
  Idempotency-Key if business-sensitive
```

Ngay cả `X-Request-ID` từ caller cũng có thể chứa arbitrary strings; validate length/charset trước log/propagate.

## 13. Spring WebClient: ExchangeFilterFunction không phải interceptor đồng bộ

Spring `WebClient` đăng ký filter bằng `WebClient.Builder.filter(ExchangeFilterFunction)` hoặc điều chỉnh chain qua `filters(list -> ...)`. Contract:

```java
@FunctionalInterface
public interface ExchangeFilterFunction {
    Mono<ClientResponse> filter(
        ClientRequest request, ExchangeFunction next);
}
```

- `ClientRequest` chứa method, URL, headers, cookies, attributes và body inserter.
- `ExchangeFunction` đại diện cho bước tiếp theo trong HTTP exchange chain.
- `next.exchange(request)` trả `Mono<ClientResponse>`, không phải một `ClientResponse` đã có sẵn.
- `ClientResponse` chứa status, headers, cookies, body as publisher.
- Bản thân việc **tạo Mono** không nhất thiết bắt đầu network I/O; request bắt đầu khi pipeline được subscribe.
- Filter có thể **short-circuit** mà không gọi `next`, nhưng cần lý do/chính sách rõ và không trả response giả làm 2xx khi upstream chưa được gọi.

### 13.1. Ví dụ thêm metadata vào request

```java
ExchangeFilterFunction clientMetadata =
    (request, next) -> {

        ClientRequest enriched =
            ClientRequest.from(request)
                .header("X-Integration-Client", "catalog-v1")
                .build();

        return next.exchange(enriched);
    };

WebClient catalog = WebClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .filter(clientMetadata)
    .build();
```

Đây là ví dụ Spring Framework 6.x. Trong ứng dụng thực tế, `X-Integration-Client` phải là metadata được đối tác cho phép, không chứa user ID/token và không phá signature. Không dùng `ClientRequest.from(request).url(untrustedUri)` để âm thầm đổi origin của request.

### 13.2. Filter order có thể thay đổi trong mutate()

```java
WebClient filtered = catalog.mutate()
    .filters(filters -> {
        // Chèn vào đầu danh sách filter của client mới.
        filters.add(0, observationFilter);
    })
    .build();
```

`observationFilter` là filter do application tạo, ở ví dụ này chưa định nghĩa. `mutate()` tạo một client cấu hình mới, không sửa đối tượng WebClient cũ; trong môi trường Spring Boot, cần kiểm customizers và thứ tự khi compose clients. Không mutate liên tục theo user request nếu việc đó tạo một network connector/pool mới hoặc làm khó lifecycle.

### 13.3. Filter khác defaultStatusHandler

`WebClient.Builder.defaultStatusHandler(...)` đăng ký default status mapping cho `retrieve()`. Theo Javadoc Spring, default handlers **không áp trên `exchangeToMono()/exchangeToFlux()`**, vì callback nắm response trực tiếp. Filter ở exchange level có thể xem status của mọi exchange, nhưng nghiệp vụ thường nên map status trong gateway/`onStatus` để tránh generic behavior sai cho endpoint khác.

## 14. WebClient filter: thêm correlation ID theo Reactor Context

Trong reactive service, một HTTP call có thể chuyển threads. `ThreadLocal`/`MDC` không tự giữ đúng identity khi pipeline đi qua schedulers. Dùng `Reactor Context` hoặc observation/tracing context propagation đã được framework cấu hình.

```java
ExchangeFilterFunction correlationFilter =
    (request, next) ->
        Mono.deferContextual(context -> {

            String correlation = context.getOrDefault(
                "correlationId", "missing");

            // Correlation do trusted boundary tạo/validate.
            ClientRequest enriched =
                ClientRequest.from(request)
                    .headers(h -> h.set(
                        "X-Correlation-ID", correlation))
                    .build();

            return next.exchange(enriched);
        });

WebClient orders = WebClient.builder()
    .baseUrl(
        "https://orders.partner.example.invalid")
    .filter(correlationFilter)
    .build();

// Một ví dụ scope theo subscription:
Mono<OrderDto> order = orders.get()
    .uri("/v1/orders/{id}", orderId)
    .retrieve()
    .bodyToMono(OrderDto.class)
    .contextWrite(ctx -> ctx.put(
        "correlationId", safeCorrelationId));
```

`safeCorrelationId` là ID đã được tạo/kiểm tại boundary. `orderId` và `OrderDto` là dữ liệu ứng dụng. Không cho user cung cấp arbitrary megabyte header, newline hay secrets trong correlation ID.

### 14.1. Tại sao deferContextual nằm trong filter?

Nếu đọc `Context` lúc khởi tạo bean, chưa có subscriber context. Nếu lấy từ một field global, có nguy cơ request của user khác. `Mono.deferContextual` lấy context **khi subscribe** và chỉ trong chain đang chạy, giúp truyền per-request metadata mà không dùng mutable singleton.

### 14.2. Context không tự truyền qua mọi async library

`Reactor Context` gắn với reactive subscription, không phải biến global có sẵn trong JDBC thread, CompletableFuture callback hoặc manual `subscribe()`. Khi chuyển sang imperative code, cần context-propagation configuration/hook được kiểm thử hoặc truyền metadata tường minh qua method arguments. Không dùng context để thay **authenticated principal validation** ở gateway boundary.

### 14.3. Tracing nên dùng library thay vì tự phát header

Các tracing libraries biết `traceparent` (W3C Trace Context), span lifecycle và propagation đúng. Tự tạo một `traceparent` trong filter có thể làm đứt distributed trace hoặc ghi đè parent context. Nếu dùng Micrometer Tracing/OpenTelemetry, ưu tiên automatic instrumentation và chỉ thêm custom business correlation header khi partner contract đòi hỏi.

## 15. WebClient response lifecycle: chuyển tiếp hoặc release body

Một `ExchangeFilterFunction` có thể nhìn response status trước khi gateway gọi `retrieve().bodyToMono(...)`. Nhưng **body là stream có ownership**, không phải chuỗi có thể đọc đi đọc lại.

### 15.1. Filter quan sát status và trả response nguyên vẹn

```java
ExchangeFilterFunction responseStatusMetric =
    (request, next) ->
        next.exchange(request)
            .doOnNext(response -> {
                recordHttpStatus(
                    request.method(),
                    response.statusCode().value());
            });
```

`recordHttpStatus` là helper ghi **bounded labels** do app định nghĩa, không chứa raw user URLs. `doOnNext` **không consume body**; do đó `retrieve()`/`exchangeToMono` phía sau còn quyền đọc response. Đây chưa phải end-to-end body latency metric, chỉ là status observation.

### 15.2. Filter chuyển 429 thành error có quản lý body

```java
ExchangeFilterFunction rateLimitFilter =
    (request, next) ->
        next.exchange(request)
            .flatMap(response -> {
                if (response.statusCode().value() == 429) {
                    return response.createException()
                        .flatMap(Mono::error);
                }
                return Mono.just(response);
            });
```

`createException()` tạo error có status/headers và có thể đọc/giới hạn body theo Spring codec configuration. Filter giữ lỗi HTTP thành exception để gateway/resilience layer phân loại. **Không** vô điều kiện trả `Mono.error(new Exception(...))` rồi bỏ nguyên response mà chưa consume/release body. Với error bodies cực lớn, đặt `maxInMemorySize`/size policy và không log raw exception message nếu nó chứa payload nhạy cảm.

### 15.3. Nếu filter bỏ response để thử lại, phải release

Ví dụ ý tưởng auth refresh cho một GET replayable:

```java
ExchangeFilterFunction refreshOnce =
    (request, next) ->
        next.exchange(request)
            .flatMap(response -> {

                if (response.statusCode().value() != 401) {
                    return Mono.just(response);
                }

                // Không gửi lại body/credentials tùy ý.
                return response.releaseBody()
                    .then(refreshTokenForThisIdentity())
                    .flatMap(token -> {
                        ClientRequest retried =
                            ClientRequest.from(request)
                                .headers(h -> h.setBearerAuth(token))
                                .build();

                        return next.exchange(retried);
                    });
            });
```

`refreshTokenForThisIdentity()` là helper **giả định** dùng đúng authenticated identity/tenant, single-flight và policy; mã chỉ minh họa lifecycle `releaseBody()`. **Không dùng trực tiếp** cho mọi request vì:
- Có thể retry POST/PATCH không idempotent.
- Token cũ có thể bị revoke hoặc 403 là không đủ scope.
- Nó có thể refresh vô hạn khi filter bị lồng/retry ở lớp khác.
- Body publisher có thể one-shot.
- Redirect/destination cần được kiểm lại trước khi gắn token.
- Cần giới hạn **một lần refresh** theo logical operation.
- Các clients OAuth2 chuẩn đã có token manager/failure handler được hỗ trợ, nên đừng tái tạo logic auth trong generic filter.

**Nguyên tắc:** một filter xử lý/loại response phải **consume/release** body, còn filter chuyển tiếp response không được đóng nó trước khi caller tiêu thụ.

### 15.4. Đọc body rồi “dán lại” không phải thao tác miễn phí

Nếu filter dùng `response.bodyToMono(String.class)` rồi tạo một `ClientResponse` mới với body String, nó đã:
- Buffer cả body trong memory.
- Thay semantics streaming/backpressure.
- Có thể mất headers/trailers/cookies nếu rebuild sai.
- Thay charset/compression/byte representation.
- Gây leaks/double release nếu pooled buffers ownership sai.
- Làm sai timeout khi body nhiều GiB.

Chỉ làm response wrapping khi có yêu cầu cụ thể, body size cap, tests và ownership rõ; thường tốt hơn đặt DTO validation/logging ở **gateway** sau decode.

## 16. WebClient: retry nằm ở đâu trong reactive pipeline?

Một source:

```java
Mono<ProductDto> read =
    catalog.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .bodyToMono(ProductDto.class);
```

Nếu gắn `retryWhen(...)`:

```java
Mono<ProductDto> retried =
    read.retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(PartnerTransientException.class::isInstance));
```

`PartnerTransientException` phải được gateway tạo từ **những lỗi thực sự transient** (429 có budget/Retry-After, 502/503/504, network I/O theo contract). `Retry.backoff(2,...)` ở Reactor có nghĩa **tối đa 2 retries thêm** sau attempt đầu, không phải 2 attempts tổng cộng.

Khi resubscribe, request có thể được phát lại; điều đó chỉ an toàn với operation và body replayable. Không dùng `retryWhen` chung mọi exceptions: JSON mapping error, 401 wrong account, 403, 404, 409, 422 hoặc cancellation thường không nên retry mù.

### 16.1. Retry đặt trong filter có phạm vi khác

```java
ExchangeFilterFunction innerRetry =
    (request, next) ->
        next.exchange(request)
            .retryWhen(
                Retry.backoff(2, Duration.ofMillis(100)));
```

**Không khuyến nghị snippet này** cho production: nó chỉ retry **exchange Mono** của phần downstream, có thể không thấy lỗi xảy ra khi gateway decode response body sau này, và không tự hiểu idempotency/429 logic. Lỗi status 503 được trả như `ClientResponse` thành công ở exchange level **trừ khi filter chuyển status thành error**. Cũng không biết `Retry-After` và có thể retry POST.

**Đặt resilience policy ở gateway/operation decorator** nơi biết method, business effect, body replayability và overall deadline. Chỉ dùng transport-level retry rất giới hạn và kiểm số attempts qua instrumentation.

### 16.2. Request token/correlation được tạo ở lần nào?

Khi một retry resubscribe, filters nằm bên trong sẽ có thể chạy lại, nhưng dữ liệu đóng vào `ClientRequest`/`Mono` có thể giữ nguyên hoặc được tái tạo tùy `defer`/builder. `Idempotency-Key` phải giữ **một giá trị cố định** qua attempts; bearer token có thể cần refresh hợp lệ; attempt ID có thể mới ở mỗi network exchange. Test không giả định tất cả fields đều tự đổi hoặc tự giữ.

### 16.3. Thứ tự Retry/Bulkhead/RateLimiter

Cho một operation đã được phép retry:

```text
TotalDeadline(
  CircuitBreaker(
    Retry(bounded, idempotent-only)(
      RateLimiter(each HTTP attempt)(
        Bulkhead(each HTTP attempt)(
          HTTP exchange
        )
      )
    )
  )
)
```

Đây là kiến trúc **minh họa**, không phải thứ tự bắt buộc cho mọi Resilience4j config. Các quyết định cần nêu:
- CircuitBreaker đo một logical call hay từng attempt?
- RateLimiter áp cho mỗi network attempt hay mỗi logical operation?
- Bulkhead giữ permit trong backoff hay chỉ khi đang network?
- Timeout có tính cả queueing, pool acquire, DNS/TLS, body và backoff?
- HTTP transport có auto-retry khác phía trong không?

Một sai thứ tự có thể dẫn tới retry storm hoặc giữ permit khi sleep.

## 17. OAuth2: dùng interceptor/filter từ Spring Security đúng phạm vi

Đối với Spring Security OAuth2 Client, đừng viết `tokenProvider.get()` + `Authorization` thủ công ở mọi service nếu framework có integration chuẩn. Chọn OAuth2 client phù hợp **execution model**:

| Environment | Integration được hỗ trợ | Scope cần kiểm |
|---|---|---|
| Spring RestClient + Servlet/imperative | `OAuth2ClientHttpRequestInterceptor` | `OAuth2AuthorizedClientManager`, principal, client registration |
| Spring WebClient + reactive | `ServerOAuth2AuthorizedClientExchangeFilterFunction` | Reactive manager, authorized client context |
| Spring WebClient trong Servlet app | `ServletOAuth2AuthorizedClientExchangeFilterFunction` | Servlet manager/repository/principal |
| JDK HttpClient trực tiếp | Application-managed OAuth2 token component | Manual header, retries, identity isolation |
| Apache/OkHttp | Token provider + client-specific interceptor | Credential scope and redirects |

### 17.1. RestClient với OAuth2ClientHttpRequestInterceptor

```java
@Bean
RestClient partnerRestClient(
        OAuth2AuthorizedClientManager authorizedClientManager) {

    OAuth2ClientHttpRequestInterceptor oauth =
        new OAuth2ClientHttpRequestInterceptor(
            authorizedClientManager);

    return RestClient.builder()
        .baseUrl(
            "https://inventory.partner.example.invalid")
        .requestInterceptor(oauth)
        .build();
}
```

Đây là **cấu hình tối giản** theo Spring Security OAuth2 Client. Production phải đặt `clientRegistrationId` và principal resolution cho đúng service-account/user identity, thiết lập OAuth2 authorized client storage, failure handler/token eviction và outbound URL allowlist. Nếu gọi nhiều partners, không gắn một registration/token làm default cho mọi request.

### 17.2. WebClient reactive OAuth2

```java
@Bean
WebClient partnerWebClient(
        ReactiveOAuth2AuthorizedClientManager manager) {

    ServerOAuth2AuthorizedClientExchangeFilterFunction oauth =
        new ServerOAuth2AuthorizedClientExchangeFilterFunction(
            manager);

    return WebClient.builder()
        .baseUrl(
            "https://inventory.partner.example.invalid")
        .filter(oauth)
        .build();
}
```

Mẫu code lấy từ cơ chế Spring Security reactive OAuth2 client; khi dùng `ReactiveOAuth2AuthorizedClientManager`, có thể cần thiết lập `ReactiveOAuth2AuthorizationFailureHandler` để loại authorized client đã invalid. Không mặc định mọi 401 sẽ tự refresh đúng và retry request. Đặc biệt thận trọng với `setDefaultOAuth2AuthorizedClient(true)` vì mọi outbound requests qua client có thể nhận token hiện tại, làm lộ credential nếu URI/redirect không được khóa.

### 17.3. Identity-scoped token cache

`AuthorizedClient` không phải một string token global. Token có scope/audience/principal/registration/expiry. Khi một WebClient singleton xử lý user A và B:
- Không lưu `lastAccessToken` trên instance filter.
- Không dùng mutable static field cho auth.
- Không lấy token của A từ ThreadLocal trong reactive subscriber B.
- Không tự “fall back” sang machine credential mạnh hơn khi user token thiếu, trừ khi business contract cho phép.
- Không gửi user token tới third-party URL do caller cung cấp.

Auth filter chỉ gắn đúng credential; **gateway vẫn phải authorize** caller và endpoint trước khi request phát.

## 18. Propagation và redaction headers trong multi-tenant integrations

Các headers thường xuất hiện:

| Header | Có thể propagate? | Quy tắc |
|---|---|---|
| `traceparent`/`tracestate` | Có, theo tracing library | Không tự thay parent span |
| `X-Correlation-ID` | Có nếu hợp đồng chấp nhận | Validate length/charset, không PII |
| `Authorization` | **Không copy inbound mặc định** | Mint/select outbound token đúng audience/scope |
| `Cookie` | Không copy mù | Domain/path/secure/tenant isolation |
| `X-API-Key` | Chỉ partner credential riêng | Secret manager, redact |
| `Idempotency-Key` | Có theo logical operation contract | Stable qua retries, không tạo per attempt |
| `X-Forwarded-For`/`Forwarded` | Không propagate arbitrary inbound | Trust proxy boundary |
| `Host` | Connector/HTTP layer | Không tự override để SSRF/virtual host bypass |
| `Content-Length` | Body encoder/transport | Không tự set khi streaming/unknown length |
| `Accept` | Gateway/codec | Content negotiation |
| `User-Agent` | Client identity không nhạy cảm | Versioned, không chứa user info |
| `Retry-After` | Response header | Parse numeric seconds hoặc HTTP-date |
| `ETag`/`If-None-Match` | Cache/conditional layer | Representation-specific, không thay business version |

### 18.1. Header origin trust là một phần hợp đồng

Một client vừa gọi `https://billing.partner.example.invalid` vừa có khả năng gọi arbitrary URI qua `.uri(URI)` sẽ khiến default auth header nguy hiểm. Hãy có **client per trust boundary**, route allowlist và egress checks. Một builder `baseUrl` không ngăn caller cung cấp absolute URI thay thế; application contract phải cấm nếu không được phép.

### 18.2. Không chuyển JWT từ incoming sang outgoing tùy tiện

JWT của người dùng thường có `aud` dành cho service hiện tại, không phải đối tác. Forwarding nó sang partner có thể vi phạm audience/scopes/privacy. Khi cần delegated access, dùng token exchange/on-behalf-of flow theo identity provider và API contract. Authentication không đồng nghĩa authorization tới mọi upstream.

## 19. WebClient filter và Reactor Netty transport: đặt hook đúng tầng

Ví dụ `WebClient` dùng Reactor Netty connector có pool và response timeout:

```java
ConnectionProvider provider =
    ConnectionProvider.builder("inventory-pool")
        .maxConnections(50)
        .pendingAcquireMaxCount(100)
        .build();

HttpClient netty = HttpClient.create(provider)
    .responseTimeout(Duration.ofSeconds(5));

ReactorClientHttpConnector connector =
    new ReactorClientHttpConnector(netty);

WebClient client = WebClient.builder()
    .baseUrl(
        "https://inventory.partner.example.invalid")
    .clientConnector(connector)
    .filter(correlationFilter)
    .build();
```

`ConnectionProvider`/`HttpClient` thuộc Reactor Netty, `ReactorClientHttpConnector` thuộc Spring WebFlux. Trong production, **quản lý vòng đời pool** (`provider.dispose()` khi app shutdown) hoặc sử dụng Reactor Netty global resources theo chiến lược một lần duy nhất. Không tạo ConnectionProvider mới trong mỗi outbound request.

### 19.1. ResponseTimeout không phải tổng job timeout

`responseTimeout` của Netty là transport-level response timeout với semantics của backend. Nó không nhất thiết là deadline bao cả queue wait, DNS/TLS, toàn file upload/download, backoff và mọi retries. Dùng operation deadline ở scope gateway và network phase timeouts riêng.

### 19.2. TLS/mTLS/proxy nằm ở connector

Không cài `trustAll` hoặc tắt certificate hostname validation trong một filter — filter không phải lớp tin cậy cho TLS. Configura SSL context, key/trust material, DNS, proxy, connection pooling và redirect policy trong transport, sau đó integration-test bằng HTTPS test server đúng certificate/SAN.

### 19.3. Connection acquire timeout và bulkhead khác nhau

Pool `maxConnections=50` giới hạn connections, không đồng nghĩa 50 logical HTTP requests (HTTP/2 có nhiều streams/connection). Bulkhead ở gateway giới hạn in-flight business operations theo partner/tenant, còn pool limits bảo vệ sockets. Cần theo dõi cả two levels.

## 20. Filter short-circuit: khi nào được phép không gọi next?

`ExchangeFilterFunction` có thể trả `Mono.error(...)` hoặc một `ClientResponse` giả mà không gọi `next`. Điều này phù hợp trong một số điều kiện:

- Destination URI bị security allowlist từ chối.
- Bulkhead capacity hết và policy yêu cầu fail-fast.
- CircuitBreaker OPEN (tùy placement).
- Request thiếu mandatory per-identity auth context.
- Test stub/filter được thiết kế rõ để không gọi network.

**Nhưng** trả `ClientResponse.create(HttpStatus.OK).body("{}").build()` để “đỡ lỗi” khi upstream down có thể che failure và biến data giả thành thành công. Fallback phải ở business layer, typed/stale policy rõ và có metrics/status phân biệt.

### 20.1. Không bỏ body nếu filter tự tiêu thụ response

Nếu filter nhận được `ClientResponse` rồi quyết định short-circuit sau đó, nó phải gọi `response.releaseBody()` hoặc consume đúng contract trước khi propagate error/fallback. Không chỉ return `Mono.empty()` và bỏ pooled body.

### 20.2. Filter không phải authorization oracle

Một filter có thể kiểm destination/scheme và presence of token, nhưng không thể xác định người gọi có được **xem đơn hàng 42** hay không nếu thiếu business context. Authorization phải được kiểm ở gateway/business boundary, và partner server vẫn enforce quyền từ phía nó.

## 21. HTTP status mapping nên đặt tại nơi hiểu partner contract

Cùng một HTTP status có thể mang ý nghĩa khác nhau:
- `404` trong Catalog GET: product không tồn tại (business not-found).
- `404` trong Payments POST: endpoint thay đổi hoặc payment ID không có (cần reconciliation).
- `409` trong PUT: optimistic concurrency conflict.
- `409` trong POST với Idempotency-Key: key reused with different payload.
- `412`: precondition failed/ETag version conflict.
- `422`: validation errors, sửa request.
- `429`: server rate limited, áp `Retry-After` và client budget.
- `503`: có thể transient nhưng một response vẫn có nội dung hợp đồng.

Nếu global filter biến tất cả 404 thành `RuntimeException("Partner unreachable")`, CircuitBreaker có thể đo nhầm business not-found thành network failure. Dùng **typed partner error decoder** hoặc endpoint-specific `retrieve().onStatus`/`exchangeToMono`.

### 21.1. WebClient.exchangeToMono error handling

```java
Mono<OrderDto> result = orderWebClient.get()
    .uri("/v1/orders/{id}", orderId)
    .exchangeToMono(response -> {

        int status = response.statusCode().value();

        if (status == 200) {
            return response.bodyToMono(OrderDto.class);
        }

        if (status == 404) {
            return response.releaseBody()
                .then(Mono.error(
                    new OrderMissingException(orderId)));
        }

        return response.createException()
            .flatMap(Mono::error);
    });
```

`OrderMissingException` là business-specific exception do ứng dụng định nghĩa. `exchangeToMono` cho xử lý body đúng một lần trong callback; **không** lưu `ClientResponse` để đọc bên ngoài callback mà chưa hiểu release semantics. Khi dùng `retrieve()`, có thể dùng `onStatus`; đừng cấu hình hai tầng error handlers mâu thuẫn.

### 21.2. Vì sao 4xx body cần size cap?

Partner có thể trả HTML 10 MiB từ gateway error page hoặc JSON chứa stack trace/PII. Đọc nguyên response body vào exception message/log làm lộ dữ liệu và OOM. Giới hạn codec buffer, chỉ trích các trường `errorCode`/`requestId` phù hợp, và **redact** raw body. Cần body drain/release để pool còn tái sử dụng kết nối khi được phép.

## 22. Logging và tracing: đo đúng scope

Một request có ít nhất ba timing scopes:

```text
Business operation:
    authorization + cache + 0..N attempts + backoff + DTO mapping

HTTP attempt:
    pool acquire + DNS/connect/TLS + headers + body + response

Transport phases:
    DNS / connect / TLS handshake / write / response wait / read
```

### 22.1. Micrometer Observation cho Spring clients

Spring Framework hỗ trợ HTTP client observations với tên `http.client.requests` khi cấu hình `ObservationRegistry` cho RestClient/WebClient. Theo Spring observability reference, observations bao gồm exchange và có thể gắn context về status, outcome, error và URI template.

Nếu Spring Boot đã auto-configure Observations, **đừng** đăng ký thêm một manual interceptor tạo metric trùng cùng name mà không có yêu cầu rõ. Đặt logic tracing vào Observation/Tracing layers tương thích, kiểm actual metric cardinality và sampling.

### 22.2. Cardinality an toàn

Sai:

```text
http_client_requests{uri="https://partner/orders/987654?token=secret"}
```

Đúng hơn:

```text
http.client.requests{
  client.name="orders-partner",
  method="GET",
  uri="/v1/orders/{id}",
  status="200",
  outcome="SUCCESS"
}
```

Ghi raw `orderId` vào label tạo cardinality vô hạn và có thể làm lộ PII. Tránh `Bearer`/Cookie/signed URL trong span events, logs hoặc baggage.

### 22.3. Logical operation metrics vs per-attempt metrics

Nếu một order lookup có 1 logical call và 3 network attempts, cần:
- `partner.operation.requests.total=1`.
- `partner.http.attempts.total=3`.
- `partner.retry.attempts.total=2`.
- `partner.operation.duration` bao gồm backoff/decoding.
- `partner.http.attempt.duration` per request/exchange.

Không lấy 3 × logical call latency làm SLO business, hoặc đánh đồng HTTP 503 attempt với toàn operation đã thất bại nếu retry sau đó thành công.

## 23. Body streaming, backpressure và pooled DataBuffer

WebClient có thể đọc response dạng `Flux<DataBuffer>`, SSE/NDJSON, file download; request có thể là `FileSystemResource`, `Flux<DataBuffer>` hoặc multipart. Một generic filter cố đọc toàn body thành `String` phá streaming:

- Tăng heap/direct memory theo body size.
- Làm mất backpressure, cancellation và incremental processing.
- Có thể đóng hoặc leak pooled Netty buffers.
- Biến một publisher one-shot thành body không replayable.
- Làm chậm status/first-byte latency vì chờ toàn body.
- Có thể khiến codec `maxInMemorySize` overflow (`DataBufferLimitException`).

### 23.1. DataBuffer ownership

Khi filter chỉ **chuyển tiếp response**, không release `DataBuffer` đã giao cho downstream. Khi **bỏ** response/buffer, cần release theo Spring ownership contract. `DataBufferUtils.release` và `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` có thể giúp trong một số pipelines, nhưng không tự bảo đảm mọi operator đều hỗ trợ discard hook; cần test từng cancellation path.

### 23.2. Đừng ép collectList để log

```java
// Chống mẫu:
Flux<DataBuffer> chunks = responseBody;
Mono<List<DataBuffer>> all = chunks.collectList();
```

Với response 2 GiB, `collectList()` giữ toàn bộ buffer references; pooled buffers có thể không được release nếu code sau đó không đúng ownership. Đối với download, stream trực tiếp ra file/object store; log **số bytes và checksum** nếu chính thức được phép, không log raw bytes.

### 23.3. Interceptor ở transport không phải nơi tốt nhất cho DTO validation

Một filter không biết `OrderDto.amount` phải dương hoặc `OrderDto.tenantId` phải bằng caller tenant. Validation sau decode ở **gateway** có thông tin business scope. Làm ở low-level filter khiến nó phải parse JSON hai lần và dễ can thiệp response body lifecycle.

## 24. Cancellation và resource lifecycle trong chain

Một network request có thể bị hủy bởi:
- Caller disconnect.
- Reactive subscriber cancel.
- Logical operation deadline.
- Circuit breaker/time limiter.
- Pod shutdown.
- Retry operator đổi sang attempt mới.
- Gateway/proxy reset stream.
- Server trả lỗi giữa upload/download.

### 24.1. Ai release cái gì?

| Resource | Owner thường gặp | Điều cần kiểm |
|---|---|---|
| `ClientHttpResponse` blocking | RestClient/handler hoặc code `exchange` | Close nếu tự chiếm response |
| `ClientResponse` reactive | WebClient/callback/filter có consume | Body consumed/released khi bỏ |
| `DataBuffer` pooled | Publisher/consumer theo reference counting | Không leak/double release |
| `InputStream` file request | Request body publisher/adapter | Close khi complete/error/cancel |
| Connection lease | HTTP transport/pool | Không giữ khi response chưa close |
| Bulkhead permit | Decorator/operator giữ permit | Release khi complete/error/cancel |
| Circuit breaker observation | Resilience decorator | Record outcome đúng classification |
| Trace span | Observation lifecycle | End exactly once per scope |
| Executor/scheduler | App runtime | Không tạo mới mỗi call, shutdown đúng |
| Token refresh lock | Identity-scoped auth manager | Không giữ khi network wait vô hạn |
| Temp file | Staging owner | TTL/cleanup/reconciliation |

Một `doFinally(signal -> ...)` là nơi có thể quan sát completion/cancel trong Reactor, nhưng không bảo đảm remote side effect đã rollback hoặc JDBC transaction đã hủy. Cần resource owner explicit và test cancellation đúng phase.

### 24.2. Retry body replayability

Một request body là `InputStream` đã tiêu thụ, live `Flux<DataBuffer>` hoặc multipart có part one-shot **không trở thành replayable** chỉ vì filter gọi `next.exchange` thêm lần nữa. Đối với side-effecting operations, muốn retry phải có:
- Immutable staged file/byte source có khả năng phát lại.
- Operation idempotency key ổn định.
- Server dedup/reconciliation contract.
- Total deadline/backoff bounded.
- Per-attempt metrics và cleanup.
- Transaction/cancellation semantics rõ.

Với PATCH/payment/multipart upload không thỏa các điều kiện trên, **không auto-retry ở generic filter**.

## 25. JDK HttpClient 17: không có high-level interceptor chain tương đương Spring

`java.net.http.HttpClient` có `send`, `sendAsync`, `HttpRequest.Builder`, `BodyPublisher`, `BodyHandler` và các cấu hình client như `cookieHandler`, `authenticator`, `proxy`, `followRedirects`, `sslContext`. Nhưng **không có API `requestInterceptor(...)`/`filter(...)` tiêu chuẩn** giống RestClient/WebClient.

### 25.1. Chọn composition/decorator ở application boundary

Một gateway dùng JDK client có thể tự kiểm:
- Approved URI.
- HTTP method/body/headers.
- Per-request deadline.
- Credential đúng partner.
- Retry policy ở operation scope.
- Typed response/error mapping.
- Observation/redaction.

```java
public final class JdkCatalogGateway {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final URI baseUri;

    public JdkCatalogGateway(
            HttpClient http,
            ObjectMapper mapper,
            URI baseUri) {
        this.http = http;
        this.mapper = mapper;
        this.baseUri = baseUri;
    }

    public ProductDto getProduct(String productId)
            throws IOException, InterruptedException {

        // productId phải được validate/encode theo API contract.
        URI uri = baseUri.resolve(
            "/v1/products/" + encodePathSegment(productId));

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("X-Integration-Client", "catalog-v1")
            .GET()
            .build();

        long started = System.nanoTime();

        try {
            HttpResponse<String> result =
                http.send(request,
                    HttpResponse.BodyHandlers.ofString());

            recordAttempt(
                "GET", result.statusCode(),
                System.nanoTime() - started);

            if (result.statusCode() == 404) {
                throw new ProductMissingException(productId);
            }
            if (result.statusCode() != 200) {
                throw new PartnerHttpException(
                    result.statusCode());
            }

            return mapper.readValue(
                result.body(), ProductDto.class);
        } catch (IOException | InterruptedException ex) {
            recordIoFailure(
                "GET", ex.getClass().getSimpleName());
            throw ex;
        }
    }
}
```

Các helpers `encodePathSegment`, `recordAttempt`, `recordIoFailure` và exceptions là code do ứng dụng phải cung cấp; đoạn mẫu minh họa **điểm đặt trách nhiệm**, không phải class chạy độc lập. `ProductDto` là domain DTO. Không dựng arbitrary URL từ `productId` chưa encode; cần ngăn `/`, `..`, fragment/query injection theo hợp đồng.

**Tại sao không cố subclass/wrap `HttpClient` để tạo universal interceptor?** `HttpClient` là abstraction với nhiều methods/lifecycle; một custom wrapper phải bảo toàn `sendAsync`, `BodyHandler`, WebSocket, redirects, executor, SSL/auth/cookie config và cancellations. Với số lượng adapters nhỏ, composition quanh `send` rõ ràng và ít rủi ro hơn một “global hook” giả lập.

### 25.2. sendAsync completion không đồng nghĩa business operation đã hoàn tất

`HttpClient.sendAsync(request, BodyHandlers.ofString())` trả `CompletableFuture<HttpResponse<String>>` hoàn tất khi body handler tương ứng hoàn tất. Nhưng nếu sau đó chain tiếp `thenApply(mapper::read...)` hoặc DB sink, HTTP future hoàn tất **không phải** đã hoàn tất toàn business workflow.

Nếu dùng `whenComplete` để ghi metrics, xác định span đang đo HTTP body collection, DTO decode hay transaction. Không tự retry một CompletableFuture side effecting bằng cách xây lại request khi không có idempotency.

### 25.3. JDK BodySubscriber/BodyPublisher thuộc layer khác

Custom `BodyPublisher` hoặc `BodySubscriber` xử lý bytes/streams, cancellation và flow control. Không dùng chúng như một cách tiện để log request headers hoặc quyết định 404 meaning. Chỉ tạo subscriber/publisher tùy chỉnh khi có nhu cầu streaming/multipart/signing/metrics byte-level và đã hiểu `Flow.Subscription` ownership.

## 26. Apache HttpClient 5: protocol interceptors khác execution-chain interceptors

Apache HttpClient 5 có ít nhất hai extension levels:

1. **Protocol processor interceptors:** `HttpRequestInterceptor` và `HttpResponseInterceptor`, thường can thiệp HTTP headers/protocol metadata.
2. **Execution-chain handlers:** `ExecChainHandler` với `HttpClientBuilder.addExecInterceptorFirst/Last/Before/After`, bọc request execution; vị trí tương đối với routing, redirects, retries và caching layer rất quan trọng.

Đây là hai loại không thay thế nhau. Một protocol interceptor được thêm vào HTTP processor **không nhất thiết** chạy đúng một lần cho mỗi logical application call nếu execution chain có redirects/automatic retries.

### 26.1. Protocol interceptors example

```java
CloseableHttpClient apache = HttpClients.custom()
    .addRequestInterceptorLast(
        (request, entityDetails, context) -> {
            // Chỉ thêm header không nhạy cảm.
            request.addHeader(
                "X-Integration-Client", "catalog-v1");
        })
    .addResponseInterceptorLast(
        (response, entityDetails, context) -> {
            int status = response.getCode();
            recordStatusClass(status / 100);
        })
    .disableRedirectHandling()
    .build();
```

`recordStatusClass` do app định nghĩa, chỉ ghi nhóm status 2xx/4xx/5xx. `HttpRequestInterceptor.process` theo HttpCore5 có ba arguments `HttpRequest, EntityDetails, HttpContext`, không cùng signature Spring `ClientHttpRequestInterceptor.intercept(HttpRequest,byte[],execution)`. `request.addHeader` có thể tạo duplicate nếu nhiều interceptors; dùng `setHeader` theo hợp đồng nếu cần một giá trị duy nhất.

### 26.2. Execution chain và auto-retries

```java
CloseableHttpClient apache = HttpClients.custom()
    .disableAutomaticRetries()
    .disableRedirectHandling()
    .build();
```

Chỉ nên tắt auto retry/redirect khi đó là policy được chọn cho adapter; có thể thay bằng `setRetryStrategy(HttpRequestRetryStrategy)` và explicit redirect strategy theo partner contract. Một ứng dụng có Resilience4j retry ở gateway nhưng **không** biết Apache transport cũng auto-retry có thể tạo attempts nhiều hơn dự tính.

Một `ExecChainHandler` viết sai có thể bỏ qua cleanup hoặc gọi inner chain nhiều lần với non-repeatable entity. Nếu chỉ cần auth/correlation/error mapping ở mức ứng dụng, ưu tiên RestClient interceptor/gateway decorator. Dùng Apache exec interceptors cho nhu cầu transport-specific thực sự, có tests trong phiên bản Apache đang chạy.

### 26.3. Apache HttpClientContext và cookie/session isolation

`HttpClientContext` có thể mang `CookieStore`/request-specific state. Một pool có thể được dùng chung cho nhiều users trong một số trường hợp, nhưng **cookie store/authenticated context** phải tách per identity. Không đặt một `CookieStore` chứa user-bound session vào `HttpClients.custom().setDefaultCookieStore(...)` nếu cùng client xử lý nhiều tenants.

### 26.4. Kết quả đo của protocol interceptor

Một response interceptor thấy HTTP response headers, nhưng application có thể đọc body sau đó và gặp lỗi I/O/JSON. Vì vậy nếu response interceptor ghi “call succeeded” ngay khi status=200, metric đó có thể không phản ánh **complete business operation**. Ghi attempt/network phase và operation outcome riêng.

## 27. OkHttp: application interceptor và network interceptor khác nhau

OkHttp có hai vị trí:
- `OkHttpClient.Builder.addInterceptor(...)`: **application interceptor**. Nhìn một application call ở mức cao; có thể short-circuit theo API và thấy kết quả sau redirect/retry của internal stack. Thường không bị gọi lại cho mỗi network exchange bên trong.
- `OkHttpClient.Builder.addNetworkInterceptor(...)`: **network interceptor**. Chạy cho từng network request/response thực sự khi có network exchange; có thể thấy redirects/revalidations/compression metadata khác application layer. Không chạy khi response được phục vụ thuần từ cache mà không có network.

OkHttp `Interceptor.Chain.proceed(request)` gửi request tới bước tiếp; **network interceptor phải gọi proceed chính xác một lần** và bảo đảm request/host/connection restrictions theo version. Application interceptor có thể điều khiển retry ở mức cao nhưng phải close response cũ và body phải replayable/idempotent; không tự làm chuyện đó chỉ để “fix 5xx”.

### 27.1. Application interceptor đo metadata

```java
Interceptor appMetadata = chain -> {
    Request request = chain.request().newBuilder()
        .header("X-Integration-Client", "catalog-v1")
        .build();

    long started = System.nanoTime();

    Response response = chain.proceed(request);

    recordHttpResponse(
        request.method(),
        response.code(),
        System.nanoTime() - started);

    // KHÔNG response.close() tại đây:
    // caller phải còn được đọc response.body().
    return response;
};

OkHttpClient client = new OkHttpClient.Builder()
    .addInterceptor(appMetadata)
    .followRedirects(false)
    .build();
```

`recordHttpResponse` do ứng dụng tạo. Nếu `chain.proceed` ném IOException, metric ví dụ chưa ghi failure; production thêm try/catch/finally cùng bounded error classification. Đừng đo end-to-end body consumption chỉ từ `proceed` return.

### 27.2. Network interceptor có thể thấy nhiều exchanges

Ví dụ một application GET qua redirect A→B, application interceptor có thể chạy **một lần**, network interceptor có thể chạy cho cả A và B. Với cache hit fresh, network interceptor có thể **không chạy**. Với conditional revalidation, cached response kết hợp 304 network response; số request gửi tới origin khác logical calls. Đây là lý do không dùng một loại interceptor metrics để suy mọi tầng.

### 27.3. EventListener để quan sát transport phases

OkHttp còn có `EventListener` cho DNS, connect, TLS, request headers/body, response headers/body phases và call completion/failure. Nếu cần duration per phase, `EventListener` phù hợp hơn cố tính bằng một application interceptor. `EventListener` không phải nơi thay business payload hoặc chọn tenant authorization.

### 27.4. Cache và interceptor order

OkHttp `Cache` khi được cấu hình có thể trả response từ disk mà không tạo network call. Application interceptor nhìn thấy logical response, network interceptor có thể không thấy cache hit. Nếu user-scoped responses được cache ở một client shared, cần cacheability/identity isolation theo HTTP semantics; `Cache-Control`/`Vary` không tự thay business authorization.

## 28. Spring Cloud OpenFeign/Feign: RequestInterceptor ở thời điểm render template

Feign có `RequestInterceptor` được áp vào `RequestTemplate` khi xây request. Đó là extension phù hợp cho default headers như correlation metadata; **không** là tương đương chính xác với WebClient `ExchangeFilterFunction` xử lý reactive `Mono<ClientResponse>`.

```java
public final class PartnerFeignHeaders
        implements feign.RequestInterceptor {

    @Override
    public void apply(feign.RequestTemplate template) {
        template.header(
            "X-Integration-Client", "inventory-v1");
    }
}
```

Các versions OpenFeign/Spring Cloud có `Decoder`, `ErrorDecoder`, `Retryer`, `Capability`, builder/response hooks. Các hook này có order/lifecycle riêng, cần kiểm đúng version và auto-configuration. Một `ErrorDecoder` nên map status theo API contract; `RequestInterceptor` không nên là nơi lưu một global `currentUserToken`.

### 28.1. Declarative client không tự bảo đảm retry/circuit

`@FeignClient` làm code gọi trông như method Java, nhưng underlying HTTP call vẫn có failure/network semantics. Spring Cloud OpenFeign có default retry policy có thể khác Feign core; đừng suy từ tên annotation. Kiểm `Retryer` đang được inject và Resilience4j/CircuitBreaker wrapping thực tế. Một POST có side effect không nên auto retry chỉ vì method interface có return type `OrderReceipt`.

### 28.2. Feign vs Spring HTTP interfaces

Feign templates/encoders/decoders/errors nằm trong framework Feign; Spring `@HttpExchange` proxies có thể dùng underlying `RestClient`/`WebClient` qua adapters. Trước khi thêm “global interceptor”, phải biết bạn đang chạy **thực tế qua client nào** và hook đó có được sử dụng không.

## 29. Spring HTTP Interface: proxy không thay đổi tầng mở rộng

Spring cho phép interface khai báo HTTP operation:

```java
@HttpExchange("/v1/products")
public interface ProductHttpApi {

    @GetExchange("/{id}")
    ProductDto getProduct(
        @PathVariable("id") String productId);
}
```

Tạo proxy dựa trên RestClient:

```java
RestClient catalog = RestClient.builder()
    .baseUrl(
        "https://catalog.partner.example.invalid")
    .requestInterceptor(
        new PartnerRequestMetadataInterceptor())
    .build();

HttpServiceProxyFactory proxyFactory =
    HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(catalog))
        .build();

ProductHttpApi api =
    proxyFactory.createClient(ProductHttpApi.class);
```

Các classes nằm trong `org.springframework.web.service.invoker` và `org.springframework.web.client.support.RestClientAdapter` (Spring 6.2). `@HttpExchange`/`@GetExchange` declarations không thay RestClient request factory, interceptors, TLS, timeouts hoặc status mapping. Một declarative HTTP proxy là **cách diễn đạt contract**, không phải mạng/credential security boundary.

### 29.1. Contract vs adapter responsibilities

Interface định nghĩa:
- HTTP method, path, query/header parameters và DTO signatures.
- Phạm vi một API operation.

Adapter configuration định nghĩa:
- Base URL, client registration, transport, TLS, pool, proxy.
- Filters/interceptors, observation, timeouts.
- Error mapping và resilience wrapper.

Gateway/business service định nghĩa:
- Caller authorization, tenant scope.
- Idempotency, business outcome, orchestration.
- Data validation và mapping sang domain model.

Đừng để annotated interface có quyền nhận arbitrary absolute URL từ caller nếu đối tác chỉ có một approved origin.

## 30. Thiết kế integration adapter: boundary rõ hơn “chồng các filter”

Một codebase có thể tách:

```text
integration/
  partner/
    inventory/
      InventoryGateway.java       // business-facing port
      InventoryAdapter.java       // partner contract + DTO mapping
      InventoryApi.java           // declarative HTTP interface (optional)
      InventoryErrorMapper.java   // status -> typed errors
      InventoryClientConfig.java  // RestClient/WebClient bean + TLS/pool
      InventoryResilience.java    // retry/deadline/bulkhead policy
      InventoryObservability.java // low-cardinality metrics + redaction
      InventoryDtos.java          // upstream wire format only
    billing/
      BillingGateway.java
      BillingAdapter.java
      BillingClientConfig.java
      BillingIdempotency.java
    shared/
      RequestMetadataFilter.java
      ResponseStatusMetrics.java
      DestinationPolicy.java
```

Đây là **mô hình package minh họa**, không phải chỉ thị bắt buộc tạo các files này trong tác vụ hiện tại. Mục tiêu là có một owner cho từng chính sách, test dễ và không ghép thừa concerns.

### 30.1. Định nghĩa port theo business intent, không HTTP verb

```java
public interface OrderGateway {
    OrderReceipt submit(
        AuthenticatedPartnerContext context,
        CreateOrder command,
        OperationId operationId);
}
```

`AuthenticatedPartnerContext` không phải raw user-supplied tenant string; nó phải được tạo sau authentication/authorization. `OperationId` được tạo **một lần** cho logical order submission, lưu durable nếu cần retry/reconciliation.

Trong adapter:
- Map `CreateOrder` sang partner DTO.
- Tạo request tới fixed partner origin.
- Gắn `Idempotency-Key` từ `operationId`.
- Điều phối timeout/retry chỉ nếu partner hỗ trợ.
- Map 201/202/409/422/429/503 đúng contract.
- Trả `OrderReceipt` hoặc typed failure, không expose raw HTTP response tới business domain.

### 30.2. Decorator cho retry có ngữ nghĩa

```java
public final class ResilientOrderGateway
        implements OrderGateway {

    private final OrderGateway delegate;
    private final RetryPolicy retry;
    private final TimeBudget deadline;

    @Override
    public OrderReceipt submit(
            AuthenticatedPartnerContext ctx,
            CreateOrder cmd,
            OperationId operationId) {

        // Pseudocode: retry chỉ khi idempotency được upstream
        // bảo đảm cho operationId và body có thể replay.
        return retry.executeWithin(deadline,
            () -> delegate.submit(ctx, cmd, operationId));
    }
}
```

`RetryPolicy`/`TimeBudget` là application abstractions/pseudocode; code không tự compile nếu chưa định nghĩa. Chính **gateway decorator** nhìn thấy operationId và business semantics; một generic interceptor chỉ thấy POST và byte[], không đủ biết có thể tạo duplicate.

### 30.3. Auth và business validation có thứ tự

Trước khi gọi HTTP, adapter phải có:
- Caller có quyền submit order trong tenant.
- Partner/client registration đúng tenant/audience.
- Input DTO hợp lệ, size giới hạn, URL path/query encode.
- Idempotency key stable.
- Operation deadline và capacity budget.
- Destination allowlist enforced.

Sau HTTP, adapter phải:
- Đọc status/headers/body theo contract.
- Phân biệt accepted/committed/unknown.
- Không coi timeout là bằng chứng server chưa xử lý.
- Validate returned entity IDs và partner scope.
- Update outbox/ledger/reconciliation khi có side effects.

## 31. Interceptor, cache, cookie và redirect dễ tạo lỗ hổng ngoài ý muốn

Một HTTP client có thể tích hợp nhiều tính năng **stateful**:

| Thành phần | Tình huống rủi ro | Boundary đúng |
|---|---|---|
| Default bearer token | Gửi token của service A sang host B | Separate client/trust boundary, URL policy |
| CookieStore | Session của user A được dùng cho B | Jar per identity hoặc tắt cookie |
| HTTP cache | Cached response user A trả cho B | no-store/private + identity isolation |
| Automatic redirect | Authorization header theo redirect không kiểm | Disable/validate cross-origin redirects |
| Retry strategy | POST được phát lại sau unknown outcome | Idempotency/reconciliation |
| Connection pool | Pool exhaustion làm toàn service chậm | Per-partner bulkhead, pool acquire timeout |
| DNS/proxy | Connect tới internal IP không được phép | DNS/IP/egress controls ở connect |
| Logging filter | Expose signed URL/token/error body | Redaction, no-body logging |
| Compression/filter | Gzip body không khớp request signing | Canonical byte-level signing contract |

### 31.1. Spring Filter không phải hàng rào SSRF duy nhất

Một filter có thể kiểm `request.url().getHost()`, nhưng DNS có thể trỏ host hợp lệ đến internal IP, proxy có thể route lại hoặc redirect đi nơi khác. Với user-controlled destinations, cần:
- Scheme allowlist `https`.
- Host/port allowlist chính xác.
- IP/CIDR policy ở connection/resolver/egress.
- Redirect revalidation từng hop hoặc tắt redirect.
- TLS hostname verification.
- Credential scoping per approved origin.

Không đặt một `.filter(allowlist)` rồi kết luận đã chặn mọi SSRF khi transport config không được kiểm.

### 31.2. Không dùng HttpOnly/SameSite làm policy cho Java background client

`HttpOnly`/`SameSite` là semantics chủ yếu trong browser. Một `WebClient.cookie("SID", value)` hoặc interceptor gắn `Cookie` thủ công có thể bỏ qua cookie jar policy Domain/Path/Secure/expiry. Nếu cần cookie session, dùng identity-scoped store và kiểm match trước khi phát request.

## 32. Request signing/HMAC: extension đòi hỏi byte-level contract

Một API đối tác yêu cầu:

```text
X-Signature = HMAC(secret, method + path + canonicalHeaders + bodyDigest)
```

Đây là case khó vì signature phụ thuộc **final canonical representation**:
- Headers nào có trong signature?
- URI path/query được encode/normalize lúc nào?
- JSON serializer có đổi whitespace/order sau khi ký không?
- HTTP library có tự thêm Content-Length/Host/Content-Encoding?
- Body có phát lại được không?
- Token/key rotation và clock skew của timestamp/nonce?
- Retry có được dùng cùng signature hay phải tính signature mới trên **cùng payload bytes**?
- Nếu signing ở app interceptor nhìn `byte[]`, memory overhead và streaming uploads ra sao?

### 32.1. Không ký một DTO rồi cho codec đổi body

Sai:
1. Serialize object sang JSON string A, ký A.
2. RestClient message converter serialize lại object thành JSON B.
3. Một converter config đổi field ordering/time precision → body B khác A.
4. Server tính signature trên B → không khớp.

Đúng hơn: encode deterministic bytes **một lần**, tính digest/signature từ bytes đó, rồi gửi chính bytes đã ký; hoặc dùng library signing được thiết kế cùng transport/codec và có test canonicalization. Với streaming file, dùng request signing scheme có streaming/chunked signature support chính thức thay vì `readAllBytes` 2 GiB.

### 32.2. Ownership và bảo mật signing keys

Secret/HMAC/private key lấy từ secret manager/KMS, không hardcode, không log signature input có PII. Key rotation và expiry là security policy, không phải “header helper”. Khi request có `Idempotency-Key` stable, chữ ký per attempt có thể thay timestamp, nhưng **business operation ID phải giữ nguyên** theo hợp đồng.

### 32.3. Request Content-Length và compression

Một filter tự thêm `Content-Length` hoặc tự gzip payload có thể mâu thuẫn body encoder và làm request bị cắt/treo. Để transport/codec quản framing và compression khi có thể. Nếu phải can thiệp byte-level, kiểm cả HTTP/1.1 vs HTTP/2 (HTTP/2 không dùng HTTP/1.1 chunked transfer coding).

## 33. Phân biệt timeout, retry, circuit breaker và fallback theo scope

### 33.1. Per-attempt và overall deadline

Giả sử:
- Pool acquire tối đa 500ms.
- Connect 2s.
- Response 5s.
- Retry 2 lần với backoff.
- Total user SLO 8s.

Một retry policy chạy 3 attempts × 5s + backoff có thể **vượt 8s** nếu chỉ cấu hình network timeouts. Cần operation-level deadline ở outer scope và trao remaining budget vào từng attempt. Không tăng timeout của mọi filter để “thêm an toàn” mà không phân tích tổng thời gian.

### 33.2. Circuit breaker failure classification

Circuit breaker nên tính lỗi outage/transport/5xx mà business cho phép; 404 product missing hoặc 422 invalid DTO không nhất thiết là dependency failure. Một generic filter không biết domain semantics nên không được đánh giá mọi 4xx như partner hỏng.

### 33.3. RateLimiter và bulkhead

Rate limiter theo partner quota, đôi khi phân vùng per tenant; bulkhead theo số concurrent requests/capacity. Chúng có thể bao logical operation hoặc từng attempt, nhưng phải **định nghĩa và đo rõ**. Không giữ bulkhead permit khi chờ retry backoff nếu policy muốn release, và không bỏ permit khi Reactor subscription bị cancel.

### 33.4. Fallback phải được nêu là fallback

Một stale public catalog value có thể là fallback có điều kiện và được gắn metadata “stale”. Một cached payment result hay user permissions không được trả giả 200 để che 503 nếu business yêu cầu correctness. Không dùng filter trả JSON rỗng với status 200 như generic failure recovery.

## 34. Kiểm thử mỗi lớp mở rộng trước khi kiểm cả pipeline

| Lớp | Bài test độc lập | Bằng chứng cần |
|---|---|---|
| Gateway | Map 404/409/422/202 và DTO | Typed result/error |
| Auth filter | Token đúng principal/client registration | Không cross-tenant/cross-origin |
| Correlation filter | Header hợp lệ, giữ stable logical ID | Không PII, không mutation |
| Retry decorator | 429/503/network vs 400/409/422 | Đúng attempts, budget, backoff |
| Idempotency owner | POST 2 attempts | Same operation key, same payload |
| RateLimiter | 100 attempts với quota | Không vượt quota/không busy loop |
| Bulkhead | Slow HTTP requests và queued callers | In-flight cap, cancellation release |
| CircuitBreaker | 5xx sequence và 404 business case | Failure classification đúng |
| Error mapping | 201/202/204/404/409/429/503 | Correct body/status handling |
| WebClient releaseBody | 401/429 short-circuit | Không leak DataBuffer/connection |
| RestClient interceptors | Chain order và response closure | Execute once, no premature close |
| Apache protocol hooks | HTTP/1.1/HTTP2, auto retry/redirect | Hook frequency chính xác |
| OkHttp app/network | Cache hit, redirect, retry | Logical vs wire counts |
| Logging | Sensitive headers/body/query | Redaction/no payload leaks |
| TLS/proxy | Hostname mismatch/redirect/IP | Correct rejection |
| Streaming | Large body, cancel/slow server | Bounded memory, handle cleanup |
| Observability | Request/error/cancel | No double count, cardinality bounded |

**Không chỉ mock RestClient/WebClient bean rồi assert method được gọi**. Cần ít nhất một integration test với HTTP server thật/stub để xác minh headers trên wire, số attempts và body lifecycle.

## 35. Unit test WebClient filter bằng ExchangeFunction giả

Một test có thể kiểm **filter transformations** mà không cần network:

```java
@Test
void correlationFilterAddsValidatedHeader() {
    AtomicReference<ClientRequest> seen =
        new AtomicReference<>();

    ExchangeFunction fakeExchange = request -> {
        seen.set(request);
        return Mono.just(
            ClientResponse.create(HttpStatus.OK)
                .header(
                    HttpHeaders.CONTENT_TYPE,
                    MediaType.APPLICATION_JSON_VALUE)
                .body("{\"id\":\"p-42\"}")
                .build());
    };

    WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .filter(correlationFilter)
        .build();

    ProductDto product = client.get()
        .uri("https://catalog.partner.example.invalid"
            + "/v1/products/p-42")
        .retrieve()
        .bodyToMono(ProductDto.class)
        .contextWrite(ctx -> ctx.put(
            "correlationId", "corr-test-123"))
        .block(Duration.ofSeconds(2));

    assertNotNull(product);
    assertNotNull(seen.get());
    assertEquals(
        "corr-test-123",
        seen.get().headers()
            .getFirst("X-Correlation-ID"));
}
```

Các biến `correlationFilter`/`ProductDto` là thành phần đã định nghĩa ở ví dụ khác; test có thể tạo local filter và DTO trong fixture. `block` ở đây **chỉ dùng trong JUnit test thread**, không gọi trên Reactor Netty event loop. `ClientResponse.create` là fake response cho đơn vị filter, **không chứng minh** TLS, redirects, HTTP encoding hay connection pool. Phải có HTTP integration tests riêng.

## 36. Kiểm thử RestClient interceptor order với HTTP stub

Dùng MockWebServer/WireMock để kiểm tra thực sự có bao nhiêu requests và những headers nào đi qua HTTP. Test JUnit 5 minh họa order của hai `ClientHttpRequestInterceptor`:

```java
@Test
void interceptorsRunInExpectedOrder() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.enqueue(new MockResponse()
            .setResponseCode(200).setBody("ok"));
        server.start();

        List<String> timeline =
            new CopyOnWriteArrayList<>();

        ClientHttpRequestInterceptor a =
            (req, body, next) -> {
                timeline.add("A-before");
                ClientHttpResponse response =
                    next.execute(req, body);
                timeline.add("A-after");
                return response;
            };

        ClientHttpRequestInterceptor b =
            (req, body, next) -> {
                timeline.add("B-before");
                ClientHttpResponse response =
                    next.execute(req, body);
                timeline.add("B-after");
                return response;
            };

        RestClient client = RestClient.builder()
            .baseUrl(server.url("/").toString())
            .requestInterceptor(a)
            .requestInterceptor(b)
            .build();

        assertEquals("ok",
            client.get().uri("status")
                .retrieve().body(String.class));

        assertEquals(List.of(
            "A-before", "B-before",
            "B-after", "A-after"), timeline);

        assertEquals(1, server.getRequestCount());

        RecordedRequest recorded =
            server.takeRequest(5, TimeUnit.SECONDS);
        assertNotNull(recorded);
        assertEquals("/status", recorded.getPath());
    }
}
```

Imports của `MockWebServer`/`RecordedRequest`/`MockResponse` phụ thuộc OkHttp MockWebServer 4.x/5.x; code là mẫu integration test, không phải full project. Test này **không chứng minh** interceptor bao toàn bộ body read time; chỉ chứng minh order, response path và số network calls.

### 36.1. Các trường hợp cần test ngoài happy path

- A/B cùng ghi `X-Correlation-ID`: định nghĩa owner nào thắng, không chỉ “last wins” ngẫu nhiên.
- Request có `Authorization`, `Cookie`, query `signature=...`: test appender log **không chứa** secret fixture.
- Server reset giữa body: error propagate, stream/connection được cleanup, subsequent requests không treo.
- Response body lớn: interceptor không materialize/copy để debug.
- Redirect tới origin khác: không gửi auth/cookie sai trust boundary.
- 503 rồi success: đếm **HTTP attempts** và số lần interceptor thực thi.
- 204/no-body: interceptor không cố parse JSON để log.
- Headers `Host`/`Content-Length` bị framework quản: không tự override.

## 37. Kiểm thử WebClient filter: 401, body release và cancellation

### 37.1. Một filter chuyển 401 thành exception an toàn

```java
@Test
void filterReleases401ResponseBeforeFailure() {
    ExchangeFunction stub = req -> Mono.just(
        ClientResponse.create(HttpStatus.UNAUTHORIZED)
            .header(
                HttpHeaders.CONTENT_TYPE,
                MediaType.TEXT_PLAIN_VALUE)
            .body("invalid token")
            .build());

    ExchangeFilterFunction authError =
        (request, next) ->
            next.exchange(request).flatMap(response -> {
                if (response.statusCode().value() == 401) {
                    return response.releaseBody()
                        .then(Mono.error(
                            new PartnerUnauthorizedException()));
                }
                return Mono.just(response);
            });

    WebClient client = WebClient.builder()
        .exchangeFunction(stub)
        .filter(authError)
        .build();

    StepVerifier.create(client.get()
            .uri("https://api.partner.example.invalid/protected")
            .retrieve()
            .bodyToMono(String.class))
        .expectError(PartnerUnauthorizedException.class)
        .verify();
}
```

`PartnerUnauthorizedException` do ứng dụng định nghĩa. Test `StepVerifier` này chỉ xác minh filter path; **không** đủ chứng minh pooled Netty `DataBuffer` không leak. Integration test phải có server truyền body lớn/chậm và quan sát direct memory/connection pool/cancellation.

### 37.2. Test cancellation và backpressure

Thiết lập HTTP test server gửi headers rồi stream body rất chậm. Subscribe `WebClient.exchangeToFlux`, nhận vài chunks, cancel và kiểm:
1. Request stream bị cancel trên transport.
2. Pool active/pending trở lại baseline trong deadline.
3. Buffers và file handles không tăng vô hạn sau nhiều vòng.
4. Filter không phát retry sau cancellation.
5. Không log body/PII để debug cancellation.
6. Server có thể đã xử lý một phần; test không tự suy rollback remote effect.

Dùng latch/controllable scheduler/StepVerifier và bounded test deadlines; tránh `Thread.sleep` ngẫu nhiên.

### 37.3. Retry end-to-end cần HTTP stub

Stub attempt 1 trả `503 + Retry-After: 1`, attempt 2 trả `200`. Với operation được đánh dấu idempotent:
- Assert **2 HTTP requests**, **1 logical operation**.
- Attempt IDs có thể khác; **Idempotency-Key phải giữ nguyên** nếu operation có side effect và server hỗ trợ.
- Quota per-attempt được tính hai lần.
- Overall deadline bao backoff.
- 422 và 401 không retry mù.
- Non-replayable multipart POST không tự gửi lại.
- Lỗi network sau khi body gửi đi có trạng thái outcome UNKNOWN; phải reconcile nếu side effect.

## 38. Chẩn đoán sự cố theo trách nhiệm từng lớp

| Triệu chứng | Nguyên nhân phổ biến | Cách khắc phục |
|---|---|---|
| Decoder RestClient thấy body stream đã đóng | Interceptor try-with-resources trước return | Chuyển response sống cho caller |
| WebClient body rỗng | Filter đọc body rồi return original response | Không consume hoặc rebuild đúng và release |
| Netty direct memory tăng | DataBuffer bị discard không release | Ownership/discard/cancel integration tests |
| `block()` lỗi trong event-loop | Reactive filter chạy blocking token/JDBC/RestClient | Nonblocking manager hoặc bounded scheduler phù hợp |
| 503 bị retry thành 100 requests | Retry lồng nhiều layers, không cap budget | Một chủ sở hữu retry, đo actual attempts |
| POST tạo duplicate | Generic retry không biết idempotency | Operation key stable/reconciliation |
| 404 làm CircuitBreaker OPEN | Map mọi 4xx thành dependency outage | Typed error classification |
| User B dùng token A | Singleton mutable credential field | Identity-scoped manager/context |
| Token đi tới host lạ | Redirect/absolute URI vượt allowlist | Fixed origin + connector/egress protections |
| Status metric đo 10ms, body 5s | Hook chỉ đo response headers | Observation ở scope body completion |
| Spans/metrics đếm đôi | Manual hook + Spring built-in Observation | Một owner mỗi metric scope |
| Log chứa customer credentials | Raw HTTP body/header logging | Deny logging, allowlist sanitized metadata |
| File upload OOM | Interceptor buffer `byte[]`/logging | File-backed streaming, size caps |
| Pool exhausted | Response body chưa consume/close | Release, drain, pool metrics |
| Spring Boot SSL bundle làm mất pool | New request factory thay config cũ | Centralize/verify transport |
| WebClient không thấy tenant context | ThreadLocal thay Reactor Context | Explicit context/identity propagation |
| OkHttp network interceptor chạy nhiều | Retry/redirect/revalidation | Metric logical vs network levels |
| Feign interceptor không còn tác dụng | Migrate sang Spring HTTP Interface | Audit actual client and hooks |
| HMAC không khớp | Sign serialized bytes khác body sent | Deterministic encode once, sign final bytes |
| Fallback trả 200 giả | Generic filter nuốt lỗi upstream | Typed business fallback with explicit status |
| Slow TLS handshake không timeout | Chỉ set `Mono.timeout`/response timeout | Phase timeouts + operation deadline |
| Retry key thay đổi | UUID mới trong filter mỗi attempt | Key ở business operation scope |

### 38.1. Quy trình debug theo lớp

1. Kiểm gateway context: authenticated principal, tenant, partner, operation ID.
2. Kiểm request spec: URI/method/query/body, idempotency key.
3. Kiểm interceptor/filter registry và thứ tự.
4. Kiểm codec: charset, Content-Type, compression, JSON schema, body replayability.
5. Kiểm connector: TLS/mTLS/proxy/redirect/DNS/pool/timeouts.
6. Kiểm HTTP stub/wire trong môi trường test với secrets giả.
7. Kiểm error mapping và response release.
8. Kiểm retry/bulkhead/rate limiter/circuit breaker/deadline.
9. Kiểm partner business outcome và reconciliation.
10. Kiểm metrics/traces: logical call khác network attempts, không high cardinality.

Không khắc phục bằng cách thêm một filter “hứng mọi lỗi” khi nguyên nhân nằm ở contract/transport.

## 39. Những hiểu lầm cần tránh

1. “Interceptor và filter chạy cùng lifecycle.” Sai: blocking vs reactive.
2. “Servlet Filter/WebFilter tự chặn outbound HTTP clients.” Sai.
3. “next.exchange trả ClientResponse ngay.” Sai: trả Mono.
4. “RestClient interceptor luôn zero-copy body.” Không, contract có `byte[]`.
5. “Có thể đóng ClientHttpResponse trước khi return.” Sai.
6. “Đọc reactive body để log rồi chuyển response gốc.” Sai với one-shot streams.
7. “Discard ClientResponse không cần release.” Sai.
8. “Status observation đo toàn body consumption.” Không nhất thiết.
9. “Mọi 4xx là upstream outage.” Sai.
10. “AtomicReference token global là multi-user secure.” Sai.
11. “Base URL chặn arbitrary absolute URL.” Không đủ.
12. “Chỉ kiểm URL hostname ở filter là chặn SSRF.” Không.
13. “HttpOnly/SameSite khiến Java cookie header tự an toàn.” Không.
14. “Tự tạo traceparent mỗi filter invocation tốt hơn tracing library.” Không.
15. “Log raw error body chắc chắn không có secrets.” Không.
16. “Attempt ID và idempotency key phải đổi mỗi retry.” Chỉ attempt ID có thể đổi.
17. “RetryWhen ở exchange filter tự xử lý HTTP 503.” 503 thường là response signal.
18. “Generic filter biết POST nào retry được.” Không.
19. “InputStream/live Flux có thể phát lại tự động.” Không.
20. “RateLimiter ngoài Retry luôn tính từng HTTP attempt.” Không.
21. “HTTP/2 pool 10 connections = 10 requests concurrent.” Không.
22. “Response timeout = total logical deadline.” Không.
23. “Một default bearer token dùng cho mọi partners/users.” Nguy hiểm.
24. “OAuth2 authentication thay authorization của gateway.” Sai.
25. “401 retry chắc chắn có token mới.” Không.
26. “Apache protocol/exec interceptors tương đương nhau.” Không.
27. “OkHttp network interceptor chạy một lần per logical call.” Không.
28. “OkHttp application interceptor luôn nhìn từng network exchange.” Không.
29. “JDK HttpClient 17 có Builder.interceptor.” Không.
30. “Feign RequestInterceptor đọc reactive response.” Không.
31. “@HttpExchange tự cấu hình TLS/pool/retry.” Không.
32. “@Transactional quanh filter tạo distributed transaction.” Không.
33. “Cache hit đi qua mọi network hooks.” Không.
34. “Filter trả fake 200 khi upstream down luôn an toàn.” Không.
35. “Cancellation luôn rollback remote side effects.” Không.
36. “Mọi headers inbound đều được forward sang outbound.” Không.
37. “HMAC ký DTO trước encode đảm bảo đúng final bytes.” Không.
38. “Thêm interceptor không ảnh hưởng latency/memory.” Sai.
39. “Response 200 luôn nghĩa business commit.” Không, còn 202/partial outcomes.
40. “Có thể không test cancel/error vì happy-path đã pass.” Không.

## 40. Checklist production cho interceptor/filter chain

### 40.1. Kiến trúc và quyền sở hữu

- [ ] Đã xác định HTTP stack thực tế: JDK, RestClient, WebClient, Apache, OkHttp, Feign hay HTTP interface proxy.
- [ ] Có một integration gateway/adapter rõ cho từng partner hoặc trust boundary.
- [ ] Business DTO/URI và typed error mapping không nằm trong global generic logging filter.
- [ ] Có inventory các extensions do code và auto-configuration đăng ký.
- [ ] Mỗi interceptor/filter/decorator có đúng một mục đích và một owner.
- [ ] Thứ tự chain được xác định, test trước/sau và khi exception.
- [ ] Không có một “catch-all interceptor” che mọi status bằng 200.
- [ ] Có tài liệu chỉ ra scope logical operation, HTTP attempt và network phase.
- [ ] Code dùng per-request state hoặc context, không dùng mutable static fields.
- [ ] Nếu dùng declarative client, đã kiểm underlying client thực tế và hooks được gọi.

### 40.2. Bảo mật, định danh và outbound network

- [ ] Caller principal/tenant được xác thực và authorize **trước** khi lấy partner credential.
- [ ] Token OAuth2 đúng audience, scopes, client registration và principal.
- [ ] Không có một bearer token/cookie mặc định dùng chung cho nhiều users.
- [ ] Authorization/Cookie không được copy từ inbound request sang unrelated outbound origin.
- [ ] URL scheme/host/port/path/query được kiểm theo partner allowlist.
- [ ] Redirects disabled hoặc được revalidate từng hop; không leak secret cross-origin.
- [ ] DNS resolution/IP ranges/proxy/egress được kiểm ở connect boundary, không chỉ ở filter.
- [ ] TLS/mTLS trust chain và hostname verification được bật; không trust-all.
- [ ] Không ghi `Authorization`, `Cookie`, `Set-Cookie`, API key hoặc signed URL vào log/trace.
- [ ] Correlation ID được kiểm length, charset và không chứa PII.
- [ ] Request signing được tính trên **đúng final bytes** của body/headers theo contract.
- [ ] Secret manager/KMS, key rotation và token invalidation có owner và error policy.

### 40.3. Request, body, lỗi và retry

- [ ] `Content-Type`, `Accept`, charset và JSON codecs theo contract.
- [ ] URI path/query được encode đúng, không raw string concatenation với untrusted data.
- [ ] Idempotency key được tạo **một lần** cho logical operation và giữ qua retries.
- [ ] Retry chỉ áp cho operation idempotent hoặc server có idempotency/reconciliation.
- [ ] Request body replayable trước khi retry (InputStream/multipart/Flux có caveats).
- [ ] Per-attempt Retry/RateLimiter/Bulkhead/CircuitBreaker order được mô tả và test.
- [ ] HTTP transport tự retry hoặc redirect không tạo attempts ngoài budget.
- [ ] HTTP 401/403/404/409/412/422/429/503 được phân loại theo partner.
- [ ] `Retry-After` dạng delay seconds/HTTP-date được parse đúng; không spin.
- [ ] Có per-phase timeout, response timeout và overall logical operation deadline.
- [ ] 201/202/204/partial response/bodyless response có parsing đúng.
- [ ] Error payload được giới hạn kích thước, chỉ lưu bounded fields nếu cần.
- [ ] Không log/nhân bản toàn bộ request/response body, đặc biệt files/PII.
- [ ] Không tự set `Content-Length` sai cho streaming/multipart/chunked.
- [ ] Có handling cho network reset sau khi side effect có thể đã commit.
- [ ] Cancellation/shutdown không báo “remote rollback chắc chắn”.

### 40.4. Spring RestClient và WebClient lifecycle

- [ ] `RestClient` interceptor không close `ClientHttpResponse` khi return response.
- [ ] Nếu interceptor throw sau khi nhận response, response được cleanup đúng.
- [ ] RestClient `retrieve` vs `exchange` có error handling tương ứng, không drop defaults.
- [ ] Request initializers/default headers/interceptors có order và tránh duplicate header.
- [ ] Spring Boot client builders/customizers và request factory không vô tình thay TLS/pool/metrics.
- [ ] `WebClient` filter compose `Mono`, không `block()` trên event loop.
- [ ] Reactor Context/authorized client context được truyền đúng subscription.
- [ ] WebClient filter short-circuit sau khi nhận response có `releaseBody()`/consume.
- [ ] Không cache/replay raw `ClientResponse` hoặc pooled `DataBuffer` qua users/subscribers.
- [ ] `doOnDiscard`/release được xử lý khi filter bỏ pooled buffers.
- [ ] Codec memory cap và streamed bodies được test với file lớn.
- [ ] `responseTimeout` không bị coi nhầm là overall deadline.
- [ ] ConnectionProvider/HttpClient/Executor có lifecycle owner và shutdown policy.

### 40.5. Quan sát và kiểm thử

- [ ] `ObservationRegistry`/Micrometer Tracing được đăng ký đúng một lần.
- [ ] Metrics phân biệt logical calls, HTTP attempts, connection pool và body latency.
- [ ] Low-cardinality URI template/partner names được dùng; không raw IDs/query as labels.
- [ ] Tests xác minh request headers/trên wire, status, URI, body bytes và số requests.
- [ ] Tests kiểm interceptor/filter order trên success và IOException/4xx/5xx.
- [ ] Tests xác minh secure redaction và không có payload secrets trong logs/traces.
- [ ] Tests kiểm 401 OAuth refresh/failure handler và multi-user isolation.
- [ ] Tests kiểm retry budget, Retry-After, idempotency key ổn định, no POST replay.
- [ ] Tests kiểm cross-origin redirects, SSRF, TLS cert mismatch và proxy behavior.
- [ ] Tests kiểm cache hit vs network interceptor invocation và response ownership.
- [ ] Tests kiểm cancellation/streaming/slow server/partial response.
- [ ] Tests kiểm connection pool active/pending không rò sau errors/cancel.
- [ ] Test fixtures không dùng production tokens và không vô tình ghi PII.
- [ ] Runbook có cách tắt một extension lỗi mà không vô hiệu mandatory security controls.
- [ ] Mỗi lần nâng version Spring/Apache/OkHttp/Feign có regression tests về chain order.

## 41. Câu hỏi và bài tập tự kiểm tra

1. Interceptor, filter, decorator và connector khác nhau về vị trí và trách nhiệm thế nào?
2. Vì sao Spring Servlet `Filter` không tự can thiệp outbound RestClient?
3. Giải thích thứ tự A-before, B-before, B-after, A-after của chain.
4. ClientRequest và ClientResponse khác gì HttpRequest/ClientHttpResponse của blocking API?
5. `ClientHttpRequestInterceptor` nhận những tham số nào trong Spring 6.2?
6. Vì sao nhận `byte[] body` khiến logging/upload lớn có rủi ro?
7. Nếu interceptor đóng ClientHttpResponse trước khi return, điều gì xảy ra?
8. Request initializer có được dùng để map HTTP 409 không? Vì sao?
9. `RestClient.retrieve().onStatus` khác `exchange` về default status handler thế nào?
10. Vì sao `ExchangeFilterFunction` trả `Mono<ClientResponse>` chứ không trả response đồng bộ?
11. Thời điểm nào WebClient thực sự gửi network request?
12. Khi nào dùng `ClientRequest.from(request)` và khi nào không nên sửa URL?
13. Reactor `Context` khác `ThreadLocal` trong việc phân tách user ra sao?
14. Một `ExchangeFilterFunction` muốn trả lỗi thay 401 phải làm gì với body?
15. Vì sao trả `Mono.just(response)` sau khi đọc body có thể làm decoder thất bại?
16. `ClientResponse.createException` giúp gì khi xử lý status lỗi?
17. Vì sao `doOnNext(response -> metric)` chưa chắc đo toàn download?
18. `defaultStatusHandler` của WebClient có áp lên `exchangeToMono` không?
19. Lý do nào khiến `retryWhen` ở filter không xử lý được 503 dù ở gateway xử lý được?
20. Đặt Retry/RateLimiter/Bulkhead như thế nào để đếm đúng mỗi attempt?
21. Idempotency key nên ổn định theo HTTP attempt hay logical operation?
22. Khi request body chứa InputStream một lần, retry cần điều kiện gì?
23. Spring Security có loại interceptor nào cho RestClient OAuth2?
24. Spring Security có ExchangeFilterFunction nào cho reactive WebClient OAuth2?
25. Nếu một WebClient singleton dùng nhiều tenants, token nên lấy từ đâu?
26. Vì sao không tự set default authorized client cho mọi URL khi có nhiều partners?
27. Khi cần xem TLS handshake duration, dùng filter hay transport event hook?
28. Một HTTP/2 pool có thể có nhiều streams hơn connections: ảnh hưởng bulkhead thế nào?
29. JDK HttpClient 17 có builder method đăng ký interceptor chung không?
30. Apache HttpRequestInterceptor khác ExecChainHandler về lifecycle/khả năng can thiệp?
31. OkHttp application interceptor khác network interceptor khi redirect thế nào?
32. Vì sao network interceptor có thể không chạy khi response cache hit?
33. OkHttp EventListener phù hợp đo những network phases nào?
34. Feign RequestInterceptor hoạt động trên kiểu dữ liệu nào? Có thay ErrorDecoder không?
35. `@HttpExchange` có tự đảm bảo credential routing, pooling hay retries không?
36. Khi gateway trả 404 product missing, có nên tính là CircuitBreaker failure không?
37. Dùng client per partner có đủ chống SSRF nếu method vẫn nhận absolute URI tùy ý không?
38. Vì sao copy inbound Authorization sang outbound có thể vi phạm JWT audience?
39. Khi nào cần HMAC ký trên final encoded bytes thay vì POJO?
40. Thiết kế test 429 → Retry-After → 200 với hai attempts, các metrics cần thấy.
41. Thiết kế test POST không idempotent bị reset sau khi gửi body: expected behavior?
42. Hãy mô tả policy release `DataBuffer` khi filter hủy response.
43. Tại sao error body 10 MiB không nên đưa nguyên vào exception/log?
44. Cần loại bỏ những tags nào khỏi Micrometer metrics để tránh high cardinality/PII?
45. Hãy viết một RestClient interceptor gắn request ID mà không log secret hoặc đóng response.
46. Hãy viết một WebClient filter lấy correlation ID từ `Mono.deferContextual`.
47. Lập ma trận test số calls của OkHttp application interceptor/network interceptor khi có 302 và cache hit.
48. Vẽ flow cho createOrder có idempotency, retry bounded, circuit breaker, auth và TLS.
49. Khi migrate một Feign client sang Spring HTTP Interface, phải kiểm lại những hooks và policies nào?
50. Đề xuất cách tách một “super interceptor” đang làm auth, DTO mapping, retry, status mapping và metrics thành các layers chuyên trách.

## 42. Tài liệu tham khảo chính thức

- **Spring Framework 6.2 — REST Clients:** `RestClient`/`RestTemplate`, request factories, interceptors, message converters, status handlers và HTTP service interfaces. https://docs.spring.io/spring-framework/reference/6.2/integration/rest-clients.html
- **Spring Framework 6.2 — RestClient.Builder Javadoc:** `requestInterceptor`, `requestInitializers`, `defaultStatusHandler`, `observationRegistry`. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html
- **Spring Framework 6.2 — ClientHttpRequestInterceptor Javadoc:** `intercept(HttpRequest,byte[],ClientHttpRequestExecution)` and lifecycle. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/http/client/ClientHttpRequestInterceptor.html
- **Spring Framework 6.2 — WebClient filters:** `ExchangeFilterFunction`/`ClientRequest.from` và `ClientResponse.releaseBody`. https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-filter.html
- **Spring Framework 6.2 — ExchangeFilterFunction Javadoc:** filter composition, Mono<ClientResponse> và ownership. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/ExchangeFilterFunction.html
- **Spring Framework 6.2 — WebClient.Builder Javadoc:** `filter`/`filters`, `clientConnector`, `defaultStatusHandler`. https://docs.spring.io/spring-framework/docs/6.2.19/javadoc-api/org/springframework/web/reactive/function/client/WebClient.Builder.html
- **Spring Framework — WebClient Exchange:** `exchangeToMono`/`exchangeToFlux` và consume/release semantics. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — HTTP Observability:** ObservationRegistry, `http.client.requests`, URI templates và status tags. https://docs.spring.io/spring-framework/reference/6.2/integration/observability.html
- **Spring Security — RestClient OAuth2:** `OAuth2ClientHttpRequestInterceptor`, principal/client registration và authorized client failure handler. https://docs.spring.io/spring-security/reference/servlet/oauth2/client/authorized-clients.html
- **Spring Security — Reactive WebClient OAuth2:** `ServerOAuth2AuthorizedClientExchangeFilterFunction` và reactive authorized client manager. https://docs.spring.io/spring-security/reference/reactive/oauth2/client/authorized-clients.html
- **Spring Security — ServerOAuth2AuthorizedClientExchangeFilterFunction Javadoc:** OAuth2 error handling, token eviction và manager configuration. https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/client/web/reactive/function/client/ServerOAuth2AuthorizedClientExchangeFilterFunction.html
- **Reactor Netty — HTTP client:** connection pool, timeouts, SSL, redirects và transport hooks. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Project Reactor — Mono API:** `deferContextual`, `retryWhen`, cancellation và `doFinally`. https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Mono.html
- **Spring Framework — DataBuffer and Codecs:** pooled buffers, resource ownership, streaming. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Java SE 17 — HttpClient API:** `send`/`sendAsync`, request building, proxy/SSL/redirect. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html
- **Java SE 17 — HttpRequest.Builder API:** per-request URI, timeout và headers/body publishers. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html
- **Apache HttpClient 5.6 — HttpClientBuilder:** protocol/exec interceptors, auto retries, redirects, cookie state. https://hc.apache.org/httpcomponents-client-5.6.x/current/httpclient5/apidocs/org/apache/hc/client5/http/impl/classic/HttpClientBuilder.html
- **OkHttp — Interceptors:** application/network interceptors, proceed semantics and redirects. https://square.github.io/okhttp/features/interceptors/
- **OkHttp — Events:** `EventListener` for DNS/connect/TLS/request/response phases. https://square.github.io/okhttp/features/events/
- **OpenFeign — Core:** `RequestInterceptor`, `RequestTemplate`, `Retryer` và `ErrorDecoder`. https://github.com/OpenFeign/feign
- **Spring Cloud OpenFeign — Reference:** Feign client auto-configuration và customizations. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Spring Framework — HTTP Interface Clients:** `@HttpExchange`, `RestClientAdapter`, `HttpServiceProxyFactory`. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface
- **RFC 9110 — HTTP Semantics:** methods, idempotency, 429/401/403, Retry-After. https://www.rfc-editor.org/rfc/rfc9110
- **W3C Trace Context:** `traceparent`/`tracestate`. https://www.w3.org/TR/trace-context/
- **OWASP — SSRF Prevention Cheat Sheet:** outbound URI/DNS/IP/redirect controls. https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- **OWASP — Logging Cheat Sheet:** sensitive data masking, injection protection và audit logging. https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html

**Ghi nhớ:** Interceptor/filter là **điểm mở rộng kỹ thuật**, không phải nơi chứa mọi business policy. `ClientHttpRequestInterceptor` của RestClient/RestTemplate là blocking và nhận `byte[]` request body; `ExchangeFilterFunction` của WebClient compose `Mono<ClientResponse>` và phải tôn trọng reactive subscription, cancellation và body ownership. JDK HttpClient 17 không có general interceptor chain tương đương; Apache phân biệt protocol/exec hooks; OkHttp phân biệt application/network interceptors; Feign `RequestInterceptor` chủ yếu sửa request template. Hãy đặt **business/identity contract ở gateway, retry/idempotency/deadline ở operation decorator, HTTP headers/observability ở interceptors/filters, encoding ở codecs và TLS/proxy/pool ở transport**. Test ordering, error paths, body replayability, response release và credential isolation để một extension “tiện lợi” không làm nhân request, rò token hoặc cạn tài nguyên.
