# Kiểm kê hành vi transport, converter, lỗi và quan sát đang phụ thuộc

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, chuyển từ một HTTP client sang thư viện khác có thể làm thay đổi nhiều hành vi dù code gọi API nhìn gần như giống nhau. JDK HttpClient, Spring RestClient, RestTemplate, WebClient, Apache HttpClient, OkHttp và OpenFeign khác nhau về request execution, connection management, timeout, redirect, TLS, proxy, serialization, response buffering, exception mapping, retry và telemetry.

Bài thuộc chương **Chuyển đổi client**, tập trung vào **kiểm kê hành vi transport, converter, lỗi và quan sát đang phụ thuộc**. Mục tiêu là tạo một bức tranh có bằng chứng về client hiện tại trước khi thay thế: ai tạo request, request đi qua engine nào, converter nào tạo/đọc body, status nào thành kết quả hoặc exception, timeout/retry thực tế ở đâu, pool/TLS/proxy/auth được cấu hình thế nào và metrics/logs/traces nào đang được sử dụng.

Các ví dụ và thuật ngữ dựa trên Java 17+, Jackson, Spring Framework 6.1+ (RestClient), Spring Boot 3.x, JDK HttpClient, Apache HttpClient 5, OkHttp và Reactor Netty. API cụ thể phải khớp version trong dự án.

> **Nguyên tắc:** Migration bắt đầu bằng **hành vi đang chạy**, không phải bằng tên thư viện hoặc API tương đương. Hãy kiểm kê source code, dependency graph, configuration, runtime wiring và test evidence. Những gì không được ghi nhận dễ trở thành regression khi adapter mới được đưa vào production.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Lập inventory outbound HTTP clients và call sites của một module.
2. Xác định HTTP engine/request factory/connector thực tế ở runtime.
3. Phân biệt Spring client facade với transport implementation bên dưới.
4. Kiểm kê request construction: URI, method, query, headers, body, charset và content encoding.
5. Xác định converter/codec nào serialize và deserialize từng media type.
6. Ghi lại response buffering, streaming, limits và resource lifecycle.
7. Phân loại status code, exception types, error body và business mapping.
8. Xác minh connect/read/response/call timeout và deadline đang được áp dụng ở đâu.
9. Phát hiện retry/redirect/auth refresh có thể làm tăng số wire requests.
10. Kiểm kê connection pool, keep-alive, HTTP/2, proxy, TLS và DNS behavior.
11. Theo dấu observability: metrics, tracing, logging, correlation và error tags.
12. Phân biệt cấu hình default, auto-configuration, custom bean và per-request override.
13. Viết behavioral contract matrix có thể chạy trên implementation cũ và mới.
14. Thu baseline về latency, allocations, request count và error rate trước migration.
15. Xác định gaps, rủi ro và điều kiện cần kiểm thử bổ sung trước rollout.

## 2. Vì sao phải kiểm kê trước khi thay HTTP client?

Một đoạn code:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", id)
        .retrieve()
        .body(OrderView.class);
~~~

trông đơn giản nhưng có thể phụ thuộc vào:

- Builder được Spring Boot customize.
- Một ClientHttpRequestFactory dùng Apache HttpClient 5.
- Connection pool có giới hạn per-route và total connections.
- Interceptor gắn Bearer token, correlation ID và tenant.
- Jackson converter đã đăng ký module/timezone/unknown-field policy.
- Error handler chuyển 404 thành empty result.
- Response được transparent decompress khi có Content-Encoding: gzip.
- Observation interceptor tạo Micrometer metrics và tracing spans.
- Retry decorator gọi lại GET khi gặp 503.
- Proxy/TLS truststore được inject từ môi trường triển khai.

Nếu migration tạo một RestClient mới bằng default JDK request factory, code business vẫn compile nhưng các hành vi này có thể biến mất.

### 2.1. Regression thường gặp

| Hành vi bị bỏ sót | Hậu quả có thể xảy ra |
| --- | --- |
| Request factory/connector | Mất pool, đổi HTTP protocol hoặc connection reuse |
| Timeout semantics | Request treo lâu hơn hoặc bị hủy sớm |
| Converter order | JSON/XML/body mapping khác |
| Charset | Ký tự Unicode bị đọc sai |
| Status mapping | 404/409/429 biến thành lỗi khác |
| Retry | Gửi thiếu hoặc gửi lặp side effects |
| Redirect/auth | Credential bị gửi sai host hoặc không refresh |
| TLS/proxy | Kết nối production thất bại |
| Compression | Body không decode hoặc decode hai lần |
| Buffering/streaming | Tăng heap hoặc giữ connection lâu |
| Metrics/traces | Dashboard mất dữ liệu hoặc đếm request sai |
| Error body handling | Lộ PII/secret hoặc mất thông tin chẩn đoán |

### 2.2. Inventory không phải danh sách dependency

Chỉ ghi spring-web và httpclient5 trong build file chưa đủ. Cần trả lời:

- Class nào tạo client?
- Bean nào được inject vào call site?
- Request factory/connector nào được chọn?
- Cấu hình nào thắng khi có nhiều nguồn?
- Client nào dùng cho upstream nào?
- Một logical operation có thể phát bao nhiêu HTTP requests?
- Response được chuyển thành object theo converter nào?
- Exception nào caller thật sự nhận?
- Metrics/traces nào được emit ở runtime?

## 3. Phạm vi inventory: từ call site đến wire

~~~mermaid
flowchart TD
    A["Application use case / adapter"] --> B["HTTP facade: RestClient / WebClient / Feign / JDK"]
    B --> C["Interceptors / filters: auth, correlation, retry, observation"]
    C --> D["Request factory / connector"]
    D --> E["HTTP engine: JDK / Apache HC5 / OkHttp / Reactor Netty"]
    E --> F["TLS / proxy / DNS / pool"]
    F --> G["Network + upstream"]
    G --> H["Response body"]
    H --> I["Decompression / buffering"]
    I --> J["Converter / codec / mapper"]
    J --> K["Application result or error"]
    C -.-> O["Metrics / traces / logs"]
    K -.-> O
~~~

Inventory nên ghi nhận mỗi layer và mối quan hệ giữa chúng. Một Spring RestClient có thể là facade; nó không cho biết HTTP engine nếu không inspect request factory. Một WebClient có thể dùng Reactor Netty, Jetty hoặc connector khác tùy cấu hình.

## 4. Bước 1: tìm mọi outbound HTTP call sites

Bắt đầu bằng call sites và nơi tạo client:

- RestClient.builder(), RestClient.create().
- RestTemplateBuilder, new RestTemplate().
- WebClient.builder(), WebClient.create().
- HttpClient.newHttpClient(), HttpClient.newBuilder().
- HttpClients.custom(), PoolingHttpClientConnectionManager.
- OkHttpClient.Builder.
- Feign.builder(), @FeignClient.
- Spring HttpServiceProxyFactory, RestClientAdapter, WebClientAdapter.
- Custom wrappers, gateway interfaces, generated SDKs và vendor clients.

Sau đó tìm cách các instances được inject vào services, controllers, scheduled jobs và message consumers.

### 4.1. Inventory theo logical downstream

Không chỉ nhóm theo thư viện. Hãy nhóm theo **downstream system** và **operation**:

| Downstream | Operation | Client bean | Call site | Method/path |
| --- | --- | --- | --- | --- |
| Orders Partner | Find order | ordersRestClient | OrdersAdapter | GET /v1/orders/{id} |
| Orders Partner | Create order | ordersRestClient | OrdersAdapter | POST /v1/orders |
| Identity Provider | Fetch token | identityClient | TokenProvider | POST /oauth/token |
| Catalog Partner | Stream catalog | catalogWebClient | CatalogAdapter | GET /v2/catalog/stream |

Một downstream có thể có nhiều clients do khác auth audience, proxy, TLS trust, pool hoặc timeout. Đừng gom thành một client chung nếu các trust boundaries khác nhau.

### 4.2. Client instance khác request count

Một bean singleton có thể gửi hàng triệu requests. Một service call có thể tạo nhiều HTTP requests vì:

- Token acquisition/refresh.
- Redirect.
- Pagination.
- Retry.
- Polling.
- Follow-up lookup.
- Multipart upload chunks.

Inventory nên ghi logical operation count và wire request count riêng khi có số liệu. Nếu chưa đo được, đánh dấu unknown; không tự điền con số giả định.

## 5. Bước 2: xác định HTTP engine thực sự đang chạy

### 5.1. Spring RestTemplate

RestTemplate dùng ClientHttpRequestFactory. Các implementation có thể bao gồm:

- SimpleClientHttpRequestFactory (JDK URLConnection-based).
- JdkClientHttpRequestFactory (JDK HttpClient).
- HttpComponentsClientHttpRequestFactory (Apache HttpComponents).
- Request factory khác do dự án tự cung cấp.

RestTemplate là API facade; việc chỉ thấy RestTemplate trong service chưa xác định được pooling, TLS, redirect hoặc HTTP protocol.

### 5.2. Spring RestClient

RestClient (Spring Framework 6.1+) cũng dựa trên request factory abstraction. Nó có thể dùng JDK, Apache HttpClient 5 hoặc factory khác. Kiểm kê:

- Bean được tạo từ builder nào.
- Builder có được Boot customizers áp dụng không.
- requestFactory(...) có bị set ở nhiều nơi không.
- Có interceptor/initializer/default headers nào được thêm không.
- Builder có bị build sớm hoặc tạo instance riêng trong method không.

### 5.3. Spring WebClient

WebClient sử dụng ClientHttpConnector, thường là Reactor Netty trong Spring Boot WebFlux nhưng có thể cấu hình connector khác.

Ghi lại:

- Connector class thực tế.
- Reactor Netty version và ConnectionProvider.
- Event loop/resources dùng chung hay riêng.
- ExchangeFilterFunction order.
- ExchangeStrategies/codecs.
- maxInMemorySize.
- Compression, redirect và TLS configuration.
- Retry operators trong reactive chain.

Không mặc định mọi WebClient đều chạy Reactor Netty.

### 5.4. JDK HttpClient

JDK java.net.http.HttpClient có thể được tạo trực tiếp hoặc dùng bên dưới Spring request factory. Ghi lại:

- version(HTTP_1_1/HTTP_2) preference.
- connectTimeout.
- followRedirects.
- proxy.
- sslContext/sslParameters.
- executor.
- Cookie handler/authenticator nếu có.
- BodyHandlers/BodyPublishers.
- Client reuse và lifecycle.

### 5.5. Apache HttpClient 5, OkHttp, Feign

Với Apache HC5, kiểm kê CloseableHttpClient, connection manager, pool limits, eviction, TTL, keep-alive, socket/response timeouts và retry strategy.

Với OkHttp, ghi ConnectionPool, dispatcher limits, call/read/write/connect timeouts, interceptors, event listener, redirect và TLS configuration.

Với Feign, ghi Client implementation thực tế, encoder/decoder, contract, error decoder, retryer, request interceptors, options/timeouts và load-balancer integration. @FeignClient không đủ để suy ra engine.

### 5.6. Bảng nhận diện runtime

| Facade/API | Thành phần phải tìm | Bằng chứng |
| --- | --- | --- |
| RestTemplate | getRequestFactory() | Runtime class/config |
| RestClient | Builder/request factory bean | Bean configuration + test |
| WebClient | ClientHttpConnector | Builder/connector wiring |
| JDK HttpClient | HttpClient builder | Construction/configuration |
| Feign | Client, Encoder, Decoder | Context bean/runtime wiring |
| OkHttp | OkHttpClient | Builder/pool/dispatcher |
| Apache HC5 | CloseableHttpClient + manager | Pool/config beans |

Nếu có thể, xác minh bằng startup diagnostics/test assertion ở môi trường non-production. Source code cho biết intended wiring; runtime evidence xác nhận bean nào thực sự được chọn.

## 6. Bước 3: kiểm kê transport behavior

### 6.1. HTTP version và protocol

Ghi:

- HTTP/1.1 hay HTTP/2 được ưu tiên/đàm phán.
- HTTP/2 có multiplexing và stream limits không.
- Có fallback về HTTP/1.1 không.
- Upstream, proxy và load balancer có hỗ trợ protocol đó không.
- Header normalization/case và framing khác nhau ra sao.

Không giả định cấu hình HTTP_2 bảo đảm kết nối thực sự dùng HTTP/2; ALPN/TLS/upstream negotiation có thể dẫn đến fallback. Đo/ghi protocol thực tế ở test server hoặc telemetry phù hợp.

### 6.2. Connection pooling và reuse

Kiểm kê:

- Total max connections.
- Per-route/per-host limits.
- Max idle connections.
- Idle eviction/keep-alive duration.
- Connection TTL.
- Pending acquire queue/timeout.
- HTTP/2 max concurrent streams.
- DNS cache/connection lifetime.
- Pool sharing theo downstream hay toàn app.
- Lifecycle shutdown/close.

Một client mới tạo mỗi request có thể phá connection reuse và làm tăng TCP/TLS handshakes. Một pool dùng chung mọi upstream có thể tạo noisy-neighbor hoặc gửi credentials sai trust boundary.

### 6.3. DNS, proxy và routing

Ghi lại DNS resolver/cache TTL, proxy host/port, bypass rules, proxy auth, CONNECT tunnel với HTTPS, service discovery/load balancer, host allowlist và egress policy.

Đổi HTTP engine có thể đổi cách đọc system proxy properties hoặc DNS. Kiểm thử qua proxy/TLS cần môi trường loopback/integration phù hợp; không thể suy từ unit test request matching.

### 6.4. Redirects

Ghi rõ:

- Có follow redirect không và max redirects.
- 301/302/303 có thay POST thành GET không theo client semantics.
- 307/308 có replay body không.
- Authorization/cookie có được forward sang host khác không.
- Redirect có tính vào logical request metrics/retry count không.

Redirect có thể làm một operation gửi thêm request và có rủi ro credential leakage. Test host khác nhau và assert credential scope; không chỉ kiểm tra URL cuối.

## 7. Bước 4: kiểm kê request construction

Tạo request contract theo từng operation:

| Thuộc tính | Cần ghi |
| --- | --- |
| Scheme/host/port | Base URL, HTTPS bắt buộc? |
| Path | Template và encoding rules |
| Query | Required/optional, repeated keys, ordering nếu ký số |
| Method | GET/POST/PUT/PATCH/DELETE |
| Accept | Media types và quality |
| Content-Type | JSON, form, multipart, binary |
| Charset | UTF-8 hay contract khác |
| Auth | Bearer/basic/mTLS/API key |
| Correlation | Trace/correlation/tenant headers |
| Idempotency | Header, key lifetime, scope |
| Body | DTO/schema/size/streaming |
| Content-Encoding | gzip/identity/other |
| Conditional headers | ETag, If-Match, If-None-Match |
| Custom headers | Partner contract, defaults và overrides |

### 7.1. URI construction và encoding

Kiểm tra path variables được encode như path segment, query parameters được encode như query values. Tránh nối chuỗi tùy tiện khi ID có dấu /, ?, %, dấu cách hoặc Unicode.

Nếu URI được ký số (canonical request), kiểm kê query parameter order/normalization, percent-encoding, header canonicalization, body hash, charset và newline behavior. Hai client có thể tạo URL semantically tương đương nhưng khác raw bytes, làm signature validation thất bại.

### 7.2. Header precedence

Ghi nguồn header và thứ tự override:

1. Client default headers.
2. Request-specific headers.
3. Interceptor/filter.
4. Auth mechanism.
5. HTTP engine-generated headers.

Đặc biệt với Authorization, Host, Content-Length, Accept-Encoding và correlation headers, phải biết layer nào có quyền cuối cùng. Không forward toàn bộ incoming headers từ browser/controller sang partner một cách tự động.

### 7.3. Request body replayability

Ghi body source:

- Immutable DTO serialized lại mỗi attempt.
- byte[]/String.
- File/path.
- InputStream one-shot.
- Publisher/Flux.
- Multipart parts.
- Streaming upload.

Retry/redirect chỉ an toàn khi body có thể phát lại đúng cách. Với file, kiểm tra file lifecycle và checksum. Với InputStream one-shot, một attempt có thể tiêu thụ body khiến lần sau gửi body rỗng.

## 8. Bước 5: kiểm kê converter và codec

Converter quyết định representation giữa application objects và HTTP body. Migration có thể đổi JSON field naming, date/time, number formatting, null handling, unknown properties, charset hoặc error behavior.

### 8.1. Spring blocking converters

RestTemplate/RestClient có thể dùng các HttpMessageConverter như:

- MappingJackson2HttpMessageConverter.
- StringHttpMessageConverter.
- ByteArrayHttpMessageConverter.
- ResourceHttpMessageConverter.
- Form/multipart converters.
- XML converter nếu dependency được cài.
- Custom converter do application đăng ký.

Ghi danh sách converter thực tế và **order**, media types, ObjectMapper, Jackson modules/mixins/naming strategy, unknown properties behavior, date/time timezone/format, null/empty handling, number precision, polymorphic type configuration và custom serializers/deserializers.

Converter order quan trọng khi nhiều converter có thể đọc cùng media type. Một converter custom đặt sai thứ tự có thể bắt nhầm application/json hoặc text/plain.

### 8.2. Jackson behavior phải được ghi thành contract

| Chủ đề | Câu hỏi |
| --- | --- |
| Property naming | camelCase, snake_case hay alias? |
| Unknown fields | Ignore hay fail? |
| Missing fields | Null/default/error? |
| Null values | Serialize hay omit? |
| Enum | Name, code, case-insensitive? |
| Date/time | ISO-8601, epoch, timezone? |
| Numbers | Integer/decimal precision? |
| Polymorphism | Discriminator/type rules? |
| Unicode | UTF-8, escaping? |
| Empty body | null, Optional.empty, exception? |
| Error body | Có DTO riêng? |
| Streaming | Whole object hay incremental parser? |

Không chỉ so sánh DTO fields trong test. So sánh raw JSON khi canonical/signature contract yêu cầu; nếu field order/whitespace không quan trọng, so sánh JSON tree.

### 8.3. Spring WebClient codecs

WebClient dùng HttpMessageReader/HttpMessageWriter và codecs. Kiểm kê:

- Jackson JSON decoder/encoder hoặc codec tương ứng version.
- maxInMemorySize.
- DataBuffer aggregation.
- NDJSON/streaming media types.
- defaultCodecs() và custom codecs.
- ExchangeStrategies.
- Charset handling.
- Error decoding.

maxInMemorySize là giới hạn cho một số codec buffering/aggregation behaviors, không phải global heap cap. Ghi rõ response nào được bodyToMono, bodyToFlux, toEntity hoặc collectList.

### 8.4. JDK HttpClient không tự cung cấp Jackson mapping

JDK HttpClient chủ yếu xử lý request/response transport và body handlers/publishers. JSON serialization thường do application/Jackson thực hiện. Khi chuyển từ RestClient sang JDK HttpClient, application có thể phải chịu trách nhiệm rõ hơn về JSON encode/decode, charset, error status mapping, Content-Encoding, body size limits và streaming lifecycle.

Không so sánh converter nếu một implementation không có converter layer tương đương; so sánh **representation contract và code thực thi**.

## 9. Bước 6: kiểm kê response handling

Mỗi operation cần ghi:

- Success status set (200/201/202/204?).
- Response headers được sử dụng.
- Body required/optional/empty.
- Body buffering hay streaming.
- Maximum encoded/decoded bytes.
- Charset/content coding.
- Deserialization target.
- Validation sau decode.
- Resource closure.
- Partial body behavior.
- Redirect/cache semantics.

### 9.1. Empty body và no-content

POST có thể trả 201 + JSON; DELETE có thể trả 204 không body. Client cũ có thể xử lý 204 là null; client mới có thể ném decoding exception nếu cố parse object. Ghi riêng 204, 200 empty body, 200 JSON null, whitespace body, 206 partial content và 304 not modified. Các trường hợp này không tương đương.

### 9.2. Error body

Ghi Content-Type, schema/error code, body size cap, đọc body một lần hay nhiều lần, raw body trong exception, logging, PII redaction và mapping sang application error type.

Nếu adapter mới chỉ đọc status rồi đóng response, chẩn đoán có thể mất partner error code. Nếu nó log toàn bộ body, có thể lộ dữ liệu nhạy cảm.

### 9.3. Streaming và cancellation

Ghi response body consumer: byte[]/String, Jackson DTO/list, InputStream, file, Flux/Flow Publisher hoặc callback sink.

Với streaming, kiểm tra ai đóng stream/body, cancel giữa chừng làm gì với connection, backpressure, buffer aggregation/prefetch, error sau một phần body và connection có được trả pool khi consumer fail không.

## 10. Bước 7: kiểm kê status code và exception mapping

Không coi tất cả non-2xx là cùng một lỗi.

### 10.1. Status matrix theo operation

| HTTP response | Transport meaning | Application meaning | Retry? |
| --- | --- | --- | --- |
| 200/201 | Success | DTO/result | No |
| 202 | Accepted | Async job/reference | No |
| 204 | No Content | Void/empty result | No |
| 301/302/307/308 | Redirect | Follow/reject theo policy | Not generic retry |
| 304 | Not Modified | Cache result | No |
| 400 | Bad request | Validation/input error | No |
| 401 | Unauthenticated | Auth/token flow | Only explicit refresh |
| 403 | Forbidden | Permission/config failure | No |
| 404 | Not found | Empty/not-found theo port | No by default |
| 408 | Request timeout | Transient/ambiguous tùy operation | Conditional |
| 409 | Conflict | Business conflict/in-progress | Contract-specific |
| 412 | Precondition failed | Version/ETag conflict | No generic retry |
| 413 | Payload too large | Request limit | No |
| 415 | Unsupported media | Contract/config error | No |
| 422 | Semantic validation | Business rejection | No |
| 429 | Rate limited | Throttled + Retry-After | Conditional |
| 500 | Server error | Upstream failure | Conditional |
| 502/503/504 | Gateway/unavailable/timeout | Transient or unknown outcome | Conditional |

Bảng chỉ là starting point. Application meaning được quyết định theo partner contract và operation semantics, không theo status class đơn thuần.

### 10.2. Exception taxonomy theo client

| Client | Exception thường gặp | Inventory cần xác minh |
| --- | --- | --- |
| RestClient | RestClientResponseException, ResourceAccessException | Status/error handler và wrapped cause |
| RestTemplate | HttpStatusCodeException, ResourceAccessException | ErrorHandler và response body |
| WebClient | WebClientResponseException, WebClientRequestException | onStatus, onErrorMap, cancellation |
| JDK HttpClient | IOException, HttpTimeoutException, InterruptedException | Status không tự thành exception với send |
| Apache HC5 | IOException subclasses | Retry strategy/connection exceptions |
| OkHttp | IOException, ProtocolException | Interceptor/Authenticator |
| Feign | FeignException, RetryableException | ErrorDecoder/Retryer |

Các tên trên là ví dụ phổ biến, không exhaustive. Version và custom wrappers có thể thay đổi exception thực tế.

### 10.3. Kiểm kê exception bằng tests

Đối với từng operation, mô phỏng 2xx valid JSON, 2xx malformed JSON, 204/empty body, 400/401/403/404/409/422, 429 với Retry-After, 503/504, connect refused, DNS failure, TLS certificate/hostname failure, response timeout, interrupted/cancelled và body truncated.

Ghi **exception type ở boundary của adapter** và application error cuối cùng. Không chỉ ghi exception gốc ở HTTP library.

### 10.4. Phân biệt timeout outcome và error status

Một response 504 là HTTP response đã nhận. Một HttpTimeoutException có thể là client không nhận được response hoàn chỉnh. Với POST, cả hai có thể dẫn đến outcome unknown nếu server đã commit. Không map tất cả về một PartnerUnavailableException mà bỏ mất semantics.

## 11. Bước 8: kiểm kê timeout, retry và deadline

### 11.1. Timeout taxonomy

| Timeout | Đo gì? | Inventory |
| --- | --- | --- |
| DNS timeout | Resolve host | Resolver/OS behavior |
| Connect timeout | Mở TCP connection | Engine config |
| TLS handshake timeout | Thiết lập secure channel | Engine/proxy/TLS |
| Pool acquire timeout | Chờ connection/stream slot | Pool provider |
| Response/read timeout | Chờ response/body data | Engine-specific semantics |
| Per-request timeout | Một request attempt | API request options |
| Total call deadline | Logical operation gồm attempts/backoff | Application orchestration |
| Idle timeout | Connection/body không hoạt động | Pool/stream policy |

Một client có connectTimeout=2s không có nghĩa toàn request tối đa 2s. Body read, pool acquire, upstream processing và retries có thể làm tổng thời gian dài hơn.

### 11.2. Timeout semantics không đồng nhất

- JDK HttpClient connectTimeout là timeout cho connect, còn HttpRequest.timeout là request timeout.
- Apache HC5 có connection-request, connect và response/socket timeout semantics tùy version/config.
- OkHttp phân biệt connect/read/write/call timeout.
- Reactor Netty có connect/response/read/write/connection pool timeout controls tùy API/version.
- Spring RestClient phụ thuộc request factory/engine bên dưới; Spring facade không tự định nghĩa một timeout thống nhất.

Ghi **tên API, version, scope và đo thực tế**. Không copy con số 5s từ client cũ sang một field cùng tên mà cho rằng semantics tương đương.

### 11.3. Retry nằm ở đâu?

Kiểm kê HTTP engine retry strategy, Spring Retry/Resilience4j decorator, WebClient retryWhen, Feign Retryer, application adapter loop, job scheduler/message redelivery, token refresh/authenticator và redirect following.

Một logical operation có thể bị retry ở nhiều tầng và tạo amplification. Ghi maxAttempts, initial call, backoff, jitter, retryable status/exception, idempotency, total deadline và nơi metrics đếm attempt.

### 11.4. Deadline propagation

Nếu application có deadline 5s, mỗi attempt cần dùng **remaining budget**, không dùng timeout cố định 5s lặp lại. Inventory deadline được tạo ở đâu, có truyền qua layers không, backoff có trừ vào deadline không, connect/response timeout có bị cap bởi remaining time không, cancellation được propagate thế nào và POST outcome unknown có reconcile không.

## 12. Bước 9: connection pool và resource lifecycle

Một migration có thể đổi từ Apache pooled engine sang JDK engine với resource characteristics khác. Ghi lại:

- Max total/per-route connections.
- Max idle/keep-alive.
- Connection TTL.
- Pending acquire queue/capacity.
- Eviction idle/expired.
- Validation after inactivity.
- HTTP/2 concurrent stream limits.
- Client sharing/reuse.
- Shutdown/close lifecycle.
- Leak detection.
- Metrics có sẵn.

### 12.1. Dấu hiệu pool ảnh hưởng

- p95 tăng nhưng upstream latency không tăng.
- Pool pending/acquire wait tăng.
- Connection creation/TLS handshake tăng.
- Timeouts khi concurrency vượt pool capacity.
- Idle eviction làm cold connects lặp lại.
- Một downstream chiếm hết shared pool.

Nếu client mới không expose cùng metrics, cần instrument hoặc load test để phát hiện thay đổi.

### 12.2. Connection reuse và server behavior

Keep-alive/server idle timeout có thể khiến stale connection bị reset. Kiểm kê retry-on-stale-connection, validate-after-inactivity và connection TTL. Không giả định request thất bại ở stale connection luôn safe để replay POST.

## 13. Bước 10: authentication, TLS và proxy

### 13.1. Authentication

Ghi Basic/Bearer/API key/mTLS, token provider/cache, audience/scope/tenant, refresh trigger/locking/concurrency, 401 refresh retry count, credential rotation, Authorization scope, redirect forwarding policy, secret source và redaction.

Nếu interceptor thêm token vào mọi request, kiểm tra nó chỉ chạy trên đúng host/audience. Migration thay redirect defaults có thể làm credential được gửi tới destination khác.

### 13.2. TLS

Ghi truststore/CA roots, hostname verification, client certificates/key store, TLS protocol/cipher policy, SNI/ALPN, certificate rotation/reload, custom SSLContext/SSLParameters và proxy TLS termination.

Không tắt hostname verification hoặc trust-all certificates để làm migration pass. Nếu engine mới dùng JVM default truststore thay custom truststore cũ, staging cần xác minh certificate chain thật.

### 13.3. Proxy và network routing

Ghi system proxy, explicit proxy, ProxySelector, proxy authentication, bypass list và egress routes. Test CONNECT tunnel cho HTTPS nếu môi trường yêu cầu. Đừng đưa credential upstream vào proxy auth hoặc ngược lại.

## 14. Bước 11: observability đang phụ thuộc

Observability là một phần của hành vi production. Migration làm mất metrics/traces có thể khiến incident khó phát hiện dù request vẫn thành công.

### 14.1. Metrics

Kiểm kê logical operation count, HTTP attempt count, duration histogram, status/error counters, retry count/delay/exhausted, connection pool active/idle/pending, bytes sent/received nếu có, timeout/cancel counts, compression/decompression stats và destination/operation tags.

Ghi tên metric và tags hiện tại nếu biết. Đánh dấu missing instrumentation thay vì đoán.

### 14.2. Tracing

Ghi HTTP client span có được tạo không, instrumentation tự động hay manual, W3C traceparent/baggage propagation, parent logical operation và child attempt spans, retry attributes, error status/exception recording, sampling, propagation qua executor/event loop và context cancellation.

Nếu adapter mới tạo span trùng auto-instrumentation, một request có thể bị double-count hoặc trace tree rối. Nếu mất context propagation, upstream logs không còn nối được với inbound request.

### 14.3. Logging

Ghi request/response logging interceptor/filter, log level/sampling, body logging, redaction Authorization/cookies/API keys/PII, correlation ID, exception stack traces, truncated error bodies, log format và structured fields.

Không bật log raw request/response để so sánh migration nếu payload có secret/PII. Dùng test fixtures giả và redaction tests.

### 14.4. Cardinality và dữ liệu nhạy cảm

Không dùng raw order ID, customer ID, token, idempotency key hoặc full URL với query values làm metric tags. Dùng operation templates (/orders/{id}), logical downstream và status class. Logs/traces cũng cần redaction và retention phù hợp.

## 15. Bước 12: configuration precedence và runtime wiring

Một HTTP client có thể nhận config từ nhiều nguồn:

1. Code defaults.
2. Framework defaults.
3. Spring Boot auto-configuration.
4. Custom @Bean/builder customizer.
5. Application properties/YAML/environment variables.
6. Profile/secret manager.
7. Per-client configuration.
8. Per-request override/interceptor.

Ghi **giá trị cuối cùng** và nguồn thắng, không chỉ liệt kê mọi property.

### 15.1. Configuration inventory

| Setting | Value hiện tại | Nguồn | Scope | Runtime evidence |
| --- | --- | --- | --- | --- |
| Base URL | Environment-specific | Config property | Orders client | Bound properties |
| Request factory | Apache HC5 | Custom bean | Orders client | Bean/runtime class |
| Connect timeout | 2s | Engine config | Pool/client | Timeout test |
| Response timeout | 5s | Engine config | Request | Delayed server test |
| Max connections | 100 | Pool bean | Orders upstream | Pool metrics |
| TLS truststore | Partner CA | Secret/config | Orders upstream | TLS test |
| Retry attempts | 3 | Decorator | GET only | Mock response sequence |
| Jackson modules | JavaTime + custom | ObjectMapper bean | Application | Converter test |
| Observation | Micrometer | Boot/customizer | Client | Meter/trace test |

Các values chỉ minh họa. Thay bằng evidence của hệ thống thực.

### 15.2. Profile drift

Dev/test/staging/production có thể dùng client config khác nhau. Kiểm tra test slice có request factory mock, staging có proxy/TLS gần production, production có pool/rate limits khác, environment variables override property file, secret/certificate rotation và profile-specific retry/timeouts.

Đừng cho rằng test PASS ở profile test chứng minh production dùng cùng request factory hoặc converter.

## 16. Inventory template cho từng operation

Một record nên đủ cụ thể để implement behavioral tests:

~~~yaml
downstream: orders-partner
operation: create-order
clientFacade: Spring RestClient
runtimeEngine: Apache HttpClient 5
request:
  method: POST
  uriTemplate: /v1/orders
  contentType: application/json
  accept: application/json
  charset: UTF-8
  headers:
    - Idempotency-Key
    - X-Correlation-Id
  bodyReplayable: true
  bodyMaxBytes: unknown
response:
  successStatuses: [201]
  mediaType: application/json
  bodyMode: buffered
  decoder: Jackson MappingJackson2HttpMessageConverter
  maxDecodedBytes: unknown
errors:
  400: validation
  401: token-refresh-once
  409: business-conflict
  429: throttled
  503: partner-unavailable
timeouts:
  connect: 2s
  response: 5s
  totalDeadline: unknown
retry:
  owner: application-decorator
  maxAttempts: 2
  methods: [GET]
  retryStatuses: [429, 503]
  honorsRetryAfter: true
  idempotency: partner-contract
transport:
  httpVersion: negotiated
  pool: orders-pool
  proxy: partner-egress
  tlsProfile: partner-ca
observability:
  metrics: [http.client.requests, http.client.duration]
  tracing: W3C
  logging: redacted
evidence:
  source: configuration + adapter contract tests
  verifiedAtRuntime: false
~~~

Đây là **mẫu inventory minh họa**, không phải file YAML cấu hình cho framework. Không sao chép trực tiếp vào production config nếu chưa kiểm tra schema. Các giá trị unknown phải giữ unknown cho tới khi đo/xác minh.

### 16.1. Evidence grade

Gắn evidence cho từng field:

- **Verified runtime:** quan sát class/config/metric ở runtime.
- **Verified test:** test chứng minh hành vi cụ thể.
- **Source-derived:** đọc được từ code/config nhưng chưa xác minh runtime.
- **Assumed:** giả định từ default/documentation.
- **Unknown:** chưa có dữ liệu.

Migration risk cao khi behavior quan trọng chỉ ở trạng thái Assumed/Unknown.

## 17. Xây behavioral contract matrix

| Nhóm | Cases cần ghi |
| --- | --- |
| URI | Path variable, query encoding, repeated parameters |
| Request | Method, Accept, Content-Type, body schema |
| Headers | Auth, correlation, tenant, idempotency |
| Serialization | Field naming, date, null, enum, Unicode |
| Success | 200/201/202/204, empty/body |
| Error | 400/401/403/404/409/422/429/5xx |
| Transport | Connect fail, reset, timeout, TLS |
| Retry | Attempts, backoff, Retry-After, no-retry |
| Redirect | 301/302/307/308, host change, credential |
| Compression | identity/gzip, decoded body |
| Streaming | Buffer limits, cancellation, partial body |
| Pool | Acquire wait, concurrency, reuse |
| Observability | Metric names, tags, spans, logs |
| Security | Redaction, truststore, hostname verification |

Một contract test không nhất thiết cover mọi tổ hợp. Dùng risk analysis để chọn combinations, nhưng phải cover semantics ảnh hưởng side effects/security/data correctness.

### 17.1. Test contract trên implementation cũ

Trước migration, chạy tests và lưu baseline:

- Request method/URI/headers/body.
- Response mapping.
- Exception type/application error.
- Request count/retry.
- Charset/compression.
- Empty body/streaming.
- Metrics/traces.
- Timeouts/pool behavior ở integration tests.

Nếu không có test cũ, bổ sung characterization tests trước khi thay code.

### 17.2. Chạy cùng contract suite trên adapter mới

Một port/application contract có thể được kiểm thử bằng shared test suite. Mỗi adapter factory cung cấp implementation, test cases vẫn giống nhau. Khác biệt có chủ đích phải được ghi thành decision và thay đổi application contract có kiểm soát.

Không để “adapter mới pass happy path” là tiêu chí migration duy nhất.

## 18. Thu baseline hiệu năng và vận hành

Inventory behavior cần đi kèm baseline:

- Requests/sec và concurrent in-flight.
- p50/p95/p99 logical operation latency.
- Per-attempt latency.
- Pool acquire wait/pending.
- Connect/TLS handshake frequency.
- Error/status distribution.
- Retry attempts và delays.
- CPU, heap, allocations, GC pauses.
- Raw/encoded/decoded bytes.
- Compression ratio.
- Streaming first-item và completion latency.
- Thread/event-loop utilization.

Giữ workload, payload distribution, concurrency, upstream, network và runtime gần như nhau khi so sánh old/new.

### 18.1. Baseline không phải benchmark micro đơn lẻ

JMH có thể cho biết Jackson encode/decode hoặc gzip CPU cost. Nó không cho biết pool wait, network RTT, TLS, upstream latency, redirect/retry, backpressure hoặc p99 dưới tải.

Kết hợp JMH, JFR/GC profiler và controlled HTTP load test; không thay thế một công cụ bằng công cụ khác.

### 18.2. Run metadata

~~~text
Client old/new and versions:
JDK vendor/version:
Spring/Apache/OkHttp/Reactor versions:
HTTP protocol/TLS:
Request factory/connector:
Connection pool settings:
Timeout/retry config:
Converter/codec/ObjectMapper config:
Payload fixture/schema/size:
Concurrency and request rate:
Network/proxy environment:
p50/p95/p99 and throughput:
Status/error/retry distribution:
CPU/heap/GC/pool metrics:
Test commit and environment:
Known differences / unknowns:
~~~

## 19. So sánh hai client bằng evidence

| Concern | Client cũ | Client mới | Có khác? | Evidence/test |
| --- | --- | --- | --- | --- |
| Request factory/engine | Apache HC5 | JDK HttpClient | Yes | Runtime + loopback |
| Pool limits | 100 total | JDK managed | Verify | Load test |
| HTTP version | HTTP/2 preferred | HTTP/2 preferred | Verify negotiated | TLS loopback |
| Connect timeout | 2s | 2s | Semantics differ | Delayed connect |
| Response timeout | 5s | Request timeout 5s | Possibly | Slow body test |
| JSON converter | Custom Jackson | ObjectMapper direct | Risk | Golden payload |
| Unknown fields | Ignore | Fail | Yes | Compatibility test |
| 404 | Optional.empty | Exception | Yes | Contract test |
| 503 retry | 2 retries | None | Yes | Request count |
| Gzip | Auto-decode | Manual decode | Yes | Wire test |
| Tracing | Auto Micrometer | Manual spans | Risk | Trace assertions |

Các values chỉ minh họa. Cột evidence phải chỉ tới test/metric/runtime observation thực, không phải “đọc thấy config giống nhau”.

## 20. Behavior cần chú ý theo từng migration path

### 20.1. RestTemplate → RestClient

So sánh request factory, message converters và order, interceptors, ErrorHandler với retrieve/onStatus/exchange, URI template handling, default headers, request factory buffering và observation instrumentation.

Không phải mọi RestTemplate customization tự động chuyển thành RestClient configuration.

### 20.2. RestClient → JDK HttpClient

So sánh Spring converter với application codec, status handling, request/response body handlers, compression/decompression, redirect/auth/proxy/TLS, connection reuse/lifecycle và metrics/tracing.

JDK send trả HttpResponse cho cả status 4xx/5xx; không tự biến tất cả thành exception. JDK HttpClient không có Jackson converter mặc định.

### 20.3. RestClient → WebClient

Đây là thay đổi cả **execution model**:

- Blocking call thành reactive publisher.
- Cancellation/backpressure semantics.
- Event-loop vs worker threads.
- Error channel onError khác exception trực tiếp.
- Retry operators/subscription count.
- Codec/DataBuffer memory behavior.
- Context propagation và tracing.
- Response body consumption lifecycle.

Không gọi block() trên Reactor event-loop để giữ nguyên blocking service một cách vô thức.

### 20.4. Feign → RestClient/WebClient/JDK

Kiểm kê Feign-specific behaviors: @FeignClient URL/name/load-balancing, Contract/annotations, Encoder/Decoder, ErrorDecoder, Retryer, Request interceptors, Request.Options, circuit breaker/fallback, Micrometer capabilities và OAuth/load balancer integration.

Nếu bỏ Feign, phải quyết định rõ ai thay từng behavior; không chỉ thay interface proxy bằng RestClient bean.

### 20.5. Apache HC5 → JDK/OkHttp/Reactor Netty

So sánh pool semantics/limits, idle/expired eviction, TTL/keep-alive, connection reuse, DNS/proxy, TLS/client certificates, HTTP/2, redirect/auth, compression, response timeout/cancellation, metrics và shutdown lifecycle.

Không suy ra maxConnections=100 tương đương giữa pool implementations nếu concurrency semantics khác.

## 21. Characterization test cho request/response

Ví dụ RestClient hiện tại được bind vào MockRestServiceServer:

~~~java
RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient client = builder.build();

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andExpect(header("Accept", "application/json"))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));

OrderView result = client.get()
        .uri("/v1/orders/{id}", "A-101")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(OrderView.class);

assertEquals("PAID", result.status());
server.verify();
~~~

Đây là **characterization test** của request contract. Nó không chứng minh pool/TLS/network behavior vì MockRestServiceServer chặn ở request factory. Các transport behaviors cần loopback/integration tests riêng.

### 21.1. Test error mapping

Nếu client cũ map 404 thành empty result, viết test ở **application adapter boundary** để chứng minh semantics đó. Đừng chỉ assert HttpClientErrorException.NotFound nếu application không bao giờ nhận exception này.

### 21.2. Test converter golden payload

Lưu payload fixtures đã ẩn danh hóa và expected application model:

- Field naming và alias.
- Date/time offset.
- Enum unknown values.
- Null/missing fields.
- Large integer/decimal.
- Unicode.
- Unknown extra fields.
- Empty body.

Chạy cùng fixtures qua old/new converter và so sánh semantic model hoặc canonical JSON theo contract.

## 22. Runtime diagnostics và giới hạn quan sát

Có thể ghi request factory của RestTemplate trong test/dev:

~~~java
RestTemplate template = applicationContext
        .getBean(RestTemplate.class);

ClientHttpRequestFactory factory =
        template.getRequestFactory();

System.out.println(factory.getClass().getName());
~~~

Đây là diagnostic trong test/dev, không nên in bean details ra production logs thường xuyên. Nếu Spring Boot quản lý nhiều RestTemplates, chọn đúng bean name/qualifier.

Với RestClient, Spring facade không cung cấp một public getter tổng quát để lấy mọi chi tiết request factory sau build; hãy xác minh từ builder/configuration và runtime bean wiring. Tránh reflection vào private fields như một migration contract vì internal implementation có thể đổi theo patch version.

Với WebClient, lưu connector do configuration tạo ra; đừng giả định có thể truy xuất connector từ mọi built client qua public API. Có thể instrument builder/customizer ở composition root để ghi engine/config một lần.

## 23. Inventory security và data handling

Ngoài transport/codec/errors/observability, ghi:

- Request/response có chứa PII/payment/secret không.
- Header nào cần redact.
- Error body có thể phản chiếu token hoặc user data không.
- Compression có làm thay đổi data handling limits không.
- Temporary files/buffers có được xóa/clear đúng không.
- Redirect có gửi auth/cookie sang host khác không.
- TLS truststore có certificate private CA không.
- Logs/traces/metrics retention và access.
- Body buffering có làm tăng exposure window không.

Nếu client mới tự động log request body hoặc giữ body trong exception, đó là behavior/security regression dù functional tests pass.

## 24. Đánh giá completeness và migration readiness

| Area | Minimum evidence trước migration |
| --- | --- |
| Call sites | Tất cả usages/downstream đã liệt kê |
| Engine | Runtime request factory/connector xác nhận |
| Request | Method/URI/headers/body contract |
| Converter | Golden payload tests hoặc serializer config |
| Response | Status/empty/streaming semantics |
| Errors | Application mapping và retryability |
| Timeouts | Connect/response/total deadline phân biệt |
| Retry | Owner, attempts, backoff, idempotency |
| Pool | Limits/reuse/pending/lifecycle |
| TLS/proxy | Trust, hostname, route verified |
| Observability | Metrics/traces/logging parity |
| Performance | Baseline dưới workload đại diện |
| Security | Redaction/credential scope/body limits |

Gắn trạng thái cho từng item:

- VERIFIED: có runtime/test evidence.
- SOURCE_ONLY: chỉ xác nhận từ source/config.
- UNKNOWN: chưa xác minh.
- NOT_APPLICABLE: không dùng cho operation đó, có lý do.

Không tự gán VERIFIED chỉ vì code compile hoặc happy-path test pass.

## 25. Anti-pattern khi kiểm kê

**“Chỉ tìm dependency trong build file.”** Không tìm được custom wrappers, bean wiring và call sites.

**“Thấy RestClient là biết JDK engine.”** Sai; request factory có thể là Apache HC5 hoặc implementation khác.

**“Config connect timeout giống nhau nghĩa semantics giống nhau.”** Sai; timeout scope khác theo engine.

**“Cùng ObjectMapper bean là converter behavior giống nhau.”** Chưa đủ; converter order, modules, media types, streaming và customizers cũng ảnh hưởng.

**“Tất cả 4xx đều client error, không cần phân biệt.”** Sai; 401, 404, 409, 429 có ý nghĩa khác nhau.

**“Tất cả 5xx retry được.”** Sai; operation idempotency, outcome unknown và deadline phải được xem xét.

**“Một method service tương ứng một HTTP request.”** Sai nếu có token refresh, pagination, redirect, retries hoặc follow-up calls.

**“Timeout 5s là total deadline 5s.”** Không nhất thiết; có thể chỉ là connect hoặc response timeout.

**“MockRestServiceServer chứng minh TLS/pool.”** Sai; nó không mở TCP socket.

**“Metrics không ảnh hưởng behavior migration.”** Sai; mất spans/counters làm giảm khả năng vận hành.

**“Body logging giúp debug nên bật mặc định.”** Rủi ro secrets/PII và tăng allocations/copies.

**“Unknown cứ điền theo default của library mới.”** Sai; cần evidence hoặc decision rõ.

**“Benchmark chỉ một payload là đủ.”** Sai; size/entropy/charset/schema thay đổi kết quả.

**“Đổi cả engine, retry và timeout trong một release.”** Khó xác định regression và rollback.

## 26. Checklist kiểm kê trước migration

- [ ] Đã liệt kê mọi outbound HTTP client instances và call sites.
- [ ] Đã nhóm theo downstream và logical operations.
- [ ] Đã xác định facade và runtime transport engine/request factory/connector.
- [ ] Đã ghi client builder, bean qualifier, customizers và configuration precedence.
- [ ] Đã ghi HTTP version, redirect, proxy, DNS, TLS và host allowlist.
- [ ] Đã ghi connection pool, keep-alive, TTL, pending queue và lifecycle.
- [ ] Đã ghi URI template, encoding, method, query và headers.
- [ ] Đã ghi body media type, charset, replayability và size.
- [ ] Đã ghi converter/codec order, ObjectMapper modules và JSON semantics.
- [ ] Đã ghi response status, empty body, buffering/streaming và limits.
- [ ] Đã ghi Content-Encoding/transparent decompression.
- [ ] Đã ghi exception types ở adapter boundary và application mapping.
- [ ] Đã ghi connect/response/pool/total deadline semantics.
- [ ] Đã ghi retry owner, attempts, status, backoff, Retry-After và idempotency.
- [ ] Đã ghi auth/token refresh/redirect credential scope.
- [ ] Đã ghi metrics, tracing, context propagation, logging và redaction.
- [ ] Đã có characterization/contract tests cho old behavior.
- [ ] Đã có loopback/integration tests cho TLS/pool/timeout khi cần.
- [ ] Đã thu baseline latency, throughput, CPU, heap, GC và request count.
- [ ] Mọi unknown được đánh dấu rõ và có owner/next evidence.
- [ ] Đã có behavioral contract suite có thể chạy trên client mới.
- [ ] Không có secrets/PII trong inventory artifact hoặc logs.

## 27. Bài tập thực hành tổng hợp

Một ứng dụng Orders dùng Spring RestTemplate với Apache HC5. Team muốn chuyển sang RestClient/JDK HttpClient nhưng phải giữ hành vi đối tác.

1. Liệt kê mọi bean RestTemplate, builder và call sites.
2. Xác minh runtime ClientHttpRequestFactory thực tế.
3. Ghi Apache pool limits, keep-alive, TTL, eviction và pending metrics.
4. Ghi connect, response, pool acquire và total operation deadlines.
5. Xác minh HTTP version, proxy, DNS, TLS truststore và redirect behavior.
6. Lập request contract cho GET order, POST create và DELETE cancel.
7. Ghi headers mặc định, auth interceptor, tenant/correlation và idempotency key.
8. Xác định mọi HttpMessageConverters và thứ tự.
9. Chụp golden JSON fixtures đã ẩn danh hóa.
10. Test null/missing/unknown fields, enum/date/Unicode/empty body.
11. Lập status/error mapping cho 200/201/204/400/401/403/404/409/422/429/503.
12. Xác định exception type thực tế ở adapter boundary.
13. Tìm mọi retry ở engine, Spring Retry, adapter và scheduler.
14. Xác định operation nào idempotent và body nào replayable.
15. Ghi transparent gzip và decoded-size limits.
16. Kiểm kê streaming, body lifecycle và cancellation.
17. Ghi Micrometer metrics, trace propagation và logging redaction.
18. Viết MockRestServiceServer characterization tests cho request/status/converter.
19. Viết MockWebServer integration tests cho timeout/TLS/redirect khi cần.
20. Thu JMH/JFR/load baseline cho payload nhỏ/vừa/lớn.
21. Đánh dấu từng inventory field VERIFIED/SOURCE_ONLY/UNKNOWN.
22. Chạy shared contract suite với RestClient/JDK implementation mới.
23. So sánh behavior differences và tạo decision records.
24. Chỉ bắt đầu rollout khi behavior critical có evidence và rollback path rõ.

### Câu hỏi tự kiểm tra

**1.** Vì sao tên RestClient không đủ để biết HTTP engine?  
**Đáp án:** RestClient là facade; request factory có thể dùng JDK, Apache HC5 hoặc engine khác.

**2.** Tại sao phải xác định runtime bean thay vì chỉ đọc source?  
**Đáp án:** Spring Boot auto-configuration, customizers, profiles và bean overrides có thể thay implementation cuối cùng.

**3.** Converter order ảnh hưởng gì?  
**Đáp án:** Nhiều converter có thể hỗ trợ media type tương tự; order/custom config quyết định converter nào đọc/ghi body.

**4.** Vì sao 404 cần mapping theo operation?  
**Đáp án:** Có API coi là absence/Optional.empty, API khác coi là error; application contract mới quyết định.

**5.** Connect timeout có phải total deadline không?  
**Đáp án:** Không; pool acquire, TLS, response body, retries/backoff và application processing có thể kéo dài hơn.

**6.** Một logical operation có thể tạo nhiều wire requests vì sao?  
**Đáp án:** Retry, redirects, token refresh, pagination và follow-up calls.

**7.** Vì sao phải ghi body replayability?  
**Đáp án:** Retry/redirect có thể cần gửi lại body; InputStream/stream một lần không tự replay được.

**8.** MockRestServiceServer có xác minh connection pool không?  
**Đáp án:** Không; nó mock request factory, không chạy socket/connection pool thực.

**9.** Tại sao observability là một phần migration contract?  
**Đáp án:** Mất metrics/traces/log context làm giảm khả năng phát hiện, chẩn đoán và vận hành lỗi.

**10.** Khi một field chưa rõ, nên làm gì?  
**Đáp án:** Ghi UNKNOWN/SOURCE_ONLY và thu evidence; không tự điền theo default của client mới.

> **Ghi nhớ:** Trước khi thay HTTP client, phải biết chính xác **transport engine, request factory/connector, converter/codec, status và exception mapping, timeout/retry, pool/TLS/proxy/auth và observability** đang hoạt động thế nào. Ghi theo từng downstream/operation, gắn evidence cho mỗi kết luận và biến behavior quan trọng thành contract tests. Migration chỉ an toàn khi implementation mới giữ được semantics cần thiết hoặc mọi khác biệt đã được quyết định, kiểm thử và quan sát rõ ràng.
