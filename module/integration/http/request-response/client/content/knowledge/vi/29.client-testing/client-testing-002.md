# MockRestServiceServer và @RestClientTest cho Spring client phù hợp

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client đáng tin cậy phải tạo đúng URI, method, headers, body, xác thực, timeout, retry và quản lý phản hồi. Kiểm thử HTTP client không chỉ hỏi “có gọi API được không?”, mà còn phải chứng minh ứng dụng **gửi đúng request, diễn giải đúng response, xử lý lỗi nhất quán và không gọi ra Internet ngoài ý muốn**.

Bài thuộc chương **Kiểm thử client**, tập trung vào **MockRestServiceServer và @RestClientTest cho Spring client phù hợp**. Chúng ta sẽ dùng Spring Test để chặn các request của **RestClient** hoặc **RestTemplate** ở tầng request factory, dùng Spring Boot test slice **@RestClientTest** để kiểm tra một client bean cùng JSON configuration, và phân biệt các công cụ này với HTTP test server thật như MockWebServer khi cần kiểm thử TLS, connection pool, response streaming hoặc **WebClient/Reactor Netty**.

**Phạm vi phiên bản:** Các ví dụ về RestClient dùng **Spring Framework 6.1+ và Spring Boot 3.2+**; những ví dụ package import của @RestClientTest hướng tới Spring Boot **3.x**. RestTemplate/MockRestServiceServer có lịch sử hỗ trợ lâu hơn. Spring Boot 4.x có thể thay đổi package của các test auto-configurations; hãy kiểm tra phiên bản dependency thực tế và import tương ứng. Bài học không giả định những API chỉ tồn tại ở một phiên bản khác.

> **Nguyên tắc:** MockRestServiceServer mô phỏng **HTTP request/response ở client request-factory boundary**, không tạo socket hay HTTPS server thật. @RestClientTest chỉ nạp một **test slice** phục vụ HTTP client, không khởi chạy toàn bộ ứng dụng. Chọn công cụ theo câu hỏi cần chứng minh: request contract/JSON/status mapping → mock server; TLS/proxy/connect/read timeout/HTTP2 và wire behavior → local HTTP test server hoặc integration environment.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích MockRestServiceServer hoạt động ở lớp nào của Spring HTTP stack.
2. Phân biệt unit test, client slice test, HTTP-loopback test, integration test và end-to-end test.
3. Bind MockRestServiceServer vào RestClient.Builder trước khi build RestClient.
4. Bind mock server với một RestTemplate có sẵn.
5. Dùng @RestClientTest cho Spring Boot client có constructor nhận RestClient.Builder hoặc RestTemplateBuilder.
6. Viết expectations cho URL, method, query, Accept, Authorization, idempotency header và JSON body.
7. Trả về các response 2xx, 4xx, 5xx, invalid JSON và simulated I/O failure.
8. Kiểm tra số request, thứ tự kỳ vọng và ngăn lời gọi ngoài dự kiến.
9. Hiểu ranh giới giữa @RestClientTest và @WebMvcTest/@SpringBootTest.
10. Xử lý common pitfalls: tạo RestClient sai builder, requestFactory bị ghi đè, context thiếu bean và test không verify.
11. Kiểm thử @HttpExchange proxy dùng RestClientAdapter khi công nghệ phù hợp.
12. Chọn MockWebServer/WireMock hoặc custom ExchangeFunction cho WebClient.
13. Thiết kế contract tests dùng chung cho nhiều implementation adapter.
14. Phân biệt simulated IOException với timeout/TLS/socket thật và hiểu giới hạn của mock.

## 2. Bài toán minh họa: Orders API

Giả sử ứng dụng gọi Partner Orders API để tra cứu và tạo order.

**GET:**

~~~http
GET /v1/orders/A-101 HTTP/1.1
Host: orders.partner.example
Accept: application/json
Authorization: Bearer ACCESS_TOKEN
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"A-101","status":"PAID"}
~~~

**POST:**

~~~http
POST /v1/orders HTTP/1.1
Host: orders.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: idem-abc-123

{"customerId":"C-7","amount":12000}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"A-102","status":"PENDING"}
~~~

Các hành vi cần kiểm thử:

- GET tạo đúng path, method và header Accept.
- POST serialize JSON đúng field và gửi idempotency key.
- Client decode response JSON thành DTO.
- Client không coi 404, 401, 429 và 503 là 200.
- Client chỉ retry khi policy cho phép; test phải phát hiện **request count** ngoài ý muốn.
- HTTP client không kết nối tới Partner thật trong test.
- Test chạy nhanh, có kết quả lặp lại và không phụ thuộc mạng.

## 3. Bản đồ các tầng kiểm thử

Một kiến trúc có thể được nhìn theo các tầng:

~~~mermaid
flowchart TD
    A["Application service / use case"] --> B["Outbound port hoặc Spring client service"]
    B --> C["RestClient / RestTemplate / WebClient"]
    C --> D["HTTP engine / request factory / connector"]
    D --> E["TCP + TLS + HTTP wire protocol"]
    E --> F["Partner server"]
    M["MockRestServiceServer"] -. "thay response tại Spring request factory" .-> D
    S["@RestClientTest"] -. "nạp client + JSON config + mock" .-> B
    W["MockWebServer / WireMock"] -. "server HTTP thật trên loopback" .-> F
~~~

| Mức kiểm thử | Công cụ điển hình | Chứng minh tốt | Không chứng minh |
| --- | --- | --- | --- |
| Unit test use case | Fake outbound port | Nghiệp vụ, mapping error đã trừu tượng hóa | HTTP headers, serializer |
| Client request-contract test | MockRestServiceServer | URL, method, headers, JSON, status/error mapping | TCP/TLS, pool thực |
| Spring Boot client slice | @RestClientTest + MockRestServiceServer | Client bean + converter/config slice + request contract | Full app context, network |
| HTTP-loopback test | MockWebServer, WireMock | Request qua engine thật, encoding, socket behaviors phù hợp | Internet/production topology |
| Integration test | Testcontainers/staging | Proxy, TLS, token service, resilience phối hợp | Tất cả production conditions |
| End-to-end | Environment kiểm soát | Business workflow xuyên nhiều service | Khả năng cô lập nguyên nhân thấp |

Không chọn một tool duy nhất cho mọi mục tiêu. Một MockRestServiceServer test PASS không thay thế TLS hostname-verification test hoặc connection-pool saturation test.

## 4. MockRestServiceServer là gì?

`org.springframework.test.web.client.MockRestServiceServer` nằm trong **spring-test**. Nó bind vào một Spring blocking HTTP client/request factory, thay vì mở server listening socket. Khi code gửi request qua client đã bind:

1. Mock request factory nhận request.
2. Request matchers kiểm tra URL, method, headers, body.
3. Response creator trả status, headers và body mô phỏng.
4. Client thực hiện status handling, JSON decoding và mapping như bình thường ở lớp Spring.
5. `server.verify()` xác nhận các expected interactions đã được thực hiện.

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as Orders client
    participant R as RestClient
    participant M as MockRestServiceServer
    T->>M: expect(requestTo, method, headers)
    T->>M: andRespond(withSuccess JSON)
    T->>C: getOrder("A-101")
    C->>R: GET /v1/orders/A-101
    R->>M: ClientHttpRequest (mock factory)
    M-->>R: HTTP 200 + JSON body
    R-->>C: OrderPayload
    C-->>T: OrderPayload
    T->>M: verify()
~~~

**Không có thực sự kết nối tới host giả.** Vì vậy có thể dùng hostname `https://orders.test` để thể hiện URL kỳ vọng, nhưng hostname này không cần DNS resolve trong test mock.

### 4.1. Các thành phần cơ bản

Các static helpers thường dùng:

~~~java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;
~~~

Matchers:

- `requestTo(String/URI)`: URL đích.
- `method(HttpMethod.GET)`: HTTP method.
- `header(String, String...)`: giá trị header.
- `headerDoesNotExist(String)`: xác minh header không xuất hiện (tùy Spring Test version).
- `content().json(String)`: so sánh JSON request payload.
- `content().contentType(MediaType.APPLICATION_JSON)`: xác minh Content-Type.
- `jsonPath("$.field").value(...)`: kiểm tra JSON body khi cần.
- `queryParam("page","2")`: kiểm tra query parameter nếu Spring Test version hỗ trợ.

Response creators:

- `withSuccess(body, MediaType.APPLICATION_JSON)`: thường là HTTP 200.
- `withStatus(HttpStatus.CREATED)`: tuỳ chỉnh status 201.
- `withBadRequest()`: HTTP 400.
- `withUnauthorizedRequest()`: HTTP 401.
- `withServerError()`: HTTP 500.
- `withException(IOException)`: mô phỏng sự cố I/O theo mock implementation.

### 4.2. Ưu điểm

- Test thực hiện nhanh, không cần port và không phụ thuộc DNS.
- Có thể assert chính xác method/path/header/body.
- Dễ tạo response/error JSON theo từng scenario.
- Phù hợp khi code sử dụng Spring request factory phù hợp.
- Có thể dùng trong unit-style test hoặc Boot slice.

### 4.3. Giới hạn

- Không chạy TCP connect, TLS handshake hoặc hostname verification.
- Không chứng minh connection pooling, keep-alive, HTTP/2, proxy CONNECT.
- Không chứng minh real network latency, socket reset timing hay read timeout.
- Không mặc định đi qua Reactor Netty của WebClient.
- Không chứng minh authorization thực tế của partner hoặc OAuth server.
- Không thay thế test SSLContext/truststore và network behaviors bất thường.

## 5. Chọn đúng Spring client và cách bind

| Spring client | API thường dùng | MockRestServiceServer binding | Ghi chú |
| --- | --- | --- | --- |
| RestTemplate | `RestTemplate` | `bindTo(restTemplate)` | Hỗ trợ lâu đời |
| RestClient | `RestClient.Builder` | `bindTo(builder)` **trước** `build()` | Cần Spring Framework 6.1+ |
| Spring Boot RestClient bean | Builder do Boot inject | @RestClientTest auto-config mock | Boot 3.2+ |
| Spring Boot RestTemplate bean | RestTemplateBuilder do Boot inject | @RestClientTest auto-config mock | Phù hợp Boot 3.x |
| WebClient/Reactor Netty | `WebClient` | **Không dùng bindTo(RestClient.Builder)** | Dùng MockWebServer/WireMock hoặc ExchangeFunction fake |
| HTTP Interface + RestClientAdapter | `@HttpExchange`/proxy | Bind vào RestClient.Builder nền | Cần phiên bản Framework tương thích |
| Feign riêng | `@FeignClient` | Không mặc nhiên | Dùng HTTP-loopback/Feign contract testing |

### 5.1. RestTemplate, RestClient và WebClient không hoán đổi loại mock

- **RestTemplate** và **RestClient** là Spring blocking HTTP clients dựa trên request-factory abstractions.
- **WebClient** là reactive client với `ClientHttpConnector` và `ExchangeFunction`; thường dùng Reactor Netty.
- Không thể mong `MockRestServiceServer.bindTo(restTemplate)` intercept mọi WebClient request.
- Nếu ứng dụng dùng một custom HTTP engine ngoài Spring request factory, test phải chọn hook phù hợp.

## 6. Dependency phục vụ kiểm thử

Với Spring Boot 3.x:

~~~groovy
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
~~~

`spring-boot-starter-test` thông thường cung cấp `spring-test`, JUnit Jupiter, AssertJ và Jackson test tooling tương ứng Boot-managed versions. Tùy module/starter JSON, hãy kiểm tra Jackson có trên classpath.

Nếu không dùng Boot:

~~~groovy
dependencies {
    implementation("org.springframework:spring-web")
    testImplementation("org.springframework:spring-test")
    testImplementation("org.junit.jupiter:junit-jupiter")
}
~~~

Thêm Jackson và runtime dependencies phù hợp. **Dùng BOM/dependency management** để tránh Spring Framework 6.0 đi với spring-test 6.1 hoặc Boot auto-config không tương thích.

Không tự pin `spring-test` version khác Spring Framework runtime chỉ để lấy API MockRestServiceServer mới.

## 7. Ví dụ đơn giản không cần Spring Boot context

Đây là điểm khởi đầu rõ nhất để thấy thứ tự bind.

### 7.1. Tạo DTO và client

~~~java
public record OrderPayload(String id, String status) {}

public record CreateOrderCommand(String customerId, long amount) {}
~~~

Client:

~~~java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public final class PartnerOrdersClient {
    private final RestClient client;

    public PartnerOrdersClient(RestClient client) {
        this.client = client;
    }

    public OrderPayload getOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderPayload.class);
    }

    public OrderPayload createOrder(
            CreateOrderCommand command, String idempotencyKey) {

        return client.post()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(command)
                .retrieve()
                .body(OrderPayload.class);
    }
}
~~~

Ứng dụng production nên tách DTO của partner khỏi application/domain nếu các schema khác nhau; ở đây dùng DTO tối giản để tập trung vào test.

### 7.2. Bind mock trước khi build

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.test.web.client.MockRestServiceServer;

RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

// Client phải được build từ CHÍNH builder đã bind.
RestClient restClient = builder.build();

PartnerOrdersClient orders = new PartnerOrdersClient(restClient);
~~~

**Thứ tự quan trọng:**

1. Tạo builder.
2. Bind mock vào builder.
3. Build RestClient.
4. Tạo client wrapper từ RestClient đó.
5. Đăng ký expectations, gọi code, verify.

Sai:

~~~java
RestClient original = RestClient.builder()
        .baseUrl("https://orders.test")
        .build();

RestClient.Builder anotherBuilder = RestClient.builder();
MockRestServiceServer server =
        MockRestServiceServer.bindTo(anotherBuilder).build();

// original KHÔNG phải client được tạo từ anotherBuilder.
original.get().uri("/v1/orders/A-101").retrieve().body(String.class);
~~~

Nếu code dùng `RestClient.create()` hay tạo builder mới bên trong method, mock server đã bind vào builder khác có thể không bắt được request. Test khi đó có nguy cơ cố gọi mạng thật.

### 7.3. Test GET 200 và xác minh request

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerOrdersClientManualTest {

    @Test
    void getOrderSendsCorrectRequestAndDecodesJson() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.test");

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();

        PartnerOrdersClient client =
                new PartnerOrdersClient(builder.build());

        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload order = client.getOrder("A-101");

        assertNotNull(order);
        assertEquals("A-101", order.id());
        assertEquals("PAID", order.status());
        server.verify();
    }
}
~~~

Test khẳng định đồng thời:

- Client sử dụng đúng URL.
- Method là GET.
- Accept là application/json.
- Response JSON được Jackson converter decode thành record.
- Expectation thực sự đã được gọi.

Nếu status, header hoặc URL không đúng, test thất bại. Không cần khởi động Spring Boot ApplicationContext hay HTTP server.

## 8. Test POST: method, Content-Type, JSON và idempotency

Khi ứng dụng gửi command có side effect, request contract phải bao gồm header nghiệp vụ như idempotency key.

~~~java
@Test
void createOrderSendsJsonBodyAndIdempotencyKey() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.test");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    PartnerOrdersClient client =
            new PartnerOrdersClient(builder.build());

    server.expect(requestTo("https://orders.test/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentType(MediaType.APPLICATION_JSON))
            .andExpect(header("Idempotency-Key", "idem-abc-123"))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(org.springframework.http.HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderPayload created = client.createOrder(
            new CreateOrderCommand("C-7", 12000),
            "idem-abc-123");

    assertEquals("A-102", created.id());
    assertEquals("PENDING", created.status());
    server.verify();
}
~~~

`content().json(...)` hữu ích hơn so sánh nguyên String khi field order hoặc whitespace không quan trọng. Nếu API yêu cầu byte-exact body/signature canonicalization, phải thêm test riêng cho raw bytes/encoding/signature.

**Kiểm thử idempotency key chỉ chứng minh header được gửi**, không chứng minh partner thực sự deduplicate requests. Muốn chứng minh server-side semantics cần provider contract/integration test.

## 9. Status mapping và error body

Spring RestClient dùng `retrieve()` và mặc định phát exception cho các response 4xx/5xx. Nếu application có adapter chuyển status sang error taxonomy riêng, test phải assert loại lỗi **sau mapping**, không dừng ở HTTP library exception.

### 9.1. Test 404 bằng behavior mặc định

~~~java
import org.springframework.web.client.HttpClientErrorException;

@Test
void getOrderThrowsNotFoundFor404ByDefault() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://orders.test");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    PartnerOrdersClient client =
            new PartnerOrdersClient(builder.build());

    server.expect(requestTo(
                    "https://orders.test/v1/orders/MISSING"))
            .andRespond(withStatus(
                    org.springframework.http.HttpStatus.NOT_FOUND));

    assertThrows(HttpClientErrorException.NotFound.class,
            () -> client.getOrder("MISSING"));

    server.verify();
}
~~~

Nếu port contract quy định “không tìm thấy → Optional.empty()”, hãy implement mapping ở adapter và test `Optional.empty()`. Không cần để application service catch HttpClientErrorException.

### 9.2. Status 401/403, 429/503

~~~java
server.expect(requestTo("https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", "2")
                .contentType(MediaType.APPLICATION_JSON)
                .body("""
                      {"code":"RATE_LIMITED","message":"slow down"}
                      """));
~~~

Với client đơn giản dùng retrieve(), test sẽ nhận `RestClientResponseException` (subclass tùy status). Với adapter nghiệp vụ, nên map 429 thành `PartnerThrottledException` hoặc error code tương đương, giữ Retry-After như metadata được parse hợp lệ.

Response 503:

~~~java
server.expect(requestTo("https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE));
~~~

Test riêng cho 401, 403, 409, 422, 429, 500, 503 và JSON malformed theo API contract. Không chỉ test happy path.

### 9.3. Error body có thể chứa dữ liệu nhạy cảm

Nếu partner trả HTML stack trace, raw token hoặc PII trong error body, adapter không nên gắn nguyên body vào exception gửi lên controller/log. Mock test nên kiểm tra error message **không chứa** chuỗi secret giả đặt trong response.

### 9.4. Nhầm lẫn thường gặp về onStatus

Với RestClient:

- `retrieve().onStatus(...)` xử lý response status cho retrieve flow.
- `exchange((request,response) -> ...)` trao quyền xử lý status/body cho callback.
- Khi dùng exchange callback, **không giả định retrieve status handlers tự chạy**.

Với RestTemplate:

- `ResponseErrorHandler` là cơ chế xử lý lỗi khác.
- Không dùng cùng một test assertion cho hai client nếu error mapping chưa được định nghĩa thống nhất.

## 10. Mô phỏng lỗi I/O và hiểu giới hạn của nó

Spring Test có response creator mô phỏng IOException:

~~~java
import java.io.IOException;

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withException(
                new IOException("simulated transport failure")));
~~~

Sau đó gọi client và assert error được map phù hợp. Với RestClient, IOException có thể được wrap thành `ResourceAccessException` hoặc một exception của Spring tùy điểm phát sinh.

Điều quan trọng: **withException không tạo socket thật**. Nó không chứng minh:

- TLS handshake timeout.
- DNS resolution failure ở OS.
- TCP half-close/reset timing.
- Proxy CONNECT behavior.
- HTTP/2 stream cancellation.
- Connection pool starvation.
- Real read timeout khi server giữ socket mở.

Muốn kiểm thử các tình huống đó, dùng HTTP server loopback như MockWebServer với socket policies, HTTPS setup hoặc môi trường có proxy phù hợp.

### 10.1. Không test timeout bằng Thread.sleep trong mock factory

Nếu mục tiêu là client read timeout, sleep ở test thread hoặc fake code không tương đương socket read timeout. Nó có thể làm test chậm/flaky và bỏ qua HTTP engine. Với test request contract, chỉ cần mô phỏng transport error. Với network timeout, chạy engine thật tới local server có delay/suspend policy được kiểm soát.

## 11. ExpectedCount và kiểm soát số request

Một số integration có retries hoặc gọi nhiều endpoints. MockRestServiceServer cho phép chỉ định số lần kỳ vọng với `ExpectedCount`.

~~~java
import org.springframework.test.web.client.ExpectedCount;

server.expect(ExpectedCount.times(2),
                requestTo("https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

Mỗi expectation mô tả request matcher, response creator và số lần được phép/đòi hỏi. Nếu client thực hiện ít/nhiều calls hơn contract, `server.verify()` sẽ phát hiện khi expectation chưa đạt; unexpected request thường thất bại ngay lúc gửi.

### 11.1. Retry sequence có response khác nhau

Nếu lần đầu trả 503, lần hai trả 200, có thể đăng ký hai expectations theo thứ tự:

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withStatus(
                org.springframework.http.HttpStatus.SERVICE_UNAVAILABLE));

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

Đây chỉ là **mock scenario**. Client muốn PASS phải thực sự có retry policy cho GET. RestClient mặc định không tự retry ứng dụng theo mọi status. Nếu client không retry, test sẽ fail ở verify; đó là kết quả hữu ích để xác định contract.

### 11.2. Không over-specify implementation details

Test cần xác minh hành vi quan trọng, nhưng không nên quá phụ thuộc vào thứ tự header không liên quan, whitespace JSON hoặc internal method chain. Ví dụ:

- Assert Accept/Content-Type/Idempotency-Key nếu contract yêu cầu.
- Không assert toàn bộ list headers gồm User-Agent tự sinh nếu không cần.
- Không assert số lần gọi helper nội bộ chỉ vì đó là cách code đang triển khai.
- Chỉ assert thứ tự requests nếu dependency chain hoặc business contract yêu cầu.

### 11.3. Request expectation order

MockRestServiceServer mặc định dùng một expectation manager phù hợp với ordered expectations. Nếu nhiều requests độc lập có thể hoàn tất/gửi khác thứ tự, builder có tùy chọn bỏ ràng buộc thứ tự kỳ vọng:

~~~java
MockRestServiceServer server = MockRestServiceServer
        .bindTo(builder)
        .ignoreExpectOrder(true)
        .build();
~~~

Điều này **không biến mọi requests thành thread-safe integration test thực**. Với concurrency/rate/pool behavior, local server và instrumentation phù hợp đáng tin cậy hơn. `ignoreExpectOrder(true)` chỉ tác động cách mock ghép kỳ vọng.

## 12. @RestClientTest là gì?

`@RestClientTest` là test slice dành cho Spring HTTP client ở **Spring Boot**, không phải annotation của riêng Spring Framework. Nó khởi tạo một application context nhỏ chứa các bean/config liên quan tới client/JSON và mock server, thay vì toàn bộ Spring Boot application.

Ở Spring Boot 3.x, import thường dùng:

~~~java
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
~~~

Với Spring Boot 3.2+, RestClient được hỗ trợ cùng với RestTemplate cho client slice. Để kiểm tra đúng package/auto-configuration trong Boot 4.x, hãy đọc tài liệu/Javadocs theo version trong dependency tree.

### 12.1. @RestClientTest phù hợp khi

- Có một `@Component`/`@Service` HTTP client hoặc outbound adapter dùng RestClient/RestTemplate.
- Client có dependency vào JSON mapper/converter.
- Muốn Spring inject RestClient.Builder hoặc RestTemplateBuilder đúng Boot configuration.
- Muốn test bean wiring trong slice mà không chạy toàn app.
- Muốn inject MockRestServiceServer do Boot auto-configure.
- Test không cần TCP/TLS/proxy/real HTTP listener.

### 12.2. @RestClientTest không phù hợp khi

- Đang kiểm thử HTTP controller → dùng @WebMvcTest hoặc @SpringBootTest tùy mục tiêu.
- Đang kiểm thử WebClient + Reactor Netty wire behavior → MockWebServer/WireMock phù hợp hơn.
- Cần toàn bộ security chain, database, messaging và background jobs → slice thiếu các beans đó.
- Cần xác minh DNS/TLS/connection pool/HTTP2 → mock không thực hiện network.
- Client tự gọi `RestClient.create()` bên trong method, không dùng builder được Boot customizer bind.
- Muốn chứng minh OAuth token refresh/actual token endpoint → cần fake token provider hoặc integration test riêng.

### 12.3. Những thứ slice thường cung cấp

Tùy Boot version, slice thường tự cấu hình các thành phần cần thiết cho JSON serialization (khi có Jackson), RestClient.Builder/RestTemplateBuilder và MockRestServiceServer. Nó không nạp mọi `@Service`, `@Repository`, scheduled jobs hay toàn bộ configuration.

Nếu client có dependency do bạn tự định nghĩa, phải cung cấp nó qua `@Import`, `@TestConfiguration` hoặc `@MockBean` (Boot 3.x) / cơ chế mock bean tương ứng phiên bản. Không giả định test slice tự tìm mọi bean như @SpringBootTest.

## 13. Ví dụ hoàn chỉnh: @RestClientTest với RestClient.Builder

Để Boot bind mock server, client bean phải nhận builder qua DI thay vì tự tạo client mới không liên quan.

### 13.1. Client được Spring quản lý

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class OrdersRemoteClient {
    private final RestClient client;

    public OrdersRemoteClient(
            RestClient.Builder builder,
            @Value("${partner.orders.base-url}") String baseUrl) {

        this.client = builder
                .baseUrl(baseUrl)
                .build();
    }

    public OrderPayload getOrder(String id) {
        return client.get()
                .uri("/v1/orders/{id}", id)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(OrderPayload.class);
    }

    public OrderPayload create(
            CreateOrderCommand command, String idempotencyKey) {

        return client.post()
                .uri("/v1/orders")
                .accept(MediaType.APPLICATION_JSON)
                .contentType(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(command)
                .retrieve()
                .body(OrderPayload.class);
    }
}
~~~

`@Value` lấy cấu hình base URL. Trong production nên dùng configuration properties được validate và scope đúng logical downstream.

### 13.2. Test slice happy path

~~~java
import static org.assertj.core.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.client.MockRestServiceServer;

@RestClientTest(OrdersRemoteClient.class)
@TestPropertySource(properties = {
        "partner.orders.base-url=https://orders.test"
})
class OrdersRemoteClientTest {

    @Autowired
    OrdersRemoteClient orders;

    @Autowired
    MockRestServiceServer server;

    @Test
    void getOrderReturnsDecodedDto() {
        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload result = orders.getOrder("A-101");

        assertThat(result).isNotNull();
        assertThat(result.id()).isEqualTo("A-101");
        assertThat(result.status()).isEqualTo("PAID");
        server.verify();
    }
}
~~~

Đây là **client slice test**: Spring khởi tạo OrdersRemoteClient, cung cấp RestClient.Builder đã tích hợp mock server và JSON converters. Test không cần mở cổng local hay resolve orders.test.

### 13.3. Test slice POST JSON

~~~java
@Test
void createSendsJsonAndIdempotencyKey() {
    server.expect(requestTo("https://orders.test/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(content().contentType(MediaType.APPLICATION_JSON))
            .andExpect(header("Idempotency-Key", "idem-123"))
            .andExpect(content().json(
                    """
                    {"customerId":"C-7","amount":12000}
                    """))
            .andRespond(withStatus(
                    org.springframework.http.HttpStatus.CREATED)
                    .contentType(MediaType.APPLICATION_JSON)
                    .body("""
                          {"id":"A-102","status":"PENDING"}
                          """));

    OrderPayload created = orders.create(
            new CreateOrderCommand("C-7", 12000), "idem-123");

    assertThat(created.id()).isEqualTo("A-102");
    server.verify();
}
~~~

Đặt method này trong cùng test class ở mục 13.2 để dùng các imports và injected fields sẵn có. Test xác minh request contract mà không cần HTTP engine/socket thật.

### 13.4. Mỗi test cần độc lập

Mock server được test slice quản lý, nhưng không nên dựa vào state của test trước. Spring Boot test support thông thường quản lý/reset mock expectations theo lifecycle; vẫn nên viết mỗi method với expectations riêng và gọi `verify()` trong method đó.

Nếu tự tạo MockRestServiceServer để chia sẻ qua nhiều test methods, hãy tạo lại ở `@BeforeEach` hoặc gọi `reset()` phù hợp. Đừng dùng static mock server cùng expectations mutable trong parallel test suite.

## 14. @RestClientTest với RestTemplateBuilder

Một ứng dụng legacy dùng RestTemplate có thể tiếp tục dùng cùng mô hình slice.

### 14.1. Client RestTemplate

~~~java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

@Component
public final class LegacyOrdersClient {
    private final RestTemplate restTemplate;

    public LegacyOrdersClient(
            RestTemplateBuilder builder,
            @Value("${partner.orders.base-url}") String baseUrl) {

        this.restTemplate = builder
                .rootUri(baseUrl)
                .build();
    }

    public OrderPayload getOrder(String id) {
        return restTemplate.getForObject(
                "/v1/orders/{id}", OrderPayload.class, id);
    }
}
~~~

### 14.2. Slice test RestTemplate

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.client.RestClientTest;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.client.MockRestServiceServer;

@RestClientTest(LegacyOrdersClient.class)
@TestPropertySource(properties = {
        "partner.orders.base-url=https://orders.test"
})
class LegacyOrdersClientTest {

    @Autowired LegacyOrdersClient orders;
    @Autowired MockRestServiceServer server;

    @Test
    void getOrderUsesRestTemplateBuilderBoundToMock() {
        server.expect(requestTo(
                        "https://orders.test/v1/orders/A-101"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        """
                        {"id":"A-101","status":"PAID"}
                        """,
                        MediaType.APPLICATION_JSON));

        OrderPayload result = orders.getOrder("A-101");

        assertEquals("PAID", result.status());
        server.verify();
    }
}
~~~

Đối với **RestTemplate tạo sẵn** trong test thuần (không dùng @RestClientTest), dùng:

~~~java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
        MockRestServiceServer.bindTo(template).build();
~~~

Không nhầm `bindTo(RestTemplate)` với `bindTo(RestClient.Builder)`. Đặc biệt, sau khi bind không thay request factory bằng cái khác nếu muốn mock tiếp tục intercept.

## 15. Vì sao @RestClientTest có thể không intercept request?

Khi test cố gọi ra Internet thật hoặc báo “No further requests expected”, kiểm tra đường đi builder.

### 15.1. Client tự tạo builder

Sai trong client bean:

~~~java
@Component
public class BadOrdersClient {
    private final RestClient client =
            RestClient.create("https://orders.partner.example");
}
~~~

Boot slice không thể mặc định bind mock server vào một RestClient do code tự tạo mà không đi qua builder đã được customizer thiết lập.

Sửa:

~~~java
@Component
public class GoodOrdersClient {
    private final RestClient client;

    GoodOrdersClient(RestClient.Builder builder) {
        this.client = builder
                .baseUrl("https://orders.partner.example")
                .build();
    }
}
~~~

Test phải dùng host giả hoặc property override để tránh vô tình gọi service thật nếu mock wiring hỏng.

### 15.2. Request factory bị ghi đè

Nếu sau khi mock binder/customizer gắn request factory, code tiếp tục gọi:

~~~java
builder.requestFactory(customRealHttpRequestFactory);
~~~

Mock factory có thể bị thay bằng real request factory. Thứ tự configuration rất quan trọng. Trong Boot slice, hạn chế configuration tùy biến không cần thiết và xác minh client nhận builder đúng.

### 15.3. Client được build quá sớm

Nếu RestClient đã `build()` xong trước khi bind một builder khác, mock server không gắn vào client đã tồn tại. Bind trước build hoặc để Boot slice quản lý injected builder.

### 15.4. Slice không nạp bean

Nếu @RestClientTest chỉ chọn một client, collaborator như token provider/mapper custom có thể không được scan. Giải pháp:

- Dùng `@Import(MyMapper.class)` cho bean thật, nhỏ và thuần.
- Dùng `@TestConfiguration` tạo fake collaborator.
- Dùng mock bean phù hợp Boot version.
- Không nạp toàn bộ @SpringBootApplication config chỉ để test một client.

### 15.5. Tạo nhiều client từ nhiều builders

Nếu bean tạo RestClient cho Orders và Payments, @RestClientTest có thể cần quản lý nhiều mock servers tùy Boot auto-configuration/customizer. Đừng giả định một MockRestServiceServer duy nhất luôn theo dõi được mọi client builder. Với nhiều clients, tổ chức test riêng theo adapter, hoặc cấu hình mock customizer/server riêng theo client và kiểm tra behavior thật của Boot version.

## 16. @RestClientTest không phải @WebMvcTest hay @SpringBootTest

| Annotation | Mục tiêu | Có controller server MVC? | Có mock outbound HTTP client? |
| --- | --- | --- | --- |
| `@RestClientTest` | Outbound Spring blocking clients | Không | Có, theo auto-config slice |
| `@WebMvcTest` | Inbound Spring MVC/controller | MockMvc, không real server thường | Không tự động bind RestClient |
| `@WebFluxTest` | Inbound WebFlux handler/controller | Test WebFlux slice | Không mặc định mock WebClient outbound |
| `@SpringBootTest` | Toàn Spring context | Có thể có tùy webEnvironment | Chỉ khi tự cấu hình mock/HTTP server |

**Phân biệt chiều request:**

- MockMvc giả lập client gọi **vào** Spring MVC controller.
- MockRestServiceServer chặn Spring client gọi **ra** upstream.
- MockWebServer/WireMock đóng vai upstream thực trên loopback.

Nếu endpoint inbound Controller gọi OrdersGateway port, test controller bằng MockMvc + fake port; test outbound adapter riêng bằng MockRestServiceServer. Tránh gộp mọi tầng vào một test lớn trừ khi đó là integration contract quan trọng.

## 17. Kiểm thử HTTP Interface dựa trên RestClientAdapter

Spring HTTP Interface cho phép khai báo contract dạng interface:

~~~java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange("/v1/orders")
public interface OrdersHttpApi {
    @GetExchange("/{id}")
    OrderPayload findById(@PathVariable String id);
}
~~~

Ở Spring Framework 6.1+, có thể tạo proxy dựa trên RestClient:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient.Builder builder = RestClient.builder()
        .baseUrl("https://orders.test");

MockRestServiceServer server =
        MockRestServiceServer.bindTo(builder).build();

RestClient restClient = builder.build();

OrdersHttpApi api = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build()
        .createClient(OrdersHttpApi.class);
~~~

Sau đó test như mọi RestClient:

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));

OrderPayload result = api.findById("A-101");

assertEquals("A-101", result.id());
server.verify();
~~~

**Điểm chính:** Mock server gắn vào RestClient.Builder nền; HTTP Interface proxy chỉ là lớp API xây trên RestClient. Không bind mock server vào interface proxy trực tiếp.

Với WebClientAdapter/reactive HTTP Interface, chọn WebClient connector mock hoặc HTTP-loopback test, không dùng bindTo(RestClient.Builder) cho một WebClient độc lập.

## 18. WebClient: vì sao không dùng cùng recipe?

WebClient dựa trên reactive `ExchangeFunction`/`ClientHttpConnector` thay vì blocking `ClientHttpRequestFactory` của RestClient/RestTemplate.

Do đó:

- MockRestServiceServer không phải mặc định công cụ cho Reactor Netty WebClient.
- @RestClientTest thường không phải test slice thích hợp cho WebClient-only component.
- Để kiểm tra request mapping ở lớp reactive, có thể inject một fake `ExchangeFunction` (unit test).
- Để kiểm tra real HTTP client behavior, dùng MockWebServer/WireMock và URL loopback.

### 18.1. Ví dụ WebClient test với MockWebServer

~~~java
import static org.junit.jupiter.api.Assertions.*;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class ReactiveOrdersClientTest {

    @Test
    void readsOrderViaRealLocalHttpSocket() throws Exception {
        MockWebServer server = new MockWebServer();
        server.start();

        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("""
                            {"id":"A-101","status":"PAID"}
                            """));

            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            StepVerifier.create(
                    client.get()
                            .uri("/v1/orders/A-101")
                            .retrieve()
                            .bodyToMono(OrderPayload.class))
                    .assertNext(order ->
                            assertEquals("PAID", order.status()))
                    .verifyComplete();

            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
~~~

Cần dependencies tương ứng `spring-webflux`, `reactor-test` và `mockwebserver`. Với WebClient Reactor Netty, test này đi qua TCP/HTTP loopback thật nhưng không tự kiểm chứng TLS nếu server chỉ HTTP. Để test HTTPS, cấu hình certificate test và truststore tương ứng.

### 18.2. Fake ExchangeFunction khi chỉ test mapping

Có thể tạo:

~~~java
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import reactor.core.publisher.Mono;

ExchangeFunction fakeExchange = request -> {
    // Kiểm tra request.method(), request.url(), request.headers().
    return Mono.just(
            ClientResponse.create(
                    org.springframework.http.HttpStatus.OK)
                    .header("Content-Type", "application/json")
                    .body("""
                          {"id":"A-101","status":"PAID"}
                          """)
                    .build());
};

WebClient client = WebClient.builder()
        .exchangeFunction(fakeExchange)
        .build();
~~~

Đây là unit-style fake không tạo socket; nó có thể kiểm tra request mapping và response decoding ở WebClient level. Khi cần network/TLS/pool/streaming behavior, dùng loopback test.

## 19. Test OAuth, Authorization và credential forwarding

HTTP client đáng tin cậy cần xác minh không làm lộ credential.

### 19.1. Test Authorization header đúng nơi

Khi dùng token provider giả:

~~~java
String fakeToken = "test-token-not-real";

server.expect(requestTo(
                "https://orders.test/v1/orders/A-101"))
        .andExpect(header(
                org.springframework.http.HttpHeaders.AUTHORIZATION,
                "Bearer " + fakeToken))
        .andRespond(withSuccess(
                """
                {"id":"A-101","status":"PAID"}
                """,
                MediaType.APPLICATION_JSON));
~~~

Code client phải cấu hình auth để gửi header trước khi test này có thể PASS. Không dùng token thật trong source hoặc CI logs.

### 19.2. Test không forward token tới host ngoài

Một response có redirect hoặc absolute next-link có thể trỏ tới host khác. MockRestServiceServer có thể assert client **không gửi** request ngoài expected URL, nhưng không kiểm tra DNS/redirect thực của underlying engine.

Với redirect forwarding/security behavior, dùng MockWebServer với hai upstream loopback servers và cấu hình follow redirects có kiểm soát. Kiểm tra Authorization không bị chuyển sai destination.

### 19.3. Test client credentials token flow riêng

Nếu client gọi token endpoint trước khi gọi Orders API, test cần phân biệt hai dependencies:

- OAuth token provider/client.
- Orders business API.

Tốt nhất fake token provider cho Orders adapter test; kiểm thử token refresh/caching riêng. Không tạo một mock server chung rồi vô tình coi response token là response Orders.

## 20. Mock server expectations cho pagination và retry

Các client có nhiều page requests cần kiểm tra thứ tự/giới hạn theo contract.

### 20.1. Cursor chain

~~~java
server.expect(requestTo(
                "https://orders.test/v1/orders?limit=2"))
        .andRespond(withSuccess(
                """
                {"items":[{"id":"A-1"}],"nextCursor":"cursor-X"}
                """,
                MediaType.APPLICATION_JSON));

server.expect(requestTo(
                "https://orders.test/v1/orders?limit=2&cursor=cursor-X"))
        .andRespond(withSuccess(
                """
                {"items":[{"id":"A-2"}],"nextCursor":null}
                """,
                MediaType.APPLICATION_JSON));
~~~

Test phải assert client dùng nextCursor từ response trước, dừng khi null và không gửi request thứ ba. Đừng mặc định page count nếu API cursor opaque.

### 20.2. Concurrency và ordering

MockRestServiceServer có thể so sánh số requests, nhưng không phải công cụ đáng tin cậy để đo peak active TCP requests hoặc connection pool. Dùng MockWebServer custom Dispatcher/latches hoặc local HTTP server có instrumentation để test:

- concurrency <= configured maximum;
- không schedule vô hạn pages;
- response hoàn thành đảo thứ tự;
- cancellation/timeout thật;
- pool pending và connection reuse.

## 21. Mock vs fake vs stub vs contract test

Các khái niệm thường bị dùng lẫn:

| Tên | Ý nghĩa trong bài | Ví dụ |
| --- | --- | --- |
| Fake | Implementation đơn giản thay hệ thống ngoài | In-memory OrdersGateway |
| Stub | Trả dữ liệu định trước | MockRestServiceServer withSuccess JSON |
| Mock/expectation | Xác minh tương tác đúng | requestTo, method, header, verify |
| Contract test | Chứng minh cả request và cách hiểu response theo hợp đồng | Adapter tests cho 2xx/4xx/5xx |
| Integration test | Kiểm tra nhiều thành phần thực cùng hoạt động | RestClient + real HTTP socket + TLS |
| End-to-end test | Workflow hoàn chỉnh trên môi trường có kiểm soát | User action → service → partner sandbox |

Một MockRestServiceServer test có thể vừa stub response vừa assert request. Điều đó **không chứng minh** upstream production tuân thủ contract; cần provider API contract/Pact hoặc staging verification nếu partnership yêu cầu.

## 22. Cấu trúc bộ kiểm thử đề xuất

Trong dự án lớn, tách test theo mục đích:

~~~text
src/test/java/com/example/orders/
├── application/
│   └── ApproveOrderServiceTest.java
│       # Fake OrdersGateway, không Spring HTTP
├── adapter/out/partner/
│   ├── OrdersRemoteClientTest.java
│   │   # @RestClientTest + MockRestServiceServer
│   ├── RestClientOrdersAdapterTest.java
│   │   # Bind mock vào RestClient.Builder thủ công
│   ├── JdkOrdersAdapterTest.java
│   │   # MockWebServer: JDK client không dùng Spring request factory
│   └── WebClientOrdersAdapterTest.java
│       # MockWebServer + StepVerifier
└── integration/
    ├── PartnerTlsIntegrationTest.java
    │   # HTTPS loopback: CA, SAN, hostname verification
    └── PartnerResilienceIntegrationTest.java
        # Timeout, retry, pool, proxy/cancellation
~~~

Lựa chọn tool theo **transport thực sự đang dùng**. Nếu adapter là JDK HttpClient, MockRestServiceServer sẽ không bắt được request của JDK client. Nếu adapter là RestClient với Apache HC5 request factory, binding MockRestServiceServer thay request factory trong test và không đi qua pool thực của Apache.

## 23. Quy tắc quản lý lifecycle trong test

- Khởi tạo expectations trước khi gọi client.
- Gọi `verify()` sau khi action hoàn tất.
- Tạo mock server/client mới cho mỗi test method khi test thuần.
- Không chia sẻ mutable expectations giữa parallel tests.
- Nếu client có async/reactive execution, chờ publisher/future complete trước khi verify.
- Với MockWebServer, `shutdown()` trong finally/afterEach.
- Không dùng network/public domains thật để kiểm thử request mapping.
- Giữ fake credentials rõ ràng và không log payload nhạy cảm.
- Với error mapping, assert exception type và thông tin an toàn, không phụ thuộc vào stack trace formatting.
- Với retry, assert số attempts và không bỏ qua deadline/backoff policy.
- Nếu dùng response creator tùy biến, không tái sử dụng mutable response state gây phụ thuộc test order.

### 23.1. Thận trọng với test chạy song song

MockRestServiceServer quản lý expectations/state. Khi nhiều test methods chạy song song và dùng cùng một mock instance, request từ test A có thể match expectation test B hoặc gây “No further requests expected”. Dùng isolated clients/context hoặc tắt parallel cho nhóm đó.

### 23.2. Kiểm tra @RestClientTest context caching

Spring Test có thể cache ApplicationContext giữa test classes có cấu hình tương đồng. Đừng đặt mutable static state/expectations ở bean singleton không reset. Cách đơn giản là mỗi method khai báo expectations riêng, dùng @RestClientTest slice và test support quản lý server. Chỉ dùng `@DirtiesContext` khi thực sự thay đổi context state khó reset; lạm dụng nó làm test chậm.

## 24. Những lỗi kiểm thử thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Test cố kết nối orders.partner.example thật | Client không dùng builder đã bind | Inject RestClient.Builder, bind trước build |
| No further requests expected | Code gửi nhiều request hơn expectations | Kiểm tra retry, redirect, token call, pagination |
| Expected URL khác actual URL | baseUrl/path/query encoding khác | Assert raw path/query theo contract |
| Header mismatch | Accept/Authorization/Idempotency-Key sai | Kiểm tra interceptor, header scope |
| JSON body mismatch | Field name/encoding/converter khác | Test DTO serializer và content().json |
| 404 bị map thành 500 | Error mapping không phân biệt status | Test port outcome rõ |
| @RestClientTest báo thiếu bean | Slice chỉ load selected beans | @Import/@TestConfiguration/mock collaborator |
| MockRestServiceServer không bắt WebClient | Khác transport abstraction | Dùng ExchangeFunction fake/MockWebServer |
| MockRestServiceServer không bắt JDK HttpClient | Không phải Spring ClientHttpRequestFactory | Dùng MockWebServer |
| Test timeout PASS nhưng production vẫn lỗi | withException không là real timeout | Test socket behavior qua local server |
| Runtime SSLContext behavior không được test | Mock không chạy TLS | HTTPS loopback + test CA |
| CI flaky khi chạy parallel | Shared mock expectations/context | Isolate mock per test |
| Test quá chậm | Nạp full application context không cần | Dùng @RestClientTest hoặc test thuần |
| Test response không parse | JSON converter/classpath thiếu | Kiểm tra Jackson/dependencies |
| Retry tests không xác định | Không kiểm soát backoff/scheduler | Inject retry policy/clock, assert attempts |

## 25. Checklist production-ready testing

- [ ] Xác định HTTP client thật: RestTemplate, RestClient, WebClient, JDK, Feign hay Apache.
- [ ] Chỉ dùng MockRestServiceServer khi request đi qua Spring request factory phù hợp.
- [ ] Với RestClient, bind mock vào đúng builder **trước** khi build.
- [ ] Với RestTemplate, bind vào đúng RestTemplate instance.
- [ ] @RestClientTest chọn đúng client bean và dùng auto-configured builder.
- [ ] Không gọi RestClient.create/new builder rời rạc trong code được slice test.
- [ ] Có test GET URL, method, Accept và response decoding.
- [ ] Có test POST body JSON, Content-Type và Idempotency-Key.
- [ ] Có test status 200/201/204/404/401/403/409/422/429/503 theo contract.
- [ ] Có test invalid JSON/schema và missing required fields.
- [ ] Có test transport IOException mapping và outcome unknown cho side-effect calls.
- [ ] Có test retry count, bounded attempts và no-retry cases.
- [ ] Có test authentication header đúng scope, không log token.
- [ ] Có test path/query encoding, pagination cursor và redirect policy phù hợp.
- [ ] Gọi server.verify() sau khi action hoàn tất.
- [ ] Không reuse mutable mock expectations giữa tests.
- [ ] Đã hiểu MockRestServiceServer không chạy TCP/TLS/proxy/HTTP2/pool.
- [ ] Có MockWebServer/WireMock test cho network, TLS, timeout, streaming/cancellation nếu cần.
- [ ] Có unit tests bằng fake outbound port để business logic không phụ thuộc HTTP.
- [ ] Có adapter contract tests chung nếu đang thay RestClient bằng JDK/WebClient.
- [ ] Môi trường CI không cần gọi public partner endpoint cho request-contract tests.
- [ ] Kết quả test độc lập, không phụ thuộc thời gian/ngẫu nhiên/network công cộng.

## 26. Bài tập thực hành tổng hợp

Xây một Orders integration client cho upstream giả `https://orders.test`. Client có GET theo ID và POST tạo order; cần lỗi ứng dụng ổn định và idempotency key.

1. Tạo RestClient.Builder, bind MockRestServiceServer rồi build client.
2. Viết test GET 200 xác minh URL, method, Accept và DTO decoding.
3. Viết test POST 201 kiểm tra Content-Type, JSON body và idempotency key.
4. Tạo test 404 và quyết định nên trả Optional.empty() hay domain not-found exception theo port contract.
5. Tạo test 401/403, bảo đảm không được biến thành retryable unavailable.
6. Tạo test 429 với Retry-After số giây; kiểm tra mapping/metadata.
7. Tạo test 503 rồi 200 cho GET có bounded retry; assert request count.
8. Kiểm tra POST timeout/outcome unknown không tự retry nếu partner không hỗ trợ idempotency.
9. Mô phỏng malformed JSON 200; assert protocol/decoding error.
10. Chuyển client thành @Component nhận RestClient.Builder và base URL từ properties.
11. Viết @RestClientTest slice tự inject client và MockRestServiceServer.
12. Thử thay bằng RestClient.create() trong bean; quan sát vì sao mock binding có thể thất bại và sửa lại.
13. Tạo legacy RestTemplate client dùng RestTemplateBuilder; viết @RestClientTest tương ứng.
14. Tạo HTTP Interface proxy qua RestClientAdapter; bind mock vào builder nền và test @GetExchange.
15. Tạo WebClient client và MockWebServer test, verifyComplete bằng StepVerifier.
16. Mô phỏng socket delay/disconnect bằng MockWebServer, so sánh với withException.
17. Tạo HTTPS MockWebServer với test CA/SAN và xác minh hostname verification còn bật.
18. Viết fake OrdersGateway cho application service test; không dùng Spring HTTP trong business test.
19. Viết chung contract tests cho RestClient adapter và JDK HttpClient adapter; so sánh error mapping.
20. Viết bảng test coverage mô tả câu hỏi nào cần mock, câu hỏi nào cần socket/TLS integration test.

### Câu hỏi tự kiểm tra

**1.** MockRestServiceServer có mở HTTP socket thật không?  
**Đáp án:** Không. Nó cung cấp mock request factory/response tại Spring client boundary.

**2.** Với RestClient nên bind MockRestServiceServer vào đâu?  
**Đáp án:** Vào RestClient.Builder dùng để build chính RestClient được test, và bind trước build.

**3.** Với RestTemplate bind vào đâu?  
**Đáp án:** Vào chính RestTemplate instance đi qua Spring ClientHttpRequestFactory.

**4.** @RestClientTest khác @SpringBootTest ra sao?  
**Đáp án:** @RestClientTest chỉ load client/JSON/mock HTTP slice thay vì toàn application context.

**5.** @RestClientTest có tự mock mọi WebClient không?  
**Đáp án:** Không. WebClient dùng reactive connector; nên dùng ExchangeFunction fake hoặc MockWebServer.

**6.** Tại sao phải gọi server.verify()?  
**Đáp án:** Để xác minh expectations đã được thỏa mãn, đặc biệt số calls dự kiến.

**7.** withException(IOException) có chứng minh real TLS timeout không?  
**Đáp án:** Không. Đó là simulated I/O failure, không có real socket/TLS handshake.

**8.** Có nên so sánh raw JSON string khi field order không quan trọng?  
**Đáp án:** Không cần. content().json(...) giúp so sánh JSON theo cấu trúc phù hợp.

**9.** Nếu client dùng RestClient.create() thay vì Boot injected builder, @RestClientTest có thể lỗi thế nào?  
**Đáp án:** Mock server không bắt được request và client có thể cố gọi mạng thật.

**10.** Khi nào dùng MockWebServer thay MockRestServiceServer?  
**Đáp án:** Khi cần HTTP engine/socket thật, WebClient, TLS, proxy, connection pool, streaming, cancellation hoặc network timing.

> **Ghi nhớ:** `MockRestServiceServer` kiểm thử **request/response contract** của Spring RestClient/RestTemplate; `@RestClientTest` cung cấp Boot slice cho client và JSON configuration. Bind đúng builder/instance, xác minh method/URL/headers/JSON/status và luôn gọi `verify()`. Để kiểm tra **WebClient, TLS, proxy, timeout, pooling hoặc HTTP streaming**, dùng local HTTP server với transport thực và kiểm thử bổ sung ở tầng tích hợp.
