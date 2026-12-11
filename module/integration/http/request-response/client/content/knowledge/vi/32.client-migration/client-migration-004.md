# Chuyển RestTemplate sang RestClient trong ứng dụng đồng bộ

Một ứng dụng Spring MVC đang dùng **RestTemplate** để gọi hệ thống tồn kho, thanh toán và dịch vụ đối tác. Nhóm phát triển muốn chuyển sang **RestClient** để tận dụng API fluent dễ đọc, cấu hình nhất quán và cách kiểm soát response rõ ràng hơn. Yêu cầu quan trọng nhất không phải thay một lời gọi Java này bằng một lời gọi Java khác: **hợp đồng HTTP và hành vi nghiệp vụ phải được giữ nguyên**. GET vẫn gửi đúng URL, credentials và Accept header; POST vẫn có Content-Type/body như trước; 404/429/503 vẫn được phân loại chính xác; timeout, retry, connection pooling và quan sát không bị thay đổi âm thầm.

**RestClient vẫn là HTTP client đồng bộ (synchronous/blocking)**. Di chuyển từ RestTemplate sang RestClient **không** tự chuyển ứng dụng sang reactive, không thay thế Spring MVC bằng WebFlux, không tạo backpressure và không khiến network latency biến mất. Điểm lợi là mô hình request/response được diễn đạt rõ hơn và có thể cấu hình nhất quán; hiệu quả và tính đúng đắn vẫn phụ thuộc underlying HTTP transport, connection management, JSON codecs và cách ứng dụng xử lý lỗi.

Bài học thuộc chương **Chuyển đổi client** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, headers, HTTP methods, phản hồi, authentication, timeouts, retry, connection pooling, observability và kiểm thử các tình huống mạng bất thường. Ở đây ta xây dựng **lộ trình migration có thể kiểm chứng**, dùng Java 21+, Spring Framework 6.1+ (RestClient xuất hiện từ 6.1), JUnit 5 và HTTP test server.

Sau khi học, bạn có thể:

1. Phân biệt mục tiêu **đổi API gọi HTTP** với mục tiêu **đổi kiến trúc thực thi**.
2. Kiểm kê các điểm dùng RestTemplate, cấu hình request factory, interceptors, error handlers, converters và URI builders trước migration.
3. Chuyển các thao tác **GET, POST, PUT, PATCH, DELETE, HEAD**, ResponseEntity và generic collection responses sang API của RestClient.
4. Giữ nguyên **method, URL/encoding, headers, authentication, payload, allowed statuses và error taxonomy**.
5. Hiểu khác biệt **retrieve()**, **toEntity()**, **toBodilessEntity()**, **onStatus()**, **defaultStatusHandler()** và **exchange()**.
6. Di chuyển các cấu hình **connection pooling, connect/read timeouts, interceptors, message converters và observability** có kiểm soát.
7. Dùng **RestClient.create(restTemplate)** làm một bước chuyển tiếp khi phù hợp, nhưng không mặc định cấu hình và semantics được sao chép tuyệt đối.
8. Thiết kế **adapter boundary** để đổi implementation mà không lan thay đổi ra business/domain code.
9. Viết **parity/contract tests** bằng JUnit 5, MockWebServer hoặc MockRestServiceServer trước khi bật client mới.
10. Triển khai **canary, feature flag, rollback**, so sánh metrics, failure classification và xử lý những sai lệch trong migration.

> **Phạm vi phiên bản:** Ví dụ sử dụng API Spring Framework 6.1+ và Java 21. Một số signatures, default HTTP request factories, interceptor/observation integrations và timeout setters thay đổi theo Spring/Boot/Apache HttpClient versions. Trước khi đưa vào production, dùng dependency BOM của dự án để xác nhận API, compile và chạy parity tests. Các code fragments trong bài phục vụ học tập, không phải bản build đã được thực thi. Không có SPECIAL_NOTE bổ sung.

## 1. RestTemplate và RestClient: bản chất và phạm vi chuyển đổi

### 1.1. Hai API cho cùng mô hình HTTP đồng bộ

**RestTemplate** có các convenience methods quen thuộc:

~~~java
ProductDto product = restTemplate.getForObject(
        "/v1/products/{id}", ProductDto.class, productId);
~~~

**RestClient** biểu diễn request thành các bước:

~~~java
ProductDto product = restClient.get()
        .uri("/v1/products/{id}", productId)
        .retrieve()
        .body(ProductDto.class);
~~~

Ở cả hai trường hợp, nếu gọi trong một Spring MVC handler blocking, thread gọi đợi kết quả HTTP theo underlying implementation. Mỗi API có thể cùng dùng **ClientHttpRequestFactory**, **HttpMessageConverter** và **ClientHttpRequestInterceptor**. Tuy nhiên, cách cấu hình mặc định, status handling và response consumption có những đường đi khác nhau cần test.

### 1.2. Những thứ migration có thể cải thiện

- Fluent DSL thể hiện method, URI, headers, body và response handling theo thứ tự dễ đọc.
- Dễ dùng builder để cấu hình client theo từng upstream, thay vì một RestTemplate global với nhiều mutation.
- Có cách khai báo **onStatus** trên request và **defaultStatusHandler** trên builder.
- Có API **exchange** để kiểm soát response headers/status/body khi cần.
- Cùng hệ sinh thái Spring HTTP message converters, observation và request factories; thuận lợi cho refactor từng bước.

Đó là lợi ích **API/design/maintainability**, không phải bằng chứng tự động cải thiện throughput hoặc p99. Muốn tối ưu hiệu năng, phải benchmark HTTP connector, pool, retries và workload thực.

### 1.3. Những thứ không tự thay đổi

| Thành phần | Sau khi đổi RestTemplate sang RestClient |
| --- | --- |
| **Mô hình thực thi** | Vẫn đồng bộ/blocking ở API gọi. |
| **Mạng** | Vẫn dùng TCP/TLS/HTTP, bị chi phối bởi DNS và provider latency. |
| **Connection pool** | Chỉ giống cũ nếu request factory/pool được cấu hình và reuse tương đương. |
| **Timeout** | Không tự an toàn hơn; cần cấu hình đúng transport và overall deadline. |
| **Retry** | Không tự có chính sách retry nghiệp vụ phù hợp. |
| **Idempotency** | POST/PATCH vẫn có rủi ro duplicate side effect khi retry. |
| **Authentication** | Credential source/refresh/forwarding phải được giữ hoặc thiết kế lại rõ. |
| **JSON contract** | DTO/schema/content type cần parity tests; converter config có thể thay đổi. |
| **Error mapping** | Default 4xx/5xx có thể tương đồng nhưng custom handlers cần migration. |
| **Observability** | Trace/metrics phụ thuộc instrumentation và client setup. |

### 1.4. Khi nào không cần chuyển ngay?

Nếu ứng dụng ổn định, RestTemplate đã được bao bởi adapter rõ, đáp ứng SLO và đang có nhiều custom transport behaviors khó tái hiện, migration nên là một **công việc có giá trị xác định** và có test/rollback. Không cần thay toàn bộ client trong một commit lớn chỉ vì API mới xuất hiện. RestTemplate vẫn tồn tại và có thể tiếp tục được dùng trong các hệ thống hiện hữu tùy chính sách hỗ trợ/version của Spring.

### 1.5. Không nhầm RestClient với WebClient

~~~mermaid
flowchart TD
    A["Cần chuyển HTTP client?"] --> B{"Giữ ứng dụng đồng bộ?"}
    B -->|Có| C["RestTemplate -> RestClient"]
    B -->|Không; reactive end-to-end| D["Đánh giá WebClient + Reactor"]
    C --> E["Giữ blocking transaction/thread model"]
    D --> F["Publisher, scheduling, cancellation/backpressure"]
~~~

Nếu mục tiêu duy nhất là làm code synchronous rõ hơn, chọn RestClient. Chuyển sang WebClient chỉ để sau đó gọi **block()** trên từng request thường tăng độ phức tạp mà không tự đem lại lợi ích reactive. Nếu mục tiêu là chuyển cả server, database và downstream sang reactive, đó là một chương trình migration khác.

## 2. Kiểm kê trước migration: configuration là một phần của contract

### 2.1. Không chỉ tìm các chỗ getForObject

Cần kiểm kê các usage:

| Nhóm | Những API/đặc tính cần tìm | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| **GET** | getForObject, getForEntity, exchange GET | Sai URI, body, null/404 semantics. |
| **POST** | postForObject, postForEntity, postForLocation, exchange | Sai body/content type/location/idempotency. |
| **PUT/PATCH/DELETE** | put, patchForObject, delete, exchange | Sai methods, 204 semantics, version precondition. |
| **Headers** | HttpEntity, RequestEntity, defaultHeader, interceptors | Mất Authorization, Accept, correlation IDs. |
| **Generic response** | exchange + ParameterizedTypeReference | Mất generic type List/Page. |
| **URI building** | UriTemplateHandler, defaultUriVariables, encodingMode | Double-encoding, đổi path/query. |
| **Transport** | ClientHttpRequestFactory, Apache/JDK, proxy, TLS | Đổi pool, keep-alive, timeout và SSL. |
| **Error** | ResponseErrorHandler, catch HttpStatusCodeException | Thay 404/503 bằng decoder failure hoặc exception khác. |
| **Converters** | HttpMessageConverter list, ObjectMapper, charset | Đổi JSON fields, enum/date/null behavior. |
| **Cross-cutting** | Interceptors, initializers, observation/tracing, load balancing | Mất headers, metrics, retries hoặc context. |
| **Resilience** | RetryTemplate, Spring Retry, Resilience4j, circuit breaker | Retry policy/attempts thay đổi. |
| **Testing** | MockRestServiceServer, WireMock, MockWebServer | Test mocks che wire behavior hoặc không còn bind được. |

Mỗi dependency/upstream nên có một **inventory sheet ở cấp thiết kế** gồm operation name, HTTP method/path, auth, headers, request/response DTOs, allowed statuses, error codes, timeouts, retry, caller count và criticality. Đó là checklist tổ chức, không phải yêu cầu tạo thêm file khi thực hiện bài học này.

### 2.2. Ghi lại runtime behavior hiện tại

Một RestTemplate có thể được cấu hình bằng:

~~~java
RestTemplate template = new RestTemplate(requestFactory);
template.setInterceptors(interceptors);
template.setErrorHandler(customErrorHandler);
template.setMessageConverters(converters);
template.setUriTemplateHandler(uriTemplateHandler);
~~~

Không mặc định mỗi setting có thể được sao chép từng dòng 1:1 vào RestClient mà không kiểm chứng. **Request factory** ảnh hưởng deadline/connection pooling; **error handler** ảnh hưởng exception mapping; **message converters** ảnh hưởng JSON; **URI template handler** ảnh hưởng request target. Nếu cũ dùng **RestTemplateBuilder** của Spring Boot có additional customizers, cần tìm nơi cấu hình chúng.

### 2.3. Chốt baseline trước khi thay code

Một baseline hữu ích cho mỗi operation:

~~~text
operation = inventory.getBySku
method = GET
path = /v1/inventory/{sku}
query = includeReserved=false
Accept = application/json
authentication = bearer token from scoped provider
success = 200 with InventoryDto JSON
404 = NOT_FOUND (typed)
429 = RATE_LIMITED (preserve Retry-After)
5xx = UPSTREAM_UNAVAILABLE
connect timeout = 1 s
read/response timeout = 3 s
overall logical deadline = 5 s
retry = GET only, bounded, budget-aware
HTTP version = from production transport
~~~

Giá trị chỉ để minh họa. Parity tests không so exact Java objects một cách mù quáng; chúng so **observable HTTP contract** và mapping ở application boundary.

### 2.4. Phân biệt hành vi đang tồn tại với hành vi muốn có

Một RestTemplate cũ có thể có bug: nuốt mọi 404/503 thành null, gửi Authorization qua redirect không an toàn, hoặc retry POST mù quáng. Đổi RestClient không nên đóng băng bug chỉ để đạt parity. Nhưng sửa security/semantics cùng lúc với migration sẽ khó quy lỗi khi regression.

Tách quyết định:

1. **Behavior-preserving migration:** Không đổi contract đã được phê duyệt; parity tests bảo vệ.
2. **Intentional behavior change:** Thay đổi có spec, test, rollout và consumer coordination riêng.
3. **Security-critical fix:** Có thể triển khai trước hoặc cùng migration, nhưng ghi rõ impact, risk và rollback.

Đừng ghi “100% parity” nếu đã cố ý thay exception taxonomy/HTTP behavior mà chưa thống nhất với consumers.

## 3. Bảng ánh xạ API từ RestTemplate sang RestClient

| RestTemplate trước migration | RestClient tương ứng | Lưu ý parity |
| --- | --- | --- |
| **getForObject(url, Foo.class, vars)** | **get().uri(url, vars).retrieve().body(Foo.class)** | Body rỗng có thể trả null; validate contract. |
| **getForEntity(url, Foo.class, vars)** | **get().uri(...).retrieve().toEntity(Foo.class)** | Giữ status và headers. |
| **postForObject(url, dto, Foo.class)** | **post().uri(...).body(dto).retrieve().body(Foo.class)** | Content-Type, encoding và error status. |
| **postForEntity(url, dto, Foo.class)** | **post().uri(...).body(dto).retrieve().toEntity(Foo.class)** | 201 Location/ETag và null body. |
| **postForLocation(...)** | **post().uri(...).body(dto).retrieve().toBodilessEntity().getHeaders().getLocation()** | Verify 201/Location contract, not just null. |
| **put(url, body, vars)** | **put().uri(...).body(body).retrieve().toBodilessEntity()** | Allowed 200/204 statuses vary by contract. |
| **patchForObject(...)** | **patch().uri(...).body(...).retrieve().body(Foo.class)** | Underlying request factory must support PATCH. |
| **delete(url, vars)** | **delete().uri(...).retrieve().toBodilessEntity()** | 204 may be success; 404 policy explicit. |
| **headForHeaders(url, vars)** | **head().uri(...).retrieve().toBodilessEntity().getHeaders()** | HEAD has no message content. |
| **exchange(url, method, entity, Foo.class)** | **method(...).uri(...).headers(...).body(...).retrieve().toEntity(Foo.class)** | Status handlers and response metadata must match. |
| **exchange(..., ParameterizedTypeReference<T>)** | **retrieve().body(ParameterizedTypeReference<T>) / toEntity(...)** | Preserve generic type. |
| **execute(RequestCallback, ResponseExtractor)** | **exchange((request,response) -> ...)** | Manual body/status/close/resource behavior. |
| **setErrorHandler(...)** | **defaultStatusHandler(...) hoặc onStatus(...)** | Error mapping order, accepted statuses, body ownership. |
| **setInterceptors(...)** | **RestClient.Builder.requestInterceptor(...)** | Order, redaction, header forwarding. |
| **setMessageConverters(...)** | **RestClient.Builder.messageConverters(...)** | ObjectMapper and converters. |
| **setUriTemplateHandler(...)** | **RestClient.Builder.uriBuilderFactory(...)** | BaseUrl/encoding/default vars precedence. |

Đây là **bảng định hướng thao tác**, không phải script thay thế tự động. RestTemplate callback APIs có thể bao nhiều logic custom; RestClient fluent chain có **retrieve** và **exchange** khác nhau về status handling. Việc đổi chữ ký mà bỏ qua semantic contract sẽ tạo regression dù mã Java compile.

## 4. Ví dụ đầy đủ: GET tồn kho trong ứng dụng đồng bộ

### 4.1. Contract trước khi viết code

Giả sử upstream có API:

~~~http
GET /v1/inventory/SKU-7 HTTP/1.1
Host: inventory.example.test
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-7","availableUnits":42}
~~~

Quy tắc:

- **200** phải mang JSON object có sku và availableUnits hợp lệ.
- **404** được map sang InventoryNotFound, không biến thành null tùy tiện.
- **401/403** là authentication/authorization failures.
- **429** giữ Retry-After và policy retry nếu có.
- **5xx** là upstream HTTP error, không cố parse error body thành InventoryDto.
- **200 body rỗng/JSON null/sai schema** là response contract failure.

### 4.2. DTO có semantic validation

~~~java
public record InventoryDto(String sku, Long availableUnits) {
    public void validate() {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                    "Inventory sku is required");
        }
        if (availableUnits == null || availableUnits < 0) {
            throw new IllegalArgumentException(
                    "Inventory availableUnits must be nonnegative");
        }
    }
}
~~~

Long thay vì long tránh việc thiếu field bị tự biến thành primitive zero theo một số cấu hình JSON decoder. Không coi một DTO parse được là hợp lệ nếu chưa chạy validation.

### 4.3. Phiên bản RestTemplate trước migration

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

public final class LegacyInventoryGateway {
    private final RestTemplate template;
    private final String rootUrl;

    public LegacyInventoryGateway(
            RestTemplate template, String rootUrl) {
        this.template = template;
        this.rootUrl = rootUrl;
    }

    public InventoryDto get(String sku) {
        RequestEntity<Void> request = RequestEntity.get(
                    java.net.URI.create(rootUrl + "/v1/inventory/"
                            + sku))
                .accept(MediaType.APPLICATION_JSON)
                .build();

        ResponseEntity<InventoryDto> response =
                template.exchange(request, InventoryDto.class);
        InventoryDto inventory = response.getBody();
        if (inventory == null) {
            throw new IllegalStateException(
                    "Missing inventory response body");
        }
        inventory.validate();
        return inventory;
    }
}
~~~

**Chú ý quan trọng:** Đây là mã legacy **đơn giản hóa để minh họa**, nhưng nối sku trực tiếp vào URL là không an toàn nếu sku chứa ký tự đặc biệt như slash, question mark, ampersand hoặc percent. **Không mang anti-pattern này sang RestClient.** Trước migration, baseline phải test thực tế URI encoding của code đang chạy; khi sửa URI building an toàn cần ghi rõ behavioral change. Không để API gateway cho phép arbitrary URL/host từ sku.

### 4.4. Phiên bản RestClient sau migration

~~~java
import java.util.Objects;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;

public final class InventoryGateway {
    private final RestClient restClient;

    public InventoryGateway(RestClient restClient) {
        this.restClient = Objects.requireNonNull(restClient);
    }

    public InventoryDto get(String sku) {
        ResponseEntity<InventoryDto> response = restClient.get()
                .uri("/v1/inventory/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .toEntity(InventoryDto.class);

        if (response.getStatusCode().value() != 200) {
            throw new IllegalStateException(
                    "Unexpected inventory status "
                            + response.getStatusCode().value());
        }

        InventoryDto dto = response.getBody();
        if (dto == null) {
            throw new IllegalStateException(
                    "Missing inventory response body");
        }
        dto.validate();
        return dto;
    }
}
~~~

Ở đây **retrieve()** có default 4xx/5xx status handling; với 4xx/5xx, mã có thể ném trước khi trả ResponseEntity. Nhánh kiểm tra status sau retrieve dành cho **2xx/3xx ngoài contract**. Để giữ typed 404/429/503 mapping từ legacy, cần cấu hình status handler ở phần 8.

### 4.5. Tạo RestClient theo từng upstream

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .build();

InventoryGateway inventoryGateway =
        new InventoryGateway(inventoryClient);
~~~

Một **singleton RestClient** được cấu hình hoàn chỉnh trước khi ứng dụng nhận traffic thường thích hợp hơn việc tạo client mới trong mỗi request. Cần xác nhận request factory bên dưới có connection reuse/pooling như mong muốn, nhất là khi ứng dụng có high concurrency và nhiều upstreams.

### 4.6. Khi cần chỉ lấy body

~~~java
InventoryDto dto = inventoryClient.get()
        .uri("/v1/inventory/{sku}", "SKU-7")
        .retrieve()
        .body(InventoryDto.class);

if (dto == null) {
    throw new IllegalStateException(
            "200 without required JSON body");
}
dto.validate();
~~~

**body(Foo.class)** ngắn gọn nhưng làm mờ status/headers thành công nếu use case cần ETag, Last-Modified, Location hoặc rate-limit hints. Dùng **toEntity** khi cần response metadata hoặc test status. Với endpoint có **204 no body** là success, không dùng một quy tắc global “body null luôn là lỗi”.

## 5. URI, path variables và query parameters: tránh sai lệch trên HTTP wire

### 5.1. Chuyển path variables bằng URI template

Trước:

~~~java
template.getForObject(
        "https://inventory.example.test/v1/inventory/{sku}",
        InventoryDto.class, sku);
~~~

Sau:

~~~java
restClient.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .body(InventoryDto.class);
~~~

Nếu RestClient có baseUrl tương ứng, URI template expansion giúp tránh string concatenation. **Nhưng URI encoding không thể đánh giá chỉ bằng mắt**: cách encode path variable chứa slash/percent và pre-encoded value chịu ảnh hưởng UriBuilderFactory/encoding mode. Viết tests với **space, slash, percent, Unicode, question mark, ampersand** theo contract. Không tự double-encode giá trị đã được encode trước.

### 5.2. Query parameters có ký tự đặc biệt

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;

String searchTerm = "gỗ & kim loại";

List<ItemDto> items = inventoryClient.get()
        .uri(builder -> builder
                .path("/v1/items")
                .queryParam("search", searchTerm)
                .queryParam("page", 1)
                .build())
        .retrieve()
        .body(new ParameterizedTypeReference<List<ItemDto>>() {});
~~~

Ví dụ giả định **ItemDto** có converter phù hợp và endpoint trả array. Với một value chứa khoảng trắng, ampersand và Unicode, request target phải được encode thành **một query parameter**, không tự tách thành các parameters khác. Test **raw path/query** nhận tại HTTP server; không dùng URL string đã decode rồi assert sai ý nghĩa.

### 5.3. Chú ý URI builder factory và precedence của baseUrl

Một RestTemplate có custom UriTemplateHandler/DefaultUriBuilderFactory có thể dùng **EncodingMode**, default variables và một base URL khác. RestClient có API builder **baseUrl**, **defaultUriVariables**, **uriBuilderFactory**; nếu dùng custom UriBuilderFactory, hãy xác nhận mối quan hệ precedence trong Spring version thực tế.

Ví dụ cấu hình tường minh:

~~~java
import org.springframework.web.util.DefaultUriBuilderFactory;
import org.springframework.web.client.RestClient;

DefaultUriBuilderFactory uriFactory =
        new DefaultUriBuilderFactory(
                "https://inventory.example.test");
uriFactory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

RestClient client = RestClient.builder()
        .uriBuilderFactory(uriFactory)
        .build();
~~~

**Mục tiêu không phải chọn một EncodingMode cho mọi ứng dụng**. Nếu legacy client có encoding mode khác, thay đổi đó có thể tác động tới path variables chứa slash hoặc raw percent. Baseline tests phải quyết định cái nào là behavior hợp contract, và migration cần thống nhất với provider trước khi thay.

### 5.4. Tuyệt đối không để người gọi tự chọn absolute URI tùy ý

~~~java
// Không làm thế này nếu input là URL không đáng tin:
restClient.get()
        .uri(userSuppliedUrl)
        .retrieve()
        .body(String.class);
~~~

Absolute URI do caller điều khiển có thể bỏ qua upstream allowlist, tạo SSRF, gọi loopback/metadata endpoints hoặc làm rò Authorization. Khi migrate:

- Cố định scheme/host/port theo known upstream configuration.
- Validate path/query inputs như dữ liệu, không phải full URL.
- Nếu follow redirects, kiểm tra **từng hop** và credential forwarding policy.
- Không gửi bearer token hoặc cookies sang origin ngoài allowlist.
- Test DNS rebinding, IPv4/IPv6/internal IP và redirects trong security suite phù hợp.

### 5.5. Base URL và slash normalization

Khi baseUrl kết thúc bằng slash và path bắt đầu bằng slash, hãy test final request URI thay vì tin vào string concatenation. Không để path prefix **/api/v1** bị mất hoặc xuất hiện hai lần. Với application được deploy qua reverse proxy prefix, test URI của **outbound client** độc lập ingress mapping.

### 5.6. Không trộn query encoding và JSON encoding

URI encoding biến ký tự đặc biệt thành cách biểu diễn an toàn trong request target. JSON message converter quyết định escape và charset của request body. Một lỗi URI có thể tạo request tới **resource khác** trong khi JSON vẫn parse đúng. Parity tests phải assert **URI và body riêng**.

## 6. Headers, Content-Type, Accept và xác thực

### 6.1. Phân biệt các HTTP headers

- **Content-Type:** media type của body được gửi; một GET không body thường không cần Content-Type.
- **Accept:** media type mà client muốn nhận; thường application/json.
- **Authorization:** credential của outbound dependency; không mặc định forward token của inbound caller.
- **Idempotency-Key:** nếu provider yêu cầu cho side-effecting POST; ổn định qua retry.
- **If-Match / If-None-Match:** optimistic concurrency/cache validators.
- **Traceparent / correlation headers:** truyền context có giới hạn, tránh PII/high cardinality.

### 6.2. GET headers trước và sau

RestTemplate:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(accessToken);

HttpEntity<Void> entity = new HttpEntity<>(headers);
ResponseEntity<InventoryDto> response =
        template.exchange(
                inventoryUri,
                HttpMethod.GET,
                entity,
                InventoryDto.class);
~~~

RestClient:

~~~java
InventoryDto dto = client.get()
        .uri(inventoryUri)
        .accept(MediaType.APPLICATION_JSON)
        .headers(headers ->
                headers.setBearerAuth(accessToken))
        .retrieve()
        .body(InventoryDto.class);
~~~

Trong các đoạn ví dụ, **template**, **client**, **inventoryUri**, **accessToken** được cung cấp bởi fixture/application. Không hardcode accessToken thật và không log Authorization. Nếu token thay đổi/refresh theo thời gian, không đóng băng token vào singleton builder lúc startup; dùng **request-scoped token provider/interceptor** đúng origin.

### 6.3. Default headers và per-request override

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultHeader(
                HttpHeaders.ACCEPT,
                MediaType.APPLICATION_JSON_VALUE)
        .build();
~~~

Test trường hợp request có Accept khác default: API builder có logic cho default headers và per-request headers, nhưng không dựa trên assumption về thứ tự nhiều giá trị của cùng header khi có custom interceptors. Kiểm tra **RecordedRequest** trên socket và contract provider.

### 6.4. Không gộp Authorization với HTTP client config toàn cục

Một ứng dụng gọi cả Inventory và Payment. Nếu sử dụng một RestClient singleton có Authorization mặc định cho Inventory rồi vô tình gửi request tới Payment, có thể leak credentials. Nên tạo **client riêng theo upstream** hoặc scoped interceptor có kiểm tra scheme/host/port:

~~~java
RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestInterceptor((request, body, execution) -> {
            // Token provider và origin policy do ứng dụng quản lý.
            String token = inventoryTokenProvider.currentToken();
            request.getHeaders().setBearerAuth(token);
            return execution.execute(request, body);
        })
        .build();
~~~

Đây là fragment với **inventoryTokenProvider** do application định nghĩa. Production cần xác nhận request URI thuộc upstream allowlist trước khi gắn token và có redirect policy phù hợp; interceptor không phải hàng rào SSRF hoàn chỉnh. Không tự refresh token và retry mọi 401 vô hạn.

### 6.5. Migrate Basic Auth và API key

Nếu legacy dùng BasicAuthenticationInterceptor hoặc headers.setBasicAuth, RestClient có thể dùng request interceptor hoặc headers method tương ứng. Cần giữ TLS, credential rotation và redaction policy. Nếu provider dùng API key ở header, xác minh **tên và giá trị của header** và không chuyển key sang query parameter chỉ để code ngắn hơn.

### 6.6. Không ghi secrets khi debug migration

Để xác nhận parity, chỉ log:

~~~text
method = GET
pathTemplate = /v1/inventory/{sku}
status = 200
contentType = application/json
authorizationPresent = true
authScheme = Bearer
requestBodyBytes = 0
responseBodyBytes = 46
~~~

Không log bearer token, signed URL, cookies, full customer payload hoặc password. Trong test dùng synthetic credentials và assertions rằng secret không xuất hiện trong exception/log.

## 7. POST, PUT, PATCH, DELETE và generic response types

### 7.1. POST JSON có ResponseEntity

RestTemplate:

~~~java
CreateOrderRequest payload =
        new CreateOrderRequest("SKU-7", 2);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", operationId);

HttpEntity<CreateOrderRequest> entity =
        new HttpEntity<>(payload, headers);

ResponseEntity<CreateOrderResponse> response =
        template.postForEntity(
                "https://orders.example.test/v1/orders",
                entity,
                CreateOrderResponse.class);
~~~

RestClient:

~~~java
ResponseEntity<CreateOrderResponse> response =
        ordersClient.post()
                .uri("/v1/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", operationId)
                .body(payload)
                .retrieve()
                .toEntity(CreateOrderResponse.class);
~~~

Các types **CreateOrderRequest**, **CreateOrderResponse**, **operationId** là domain fixtures ví dụ. Migration giữ nguyên JSON fields, HTTP method, Content-Type, Accept, stable idempotency key, success status 201, Location và response DTO. Không tạo idempotency key mới bên trong retry interceptor nếu một logical order được retry.

### 7.2. Xử lý 201 Created và Location

~~~java
ResponseEntity<CreateOrderResponse> response =
        ordersClient.post()
                .uri("/v1/orders")
                .body(payload)
                .retrieve()
                .toEntity(CreateOrderResponse.class);

if (response.getStatusCode().value() != 201) {
    throw new IllegalStateException(
            "Expected HTTP 201 from createOrder");
}
java.net.URI location =
        response.getHeaders().getLocation();
if (location == null) {
    throw new IllegalStateException(
            "Created order response has no Location");
}
~~~

Nếu provider contract không bắt buộc Location, không thêm assertion tùy tiện. Nếu dùng Location để gọi tiếp, phải xác minh **scheme/host/port/tenant path**; header Location do upstream gửi không mặc nhiên đáng tin để gửi tiếp credentials.

### 7.3. POST chỉ quan tâm status/headers

~~~java
ResponseEntity<Void> accepted = ordersClient.post()
        .uri("/v1/jobs")
        .body(command)
        .retrieve()
        .toBodilessEntity();

if (accepted.getStatusCode().value() != 202) {
    throw new IllegalStateException(
            "Expected async job acceptance");
}
~~~

**202 Accepted** thường báo công việc được nhận nhưng chưa hoàn tất; không biến thành **business success cuối cùng** nếu API yêu cầu job status polling. Với RestTemplate.postForLocation, cần parity của allowed status và Location header thay vì chỉ thay bằng toBodilessEntity rồi bỏ kiểm tra.

### 7.4. PUT có full replacement contract

~~~java
ResponseEntity<Void> response = ordersClient.put()
        .uri("/v1/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .header(HttpHeaders.IF_MATCH, expectedEtag)
        .body(replacement)
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new IllegalStateException(
            "Unexpected PUT result status");
}
~~~

Hợp đồng PUT trong ví dụ chỉ cho 204; provider khác có thể trả 200 JSON hoặc 201 khi tạo mới. Đừng blanket accept mọi 2xx khi business cần bảo đảm một status. Header **If-Match** dùng optimistic concurrency; HTTP 412 không phải lỗi tạm thời nên retry cùng body/ETag vô hạn sẽ sai.

### 7.5. PATCH và request factory

~~~java
OrderPatch patch = new OrderPatch("READY");

OrderDto updated = ordersClient.patch()
        .uri("/v1/orders/{id}", orderId)
        .contentType(MediaType.APPLICATION_JSON)
        .body(patch)
        .retrieve()
        .body(OrderDto.class);
~~~

**OrderPatch**, **OrderDto** là DTO giả định. PATCH support không đồng nhất trên mọi underlying ClientHttpRequestFactory: một số request factories dựa trên JDK APIs cũ có hạn chế với method PATCH. Nếu legacy dùng Apache HttpComponents để PATCH, **đừng chuyển request factory sang SimpleClientHttpRequestFactory** và cho rằng behavior giống hệt. Test recorded HTTP method thực và media type contract (application/json, application/merge-patch+json hoặc application/json-patch+json tùy provider).

### 7.6. DELETE 204 không cần JSON decoder

~~~java
ResponseEntity<Void> response = ordersClient.delete()
        .uri("/v1/orders/{id}", orderId)
        .retrieve()
        .toBodilessEntity();

if (response.getStatusCode().value() != 204) {
    throw new IllegalStateException(
            "Unexpected delete status");
}
~~~

DELETE **204 No Content** là thành công nếu provider contract cho phép. Không gắn converter JSON bắt buộc vào một no-content response. Với **404** khi xóa resource đã không tồn tại, chọn policy theo nghiệp vụ: trả NOT_FOUND hay xem như idempotent delete success; không suy từ response body rỗng.

### 7.7. GET generic List bằng ParameterizedTypeReference

RestTemplate trước:

~~~java
ResponseEntity<List<OrderDto>> result =
        template.exchange(
                "https://orders.example.test/v1/orders",
                HttpMethod.GET,
                HttpEntity.EMPTY,
                new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

RestClient sau:

~~~java
ResponseEntity<List<OrderDto>> result =
        ordersClient.get()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .toEntity(
                        new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

Nếu dùng chỉ body:

~~~java
List<OrderDto> orders = ordersClient.get()
        .uri("/v1/orders")
        .retrieve()
        .body(new ParameterizedTypeReference<List<OrderDto>>() {});
~~~

Không thay thành List.class rồi cast sang List<OrderDto>, vì có thể mất generic type cho JSON converter, khiến elements thành Map thay vì OrderDto. Test ít nhất một payload có nhiều elements và nested types.

### 7.8. Paginated API: không nhầm [] với 200 empty

Một endpoint trả:

~~~json
{
  "items": [],
  "nextCursor": null,
  "total": 0
}
~~~

Đây là **danh sách rỗng hợp lệ** theo page contract. Nhưng HTTP 200 với body zero bytes hoặc literal JSON null thường không phải thành công của endpoint này. RestClient.body(PageDto.class) có thể trả null khi không có body; application adapter phải kiểm tra **required fields và semantic validation** sau decode, không tự coi null là empty Page.

### 7.9. HEAD/OPTIONS và response metadata

~~~java
ResponseEntity<Void> headResult =
        ordersClient.head()
                .uri("/v1/orders/{id}", orderId)
                .retrieve()
                .toBodilessEntity();

String etag = headResult.getHeaders().getETag();
~~~

HEAD semantics không có message content dù Content-Length header có thể cho biết representation size của GET tương ứng. Không cố parse JSON. Với OPTIONS, dùng method(HttpMethod.OPTIONS) hoặc API được phiên bản RestClient hỗ trợ, rồi kiểm tra Allow/headers khi contract cần.

### 7.10. Migrate execute callback không bằng cách bỏ response metadata

RestTemplate.execute nhận RequestCallback và ResponseExtractor, thường dùng để stream file, custom decode, checksum, hoặc đọc headers. Nếu thay bằng RestClient.body(byte[].class) cho một file nhiều GB, có nguy cơ OOM. Dùng **exchange** với streaming/body ownership phù hợp hoặc một download-specific HTTP client; test max bytes, content encoding, checksum, cancellation và resource release.

## 8. Lỗi 4xx/5xx, status handlers và lỗi body: phần nhạy cảm nhất

### 8.1. Default behavior của retrieve

Với RestTemplate thông thường, default ResponseErrorHandler ném exception cho 4xx/5xx khi exchange xử lý response. Với RestClient **retrieve()**, default status handling cũng thường ném **RestClientResponseException** hoặc subtype cho 4xx/5xx. Nhưng:

- **Custom ResponseErrorHandler** của RestTemplate có thể định nghĩa semantics khác default.
- **RestClient.onStatus(...)** trên request và **defaultStatusHandler(...)** trên builder có precedence/cấu hình cần kiểm tra.
- **RestClient.exchange(...)** không đi qua status handling của retrieve theo cùng cách.
- 200 JSON malformed là decoder/contract failure, không phải HTTP 500.
- 404 có problem body hoặc body rỗng vẫn là 404; decoder của success DTO không được chạy trước status check.

### 8.2. Ghi rõ taxonomy trước khi viết handler

| Actual response/outcome | Application failure | Retry disposition |
| --- | --- | --- |
| 200 JSON hợp lệ | SUCCESS | Không. |
| 200 zero bytes, contract đòi JSON | RESPONSE_INVALID | Không mặc định. |
| 200 JSON null/sai schema | RESPONSE_INVALID | Không mặc định. |
| 404 | INVENTORY_NOT_FOUND | Không, trừ business policy đặc biệt. |
| 401 | AUTHENTICATION_ERROR | Refresh token tối đa theo contract. |
| 403 | AUTHORIZATION_ERROR | Không retry cùng credential mù quáng. |
| 409/412 | CONFLICT/PRECONDITION_FAILED | Re-read/reconcile, không blind retry. |
| 422 | PROVIDER_VALIDATION_REJECTED | Không retry cùng input nguyên trạng. |
| 429 + Retry-After | RATE_LIMITED | Chỉ replay-safe, budget-aware. |
| 500/502/503/504 | UPSTREAM_HTTP_FAILURE | Retry có giới hạn theo idempotency/deadline. |
| Không có HTTP status, connect fail | TRANSPORT_FAILURE | Có thể retry nếu replay-safe. |
| Không có HTTP status, timeout sau POST send | OPERATION_OUTCOME_UNKNOWN | Reconcile/idempotency. |

**HTTP 504** là status từ proxy/gateway; nó khác local SocketTimeoutException khi chưa nhận HTTP response. Giữ actual HTTP status là một phần của parity. Nếu provider trả HTTP 503 nhưng error JSON bị hỏng, primary failure vẫn là HTTP_ERROR(503), decode failure chỉ là diagnostic phụ.

### 8.3. Request-level onStatus

~~~java
public final class InventoryNotFound extends RuntimeException {
    public InventoryNotFound(String message) {
        super(message);
    }
}

InventoryDto dto = client.get()
        .uri("/v1/inventory/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new InventoryNotFound(
                            "Inventory record not found");
                })
        .body(InventoryDto.class);
~~~

Nếu onStatus xử lý 404 bằng cách **không ném lỗi**, execution tiếp tục đường xử lý body cho response đó, có thể không phù hợp với GET Inventory. Dùng explicit typed exception/outcome khi contract yêu cầu. Một handler chỉ áp cho một request hữu ích khi 404 semantics khác nhau giữa các endpoints: GET inventory 404 là NOT_FOUND, còn GET optional lookup có thể là absence theo business rule.

### 8.4. Default status handler trên RestClient.Builder

~~~java
import org.springframework.http.HttpStatusCode;
import org.springframework.web.client.RestClient;

RestClient inventoryClient = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new InventoryNotFound(
                            "Inventory item missing");
                })
        .defaultStatusHandler(
                HttpStatusCode::isError,
                (request, response) -> {
                    int status =
                            response.getStatusCode().value();
                    throw new UpstreamHttpFailure(status);
                })
        .build();
~~~

Trong ví dụ, **UpstreamHttpFailure** là exception ứng dụng cần định nghĩa (xem phần 8.5). Default status handlers nên có ordering và phạm vi rõ; không sử dụng một global handler 404->success nếu endpoints khác có 404 semantics khác nhau. **Request-specific onStatus** có thể override handling của một request; test thứ tự resolution trên phiên bản Spring của dự án.

### 8.5. Định nghĩa exception có status và metadata an toàn

~~~java
public final class UpstreamHttpFailure
        extends RuntimeException {
    private final int status;

    public UpstreamHttpFailure(int status) {
        super("Upstream HTTP failure: status=" + status);
        this.status = status;
    }

    public int status() {
        return status;
    }
}
~~~

Nội dung exception message không chứa raw body, bearer token, query secrets hoặc customer data. Khi cần Retry-After, trace/correlation headers và provider application error code, lưu chúng ở một structured diagnostic type được sanitize; **không bỏ status** nếu body không parse được.

### 8.6. RestClient.exchange để kiểm tra response thủ công

~~~java
import java.io.InputStream;
import org.springframework.http.MediaType;

InventoryDto dto = client.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchange((request, response) -> {
            int status = response.getStatusCode().value();
            if (status != 200) {
                throw new UpstreamHttpFailure(status);
            }
            MediaType type =
                    response.getHeaders().getContentType();
            if (type == null
                    || !MediaType.APPLICATION_JSON
                            .isCompatibleWith(type)) {
                throw new IllegalStateException(
                        "Unexpected inventory media type");
            }
            try (InputStream body = response.getBody()) {
                byte[] bytes = body.readNBytes(32 * 1024 + 1);
                if (bytes.length == 0 || bytes.length > 32 * 1024) {
                    throw new IllegalStateException(
                            "Invalid inventory body size");
                }
                InventoryDto result =
                        objectMapper.readValue(bytes, InventoryDto.class);
                if (result == null) {
                    throw new IllegalStateException("JSON null");
                }
                result.validate();
                return result;
            }
        });
~~~

**objectMapper** là instance Jackson được cấu hình phù hợp với Spring converters trong application. Đoạn code thuộc một method có declared/handled IOException hoặc exception handling thích hợp; callback exchange của RestClient cho phép IO exceptions theo API. **readNBytes** không bảo đảm một overall body-read deadline với stream chậm dù có byte limit. Production cần deadline/cancellation và bounded error body; code minh họa giữ trọng tâm status trước decoder.

**Điểm khác cực kỳ quan trọng:** Khi dùng **exchange()**, các status handlers cấu hình cho retrieve/default handler **không tự áp dụng theo cùng đường xử lý**, vì callback quản lý response. Nếu chỉ đổi legacy RestTemplate.exchange sang RestClient.exchange mà quên **if (status != 200)**, code có thể parse body 404/503 thành DTO sai hoặc báo Jackson error mất HTTP status.

### 8.7. Nên chọn retrieve hay exchange?

| Cần làm | Chọn |
| --- | --- |
| Lấy typed body với default/custom error mapping | **retrieve().body(Foo.class)** |
| Lấy status/headers/body thành ResponseEntity | **retrieve().toEntity(Foo.class)** |
| Endpoint thành công không có body | **retrieve().toBodilessEntity()** |
| Request-specific HTTP error mapping | **retrieve().onStatus(...)** |
| Manual status/stream/decode theo response contract | **exchange((request,response) -> ...)** |
| Stream file lớn có bounded decode/checksum | **exchange** với resource ownership rõ hoặc specialized client |

### 8.8. Custom ResponseErrorHandler từ legacy

Nếu RestTemplate cũ có custom ResponseErrorHandler, đánh giá xem Spring version được dùng hỗ trợ đưa handler này vào RestClient.Builder qua overload **defaultStatusHandler(ResponseErrorHandler)** hay cần viết mapping với Predicate và callback. Đây có thể là **đường chuyển tiếp**, nhưng **chưa chắc giữ nguyên mọi exception class/cause/status/body behavior**. Đặc biệt, handler cũ có thể đọc error body một lần; nếu wrapper/interceptor cũng đọc InputStream, cần buffering factory/strategy hoặc bounded consumption.

### 8.9. Không map mọi 404 thành Optional.empty

Một GET Order 404 có thể là business absence; một POST 404 có thể là sai route/provider contract; một 404 từ proxy có thể là cấu hình sai URL. Contract phải gắn **per operation**, không dùng one-size-fits-all status handler. Nếu consumer API muốn Optional:

~~~java
try {
    return Optional.of(gateway.get(sku));
} catch (InventoryNotFound ex) {
    return Optional.empty();
}
~~~

Đây là mapping ở application boundary, không phải yêu cầu để RestClient tự trả null trên HTTP 404. Các lỗi 401/429/503 tuyệt đối không được catch chung và trả Optional.empty.

## 9. ClientHttpRequestFactory, connection pool và timeouts

### 9.1. HTTP client abstraction không quyết định toàn bộ transport

RestTemplate và RestClient thường gọi qua một **ClientHttpRequestFactory** của Spring. Factory có thể dựa trên JDK HttpURLConnection, JDK HttpClient, Apache HttpComponents 5 hoặc implementation khác. Vì vậy, sau migration một request giống nhau về HTTP method/JSON có thể khác ở:

- DNS resolution và proxy selection.
- TLS handshake, trust store, hostname verification và mTLS.
- Keep-alive, connection pooling và idle eviction.
- HTTP/1.1 so với HTTP/2 negotiation.
- Connection lease/acquire timeout.
- Connect timeout, response/read idle timeout và request body upload semantics.
- Redirect, cookies, compression và transparent retry.
- Resource cleanup khi body không được consume hoặc cancellation xảy ra.

Không so một RestTemplate cấu hình Apache pooling với một RestClient dùng SimpleClientHttpRequestFactory mặc định rồi kết luận RestClient làm p99 tăng. Đó có thể là thay đổi **HTTP transport**, không phải fluent API.

### 9.2. Chuyển transport có chủ đích

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(1000); // milliseconds
factory.setReadTimeout(2500);    // milliseconds

RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestFactory(factory)
        .build();
~~~

**Chỉ là ví dụ API**, không phải khuyến nghị dùng SimpleClientHttpRequestFactory cho high-concurrency production. Với pooled Apache HttpClient 5, dùng HttpComponentsClientHttpRequestFactory đã cấu hình/được quản lý lifecycle; không tạo một pool mới cho mỗi request.

### 9.3. Ba giới hạn thường bị nhầm lẫn

| Giới hạn | Bảo vệ gì? | Bỏ sót điều gì? |
| --- | --- | --- |
| **Pool acquire timeout** | Chờ được cấp pooled connection/stream slot. | Không giới hạn provider response time. |
| **Connect timeout** | Thiết lập TCP connection mới. | Không giới hạn body read hoặc queue wait. |
| **Read/response timeout** | Chờ response/network read theo factory. | Không nhất thiết giới hạn toàn bộ operation từ ingress. |

Một overall deadline từ lúc nhận công việc cần bao **executor queue, pool acquire, connect, headers, body, decode và retries**. Factory-level read timeout thường không bảo đảm absolute total request deadline. Nếu response gửi 1 byte mỗi 400ms, read idle timeout 500ms có thể không bị kích hoạt trong khi tổng thời gian vượt SLA nhiều lần.

### 9.4. Apache HttpClient 5: giữ nguyên cả pool và policy

Trong ứng dụng có pooled Apache client:

~~~text
Apache PoolingHttpClientConnectionManager
  -> max total connections
  -> max per route
  -> connection lease / response timeout
  -> TLS / proxy / keep-alive / eviction
  -> CloseableHttpClient
  -> HttpComponentsClientHttpRequestFactory
  -> RestClient.Builder.requestFactory(...)
~~~

Trong migration, ưu tiên **tái sử dụng cấu hình được quản lý** thay vì tạo một Apache client khác với defaults. Nếu các clients chia sẻ pool, phải biết ai sở hữu lifecycle và không đóng pool trong một request. Khi đổi route/base URL, kiểm tra max-per-route vẫn phù hợp; khi đổi HTTP version, test negotiated protocol và số active streams.

### 9.5. Cần biết request factory mặc định thực tế

RestClient có thể lựa chọn factory theo classpath/framework version khi không cấu hình tường minh. Spring Boot cũng có thể áp customizers/configuration cho builders được inject; gọi **RestClient.create()** tự do trong service có thể bỏ qua customizations của application.

Để migration production có thể tái hiện, **ghi rõ factory class, client library version, pool config, proxy/TLS options và redirect behavior**. Khi cần bảo toàn semantics, chỉ định requestFactory tường minh và viết integration tests qua HTTP socket.

### 9.6. PATCH cần test ở wire

Một request factory nhất định có thể không hỗ trợ PATCH. Legacy RestTemplate dùng HttpComponents để PATCH nhưng RestClient mới chọn Simple factory có thể ném exception trước khi gửi request. Parity test phải gửi PATCH đến test server và assert **RecordedRequest.method == PATCH**, không chỉ mock service method ở Java layer.

### 9.7. Phân biệt status 504 và client timeout

~~~text
Server/proxy trả HTTP 504:
  status = 504, response đã được nhận.

Client hết read timeout trước headers:
  status = null, exception transport.

Client nhận HTTP 200 headers, body read timeout:
  actual status = 200, bodyCompleted = false.
~~~

Nếu custom wrapper biến tất cả thành generic Timeout exception, migration sẽ làm mất thông tin vận hành. Giữ structured outcome: stage, actualHttpStatus, cause, elapsed, retry disposition và business certainty.

### 9.8. Body consumption và connection reuse

Với RestClient.retrieve().body(Foo.class), Spring thường đảm nhiệm response body lifecycle theo client API. Nhưng khi dùng **exchange** để tự đọc InputStream, phải hiểu callback/resource ownership. Nếu code ném exception sau headers mà không đọc/đóng body đúng cách, connection có thể bị giữ hoặc không được reuse. Test một chuỗi 50 errors rồi 10 successful requests để phát hiện pool starvation/leak.

### 9.9. TLS và proxy không được nới lỏng chỉ để migrate nhanh

Đừng dùng TrustAllCertificates hoặc tắt hostname verification trong RestClient mới để “chữa” handshake error. Nếu legacy đã có custom SSLContext/trust store, tái hiện **đúng trust boundary** và test certificate rotation/expiry/mTLS. Với proxy, kiểm tra cả CONNECT tunneling, Proxy-Authorization và việc headers/cookies có bị log/forward sai không.

### 9.10. Performance parity là một phép đo độc lập

Sau functional parity, mới đánh giá:

- Successful requests per second.
- End-to-end p50/p95/p99.
- Active/pending connections và pool acquire latency.
- CPU, heap, GC và thread pool occupancy.
- TLS connection churn và DNS failures.
- Rate-limited/5xx/timeout ratio.

Nếu một variant không cùng authentication, body limits, JSON validation hoặc retries thì kết quả throughput không thể gán cho RestClient.

## 10. HttpMessageConverters và Jackson: JSON parity

### 10.1. DTO giống nhau không chứng minh wire JSON giống nhau

Một ứng dụng có custom Jackson ObjectMapper với:

- Java time modules cho Instant, OffsetDateTime.
- Date/time format và timezone.
- Enum case/unknown enum handling.
- Snake_case/camelCase naming strategy.
- Null serialization/deserialization rules.
- Unknown fields, missing constructor parameters.
- Number coercion, BigDecimal và long/BigInteger handling.
- Custom serializers/deserializers.
- Generic wrappers, polymorphic types và max JSON nesting.

Nếu RestTemplate dùng Boot-configured ObjectMapper nhưng RestClient mới vô tình tạo converter default khác, JSON body có thể thay đổi dù DTO class không đổi.

### 10.2. Một cấu hình mapper dùng lại được

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestClient;

ObjectMapper mapper = configuredApplicationObjectMapper;
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .messageConverters(converters -> {
            converters.removeIf(c ->
                    c instanceof MappingJackson2HttpMessageConverter);
            converters.add(
                    new MappingJackson2HttpMessageConverter(mapper));
        })
        .build();
~~~

**configuredApplicationObjectMapper** là dependency được inject/cấu hình hoàn chỉnh trước khi client dùng; tránh mutate shared mapper khi đang xử lý concurrent requests. Đây là ví dụ minh họa một converter: dự án có thể cần giữ **thứ tự converters**, vendor JSON media types, XML/form/byte[]/String converters và cấu hình Jackson theo Spring version. Nếu dùng Spring Boot, ưu tiên builder/configurations do Boot cung cấp và xác nhận bằng tests, không làm mất auto-configuration chỉ để viết một RestClient.builder() thủ công.

### 10.3. Copy converters không có nghĩa cùng lifecycle

Một số converters có state hoặc shared resources; việc lấy List từ legacy RestTemplate rồi gắn vào RestClient có thể reuse chính converter instances. Chỉ làm vậy khi converters được cấu hình trước rồi **được coi như immutable** trong runtime. Không sửa cùng List/ObjectMapper khi cả RestTemplate và RestClient đang xử lý traffic, và không reset converters global trong feature-flag path.

### 10.4. Test JSON date/time và enum

Ví dụ payload contract:

~~~json
{
  "id": "ord-11",
  "createdAt": "2026-10-15T09:30:00Z",
  "status": "READY",
  "totalCents": 129900
}
~~~

Test:

- Serialize request DTO từ cả hai adapters và so **JSON semantic content**, không chỉ toString().
- Deserialize response có offset/time zone, unknown field và null/missing field.
- Với API yêu cầu field order/signature-specific canonicalization, test **raw serialized bytes** chứ không chỉ JSON structural equivalence.
- Kiểm tra unknown enum value policy và BigDecimal precision khi provider thêm fields.
- Kiểm tra **Content-Type: application/json** hoặc vendor media type đúng contract.

### 10.5. Body rỗng không tự nghĩa là resource absent

~~~text
GET Order -> 200 + zero bytes: likely invalid response.
GET Orders -> 200 + []: valid empty collection.
DELETE Order -> 204 + zero bytes: valid if contract says so.
GET Order -> 404 + problem body: HTTP error, not decode success DTO.
~~~

RestClient.body(Foo.class) có thể trả null khi body không có content; không biến mặc định thành Optional.empty cho mọi endpoint. Thêm validation tại adapter boundary.

### 10.6. Error JSON phải được decode riêng success JSON

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{"type":"invalid-order","status":422,"detail":"Quantity invalid"}
~~~

Không parse error body thành OrderDto. Khi custom error handler có thể đọc bounded body và parse Problem Details nếu contract cho phép, nhưng ưu tiên actual status. Nếu error body malformed, giữ **HTTP_ERROR(422)** cùng diagnostic **errorBodyDecodeFailed=true**, không thay status bằng Jackson exception.

### 10.7. Giới hạn memory và dữ liệu không tin cậy

Đừng migrate một large download từ RestTemplate.execute streaming sang RestClient.body(byte[].class) không giới hạn. Kiểm tra max response bytes, decompression, JSON nesting và charset; trường hợp body rất lớn nên streaming với bounded reader. Migration giữ security/capacity guardrails, không đánh đổi chúng lấy “ít dòng code hơn”.

### 10.8. Header Content-Length không đủ để dự đoán body size

Response có thể chunked, compressed hoặc body length không khớp; kiểm tra bytes thực sau decoding/decompression theo policy. Không preallocate byte[] vô hạn từ Content-Length do upstream không tin cậy gửi.

### 10.9. HTTP message converters khác API fluent

RestClient sử dụng Spring HttpMessageConverter để chuyển request/response bodies cho nhiều API; không đồng nghĩa nó dùng Reactive HttpMessageReader như WebClient. Vì thế migration synchronous nên kiểm chứng **List<HttpMessageConverter<?>>**, không tìm cách tái sử dụng WebFlux ExchangeStrategies mà bỏ qua request factory hiện có.

## 11. Interceptors, client initializers và observability

### 11.1. Inventory interceptors trước migration

Một RestTemplate có thể có:

~~~java
template.setInterceptors(List.of(
        correlationIdInterceptor,
        scopedAuthInterceptor,
        metricsInterceptor));
~~~

Khi chuyển sang RestClient:

~~~java
RestClient client = RestClient.builder()
        .baseUrl("https://inventory.example.test")
        .requestInterceptors(list -> {
            list.add(correlationIdInterceptor);
            list.add(scopedAuthInterceptor);
            list.add(metricsInterceptor);
        })
        .build();
~~~

Đây là ví dụ với các **ClientHttpRequestInterceptor** do ứng dụng cung cấp. Thứ tự interceptors có thể ảnh hưởng headers, tracing, body logging, retries hoặc cách measure duration. Không áp thứ tự khác một cách vô tình; dùng socket tests để assert Authorization, traceparent và số HTTP attempts. Trên một số Spring versions có cả builder.requestInterceptor(...) để thêm từng interceptor.

### 11.2. Viết một interceptor an toàn

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;
import java.io.IOException;

ClientHttpRequestInterceptor outboundTrace = (
        request, body, execution) -> {
    String correlationId =
            correlationIds.currentOrCreate();
    request.getHeaders().set(
            "X-Correlation-Id", correlationId);

    long started = System.nanoTime();
    try {
        ClientHttpResponse response =
                execution.execute(request, body);
        long durationNanos = System.nanoTime() - started;
        metrics.recordHttpStatus(
                response.getStatusCode().value(),
                durationNanos);
        return response;
    } catch (IOException ex) {
        metrics.recordTransportFailure(
                System.nanoTime() - started);
        throw ex;
    }
};
~~~

**correlationIds** và **metrics** là application services giả định. Đừng đưa **raw URI, bearer token, access keys, full request body** vào metric labels hoặc logs. Nếu execution.execute ném unchecked exception, code này chưa ghi metric cho trường hợp đó; trong production dùng finally/Observation API để bao cả success/errors theo đúng taxonomy.

### 11.3. Interceptors và retry attempt count

Nếu legacy HTTP client có retry interceptor bọc execution.execute, còn RestClient mới thêm RetryTemplate bên ngoài adapter, **thứ tự metrics/attempt spans có thể thay đổi**:

~~~text
Original:
  metric interceptor -> retry interceptor -> HTTP attempts

Migrated:
  RetryTemplate -> metric interceptor -> HTTP attempts
~~~

Ở cấu hình đầu, metric có thể đo **một logical call chứa nhiều retries**; ở cấu hình hai, metric có thể đo **từng HTTP attempt**. Cần hai chỉ số riêng: logical operation duration và network attempt duration/attempt count. Tránh báo “throughput tăng” khi chỉ HTTP attempts tăng do retries.

### 11.4. Giữ propagation của trace/correlation context

Trong ứng dụng đồng bộ, MDC/ThreadLocal/Observation context thường gắn với thread xử lý. Khi gọi RestClient trên cùng thread, nhiều trường hợp context vẫn được lấy như trước. Nhưng nếu thay executor, dùng virtual threads hoặc CompletableFuture ở nơi khác cùng lúc migration, **context propagation có thể thay đổi**. Đó là một thay đổi kiến trúc khác, cần tests riêng.

Nếu dùng W3C Trace Context, đảm bảo traceparent/tracestate được tạo hoặc propagate bởi instrumentation đã cấu hình. Không tự copy toàn bộ inbound headers sang outbound partner; chỉ forward các headers được cho phép.

### 11.5. Micrometer Observation và Spring Boot customizers

Spring có integration với **ObservationRegistry** và các quan sát HTTP clients; cấu hình có thể được áp qua RestTemplateBuilder, RestClient.Builder hoặc Boot auto-configuration. Đừng tự tạo RestClient thủ công với RestClient.create() nếu điều đó bỏ mất observation configuration trong hệ thống đang vận hành. Khi migration:

1. Xác định trước đây metrics/traces của RestTemplate được tạo ở đâu.
2. Kiểm tra RestClient builder có ObservationRegistry và interceptors cùng hiệu lực.
3. Kiểm tra tên operation/template URL để tránh high-cardinality labels.
4. Test phân biệt HTTP 503, local timeout và JSON decoder failure.
5. Đảm bảo trace IDs được correlation qua gateway và provider.

### 11.6. Không log toàn bộ response để “so parity”

Nếu cần so response JSON trong sandbox, dùng synthetic payload. Trong production, test có thể so **hash của dữ liệu không nhạy cảm** hoặc field-level redacted outcomes; không dual-log đầy đủ auth tokens hoặc customer payload. Tránh read response InputStream ở interceptor nếu không có buffering/ownership đúng: interceptor đọc hết response body có thể làm decoder ở tầng sau nhận zero bytes.

### 11.7. ClientHttpRequestInitializer khác interceptor

RestTemplate có request initializers; RestClient.Builder cũng có cơ chế request initialization theo phiên bản. Initializer thường đặt request state trước execution, còn interceptor bao một phần request execution và có thể xem response. Khi migrate, giữ đúng trách nhiệm từng extension point; không đưa logic cần nhìn response vào initializer chỉ vì API gọi khác.

### 11.8. Quan sát exception root cause sau migration

RestTemplate hay RestClient có thể wrap IOException/TLS/connect failure dưới các exception Spring khác nhau tùy code path. Application adapter nên map theo **root cause và stage**, không chỉ assert exception message. Một HTTP 504 đã nhận là **HTTP_ERROR(504)**; một read timeout trước status có **status=null**. Parity tại application boundary quan trọng hơn matching exact library subclass.

## 12. Retry, timeout, cancellation và idempotency khi vẫn đồng bộ

### 12.1. Fluent API không thay đổi HTTP delivery guarantees

Nếu một POST được gửi tới provider rồi client mất response, provider có thể đã commit. RestTemplate và RestClient đều không thể suy “POST thất bại chắc chắn” chỉ từ SocketTimeoutException. Một GET read-only có thể replay an toàn hơn, nhưng GET có thể vẫn tiêu rate quota và làm tăng load nếu retry storm.

Do đó migration cần giữ:

- **Retry eligibility** theo method/operation.
- **Idempotency key** cho side-effecting POST nếu provider hỗ trợ.
- **Backoff/jitter** theo Retry-After và quota.
- **Max attempts** và overall deadline.
- **Cancellation propagation** khi caller bỏ request.
- **Reconciliation** cho business outcome UNKNOWN sau send.

### 12.2. Một policy minh họa

| Tình huống | Cách xử lý cơ bản |
| --- | --- |
| GET connect failed trước headers | Có thể retry hữu hạn với backoff. |
| GET 503 và còn budget | Có thể retry theo contract. |
| GET 429 + Retry-After 10s, deadline còn 2s | Không chờ trong current synchronous SLA. |
| POST timeout sau khi gửi body | UNKNOWN, query trạng thái; không tạo POST mới mù quáng. |
| POST với idempotency key provider hỗ trợ | Replay cùng key theo provider policy, bounded retries. |
| 401 do access token hết hạn | Refresh hữu hạn, không loop vô tận; bảo vệ credential. |
| 403 insufficient scope | Không retry cùng credential. |
| 409/412 state/precondition conflict | Reconcile/update version, không auto replay cùng dữ liệu. |
| 422 invalid domain input | Không retry nguyên payload. |
| JSON 200 malformed | Contract failure, không retry mặc định. |
| Caller canceled | Stop scheduling attempts mới. |

### 12.3. Không tự giả định RestClient có retry policy nghiệp vụ

RestClient không tự thêm một policy ứng dụng như RetryTemplate/Resilience4j chỉ vì fluent API. Nhưng **underlying HTTP transport** vẫn có thể có behavior retry/reconnect nhất định theo implementation/version. Kiểm tra configuration đó nếu test yêu cầu exact HTTP attempt count.

### 12.4. Deadline của một logical operation

~~~text
incoming request arrives
  -> wait for bulkhead
  -> attempt 1 (connect/headers/body)
  -> possibly safe retry/backoff
  -> attempt 2
  -> decode/validate
  -> return result
~~~

Một overall deadline phải tính từ **incoming logical operation start**, không cấp lại đầy đủ timeout ở mỗi RestClient call. Đặt connect timeout 1s, read timeout 3s không nhất thiết giới hạn tổng operation thành 4s vì còn queue/pool/retries/body semantics.

### 12.5. Sync cancellation không chắc chắn

Nếu Spring MVC handler đang block trong RestClient, một gateway trả timeout cho caller **không tự bảo đảm thread bị interrupt**. Một task CompletableFuture bao blocking RestClient cũng không tự chứng minh socket đã close khi Future.cancel. Với side-effecting requests cần idempotency/reconciliation; với GET cần bounded operation deadline, pool cleanup và no detached tasks.

### 12.6. RestClient trong virtual threads vẫn là sync client

Một ứng dụng có thể dùng RestClient trên Java virtual threads để tiết kiệm carrier platform thread occupancy khi chờ I/O tương thích. Tuy nhiên đó là **một lựa chọn execution model riêng**, không phải thuộc tính của RestClient tự có. Dù chạy trên virtual threads, cần bounded concurrent HTTP requests, connection pool limits, CPU/heap và provider quota. Không gộp đổi platform->virtual threads vào PR migration API rồi khó điều tra p99 nếu regression.

### 12.7. Retry và status handler phải hợp tác

Nếu custom status handler map HTTP 429 thành generic IllegalStateException không có status/Retry-After, RetryTemplate sẽ không biết rate limiter state. Nếu handler map 503 thành exception nhưng quên idempotency, POST có thể bị retry sai. Tốt nhất adapter phát **structured failure** (status, source, retryDisposition, headers đã sanitize) để resilience layer quyết định.

### 12.8. Test cancellation và response body cleanup

Trong HTTP test server:

1. Giữ response headers hoặc body chậm hơn operation deadline.
2. Hủy caller task nếu runtime hỗ trợ và assert không phát business success.
3. Quan sát original HTTP call có được cancel/close theo transport hay không.
4. Kiểm tra một request mới sau cancellation vẫn hoàn thành, pool không cạn.
5. Với POST đã commit, assert business outcome có thể UNKNOWN và cần reconcile.

Không khẳng định server transaction rollback chỉ vì client không còn chờ response.

## 13. RestClient.create(RestTemplate): điểm khởi đầu chuyển tiếp

### 13.1. Khi muốn giữ cấu hình đã có

Spring Framework 6.1 giới thiệu cách tạo RestClient từ RestTemplate hiện có. Ví dụ:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestTemplate;

RestTemplate existingTemplate =
        legacyInventoryRestTemplate;

RestClient migratedClient =
        RestClient.create(existingTemplate);
~~~

**legacyInventoryRestTemplate** là instance được cấu hình từ ứng dụng. API này nhằm giúp reuse configuration để migration thuận lợi hơn. Tuy nhiên, **không coi constructor này là bằng chứng tự động giữ tuyệt đối mọi behavior**: RestClient và RestTemplate có đường status handling/response APIs khác, và ứng dụng có thể còn wrapper/retry/interceptor logic nằm **ngoài** instance RestTemplate. Dùng parity tests để xác nhận.

### 13.2. Cần xác minh cụ thể những gì đã được mang sang

| Thành phần | Cần đối chiếu sau create(restTemplate) |
| --- | --- |
| **Request factory** | Cùng loại transport/pool/timeout/proxy/TLS và ownership. |
| **Message converters** | Cùng mapper, converter ordering, media types. |
| **Interceptors** | Cùng danh sách/thứ tự, request IDs, Authorization và retries. |
| **Request initializers** | Cùng headers/request properties. |
| **URI template handler/factory** | Cùng baseUrl, default variables, encoding mode. |
| **Error handler** | Có được chuyển đổi/áp dụng như mong đợi trên retrieve hay không, và exception parity. |
| **Observation/tracing** | Registry/customizers có tiếp tục áp dụng không. |
| **External decorators** | RetryTemplate/Resilience4j/transaction wrapper có nằm ngoài RestTemplate không. |

Không chỉ đọc Java fields bằng reflection rồi tuyên bố parity; điều quan trọng là **HTTP bytes/headers/status và application result** được quan sát giống contract. Nếu Spring version cụ thể có khác biệt về cấu hình được copy, hãy cấu hình RestClient.Builder explicit và test.

### 13.3. Tránh mutate RestTemplate sau khi tạo RestClient

Nếu RestClient được khởi tạo dựa trên RestTemplate tại startup nhưng code legacy tiếp tục gọi setInterceptors/setMessageConverters trên cùng RestTemplate sau đó, không thể mặc định rằng hai clients sẽ nhìn thấy thay đổi như nhau. Một số settings có thể được copy, một số objects có thể được reuse. Quy tắc thực dụng:

- Hoàn tất configuration của RestTemplate trước khi tạo RestClient.
- Không mutate shared converter/mapper/interceptor lists khi đang phục vụ traffic.
- Quản lý lifecycle của shared underlying Apache client/pool rõ ràng.
- Nếu thay đổi cấu hình, xây dựng **một client instance mới**, kiểm thử rồi hoán đổi có kiểm soát.

### 13.4. Boot-managed RestClient.Builder là một lựa chọn khác

Ứng dụng Spring Boot có thể cung cấp RestClient.Builder đã được áp customizers, observation, codecs và HTTP transport theo Boot version. Nếu đang dùng RestTemplateBuilder được cấu hình công phu, cần đánh giá:

1. Dùng **RestClient.create(existingTemplate)** như bước chuyển tiếp với tests.
2. Hoặc xây một **RestClient bean** bằng RestClient.Builder do container cung cấp và copy các knobs quan trọng một cách explicit.
3. Giữ Spring HTTP request factory/Apache pool do ứng dụng quản lý.
4. So metrics, tracing, wire contract và errors của hai đường đi.

Đừng trộn RestClient.create(...) với RestClient.Builder của Boot không có plan và tưởng cả hai nhận cùng auto-customization. Đặc biệt phải xem **proxy, TLS, load balancing, interceptors và observation**.

### 13.5. Migrate theo dependency thay vì theo method call rải rác

Một lộ trình dễ kiểm soát:

~~~mermaid
flowchart LR
    A["Legacy RestTemplate bean"] --> B["Existing Inventory adapter"]
    A --> C["RestClient created from template"]
    C --> D["New Inventory adapter"]
    B --> E["InventoryPort interface"]
    D --> E
    E --> F["Service layer"]
~~~

Service layer chỉ biết **InventoryPort**, không cần biết RestTemplate/RestClient. Feature flag có thể chọn adapter cũ/mới tại dependency injection hoặc routing layer. Điều này giảm blast radius và rollback nhanh hơn việc thay tất cả các service calls cùng lúc.

### 13.6. Khi nào nên dừng dùng RestTemplate gốc?

Sau khi parity tests và production canary đạt tiêu chí, có thể bỏ adapter RestTemplate cho dependency đó. Nhưng đừng xóa RestTemplate bean còn được những clients khác dùng. Xác minh references và lifecycle trước khi remove shared interceptors/pool configuration; một bean có thể phục vụ nhiều adapters.

### 13.7. Không dùng dual traffic cho operations có side effect

Khi shadow testing, gọi cùng một **GET read-only** qua hai HTTP clients có thể chấp nhận ở môi trường test hoặc dưới quota cho phép. Nhưng gọi **POST charge** hai lần — một qua RestTemplate, một qua RestClient — có thể tạo **duplicate transactions** dù mục tiêu chỉ “so response”. Với side-effecting operations, so bằng synthetic sandbox/mocks hoặc **route một operation qua đúng một implementation**; không phát traffic thật song song nếu provider không có protocol idempotency rõ.

## 14. Adapter design: đổi implementation mà giữ domain contract

### 14.1. Đặt interface ở application boundary

~~~java
public interface InventoryPort {
    InventoryDto getBySku(String sku);
}
~~~

Service không nên import RestTemplate, RestClient, HttpClientErrorException hoặc RequestEntity. HTTP-specific details thuộc adapter. Khi migration, hai implementations cùng dùng DTO/semantic contract:

~~~java
public final class TemplateInventoryAdapter
        implements InventoryPort {
    private final RestTemplate template;
    private final String endpoint;

    public TemplateInventoryAdapter(
            RestTemplate template, String endpoint) {
        this.template = template;
        this.endpoint = endpoint;
    }

    @Override
    public InventoryDto getBySku(String sku) {
        InventoryDto dto = template.getForObject(
                endpoint + "/v1/inventory/{sku}",
                InventoryDto.class, sku);
        if (dto == null) {
            throw new IllegalStateException(
                    "Empty inventory body");
        }
        dto.validate();
        return dto;
    }
}
~~~

Với endpoint cố định và URI template variables, đây là legacy adapter được viết rõ. Nếu template có custom 404 handler, app-level taxonomy cần được đồng nhất. Đừng đặt một **blanket catch(Exception)** tại adapter, vì nó sẽ biến 401/503/timeout thành cùng một business NotFound.

### 14.2. RestClient adapter cùng interface

~~~java
public final class ClientInventoryAdapter
        implements InventoryPort {
    private final RestClient client;

    public ClientInventoryAdapter(RestClient client) {
        this.client = client;
    }

    @Override
    public InventoryDto getBySku(String sku) {
        InventoryDto dto = client.get()
                .uri("/v1/inventory/{sku}", sku)
                .retrieve()
                .body(InventoryDto.class);
        if (dto == null) {
            throw new IllegalStateException(
                    "Empty inventory body");
        }
        dto.validate();
        return dto;
    }
}
~~~

**Interface parity không có nghĩa HTTP error parity tự động**: cả hai adapters cần một mapper chung/đồng nhất cho 404/429/503, retry policy và dependency-specific exceptions. Đặc biệt, adapter cũ dùng URL tuyệt đối còn adapter mới dùng baseUrl; test exact target host/path/encoded variables.

### 14.3. Đặt typed integration failures ở một nơi

~~~java
public enum DependencyFailureKind {
    NOT_FOUND,
    UNAUTHORIZED,
    FORBIDDEN,
    CONFLICT,
    RATE_LIMITED,
    UPSTREAM_HTTP_ERROR,
    TRANSPORT_ERROR,
    RESPONSE_INVALID,
    DEADLINE_EXCEEDED,
    CANCELLED
}

public record DependencyFailure(
        String upstream,
        String operation,
        DependencyFailureKind kind,
        Integer actualHttpStatus,
        boolean retryAllowed,
        String safeMessage) {
}
~~~

Đây là model ứng dụng minh họa, không phải API Spring cung cấp. Trong production, retryAllowed cũng phải phụ thuộc remaining deadline, method/idempotency/attempt count, chứ không thể quyết định chỉ từ status. Có thể dùng sealed result/typed exception thay record này; quan trọng là domain không lệ thuộc RestClientResponseException.

### 14.4. Đồng nhất error mapping nhưng không giấu facts

Một 503 từ upstream không nên bị RestTemplate adapter map thành RuntimeException còn RestClient adapter map thành Optional.empty. Cả hai cần trả **same public dependency failure kind** và **actualHttpStatus=503**. Tuy nhiên, giữ diagnostic cause gốc ở internal logs/traces để điều tra behavior khác nhau của request factories. Không bắt buộc exact stack traces phải giống nhau.

### 14.5. Không để service tùy ý mutate RestClient

RestClient thường được tạo và cấu hình qua builder trước khi dùng. Đừng expose builder mutable cho business code trong runtime; tạo bean theo upstream và inject vào adapter. Các settings như Authorization, proxy, timeouts, baseUrl và interceptors phải do platform/integration configuration sở hữu.

### 14.6. Migrate một dependency trước

Lựa chọn đầu tiên nên là một **GET idempotent, high coverage trong tests, failure blast radius thấp**. Sau đó chuyển PUT/POST có side effects khi đã có idempotency và reconciliation tests. Chia rollout theo provider/operation để xác định regression nguồn nào. Không cần một flag global bật tất cả clients cùng lúc.

### 14.7. Nâng cấp API nhưng không xáo trộn transactions

RestClient vẫn là outbound synchronous call; nếu service có database transaction mở trong khi gọi network, migration **không** làm việc giữ DB locks khi chờ mạng trở nên an toàn hơn. Cân nhắc transaction boundary, outbox/saga, retry và idempotency riêng. Không trộn refactor transaction management vào migration RestTemplate→RestClient nếu chưa có tests.

## 15. JUnit 5 + MockWebServer: kiểm thử parity trên HTTP thực

**MockWebServer** mở một server loopback thật và ghi lại method, path, headers, body của request. Nó giúp so **observable behavior trên wire**, không chỉ kiểm tra xem Java method được gọi. Dùng JUnit Jupiter 5, MockWebServer 4.x, Spring Web và Jackson trên test classpath.

### 15.1. Setup hai clients trên cùng một test server

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

class InventoryMigrationParityTest {
    private MockWebServer server;
    private RestTemplate legacy;
    private RestClient modern;

    @BeforeEach
    void startServer() throws Exception {
        server = new MockWebServer();
        server.start();
        legacy = new RestTemplate();
        modern = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();
    }

    @AfterEach
    void stopServer() throws Exception {
        server.shutdown();
    }

    private URI uri(String path) {
        return server.url(path).uri();
    }

    @Test
    void get200PreservesMethodPathAcceptAndDecodedDto()
            throws Exception {
        String body =
                "{\"sku\":\"SKU-7\",\"availableUnits\":42}";
        for (int i = 0; i < 2; i++) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader(
                            "Content-Type", "application/json")
                    .setBody(body));
        }

        ResponseEntity<InventoryDto> oldResponse =
                legacy.exchange(
                        RequestEntity.get(uri("/v1/inventory/SKU-7"))
                                .accept(MediaType.APPLICATION_JSON)
                                .build(),
                        InventoryDto.class);

        ResponseEntity<InventoryDto> newResponse =
                modern.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .accept(MediaType.APPLICATION_JSON)
                        .retrieve()
                        .toEntity(InventoryDto.class);

        assertEquals(200, oldResponse.getStatusCode().value());
        assertEquals(200, newResponse.getStatusCode().value());
        assertEquals(oldResponse.getBody(), newResponse.getBody());
        assertNotNull(newResponse.getBody());
        newResponse.getBody().validate();

        RecordedRequest first =
                server.takeRequest(2, TimeUnit.SECONDS);
        RecordedRequest second =
                server.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(first);
        assertNotNull(second);
        assertEquals("GET", first.getMethod());
        assertEquals("GET", second.getMethod());
        assertEquals(first.getPath(), second.getPath());
        assertEquals("/v1/inventory/SKU-7", second.getPath());
        assertEquals("application/json",
                first.getHeader("Accept"));
        assertEquals(first.getHeader("Accept"),
                second.getHeader("Accept"));
        assertEquals(2, server.getRequestCount());
    }

    @Test
    void status503IsHttpErrorInBothClients()
            throws Exception {
        for (int i = 0; i < 2; i++) {
            server.enqueue(new MockResponse()
                    .setResponseCode(503)
                    .setHeader(
                            "Content-Type",
                            "application/problem+json")
                    .setBody("{\"status\":503}"));
        }

        RestClientResponseException oldError = assertThrows(
                RestClientResponseException.class,
                () -> legacy.getForEntity(
                        uri("/v1/inventory/SKU-7"),
                        InventoryDto.class));

        RestClientResponseException newError = assertThrows(
                RestClientResponseException.class,
                () -> modern.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .retrieve()
                        .toEntity(InventoryDto.class));

        assertEquals(503, oldError.getStatusCode().value());
        assertEquals(503, newError.getStatusCode().value());
        assertEquals(2, server.getRequestCount());
    }

    @Test
    void delete204IsValidNoContentInBothClients()
            throws Exception {
        server.enqueue(new MockResponse()
                .setResponseCode(204));
        server.enqueue(new MockResponse()
                .setResponseCode(204));

        ResponseEntity<Void> oldResponse = legacy.exchange(
                uri("/v1/orders/ord-7"),
                HttpMethod.DELETE,
                null,
                Void.class);
        ResponseEntity<Void> newResponse =
                modern.delete()
                        .uri("/v1/orders/{id}", "ord-7")
                        .retrieve()
                        .toBodilessEntity();

        assertEquals(204, oldResponse.getStatusCode().value());
        assertEquals(204, newResponse.getStatusCode().value());
        assertNull(oldResponse.getBody());
        assertNull(newResponse.getBody());
        assertEquals(2, server.getRequestCount());
    }
}
~~~

Test này có **ba operations**, mỗi operation enqueue đúng hai HTTP responses rồi gọi clients lần lượt. Dùng loopback port động; không hardcode localhost:8080. Nó kiểm tra **status, JSON DTO, HTTP method/path/Accept header** và 204 no-content behavior. Không dùng làm benchmark p99; mock server fixture và code path ở đây không đại diện TLS, proxy, Apache pooling hay real network latency.

### 15.2. Vì sao test cả DTO lẫn RecordedRequest?

Một HTTP response giống nhau có thể che request sai. Ví dụ mock server trả JSON giống nhau cho mọi URL, nên test chỉ assert DTO có thể pass dù RestClient gửi sai path/query/header. **RecordedRequest** cho biết request thật; cần assert method/path, Content-Type, Accept, bearer presence/scoped origin và body semantic content. Ngược lại, method/path đúng nhưng Jackson config sai có thể làm DTO decode sai; cần assert result/validation.

### 15.3. Test malformed success body ở hai clients

Một fixture:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setBody("{\"sku\":\"SKU-7\",\"availableUnits\":"));
~~~

Expected: adapter **không trả InventoryDto hợp lệ**, giữ actual status 200 ở application diagnostic và classify **RESPONSE_INVALID**. Exception subclass của Spring converter có thể khác giữa versions/paths; assert application taxonomy sau mapper, không chỉ assert một exception message.

### 15.4. Test 200 zero bytes và JSON null khác nhau

~~~text
200 application/json + zero bytes  => missing body.
200 application/json + literal null => valid JSON value, wrong schema.
200 application/json + {}          => DTO missing required fields.
200 application/json + []          => wrong top-level type for Inventory.
~~~

RestTemplate và RestClient đều có thể trả null khi không có body; DTO validation phải fail cả hai. Đừng đổi một lỗi thành inventory availableUnits=0 chỉ vì mapper/primitive default. Với GET list, JSON [] lại có thể là success; test đúng endpoint contract.

### 15.5. Test POST headers/body với JSON semantic equality

~~~java
RecordedRequest request =
        server.takeRequest(2, TimeUnit.SECONDS);
assertNotNull(request);
assertEquals("POST", request.getMethod());
assertEquals("/v1/orders", request.getPath());
assertEquals("application/json",
        request.getHeader("Content-Type"));
assertEquals(operationId,
        request.getHeader("Idempotency-Key"));

String jsonBody = request.getBody().readUtf8();
assertEquals(
        objectMapper.readTree(expectedJson),
        objectMapper.readTree(jsonBody));
~~~

Đoạn này thuộc **fixture có server, operationId, objectMapper và expectedJson đã khởi tạo**. So JSON tree để tránh test fail vì field order/whitespace không mang nghĩa; nhưng nếu provider yêu cầu signed canonical payload, phải so raw bytes và signature đúng. Không log raw payload hoặc credentials ngoài test dùng synthetic data.

### 15.6. Test RequestFactory patch support

Với MockWebServer:

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(204));

modern.patch()
        .uri("/v1/orders/{id}", "ord-7")
        .contentType(MediaType.APPLICATION_JSON)
        .body(new OrderPatch("READY"))
        .retrieve()
        .toBodilessEntity();

RecordedRequest patchRequest =
        server.takeRequest(2, TimeUnit.SECONDS);
assertNotNull(patchRequest);
assertEquals("PATCH", patchRequest.getMethod());
~~~

Nếu underlying request factory không hỗ trợ PATCH, call có thể fail **trước khi server nhận request**. Test này phải chạy đúng request factory của production, không chỉ default factory khi chạy JUnit.

### 15.7. Mismatch HTTP connector không giải thích bằng MockRestServiceServer

MockRestServiceServer mô phỏng tầng Spring ClientHttpRequestFactory và giúp assertions nhanh, nhưng không nhất thiết test **TCP, TLS, connection pooling, read timeout, redirects, HTTP/2** như provider thật. Dùng cả hai tầng:

- **MockRestServiceServer:** fluent API, URI templating, status handler, converter, interceptor expectations.
- **MockWebServer/WireMock:** real HTTP socket, recorded request bytes, slow headers/body, reset, connection reuse và cancellation.
- **Provider sandbox/contract test:** thực tế về auth, schema evolution, idempotency, rate limit, proxy/TLS.

## 16. MockRestServiceServer và ma trận hồi quy trước migration

### 16.1. Bind test server vào RestClient.Builder

Spring Test có hỗ trợ bind MockRestServiceServer vào RestClient.Builder để kiểm thử request/response ở tầng Spring HTTP client API.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class InventoryRestClientMockTest {
    @Test
    void getBuildsExpectedRequestAndDecodesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.example.test");
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                    "https://inventory.example.test/v1/inventory/SKU-7"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"sku\":\"SKU-7\",\"availableUnits\":42}",
                        MediaType.APPLICATION_JSON));

        InventoryDto dto = client.get()
                .uri("/v1/inventory/{sku}", "SKU-7")
                .retrieve()
                .body(InventoryDto.class);

        assertNotNull(dto);
        dto.validate();
        assertEquals("SKU-7", dto.sku());
        assertEquals(Long.valueOf(42L), dto.availableUnits());
        server.verify();
    }
}
~~~

Một số Spring Test phiên bản có API binding và helper overload khác; compile trên dependency BOM của dự án. **Đừng mặc định MockRestServiceServer test transport-level pooling/TLS/timeout**. Nó giúp kiểm tra fluent request/decoder/status handling; dùng MockWebServer để kiểm chứng socket behavior.

### 16.2. Tránh để test runner che contract failure

Nếu test chỉ:

~~~java
assertNotNull(client.get()
        .uri("/v1/inventory/SKU-7")
        .retrieve()
        .body(InventoryDto.class));
~~~

thì nó không xác minh method, path/query, Accept/Authorization, JSON schema, status và retry attempts. Cần assert request shape **lẫn** response meaning. Không tạo các mocks tự trả InventoryDto ở Java layer cho mọi condition; loại mock đó không phát hiện converter/URI/header regression.

### 16.3. Ma trận parity theo operation và response

Mỗi dòng dưới đây là một **test case độc lập** hoặc một nhóm có cùng oracle. Với tiêu chí “giống nhau”, nghĩa là **application-facing outcome và HTTP contract tương đương**, không bắt buộc cùng internal exception class.

| # | Tình huống | Kỳ vọng sau migration |
| --- | --- | --- |
| 1 | GET 200 JSON Inventory hợp lệ | DTO và field validation đúng. |
| 2 | GET path variable đơn giản | Same method/path. |
| 3 | Path variable chứa space/Unicode | Encoding theo contract được giữ hoặc thay có chủ đích. |
| 4 | Path variable chứa slash/percent | Không double-encode hoặc đổi resource âm thầm. |
| 5 | Query param chứa ampersand và question mark | Không tách thành query param khác. |
| 6 | Default baseUrl có path prefix | Đúng host/scheme/port/path prefix. |
| 7 | Relative URI với slash khác nhau | Không mất/nhân đôi prefix. |
| 8 | Absolute URI được truyền từ caller | Chặn ngoài allowlist/SSRF. |
| 9 | Redirect sang same origin | Theo policy đã phê duyệt. |
| 10 | Redirect sang khác origin | Không forward bearer/cookie trái policy. |
| 11 | GET Accept application/json | Same Accept header. |
| 12 | GET không body | Không phát Content-Type sai contract. |
| 13 | POST JSON | Same Content-Type/DTO semantic body. |
| 14 | POST 201 + Location | Same status/headers/result. |
| 15 | POST 202 asynchronous | Không nhận nhầm job accepted là terminal success. |
| 16 | POST với idempotency key | Same key across safe retries. |
| 17 | PUT 204 no body | Valid theo contract. |
| 18 | PUT/DELETE 412 precondition | Preserve conflict/precondition semantics. |
| 19 | PATCH merge patch | Correct PATCH method/content type/body. |
| 20 | DELETE 204 | Valid no-content success. |
| 21 | DELETE 404 | Theo per-operation policy, không global null. |
| 22 | HEAD 200 với Content-Length > 0 | Không cố decode body. |
| 23 | Conditional GET 304 | Theo cache/revalidation contract. |
| 24 | GET List JSON [] | Valid empty collection. |
| 25 | GET List body zero bytes | Reject nếu contract yêu cầu JSON. |
| 26 | Generic List<OrderDto> | Runtime elements là OrderDto, không Map. |
| 27 | Nested generic Page<T> | Generic mapping chính xác. |
| 28 | 200 JSON null | Reject nếu contract yêu cầu object. |
| 29 | 200 JSON {} thiếu field | DTO validation thất bại. |
| 30 | 200 malformed JSON | RESPONSE_INVALID, actual status=200. |
| 31 | 200 HTML login page | Media-type/decoder failure, không success. |
| 32 | 200 application/problem+json sai kỳ vọng | Kiểm tra success media contract. |
| 33 | 404 problem body hợp lệ | NOT_FOUND/status 404. |
| 34 | 404 body rỗng | Vẫn 404, không JSON decode error chính. |
| 35 | 401 WWW-Authenticate | Same auth refresh/failure bounds. |
| 36 | 403 insufficient scope | Không retry vô hạn. |
| 37 | 409 conflict | Conflict typed outcome, no blind retry. |
| 38 | 422 malformed error JSON | Giữ status 422, diagnostic body parse failure. |
| 39 | 429 + Retry-After delta seconds | Parse hint và overall retry budget. |
| 40 | 429 + Retry-After HTTP date | Correct parser/time budget. |
| 41 | 503 body zero bytes | HTTP_ERROR(503), không EmptyBody success. |
| 42 | 503 error body HTML | Status được giữ, body không leak logs. |
| 43 | 504 gateway response | Actual HTTP 504, khác local timeout. |
| 44 | Connect timeout | Status null, transport classifier đúng. |
| 45 | Pool acquire timeout | Stage đúng, không biến thành provider read timeout. |
| 46 | Response headers chậm | Deadline/transport behavior phù hợp. |
| 47 | Body slow trickle | Overall deadline áp được, không idle-only. |
| 48 | Connection reset giữa response body | Không parse partial thành DTO success. |
| 49 | 200 body vượt max bytes | Bounded failure, không OOM. |
| 50 | Error body lớn | Bounded logging/decoder, release resource. |
| 51 | Retry GET 503 rồi 200 | Same max attempts/backoff/quota. |
| 52 | POST timeout sau send | UNKNOWN outcome/reconciliation, no blind replay. |
| 53 | Caller cancel | No detached attempts, cleanup. |
| 54 | OAuth access token hết hạn | Cùng token provider/refresh policy. |
| 55 | API key ở header | Không chuyển sang query string. |
| 56 | mTLS client identity | Same SSL context/certificate trust. |
| 57 | HTTP proxy authenticated | Same proxy/credential scope. |
| 58 | BigDecimal/Instant/enum DTO | Same Jackson serialization/deserialization. |
| 59 | Unknown additive JSON field | Theo provider compatibility contract. |
| 60 | Tracing/MDC/Observation | Có span/status/failure labels, no PII. |
| 61 | Header interceptor thứ tự khác | Không mất Authorization/traceparent. |
| 62 | Burst 503 rồi 200 | Connection pool không leak, healthy recovery. |
| 63 | HTTP/2 request stream/cancel | Test negotiated protocol/cleanup nếu dùng. |
| 64 | 100 concurrent GET | Tỷ lệ lỗi và pool bound đúng, không shared mutable state. |

Ma trận này bao quát **request wire parity, response meaning, security, transport và vận hành**. Không cần viết 64 tests trong một class; chia suites theo dependency/method/failure category. Với các lỗi timeout ngẫu nhiên, dùng deterministic server delay/latch và test guard có bounds thay vì Thread.sleep chính xác từng millisecond.

### 16.4. Chiến lược tổ chức test suites

~~~text
InventoryAdapterContractTest
  -> GET 200, 404, malformed, 429, 503
UriAndHeaderParityTest
  -> path/query/Accept/auth/redirects
OrdersCommandContractTest
  -> POST/PUT/PATCH/DELETE, Location/ETag, idempotency
HttpTransportFaultTest
  -> connect/read/response timeouts, pool cleanup, TLS
JsonConverterCompatibilityTest
  -> date, enum, generic, null/missing/unknown fields
ObservabilityAndSecurityTest
  -> trace headers, redaction, metrics and retries
~~~

Mỗi test nên có một expected outcome rõ, fixtures độc lập và logs có thể xác định lỗi thuộc old/new adapter. Test **MockRestServiceServer** nhanh cho request DSL, **MockWebServer** cho socket và **provider sandbox** cho contract thực tế.

### 16.5. Khi exception class khác nhưng business semantics giống

RestTemplate có thể throw một subtype của RestClientResponseException, RestClient có thể throw cùng family hoặc wrapper khác tùy handler. Nếu adapter cả hai trả **DependencyFailure(kind=RATE_LIMITED, actualHttpStatus=429)**, đó là parity ở boundary mong muốn. Nhưng đừng che khác biệt raw HTTP status, Retry-After, body decode cause hoặc retries — đây là dữ kiện quan trọng.

### 16.6. Tránh test equality của raw response khi không cần

Server có thể gửi Date, Server, Transfer-Encoding hoặc request IDs khác nhau giữa requests. Parity test không nên đòi mọi response header byte-by-byte giống nếu contract chỉ quan tâm ETag, Content-Type, Location và status. Với content-signing/HMAC, ngược lại **raw bytes** và header canonicalization là một phần contract phải kiểm tra.

## 17. Observability và hiệu năng trong giai đoạn chuyển đổi

### 17.1. Không đánh giá migration chỉ qua việc build xanh

Một RestClient mới có thể compile và pass happy-path tests nhưng production vẫn gặp:

- 401 tăng do thiếu authorization interceptor.
- 429 tăng vì mất rate limiter/backoff cũ.
- 503 tăng vì retry amplification.
- p99 tăng do khác connection pooling hoặc read timeout.
- DNS/TLS failures tăng do proxy/trust store khác.
- Metrics/traces biến mất vì bỏ qua RestTemplateBuilder/RestClient.Builder customizers.
- JSON decode failures tăng do mất ObjectMapper modules.
- Connection pool leak sau lỗi khi dùng custom exchange/body handling.

Vì vậy, migration thành công phải đạt **HTTP contract parity và production telemetry acceptance**, không chỉ function signature parity.

### 17.2. Một dashboard so sánh hai clients

| Chỉ số | Tách theo | Dùng để phát hiện |
| --- | --- | --- |
| **Logical operations attempted/succeeded/failed** | upstream, operation, clientVersion | Functional success regression. |
| **HTTP attempts/s** | upstream, status family, clientVersion | Retries tăng ngầm. |
| **End-to-end p50/p95/p99** | operation, clientVersion | Latency regression. |
| **Connect/pool acquire latency** | upstream, requestFactory | Connection pooling khác. |
| **HTTP 401/403 rate** | upstream, auth flow | Mất token/interceptor/refresh. |
| **HTTP 429/503 rate** | upstream | Quota pressure và retries. |
| **Response invalid / JSON parse error** | operation, content type category | Converter/contract regression. |
| **Body bytes/too-large failures** | operation | Buffering limit thay đổi. |
| **Retry count per logical operation** | upstream, method | Duplicate attempts. |
| **Cancellation/timeouts** | failure stage, clientVersion | Operation budget khác. |
| **Active/pending HTTP connections** | factory, pool identifier | Pool saturation/leak. |
| **CPU/heap/GC allocation** | deployment/clientVersion | Performance overhead. |

Tên metrics chỉ là **design suggestion**, không khẳng định Spring xuất chúng cùng tên. Dùng Micrometer Observation, OpenTelemetry spans và custom counters/Timers phù hợp. Với một adapter mới, nhãn clientVersion có thể là **legacy/restclient** (low cardinality); không dùng SKU, raw URLs, request IDs, tenant IDs hoặc bearer token làm metric labels.

### 17.3. Một structured log an toàn

~~~json
{
  "event": "outbound_http_completed",
  "upstream": "inventory",
  "operation": "getBySku",
  "clientVersion": "restclient",
  "httpMethod": "GET",
  "routeTemplate": "/v1/inventory/{sku}",
  "httpStatus": 200,
  "elapsedMs": 124,
  "attempt": 1,
  "resultKind": "SUCCESS",
  "traceId": "synthetic-trace-22"
}
~~~

Không xuất raw request/response body, API key, Cookie/Set-Cookie, Authorization hoặc path variables chứa PII. Nếu logging interceptor trước kia ghi full URL, migration là dịp sửa theo chính sách log redaction; ghi đây là intentional security change, không che khỏi parity review.

### 17.4. Trace một logical operation qua nhiều attempts

~~~mermaid
flowchart TD
    A["inventory.getBySku logical operation"] --> B["bulkhead / rate limit"]
    B --> C["RestClient attempt 1"]
    C --> D["HTTP request factory / pool"]
    D --> E["Provider response"]
    E --> F{"Retry eligible?"}
    F -->|Có| G["Backoff + attempt 2"]
    F -->|Không| H["Map application outcome"]
    G --> H
~~~

Nếu instrumentation của RestTemplate cũ phát một span cho mỗi attempt nhưng RestClient mới phát một span cho logical operation, trace shape khác dù network giống. Đừng suy ít spans hơn nghĩa ít requests hơn; đo request counts ở MockWebServer/provider và **tách operation ID khỏi attempt ID**.

### 17.5. Performance comparison có kiểm soát

Một benchmark tối thiểu phải giữ:

1. Cùng HTTP method, path, headers và payload.
2. Cùng request factory/HTTP version và connection pool khi so API cost.
3. Cùng Jackson converters và response validation.
4. Cùng auth, TLS, redirects, retry policy và rate limit.
5. Cùng offered load, concurrency, CPU quota, heap và runtime.
6. Cùng warmup, steady-state duration, số samples và nhiều independent runs.
7. Báo successful throughput, p95/p99, errors và resource utilization.

Không kỳ vọng RestClient **tự động nhanh hơn** RestTemplate: cả hai có thể dùng cùng ClientHttpRequestFactory và HttpMessageConverter. Chênh lệch thực có thể đến từ connection reuse, interceptors, buffering, error-body handling hoặc đo sai workload.

### 17.6. Những cảnh báo hữu ích trong canary

- Tỷ lệ **RESTCLIENT_RESPONSE_INVALID** tăng so với baseline.
- **401/403/429/503** tăng theo cùng route/upstream.
- **HTTP attempt count / logical operation** tăng.
- Pool pending acquires hoặc active leases tăng nhưng successful throughput không đổi.
- p99 tăng vượt threshold trong sustained window.
- Timeouts tăng ở giai đoạn READ/BODY/POOL.
- Không còn traceparent hoặc custom correlation header tại provider.
- Một provider báo duplicate POST với cùng logical business operation.

Threshold phải dựa trên SLO/error budget và thống kê thực; không chọn ngưỡng một phần trăm toàn cục cho mọi API mà bỏ qua volume/sampling.

### 17.7. Đo đúng ingress-vs-outbound execution

Trong ứng dụng Spring MVC, RestClient vẫn blocking. Nếu đồng thời chuyển server workers sang virtual threads, p99 và thread count sẽ đổi do execution model. Để biết riêng ảnh hưởng của migration, **giữ execution model hiện tại trong vòng đo đầu**. Tối ưu virtual threads/connection pool sau khi RestClient parity được xác nhận, hoặc thiết kế benchmark có ma trận rõ ràng.

## 18. Lộ trình migration theo pha, canary và rollback

### 18.1. Pha 0 — xác nhận điều kiện sẵn sàng

- Project dùng Spring Framework **6.1+** phù hợp với RestClient và hỗ trợ kỹ thuật của Spring/Boot đang áp dụng.
- Dependency BOM/JDK build, client library và test versions rõ ràng.
- Biết hiện có những RestTemplate beans nào, ai sở hữu pool/client.
- Có một interface/adapter boundary cho dependency đầu tiên.
- Có parity contract test và baseline production metrics.
- Có owner quyết định error mapping/intentional contract changes.

**Go/no-go:** Nếu chưa biết request factory/auth/timeout cũ từ đâu đến, không đẩy RestClient mới tới production trước khi kiểm kê được.

### 18.2. Pha 1 — tạo modern adapter song song trong code

~~~text
InventoryPort
  |-- TemplateInventoryAdapter  (currently active)
  |-- ClientInventoryAdapter    (behind feature flag)
~~~

Tạo RestClient bằng builder có explicit config hoặc RestClient.create(template) để bắt đầu chuyển tiếp. Service layer vẫn gọi InventoryPort. Đừng phát hai HTTP requests thật từ một business operation chỉ để so, nhất là POST/PUT/PATCH.

### 18.3. Pha 2 — đạt parity trong test environment

Chạy:

1. GET 200 và status/headers.
2. 404/429/503 và error body malformed.
3. JSON null/empty/unknown fields/date/time/enum.
4. Path/query encoding, auth token scope và redirect policy.
5. POST/PUT/PATCH/DELETE/HEAD theo provider contract.
6. Timeouts, pool acquire, slow body, TCP reset.
7. Retry/idempotency/cancellation tests.
8. Resource cleanup, tracing/metrics/log redaction tests.

**Go/no-go:** Không có unexplained wire contract regressions; các intentional changes phải được review/phê duyệt.

### 18.4. Pha 3 — bật modern client theo feature flag

Một quyết định routing ở **dependency injection/configuration**:

~~~java
public InventoryPort chooseInventoryAdapter(
        boolean useRestClient,
        InventoryPort legacyAdapter,
        InventoryPort modernAdapter) {
    return useRestClient
            ? modernAdapter
            : legacyAdapter;
}
~~~

Ví dụ này là routing logic, không phải @Bean config hoàn chỉnh; trong production cần lựa chọn thread-safe, consistent cho logical operation và rollback nhanh. Không thay implementation **giữa một retry chain** khiến idempotency/metrics khó theo dõi.

### 18.5. Pha 4 — canary có điều kiện

Một lịch ví dụ:

~~~text
1% eligible read-only traffic
  -> observe errors/latency/connection pools
  -> 5% if acceptance criteria met
  -> 25%
  -> 50%
  -> 100% selected operations
~~~

Đây là **minh họa**, không phải ngưỡng bắt buộc. Canary phải được chọn theo operation/upstream/tenant quota chứ không chỉ phần trăm. Tỷ lệ lỗi ở 1% traffic nhỏ có thể thiếu samples cho p99; quyết định cần đủ thời lượng, volume và độ tin cậy thống kê.

### 18.6. Shadowing có an toàn không?

| Operation | Có nên shadow HTTP request thật? | Giải thích |
| --- | --- | --- |
| GET read-only, không có quota chặt | Có thể, trong bounded test traffic | Vẫn có cost/quota và dữ liệu nhạy cảm. |
| GET có side effects hoặc strong audit | Cẩn trọng | Method GET không bảo đảm provider tuân thủ đúng semantics. |
| POST create order | Thường không | Dễ tạo hai đơn. |
| POST payment/transfer | Không phát đôi | Rủi ro duplicate charge. |
| PATCH/PUT/DELETE | Không phát đôi ở production chỉ để so | Có thể đổi trạng thái. |
| Synthetic provider sandbox | Có thể | Chỉ khi sandbox cô lập và idempotency rõ. |

Với unsafe shadowing, dùng **offline replay synthetic payload** hoặc một lượt traffic được route tới chỉ một adapter, so metrics theo cohorts thay vì gửi trùng.

### 18.7. Pha 5 — rollback không phá connection lifecycle

Nếu canary thấy 401 tăng, pool leak hoặc JSON errors, trả route về TemplateInventoryAdapter. Nhưng rollback không chỉ đổi feature flag:

- Xác nhận outstanding RestClient calls hoàn tất/hủy theo deadline.
- Không đóng shared connection pool nếu RestTemplate cũ vẫn dùng.
- Với POST đang UNKNOWN, giữ durable reconciliation records.
- Không retry các pending transactions bằng key mới.
- Thu thập traces/metrics của failed cohort trước khi chúng hết retention.

Một rollback giữa in-flight requests không thể retroactively undo side effects đã commit.

### 18.8. Pha 6 — tháo legacy theo dependency

Sau đủ thời gian ổn định:

1. Tắt feature flag hoặc chuyển default sang modern adapter.
2. Xóa code RestTemplate riêng **chỉ** cho dependency đã chuyển.
3. Kiểm tra beans/pool vẫn có consumers khác không.
4. Xóa config duplicate, giữ centralized transport policies.
5. Cập nhật runbook, documentation, test fixtures và error taxonomy.
6. Tiếp tục monitor trong một release cycle theo SLO.

Không thay RestTemplate ở mọi module trong một lượt nếu chưa có per-dependency parity gates.

### 18.9. Một bảng quyết định release

| Gate | Tiêu chí minh họa | Quyết định |
| --- | --- | --- |
| **Functional parity** | Contract suites pass, no unexplained changes. | Bắt buộc trước canary. |
| **Security parity** | TLS, auth, redirect, SSRF, redaction pass. | Bắt buộc trước canary. |
| **Error parity** | Status/failure taxonomy/Retry-After đúng. | Bắt buộc trước canary. |
| **Resilience** | Deadlines, max attempts, idempotency tests pass. | Bắt buộc trước side-effecting traffic. |
| **Latency** | p95/p99 trong regression budget. | Canary expansion decision. |
| **Resource** | Pool, CPU, heap không có leak/saturation. | Canary expansion decision. |
| **Observability** | Traces/metrics/logs parity. | Bắt buộc để vận hành. |
| **Rollback** | Flag + lifecycle plan đã diễn tập. | Bắt buộc trước rollout lớn. |

Các thresholds cụ thể phải đến từ team SLO và risk policy, không từ một bảng ví dụ. Release nên dựa trên **successful business operations**, không chỉ raw HTTP RPS.

## 19. Anti-patterns và cách chẩn đoán migration regressions

| Anti-pattern | Rủi ro | Cách sửa |
| --- | --- | --- |
| **Đổi RestTemplate thành RestClient rồi cho rằng đã reactive.** | Sai mô hình concurrency/cancellation. | Ghi rõ vẫn synchronous/blocking. |
| **Chuyển sang WebClient rồi block() mọi call chỉ để bỏ RestTemplate.** | Thêm độ phức tạp vô ích và event-loop risks. | Dùng RestClient khi muốn giữ synchronous semantics. |
| **Thay mọi getForObject bằng retrieve().body mà không test.** | URI/headers/status/body parity có thể sai. | Per-operation contract tests. |
| **Bỏ ResponseEntity, chỉ lấy DTO.** | Mất Location, ETag, rate-limit headers và status. | Dùng toEntity khi contract cần metadata. |
| **Coi 200 empty body là 404.** | Dữ liệu mất âm thầm. | Validate expected status/body. |
| **Coi 204 DELETE là JSON decode error.** | False failure. | toBodilessEntity theo contract. |
| **Parse error 503 body thành success DTO.** | HTTP status bị che bởi Jackson error. | Check status trước decode. |
| **Dùng exchange nhưng quên check status.** | Bỏ qua default retrieve handlers. | Manual status check trong exchange callback. |
| **Dùng một default 404 handler cho mọi API.** | Different business semantics bị trộn. | Per-operation mapping/typed outcomes. |
| **Nuốt mọi exception và trả null.** | 401/429/503/timeout thành NotFound. | Structured dependency failure taxonomy. |
| **Migrate ResponseErrorHandler bằng cách bỏ nó.** | Error mapping/retry thay đổi. | Test handler resolution and status. |
| **Coi defaultStatusHandler tương đương RestTemplate error handler tuyệt đối.** | Handler ordering/cause/body semantics khác. | Mock HTTP error parity tests. |
| **Bỏ URI encoding mode cũ.** | Path/query thay đổi, double-encoding. | UriBuilderFactory + RecordedRequest tests. |
| **Nối raw path variables vào URL.** | Invalid target/SSRF/path traversal. | URI templates, input validation. |
| **Dùng arbitrary absolute URL từ caller.** | SSRF/credential leak. | Fixed upstream origin allowlist. |
| **Follow redirects không kiểm tra từng origin.** | Token/cookie có thể bị gửi sang host khác. | Redirect policy và security tests. |
| **Gắn bearer token mặc định cho mọi upstream.** | Credential leakage. | Scoped clients/interceptors/token providers. |
| **Hardcode access token lúc xây bean singleton.** | Token hết hạn, 401 tăng. | Request-scoped refresh/caching with bounds. |
| **HTTP Header Content-Type ở GET bắt buộc như POST.** | Unnecessary/sai header parity. | Test Accept vs Content-Type theo method. |
| **Migrate RequestEntity bằng body(HttpEntity) mù quáng.** | Gửi sai payload/headers. | Split headers, contentType, body theo RestClient API. |
| **Đổi converter/ObjectMapper mặc định không chủ đích.** | Date/enum/null/numeric compatibility. | Reuse or explicitly configure converters + JSON tests. |
| **Dùng List.class thay ParameterizedTypeReference.** | DTO elements biến thành Maps. | Preserve generic response type. |
| **Bỏ Jackson DTO validation.** | 200 {} tạo domain object thiếu fields. | Validate required/schema constraints. |
| **Dùng body(byte[].class) cho file không giới hạn.** | OOM/GC storms. | Streaming + bounded reads/size limits. |
| **Interceptor log raw request/response.** | Rò token/PII, tiêu heap. | Redact, bounded telemetry, use synthetic test data. |
| **Interceptor đọc response body rồi trả stream đã cạn.** | Decoder nhận empty body. | Correct buffering/ownership hoặc không consume body ở interceptor. |
| **RestClient.create() bỏ qua Boot customizations cũ.** | Mất proxy/observation/auth. | Prefer controlled builder, test Bean configuration. |
| **Coi RestClient.create(restTemplate) là complete semantic copy.** | External retry/error wrappers không được tái hiện. | Inventory + black-box parity. |
| **Mutate shared RestTemplate/converters sau khi tạo RestClient.** | Race/config divergence. | Immutable startup config/new versioned clients. |
| **Mỗi call tạo RestClient và HTTP pool mới.** | Connection churn, leaks, TLS overhead. | Singleton per upstream and managed lifecycle. |
| **Legacy Apache pooling nhưng modern dùng Simple factory.** | p99/concurrency khác vì transport. | Fix factory/pool before comparison. |
| **Không test PATCH trên real request factory.** | Unsupported method fail in production. | MockWebServer method assertion. |
| **Read timeout được coi là total deadline.** | Slow trickle vẫn kéo dài. | Overall operation deadline. |
| **Bỏ pool acquire timeout khi chuyển Apache config.** | Thread backlog/lease wait tăng. | Preserve pool settings and metrics. |
| **Tắt hostname verification để pass canary.** | Security regression nghiêm trọng. | Fix trust chain/hostname, không bypass TLS. |
| **Một variant có retry, variant khác không.** | Request amplification/metric mismatch. | Same bounded retry policy. |
| **Retry POST với idempotency key mới.** | Duplicate orders/payments. | Stable key/reconciliation. |
| **Gọi dual POST để shadow response parity.** | Duplicate side effects. | Route single attempt or sandbox. |
| **Không test 429 Retry-After.** | Rate limit retry storm. | Parse bounded hint and remaining deadline. |
| **Coi local timeout là HTTP 504.** | Sai logs/SLO/root-cause. | Keep actualHttpStatus nullable and failure stage. |
| **Dùng exception subclass equality làm parity duy nhất.** | Thư viện wrapper khác, false negatives. | Compare application failure kind/status/cause metadata. |
| **Chỉ unit-test service mock trả DTO.** | Không thấy URI/header/converter/status regressions. | MockRestServiceServer/MockWebServer and provider sandbox. |
| **Test chỉ status=200, không validate DTO.** | Bad JSON/schema có thể lọt. | Validate complete domain contract. |
| **Canary chỉ xem CPU, bỏ p99/error.** | Functional regression không được phát hiện. | Successful operations, p99, retries, status/errors. |
| **Thay client và virtual threads cùng lúc.** | Khó quy nguyên nhân regression. | Split migration axes hoặc factorial benchmark. |
| **Feature flag đổi implementation giữa một retry chain.** | Khó theo dõi attempts, key, state. | Pin adapter for logical operation. |
| **Rollback bằng cách đóng shared pool ngay.** | Legacy requests cũng fail. | Explicit ownership and graceful drain. |
| **Xóa RestTemplate bean còn consumers khác.** | Runtime bean failures. | Verify dependencies and removal scope. |

### 19.1. Nếu GET mới trả 404 còn client cũ trả 200

Làm theo thứ tự:

1. So **actual request target** (scheme/host/port/path/query), không chỉ Java URI input.
2. So baseUrl, path prefix, query encoding, default URI variables và redirects.
3. So Authorization/Cookie/tenant headers và token scope.
4. Kiểm tra reverse proxy route matching và API version.
5. Xác nhận hai calls trỏ cùng upstream environment/data snapshot.
6. So provider correlation IDs để tìm request tại server.

Một 404 khác có thể do **sai route hoặc credential scope**, không phải vì RestClient tự thay semantics status 200.

### 19.2. Nếu GET mới trả 200 nhưng DTO null

1. Xác minh body có **zero bytes hay literal JSON null**.
2. Xác minh Content-Type; có phải HTML login page sau redirect?
3. Kiểm tra message converters có Jackson mapper như cũ.
4. Kiểm tra response class/generic type chính xác.
5. Kiểm tra interceptor có đọc body stream trước decoder không.
6. Kiểm tra gzip/chunked/body framing và max response size.
7. Nếu JSON {}, chạy DTO validation thay vì trả object thiếu fields.

Không tự fix bằng cách return new InventoryDto(sku, 0L) trừ khi contract định nghĩa fallback rõ và consumer chấp thuận.

### 19.3. Nếu p99 tăng nhưng average không đổi

Khả năng:

- Connection pool mới nhỏ hơn hoặc không reuse.
- Pool lease queue dài, mặc dù provider response time không đổi.
- Read timeout dài hơn làm giữ requests khi upstream chậm.
- TLS handshake hoặc DNS lại chạy thường xuyên.
- Interceptor/Observation thay đổi allocation overhead.
- JSON body buffering nhiều hơn, GC pauses tăng.
- Automatic retries bên transport được bật.

Đo queue wait, active connections, TLS handshakes, provider server-time, decode time, CPU/GC và HTTP attempts. Đừng “tuning RestClient builder” mù quáng nếu root cause là connector.

### 19.4. Nếu 401/403 tăng

Kiểm tra:

- Authorization có thật sự được gửi qua RecordedRequest?
- Token provider có được gọi trên mỗi request khi token cần rotate?
- Client mới có dùng đúng scope/audience và target origin?
- 3xx redirect có làm thay đổi Authorization forwarding?
- Custom interceptor có bị mất hoặc chạy khác thứ tự?
- User/tenant context có bị mất khi đồng thời đổi executor?

Đừng trả lại raw token trong logs/test reports. Test synthetic token và chỉ assert scheme/presence hoặc sample masked value.

### 19.5. Nếu retry POST tạo duplicate records

Tạm ngừng unsafe retries, đối chiếu operation IDs/idempotency keys/provider transaction references, reconcile trạng thái, rồi kiểm tra:

- Retry layer có bị di chuyển ra ngoài adapter?
- Same logical operation có phát sinh **hai keys** không?
- Exception mapping mới có gán 503/timeout là replay-safe sai không?
- Provider idempotency retention/rules có đúng assumptions không?
- Feature flag có đổi adapter giữa các attempts không?

Không dùng một HTTP 504 hay SocketTimeoutException làm bằng chứng transaction chưa được commit.

### 19.6. Nếu metrics biến mất sau migration

Kiểm tra builder được tạo bằng Boot-managed injection hay RestClient.create() thủ công; ObservationRegistry có được cấu hình không; interceptor order có thay đổi; metric tags có bị đổi route names hoặc raw URLs làm cardinality cao; exception mapping có rơi khỏi observation lifecycle hay không. Đối chiếu traffic bằng provider/network count, không kết luận request không xảy ra chỉ vì mất span.

### 19.7. Nếu chỉ một môi trường gặp lỗi TLS/proxy

So trust store path/certificate chain, proxy scheme/port/auth, client mTLS keystore, DNS resolution, JVM SSL properties, sidecar config và actual request factory. Không tắt certificate validation để xác nhận migration xong; có thể dùng sandbox CA đúng cách cho test.

### 19.8. Nếu custom RestTemplate interceptor không chạy

Xác định interceptor được gắn vào **đúng RestTemplate bean** nào và RestClient được tạo từ bean đó hay từ builder khác. Một Spring context có thể có nhiều RestTemplate beans với qualifiers và customizations. Đừng dựa vào bean name suy ra setup; test request headers/correlation và interceptor counters trên thực tế.

## 20. Checklist migration, bài tập và tài liệu tham khảo

### 20.1. Checklist chuẩn bị

1. **Xác nhận Spring Framework 6.1+ và các phiên bản phụ thuộc** cho RestClient.
2. **Chọn một dependency trước**, ưu tiên GET read-only có test coverage.
3. **Xác nhận mục tiêu là sync API migration**, không vô tình đổi sang reactive/virtual-thread architecture.
4. **Kiểm kê tất cả RestTemplate beans** và những consumers còn dùng.
5. **Kiểm kê các methods:** getForObject/getForEntity/postForObject/postForEntity/postForLocation/exchange/execute/put/patch/delete/head.
6. **Ghi exact HTTP contract** theo operation: method, path, query, headers, auth, request/response body, statuses.
7. **Ghi rõ URI builder/encoding mode** của legacy client.
8. **Ghi rõ ClientHttpRequestFactory** thực tế: Apache/JDK/Simple, proxy/TLS/pool settings.
9. **Ghi rõ timeout budgets**: admission, pool acquire, connect, headers, body, overall.
10. **Kiểm kê interceptors/initializers** và thứ tự thực thi.
11. **Kiểm kê ResponseErrorHandler** và typed error mapping.
12. **Kiểm kê HttpMessageConverters/ObjectMapper** và JSON compatibility policies.
13. **Kiểm kê retry/bulkhead/rate limiter/circuit breaker** có thể nằm ngoài RestTemplate.
14. **Có baseline metrics**, đặc biệt successful operations, 4xx/5xx, p95/p99, pool waits.
15. **Có feature flag/rollback plan** trước khi chuyển traffic thật.

### 20.2. Checklist khi viết RestClient adapter

16. **Dùng RestClient bean theo upstream**, không tạo một client/pool mới trên mỗi request.
17. **Đưa RestClient vào adapter**, không expose HTTP-specific APIs ra domain service.
18. **Cố định upstream scheme/host/port**; không nhận raw arbitrary URI từ caller.
19. **Dùng URI templates và UriBuilderFactory**, kiểm tra Unicode/slash/percent/query ampersand.
20. **Giữ Accept/Content-Type đúng method**, không dùng một blanket header config.
21. **Giữ Authorization scoped origin**, có token rotation/refresh policy hữu hạn.
22. **Giữ correlation/tracing headers**, không forward toàn bộ inbound headers.
23. **Giữ idempotency key ổn định qua retries** của cùng logical POST.
24. **Dùng retrieve().body cho DTO** khi status/headers ngoài contract không cần expose.
25. **Dùng retrieve().toEntity** khi cần ETag, Location hoặc HTTP status.
26. **Dùng toBodilessEntity** cho no-content success như DELETE 204.
27. **Dùng ParameterizedTypeReference** cho generic List/Page/nested DTO.
28. **Dùng onStatus/defaultStatusHandler cho mapping 4xx/5xx**, giữ actual HTTP status.
29. **Dùng exchange chỉ khi cần manual response handling**, và kiểm tra status thủ công.
30. **Giữ status 404/429/503 ngay cả khi error body hỏng hoặc rỗng**.
31. **Validate JSON body và DTO semantics**, không coi 200 empty/null là success mặc định.
32. **Giữ configured Jackson converters**, vendor media types, Java time/enum/precision.
33. **Giới hạn body bytes/JSON size** và release resources trên error/cancel.
34. **Giữ request factory/proxy/TLS/connection pool** hoặc ghi rõ intentional change.
35. **Giữ security boundaries**: TLS validation, redirect restrictions, SSRF defense, redaction.

### 20.3. Checklist kiểm thử và rollout

36. **Có JUnit MockRestServiceServer tests** cho API request builder, status handler, converter.
37. **Có HTTP socket tests** với MockWebServer/WireMock cho method/path/headers/body.
38. **Có tests cho 200/201/202/204/304** theo từng operation.
39. **Có tests cho 400/401/403/404/409/412/422/429/500/503/504** theo taxonomy.
40. **Có tests cho zero bytes, JSON null, {}, [], malformed JSON và HTML response**.
41. **Có tests cho DateTime, Enum, BigDecimal, unknown fields và generic types**.
42. **Có tests cho POST/PATCH/DELETE**, trong đó PATCH chạy trên đúng request factory.
43. **Có tests cho Retry-After, max attempts, timeout, cancellation và idempotency**.
44. **Có tests cho pool cleanup** sau error bursts và response body invalid.
45. **Có tests cho proxy/TLS/auth/redirect** ở môi trường đại diện production.
46. **So actual HTTP requests trước/sau**, không chỉ equality của DTO Java.
47. **Không shadow side-effecting traffic thật** khi chưa có provider-safe protocol.
48. **Bật canary per operation/dependency** với metrics và đủ sample volume.
49. **Theo dõi p95/p99, successful RPS, error ratio, 429/503, pool/CPU/heap**.
50. **Có rollback không đóng shared pool** và không làm mất UNKNOWN side-effect records.
51. **Loại bỏ RestTemplate cũ theo dependency**, kiểm tra không còn consumers trước khi xóa.
52. **Bảo đảm audit/debug không log credentials/PII/raw payload**.

### 20.4. Bài tập A — migrate một GET với status/headers

Cho RestTemplate legacy:

~~~java
ResponseEntity<InventoryDto> response = template.getForEntity(
        "https://inventory.example.test/v1/inventory/{sku}",
        InventoryDto.class, sku);
~~~

Hãy:

1. Viết RestClient GET tương ứng với baseUrl và URI template.
2. Giữ Accept application/json và DTO validation.
3. Kiểm tra ETag nếu contract có.
4. Tạo MockWebServer trả 200 JSON và 404 problem body.
5. Assert actual HTTP method/path và outcome taxonomy.

**Đáp án định hướng:** RestClient.get().uri(...).retrieve().toEntity(InventoryDto.class), test 404 với custom/onStatus handler hoặc exception mapping, không trả null khi upstream 404 nếu contract yêu cầu typed NOT_FOUND.

### 20.5. Bài tập B — lỗi khi dùng exchange

Cho một RestClient:

~~~java
return client.get()
        .uri("/v1/inventory/{sku}", sku)
        .exchange((request, response) ->
                mapper.readValue(
                        response.getBody(), InventoryDto.class));
~~~

Nếu server trả 503 + HTML, đoạn này có thể ném Jackson decode error và mất status. Hãy sửa:

1. Lấy response.statusCode trước.
2. Nếu khác allowed success status, tạo typed HTTP error.
3. Nếu 200, kiểm tra Content-Type JSON và giới hạn bytes.
4. Deserialize, validate DTO.
5. Đóng stream theo resource ownership.

**Bài học:** RestClient.exchange callback không tự áp retrieve status handlers theo đường xử lý này.

### 20.6. Bài tập C — giữ Apache pooled client

Legacy dùng Apache HttpClient 5 với:

~~~text
max total connections = 200
max per route = 50
pool acquire timeout = 300 ms
connect timeout = 1 s
response/read timeout = 3 s
proxy/mTLS = configured
~~~

Hãy tạo RestClient với **cùng ClientHttpRequestFactory/Apache managed client**, không tạo pool mới per request. Dùng MockWebServer/WireMock hoặc integration environment để so p95/p99, pool acquire wait và concurrent 503 recovery. Đừng giả định RestClient mặc định có maxTotal=200.

### 20.7. Bài tập D — POST có idempotency

Server giả nhận:

~~~http
POST /v1/orders
Content-Type: application/json
Idempotency-Key: operation-123

{"sku":"SKU-7","quantity":2}
~~~

Attempt đầu đã commit nhưng response bị mất. Attempt hai phải dùng **cùng idempotency key** nếu provider hỗ trợ replay semantics. So RestTemplate và RestClient adapters:

- Network HTTP attempts có thể là 2.
- Business side effects tối đa 1 khi dedup hoạt động.
- Không tạo key mới trong interceptor retry.
- Nếu chưa xác định provider state, trả UNKNOWN và reconcile.

Không chạy bài tập bằng payment/order provider thật khi chưa có sandbox cô lập.

### 20.8. Bài tập E — Jackson converter compatibility

Tạo OrderDto có Instant, BigDecimal và enum. Dùng một configured ObjectMapper với JavaTimeModule/naming strategy theo contract; serialize bằng RestTemplate và RestClient rồi so **JSON trees**. Gửi response có unknown enum hoặc extra field và xác nhận cùng compatibility behavior. Đừng tự bật FAIL_ON_UNKNOWN_PROPERTIES cho mọi provider nếu contract hỗ trợ additive fields.

### 20.9. Bài tập F — canary và rollback

Giả lập 500 logical GET/s với client cũ đã ổn định. Chuyển 5% sang RestClient, quan sát:

~~~text
successful RPS per client version
HTTP 401/429/503 and local timeouts
p95/p99 end-to-end
pool acquire wait
request attempts/logical operation
JSON decode failures
CPU/heap/GC
trace propagation and redaction
~~~

Nếu p99 tăng do pool mới nhỏ hơn, hãy phục hồi factory settings; nếu 401 tăng do mất interceptor, tắt canary và sửa scoped authorization. Với POST side effects chưa có idempotency, **không shadow** hai clients để so performance.

### 20.10. Câu hỏi tự kiểm tra

1. Vì sao RestClient không đồng nghĩa reactive client?
2. RestClient có tự tạo virtual threads hay backpressure không?
3. Những field nào của HTTP request phải giống nhau khi migration?
4. Khi nào nên giữ RestTemplate và không migration ngay?
5. Vì sao getForObject sang retrieve().body chưa bảo đảm parity?
6. RestClient.get().retrieve().body khác retrieve().toEntity thế nào?
7. Khi nào dùng toBodilessEntity thay JSON decoder?
8. RestTemplate.getForEntity và RestClient.toEntity giữ metadata gì?
9. Vì sao generic List<OrderDto> nên dùng ParameterizedTypeReference?
10. URI template và raw string concatenation khác gì về security/encoding?
11. DefaultUriBuilderFactory.EncodingMode có thể làm migration đổi request URI ra sao?
12. Vì sao một absolute URI từ user input có thể tạo SSRF dù client có baseUrl?
13. Accept và Content-Type khác nhau thế nào ở GET vs POST?
14. Token rotation nên nằm ở builder startup hay request-scoped provider?
15. Vì sao authorization interceptor phải theo origin?
16. RestClient.retrieve có default xử lý 4xx/5xx như thế nào?
17. RestClient.exchange khác retrieve ở status handlers ra sao?
18. DefaultStatusHandler và onStatus khác phạm vi áp dụng ra sao?
19. HTTP 503 với malformed error JSON nên được phân loại chính như thế nào?
20. Khi nào Optional.empty từ 404 là đúng contract?
21. Vì sao không được thay Apache pooled transport bằng Simple mặc định mù quáng?
22. Pool acquire timeout, connect timeout và read timeout giới hạn những giai đoạn nào?
23. Vì sao read idle timeout không tương đương overall operation deadline?
24. Custom ObjectMapper thay đổi JSON contract bằng những cách nào?
25. Jackson có thể parse {} thành DTO nhưng vẫn thiếu required fields không?
26. RestClient.create(restTemplate) giúp migration ra sao và vì sao vẫn cần parity tests?
27. Khi nào MockRestServiceServer phù hợp hơn MockWebServer?
28. Test nào phát hiện PATCH không được request factory hỗ trợ?
29. Vì sao không nên shadow một POST payment thật qua hai clients?
30. Retry-After có tự cho phép retry POST không?
31. Điều gì phân biệt HTTP 504 response với local timeout chưa có status?
32. Tại sao cần đo HTTP attempts và business logical operations riêng?
33. Vì sao canary 1% có thể chưa đủ số samples để so p99?
34. Nếu rollback, shared Apache connection pool cần được xử lý thế nào?
35. Khi nào có thể an toàn xóa RestTemplate bean cũ?

**Kết luận:** Di chuyển từ **RestTemplate sang RestClient trong ứng dụng đồng bộ** là **API migration có kiểm soát**, không phải chuyển đổi reactive hoặc thay đổi network capacity tự động. Sự thành công nằm ở việc giữ đúng **HTTP method, URI encoding, headers, authentication, status/response metadata, JSON converter, timeout, retry, connection factory và error mapping**. Dùng RestClient.create(restTemplate) hoặc Spring Boot-managed RestClient.Builder làm bước khởi đầu hợp lý, nhưng luôn kiểm chứng bằng **parity tests trên HTTP socket** và typed application outcomes. Đặt RestClient sau adapter interface, chuyển từng dependency, canary theo operation và giữ rollback/idempotency/reconciliation cho side effects. Một client mới chỉ thật sự “tương đương” khi cả **hành vi HTTP, kết quả nghiệp vụ và vận hành dưới lỗi mạng** đều được chứng minh.

### Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestTemplate, RestClient, retrieve, exchange và status handlers.
- [Spring Framework API — RestClient](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — builder, request DSL, create và response types.
- [Spring Framework API — RestTemplate](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — legacy synchronous convenience methods.
- [Spring Framework API — ClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/ClientHttpRequestFactory.html) — synchronous HTTP transport abstraction.
- [Spring Framework API — HttpComponentsClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/client/HttpComponentsClientHttpRequestFactory.html) — Apache HttpClient integration, timeout/pool configuration.
- [Spring Framework API — DefaultUriBuilderFactory](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/DefaultUriBuilderFactory.html) — URI encoding modes và template variables.
- [Spring Framework API — HttpMessageConverter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html) — request/response body conversion.
- [Spring Framework API — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — REST client tests với expected requests/responses.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — Boot-managed RestClient configuration và customizers.
- [Spring Security — OAuth2 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html) — outbound OAuth2 client configuration/token management.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) — URI syntax và percent-encoding.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, request/response headers, statuses và Retry-After.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) — validators, caching và 304 semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — application/problem+json errors.
- [Jackson Databind](https://github.com/FasterXML/jackson-databind) — ObjectMapper, JSON compatibility và typed mapping.
- [OkHttp — MockWebServer](https://square.github.io/okhttp/features/mockwebserver/) — real HTTP socket test fixtures, recorded requests và network faults.
- [Micrometer — Reference](https://docs.micrometer.io/micrometer/reference/) — metrics, observations và low-cardinality dimensions.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/) — spans, parent-child context và correlation.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — outbound origin allowlist/redirect security.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — redaction, log security và data minimization.
- [AWS Builders Library — Timeouts, retries and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — retry budgets và chống overload.
