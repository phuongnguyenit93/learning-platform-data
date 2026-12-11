# WireMock hoặc MockWebServer để giả lập máy chủ đích

## 1. Vì sao cần giả lập máy chủ đích khi kiểm thử HTTP client?

Trong chương **Kiểm thử client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, mục tiêu là thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: dựng URI, header, method và body; đọc response; xác thực; quản lý timeout, retry, connection pool và xử lý lỗi mạng bất thường.

Một HTTP client không chỉ cần kiểm thử rằng “gọi method thì nhận được object”. Nó còn phải gửi đúng request tới đúng origin, dùng đúng HTTP method, path/query/header/body, đọc đúng status và schema, xử lý response lỗi, timeout, redirects, connection reset, rate limits và các tình huống bất thường khác.

Gọi trực tiếp API production trong unit test là lựa chọn không tốt:

- Test phụ thuộc internet, DNS, VPN, credentials, quota và trạng thái của nhà cung cấp.
- Một thay đổi dữ liệu bên ngoài có thể làm test lúc pass lúc fail.
- Không thể chủ động yêu cầu upstream trả 429, delay headers, gửi JSON lỗi hoặc ngắt connection giữa body.
- Test có thể tạo side effects thật như thanh toán, tạo đơn hoặc gửi email.
- CI không nên cần API keys/certificates production để chạy bộ test cơ bản.
- Khi lỗi xảy ra, khó xác định bug nằm ở client hay hệ thống bên ngoài.

**WireMock** và **MockWebServer** là hai công cụ phổ biến để chạy một máy chủ HTTP giả ngay trong test. Test client thật gửi request tới server cục bộ, server trả response do test định nghĩa và ghi nhận requests đã nhận.

### 1.1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn WireMock hay MockWebServer dựa trên nhu cầu test.
2. Khởi chạy server với dynamic port, không hardcode port dễ xung đột.
3. Stub response theo method, path, query, headers và body.
4. Verify client đã gửi đúng request và số lần gọi.
5. Mô phỏng response 2xx/4xx/5xx, malformed JSON, delay headers/body, connection reset và redirect.
6. Kiểm tra timeout, retry, idempotency, authentication và pagination.
7. Dùng cùng local server để test JDK HttpClient, Spring RestClient và WebClient.
8. Quản lý lifecycle/reset server, request journal, scenario state và test isolation.
9. Phân biệt unit tests, HTTP adapter tests, contract tests và integration tests.
10. Thiết kế test ổn định, chạy được trên CI mà không gọi upstream thật.

### 1.2. Sơ đồ test

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant C as HTTP client under test
    participant M as WireMock / MockWebServer
    T->>M: Start server on dynamic port
    T->>C: Inject base URL from test server
    T->>C: Call real client method
    C->>M: HTTP request over local socket
    M-->>C: Stubbed status, headers and body
    C-->>T: Typed result or exception
    T->>M: Verify received request and count
    T->>M: Stop server / release resources
~~~

Đây là test có **HTTP transport thật** ở phía client. Server được giả lập; client không bị mock tại method boundary. Vì vậy test có thể phát hiện lỗi URI encoding, header, serialization, deserialization và một số behavior mạng thực tế.

## 2. WireMock và MockWebServer khác nhau thế nào?

Cả hai đều giả lập HTTP server, nhưng cách tổ chức và điểm mạnh hơi khác nhau.

| Tiêu chí | WireMock | MockWebServer |
| --- | --- | --- |
| Mô hình | Stub server với DSL request matching/response rules | Server nhẹ với queue các MockResponse |
| Khởi đầu | Khai báo điều kiện request và response | Enqueue response theo thứ tự request |
| Matching | Method, URL, query, headers, body, JSONPath, XPath, regex, custom matchers | Thường enqueue response; có thể lấy RecordedRequest để assert |
| Verify | DSL verify và request journal | Đọc RecordedRequest và kiểm tra thủ công |
| Stateful flows | Scenarios, state transitions | Enqueue chuỗi responses hoặc tự quản lý state |
| Fault simulation | Fixed/random delay, faults, scenarios, proxy features tùy edition/version | Delays, socket policies, throttling, disconnect |
| Proxy/recording | Có các tính năng proxy/recording/stubbing nâng cao | Tập trung vào test client và request capture |
| Phù hợp | API có nhiều rules, nhiều request shapes, contract-like stubs | Test client gọn, queue response và kiểm tra request đã gửi |
| Chi phí setup | DSL nhiều tính năng hơn, cấu hình server | Nhẹ và đơn giản |

### 2.1. Khi nên chọn WireMock

WireMock phù hợp khi:

- Nhiều tests cần stub theo request matching phức tạp.
- Cần verify rằng query parameters hoặc JSON fields có giá trị cụ thể.
- Cần quản lý các trạng thái API qua nhiều requests, ví dụ lần đầu 503 rồi lần sau 200.
- Cần request journal, scenarios, fixed/random delays hoặc fault responses.
- Nhiều team muốn chia sẻ stub definitions hoặc dùng standalone server.

### 2.2. Khi nên chọn MockWebServer

MockWebServer phù hợp khi:

- Muốn một server nhỏ, start trong test và tự cấp dynamic port.
- Test một client gửi request rồi nhận response theo thứ tự enqueue.
- Cần inspect raw request line, headers, body và sequence.
- Cần simulate delay, throttle, disconnect hoặc no-response.
- Muốn test JDK/Spring/OkHttp/Apache client mà không cần một stub DSL lớn.

### 2.3. Không cần dùng cả hai trong cùng một test

Hai công cụ giải quyết phần lớn cùng một bài toán. Chọn một theo style của dự án. Có thể một repository dùng WireMock cho API contract stubs và MockWebServer cho tests về streaming/connection behavior nếu có lý do rõ; đừng thêm cả hai chỉ để viết hai lần cùng một happy-path test.

## 3. Test phải dùng client thật và server giả

Một unit test thuần có thể mock port:

~~~java
when(catalogPort.getProduct(any()))
        .thenReturn(product);
~~~

Điều này hữu ích để test business orchestration, nhưng **không kiểm tra HTTP protocol**. Nó không thể phát hiện client gửi sai path, thiếu Authorization header, serialize sai JSON hoặc không đóng body.

Với WireMock/MockWebServer:

~~~text
Test
  -> real CatalogHttpAdapter
      -> real RestClient / WebClient / JDK HttpClient
          -> local HTTP server (fake upstream)
              -> deterministic stub response
~~~

### 3.1. Ranh giới test

| Loại test | Mock/fake ở đâu? | Điều cần chứng minh |
| --- | --- | --- |
| Domain unit | Fake application ports | Business rules |
| Application unit | Fake downstream ports | Thứ tự orchestration, fallback, idempotency |
| HTTP adapter test | Fake server, real HTTP client | Method/path/header/body/status/DTO mapping |
| Transport integration | Fake server/network fixture | Timeout, redirects, pooling, TLS, reset, cancellation |
| Provider contract test | Provider/consumer contract artifacts | Schema/semantics tương thích |
| End-to-end test | Staging services hoặc environment riêng | Wiring và deployment behavior |

WireMock/MockWebServer **không thay thế** test domain và không chứng minh upstream thật đang hoạt động đúng. Chúng kiểm tra hành vi client đối với các HTTP exchanges được định nghĩa.

## 4. Dependencies: chọn version theo project

Ví dụ Gradle dùng Java 17+ và JUnit 5. Version là ví dụ; nên dùng version đã được quản lý bởi version catalog/BOM của dự án.

### 4.1. WireMock 3.x

~~~kotlin
dependencies {
    testImplementation("org.wiremock:wiremock:3.13.2")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

Artifact/class packages của WireMock đã thay đổi giữa các major versions. Với WireMock 3.x, JUnit 5 extension có package `org.wiremock.junit5.WireMockExtension`; DSL classes vẫn dùng package `com.github.tomakehurst.wiremock.client`. Kiểm docs đúng minor/version khi chọn dependency.

### 4.2. MockWebServer 4.x

~~~kotlin
dependencies {
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.4")
}
~~~

MockWebServer 4.x dùng package `okhttp3.mockwebserver`. MockWebServer 5.x có package/API thay đổi (ví dụ package `mockwebserver3` trong dòng mới); không trộn code 4.x với dependency 5.x.

### 4.3. Spring test dependencies

~~~kotlin
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.wiremock:wiremock:3.13.2")
    // Hoặc:
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

Không nhất thiết dùng `@SpringBootTest` cho mọi adapter test. Có thể instantiate adapter và RestClient/WebClient trực tiếp để test nhanh, rồi thêm một số Spring context tests để kiểm wiring/configuration.

## 5. WireMock JUnit 5: khởi chạy server trên dynamic port

Không hardcode `localhost:8089` trong tests. Hai test suites chạy song song có thể tranh port; máy dev hoặc CI cũng có thể đã dùng port đó.

### 5.1. Extension với dynamic port

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.RegisterExtension;
import org.wiremock.junit5.WireMockExtension;

import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;

class CatalogWireMockTest {

    @RegisterExtension
    static WireMockExtension wireMock =
            WireMockExtension.newInstance()
                    .options(wireMockConfig().dynamicPort())
                    .build();

    @Test
    void serverHasDynamicBaseUrl() {
        String baseUrl = "http://localhost:" + wireMock.port();

        // Cấp baseUrl này cho HTTP client đang test.
        // Không hardcode port.
        org.junit.jupiter.api.Assertions.assertTrue(
                baseUrl.startsWith("http://"));
    }
}
~~~

Một extension static thường tạo một server cho class; method-level lifecycle tùy extension configuration. Nếu test cần HTTPS, thêm cấu hình dynamic HTTPS port và trust fixture. Nếu cần nhiều independent servers, tạo extension/fixtures riêng và bảo đảm chúng được đóng sau test.

### 5.2. Reset mappings và request journal

WireMock JUnit Jupiter extension mặc định reset stubs và request journal trước mỗi test method. Nếu đổi hành vi reset, hãy cấu hình rõ theo version. Với standalone server, có thể gọi:

~~~java
wireMockServer.resetAll();
~~~

`resetAll()` xóa stubs và request journal; nếu chỉ muốn xóa requests đã ghi mà giữ mappings, dùng API reset journal phù hợp version. Không để test trước tạo scenario state hoặc stub ảnh hưởng test sau.

### 5.3. Base URL đi vào configuration test

~~~java
RestClient client = RestClient.builder()
        .baseUrl("http://localhost:" + wireMock.port())
        .build();
~~~

Trong Spring Boot context test, dùng dynamic property source để inject URL được tạo từ `http://localhost:` và `wireMock.port()` vào property của upstream; không chỉnh file application-prod.yml hoặc thay config production chỉ để test.

## 6. WireMock: stub request bằng DSL

WireMock mô tả quy tắc: khi request khớp method/path/header/body, trả response đã cấu hình. Test vì vậy xác minh được cả dữ liệu trả về lẫn **request client thực sự gửi**.

### 6.1. Stub GET JSON và verify request

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;

@Test
void returnsCatalogProduct() {
    wireMock.stubFor(get(urlPathEqualTo("/v1/products/SKU-17"))
            .withHeader("Accept", containing("application/json"))
            .willReturn(aResponse()
                    .withStatus(200)
                    .withHeader("Content-Type", "application/json")
                    .withBody("""
                            {"sku":"SKU-17",
                             "price_minor":125000,
                             "currency_code":"VND"}
                            """)));

    Product product = catalog.getProduct(new ProductId("SKU-17"));

    assertEquals("SKU-17", product.id().value());
    assertEquals(125000, product.unitPrice().minorUnits());
    wireMock.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/products/SKU-17")));
}
~~~

`urlEqualTo(...)` so cả URL/query; `urlPathEqualTo(...)` so path, còn query có thể kiểm bằng `withQueryParam(...)`. Chọn matcher theo API contract để test không bỏ qua query sai.

### 6.2. Query parameters và JSON body

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/quotes"))
        .withQueryParam("sku", equalTo("SKU-17"))
        .withQueryParam("quantity", equalTo("2"))
        .willReturn(okJson("""
                {"amountMinor":20000,"currency":"VND"}
                """)));

wireMock.stubFor(post(urlPathEqualTo("/v1/payments"))
        .withHeader("Content-Type", containing("application/json"))
        .withRequestBody(matchingJsonPath(
                "$.orderId", equalTo("order-17")))
        .withRequestBody(matchingJsonPath(
                "$.amount.minorUnits", equalTo("145000")))
        .willReturn(created().withBody("""
                {"paymentId":"pay-17","status":"AUTHORIZED"}
                """)));
~~~

JSONPath matcher kiểm cấu trúc mà không phụ thuộc whitespace/thứ tự object keys. Nếu dùng equality toàn JSON, quyết định rõ array order và extra fields có thuộc contract không. Test URI encoding với reserved characters, Unicode và dấu cách.

### 6.3. Authentication header

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/profile"))
        .withHeader("Authorization",
                equalTo("Bearer test-token"))
        .willReturn(okJson("""
                {"id":"user-17","active":true}
                """)));
~~~

Chỉ dùng token giả trong test. Không đưa credentials production vào fixtures, test reports hoặc CI logs. Có thể chỉ kiểm Bearer scheme nếu test không cần xác minh chính xác token.

### 6.4. Verify request count

~~~java
wireMock.verify(1, postRequestedFor(
        urlPathEqualTo("/v1/payments")));
wireMock.verify(0, postRequestedFor(
        urlPathEqualTo("/v1/payments"))
        .withRequestBody(matchingJsonPath(
                "$.orderId", equalTo("wrong-order"))));
~~~

WireMock cần request journal để verify. Nếu journal bị tắt hoặc reset giữa test, verify không còn bằng chứng. Luôn assert typed result/exception bên cạnh số requests.

## 7. MockWebServer: enqueue response và inspect request

MockWebServer sử dụng queue responses: request đầu nhận response đầu, request thứ hai nhận response kế tiếp. Sau đó lấy `RecordedRequest` để xác minh method/path/headers/body.

### 7.1. Fixture JUnit 5

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;

class CatalogMockWebServerTest {
    private MockWebServer server;
    private CatalogHttpAdapter catalog;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();

        var client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        catalog = new CatalogHttpAdapter(
                client, new ObjectMapper());
    }

    @AfterEach
    void tearDown() throws Exception {
        server.shutdown();
    }
}
~~~

Dùng dynamic port từ `server.url("/")`. Không share cùng một server mutable giữa tests chạy song song nếu chưa có isolation. Adapter/DTO trong snippet là types của ứng dụng minh họa.

## 8. Mô phỏng lỗi mạng bằng WireMock

Một fake server tốt phải mô phỏng được lỗi transport/protocol, không chỉ trả JSON thành công.

### 8.1. Fixed delay và random delay

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/slow"))
        .willReturn(aResponse()
                .withStatus(200)
                .withFixedDelay(700)
                .withBody("{\"ok\":true}")));

wireMock.stubFor(get(urlPathEqualTo("/v1/jitter"))
        .willReturn(aResponse()
                .withStatus(200)
                .withUniformRandomDelay(100, 900)
                .withBody("{\"ok\":true}")));
~~~

Fixed delay phù hợp kiểm timeout với ngưỡng rõ. Random delay hữu ích cho resilience/soak tests nhưng dễ gây flaky nếu dùng trong unit test bình thường. Đặt random/fault tests ở suite riêng, giới hạn rõ và assert theo outcome, không assert một millisecond tuyệt đối.

### 8.2. Connection faults

WireMock có các fault modes tùy version như empty response, malformed response chunk, connection reset và random data then close. Ví dụ:

~~~java
import com.github.tomakehurst.wiremock.http.Fault;

wireMock.stubFor(get(urlPathEqualTo("/v1/reset"))
        .willReturn(aResponse()
                .withFault(Fault.CONNECTION_RESET_BY_PEER)));
~~~

Fault injection không nhất thiết tương đương chính xác một router/firewall thật; test cần assert client phân loại transport failure và release resources. WireMock lưu ý `CONNECTION_RESET_BY_PEER` có thể không ổn định trên Windows và đôi khi khiến connection treo thay vì reset. Khi CI chạy Windows, ưu tiên `EMPTY_RESPONSE`/`MALFORMED_RESPONSE_CHUNK` hoặc chạy reset test riêng trong môi trường phù hợp. Kiểm enum/API theo WireMock version vì fault support có thể thay đổi.

### 8.3. Header/body response không hợp lệ

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/html-error"))
        .willReturn(aResponse()
                .withStatus(502)
                .withHeader("Content-Type", "text/html")
                .withBody("<html>gateway error</html>")));

wireMock.stubFor(get(urlPathEqualTo("/v1/bad-json"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("{ invalid json")));

wireMock.stubFor(get(urlPathEqualTo("/v1/oversized"))
        .willReturn(aResponse()
                .withStatus(200)
                .withHeader("Content-Type", "application/json")
                .withBody("x".repeat(1024 * 1024)));
~~~

Test đảm bảo client giới hạn response bytes, không deserialize body không hợp lệ thành DTO mặc định, và giữ status/route/correlation metadata an toàn.

### 8.4. Redirect

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/redirect"))
        .willReturn(temporaryRedirect(
                "https://other.example/private")));
~~~

Với test security, cấu hình client không follow redirects hoặc kiểm origin allowlist. Verify server đích không nhận Authorization/Cookie ngoài ý muốn. WireMock local HTTP server không thể một mình chứng minh mọi behavior TLS/redirect của production connector; dùng local HTTPS fixture và chính transport production cho case quan trọng.

## 9. MockWebServer: delays, throttling và socket policies

MockWebServer 4.x cung cấp các knobs để mô phỏng tình huống network:

~~~java
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.SocketPolicy;

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(500, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBodyDelay(500, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

server.enqueue(new MockResponse()
        .setResponseCode(200)
        .throttleBody(128, 100, TimeUnit.MILLISECONDS)
        .setBody("a large response"));

server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));
~~~

API/SocketPolicy names thay đổi theo MockWebServer major version. Kiểm Javadoc đúng version. Một số policy có thể không tương thích với TLS, HTTP/2 hoặc body framing cụ thể.

### 9.1. Headers delay khác body delay

- `setHeadersDelay(...)` giữ response headers lại; client có thể timeout trước khi biết status.
- `setBodyDelay(...)` gửi headers trước rồi mới gửi body; client có thể biết HTTP 200 nhưng body vẫn chậm.
- `throttleBody(...)` giới hạn tốc độ phát body.
- `SocketPolicy.DISCONNECT_AFTER_REQUEST` đóng socket sau khi nhận request; có thể tạo lỗi trước response.

### 9.2. Disconnect giữa body

Dùng policy phù hợp version (ví dụ disconnect during response body) hoặc một response body được stream/close có kiểm soát. Kiểm client không coi body truncated là JSON hợp lệ, body stream được đóng và pooled connection không bị giữ vô hạn.

### 9.3. No response và timeout

Một response policy không gửi response có thể test read/response timeout. Cần timeout hữu hạn ở client và timeout hữu hạn khi test đợi request. Không để test suite treo nếu client không bao giờ kết thúc.

## 10. Test JDK HttpClient bằng MockWebServer

Ví dụ kiểm tra JDK client gửi request và tách headers-ready/body consumption. Đây là integration test cho HTTP adapter, không phải test DNS/TLS phase breakdown.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.InputStream;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;

@Test
void jdkClientUsesServerUrlAndExpectedHeaders() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"available\":true}"));

        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder(
                        server.url("/v1/stock/SKU-17").uri())
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        long started = System.nanoTime();
        HttpResponse<InputStream> response = client.send(
                request, HttpResponse.BodyHandlers.ofInputStream());
        long headersReady = System.nanoTime();

        try (InputStream body = response.body()) {
            byte[] bytes = body.readNBytes(4097);
            long bodyConsumed = System.nanoTime();

            assertEquals(200, response.statusCode());
            assertTrue(bytes.length <= 4096);
            assertTrue(headersReady >= started);
            assertTrue(bodyConsumed >= headersReady);
        }

        RecordedRequest recorded =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(recorded);
        assertEquals("GET", recorded.getMethod());
        assertEquals("/v1/stock/SKU-17", recorded.getPath());
        assertEquals("application/json",
                recorded.getHeader("Accept"));
    }
}
~~~

Dùng cùng một `HttpClient` cho nhiều requests khi cần kiểm keep-alive. Tạo mới client trong mỗi test vẫn có thể kiểm đúng protocol nhưng không kiểm được connection reuse. Java 21 có API lifecycle đóng client; Java 17 không có cùng API, nên chọn lifecycle theo JDK target.

## 11. Test Spring RestClient với MockWebServer

Có thể khởi tạo RestClient bằng base URL của server và kiểm request/response mà không cần Spring context đầy đủ.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Test
void restClientSerializesRequestAndMapsResponse() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(201)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"paymentId":"pay-17",
                         "status":"AUTHORIZED"}
                        """));

        RestClient client = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        PaymentResponse result = client.post()
                .uri("/v1/payments")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .body(new PaymentRequest("order-17", 145000))
                .retrieve()
                .body(PaymentResponse.class);

        assertNotNull(result);
        assertEquals("pay-17", result.paymentId());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(request);
        assertEquals("POST", request.getMethod());
        assertEquals("/v1/payments", request.getPath());
        assertTrue(request.getHeader("Content-Type")
                .startsWith("application/json"));
        assertTrue(request.getBody().readUtf8()
                .contains("\"orderId\":\"order-17\""));
    }
}
~~~

`PaymentRequest` và `PaymentResponse` là DTO của ứng dụng minh họa. Trong test thật, parse JSON bằng Jackson/JSONAssert thay vì kiểm chuỗi nếu cần so cấu trúc/numeric precision. Test status 4xx/5xx với error handler của adapter, không chỉ dùng happy path.

### 11.1. Kiểm retrieve() và exchange() semantics

Spring RestClient `retrieve()` dùng status handlers để xử lý error statuses mặc định/tùy chỉnh. `exchange()` trao response cho callback và không áp các status handlers đã cấu hình cho retrieve; vì vậy test adapter dùng exchange phải tự xử lý 404/429/503 và consume/close body đúng lifecycle.

## 12. Test Spring WebClient với MockWebServer

WebClient trả publisher; phải subscribe/await trong test và không gọi block trên event-loop. Trong JUnit test đồng bộ, có thể `block(Duration)` ở test thread với deadline hữu hạn.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

@Test
void webClientSendsRequestAndReadsJson() throws Exception {
    try (MockWebServer server = new MockWebServer()) {
        server.start();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("{\"available\":true}"));

        WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        StockResponse result = client.get()
                .uri("/v1/stock/{sku}", "SKU-17")
                .retrieve()
                .bodyToMono(StockResponse.class)
                .block(Duration.ofSeconds(2));

        assertNotNull(result);
        assertTrue(result.available());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);
        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals("/v1/stock/SKU-17", request.getPath());
    }
}
~~~

Trong reactive test suite, ưu tiên `StepVerifier` để assert success/error/cancellation mà không block. Không dùng `block()` bên trong production reactive pipeline; test thread là một context khác.

## 13. Request matching sâu hơn: headers, cookies, query và content type

Một stub quá rộng có thể làm client test pass dù request sai. Không chỉ stub mọi GET tới một path rồi trả 200; hãy kiểm các phần thuộc contract.

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/items"))
        .withHeader("Accept", containing("application/json"))
        .withHeader("X-Api-Version", equalTo("2025-01"))
        .withHeader("X-Correlation-Id",
                matching("[A-Za-z0-9-]{8,64}"))
        .willReturn(okJson("{\"items\":[]}")));
~~~

Nếu API cho phép query key lặp, kiểm số lượng/giá trị theo contract. Với cookies, dùng cookie giả và xác minh session scope; không share CookieStore giữa users chỉ vì tiện. Với JSON money, phân biệt number, decimal scale và string; không dùng substring khi cần kiểm type/numeric precision.

## 14. WireMock mappings và reusable stubs

Khi nhiều tests dùng chung response fixture, có thể lưu JSON mapping hoặc helper builders.

~~~json
{
  "request": {
    "method": "GET",
    "urlPath": "/v1/products/SKU-17",
    "headers": {
      "Accept": {"contains": "application/json"}
    }
  },
  "response": {
    "status": 200,
    "headers": {"Content-Type": "application/json"},
    "jsonBody": {
      "sku": "SKU-17",
      "price_minor": 125000,
      "currency_code": "VND"
    }
  }
}
~~~

Mapping files hữu ích cho stubs lớn/reusable hoặc standalone WireMock. Với test nhỏ, Java DSL có thể dễ đọc hơn. Tránh helper kiểu stubEverythingTo200 làm mất request contract. Nếu nhiều stubs cùng match, dùng priority/rules cụ thể và kiểm unmatched requests theo version.

## 15. Unmatched requests: biến request sai thành test failure rõ

Nếu WireMock không tìm được stub, server có thể trả response mặc định. Test chỉ assert exception có thể pass nhầm khi client gọi sai path. Verify request journal:

~~~java
wireMock.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/products/SKU-17")));
~~~

Khi fail, in unmatched request details đã sanitize; không in Authorization/Cookie hoặc body nhạy cảm. Verify những điều thuộc contract: method, path, query quan trọng, headers bảo mật, body fields và số calls. Tránh assert mọi header tự sinh như User-Agent nếu không phải contract.

Với concurrent requests, không dựa thứ tự request queue nếu thứ tự không được đảm bảo; correlate theo request ID/test fixture.

## 16. TLS, proxy và redirects: test đúng transport stack

WireMock/MockWebServer có HTTPS support tùy version, nhưng test TLS phải dùng **cùng transport implementation** với production.

### 16.1. HTTPS test fixture

1. Tạo test CA/certificate riêng cho hostname local.
2. Cấu hình fake server dùng certificate đó.
3. Cấu hình test client trust đúng CA trong test scope.
4. Assert request hợp lệ thành công.
5. Test hostname mismatch hoặc CA không được trust và assert TLS failure.
6. Với mTLS, test cả client certificate hợp lệ và thiếu/sai certificate.

Không dùng trust-all SSLContext hoặc tắt hostname verification để test pass. Certificate/key test không phải production material.

### 16.2. Proxy và redirects

Nếu ứng dụng dùng proxy, tạo proxy fixture riêng hoặc môi trường test có thể ghi request/tunnel behavior. Kiểm client connect đúng proxy, forward đúng origin và không lộ credentials.

Test 301/302/307/308 theo policy. 307/308 thường giữ method/body; 301/302 có behavior khác nhau giữa clients. Không giả định mọi redirect chuyển POST giống nhau. Giới hạn hops và origin allowlist; không forward Authorization/Cookie sang origin không tin cậy.

### 16.3. TLS identity khác application authentication

mTLS certificate là transport identity; Bearer/API token là application authentication. Test riêng handshake/trust và Authorization audience. HTTP 401 sau TLS thành công khác TLS handshake failure.

## 17. Timeout, cancellation và resource cleanup

Một test timeout tốt kiểm cả outcome và tài nguyên sau khi operation kết thúc.

| Timeout | Fake-server setup | Điều cần assert |
| --- | --- | --- |
| Connect | Port đóng hoặc network fixture drop packets | Connect failure/timeout |
| Headers/response | Delay headers/no response | Timeout trước headers |
| Body/read | Headers nhanh, body delay/throttle | Headers có thể có, body không hoàn tất |
| Pool acquire | Pool max nhỏ, giữ response chưa close | Pending acquire failure |
| Overall deadline | Nhiều attempts + backoff | Operation dừng khi hết budget |
| Test wait | takeRequest có timeout | Test fail nhanh nếu request không tới |

### 17.1. WebClient cancellation

~~~java
import org.springframework.core.io.buffer.DataBuffer;

StepVerifier.create(
        webClient.get()
                .uri("/v1/stream")
                .retrieve()
                .bodyToFlux(DataBuffer.class))
        .thenRequest(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
~~~

Dùng Reactor StepVerifier để assert success/error/cancellation. Nếu tự consume DataBuffer, tuân thủ release semantics; không giữ pooled buffers sau cancel. Không gọi block trên Reactor Netty event-loop.

### 17.2. JDK InputStream và Apache response

Với JDK BodyHandlers.ofInputStream(), dùng try-with-resources trên response body. Với Apache response/entity, đóng response hoặc dùng response handler API đảm bảo release connection. Với RestClient exchange(), consume body trong callback và tuân lifecycle của framework.

### 17.3. Assert pool phục hồi

Sau timeout/cancel, xác minh request tiếp theo vẫn thành công, active/pending không tăng vô hạn và leak detector không báo lỗi. Pool có thể giữ idle keep-alive connections; idle count khác 0 là bình thường. Không chỉ assert idle=0.

## 18. Test isolation, parallel execution và tránh flaky tests

- Dùng dynamic port và server lifecycle riêng cho class/test.
- Nếu share server static, reset stubs, request journal và scenario state giữa tests.
- Không share một response queue mutable cho các tests chạy song song.
- MockWebServer giao response theo thứ tự requests đến, không theo thứ tự code tạo tasks; concurrent tests cần correlation IDs/dispatcher phù hợp.
- Dùng latch/barrier hoặc bounded await thay vì Thread.sleep làm synchronization.
- Mỗi test tự định nghĩa stubs, expected calls, scenario state và fake clock.
- Luôn stop server, dispose clients/providers và cleanup temp files.
- Không phụ thuộc thứ tự chạy tests; không giữ token/session từ test trước.

### 18.1. Request journal và scenario reset

Khi WireMock instance dùng chung, verify journal có thể nhìn thấy request từ test khác. Tốt nhất dùng server riêng hoặc serialize tests cần shared mutable state. Reset đúng API của version đang dùng; resetAll thường xóa cả stubs lẫn journal.

### 18.2. Timeout có khoảng cách đủ rộng

Đặt server delay rõ ràng lớn hơn client timeout (ví dụ 700 ms so với 150 ms), tránh chênh lệch chỉ vài milliseconds. Không assert exact elapsed vì OS scheduling, GC và CI load có thể thay đổi.

## 19. Test matrix cho HTTP client

Tổ chức suite theo behavior độc lập:

- Happy path: 200 + valid JSON.
- Status mapping: 400/401/403/404/409/412/422/429/5xx.
- Body: empty, malformed, oversized, truncated, wrong content type.
- Request: URI encoding, query, Accept, Content-Type, Authorization, idempotency.
- Pagination: nextCursor, end-of-list, repeated cursor, invalid page size.
- Retry: retryable/non-retryable, Retry-After, max attempts, deadline.
- Concurrency: batch size, bounded calls, ordering, duplicate IDs.
- Transport: delay headers/body, reset, TLS, redirect, proxy, pool saturation.
- Lifecycle: cancellation, body close, server shutdown, connection reuse.

Không cần test mọi tổ hợp Cartesian product. Chọn cases đại diện cho từng boundary và combinations rủi ro cao, ví dụ 429 + Retry-After + overall deadline hoặc POST timeout + idempotency.


## 20. Spring Boot context test: inject dynamic base URL

Khi cần kiểm configuration binding, qualifiers và bean wiring, khởi chạy fake server trong test scope rồi đưa URL vào Spring Environment. Không thay URL production để phục vụ test.

~~~java
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest
class CatalogClientContextTest {
    private static final MockWebServer SERVER = startServer();

    private static MockWebServer startServer() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (java.io.IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @AfterAll
    static void stopServer() throws Exception {
        SERVER.shutdown();
    }

    @DynamicPropertySource
    static void integrationProperties(
            DynamicPropertyRegistry registry) {
        registry.add(
                "integration.catalog.base-url",
                () -> SERVER.url("/").toString());
    }
}
~~~

Static server được start trước khi Spring tạo context cần property. Nếu setup có thể fail giữa chừng, dùng extension/fixture quản lý lifecycle để tránh server leak. Property name phải khớp class binding của ứng dụng.

### 20.1. Không dùng một port cố định cho CI

Dynamic port giúp test chạy song song và tránh conflict. Cấp base URL qua constructor/property source của chính test scope, không ghi port vào shared file để test khác đọc.

### 20.2. Tách context test và adapter contract test

Một Spring context test đầy đủ thường chậm hơn. Nên có unit tests tạo adapter trực tiếp, một context test nhỏ kiểm properties/qualifier/request factory, và số integration tests vừa đủ để kiểm bean lifecycle.

## 21. Test timeout và latency mà không làm suite flaky

Timeout test thường cần response chậm hơn timeout client. Dùng local server và chênh lệch đủ rộng, không assert duration chính xác.

### 21.1. MockWebServer delay headers

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(700, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));

HttpRequest request = HttpRequest.newBuilder(
                server.url("/slow-headers").uri())
        .timeout(Duration.ofMillis(150))
        .GET()
        .build();

assertThrows(HttpTimeoutException.class, () ->
        httpClient.send(
                request, HttpResponse.BodyHandlers.ofString()));
~~~

Client timeout 150 ms ngắn hơn header delay 700 ms; scheduling trên CI có thể ảnh hưởng thời gian quan sát, nhưng outcome phải là timeout theo contract. Cleanup server/queue khi client hủy.

### 21.2. Body delay khác headers delay

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setBodyDelay(700, TimeUnit.MILLISECONDS)
        .setBody("{\"ok\":true}"));
~~~

Dùng `BodyHandlers.ofInputStream()` hoặc streaming WebClient để kiểm tra headers có thể sẵn sàng trước body EOF. Nếu dùng `ofString()` hoặc `bodyToMono(String.class)`, completion thường đợi body, nên timing khác.

### 21.3. Timeout không phải sleep assertion

Không viết test gọi method rồi assert duration dưới 200 ms với ngưỡng quá sát. Xác minh timeout exception/outcome, bounded retries và cancellation. Duration chỉ dùng khoảng rộng khi cần, không dùng để benchmark trong unit suite.

### 21.4. Pool acquire timeout

Để test pool wait, cấu hình pool max nhỏ, giữ response body chưa consume rồi gửi request thứ hai. Assert pending acquire timeout và pool metrics nếu bật. Sleep trong HTTP handler thường tạo response delay, không phải pool wait.

## 22. Retry và idempotency: kiểm số attempts và key ổn định

Một test retry phải chứng minh: lỗi nào được phép retry, attempts không vượt budget, và mutation replay dùng idempotency key ổn định theo logical operation.

### 22.1. GET: 503 rồi 200

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("{\"available\":true}"));

StockResponse result = retryingStockClient.get("SKU-17");
assertTrue(result.available());

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("GET", first.getMethod());
assertEquals("GET", second.getMethod());
~~~

Không retry 400/401/403 hoặc mọi exception vô điều kiện. Nếu server trả 429 với Retry-After, kiểm delay/budget qua fake clock nếu có thể.

### 22.2. POST: cùng idempotency key qua retry

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(201)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"paymentId":"pay-17","status":"AUTHORIZED"}
                """));

PaymentResult result = paymentClient.authorize(
        command, "payment-operation-17");

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("payment-operation-17",
        first.getHeader("Idempotency-Key"));
assertEquals("payment-operation-17",
        second.getHeader("Idempotency-Key"));
~~~

Chỉ đúng nếu Billing API cam kết idempotency theo key và cho phép replay. Nếu request đầu có thể đã commit nhưng response bị mất, fake server phải mô phỏng đúng semantics; 503 trước xử lý không đủ chứng minh unknown outcome handling.

### 22.3. Không retry mutation không an toàn

Với POST không có idempotency guarantee, stub 503 hoặc connection reset rồi assert chỉ có một attempt và client trả outcome/error theo policy. Đây là regression guard để generic retry interceptor không lặp mutation ngoài ý muốn.

### 22.4. Retry-After và fake clock

Không bắt suite chờ 30 giây thật để test backoff. Tách retry policy khỏi transport, inject Clock/Sleeper/scheduler abstraction; test tính delay/deadline deterministic. Một integration test nhỏ mới xác minh header Retry-After được parse đúng.

## 23. Pagination, conditional requests và batch APIs

### 23.1. Cursor pagination

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("limit", equalTo("2"))
        .withQueryParam("cursor", absent())
        .willReturn(okJson("""
                {"items":[{"id":"o-1"},{"id":"o-2"}],
                 "nextCursor":"cursor-page-2"}
                """)));

wireMock.stubFor(get(urlPathEqualTo("/v1/orders"))
        .withQueryParam("cursor", equalTo("cursor-page-2"))
        .willReturn(okJson("""
                {"items":[{"id":"o-3"}],
                 "nextCursor":null}
                """)));
~~~

Assert client dùng đúng nextCursor, dừng khi null, phát hiện cursor lặp và giữ filter/sort/page size theo contract. Không tự tạo cursor bằng page index nếu upstream dùng opaque token.

### 23.2. Conditional GET

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/catalog/SKU-17"))
        .withHeader("If-None-Match", equalTo("\"v7\""))
        .willReturn(aResponse()
                .withStatus(304)
                .withHeader("ETag", "\"v7\"")
                .withHeader("Cache-Control", "max-age=60")));
~~~

Test phải có cached representation trước đó; 304 không có body mới để deserialize. Assert client tái sử dụng stored body và cập nhật metadata theo cache policy, không trả object rỗng.

### 23.3. Batch response partial

~~~java
wireMock.stubFor(post(urlPathEqualTo("/v1/status:batchGet"))
        .willReturn(okJson("""
                {"results":[
                  {"id":"o-1","outcome":"OK","state":"READY"},
                  {"id":"o-2","outcome":"TEMPORARY_ERROR","state":null}
                ]}
                """)));
~~~

Assert item errors được giữ riêng, missing/duplicate/unrequested IDs bị phát hiện và thứ tự output parent rows được bảo toàn. HTTP 200 không tự đồng nghĩa tất cả items thành công.

## 24. Authentication, redirects và TLS test

### 24.1. Authorization theo đúng upstream

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/private"))
        .withHeader("Authorization",
                equalTo("Bearer catalog-test-token"))
        .willReturn(okJson("{\"visible\":true}")));
~~~

Assert Catalog adapter dùng token test cho Catalog audience, Billing adapter dùng credential test khác. Không dùng một global default Authorization header cho mọi base URL.

### 24.2. Redirect không làm rò credential

Stub redirect tới server thứ hai do test sở hữu. Gửi request có Authorization tới server đầu; kiểm server thứ hai không nhận token/cookie nếu redirect policy không cho phép forward cross-origin. Nếu client không follow redirects, assert chỉ server đầu nhận request và caller thấy redirect response/typed error theo policy.

### 24.3. TLS test với test certificate

1. Tạo test CA/certificate riêng cho hostname local test.
2. Cấu hình local HTTPS server dùng certificate đó.
3. Cấu hình test client trust đúng CA trong test scope.
4. Assert request hợp lệ thành công.
5. Chạy case hostname mismatch hoặc CA không được trust và assert TLS failure.
6. Với mTLS, chạy case có client cert hợp lệ và thiếu/sai cert.

Không dùng trust-all SSLContext hoặc tắt hostname verification để test pass. WireMock và MockWebServer có HTTPS/TLS support theo version; API tạo cert khác nhau, dùng đúng docs của dependency đang chọn.

### 24.4. TLS identity khác application authentication

TLS client certificate là transport identity; Bearer/API token thường là application authentication. Test riêng TLS handshake/trust và Authorization header/token audience. HTTP 401 sau TLS thành công khác hoàn toàn TLS handshake failure.

## 25. Request verification và test N+1/fan-out

Một test client tổng hợp danh sách có thể trả đúng JSON nhưng đã vô tình quay lại GET theo từng ID. Hãy assert số calls.

~~~java
wireMock.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/orders")));

wireMock.verify(3, postRequestedFor(
        urlPathEqualTo("/v1/shipping/status:batchGet")));
~~~

Ví dụ page 50 orders, batch tối đa 20 IDs:

| Distinct IDs | Batch size | Expected batch calls |
| ---: | ---: | ---: |
| 0 | 20 | 0 |
| 1 | 20 | 1 |
| 20 | 20 | 1 |
| 21 | 20 | 2 |
| 40 | 20 | 2 |
| 41 | 20 | 3 |
| 50 | 20 | 3 |

Số calls ở bảng là trước retries; nếu retry được bật, assert logical batch count và physical attempts riêng. Dedupe duplicate IDs trong cùng auth scope, nhưng khi trả view phải giữ parent rows/ordering theo contract.

### 25.1. Verify batch body

Assert body chỉ chứa IDs của page, không có ID ngoài scope, không vượt max batch size và không gộp nhiều tenants. Nếu response trả ID lạ hoặc duplicate, aggregator phải reject theo policy.

### 25.2. Không nhầm nhiều batch hợp lệ với N+1

Một page cần ba batches vì max batch size là 20 không phải N+1; đó là số calls đã bị giới hạn. Test so với `ceil(distinctIds / batchSize)`, không assert chỉ một request cho mọi kích thước.


## 26. WebClient cancellation test

Tạo body stream bị throttle/chậm, subscribe rồi cancel sau khi nhận headers/first data; xác minh upstream connection/body resources được release. Với Reactor Netty, bật leak detection trong test phù hợp và kiểm metrics/connection pool sau cancellation.


## 27. MockWebServer: kiểm tra request và body

~~~java
@Test
void sendsGetAndMapsResponse() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "price_minor":125000,
                     "currency_code":"VND"}
                    """));

    Product result = catalog.getProduct(new ProductId("SKU-17"));
    assertEquals("SKU-17", result.id().value());

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("GET", request.getMethod());
    assertEquals("/v1/products/SKU-17", request.getPath());
    assertEquals("application/json",
            request.getHeader("Accept"));
}
~~~

~~~java
@Test
void postsExpectedJson() throws Exception {
    server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"paymentId":"pay-test","status":"AUTHORIZED"}
                    """));

    paymentClient.authorize(
            new PaymentCommand("order-17", 145000),
            "idempotency-test-17");

    RecordedRequest request =
            server.takeRequest(1, TimeUnit.SECONDS);

    assertNotNull(request);
    assertEquals("POST", request.getMethod());
    assertEquals("/v1/payments", request.getPath());
    assertEquals("application/json",
            request.getHeader("Content-Type"));
    assertEquals("Bearer test-token",
            request.getHeader("Authorization"));
    assertEquals("idempotency-test-17",
            request.getHeader("Idempotency-Key"));
    assertTrue(request.getBody().readUtf8()
            .contains("\"orderId\":\"order-17\""));
}
~~~

Trong test thật, parse JSON bằng Jackson/JSONAssert thay vì `contains(...)` nếu cần so cấu trúc/numeric precision. `RecordedRequest.getBody()` là buffer đã capture; không log body thật nếu có dữ liệu nhạy cảm.

### 27.1. Response queue cho retry

~~~java
server.enqueue(new MockResponse().setResponseCode(503));
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"sku":"SKU-17",
                 "price_minor":125000,
                 "currency_code":"VND"}
                """));

Product product = retryingCatalog.getProduct(
        new ProductId("SKU-17"));

RecordedRequest first = server.takeRequest(1, TimeUnit.SECONDS);
RecordedRequest second = server.takeRequest(1, TimeUnit.SECONDS);

assertNotNull(first);
assertNotNull(second);
assertEquals("/v1/products/SKU-17", first.getPath());
assertEquals("/v1/products/SKU-17", second.getPath());
~~~

Chỉ retry GET hoặc operation được xác nhận retry-safe. Với POST mutation, không tự retry chỉ vì server trả 503; cần idempotency contract và key ổn định. Assert cả số attempts và header key.

## 28. Stateful APIs: WireMock scenarios và response queue

Một số API có state: payment ban đầu PENDING, sau đó AUTHORIZED; hoặc GET đầu tiên 503 rồi lần sau 200.

### 28.1. WireMock scenario

~~~java
import com.github.tomakehurst.wiremock.stubbing.Scenario;

wireMock.stubFor(get(urlPathEqualTo("/v1/payments/pay-17"))
        .inScenario("payment-lifecycle")
        .whenScenarioStateIs(Scenario.STARTED)
        .willReturn(okJson("""
                {"status":"PENDING"}
                """))
        .willSetStateTo("AUTHORIZED"));

wireMock.stubFor(get(urlPathEqualTo("/v1/payments/pay-17"))
        .inScenario("payment-lifecycle")
        .whenScenarioStateIs("AUTHORIZED")
        .willReturn(okJson("""
                {"status":"AUTHORIZED"}
                """)));
~~~

`Scenario.STARTED` là trạng thái bắt đầu của WireMock scenario. State thuộc server instance; reset giữa tests để không phụ thuộc thứ tự execution.

### 28.2. MockWebServer queue

Với MockWebServer, enqueue responses theo đúng số requests. Kiểm tra order bằng `takeRequest()`; không chạy song song các operations dùng chung queue vì response có thể bị giao cho request khác.

### 28.3. Không mô phỏng state bằng sleep

Sai:

~~~java
Thread.sleep(1000);
assertEquals("AUTHORIZED", client.getStatus());
~~~

Sleep không làm upstream chuyển state một cách deterministic. Dùng WireMock scenario, response queue hoặc stateful fake có synchronization rõ. Nếu cần test retry/backoff scheduler, dùng fake clock/scheduler thay vì chờ wall-clock.

## 29. Response matrix: success, client error và server error

| Status | Ý nghĩa thường gặp | Điều cần assert |
| --- | --- | --- |
| 200 OK | Có representation | Deserialize và validate body |
| 201 Created | Resource được tạo | ID/location/body theo contract |
| 202 Accepted | Được nhận xử lý bất đồng bộ | Pending operation/status URL |
| 204 No Content | Thành công không body | Không parse JSON bắt buộc |
| 304 Not Modified | Cache revalidation | Dùng stored representation/metadata |
| 400 Bad Request | Request sai | Không retry mù |
| 401 Unauthorized | Credential thiếu/sai/hết hạn | Auth mapping, refresh có giới hạn |
| 403 Forbidden | Không có quyền | Không đổi tenant/token tùy tiện |
| 404 Not Found | Resource không tồn tại | Domain mapping theo upstream |
| 409 Conflict | Xung đột/idempotency | Xử lý conflict theo contract |
| 412 Precondition Failed | Conditional request không thỏa | ETag/version handling |
| 422 Unprocessable Content | Validation bị từ chối | Map error details an toàn |
| 429 Too Many Requests | Rate limited | Retry-After và deadline |
| 500 Internal Server Error | Server lỗi | Retry chỉ khi operation safe |
| 502/503/504 | Gateway/unavailable/timeout | Dependency failure, bounded retry |

### 29.1. WireMock stub status errors

~~~java
wireMock.stubFor(get(urlPathEqualTo("/v1/items/missing"))
        .willReturn(aResponse().withStatus(404)));

wireMock.stubFor(get(urlPathEqualTo("/v1/items/rate-limited"))
        .willReturn(aResponse()
                .withStatus(429)
                .withHeader("Retry-After", "2")
                .withHeader("Content-Type",
                        "application/problem+json")
                .withBody("""
                        {"title":"Too Many Requests","status":429}
                        """)));

wireMock.stubFor(get(urlPathEqualTo("/v1/items/unavailable"))
        .willReturn(aResponse().withStatus(503)
                .withHeader("Retry-After", "1")));
~~~

### 29.2. Error body cũng cần được test

Không phải mọi error body đều là JSON. Test HTML proxy page, empty body, invalid JSON, body quá lớn và JSON thiếu fields. Client phải giữ được HTTP status/correlation metadata và trả typed dependency failure, không để parse exception che nguyên nhân.

### 29.3. HTTP success không đồng nghĩa business success

Một response 200 có thể chứa `{"status":"DECLINED"}`; 202 có thể chỉ báo job đã nhận; 204 không có JSON. Tests phải assert domain semantics sau mapping, không chỉ status code.

## 30. Những anti-pattern cần tránh

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi upstream production trong unit test | Flaky, side effects, secrets | Fake server local |
| Mock RestClient method trong adapter test | Không kiểm HTTP request thực | Real client + fake server |
| Stub mọi request trả 200 | Che method/path/header sai | Request matching rõ |
| Chỉ assert exception, không verify request | Test pass do gọi nhầm URL | Assert journal/RecordedRequest |
| Hardcode port | Port conflict, parallel failures | Dynamic port |
| Reuse response queue giữa concurrent tests | Response gán nhầm request | Server riêng/dispatcher/correlation |
| Thread.sleep để đồng bộ | Flaky và chậm | Latch/barrier/await có deadline |
| Retry mọi POST | Duplicate side effects | Idempotency contract |
| Assert latency chính xác từng ms | CI flaky | Assert outcome và khoảng rộng |
| Không đóng body/server | Pool/socket/thread leaks | try-with-resources/teardown |
| Reset WireMock trước verify | Mất request journal | Reset sau assertions |
| Test chỉ happy path | Bỏ sót 4xx/5xx/body lỗi | Response/fault matrix |
| Trust-all TLS trong test | Che security bug | Test CA/truststore riêng |
| Log raw requests | Lộ PII/token | Redaction và synthetic data |
| Fixture cũ cho mọi API version | Contract drift không bị phát hiện | Versioned fixtures |
| Fake server được coi là provider verification | Không chứng minh provider thật đúng | Provider contract tests |
| Chỉ kiểm HTTP 200 | Business response có thể DECLINED | Assert typed domain outcome |
| Không assert request count | N+1/retry regression | Verify logical và physical calls |

## 31. Bài tập: kiểm thử Catalog client và Payment client

Một ứng dụng có hai upstream:

- Catalog: GET item theo SKU, trả price/currency, có 404, 429 và 503.
- Billing: POST payment với Authorization và Idempotency-Key, có 201, 409, 429, 503 và timeout.
- Client triển khai bằng Spring RestClient; một endpoint đọc dữ liệu dùng WebClient.
- Một job đọc page 50 items và batch enrich status theo tối đa 20 IDs.
- CI chạy tests song song, không có production credentials.

### 31.1. Nhiệm vụ

1. Chọn WireMock hoặc MockWebServer và giải thích vì sao.
2. Cấu hình dynamic port và inject base URL qua test properties.
3. Stub Catalog 200 và verify method/path/Accept.
4. Stub Catalog 404/429/503 và kiểm typed error mapping.
5. Test Content-Type sai, JSON malformed và body vượt byte cap.
6. Verify Billing POST có body, Content-Type, Authorization test token và Idempotency-Key.
7. Test Billing 409 theo contract, không map mọi conflict thành success.
8. Test POST timeout/unknown outcome và không tạo idempotency key mới.
9. Test Retry-After với fake clock hoặc policy abstraction.
10. Test WebClient delay headers/body và cancellation.
11. Test redirect cross-origin không làm lộ credentials.
12. Test TLS trust thành công và hostname/CA mismatch thất bại.
13. Test page 0/1/20/21/50 và assert số batch calls đúng.
14. Test duplicate/missing/unrequested IDs trong batch response.
15. Chạy tests song song và chứng minh server/state không rò giữa classes.
16. Tạo CI suite không cần internet hay production secrets.

### 31.2. Tiêu chí đạt

- Client thật gửi request tới fake server dynamic port.
- Tests xác minh request method/path/query/headers/body và response mapping.
- Error cases được phân loại theo HTTP/transport/business semantics.
- Retry có max attempts/deadline/idempotency, không lặp side effects ngoài contract.
- Không có hardcoded port, sleep synchronization hoặc shared mutable queue.
- Body streams, servers, clients và connection providers được đóng đúng.
- N+1/fan-out được kiểm bằng số outbound requests.
- TLS/redirect tests không tắt security verification.
- CI chạy deterministic, offline và không cần production credentials.

## 32. Checklist trước khi merge HTTP client tests

1. Test có dùng HTTP client thật và fake server local không?
2. Fake server có dynamic port và lifecycle rõ không?
3. Dependencies/version của WireMock/MockWebServer có thống nhất với package/API trong code không?
4. Stub có match method/path/query/header/body thuộc contract không?
5. Test có verify request đã thực sự tới server và đúng số lần không?
6. Error statuses và malformed/empty/oversized bodies có được test không?
7. Redirect/auth headers có được kiểm soát cross-origin không?
8. Retry tests có xác minh attempt count, Retry-After và idempotency key không?
9. Timeout tests phân biệt headers delay, body delay và pool acquire không?
10. Cancellation/stream tests có kiểm resource cleanup không?
11. TLS test dùng test CA/hostname hợp lệ và negative cases không?
12. Pagination/cursor/batch boundary có test không?
13. Concurrent tests có server isolation/correlation không?
14. Scenario state/request journal được reset đúng lifecycle không?
15. Không có Thread.sleep hoặc timing assertion quá sát không?
16. Fixtures dùng synthetic IDs/tokens, không có production secrets không?
17. CI không gọi vendor thật hoặc phụ thuộc port cố định không?
18. Có provider contract verification khi cần chứng minh upstream compatibility không?
19. Test names nói rõ behavior và failure mode không?
20. Failure diagnostics đủ để tìm request mismatch nhưng đã redact secrets chưa?

## 33. Tài liệu tham khảo chính thức

- [WireMock — Stubbing](https://wiremock.org/docs/stubbing/): request matching, response definitions và JSONPath.
- [WireMock — JUnit Jupiter](https://wiremock.org/docs/junit-jupiter/): JUnit 5 extension và dynamic port.
- [WireMock — Verification](https://wiremock.org/docs/verifying/): request journal và verify call count.
- [WireMock — Stateful Behaviour](https://wiremock.org/docs/stateful-behaviour/): scenarios và state transitions.
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): delays và connection faults.
- [WireMock — HTTPS](https://wiremock.org/docs/https/): HTTPS server configuration.
- [OkHttp MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): response queue, RecordedRequest và lifecycle.
- [OkHttp MockWebServer Javadoc](https://square.github.io/okhttp/5.x/mockwebserver/): API MockWebServer 5.x; đối chiếu version 4.x nếu dependency cũ.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient, retrieve/exchange và request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response và body lifecycle.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier, virtual time và publisher testing.
- [Java SE — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): JDK HTTP client.
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/): extensions, lifecycle và parallel execution.
- [Pact — Consumer Contract Testing](https://docs.pact.io/): consumer/provider contract verification.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes và semantics.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): redaction và bảo vệ log.

Version của WireMock, MockWebServer, Spring, JDK và Reactor có thể làm thay đổi package/API hoặc fault behavior. Dùng đúng docs cho dependency đang pin trong dự án; các ví dụ ở đây là mẫu học tập, không phải kết quả build/test đã chạy trên một repository cụ thể.

## 34. Ghi nhớ

1. **WireMock** mạnh về request matching, scenarios, verification và stub rules phức tạp.
2. **MockWebServer** gọn cho response queue, RecordedRequest và tình huống network theo thứ tự.
3. **Fake server + real HTTP client** kiểm được protocol; mock port chỉ kiểm business orchestration.
4. **Dynamic port và server lifecycle** giúp tests chạy song song, không phụ thuộc máy dev.
5. **Stub phải khớp request contract**, không chỉ trả 200 cho mọi request.
6. **Verify request count và body/header** để bắt lỗi URI, auth, serialization, retry và N+1.
7. **Delay headers khác delay body**; reset/TLS/pool failures cần test ở đúng transport layer.
8. **POST retry cần idempotency contract**, không replay mutation tùy tiện.
9. **Request journal/response queue là mutable state**; reset và cô lập giữa tests.
10. **Không dùng sleep/hardcoded ports/production secrets** trong suite CI.
11. **TLS test phải giữ certificate/hostname verification**, dùng test CA thay vì trust-all.
12. **Body, connection, server và publisher cần cleanup** khi success, error và cancellation.
13. **Fake server không chứng minh provider thật tuân contract**; bổ sung provider verification khi cần.
14. **Test response semantics đến domain outcome**, không dừng ở HTTP status 200.
15. **Bộ test tốt tái lập được lỗi và cho biết client đã gửi gì**, không cần phụ thuộc hệ thống bên ngoài.

WireMock hoặc MockWebServer giúp biến HTTP client thành một thành phần có thể kiểm thử một cách xác định: test kiểm soát response, quan sát request thực và chủ động mô phỏng mạng bất thường. Khi kết hợp đúng với unit tests cho business logic, contract tests và một số transport integration tests, nhóm phát triển có thể phát hiện lỗi giao tiếp trước khi tích hợp với upstream thật, đồng thời giữ CI nhanh, an toàn và ổn định.




