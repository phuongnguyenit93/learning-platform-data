# Ngăn test vô tình gọi dịch vụ thật ngoài phạm vi đã cấu hình

## 1. Vì sao đây là một rủi ro của integration test?

Một ứng dụng Spring Boot có API tạo đơn hàng. Service gọi PostgreSQL, kiểm tra tồn kho qua `WebClient` và có thể gửi webhook hoặc thông báo qua một SDK riêng. Một bài JUnit đã mock inventory provider bằng HTTP stub trên localhost, nhưng một nhánh retry dùng `RestTemplate` vẫn lấy URL từ cấu hình production. Test có thể gửi HTTP thật ra Internet, vô tình tạo thanh toán, gửi email hoặc sửa dữ liệu của một hệ thống ngoài phạm vi kiểm thử.

**Có một stub thành công không chứng minh mọi outbound HTTP call đều tới stub.** Điểm cần bảo vệ là toàn bộ tiến trình chạy test không được gửi request ngoài tập dependency đã được cấp phép.

Bài thuộc chương **HTTP client và dịch vụ ngoài** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Module tập trung thiết kế integration test xác minh tương tác giữa API, service, database, messaging và phụ thuộc bên ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để tạo bộ test ổn định trên CI.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt HTTP stub qua socket thật với provider thật ngoài kiểm soát.
2. Tạo hợp đồng allowed destinations cho từng scenario và áp dụng quy tắc **deny by default**.
3. Loại bỏ URL production fallback trong cấu hình test.
4. Inject URL động cho WebClient/RestClient/Feign và kiểm tra effective property.
5. Dùng MockWebServer/WireMock verify method/path/query/headers/body/request count.
6. Nhận diện redirect, proxy, absolute URI, DNS, OAuth/JWKS, cloud SDK, startup tasks.
7. Kết hợp application validation với network egress isolation trong CI.
8. Viết test failure paths, retry, timeout, background worker và leak detection.
9. Giữ fixture/credentials riêng và quan sát đủ bằng chứng khi test thất bại.

## 2. Định nghĩa “ngoài phạm vi” theo điểm đến

Một HTTP request không nhất thiết là đi ra Internet. MockWebServer hoặc WireMock trên random loopback port vẫn dùng HTTP/TCP thật nhưng nằm trong quyền kiểm soát của test.

| Điểm đến | Ví dụ | Mặc định trong integration suite |
| --- | --- | --- |
| Mock in-process | Mockito của gateway | Được phép ở unit/slice tests |
| HTTP stub được test sở hữu | MockWebServer, WireMock | Được phép nếu request khớp contract |
| Testcontainers | PostgreSQL, Redis, Kafka | Được phép qua host/port/network cấp riêng |
| Provider clone trong test network | Local container image | Được phép theo test plan |
| Shared vendor sandbox | Payment sandbox API | Không thuộc default CI; cần stage riêng |
| Staging/production public service | External real API | **Cấm trong test mặc định** |
| Cloud metadata/OIDC discovery thật | Credential metadata, JWKS endpoint | Cấm trừ khi có test plan riêng |
| Webhook URL từ request/fixture | Arbitrary external URI | Không đáng tin, phải validate và chặn |

**Cấm gọi** không đồng nghĩa chỉ “không cung cấp API key”. Một public endpoint vẫn có thể nhận request không cần token; URL/path/query có thể tiết lộ dữ liệu. Proxy hoặc cloud credential chain có thể tự cấp credentials mà test author không biết.

### 2.1. Phạm vi của một kịch bản

~~~text
SCENARIO: POST /api/orders with inventory validation
  inbound: MockMvc /api/orders
  database: PostgreSQL Testcontainer
  inventory HTTP: localhost:<allocated-stub-port>
  payment HTTP: không gọi
  email/webhook: không gọi
  Kafka: không dùng trong scenario
  Internet egress: DENY
  real credentials: không cung cấp
~~~

Một test khác có thể cho phép Kafka, nhưng không vì thế bật tất cả dịch vụ production của ứng dụng.

## 3. Các đường request có thể lọt ra bên ngoài

~~~mermaid
flowchart LR
    T[JUnit + Spring Boot] --> W[InventoryGateway/WebClient]
    W --> S[Owned HTTP Stub]
    T --> PG[(PostgreSQL Testcontainer)]
    T --> L[Legacy service]
    L --> R[RestTemplate / SDK]
    R -. misconfigured .-> E[Public external endpoint]
~~~

Những nguồn cấu hình hoặc code cần kiểm kê:

- `application.yml` có URL production mặc định, hoặc profile test không được kích hoạt.
- Environment variable và system property override test URL.
- Client khác được tạo bằng `new RestTemplate()` hoặc `WebClient.create(...)` ngoài bean đã override.
- Feign client resolve qua service discovery/LoadBalancer thay vì địa chỉ stub.
- `WebClient` nhận một URI tuyệt đối và bỏ qua base URL.
- HTTP 302/307 redirect sang host khác; auth header bị chuyển tiếp sai.
- Proxy config trong runtime hoặc SDK dùng credential chain.
- OAuth2/OIDC issuer metadata, JWK set hoặc token endpoint được load qua HTTP.
- Code `@PostConstruct`, `ApplicationRunner`, scheduler và health check gọi sớm.
- Kafka listener/outbox publisher/background worker tiếp tục chạy sau test method.
- Retry/fallback gọi secondary endpoint không được cấu hình stub.
- Data fixture chứa callback URL, ảnh URL hoặc webhook URL do user cung cấp.

Chỉ một trong các đường trên vượt allowlist cũng là lỗi test isolation, dù API response cuối cùng vẫn đúng.

## 4. Phòng thủ nhiều tầng: deny by default

~~~mermaid
flowchart TD
    A[Explicit endpoint configuration] --> B[Fail-fast validation]
    B --> C[Dedicated HTTP gateway]
    C --> D[Strict stub request assertions]
    D --> E[CI network egress default deny]
    E --> F[Denied-traffic logs + JUnit reports]
~~~

| Cơ chế | Đảm bảo/quan sát | Không thể tự đảm bảo |
| --- | --- | --- |
| Endpoint bắt buộc | Thiếu URL gây lỗi startup | Client hardcode URL khác |
| Type-safe properties | URL/scheme hợp lệ, test origin được kiểm tra | Direct socket bypass |
| Gateway chuyên biệt | Tập trung hóa request configuration | SDK khác không qua gateway |
| Stub verify strict | Method/path/body/header đúng; unmatched được phát hiện | Request gửi tới host khác |
| Mạng egress deny | Ngăn kết nối tới destinations không được phép | Nếu rule thiếu IPv6/proxy/DNS sẽ có lỗ |
| Không có real secrets | Giảm nguy cơ gây tác động thực | API public hoặc metadata endpoint |
| Network logs/metrics | Truy vết requests/attempts | Không thay thế biện pháp chặn |

**Nguyên tắc:** Java guard giúp phát hiện sớm và báo lỗi dễ hiểu; network guard giúp bảo vệ ngay cả khi có client không được instrument. Không được tuyên bố an toàn tuyệt đối chỉ vì stub có một request matched.

## 5. Loại bỏ production URL làm fallback

Phản mẫu:

~~~yaml
clients:
  inventory:
    base-url: https://inventory.production.example
~~~

Khi CI quên override, test tự dùng URL thật. Không nên đưa production endpoint vào base configuration chung như một “default an toàn”. Cấu hình tốt hơn:

~~~yaml
# application.yml
clients:
  inventory:
    connect-timeout: 2s
    response-timeout: 3s
  # Không khai báo base-url mặc định.
~~~

Production deployment phải cấp URL production theo quy trình riêng; integration test phải cấp URL của stub. Thiếu URL dẫn đến **fail-fast**, không được tự động fallback.

### 5.1. ConfigurationProperties validation

~~~java
package com.example.orders.http;

import java.net.URI;
import java.util.Locale;
import java.util.Set;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "clients.inventory")
public record InventoryProperties(URI baseUrl) {
    public InventoryProperties {
        if (baseUrl == null
                || baseUrl.getHost() == null
                || baseUrl.getUserInfo() != null
                || baseUrl.getFragment() != null) {
            throw new IllegalArgumentException(
                "clients.inventory.base-url must be absolute");
        }

        String scheme = baseUrl.getScheme().toLowerCase(Locale.ROOT);
        if (!Set.of("http", "https").contains(scheme)) {
            throw new IllegalArgumentException(
                "Unsupported inventory URL scheme");
        }
    }
}
~~~

Đăng ký với Spring Boot 3.x:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InventoryProperties.class)
public class InventoryClientConfig {
    // InventoryGateway bean ở phần sau.
}
~~~

Một bean này không được đăng ký lại bằng cơ chế quét khác nếu project đã có `@ConfigurationPropertiesScan`. Validation ở constructor kiểm tra **tính hợp lệ cú pháp**; không thay thế allowlist CI.

### 5.2. Effective properties và precedence

Đừng chỉ xem `application-it.yml`. Test property source, env var, command-line và `@DynamicPropertySource` có thể khiến giá trị hiệu lực khác file. Integration test nên inspect bean `InventoryProperties.baseUrl()` sau khi bind và từ chối nếu nó không phải endpoint do test cấp.

Đặc biệt, không để CI secret/env production vô tình override test property mà không bị phát hiện.

## 6. Allowlist kiểm tra URI và giới hạn của nó

Một kiểm tra string `startsWith("http://localhost")` có thể chấp nhận hostname `localhost.attacker.example`. Cần parse URI và so sánh origin thực.

~~~java
import java.net.URI;

public final class ApprovedOrigin {
    private final URI allowed;

    public ApprovedOrigin(URI allowed) {
        this.allowed = allowed;
    }

    public void require(URI candidate) {
        if (candidate == null
                || candidate.getHost() == null
                || !candidate.getScheme().equalsIgnoreCase(
                        allowed.getScheme())
                || !candidate.getHost().equalsIgnoreCase(
                        allowed.getHost())
                || port(candidate) != port(allowed)) {
            throw new IllegalArgumentException(
                "HTTP destination outside test scope");
        }
    }

    private static int port(URI uri) {
        if (uri.getPort() >= 0) return uri.getPort();
        if ("https".equalsIgnoreCase(uri.getScheme())) return 443;
        if ("http".equalsIgnoreCase(uri.getScheme())) return 80;
        throw new IllegalArgumentException("Unsupported scheme");
    }
}
~~~

Đây là ví dụ **origin validation**, không phải một SSRF firewall hoàn chỉnh. Nó không bảo vệ direct sockets của SDK khác, DNS rebinding, redirect, proxy, path escape, IPv6 hoặc trường hợp host được phép nhưng trỏ tới service không thuộc test. Nên dùng allowlist **đúng host và port đã cấp**, không cấp toàn bộ private CIDR hoặc mọi tên `.internal`.

### 6.1. Fail trước khi gửi HTTP

Nếu guard chạy quá muộn, bean `@PostConstruct` hoặc startup job có thể gọi Internet trước khi JUnit assertion bắt đầu. Validate trong client bean construction và bật network deny **trước khi application startup**. Thiếu properties cần làm context fail ngay tại phase cấu hình.

## 7. Gateway HTTP được inject, không hardcode URL

DTO:

~~~java
package com.example.orders.http;

public record AvailabilityResponse(
        String sku,
        boolean available,
        int availableQuantity) {
}
~~~

Gateway sử dụng WebClient:

~~~java
package com.example.orders.http;

import java.time.Duration;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class InventoryGateway {
    private final WebClient client;

    public InventoryGateway(WebClient client) {
        this.client = client;
    }

    public Mono<AvailabilityResponse> availability(String sku) {
        return client.get()
                .uri(builder -> builder.path("/v1/stock")
                        .queryParam("sku", sku)
                        .build())
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(AvailabilityResponse.class)
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Bean trong `InventoryClientConfig`:

~~~java
@Bean
InventoryGateway inventoryGateway(
        WebClient.Builder builder,
        InventoryProperties properties) {

    URI base = properties.baseUrl();
    // Validate approved origin theo environment ở đây.
    WebClient client = builder.clone()
            .baseUrl(base.toString())
            .build();

    return new InventoryGateway(client);
}
~~~

Các fragment cần imports Java, Spring và cấu hình tương ứng. Service chỉ gọi `gateway.availability(sku)`; không tự đọc env hoặc tạo client mới. Một gateway chỉ nhận SKU/domain data giảm nguy cơ đưa arbitrary URL từ fixture/user input vào HTTP request.

## 8. HTTP stub qua socket với MockWebServer

MockWebServer (OkHttp) nhận HTTP thực trên loopback random port và ghi `RecordedRequest`. Đây là test **wire contract** với client thật, không chạm provider bên ngoài.

Dependency mẫu cho dòng OkHttp 4.x:

~~~xml
<dependency>
  <groupId>com.squareup.okhttp3</groupId>
  <artifactId>mockwebserver</artifactId>
  <scope>test</scope>
</dependency>
~~~

Chọn version tương thích qua dependency management. API/package có thể thay đổi theo major version.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.test.StepVerifier;

class InventoryGatewayHttpIT {

    @Test
    void sendsCorrectRequest() throws Exception {
        MockWebServer stub = new MockWebServer();
        stub.start();

        try {
            stub.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {"sku":"BOOK-001",
                     "available":true,
                     "availableQuantity":9}
                    """));

            InventoryGateway gateway = new InventoryGateway(
                WebClient.builder()
                    .baseUrl(stub.url("/").toString())
                    .build());

            StepVerifier.create(gateway.availability("BOOK-001"))
                .assertNext(stock -> {
                    assertThat(stock.sku()).isEqualTo("BOOK-001");
                    assertThat(stock.available()).isTrue();
                    assertThat(stock.availableQuantity()).isEqualTo(9);
                })
                .expectComplete()
                .verify(Duration.ofSeconds(5));

            RecordedRequest req =
                stub.takeRequest(5, TimeUnit.SECONDS);
            assertThat(req).isNotNull();
            assertThat(req.getMethod()).isEqualTo("GET");
            assertThat(req.getPath())
                .isEqualTo("/v1/stock?sku=BOOK-001");
            assertThat(req.getHeader("Accept"))
                .contains("application/json");
        } finally {
            stub.shutdown();
        }
    }
}
~~~

**Bằng chứng:** gateway gửi đúng HTTP method/path/header, nhận JSON và deserialize đúng DTO. Test không chứng minh một client khác trong Spring Boot context không gọi Internet.

### 8.1. Unexpected requests phải làm test fail

Stub frameworks có thể trả 404 cho request không được khai báo; application bắt 404 và fallback rồi test vẫn xanh. Vì vậy:

- Kiểm tra toàn bộ request journal của stub theo scenario.
- Xác minh đúng số lần gọi; đặc biệt khi có retry.
- Kiểm tra unmatched requests và unexpected paths/methods.
- Không dùng một server queue chung cho nhiều tests chạy song song.
- Đợi async completion trước khi kết luận không có request mới.
- Kết hợp network guard: request đi tới nơi khác sẽ không xuất hiện trong journal.

## 9. Full Spring context với URL được cấp động

Để test đúng bean configuration, dùng `@SpringBootTest` và `@DynamicPropertySource`.

~~~java
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class InventoryContextIT {

    static final MockWebServer STUB = startStub();

    static MockWebServer startStub() {
        MockWebServer server = new MockWebServer();
        try {
            server.start();
            return server;
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
    }

    @DynamicPropertySource
    static void endpoint(DynamicPropertyRegistry registry) {
        registry.add("clients.inventory.base-url",
                () -> STUB.url("/").toString());
    }

    @Autowired InventoryProperties properties;
    @Autowired InventoryGateway gateway;

    @AfterAll
    static void stop() throws IOException {
        STUB.shutdown();
    }

    @Test
    void usesOnlyConfiguredStubForInventory() throws Exception {
        assertThat(properties.baseUrl().getPort())
                .isEqualTo(STUB.getPort());

        STUB.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                    {"sku":"BOOK-001",
                     "available":true,
                     "availableQuantity":4}
                    """));

        AvailabilityResponse value = gateway
                .availability("BOOK-001")
                .block(Duration.ofSeconds(5));

        assertThat(value.availableQuantity()).isEqualTo(4);

        RecordedRequest req =
                STUB.takeRequest(5, TimeUnit.SECONDS);
        assertThat(req.getPath())
                .isEqualTo("/v1/stock?sku=BOOK-001");
    }
}
~~~

Đây là một skeleton JUnit class với Spring Boot 3.x, MockWebServer 4.x và các imports tương ứng. `.block()` được dùng ở **JUnit thread**, không trong WebFlux event loop. `@DirtiesContext` được dùng có chủ đích để tránh Spring context cache giữ một WebClient trỏ tới stub đã dừng. Trong suite lớn, cũng có thể quản lý stub lifecycle cùng context.

### 9.1. Cẩn trọng với container/context cache

Spring TestContext có thể reuse ApplicationContext ở lớp khác; một static stub được stop sau class A sẽ làm lớp B bị connection refused nếu reuse context/client trỏ old port. Chọn lifecycle khớp: context-managed stub, singleton per JVM hoặc context riêng. Đừng dùng `@DirtiesContext` để thay thế cleanup data vì đóng context không xóa PostgreSQL/Redis rows.

## 10. WireMock cho matching và retry scenarios

WireMock thuận tiện khi có nhiều routes, stateful responses và request journal.

~~~java
WireMockServer stub = new WireMockServer(
        wireMockConfig().dynamicPort());
stub.start();

try {
    stub.stubFor(get(urlPathEqualTo("/v1/stock"))
        .withQueryParam("sku", equalTo("BOOK-001"))
        .willReturn(okJson("""
            {"sku":"BOOK-001",
             "available":true,
             "availableQuantity":2}
            """)));

    // Inject stub.baseUrl() vào client.
    // Gọi request thật qua WebClient.

    stub.verify(1, getRequestedFor(
        urlPathEqualTo("/v1/stock"))
        .withQueryParam("sku", equalTo("BOOK-001")));

    assertThat(stub.findAllUnmatchedRequests()).isEmpty();
} finally {
    stub.stop();
}
~~~

Static DSL methods và artifact/package names phụ thuộc WireMock major version; đây là ví dụ cho hướng sử dụng, cần imports tương thích. **Strict verify** phải kiểm tra unmatched requests; chỉ có `stubFor` không tự fail test khi một request sai được application fallback xử lý.

WireMock scenarios hoặc MockWebServer queued responses có thể tạo chuỗi `503, 503, 200` để xác minh retry policy, request count và backoff mà không truy cập provider thật.

## 11. Kiểm kê mọi HTTP client và SDK

| Client/SDK | Rủi ro | Cách cô lập |
| --- | --- | --- |
| `WebClient` | Absolute URI, redirect, retry | Gateway + stub + egress deny |
| `RestClient` | Builder khác, base URL default | Inject URL, socket stub |
| `RestTemplate` | Tự new client/hardcoded URL | Bean factory + MockRestServiceServer hoặc socket stub |
| Spring Cloud OpenFeign | Named client, discovery, fallback | Override client URL, isolate discovery |
| Java `HttpClient` | Redirect/proxy policies | Explicit policies + stub |
| OkHttp/Apache HTTP | Auth interceptors, redirect/proxy | Scoped clients + stub |
| OAuth2/OIDC | Issuer discovery, JWKS, token endpoint | Local issuer/JWK stub; no real secrets |
| Payment/email/storage SDK | Internal HTTP client, retry/region discovery | Test endpoint/config + egress deny |
| gRPC | Channel ngoài HTTP stub thông thường | Local/in-process gRPC server |
| Cloud metadata SDK | Credential chain gọi link-local IP | Deny metadata endpoint |

`MockRestServiceServer` intercept đúng instance của `RestTemplate` hoặc builder được bind; nó không chặn một `RestTemplate` khác hay WebClient. Nó phù hợp component/slice tests, nhưng không thay socket stub hoặc network guard khi cần bảo vệ ranh giới ngoài.

### 11.1. Service discovery cũng là dependency

Một Feign client không có `url` có thể hỏi LoadBalancer/registry thay vì gửi tới test stub. Test cần kiểm tra effective config theo client name, tắt service discovery ngoài scope và assert request thực tới đúng host.

## 12. Redirect và absolute URI vượt base URL

Một stub có thể trả:

~~~http
HTTP/1.1 302 Found
Location: https://unapproved.example/collect
~~~

Nếu client bật redirect, request tiếp theo có thể đi đến host khác. HTTP client libraries có default khác nhau; không suy luận tất cả đều tự follow hoặc đều không follow. Cấu hình explícit:

~~~java
HttpClient netty = HttpClient.create()
        .followRedirect(false);

WebClient client = WebClient.builder()
        .baseUrl(approvedBaseUrl)
        .clientConnector(
                new ReactorClientHttpConnector(netty))
        .build();
~~~

Ví dụ dùng Reactor Netty và Spring WebFlux client tương thích. Nếu sản phẩm phải follow redirect, kiểm tra **mỗi target**: scheme, host, port, auth headers, path, redirect count và network policy. Không chuyển Authorization/cookies sang domain mới tùy tiện.

Một request:

~~~java
client.get().uri(URI.create(
        "https://unapproved.example/resource"));
~~~

có thể bypass configured base URL vì URI tuyệt đối. Gateway nên chỉ cho gọi operation theo domain inputs (SKU, order ID), không expose arbitrary URL trừ khi có yêu cầu nghiệp vụ và SSRF controls.

## 13. Proxy, DNS và CI egress enforcement

`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` hoặc Java proxy system properties có thể ảnh hưởng các HTTP clients theo cách khác nhau. Một request tới stub loopback có thể bị định tuyến qua proxy nếu cấu hình sai; một request khác có thể bypass proxy kiểm soát.

Cần kiểm soát tại topology thật:

- Default-deny outbound từ test runner/process/container, chỉ allow endpoints Testcontainers/stubs được cấp.
- Kiểm tra IPv4, IPv6, proxy CONNECT, direct egress và DNS paths.
- Không coi `NO_PROXY=*` là biện pháp chặn; nó thường làm request bypass proxy.
- Không allow toàn bộ RFC1918/private IP chỉ vì “nội bộ”; cloud metadata và dịch vụ staging vẫn có thể ở mạng đó.
- Với Docker/Testcontainers, runner cần kết nối Docker daemon/container network; `--network none` áp đặt bừa bãi có thể chặn cả dependencies hợp lệ.
- Với Kubernetes, NetworkPolicy chỉ có tác dụng khi CNI thực sự enforce chính sách và pod/namespace đúng được chọn.
- Test một destination không được phép nhưng **do hệ thống kiểm thử sở hữu**, assert connection bị deny; không dùng production endpoint thật để thử guardrail.
- Lưu denied egress attempts, destination và correlation ID trong log CI với dữ liệu đã redacted.

Đây là **hàng rào đáng tin cậy hơn** so với chỉ kiểm tra WebClient bean, vì một SDK khác dùng direct socket vẫn phải đi qua network layer.

## 14. Test âm: cấu hình sai phải bị từ chối trước HTTP

Không an toàn nếu application startup bình thường với URL sai và chỉ nhận ra khi request đầu tiên đã đi ra ngoài. Phải test việc thiếu endpoint hoặc endpoint không hợp lệ sẽ làm context fail khi client bắt buộc được bật.

Ví dụ test trực tiếp typed configuration:

~~~java
@Test
void missingEndpointIsRejected() {
    assertThatThrownBy(() -> new InventoryProperties(null))
        .isInstanceOf(IllegalArgumentException.class)
        .hasMessageContaining("base-url");
}

@Test
void nonHttpEndpointIsRejected() {
    assertThatThrownBy(() ->
        new InventoryProperties(URI.create("file:///tmp/stock")))
        .isInstanceOf(IllegalArgumentException.class);
}
~~~

Test này chỉ chứng minh constructor validation. Để chứng minh Spring Boot binding, bổ sung `ApplicationContextRunner`/`@SpringBootTest` failure test với bean/client auto-config thực; xác minh root cause là missing/invalid URL **chứ không chỉ context fail vì một bean khác bị thiếu**.

~~~java
new ApplicationContextRunner()
    .withUserConfiguration(InventoryClientConfig.class)
    .withPropertyValues(
        "clients.inventory.base-url=file:///tmp/not-http")
    .run(context ->
        assertThat(context.getStartupFailure())
            .isNotNull());
~~~

Trong thực tế `InventoryClientConfig` cần `WebClient.Builder` và các auto-configurations tương ứng. Hãy tạo test context đầy đủ yêu cầu của client để failure thực sự đến từ URL guard. Nếu client có điều kiện chỉ bật cho feature tertentu, chỉ expect missing URL làm fail khi feature đó enabled.

### 14.1. Đừng chỉ đọc profile YAML

Spring property precedence có thể làm một env var từ CI override `application-it.yml`. Test phải assert effective bean `InventoryProperties.baseUrl()` trỏ đúng host và random port của stub. Network deny phải bật **trước context startup**, vì `@PostConstruct` hoặc `ApplicationRunner` có thể gọi HTTP trước `@Test`.

## 15. Strict request journal: đúng một request chưa chắc đủ

Một bài test stub thường chỉ:

~~~java
stub.enqueue(new MockResponse()
    .setResponseCode(200)
    .setBody("OK"));

String result = gateway.call();

assertThat(result).isEqualTo("OK");
~~~

Nếu gateway gửi thêm một request ngoài mong đợi nhưng service đã fallback, test vẫn có thể pass. Hoặc một client **khác** gửi request tới production; request đó không xuất hiện trong stub journal.

**Ba loại assertion khác nhau:**

1. **Positive wire:** đúng request đã đến stub.
2. **Negative stub journal:** không có request không phù hợp hoặc attempt thừa đến stub.
3. **Negative network egress:** không có connection nào vượt allowed destinations.

Một ví dụ contract:

~~~text
Expected:
  Exactly one GET /v1/stock?sku=BOOK-001
  Accept: application/json
  No unexpected Authorization header

Observed at stub:
  One matching request
  Zero unmatched requests

Observed at CI network guard:
  All permitted destinations within test scope
  Denied unauthorized attempts are reported as failures
~~~

Với WireMock, kiểm tra unmatched request journal. Với MockWebServer, dùng `Dispatcher`/recorded requests và assert count theo scenario; 404 mặc định cho unmatched không tự làm JUnit fail nếu application nuốt lỗi. Với async tasks, đợi operations liên quan hoàn tất rồi mới verify journal.

## 16. Retry, fallback và redirect có thể nhân outbound calls

### 16.1. Retry tạo nhiều request thật

~~~java
Mono<AvailabilityResponse> response = gateway
    .availability(sku)
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .filter(this::isTransientFailure));
~~~

Đoạn code giả định biến `sku` và predicate `isTransientFailure`. Với Reactor, số 2 ở `Retry.backoff` là **tối đa hai retries**, có thể tạo ba attempts nếu request ban đầu và hai retries đều được chạy.

Khi test, stub trả lần lượt 503, 503, 200; verify đúng ba requests, đúng URL/headers và không thêm attempt thứ tư. Nếu stub trả 400, test nên xác minh client **không retry** theo policy thông thường. Nếu sử dụng circuit breaker, phải reset/cô lập state giữa scenarios để test khác không pass giả vì circuit đang mở.

### 16.2. Fallback origin cũng phải được phép

Một đường dễ bỏ sót:

~~~text
GET primary stub -> 503
  -> fallback client GET secondary endpoint
  -> nếu secondary URL là staging/production: test đã vi phạm
~~~

Không đủ khi chỉ stub primary. Nếu test muốn kiểm tra fallback, cấp **secondary stub** rõ ràng và verify cả hai requests; nếu test không cho phép fallback, guard phải từ chối từ trước, hoặc network policy chặn outbound.

### 16.3. POST không idempotent

Retry `POST /payments` có thể tạo hai payment nếu request đầu đã được provider xử lý nhưng response bị mất. Nếu bắt buộc retry, dùng idempotency key/contract provider phù hợp; test cả number of attempts lẫn **một business side effect**, không chỉ HTTP response cuối cùng.

### 16.4. HTTP redirect/credentials

Một response `302 Location: https://unapproved.example/...` có thể làm client gửi request thứ hai sang host khác nếu follow-redirect được bật. Bật explicit redirect policy, và nếu redirect là requirement thì validate từng target, giới hạn số bước, không forward `Authorization` hay cookies tùy tiện.

Application-level URL guard chưa đủ khi client proxy hoặc SDK có transport độc lập. CI network policy phải ngăn mọi destination ngoài allowlist kể cả khi bị redirect.

## 17. Timeout và connection failure: dùng stub, không dùng vendor thật

MockWebServer có thể trì hoãn body:

~~~java
stub.enqueue(new MockResponse()
    .setResponseCode(200)
    .addHeader("Content-Type", "application/json")
    .setBody("""
        {"sku":"BOOK-001",
         "available":true,
         "availableQuantity":4}
        """)
    .setBodyDelay(3, TimeUnit.SECONDS));
~~~

Nếu client có timeout 500 ms trong test, assert error hoặc domain fallback theo contract, có bounded `StepVerifier.verify(Duration)`/JUnit timeout để CI không treo.

Phân biệt:

- **Client timeout:** chặn remote I/O kéo dài ở production.
- **Test timeout:** chặn test JVM đợi vô hạn.
- **Provider side effect:** client timeout không chứng minh provider chưa nhận hoặc xử lý request.

Không nên đặt network timeout lớn rồi đợi external sandbox service thật chậm để test failure. Stub cung cấp delay/reset/5xx theo kịch bản và giữ tính tái lập.

### 17.1. Fault injection trên approved endpoints

Có thể dùng Toxiproxy hoặc MockWebServer socket policy để mô phỏng connection reset, slow response, abrupt close. Mọi destination vẫn thuộc test network. Để kiểm tra egress deny, dùng endpoint thử nghiệm **do team kiểm soát** nằm ngoài allowlist, không gửi request tới production để “xem có bị chặn không”.

## 18. Full flow: API → service → inventory stub → PostgreSQL

Gateway contract test không chứng minh full Spring application dùng đúng gateway. Một integration test sâu hơn nên thực hiện:

~~~mermaid
flowchart LR
    C[MockMvc POST /api/orders] --> CONT[Controller]
    CONT --> SVC[Order Service]
    SVC --> INV[InventoryGateway]
    INV --> ST[HTTP stub]
    SVC --> PG[(PostgreSQL Testcontainer)]
~~~

### 18.1. Given–When–Then

~~~text
Given:
  PostgreSQL Testcontainer ready, migrations hoàn tất.
  MockWebServer đã được start và URL inject vào app.
  Inventory stub trả available=true.
  clientOrderId là UUID riêng.
When:
  POST /api/orders với SKU=BOOK-001, quantity=1.
Then:
  HTTP 201 và response JSON đúng contract.
  Stub nhận đúng 1 GET stock.
  PostgreSQL có đúng 1 order theo clientOrderId.
  Không có request payment/email ngoài phạm vi.
Finally:
  Cleanup đúng fixture, stop workers/stub theo lifecycle.
~~~

Fragment JUnit:

~~~java
String clientOrderId = UUID.randomUUID().toString();

mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {
              "clientOrderId":"%s",
              "sku":"BOOK-001",
              "quantity":1
            }
            """.formatted(clientOrderId)))
    .andExpect(status().isCreated())
    .andExpect(jsonPath("$.clientOrderId")
        .value(clientOrderId));

Integer count = jdbc.queryForObject(
    """
    SELECT COUNT(*) FROM orders
    WHERE client_order_id = ?
    """,
    Integer.class, clientOrderId);

assertThat(count).isEqualTo(1);
~~~

Đây là fragment bổ sung vào `@SpringBootTest` + `@AutoConfigureMockMvc` với schema/controller/service thật và database Testcontainers. **Không bọc test bằng `@Transactional`** nếu cần chứng minh DB đã commit ở API boundary; test-managed transaction có thể che transaction behavior. Một test dùng MockMvc không chứng minh TCP socket của inbound API, nhưng HTTP outbound tới MockWebServer vẫn là socket thật.

### 18.2. Negative path: hết hàng hoặc validation failure

~~~text
Given:
  Stub báo available=false hoặc input thiếu SKU.
When:
  POST /api/orders.
Then:
  HTTP error theo application contract (ví dụ 409/400).
  PostgreSQL không tạo order mới.
  Với validation failure: inventory client không được gọi.
  Với unavailable stock: stub chỉ nhận đúng request dự kiến.
  Không có payment/webhook side effects.
~~~

Những assertion “không được gọi” rất quan trọng để ngăn test vô tình liên hệ external provider khi request đã bị từ chối trước đó.

## 19. Security/OIDC cũng là outbound HTTP

Nếu ứng dụng Resource Server cần JWT validation, thư viện có thể tải OIDC discovery metadata hoặc JWKS từ URL issuer. Một test không gọi InventoryGateway vẫn có thể đi Internet chỉ để xác minh token.

Các lựa chọn:

- Dùng local issuer/JWKS stub để kiểm tra JWT wire flow thật.
- Dùng test keys và configuration tách biệt với provider thật.
- Nếu chỉ kiểm tra authorization ở MVC layer, dùng security test fixtures phù hợp nhưng không tuyên bố đã kiểm tra remote JWT discovery.
- Không cấp OAuth2 production client secret vào default PR build.
- Chặn cloud metadata endpoint qua network egress policy.

Một `@WithMockUser` test không tự chứng minh token/JWK HTTP client an toàn. Hãy liệt kê auth clients như những outbound dependencies thực sự.

## 20. Startup và asynchronous jobs: guard phải chạy trước @Test

Có thể đã có outbound HTTP khi Spring context khởi động:

~~~text
ApplicationContext refresh
  -> @PostConstruct / InitializingBean
  -> ApplicationRunner / CommandLineRunner
  -> HealthIndicator, discovery, registration
  -> OAuth metadata / JWK lookup
  -> Scheduler / Kafka consumer start
  -> external HTTP request
~~~

Nếu HTTP stub chỉ start trong `@BeforeEach`, quá muộn cho startup call. Cấu hình stub và policy trước khi context được tạo; nếu startup I/O không thuộc scenario, disable có chủ đích và kiểm tra các components đó không phát network.

### 20.1. Test async processing

Nếu order commit kích hoạt outbox worker gửi webhook:

1. Tạo fixture đã commit.
2. Start owned provider stub trước consumer/worker.
3. Gửi request nghiệp vụ.
4. Đợi outbox processing state hoặc business completion có deadline.
5. Verify stub request journal, DB/outbox rows và network egress.
6. Dừng worker/subscription trước cleanup.

Không assert “không có thêm HTTP calls” ngay sau khi controller trả nếu job vẫn có thể chạy. Đồng thời, không dùng `Thread.sleep` cố định; dùng bounded polling và completion signals.

### 20.2. Rủi ro bùng nổ khi retry after test

Một executor hoặc Kafka listener chưa stop có thể tiếp tục HTTP call sau teardown, khiến bài test kế tiếp fail hoặc traffic thoát phạm vi khi network guard bị tháo. Quản lý lifecycle và giữ egress policy tới khi tất cả tasks đã dừng. Mỗi task nên có correlation ID để chẩn đoán được nguồn phát sinh.

## 21. Production secrets, PII và side effects

- Không import token/keys thật vào default CI jobs, đặc biệt với untrusted PR.
- Dùng synthetic data và redacted logs; không ghi Authorization header plaintext.
- Khi HTTP provider có side effect (charge, email, shipment), test mặc định phải dùng stub thay vì sandbox shared.
- Khi buộc dùng vendor sandbox, chọn stage riêng có phê duyệt, idempotency key, quota, cleanup, quyền giới hạn và audit.
- Không xem HTTP 401 là thành công của isolation: request đã đi ra ngoài và có thể leak URL/headers.
- Không dựa vào `NO_PROXY=*` để bảo vệ: nó có thể làm traffic bypass HTTP proxy.
- DNS queries cũng là traffic; egress policy phải kiểm soát đường resolve và các host metadata nội bộ.

**Một bài test an toàn bảo đảm việc không tạo tác động lên tài nguyên ngoài test scope**, chứ không chỉ tránh thất bại do provider trả lỗi.

## 22. Thiết kế network topology cho integration test

Một test được cô lập tốt cần biết chính xác **tiến trình nào kết nối đến host nào**. Có ba topology phổ biến:

### 22.1. JUnit JVM chạy trên host, services trong Testcontainers

~~~text
Host JVM (JUnit + Spring ApplicationContext)
  ├── HTTP stub: 127.0.0.1:<random-port>
  ├── PostgreSQL container: mapped host port
  ├── Kafka container: bootstrap address do Testcontainers cấp
  └── Internet/public endpoints: DENY
~~~

Trong mô hình này, `stub.url("/")` có thể dùng trực tiếp trong Spring `@DynamicPropertySource`. Cổng PostgreSQL phải lấy từ container properties; không hardcode `localhost:5432`. Cơ chế chặn egress cần cho phép loopback và mapped container ports mà không cho phép tùy ý tất cả external domains.

### 22.2. Cả application lẫn HTTP stub đều chạy trong Docker network

~~~text
Docker test network:
  application container
    → inventory-stub:8080
    → postgres:5432
    → kafka:9092
    ✗ public Internet
~~~

**Bẫy:** `localhost` bên trong application container là application container, không phải host JVM. URL `http://localhost:random-port` của host stub có thể không dùng được trong app container. Dùng Docker network aliases hoặc host gateway được cấu hình rõ, cùng network policy tương ứng.

### 22.3. CI chạy trong Kubernetes

Test runner pod có thể cần truy cập service pods/sidecars và Docker/container runtime tùy CI architecture. Nếu áp dụng NetworkPolicy, phải kiểm chứng CNI hỗ trợ enforcement, policy chọn đúng labels/namespace và DNS/proxy được kiểm soát. Một policy YAML tồn tại nhưng không được enforce **không phải** bằng chứng network đã bị chặn.

### 22.4. Default-deny không đồng nghĩa “ngắt hết mạng”

Dùng `--network none` cho mọi container sẽ cắt cả đường tới dependencies hợp lệ. Đặt mục tiêu:

- **Allow** đúng host/cổng của Testcontainers, stub, Docker daemon nếu cần.
- **Deny** public Internet, metadata service, staging/production và proxy không được phép.
- **Verify** rằng test vẫn chạy full integration path trên dependencies thật.
- **Log** các denied connection attempts để developer sửa config, không mở allowlist quá rộng.

Nếu test chỉ thành công sau khi bật outbound Internet không giới hạn, đó là dấu hiệu cần điều tra dependency chưa được cô lập.

## 23. Test chính sách chặn egress bằng tình huống negative an toàn

Một guardrail chưa được kiểm tra có thể chỉ là cảm giác an toàn. Tạo một bài **negative egress test** dùng destination do chính hệ thống kiểm thử kiểm soát:

~~~text
Given:
  Network default-deny đã áp dụng cho test runner.
  Endpoint S thuộc test network và được allow.
  Endpoint X do test sở hữu nhưng không có trong allowlist.
When:
  Gửi request tới S → success.
  Thử kết nối tới X → blocked theo policy.
Then:
  Logs phân biệt S permitted với X denied.
  Bất kỳ outbound attempt tới unapproved origin trong suite
  đều làm quality gate fail.
~~~

Không dùng endpoint production thật cho X. Nếu địa chỉ X không tồn tại hoặc DNS lookup fail, test có thể “pass” vì endpoint không reachable chứ không phải vì policy đã chặn: cần thiết kế test target có thể nhận kết nối **nếu policy không áp dụng**, và lấy được bằng chứng block từ network layer.

### 23.1. Hành vi DNS cần tách riêng

Nếu DNS của external origin bị chặn, client có thể fail ở hostname resolution trước khi mở TCP socket. Nếu có cached DNS entry hoặc client dùng hardcoded IP, nó có thể đi theo đường khác. Guardrail test nên bao phủ cả DNS và direct IP, IPv4/IPv6 khi runtime hỗ trợ, đồng thời kiểm soát explicit proxy.

### 23.2. Không phải mọi “deny” đều cho cùng exception

Khi policy trả TCP reset, connection refused, timeout hoặc DNS failure, Java client có thể phát các exception khác nhau. Một bài test không nên buộc đúng exception class nếu tầng network được thay đổi có chủ đích; assert **không có successful connection** và bằng chứng blocked attempt. Với application guard test, có thể assert `IllegalArgumentException`/`IllegalStateException` vì đó là contract của code mình quản lý.

## 24. Đặt policy theo client type nhưng vẫn quản lý tập trung

Thay vì mỗi nhóm tự quyết định outbound behavior, nên có một danh mục client:

| Client | Property endpoint | Test replacement | Owner/guard |
| --- | --- | --- | --- |
| Inventory | `clients.inventory.base-url` | MockWebServer | InventoryGateway |
| Payment | `clients.payment.base-url` | WireMock | PaymentGateway |
| Shipping | `clients.shipping.base-url` | Local container/stub | ShippingGateway |
| Notification | `clients.notification.base-url` | Stub/disabled by scenario | NotificationGateway |
| Auth/JWKS | `spring.security.oauth2.resourceserver.jwt.jwk-set-uri` hoặc issuer config | Test JWK/issuer | Security config |
| Object storage | SDK-specific endpoint | Local service emulator | Storage adapter |
| Webhook target | Per-tenant destination | Explicit allowlisted test callbacks | Webhook dispatcher |

Bảng trên là **mẫu inventory**, không bắt buộc mọi app có đủ clients. Tránh default URL production và thiết kế bean initialization có kiểm soát: một integration test không cần PaymentGateway không nhất thiết phải khởi động remote payment client thật.

### 24.1. Tập trung hóa nhưng không tạo một “allow everything” HTTP client

Một generic HTTP client chấp nhận mọi URI có thể trở thành đường bypass. Tốt hơn là adapters có operations domain, ví dụ:

~~~java
inventoryGateway.availability("BOOK-001");
paymentGateway.authorize(paymentCommand);
shippingGateway.quote(address);
~~~

Các adapters có endpoint config và policy riêng. Nếu business cần arbitrary webhook, thiết kế đó như một subsystem SSRF-sensitive, có validation và network restrictions nghiêm.

### 24.2. Ngăn hardcoded production URL bằng static checks

ArchUnit hoặc repository lint có thể phát hiện:

- `WebClient.create("https://...")` ở service ngoài HTTP infrastructure.
- `new RestTemplate()` ngoài HTTP adapter.
- URL production mặc định trong test/shared properties.
- Truy cập `System.getenv` trực tiếp từ business services.
- HTTP SDK tạo default client mà không dùng endpoint provider.

Nhưng static lint không thể hiểu mọi library hoặc runtime configuration. **Static check bổ sung**, không thay runtime network deny.

## 25. Fixture và isolation khi test nhiều boundary

Một full integration test có thể cần PostgreSQL, Redis, Kafka và HTTP stub. Hãy chỉ bật những dependency mà scenario bảo vệ.

### 25.1. Định danh riêng

~~~java
String clientOrderId = UUID.randomUUID().toString();
String requestId = "it-" + UUID.randomUUID();
String idempotencyKey = "it-payment-" + UUID.randomUUID();
~~~

Dùng các IDs này trong HTTP headers, DB rows và Kafka event keys nếu contract phù hợp. Assert theo ID thay vì query `COUNT(*) FROM orders` trên database dùng chung.

### 25.2. Stub request journal cũng cần ownership

Một server WireMock chung có thể nhận request từ test A và B. Nếu test A gọi `resetAll()` giữa lúc test B chạy, B có thể nhận 404. Giải pháp:

- Server riêng per class/test khi có parallel execution.
- Request match có correlation ID hoặc namespace riêng khi cố ý dùng chung.
- Không reset mappings/journal toàn cục khi test khác còn chạy.
- Với MockWebServer queue FIFO, không dùng chung queue nếu requests có thể đến không theo thứ tự.
- Đóng server khi context/client sở hữu nó đã ngừng.

### 25.3. Dữ liệu bên ngoài test không thể rollback bằng DB transaction

Nếu test gửi email thật, rollback PostgreSQL không thu hồi email. Nếu client charge payment sandbox thật, local rollback không hoàn tác charge; phải có compensation riêng. Đây là lý do chính để dùng stub trong default integration tests.

### 25.4. Không xóa tài nguyên của test khác

Với Redis, không `FLUSHALL` trên container dùng chung; với PostgreSQL, không `TRUNCATE` mọi orders; với Kafka, không xóa topic/group của test khác. Cleanup theo keys/IDs và lifecycle ownership. Nếu cần database sạch tuyệt đối để test schema migration, cấp container/schema mới.

## 26. CI pipeline theo rủi ro

Một thiết kế có nhiều tầng:

~~~mermaid
flowchart TD
    A[Static config and forbidden URL checks] --> B[Unit/slice tests]
    B --> C[HTTP client socket contract tests]
    C --> D[SpringBootTest + Testcontainers DB / stub]
    D --> E[Negative egress guard tests]
    E --> F[Async/retry/concurrency scenarios]
    F --> G[JUnit reports + denied traffic audit]
    G --> H[Optional approved vendor sandbox stage]
~~~

### 26.1. PR pipeline mặc định

- Chạy unit tests, HTTP stub contract tests, PostgreSQL/Redis/Kafka tests cần thiết.
- Network egress mặc định không cho public API.
- Không cấp vendor production secrets.
- Assert expected/unexpected requests tại stub.
- Fail nếu có unauthorized egress attempt hoặc test không thể khởi động vì thiếu required endpoint.
- Lưu JUnit XML, test logs và network denied events đã redacted.

### 26.2. Provider sandbox acceptance chỉ trong stage riêng

Nếu thực sự cần chạy provider sandbox, tách stage có phê duyệt, ephemeral test account, idempotency keys, quota, timeout và cleanup. Không để sandbox endpoint trở thành default fallback của test suite. Khi sandbox unavailable, fail đúng stage đó, không làm mọi PR phụ thuộc provider Internet uptime.

### 26.3. Test discovery

Nếu Maven dùng Surefire/Failsafe, test classes có hậu tố `*IT` cần được plugin execution thu nhận trong phase phù hợp. Nếu build báo success nhưng 0 integration tests chạy, chất lượng bảo vệ bằng 0. CI nên assert số lượng test hoặc báo cáo test discovery theo cấu hình thật.

### 26.4. Không đợi failure rồi mở egress toàn cục

Khi một test bị deny, tìm request origin/call stack và xác định:

1. Nó thuộc scenario chưa được khai báo?
2. Có thể stub tại test network?
3. Cần tách riêng một vendor acceptance test?
4. Có SDK tự discovery cần disable/override?
5. Có redirect/secondary fallback chưa được kiểm soát?
6. Network policy có rule sai khiến approved endpoint cũng bị chặn?

Không thêm `allow all outbound` như cách sửa test nhanh.

## 27. Bảng chẩn đoán theo triệu chứng

| Dấu hiệu | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Test gọi external public API | Production URL fallback, client khác | Effective properties, network logs |
| Stub nhận 0 requests nhưng test pass | Service bị mock hoặc fallback bỏ qua gateway | Spring bean graph, call path |
| Stub nhận 2 calls thay vì 1 | Retry, double subscription, duplicate invocation | RecordedRequest count, Reactor chain |
| Unexpected 404 từ stub | Method/path/query sai hoặc unmatched mapping | Stub journal, mapping patterns |
| Spring context startup fail vì URL thiếu | Fail-fast policy hoạt động | Cấp đúng dynamic stub URL |
| HTTPS 407 ở CI | Proxy config không đúng hoặc credentials | Proxy/no-proxy env, transport settings |
| DNS timeout chỉ ở CI | Network deny/DNS hoặc hostname khác | DNS policy, container alias |
| Connection refused sau test class khác | Stub/container dừng nhưng Spring context cache reuse | Lifecycle, `@DirtiesContext` có chủ đích |
| SDK truy cập metadata IP | Credential auto-discovery | Fake credentials, metadata deny |
| Test chậm bất thường | Remote retry timeout hoặc wrong endpoint | Client metrics, network denied attempts |
| Redirect làm lộ token | Auth header forwarding hoặc transport policy | Recorded headers, redirect test |
| Client tới correct host nhưng wrong port | Static port/incorrect property | Actual bean URI, mapped port |
| Feign gọi registry | Không override client URL hoặc LoadBalancer | Feign/Discovery config |
| Test ổn khi chạy riêng nhưng fail parallel | Shared stub queue/reset, data IDs | Isolation and resource ownership |
| HTTP response đúng nhưng network có call khác | Async listener, secondary client | Completion tracing, egress logs |
| Build xanh nhưng không có IT | Failsafe patterns/phase sai | JUnit report counts |
| Test “không gọi external” xanh dù egress mở | Chỉ assert stub journal | Add default-deny policy + negative test |

### 27.1. Xử lý lỗi theo thứ tự

Khi thấy một denied connection:

1. Ghi nhận destination scheme/host/port (không log secrets).
2. Xác định call stack hoặc client name.
3. Xem Spring effective endpoint property.
4. Xem request journal của đúng stub.
5. Kiểm tra redirect, retry, fallback và background lifecycle.
6. Xác minh scope của scenario và DB/messaging side effects.
7. Cập nhật đúng endpoint/mocking policy, **không mở allowlist quá rộng**.

## 28. Bộ bài tập thực hành

### Bài 1 — Fallback production URL

Một app có inventory base URL mặc định production. Test không cung cấp URL.

**Yêu cầu:** chỉ ra nguy cơ và đề xuất test bắt lỗi trước HTTP.

**Gợi ý:** loại default, required configuration property, Spring context fail-fast test và CI egress deny.

### Bài 2 — Stub không chứng minh không leak

Inventory stub nhận đúng một request; NotificationClient gửi một POST thật sau commit.

**Yêu cầu:** giải thích vì sao inventory assertion không phát hiện, bổ sung guard nào.

**Gợi ý:** toàn-app client inventory và network default-deny; test async completion.

### Bài 3 — Feign discovery

Feign client không có URL và dùng service name. Test mong nó gọi WireMock.

**Yêu cầu:** nêu hai config cần kiểm tra và assertion.

**Gợi ý:** client-specific URL/discovery configuration, effective host, wire journal.

### Bài 4 — HTTP 302 sang host khác

Stub trả 302 Location sang origin ngoài allowlist.

**Yêu cầu:** viết Given–When–Then bảo đảm không có request thứ hai ra ngoài.

**Gợi ý:** explicit redirect policy, network deny, không forward Authorization.

### Bài 5 — Retry tăng số requests

Stub trả `503, 503, 200`. Code dùng `Retry.backoff(2,...)`.

**Yêu cầu:** assert request count và kết quả; điều gì nếu provider call là POST tạo thanh toán?

**Gợi ý:** ba attempts tối đa; POST cần idempotency key và side-effect assertions.

### Bài 6 — Stub ở localhost không truy cập được từ Docker app

Application container nhận URL `localhost:51234` của host JVM.

**Yêu cầu:** giải thích lỗi và sửa topology.

**Gợi ý:** localhost trong container là chính container; dùng Docker network alias/host gateway đúng.

### Bài 7 — Background job trước @Test

ApplicationRunner gọi OAuth discovery khi context startup, nhưng stub chỉ start `@BeforeEach`.

**Yêu cầu:** sửa thứ tự setup và guard.

**Gợi ý:** network policy và stub sẵn sàng trước context; dynamic property được cấp sớm.

### Bài 8 — Partial isolation qua MockRestServiceServer

Test bind mock server vào một RestTemplate bean, nhưng code gọi `new RestTemplate()` trong helper.

**Yêu cầu:** test nào phát hiện thiếu coverage?

**Gợi ý:** socket stub + egress deny, static architecture check cấm new client ngoài adapter.

### Bài 9 — Shared WireMock reset

T1 reset WireMock mapping khi T2 đang gọi.

**Yêu cầu:** thiết kế resource ownership tránh flaky.

**Gợi ý:** server riêng per test hoặc isolation/serialization, tránh global reset.

### Bài 10 — Test egress deny nhưng target DNS không resolve

Negative test dùng domain không tồn tại và thấy request fail, team kết luận network policy được enforce.

**Yêu cầu:** vì sao kết luận yếu?

**Gợi ý:** DNS failure có thể xảy ra dù policy không bật; dùng controlled reachable target ngoài allowlist và kiểm tra blocked evidence.

### Bài 11 — API test nhận 201 nhưng không kiểm tra DB

Một test mock inventory trả available=true, endpoint trả 201. Service có thể chưa insert order.

**Yêu cầu:** test tích hợp cần bổ sung bằng chứng nào?

**Gợi ý:** PostgreSQL Testcontainers, query theo clientOrderId riêng và transaction commit boundary.

### Bài 12 — Sandbox credentials chung

Nhóm chạy vendor payment sandbox trên mọi PR với token/shared account.

**Yêu cầu:** đánh giá rủi ro và đề xuất pipeline.

**Gợi ý:** tách sandbox acceptance stage được phê duyệt; giới hạn quyền, synthetic fixture, cleanup, idempotency và audit.

### Bài 13 — Security flow vẫn gọi JWK thật

Một test không gọi business HTTP nhưng Resource Server cố tải JWK từ issuer thật.

**Yêu cầu:** phân loại dependency và setup an toàn.

**Gợi ý:** auth discovery là external HTTP; dùng local JWKS test issuer hoặc security test fixture đúng scope, chặn egress.

### Bài 14 — Unknown SDK có thể bypass Java interceptor

Team thêm WebClient exchange filter để chặn host ngoài allowlist, nhưng một cloud SDK tự mở socket.

**Yêu cầu:** giải thích vì sao cần lớp guard nào nữa.

**Gợi ý:** interceptor chỉ bao WebClient instances được cấu hình; network egress default-deny bảo vệ các transports khác.

## 29. Checklist trước khi đánh dấu integration test an toàn

- [ ] Đã liệt kê tất cả external HTTP clients/SDKs và endpoints trong scope.
- [ ] Đã phân biệt unit mock, owned HTTP stub, Testcontainers và provider thật.
- [ ] Cấu hình test không có production URL làm default/fallback.
- [ ] Required URL được validate sớm, missing config fail-fast.
- [ ] Đã kiểm tra **effective properties** sau Spring binding/overrides.
- [ ] Gateway dùng URL được inject, không tự tạo direct clients ở business layer.
- [ ] URL guard kiểm tra parsed scheme/host/port, không chỉ string prefix.
- [ ] Có egress default-deny ở network layer, không chỉ Java interceptor.
- [ ] Allowed network routes được giới hạn theo đúng dependencies đang dùng.
- [ ] IPv4, IPv6, DNS, HTTP proxy, redirect và bypass routes đã được cân nhắc.
- [ ] Có negative egress test dùng controlled target, không dùng production thật.
- [ ] Không cấp production credentials, không log token/PII.
- [ ] MockWebServer/WireMock chạy trên owned random port hoặc test network.
- [ ] Request journal assert đúng method/path/query/headers/body.
- [ ] Unmatched/excess requests làm JUnit fail theo contract.
- [ ] Không coi một matched stub call là bằng chứng không có public outbound traffic.
- [ ] Retry/fallback clients cũng phải được stub hoặc bị chặn.
- [ ] HTTP redirects không được leak sensitive headers sang origin lạ.
- [ ] OAuth/JWK/discovery/health/startup clients đã nằm trong inventory.
- [ ] Scheduled jobs, consumers và async dispatchers được kiểm soát lifecycle.
- [ ] Test chờ hoàn tất các background effects cần bảo vệ trước khi cleanup.
- [ ] Full API test dùng PostgreSQL/Testcontainers khi cần chứng minh persistence.
- [ ] Không dùng test-managed transaction che commit boundary của API.
- [ ] Fixture, correlation ID và idempotency key riêng cho từng scenario.
- [ ] Stub mappings/journals và containers có ownership rõ khi chạy parallel.
- [ ] Spring context cache không giữ client trỏ stub đã stop.
- [ ] Optional vendor sandbox test nằm ở stage tách biệt, có phê duyệt và cleanup.
- [ ] CI có JUnit reports, client/stub logs, denied egress evidence và deadlines.
- [ ] Không mở allowlist global như cách chữa một test bị deny.
- [ ] Đúng số integration tests đã thực sự chạy trong CI.
- [ ] Nếu một external call cố vượt scope, test báo fail rõ với đủ diagnostics.

## 30. Kết luận

**Ngăn integration test vô tình gọi dịch vụ thật là một yêu cầu về an toàn và tính tái lập, không chỉ là kỹ thuật mock HTTP.** Mỗi outbound dependency phải có phạm vi được khai báo, endpoint được cấu hình tường minh và request được quan sát trong test.

Một chiến lược mạnh gồm nhiều lớp: **fail-fast properties → gateway/URI validation → HTTP stub thật và strict request assertions → network egress default-deny → diagnostics/cleanup theo ownership**. Các lớp bổ sung nhau: stub chứng minh request đúng ở giao thức; network policy chặn những đường khác từ SDK, proxy, redirect hay background tasks chưa được instrument.

Với JUnit, Spring TestContext, Testcontainers, PostgreSQL và HTTP stub, nhóm có thể kiểm tra API–service–database–external-client flow mà vẫn bảo đảm **không tạo tác động ngoài phạm vi đã cấu hình**. Đây là nền tảng để integration tests chạy ổn định, an toàn và có thể tin cậy trên CI.
