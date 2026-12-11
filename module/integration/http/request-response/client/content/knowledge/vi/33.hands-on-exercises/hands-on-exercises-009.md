# Giả lập dịch vụ chậm, lỗi và quá tải để kiểm tra cơ chế chịu lỗi

## 1. Bài toán tổng hợp và mục tiêu

Bài này thuộc chương **Bài tập tổng hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** — thiết kế HTTP client tin cậy cho tích hợp dịch vụ: xây URI, header, phương thức, đọc response, xác thực, timeout, retry, kết nối, quan sát và xử lý tình huống mạng bất thường.

**Bối cảnh:** dịch vụ `Order API` cần gọi `Inventory Provider` để lấy lượng tồn kho. Trong ngày thường provider trả 200 JSON trong vài chục milliseconds; khi gặp sự cố, provider có thể trả response chậm, 429, 503, timeout giữa body, cắt kết nối hoặc quá tải. Nếu mọi caller cùng retry, chính Order API có thể gây ra *retry storm* và làm hệ thống phụ thuộc tệ hơn.

Nhiệm vụ không chỉ kiểm HTTP status, mà phải chứng minh bằng các bài test có thể lặp lại rằng client:

- Không chờ vô hạn khi nhà cung cấp chậm hoặc không phản hồi.
- Phân biệt **HTTP error có response** với **transport error không có response**.
- Không retry những lỗi không được phép và không retry mù POST mutation.
- Retry có giới hạn số lần, backoff, jitter/Retry-After và tổng deadline.
- Hạn chế concurrency, không tạo quá nhiều pending requests/threads/connections.
- Cho phép cô lập dependency lỗi, fail fast khi circuit breaker mở.
- Xử lý hủy tác vụ đúng và đóng body/connection.
- Giữ quan sát đủ để điều tra nhưng không lộ secrets, PII hoặc body lớn.
- Dùng fake HTTP server cục bộ, không gây tải lên production.

### 1.1. Các sản phẩm nộp

1. Adapter HTTP đồng bộ dùng Spring `RestClient` với timeout và typed outcomes.
2. Local `MockWebServer` để trả 200, 429, 503, delayed headers/body, socket disconnect và 200 JSON lỗi.
3. Bộ JUnit tests chứng minh response mapping, timeout, request count và retry behavior.
4. Bounded retry policy cho GET, không áp cho unsafe mutation.
5. Một lớp concurrency guard (*bulkhead*) và cơ chế fail fast khi quá tải.
6. Circuit breaker hoặc mô phỏng rõ state transitions trong test.
7. Metrics/logs/traces đã sanitize và runbook cho nhà cung cấp chậm/quá tải.
8. Báo cáo thực nghiệm: expected/observed, số attempts, latency budget, cách phục hồi.

### 1.2. Tiêu chí không được đánh tráo

- Fake server trả 503 không có nghĩa client chắc chắn đã retry; phải xác minh **số requests đã nhận**.
- 200 không chứng minh body hợp lệ; phải parse và validate schema.
- Client timeout không chứng minh server đã dừng xử lý; có thể là **unknown outcome**.
- Một response chậm không giống TCP connect timeout hoặc pool acquire timeout.
- Circuit breaker không phải rate limiter; bulkhead không phải retry.
- Không dùng một bài test `Thread.sleep` rồi khẳng định chương trình chịu tải production.
- Không tắt TLS verification, không gửi tokens thật tới fake server, không gọi dịch vụ thật.

## 2. Kiến trúc thử nghiệm và luồng chịu lỗi

~~~mermaid
flowchart LR
    R[Order API request] --> D[Overall deadline]
    D --> B[Bulkhead / concurrency guard]
    B --> C[Circuit breaker]
    C --> P[Retry policy GET-only]
    P --> H[Inventory RestClient]
    H --> F[Local MockWebServer]
    F --> S{Fault scenario}
    S --> OK[200 valid JSON]
    S --> Slow[Slow headers/body]
    S --> Err[429/500/503]
    S --> Net[Disconnect / no response]
    H --> O[Metrics and safe logs]
~~~

**Thứ tự minh họa:** deadline và giới hạn concurrency phải được tôn trọng trên toàn logical operation. Khi triển khai bằng decorators, thứ tự lồng nhau quyết định retry attempts có chiếm một slot bulkhead hay không, và circuit breaker đếm logical calls hay physical attempts. Bài tập yêu cầu **chọn một thứ tự cụ thể, ghi nhận lý do và test đúng hệ quả**; không mặc định sơ đồ này là quy tắc duy nhất cho mọi hệ thống.

### 2.1. Ba mức điều khiển

| Mức | Bảo vệ gì? | Ví dụ |
| --- | --- | --- |
| HTTP transport | Connect/read timeout, redirect, connection reuse, TLS | JDK HttpClient / RestClient request factory |
| Client operation | Retry, deadline, circuit breaker, rate-limit response | Inventory adapter / resilience policy |
| Application | Bulkhead, API timeout, fallback, business semantics | Order service |

Nếu đặt retry ở cả proxy, HTTP client và application, một logical request có thể nhân số attempts: ví dụ 3 × 3 × 2 = 18 upstream calls. Chọn một retry owner chính và tính đến retries do gateway/SDK đã thực hiện.

### 2.2. Provider contract để thực hành

Giả sử:

~~~http
GET /v1/stock/SKU-17?warehouse=HCM HTTP/1.1
Host: inventory.example.test
Accept: application/json
X-Api-Key: inventory-test-key
~~~

200:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-17","warehouse":"HCM","availableUnits":12}
~~~

429:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json

{"status":429,"title":"Too Many Requests"}
~~~

503:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 1
Content-Type: application/problem+json

{"status":503,"title":"Unavailable"}
~~~

Contract giả định cho bài:

- `GET` đọc trạng thái tồn kho; có thể retry khi gặp transient conditions trong budget.
- `POST /v1/reservations` tạo giữ chỗ: **không tự động retry** khi outcome không chắc chắn, trừ khi provider công bố idempotency contract.
- 404 là stock item không tồn tại; không retry.
- 401/403 liên quan credential/permission; không retry HTTP mù.
- JSON thiếu `availableUnits` là **contract error**, không phải stock 0.
- Giới hạn response body phải hợp lý: chỉ mong JSON nhỏ, không tải vô hạn.

## 3. Fault matrix cần mô phỏng

| ID | Fault | Cách dựng fake server | Kỳ vọng client |
| --- | --- | --- | --- |
| F01 | 200 hợp lệ | JSON đúng schema | Trả typed result, 1 request |
| F02 | 200 thiếu field | JSON thiếu availableUnits | Contract failure, không dùng 0 |
| F03 | 200 malformed JSON | `{bad` | Decode failure |
| F04 | 204 rỗng ngoài contract | Empty body | Contract failure |
| F05 | 404 | Response 404 | Không retry |
| F06 | 401/403 | Response auth error | Không retry mù |
| F07 | 429 + Retry-After | Header `Retry-After: 2` | Retry chỉ khi deadline đủ và policy cho phép |
| F08 | 503 rồi 200 | Queue 503, 200 | GET retry tối đa số lần cho phép |
| F09 | 503 liên tục | Queue nhiều 503 | Dừng tại max attempts, không storm |
| F10 | Chậm headers | `setHeadersDelay` | Timeout/trả typed error |
| F11 | Chậm body | `setBodyDelay` | Không coi headers 200 là kết thúc |
| F12 | Body bị throttle | `throttleBody` | Body timeout/size/lifecycle |
| F13 | Disconnect trước response | SocketPolicy | Transport error |
| F14 | Disconnect giữa body | SocketPolicy phù hợp version | Không trả JSON bị cắt như thành công |
| F15 | Không phản hồi | NO_RESPONSE | Client deadline kết thúc hữu hạn |
| F16 | 429 burst | Dispatcher/response queue | Controlled calls, có reject/fail fast |
| F17 | 302 cross-origin | Redirect Location | Không leak API key |
| F18 | 503 với POST | Reservation endpoint | Không replay tự động |
| F19 | N callers đồng thời | Barrier + slow response | Bulkhead giới hạn in-flight |
| F20 | Dependency fail liên tục | Circuit breaker | Mở/half-open/đóng đúng state |
| F21 | Cancel request | Cancellation/interrupt | Giải phóng slot, không retry tiếp |
| F22 | Recovery sau outage | 503 → healthy 200 | Metrics giảm lỗi, service hồi phục |

Một bài thực hành tốt không cần tạo mọi hoán vị của tất cả faults. Chọn các tổ hợp có rủi ro cao: `429 + Retry-After + deadline`; `503 × retry + bulkhead`; `connection reset + POST unknown outcome`; `timeout + cancellation + resource cleanup`.

## 4. Dụng cụ và phiên bản

Chọn môi trường Java 21, Spring Boot 3.x dùng Spring Framework 6.1+ (có `RestClient`), JUnit 5, Jackson, MockWebServer 4.x. Nếu project đã quản lý dependency versions bằng BOM/catalog, ưu tiên cấu hình của project. Đây là dependency mẫu Gradle Kotlin DSL:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-validation")
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("com.squareup.okhttp3:mockwebserver:4.12.0")
}
~~~

**MockWebServer 4.x** dùng `okhttp3.mockwebserver.*`. Tài liệu 5.x có package và một số APIs khác, không copy lẫn giữa major versions. Nếu chọn WireMock thay thế, dùng matching rules/scenarios/faults tương ứng và đối chiếu API của version pin.

### 4.1. Vì sao dùng MockWebServer?

- Trả `MockResponse` theo queue để kiểm thứ tự các GET attempts.
- Cho phép kiểm `RecordedRequest`: method, path, headers và request count.
- Điều khiển delay headers, delay body, throughput và socket policy.
- Chạy trên dynamic local port, không chạm hệ thống thật.
- Dễ tạo fixture per test, teardown an toàn.

WireMock phù hợp hơn khi cần rule matching rất phức tạp, stateful scenarios, standalone mappings hoặc nhiều consumers. Hai công cụ đều là fake HTTP servers; không nên mô phỏng network bằng cách mock trực tiếp `RestClient.get()` trong test integration.

### 4.2. Cấu trúc file code gợi ý

~~~text
src/main/java/com/example/inventory/
  InventoryClientProperties.java
  InventoryClientConfig.java
  StockResponse.java
  InventoryClient.java
  DependencyStatusException.java
  DependencyTransportException.java
  DependencyContractException.java
  InventoryService.java

src/test/java/com/example/inventory/
  InventoryClientHttpTest.java
  RetryPolicyTest.java
  BulkheadTest.java
  CircuitBreakerTest.java
  CancellationTest.java
~~~

Tên classes/methods là ví dụ học tập. Mỗi public class/record đặt trong file Java cùng tên. Không cần tạo actual files khi chỉ đọc bài này.

## 5. Cấu hình HTTP client với budget rõ

~~~yaml
integration:
  inventory:
    base-url: "${INVENTORY_BASE_URL}"
    api-key: "${INVENTORY_API_KEY}"
    connect-timeout: 300ms
    read-timeout: 800ms
    max-attempts: 2
    concurrency-limit: 8
    overall-deadline: 2s
~~~

Các con số được **chọn riêng cho lab**, không phải SLO production. Giữ secrets trong secret manager hoặc environment của test. Không hardcode URI production vào tests hoặc giá trị mặc định.

### 5.1. Phân biệt timeout

| Timeout/budget | Ý nghĩa |
| --- | --- |
| TCP connect timeout | Giới hạn phase thiết lập connection mới theo transport |
| Read timeout | Giới hạn hoạt động nhận response theo request factory; không nhất thiết là tổng thời gian |
| Per-request timeout | Một physical attempt (nếu stack hỗ trợ) |
| Pool acquire timeout | Chờ lấy connection từ pool, không phải response delay |
| Overall deadline | Tổng logical operation gồm attempts, waits, mapping, backoff |
| Test wait timeout | Tránh JUnit block vô hạn khi đợi RecordedRequest |

Đặc biệt: `read-timeout=800ms` **không đồng nghĩa** toàn bộ operation không bao giờ dài quá 800ms, vì còn connect, request upload, retry/backoff và application processing. Với JDK HttpClient, hãy xác minh chính xác semantics của request factory/version đang dùng bằng test.

### 5.2. Bảo mật

Cấu hình production phải dùng HTTPS, certificate/hostname verification và origin allowlist. Lab có thể dùng HTTP **chỉ với 127.0.0.1/localhost fake server**. Không follow redirects sang host lạ khi request chứa `X-Api-Key` hoặc `Authorization`.

### 5.3. Cấu hình khởi tạo phải fail fast

Base URL thiếu host/scheme, timeout âm/zero, API key blank hoặc concurrency/max-attempts ngoài phạm vi phải bị từ chối trước request đầu tiên. Không để test “thành công” nhờ âm thầm dùng base URL staging/production.

## 6. Khởi tạo RestClient dùng lại, không tạo theo request

### 6.1. Transport setup cho lab

~~~java
package com.example.inventory;

import java.net.URI;
import java.net.http.HttpClient;
import java.time.Duration;

import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

public final class InventoryClientFactory {
    private InventoryClientFactory() {}

    public static RestClient create(
            URI baseUrl,
            String apiKey,
            Duration connectTimeout,
            Duration readTimeout) {

        if (baseUrl == null || baseUrl.getHost() == null
                || baseUrl.getScheme() == null
                || !(baseUrl.getScheme().equalsIgnoreCase("http")
                  || baseUrl.getScheme().equalsIgnoreCase("https"))
                || baseUrl.getRawUserInfo() != null
                || baseUrl.getRawQuery() != null
                || baseUrl.getRawFragment() != null) {
            throw new IllegalArgumentException("Invalid Inventory base URL");
        }

        if (apiKey == null || apiKey.isBlank()
                || connectTimeout == null
                || connectTimeout.isNegative()
                || connectTimeout.isZero()
                || readTimeout == null
                || readTimeout.isNegative()
                || readTimeout.isZero()) {
            throw new IllegalArgumentException("Invalid Inventory config");
        }

        HttpClient transport = HttpClient.newBuilder()
                .connectTimeout(connectTimeout)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        var requestFactory =
                new JdkClientHttpRequestFactory(transport);
        requestFactory.setReadTimeout(readTimeout);

        return RestClient.builder()
                .baseUrl(baseUrl.toString())
                .requestFactory(requestFactory)
                .defaultHeader(
                        HttpHeaders.ACCEPT,
                        MediaType.APPLICATION_JSON_VALUE)
                .requestInterceptor((request, body, execution) -> {
                    request.getHeaders().set("X-Api-Key", apiKey);
                    return execution.execute(request, body);
                })
                .build();
    }
}
~~~

Trong Spring Boot context thực tế, có thể inject `RestClient.Builder` đã được customizer/observation setup, rồi gọi `builder.clone()` trước khi cấu hình provider. Factory độc lập ở đây giúp test không cần chạy Spring context. Nếu dùng `RestClient.builder()` trực tiếp, các Boot customizers/observations có thể không được tự gắn.

**Lưu ý:** phương thức `readTimeout` của Spring request factory có semantics phụ thuộc HTTP transport. Với Java 21, `HttpClient` có lifecycle API; nếu tạo/own transport trong ứng dụng, cần đóng ở shutdown theo architecture đã chọn. Không tạo transport mới bên trong từng `getStock()` call.

### 6.2. Vì sao không để retry trong interceptor gắn API key?

Interceptor chỉ gắn header credential. Retry là chính sách ở operation layer để bảo đảm method/body/attempt-count/deadline. Gắn retry chung vào interceptor rất dễ replay POST hoặc gây đa tầng retry với SDK khác.

## 7. DTO và lỗi có kiểu: giữ được sự khác biệt giữa HTTP, mạng và contract

### 7.1. StockResponse.java

~~~java
package com.example.inventory;

public record StockResponse(
        String sku,
        String warehouse,
        Integer availableUnits) {}
~~~

Dùng `Integer` thay vì `int` để phát hiện trường bị thiếu. Nếu JSON không có `availableUnits`, Jackson có thể bind thành `null`, không được tự coi là 0. Trong contract mẫu, số tồn phải không âm, SKU và warehouse phải khớp request.

### 7.2. DependencyStatusException.java

~~~java
package com.example.inventory;

public final class DependencyStatusException
        extends RuntimeException {

    private final int status;
    private final String retryAfter;

    public DependencyStatusException(
            int status, String retryAfter) {
        super("Inventory provider returned HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }
}
~~~

`retryAfter` chỉ lưu header `Retry-After` có giới hạn độ dài đã validate ở production, không lưu toàn bộ headers hoặc raw error body. Ví dụ lesson giữ raw chuỗi để minh họa cách test 429; triển khai thật nên parse thành giá trị typed, giới hạn kích thước và xử lý HTTP-date/clock.

### 7.3. Hai exceptions còn lại

~~~java
// DependencyTransportException.java
package com.example.inventory;

public final class DependencyTransportException
        extends RuntimeException {
    public DependencyTransportException(Throwable cause) {
        super("Inventory transport failure", cause);
    }
}
~~~

~~~java
// DependencyContractException.java
package com.example.inventory;

public final class DependencyContractException
        extends RuntimeException {
    public DependencyContractException(String reason) {
        super("Inventory response contract error: " + reason);
    }

    public DependencyContractException(Throwable cause) {
        super("Inventory cannot decode response", cause);
    }
}
~~~

**Không** đưa raw URL có PII, API key, Authorization header, full JSON error body hay query tokens vào exception message. Khi log stack trace, phải kiểm cause chain có thể chứa request details và cấu hình redaction phù hợp. Một `DependencyTransportException` không có HTTP status vì chưa nhận được HTTP response hợp lệ.

## 8. InventoryClient đồng bộ với status mapping và validation

~~~java
package com.example.inventory;

import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.ResourceAccessException;

public final class InventoryClient {
    private final RestClient http;

    public InventoryClient(RestClient http) {
        this.http = http;
    }

    public StockResponse getStock(String sku, String warehouse) {
        if (sku == null
                || !sku.matches("[A-Za-z0-9_-]{1,64}")
                || warehouse == null
                || !warehouse.matches("[A-Z]{2,8}")) {
            throw new IllegalArgumentException(
                    "Invalid SKU or warehouse");
        }

        try {
            StockResponse value = http.get()
                    .uri(builder -> builder
                            .path("/v1/stock/{sku}")
                            .queryParam("warehouse", warehouse)
                            .build(sku))
                    .retrieve()
                    .onStatus(status -> status.value() >= 300,
                            (request, response) -> {
                                // Không đọc toàn bộ body lỗi không giới hạn.
                                String retryAfter = response.getHeaders()
                                        .getFirst("Retry-After");

                                throw new DependencyStatusException(
                                        response.getStatusCode().value(),
                                        retryAfter);
                            })
                    .body(StockResponse.class);

            if (value == null
                    || !sku.equals(value.sku())
                    || !warehouse.equals(value.warehouse())
                    || value.availableUnits() == null
                    || value.availableUnits() < 0) {
                throw new DependencyContractException(
                        "empty/missing/inconsistent stock fields");
            }

            return value;
        } catch (ResourceAccessException io) {
            throw new DependencyTransportException(io);
        } catch (RestClientException decoding) {
            throw new DependencyContractException(decoding);
        }
    }
}
~~~

### 8.1. Tại sao không chỉ kiểm status?

- HTTP 200 có thể chứa `{"availableUnits":null}`, body rỗng hoặc JSON lỗi.
- HTTP 204 thành công theo HTTP semantics nhưng **không phù hợp** contract GET stock bắt buộc có JSON.
- HTTP 302 có `Location` và không phải stock JSON; với redirect disabled, adapter phải phân loại thay vì parse.
- HTTP 404 không được retry để “đợi sản phẩm xuất hiện” nếu provider contract không yêu cầu eventual consistency.
- HTTP 429/503 cần lưu status và Retry-After để quyết định retry ở lớp policy, không tự thực hiện retry trong parser.

### 8.2. Giới hạn của error mapping mẫu

`RestClientException` là exception family của Spring REST client. `ResourceAccessException` thường bọc lỗi transport/I/O, nhưng exact exception subtype phụ thuộc request factory/version; test thực tế phải xác nhận. Nếu custom message converter ném unchecked exception ngoài family đó, adapter cần bổ sung typed mapping có kiểm soát, không che exception lập trình.

### 8.3. URI encoding và security

Ở đây path variable `sku` được allowlist và `warehouse` là code ngắn. Nếu vendor cho phép Unicode hoặc reserved characters, dùng URI-template encoding theo contract thay vì nối chuỗi thủ công. Không nhận raw absolute URI từ người dùng; RestClient chứa API key chỉ được gọi tới origin được cấu hình tin cậy.

## 9. Dựng MockWebServer fixture dùng lại cho từng test

### 9.1. JUnit 5 lifecycle

~~~java
package com.example.inventory;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class InventoryClientHttpTest {
    private MockWebServer server;
    private InventoryClient inventory;

    @BeforeEach
    void setUp() throws Exception {
        server = new MockWebServer();
        server.start();

        inventory = new InventoryClient(
                InventoryClientFactory.create(
                        server.url("/").uri(),
                        "inventory-test-key",
                        Duration.ofMillis(300),
                        Duration.ofMillis(800)));
    }

    @AfterEach
    void tearDown() throws Exception {
        if (server != null) {
            server.shutdown();
        }
    }

    private void enqueueStock() {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"sku":"SKU-17",
                         "warehouse":"HCM",
                         "availableUnits":12}
                        """));
    }

    @Test
    void happyPathIsOneGetWithExpectedHeaders() throws Exception {
        enqueueStock();

        StockResponse stock =
                inventory.getStock("SKU-17", "HCM");

        assertEquals(12, stock.availableUnits());

        RecordedRequest request =
                server.takeRequest(1, TimeUnit.SECONDS);

        assertNotNull(request);
        assertEquals("GET", request.getMethod());
        assertEquals(
                "/v1/stock/SKU-17?warehouse=HCM",
                request.getPath());
        assertEquals("inventory-test-key",
                request.getHeader("X-Api-Key"));
        assertEquals(1, server.getRequestCount());
    }
}
~~~

Đặt methods khác ở cùng class để dùng fixture; nhiều đoạn sau chỉ là method/test body cần chèn vào class trên. Với `MockWebServer` 4.x, `MockResponse` APIs như `setHeadersDelay`, `setBodyDelay` và `throttleBody` thường ở MockWebServer 4.x. Với major version khác, đối chiếu Javadoc/Gradle dependency thực tế.

### 9.2. Không hardcode port

`server.url("/")` cung cấp URI đúng dynamic port. Hai tests chạy song song sẽ không tự tranh port 8080/8089. Không dùng `localhost` giả định service production trong test; phải inject fake base URL vào chính HTTP client.

### 9.3. Không chờ takeRequest vô hạn

Dùng `takeRequest(1, TimeUnit.SECONDS)` hoặc deadline đủ rộng để test fail có giới hạn khi client không gửi request. Với requests bất đồng bộ, dùng latch/await có timeout; không dùng `Thread.sleep` làm phương tiện đồng bộ mặc định.

## 10. Mô phỏng lỗi HTTP 404, 429, 500 và 503

### 10.1. 404 và 400 không retry

~~~java
@Test
void notFoundStaysHttpStatusError() {
    server.enqueue(new MockResponse().setResponseCode(404));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(404, error.status());
    assertEquals(1, server.getRequestCount());
}
~~~

HTTP 404 là response có nghĩa. Client không được tự đưa về `null` hoặc stock 0 trừ khi business contract cho phép mapping đó.

### 10.2. 429 giữ Retry-After

~~~java
@Test
void rateLimitKeepsHeaderForPolicyLayer() {
    server.enqueue(new MockResponse()
            .setResponseCode(429)
            .addHeader("Retry-After", "2"));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(429, error.status());
    assertEquals("2", error.retryAfter());
    assertEquals(1, server.getRequestCount());
}
~~~

**Ý nghĩa:** adapter baseline trả typed status error, không ngủ 2 giây và gửi request mới. Retry policy nâng cao sẽ quyết định có đủ deadline để đợi hay không; nếu không thì fail fast/rate-limited. `Retry-After` có thể là delta-seconds hoặc HTTP-date, phải parse đúng khi triển khai policy.

### 10.3. 503 và 500

~~~java
@Test
void serviceUnavailableIsNotTransportFailure() {
    server.enqueue(new MockResponse()
            .setResponseCode(503)
            .addHeader("Retry-After", "1"));

    DependencyStatusException error = assertThrows(
            DependencyStatusException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(503, error.status());
    assertEquals("1", error.retryAfter());
    assertEquals(1, server.getRequestCount());
}
~~~

Không biến HTTP 503 thành `IOException` giả; nếu mapping mất status, lớp policy không biết nên retry theo HTTP semantics hay xử lý transport failure.

### 10.4. 401/403 và xác thực

Nếu Fake Provider trả 401/403, thử kiểm `X-Api-Key` có tồn tại và giá trị **test-only** đã gửi. Không tự động gọi token-refresh endpoint (API key không phải OAuth refresh token). 401 lặp lại bằng cùng API key sai sẽ chỉ tăng tải và làm che sự cố credentials.

## 11. JSON malformed, response rỗng và truncation

### 11.1. Missing required field

~~~java
@Test
void missingStockCountFailsContract() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "warehouse":"HCM"}
                    """));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

`Integer` trong DTO giúp phân biệt missing value với số 0. Một `int` primitive có thể bị bind mặc định thành 0 tùy deserializer, che lỗi provider.

### 11.2. Invalid JSON

~~~java
@Test
void malformedJsonFailsDecode() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{ malformed json"));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

### 11.3. No Content

~~~java
@Test
void noContentViolatesStockContract() {
    server.enqueue(new MockResponse()
            .setResponseCode(204));

    assertThrows(DependencyContractException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

### 11.4. Content-Type không đúng và body quá lớn

Bổ sung cases `Content-Type: text/html`, JSON parser error, body 1 MB khi contract yêu cầu JSON nhỏ, zip bomb hoặc response kích thước bất thường. Adapter phải có policy giới hạn bytes/buffer khi dữ liệu không tin cậy. Chỉ dùng `retrieve().body(StockResponse.class)` cho dữ liệu nhỏ/đã giới hạn; file lớn cần streaming với byte cap, đóng stream đúng lifecycle.

### 11.5. Cắt connection giữa response body

MockWebServer socket policy (tùy phiên bản) có thể gửi một phần body rồi disconnect. Test không được trả StockResponse thành công nếu JSON chưa đủ; capture typed failure và verify resources được release. Không suy JSON valid nếu chỉ đã nhận HTTP 200 headers.

## 12. Delay response headers: quan sát timeout

### 12.1. Thiết lập delay lớn hơn timeout

~~~java
@Test
void slowHeadersDoNotBlockForever() {
    server.enqueue(new MockResponse()
            .setResponseCode(200)
            .setHeadersDelay(
                    1600, TimeUnit.MILLISECONDS)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                    {"sku":"SKU-17",
                     "warehouse":"HCM",
                     "availableUnits":12}
                    """));

    assertThrows(
            DependencyTransportException.class,
            () -> inventory.getStock("SKU-17", "HCM"));

    assertEquals(1, server.getRequestCount());
}
~~~

Trong fixture, read timeout là 800 ms và delay headers 1600 ms. Test kiểm **outcome**; không assert wall-clock chính xác 800 ms vì OS scheduling/GC/CI load gây jitter. Nếu JDK/Spring transport đang dùng không kích read timeout theo phase mong đợi, testcase sẽ chỉ ra khác biệt và cần điều chỉnh request factory/timeout policy.

### 12.2. Header delay khác connect delay

Fake server đã mở TCP connection, nhận request rồi trì hoãn response. Đây thường là **response/header timeout**, không phải DNS lookup hay TCP connect timeout. Muốn test connect timeout, dùng network fixture drop SYN/packet hoặc deterministic transport abstraction; không gọi một `Thread.sleep` trong server handler là “connect timeout”.

### 12.3. Body delay

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBodyDelay(1600, TimeUnit.MILLISECONDS)
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

Headers có thể đến trước body; `retrieve().body(StockResponse.class)` cần đọc đủ body mới trả DTO. Với JDK `BodyHandlers.ofInputStream()`, `send` có thể hoàn tất khi headers sẵn sàng còn body đọc sau đó; vì vậy phải phân biệt *headers-ready* với *body-complete*.

### 12.4. Throttled body

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .throttleBody(32, 500, TimeUnit.MILLISECONDS)
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

Throttling có thể làm tổng thời gian đọc vượt nhiều read intervals. Một read timeout đơn lẻ không chắc giới hạn tổng body transfer nếu bytes vẫn đều đặn về; cần **overall deadline** và byte cap.

## 13. Socket disconnect: khác HTTP 503

Một server có thể đóng TCP connection trước khi gửi response, sau khi đọc request hoặc giữa response body. Khi đó client không nhất thiết có HTTP status. Không được map toàn bộ lỗi socket thành 503 rồi dùng HTTP retry policy.

### 13.1. Disconnect sau request

~~~java
import okhttp3.mockwebserver.SocketPolicy;

@Test
void disconnectAfterRequestProducesTransportFailure() {
    server.enqueue(new MockResponse()
            .setSocketPolicy(
                    SocketPolicy.DISCONNECT_AFTER_REQUEST));

    assertThrows(DependencyTransportException.class,
            () -> inventory.getStock("SKU-17", "HCM"));
}
~~~

**Quan trọng:** HTTP transport có thể tự động retry GET khi connection bị reset, tùy JDK/version và điều kiện keep-alive. Nếu muốn test khẳng định chính xác số physical requests, kiểm cả request journal và transport auto-retry policy. Một `IOException` không tự bảo đảm `server.getRequestCount()==1`. Hãy xác minh behavior trên stack đang dùng.

### 13.2. Disconnect ngay khi mở connection

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AT_START));
~~~

Nếu server đóng socket trước khi nhận HTTP request line, request journal có thể không ghi đầy đủ. Kiểm typed transport outcome/timeout hữu hạn, không khẳng định mọi trường hợp đều có recorded request.

### 13.3. NO_RESPONSE

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.NO_RESPONSE));
~~~

Không dùng `NO_RESPONSE` nếu client không có timeout: test có thể treo. Teardown cần shutdown server, giải phóng stream và ngừng pending operations.

### 13.4. Truncated body

Chọn socket policy disconnect during response body (khi version hỗ trợ), hoặc custom response stream chủ động đóng giữa body. Test xác minh không trả StockResponse khi JSON chỉ có một phần và connection/body resources được release. Một HTTP 200 headers không có nghĩa body hoàn tất.

### 13.5. Unknown remote outcome

Với GET stock, replay có thể hợp lệ theo contract. Với POST reservation, socket disconnect **sau khi server đã xử lý** có thể làm client không biết business operation đã commit hay chưa. Cần idempotency/deduplication/reconciliation ở server để retry an toàn.

## 14. Retry có giới hạn và tránh nhân tải

Một retry policy cần đồng thời:

- Allowlist status/transport errors retryable.
- Giới hạn physical attempts gồm cả lần đầu.
- Backoff, jitter và giới hạn max delay.
- Tuân Retry-After với 429/503 khi provider yêu cầu.
- Deadline toàn logical operation, không chỉ read timeout.
- Cancellation để dừng attempts còn lại.
- Operation/method/body replay safety.
- Metrics logical calls và physical attempts riêng.
- Một retry owner chính giữa proxy, SDK, HTTP adapter và application.

### 14.1. Không retry mọi lỗi

| Outcome | GET stock | Nguyên nhân |
| --- | --- | --- |
| 200 valid | Dừng | Thành công |
| 400 | Không | Request sai |
| 401/403 | Không retry HTTP mù | Credential/permission |
| 404 | Không | Item không có |
| 409/412 | Không mặc định | Conflict/precondition |
| 429 | Có điều kiện | Retry-After và deadline |
| 500 | Theo contract | Có thể persistent failure |
| 502/503/504 | Có thể | Transient dependency |
| TLS certificate invalid | Không | Security/config error |
| DNS failure | Có điều kiện | Có thể config hoặc transient |
| Socket reset | Có thể cho GET | Transport có thể auto-retry |
| JSON contract lỗi | Không | Retry che schema regression |

### 14.2. Retry amplification

100 inbound requests, mỗi request max 3 attempts tạo tối đa 300 outbound attempts trong outage; nếu gateway cũng retry 2 lần, có thể lên 600. Backoff giúp phân tán nhưng **không giới hạn** tổng concurrency nếu traffic tăng. Cần rate limit/bulkhead/circuit breaker tùy architecture.

## 15. Bounded GET retry với Delay abstraction

Ví dụ sau chỉ retry **HTTP 503 cho GET stock**, không tự retry 429 hay mọi transport failure. Đơn giản hóa giúp kiểm chính xác max attempts. Đây chưa phải policy production: chưa có overall deadline, jitter hoặc Retry-After parser.

### 15.1. RetryDelay.java

~~~java
package com.example.inventory;

import java.time.Duration;

@FunctionalInterface
public interface RetryDelay {
    void pause(Duration duration) throws InterruptedException;
}
~~~

### 15.2. RetryingInventoryGet.java

~~~java
package com.example.inventory;

import java.time.Duration;
import java.util.concurrent.CancellationException;

public final class RetryingInventoryGet {
    private final InventoryClient delegate;
    private final RetryDelay delay;
    private final int maxAttempts;
    private final Duration baseBackoff;

    public RetryingInventoryGet(
            InventoryClient delegate,
            RetryDelay delay,
            int maxAttempts,
            Duration baseBackoff) {
        if (delegate == null || delay == null
                || maxAttempts < 1 || maxAttempts > 5
                || baseBackoff == null
                || baseBackoff.isNegative()) {
            throw new IllegalArgumentException("Invalid retry config");
        }
        this.delegate = delegate;
        this.delay = delay;
        this.maxAttempts = maxAttempts;
        this.baseBackoff = baseBackoff;
    }

    public StockResponse getStock(String sku, String warehouse) {
        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new CancellationException("Cancelled");
            }

            try {
                return delegate.getStock(sku, warehouse);
            } catch (DependencyStatusException failure) {
                if (failure.status() != 503
                        || attempt == maxAttempts) {
                    throw failure;
                }

                Duration pause =
                        baseBackoff.multipliedBy(attempt);

                try {
                    delay.pause(pause);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    throw new CancellationException(
                            "Retry interrupted");
                }
            }
        }
        throw new IllegalStateException("Unreachable");
    }
}
~~~

`baseBackoff.multipliedBy(attempt)` là **linear** backoff, không phải exponential. Production nên có max cap, jitter, remaining deadline, cancellation và rate limiting; kiểm Duration overflow và không chạy blocking wait trên event-loop.

### 15.3. Test 503 rồi 200: không sleep thật

~~~java
@Test
void retries503ExactlyOnce() {
    server.enqueue(new MockResponse().setResponseCode(503));
    enqueueStock();

    java.util.List<Duration> waits =
            new java.util.ArrayList<>();

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory,
                    duration -> { waits.add(duration); },
                    2, Duration.ofMillis(50));

    StockResponse result =
            retrying.getStock("SKU-17", "HCM");

    assertEquals(12, result.availableUnits());
    assertEquals(2, server.getRequestCount());
    assertEquals(
            java.util.List.of(Duration.ofMillis(50)), waits);
}
~~~

### 15.4. Test max attempts và non-retryable 404

~~~java
@Test
void stopsAfterTwo503Responses() {
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(503));
    server.enqueue(new MockResponse().setResponseCode(200));

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory, ignored -> {},
                    2, Duration.ofMillis(20));

    DependencyStatusException failure = assertThrows(
            DependencyStatusException.class,
            () -> retrying.getStock("SKU-17", "HCM"));

    assertEquals(503, failure.status());
    assertEquals(2, server.getRequestCount());
}

@Test
void neverRetries404() {
    server.enqueue(new MockResponse().setResponseCode(404));
    server.enqueue(new MockResponse().setResponseCode(200));

    RetryingInventoryGet retrying =
            new RetryingInventoryGet(
                    inventory, ignored -> {},
                    3, Duration.ofMillis(20));

    DependencyStatusException failure = assertThrows(
            DependencyStatusException.class,
            () -> retrying.getStock("SKU-17", "HCM"));

    assertEquals(404, failure.status());
    assertEquals(1, server.getRequestCount());
}
~~~

200 ở vị trí thứ ba là “bẫy”: nếu policy gửi thừa attempt, request count tăng và test fail. Cần kiểm cả transport auto-retries với socket errors, vì số attempts ở wrapper không nhất thiết bằng physical HTTP requests.

## 16. Retry-After với HTTP 429 và overall deadline

HTTP `Retry-After` có thể là số giây hoặc HTTP-date. Với 429 + `Retry-After: 2`, không hợp lệ nếu retry sau 50 ms chỉ vì exponential backoff mặc định. Có thể cần chờ ít nhất khoảng 2 giây, nhưng chỉ khi còn deadline.

### 16.1. Parse Retry-After theo hai dạng chuẩn

~~~java
package com.example.inventory;

import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Optional;

public final class RetryAfterParser {
    private RetryAfterParser() {}

    public static Optional<Duration> parse(
            String value, Clock clock) {
        if (value == null || value.isBlank()
                || value.length() > 128) {
            return Optional.empty();
        }
        String text = value.trim();

        try {
            long seconds = Long.parseLong(text);
            if (seconds < 0) return Optional.empty();
            return Optional.of(Duration.ofSeconds(seconds));
        } catch (NumberFormatException notSeconds) {
            try {
                Instant instant = ZonedDateTime.parse(
                        text, DateTimeFormatter.RFC_1123_DATE_TIME)
                        .toInstant();
                Duration wait = Duration.between(
                        clock.instant(), instant);
                return Optional.of(
                        wait.isNegative() ? Duration.ZERO : wait);
            } catch (RuntimeException notHttpDate) {
                return Optional.empty();
            }
        }
    }
}
~~~

Ở production, giới hạn max acceptable delay, headers quá dài và invalid values, đồng bộ clock, kiểm số retries đã dùng và deadline. Không giữ thread chờ vô hạn chỉ vì server gửi một ngày cách nhiều năm.

### 16.2. Fake Clock cho test deterministic

~~~java
Clock fixed = Clock.fixed(
        java.time.Instant.parse("2026-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC);

assertEquals(
        Duration.ofSeconds(2),
        RetryAfterParser.parse("2", fixed).orElseThrow());

assertEquals(
        Duration.ofSeconds(3),
        RetryAfterParser.parse(
                "Thu, 01 Jan 2026 00:00:03 GMT",
                fixed).orElseThrow());

assertTrue(RetryAfterParser
        .parse("invalid", fixed).isEmpty());
~~~

### 16.3. Quyết định theo deadline

Nếu remaining budget còn 1 giây mà provider yêu cầu Retry-After 2 giây, **không retry**. Nếu budget 10 giây, policy có thể chờ theo header, nhưng cũng phải tôn trọng max attempts và concurrency cap. Bổ sung một `Ticker` monotonic và một `RetryDelay` injectable để test deadline không cần ngủ thật.

Overall deadline nên dùng monotonic time (ví dụ `System.nanoTime`) cho elapsed duration. `Clock` dùng cho HTTP-date/UTC, không dùng wall-clock để đo elapsed khi hệ thống có thể điều chỉnh giờ.

## 17. POST mutation và unknown outcome

Inventory còn có endpoint đặt giữ chỗ:

~~~http
POST /v1/reservations HTTP/1.1
X-Api-Key: inventory-test-key
Idempotency-Key: reservation-op-17
Content-Type: application/json

{"sku":"SKU-17","quantity":2,"orderId":"order-17"}
~~~

**Không thể suy** từ method POST hoặc tên endpoint rằng operation idempotent. Nếu provider công bố idempotency key scope/TTL/deduplication semantics, mới replay với **cùng key và body**. Nếu không, chỉ gửi một lần và dùng reconciliation.

### 17.1. Timeout sau khi server commit

~~~text
Client POST reservation
  -> server receives and commits
  -> response lost / TCP reset
  -> client sees IOException
  -> remote outcome UNKNOWN
~~~

Nếu client retry POST mà provider không deduplicate, có thể tạo hai reservations. Không cài generic retry interceptor cho tất cả methods.

### 17.2. Kiểm POST không replay

~~~java
server.enqueue(new MockResponse()
        .setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST));

assertThrows(
        DependencyTransportException.class,
        () -> reservationClient.reserve(command));
~~~

Đây là **test sketch** cho adapter reservation mở rộng; `reservationClient` và `command` chưa có trong GET baseline. Muốn assert exact request count 1 cần kiểm transport auto-retry policy, vì một số HTTP libraries có retry khi connection reset. Nếu automatic retries không kiểm soát được, phải sử dụng transport cấu hình rõ hoặc mock layer tương ứng rồi verify request journal.

### 17.3. Stream replay

One-shot InputStream hoặc Publisher có thể đã bị consume. Ngay cả khi server có idempotency, chỉ replay nếu body có thể phát lại **đúng bytes**, credentials/chữ ký được tạo đúng theo contract và còn deadline.

## 18. Giả lập dịch vụ quá tải: 429, 503 và request burst

Giả lập overload khác với chỉ delay một response. Một provider bị quá tải có thể **từ chối sớm** bằng 429, chủ động shedding bằng 503, hoặc chậm dần vì queue dài. Từng tình huống cần response policy khác nhau.

### 18.1. MockWebServer Dispatcher theo số request

Response queue phù hợp các attempts tuần tự. Với requests đến đồng thời hoặc cần rules theo method/path, dùng dispatcher:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.RecordedRequest;

AtomicInteger calls = new AtomicInteger();

server.setDispatcher(new Dispatcher() {
    @Override
    public MockResponse dispatch(RecordedRequest request) {
        if (!"GET".equals(request.getMethod())
                || request.getPath() == null
                || !request.getPath().startsWith("/v1/stock/")) {
            return new MockResponse().setResponseCode(404);
        }

        int ordinal = calls.incrementAndGet();

        if (ordinal <= 3) {
            return new MockResponse()
                    .setResponseCode(503)
                    .addHeader("Retry-After", "1");
        }
        if (ordinal <= 6) {
            return new MockResponse()
                    .setResponseCode(429)
                    .addHeader("Retry-After", "2");
        }
        return new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody("""
                        {"sku":"SKU-17",
                         "warehouse":"HCM",
                         "availableUnits":12}
                        """);
    }
});
~~~

Lưu ý: ordinals do concurrent requests **đến server**, không phải theo thứ tự submit task tại client. Không viết test giả định request A sẽ là ordinal 1 nếu A chỉ được lập lịch trước B. Nếu cần gán response theo request identity, dùng dispatcher match correlation ID/path thay vì index.

### 18.2. Mô phỏng hàng đợi dài

~~~java
server.enqueue(new MockResponse()
        .setResponseCode(200)
        .setHeadersDelay(1200, TimeUnit.MILLISECONDS)
        .addHeader("Content-Type", "application/json")
        .setBody("""
                {"sku":"SKU-17",
                 "warehouse":"HCM",
                 "availableUnits":12}
                """));
~~~

Nếu 50 client threads cùng block chờ 1,2 s, thread pool của Order API có thể cạn trước khi Inventory hồi phục. Timeout không thay giới hạn concurrency; cần bulkhead/rate limiter và backpressure ở biên application.

### 18.3. Tính tác động của retry khi bị 429

Giả sử provider quota chỉ cho 10 requests/s, nhưng app tạo 100 requests/s và mỗi caller được 3 attempts: tải tối đa có thể lên 300 requests/s nếu retry không kiểm soát. Response 429 yêu cầu **giảm tốc** hoặc shed load, không khuyến khích thêm requests ngay lập tức.

### 18.4. Đo riêng 429 và 503

- 429: quota/rate-limit; xem Retry-After, shared rate limiter, caller budget.
- 503: dependency unavailable/overload; xem breaker, bounded retries, recovery.
- 500: server-side error chung; không tự kết luận là overload.
- Timeout: request đã tiêu tốn wall time/client slot; cần metrics timeout/queue.
- Pool acquisition timeout: local resource pressure có thể xảy ra dù provider vẫn khỏe.

## 19. Bulkhead: giới hạn số calls đồng thời

Bulkhead giống vách ngăn tàu: khi Inventory chậm, không để mọi application threads/connections dành hết cho Inventory. Dùng một semaphore capacity nhỏ quanh operation; khi hết slot, fail fast với typed local overload outcome hoặc chờ rất ngắn theo deadline.

### 19.1. BoundedStockLookup.java

~~~java
package com.example.inventory;

import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.BiFunction;

public final class BoundedStockLookup {
    private final BiFunction<String, String, StockResponse> delegate;
    private final Semaphore permits;

    public BoundedStockLookup(
            BiFunction<String, String, StockResponse> delegate,
            int maxConcurrent) {
        if (delegate == null || maxConcurrent < 1) {
            throw new IllegalArgumentException("Invalid bulkhead");
        }
        this.delegate = delegate;
        this.permits = new Semaphore(maxConcurrent);
    }

    public StockResponse getStock(String sku, String warehouse) {
        if (!permits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Inventory bulkhead is full");
        }
        try {
            return delegate.apply(sku, warehouse);
        } finally {
            permits.release();
        }
    }
}
~~~

Gắn với adapter bằng method reference:

~~~java
BoundedStockLookup bounded = new BoundedStockLookup(
        inventory::getStock, 8);

StockResponse stock = bounded.getStock("SKU-17", "HCM");
~~~

Khi bulkhead đầy, **không** gọi provider; tránh giữ quá nhiều threads chờ lấy slot. Nếu business cần queue ngắn, giới hạn cả queue length và wait deadline, tránh unbounded queue.

### 19.2. Test concurrency không phụ thuộc sleep

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.RejectedExecutionException;

@Test
void bulkheadRejectsSecondConcurrentOperation()
        throws Exception {
    CountDownLatch entered = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);

    BoundedStockLookup bounded = new BoundedStockLookup(
            (sku, warehouse) -> {
                entered.countDown();
                try {
                    if (!release.await(2, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                                "Test latch deadline");
                    }
                } catch (InterruptedException error) {
                    Thread.currentThread().interrupt();
                    throw new java.util.concurrent.CancellationException();
                }
                return new StockResponse(sku, warehouse, 12);
            }, 1);

    var executor = Executors.newSingleThreadExecutor();
    try {
        var first = executor.submit(
                () -> bounded.getStock("SKU-17", "HCM"));

        assertTrue(entered.await(1, TimeUnit.SECONDS));

        assertThrows(RejectedExecutionException.class,
                () -> bounded.getStock("SKU-18", "HCM"));

        release.countDown();

        assertEquals(12,
                first.get(1, TimeUnit.SECONDS).availableUnits());

        assertEquals(12,
                bounded.getStock("SKU-19", "HCM").availableUnits());
    } finally {
        release.countDown();
        executor.shutdownNow();
    }
}
~~~

Test này kiểm điều phối **trong process**, không đo throughput mạng thực. Nó chứng minh slot được trả sau success; thêm tests throw exception và cancellation để chắc chắn `finally` release. Nếu dùng virtual threads, chờ network vẫn tiêu tốn connections/memory/dependency capacity; bulkhead vẫn cần thiết.

### 19.3. Scope của bulkhead

Capacity nên theo provider hoặc dependency-group, không phải một semaphore global cho mọi dịch vụ. Một Inventory outage không được chiếm hết slot của Billing hoặc Auth. Cân nhắc tenant fairness nếu multi-tenant, nhưng không đưa tenant IDs raw vào metrics labels.

### 19.4. Bulkhead bao quanh retry như thế nào?

Nếu giữ slot cho cả logical call gồm backoff, một caller có thể chiếm slot dù đang ngủ giữa attempts. Nếu acquire cho từng attempt, slot được nhả trong lúc backoff nhưng có thể tái tạo burst. Không có thứ tự decorator duy nhất; chọn theo mục tiêu latency/load và kiểm bằng test.

## 20. Circuit breaker: dừng gọi dependency đang hỏng

Circuit breaker quan sát failure ratio qua cửa sổ, mở để từ chối calls ngay khi dependency liên tục thất bại; sau thời gian chờ, cho một số probe half-open thử lại. Nó **không thay** timeout, retry hoặc bulkhead.

### 20.1. State machine

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe calls successful
    HALF_OPEN --> OPEN: Probe failed
~~~

- `CLOSED`: request được gọi, failures được ghi nhận.
- `OPEN`: fail fast, không gửi request tới provider.
- `HALF_OPEN`: chỉ cho số probe nhỏ; success đủ mức thì đóng, failure thì mở lại.

### 20.2. Dùng Resilience4j trong bài nâng cao

Đây là phần **tùy chọn**: cần thêm `resilience4j-circuitbreaker` version tương thích với project, không phải dependency đã có trong Gradle ở mục 4.

~~~java
import java.time.Duration;
import java.util.function.Supplier;

import io.github.resilience4j.circuitbreaker.CircuitBreaker;
import io.github.resilience4j.circuitbreaker.CircuitBreakerConfig;
import io.github.resilience4j.circuitbreaker.CallNotPermittedException;

CircuitBreakerConfig config = CircuitBreakerConfig.custom()
        .slidingWindowSize(4)
        .minimumNumberOfCalls(4)
        .failureRateThreshold(50.0f)
        .waitDurationInOpenState(Duration.ofSeconds(2))
        .permittedNumberOfCallsInHalfOpenState(1)
        .recordException(error ->
                error instanceof DependencyTransportException
                || (error instanceof DependencyStatusException status
                    && status.status() >= 500))
        .build();

CircuitBreaker breaker =
        CircuitBreaker.of("inventory", config);

Supplier<StockResponse> guarded =
        CircuitBreaker.decorateSupplier(
                breaker,
                () -> inventory.getStock("SKU-17", "HCM"));

try {
    StockResponse stock = guarded.get();
} catch (CallNotPermittedException open) {
    // Local load-shed / dependency temporarily unavailable.
}
~~~

Với lỗi 401/403/404/429/contract, hãy quyết định rõ trường hợp nào đếm failure và trường hợp nào bị bỏ qua/treated as success. Default/configuration về exception recording có thể khác với code ở đây; kiểm Resilience4j version và viết tests xác nhận breaker metrics.

### 20.3. Breaker phải có minimum calls

Không mở breaker vĩnh viễn chỉ vì một lỗi xảy ra lúc traffic thấp. Sliding window, minimumNumberOfCalls, failureRateThreshold và slowCallRateThreshold cần được chọn theo traffic profile/SLO. Một 404 có thể là client input hợp lệ, không phải dấu hiệu provider đang outage.

### 20.4. Retry và breaker order

- `breaker(retry(http))`: breaker nhìn kết quả của logical operation, không nhất thiết thấy từng attempt.
- `retry(breaker(http))`: breaker có thể nhìn từng attempt và mở nhanh hơn; retry tiếp khi breaker open có thể lặp các rejection không cần thiết.

Chọn thứ tự, viết test kiểm số requests và breaker state. Không đặt breaker ngoài và trong cùng lúc mà không hiểu metric semantics.

### 20.5. Kiểm breaker phục hồi

Để test deterministic, dùng fake clock/state-transition control nếu thư viện hỗ trợ, hoặc test ở lớp policy với state machine giả. Assert trong OPEN không có request mới tới fake provider, HALF_OPEN chỉ cho probe được phép, và thành công đóng breaker. Tránh test chính dựa vào `Thread.sleep(2000)` vì flaky.

## 21. Overload test: lượng request nào thực sự bị từ chối?

Một nghiệm thu tốt kiểm cả **requests provider đã nhận** và **rejections cục bộ**.

Ví dụ: bulkhead limit 8, có 20 logical calls cùng đến và 8 calls đầu bị fake provider giữ 2 giây. Kỳ vọng:

- Tối đa 8 operations đang được thực thi trong bulkhead.
- Những operations còn lại bị reject ngay hoặc chờ bounded queue theo policy; không gửi toàn bộ 20 tới provider.
- Rejection count tăng và được gắn outcome `bulkhead_rejected`.
- Không có attempt mới sau caller cancellation/deadline.
- Sau khi một số calls hoàn tất, new requests có thể dùng lại capacity.
- Under failure, thread/connection/queue counts không tăng mãi.

Để test deterministic, dùng `CountDownLatch` hoặc controlled dispatcher giữ 8 calls rồi release. Không dùng một bài load test không kiểm soát môi trường để assert exact p95 và kết luận capacity production.

### 21.1. Giới hạn local khác rate limiter của provider

Bulkhead cap số operations đồng thời; rate limiter cap requests per second/window. Nếu requests rất nhanh, bulkhead limit 8 vẫn có thể gửi hàng nghìn requests/second. Với 429, thêm client-side rate limiter theo provider quota hoặc làm coalescing/cache theo contract, không chỉ tăng số semaphore permits.

### 21.2. Không dùng unbounded queue

Một queue 10.000 requests chờ provider khỏe lại có thể giữ memory/threads/latency vượt SLA. Dùng queue length cap, bounded wait hoặc reject at ingress. Deadline đã hết thì không enqueue request rồi cho chạy muộn.

## 22. Cancellation và overall deadline: dừng đúng lúc

Một client có timeout cho mỗi attempt nhưng vẫn có thể vượt deadline nếu retry nhiều lần hoặc chờ backoff. Khi caller đã hủy tác vụ, không được tiếp tục các attempts hoặc chiếm bulkhead slot vô hạn.

### 22.1. Deadline thực tế cần đi xuyên các tầng

Một logical operation có deadline tại `t0 + budget`. Trước mỗi attempt, xem còn đủ thời gian cho connect/read/processing không; trước khi backoff, so wait dự kiến với remaining time. Không áp dụng một timeout 800 ms mới cho mỗi retry khi deadline tổng chỉ còn 100 ms.

| Giai đoạn | Ví dụ latency | Budget còn lại (khởi đầu 2.000 ms) |
| --- | ---: | ---: |
| Caller bắt đầu | 0 ms | 2.000 ms |
| Attempt 1 thất bại 503 | 500 ms | 1.500 ms |
| Backoff | 300 ms | 1.200 ms |
| Attempt 2 | 800 ms | 400 ms |
| Attempt 3 backoff cần 600 ms | Chưa chạy | **Không đủ budget, dừng** |

Bảng minh họa cách tính logical budget; kết quả thực tế còn phụ thuộc time spent parsing/scheduling và clock monotonic. HTTP transport read timeout một mình không đảm bảo hard end-to-end deadline.

### 22.2. JDK HttpClient: phân biệt headers-ready và body-complete

~~~java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(300))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://127.0.0.1:12345/v1/stock/SKU-17"))
        .timeout(Duration.ofSeconds(2))
        .GET()
        .build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream stream = response.body()) {
    byte[] limited = stream.readNBytes(4097);

    if (limited.length > 4096) {
        throw new IllegalStateException("Response body too large");
    }
    // Decode và validate bytes đã đọc theo JSON contract.
}
~~~

URL/port 12345 ở đây chỉ là placeholder của snippet: trong integration test, lấy từ `server.url(...)`, không hardcode port. Với `BodyHandlers.ofInputStream()`, response có thể được trả sau khi headers ready còn body vẫn đang truyền; **đóng InputStream** khi hết hoặc lỗi để connection được release. Nếu cần absolute deadline trong lúc stream body, phải thiết kế thêm cancellation/timeout cho body consumer; đọc N bytes không thay thế thời gian giới hạn.

### 22.3. WebClient reactive alternative

Nếu lớp tích hợp dùng Spring `WebClient`/Reactor, cancellation phải propagate qua subscription:

~~~java
import java.time.Duration;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.test.StepVerifier;

StepVerifier.create(
        webClient.get()
                .uri("/v1/stream")
                .retrieve()
                .bodyToFlux(DataBuffer.class)
                .doOnNext(DataBufferUtils::release), 0)
        .thenRequest(1)
        .thenCancel()
        .verify(Duration.ofSeconds(2));
~~~

Đây là sketch cho reactive test cần `reactor-test` và WebClient dependencies; `webClient` phải được dựng bằng test fixture. `DataBuffer` sở hữu pooled memory trong một số transports; nếu tiêu thụ trực tiếp, dùng release đúng semantics. Không gọi `block()` trên Reactor Netty event-loop. Với production pipeline, cancellation cần hủy request/body và giải phóng resources; test connection pool/metrics sau khi cancel.

### 22.4. Interrupt không phải phép màu

Với blocking client, `Thread.interrupt()` không bảo đảm mọi transport operation ngừng tức thì. Hãy dùng finite transport timeouts, worker cancellation semantics thực tế và bounded isolation. Không hủy một shared token-refresh future khi một caller cancel nếu nhiều callers khác đang chờ cùng refresh.

## 23. Connection reuse, pool và local overload

### 23.1. Không tạo client cho từng request

Mỗi lần tạo mới HTTP client có thể tốn DNS/TCP/TLS và làm giảm connection reuse, tăng sockets/file descriptors. Dùng client bean/reusable factory theo provider. Với JDK HttpClient, connection pooling được quản lý trong implementation, không có max pool size API tương đương mọi third-party clients. Nếu cần bound concurrent requests, bulkhead là lớp chính sách riêng, **không được gọi semaphore là pool acquire timeout**.

### 23.2. Pool acquire khác response timeout

Để test connection pool acquire timeout một cách đúng, dùng transport có pool cấu hình max connections/pending-acquire timeout (ví dụ Apache HttpClient/HttpComponents hoặc Reactor Netty) rồi giữ một connection đang sử dụng bằng body chưa đọc; request thứ hai đợi slot và hết thời gian acquire. Một `setHeadersDelay` trên fake server chỉ tạo response delay, không chứng minh pool saturation.

### 23.3. Connection leak detection

Sau lỗi, cancel hoặc response body lớn:

- Gửi request tiếp theo để chứng minh client vẫn hoạt động.
- Kiểm active/pending connections không tăng vô hạn.
- Giám sát sockets/file descriptors hoặc pool metrics nếu transport hỗ trợ.
- Đóng InputStream/CloseableHttpResponse hoặc release DataBuffer đúng.
- Không assert pooled idle connections phải bằng 0: keep-alive idle là bình thường.

### 23.4. Test HTTP/2 và proxy nếu production có dùng

MockWebServer/transport có thể dùng HTTP/1.1 mặc định; không tự suy tests chứng minh HTTP/2 multiplexing. Nếu production bắt buộc HTTP/2, TLS, mTLS hoặc proxy, viết fixture phù hợp, kiểm origin/certificate/redirect. Đừng tắt hostname verification hoặc trust-all TLS chỉ để fault test pass.

## 24. Fallback, degradation và business semantics

Fallback không nên biến dependency outage thành dữ liệu kinh doanh sai.

### 24.1. Stock 0 không phải fallback chung

Sai: Inventory trả timeout rồi app tự trả `availableUnits=0` và diễn giải là hết hàng. Điều này gây sai về nghiệp vụ và che outage với người dùng. Nếu không có dữ liệu tin cậy, trả trạng thái tạm không xác định hoặc degraded response có marker rõ.

### 24.2. Stale cache chỉ theo contract

Một read-only catalog view có thể chấp nhận stock snapshot cũ trong TTL nếu business cho phép và UI ghi chú dữ liệu không còn mới. Nhưng operation **reserve/sell** thường cần kiểm tồn kho mới hoặc giao dịch đồng bộ; không được đặt giữ chỗ bằng số lượng stale mà không có API contract bảo vệ.

### 24.3. Circuit breaker OPEN

Khi breaker mở, application có thể:

- Trả lỗi dependency temporarily unavailable (đã phân loại).
- Dùng stale cache với provenance/TTL rõ nếu cho phép.
- Chuyển sang nguồn phụ đã được phê duyệt, đảm bảo security/contract.
- Queue work có bounded capacity, deadline và idempotency nếu business hỗ trợ.

**Không** fail open cho authorization/payment/inventory reservation khi quyết định đó có thể tạo side effects không an toàn.

### 24.4. Không bật fallback bằng một thao tác mù

Thử nghiệm chaos/fault injection phải chạy ở local/test/staging hoặc môi trường có blast radius được duyệt; không cố tình gây overload lên vendor production. Feature flags/kill switches cần owner, audit và rollback path.

## 25. Metrics, logs và traces phục vụ đánh giá

### 25.1. Bộ đo tối thiểu

| Signal | Mục đích |
| --- | --- |
| `outbound_http_attempts_total` | Physical attempts per dependency/outcome |
| `outbound_logical_calls_total` | Số logical operations |
| `outbound_http_duration_seconds` | Latency từng HTTP exchange |
| `logical_operation_duration_seconds` | Latency bao gồm retry/backoff |
| `outbound_timeout_total` | Timeout per provider/phase nếu phân loại được |
| `outbound_retry_total` | Lần retry được phép |
| `outbound_retry_exhausted_total` | Retry dừng do max/deadline |
| `outbound_rate_limited_total` | 429 và Retry-After handling |
| `outbound_bulkhead_rejected_total` | Calls bị reject cục bộ |
| `outbound_circuit_breaker_state` | CLOSED/OPEN/HALF_OPEN |
| `outbound_contract_error_total` | Response malformed/missing fields |
| `outbound_inflight_requests` | Concurrent operations đang chạy |
| `outbound_response_bytes` | Response size histogram, có cap |

Tên trên là **đề xuất instrumentation**; không phải mọi metric tự sinh từ Spring. `http.client.requests` có thể được tự động đo qua Spring/Micrometer khi dùng builder/registry đã instrumented; nếu tạo `RestClient.builder()` thủ công trong test, không tự suy Observations đã được cấu hình.

### 25.2. Low-cardinality labels

Nên dùng `dependency=inventory`, `route=/v1/stock/{sku}`, `method=GET`, `outcome=http_503/timeout/contract_error` và `retry_reason` có tập giá trị cố định. Không dùng raw SKU, tenant ID, user ID, token value, full URL hay exception message làm metric labels.

### 25.3. Event log an toàn

~~~json
{
  "event": "outbound_dependency_attempt",
  "dependency": "inventory",
  "route": "/v1/stock/{sku}",
  "method": "GET",
  "attempt": 2,
  "status": 503,
  "timeout_phase": null,
  "elapsed_ms": 820,
  "retry_decision": "stop_deadline",
  "circuit_state": "CLOSED",
  "bulkhead_rejected": false,
  "outcome": "dependency_unavailable"
}
~~~

Không log `X-Api-Key`, Authorization, Cookie, raw headers, raw request/response bodies hoặc full stacktrace có secret. Dùng correlation ID ngẫu nhiên/opaque nếu cần đối chiếu attempts; không đưa orderId/customer identifiers vào trace attributes mặc định.

### 25.4. Timeline điều tra

~~~text
logical request Q-001, deadline=2000ms
  attempt=1 GET /v1/stock/{sku} -> 503, 320ms
  retry pause=200ms
  attempt=2 GET /v1/stock/{sku} -> headers delayed, timeout 800ms
  remaining budget=680ms
  policy: stop / fail with dependency unavailable
  total logical latency=1320ms plus local processing
~~~

Numbers chỉ để minh họa; real trace phải đo theo monotonic clock và lấy đúng timestamps. Một HTTP 503 không phải transport timeout; hai outcomes cần phân biệt dù cùng operation.

## 26. Quy trình thực hành từ đơn giản đến có kiểm soát

### Pha A — Baseline

1. Tạo Spring Boot Java 21 project; thêm dependencies đúng version.
2. Viết `InventoryClientFactory` với base URL dynamic, credential giả, connect/read timeout và no-follow redirects.
3. Viết StockResponse, typed exceptions và InventoryClient.
4. Dựng MockWebServer fixture per test với dynamic port.
5. Chạy F01–F06: happy path, missing fields, invalid JSON, 204, 404, auth error.
6. Assert method, path, query, X-Api-Key và physical request count.

### Pha B — Slow network và lỗi transport

7. Dựng F10–F15: headers delay, body delay, throttle, disconnect, no response.
8. Test timeout outcome và teardown không treo; kiểm resource lifecycle.
9. Ghi bảng khác biệt connect timeout vs response/header timeout vs body timeout.
10. Tắt redirects, kiểm F17 không gửi X-Api-Key tới Location cross-origin.
11. Kiểm JDK HttpClient streaming body close và cancellation nếu dùng.

### Pha C — Resilience policy

12. Triển khai bounded GET retry F08–F09 và test số attempts không sleep thật.
13. Parse Retry-After, test 429 + deadline; không retry nếu budget không đủ.
14. Mở rộng overall deadline monotonic, cancellation propagation.
15. Triển khai bulkhead với concurrency limit; kiểm reject và release slot.
16. Thêm circuit breaker, kiểm OPEN/HALF_OPEN/CLOSED bằng fake state/time.
17. Dựng overload burst với Dispatcher và đo số provider requests vs local rejections.

### Pha D — Business correctness và quan sát

18. Thêm POST reservation adapter sketch; chứng minh không retry khi remote outcome unknown.
19. Cấu hình metrics/traces an toàn và một dashboard lỗi theo provider.
20. Thực hành runbook: 429 tăng, 503 liên tục, timeout và local bulkhead saturation.
21. Khôi phục fake server về 200; kiểm breaker phục hồi và không leak resources.
22. Viết báo cáo kết quả so expected/observed và nêu giới hạn của test lab.

### 26.1. Cách chạy tests

Trong dự án Gradle đã có wrapper:

~~~bash
./gradlew test
~~~

Với PowerShell trên Windows:

~~~powershell
.\gradlew.bat test
~~~

Đây là lệnh người học thực hiện trong project thực hành; bài viết **không khẳng định build/tests đã được chạy**. Nếu dùng Maven, thay bằng lệnh Maven tương ứng. Không chạy chaos load test vào provider thật.

## 27. Runbook khi provider chậm, lỗi hoặc quá tải

### 27.1. Thu thập dữ kiện

- Lỗi bắt đầu khi nào, sau deploy/config change hay do vendor?
- 429, 503, 5xx, timeout hay connection reset tăng?
- Một region/pod/tenant hay toàn hệ thống?
- Outbound request rate có tăng theo retry amplification không?
- Max in-flight, bulkhead rejections, thread pool và pool pending ra sao?
- Breaker đang CLOSED/OPEN/HALF_OPEN; các probes có thành công?
- Deadline của callers đã hết trước khi retries kết thúc chưa?
- 401/403 có tăng riêng (credential/permission) không?

### 27.2. Khoanh vùng HTTP status vs local resource pressure

| Dấu hiệu | Khả năng | Bước kiểm |
| --- | --- | --- |
| 429 + Retry-After | Vendor quota/rate limit | Giảm tốc, tuân quota, không retry storm |
| 503 + low provider latency | Vendor chủ động shed load | Bounded retry/circuit breaker |
| Slow headers + timeouts | Upstream queue/network | Kiểm deadline, connection pool, threads |
| Pool pending tăng | Local pool capacity/leak | Kiểm body close, max connections |
| Bulkhead rejects tăng | Local concurrency limit bị chạm | Kiểm in-flight, load shedding policy |
| Open breaker | Dependency failure ratio vượt ngưỡng | Kiểm recovery window/probe và failure classification |
| 401/403 | Xác thực/authorization | Kiểm secret/issuer/scope, không retry mù |
| 200 nhưng JSON lỗi | Schema drift/corruption | Contract tests, dừng retry body errors |

### 27.3. Hành động giảm thiểu

- Chặn vòng retry không giới hạn; giảm maxAttempts hoặc tạm tắt retry nếu amplification.
- Giữ timeout/deadline hữu hạn, reject thay vì queue vô hạn.
- Kích hoạt circuit breaker/cân chỉnh bulkhead theo SLO và tác động các callers.
- Dùng cache/fallback **chỉ khi business chấp nhận stale data**.
- Không tăng connection pool/threads vô tội vạ để che vendor chậm; có thể tăng tải upstream.
- Dùng dashboards để phân biệt local saturation với vendor outage.
- Nếu lỗi credential, xử lý secret/authorization chứ không tăng retry.
- Khi phục hồi, theo dõi half-open probes và tránh bật lại traffic ồ ạt.

### 27.4. Sau sự cố

Ghi lại timeline, số attempts trên mỗi logical call, request volume amplification, timeouts, rejections, fallback outcomes, thời gian phục hồi và điểm thiếu của test fixture. Bổ sung regression test đúng failure mode đã gặp; không chỉ tăng timeout mà không điều tra nguyên nhân.

## 28. Bảng kết quả thí nghiệm và tiêu chí chấp nhận

Hãy ghi lại kết quả thực tế vào bảng sau sau khi chạy suite trên JDK/Spring/MockWebServer versions của dự án.

| Scenario | Expected | Evidence cần nộp | Observed |
| --- | --- | --- | --- |
| F01 200 JSON | StockResponse 12 units | Method/path/header/count | Ghi khi chạy |
| F02 missing units | Contract error | DTO validation exception | Ghi khi chạy |
| F03 malformed JSON | Decode error | Error class, không leak body | Ghi khi chạy |
| F05 404 | Một call, no retry | Count=1 | Ghi khi chạy |
| F07 429 | Retry-After giữ nguyên, no blind retry | Status/header/deadline | Ghi khi chạy |
| F08 503→200 | GET success sau 2 attempts | Count=2, fake wait | Ghi khi chạy |
| F09 503×2 | Dừng maxAttempts=2 | Count=2, typed error | Ghi khi chạy |
| F10 slow headers | Timeout hữu hạn | Error, no hanging test | Ghi khi chạy |
| F11 slow body | Không coi 200 headers là success | Body timeout/result | Ghi khi chạy |
| F13 disconnect | Transport error | Exception class/received requests | Ghi khi chạy |
| F16 overload | Local reject/cap | Max in-flight & reject count | Ghi khi chạy |
| F18 POST unknown outcome | No unsafe replay | Count under configured transport | Ghi khi chạy |
| F20 breaker OPEN | Fail fast | Không có new provider call | Ghi khi chạy |
| F21 cancellation | Hủy attempts, release slot | In-flight & cleanup | Ghi khi chạy |
| F22 recovery | Calls thành công sau probes | Breaker state & success rate | Ghi khi chạy |

Các cột **Observed** để người học điền, không phải kết quả đã được đo. Test suite không tự chứng minh production SLO: còn cần load test tách biệt và so CPU/memory/pool behavior dưới tải thực tế.

### 28.1. Chấm điểm đề xuất

| Nhóm | Trọng số |
| --- | ---: |
| HTTP client, typed status/transport/contract errors | 20% |
| Fault injection và tests timeout/disconnect/body lỗi | 20% |
| GET bounded retry, Retry-After, max attempts/deadline | 20% |
| Bulkhead và circuit breaker/overload tests | 15% |
| Không replay POST và bảo vệ credentials | 10% |
| Cancellation/connection cleanup và test isolation | 10% |
| Metrics/runbook/report reproducibility | 5% |

**Điều kiện cần để đạt:** không gọi production, dynamic local test server, finite timeouts, không có infinite retry, không retry POST mutation ngoài contract, không log secrets và không có test threads/pending responses bị bỏ lại sau test.

### 28.2. Bằng chứng quan trọng hơn số lượng tests

Một test 503→200 chỉ assert result cuối có thể pass dù client đã gửi ba attempts. Luôn assert request count. Một test circuit breaker chỉ assert một exception có thể pass vì lỗi HTTP thông thường; phải kiểm state OPEN và không thêm HTTP request. Một test bulkhead chỉ assert reject khi capacity=0 không chứng minh slot release; phải test hồi phục sau release.

## 29. Anti-pattern cần tránh

| Anti-pattern | Tại sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Tăng timeout vô hạn khi provider chậm | Giữ threads/connections và kéo SLA | Finite phase timeout + overall deadline |
| Retry mọi 4xx/5xx | Làm tăng tải và lặp lỗi không sửa được | Allowlist status/retry policy |
| Mỗi tầng tự retry | Multiplicative attempts | Một retry owner, quan sát physical count |
| Retry POST sau socket reset | Duplicate business side effects | Idempotency/reconciliation |
| Coi socket timeout là HTTP 500 | Mất thông tin failure phase | Typed transport outcome |
| Coi HTTP 200 là body hợp lệ | Che schema drift/malformed JSON | Deserialize + validate contract |
| Chỉ test delay headers | Bỏ qua body stalls | Body delay/throttle/truncation |
| Dùng Thread.sleep để đồng bộ test | Flaky, chậm | Latch/dispatcher/fake ticker |
| Hardcode port fake server | Port conflict trên CI | Dynamic local port |
| Queue vô hạn khi dependency lỗi | Memory/thread pressure | Bounded queue/bulkhead |
| Dùng semaphore như rate limiter | Vẫn có thể vượt requests/s quota | Rate limiter riêng |
| Breaker ghi nhận mọi 404 như outage | Mở breaker khi input sai | Failure classification |
| Dùng stale stock 0 làm fallback | Sai nghiệp vụ | Explicit unavailable/stale with TTL |
| Đọc body không giới hạn | OOM/DoS | Byte cap/streaming |
| Không close streams/response | Leak connections | try-with-resources/cancellation |
| Tạo RestClient per request | Mất connection reuse | Singleton/reusable client |
| Log raw Authorization/header/body | Token/PII leakage | Redacted metadata |
| Tắt TLS verification | MITM/security regression | Truststore/test CA đúng |
| Dùng mock port để kết luận HTTP client đúng | Không kiểm wire/URI/headers | Real client + fake HTTP server |
| Chỉ assert p95 từ một lần test | Không có giá trị thống kê | Performance suite tách biệt |
| Đưa chaos faults vào vendor production | Tác động ngoài kiểm soát | Local/staging có quyền và giới hạn |

## 30. Checklist trước khi nộp

1. Có đọc đúng contract Inventory GET/POST, method và idempotency semantics không?
2. Cấu hình base URL/credential/timeout có thể thay đổi theo environment không?
3. Test fake server có dynamic port, startup/teardown rõ không?
4. API key chỉ gửi tới origin tin cậy, redirect bị hạn chế không?
5. Client được tái sử dụng; không tạo HTTP transport per request chứ?
6. DTO dùng boxed types để phát hiện required field thiếu chưa?
7. Status exceptions giữ mã HTTP; transport failures không bịa status chưa?
8. 400, 401, 403, 404, 429, 500, 503 có tests phân loại không?
9. Slow headers và slow body có tests khác nhau không?
10. Connection reset, no response và truncated body có finite timeout không?
11. Retry GET có max attempts, backoff, deadline và cancellation không?
12. Retry-After hỗ trợ delta-seconds/HTTP-date và giới hạn budget không?
13. Có verify số physical requests thực sự gửi không?
14. POST mutation có tránh replay khi remote outcome unknown không?
15. Bulkhead có giới hạn in-flight và release slot trong finally không?
16. Breaker OPEN có từ chối ngay mà không gọi provider không?
17. Half-open recovery có bounded probes không?
18. Metrics phân biệt logical operations và physical attempts không?
19. Có tách provider 429 với local bulkhead rejection không?
20. Response body có cap và đúng lifecycle close/release không?
21. Error/cancellation có được map theo contract và không nuốt interrupt không?
22. Cache fallback chỉ dùng với stale TTL/business approval không?
23. Test không chia sẻ mutable response queue giữa parallel tests chứ?
24. Test results có deterministic assertions thay vì exact millisecond timing không?
25. Logs/traces/reports đã redacted tokens/PII chưa?
26. Có runbook và evidence table ghi expected/observed không?
27. Không có scripts hoặc fault injection chạm vendor production chứ?

## 31. Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, request factories, status handling và message conversion.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): Boot RestClient customization.
- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): config binding và môi trường.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): timeout, redirect, lifecycle.
- [Java SE 21 — HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html): request timeout và body publishers.
- [OkHttp MockWebServer](https://github.com/square/okhttp/tree/master/mockwebserver): fake server, response queue, RecordedRequest, socket policies.
- [WireMock — Simulating Faults](https://wiremock.org/docs/simulating-faults/): fixed/random delays, network faults.
- [WireMock — Request Matching](https://wiremock.org/docs/request-matching/): request stubs và verification.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): retry, circuit breaker, bulkhead, rate limiter.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html): StepVerifier và deterministic reactive tests.
- [Spring Framework — Observability](https://docs.spring.io/spring-framework/reference/integration/observability.html): client observations.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP status/method/idempotency semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): 429 Too Many Requests.
- [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): kiểm soát outbound origins.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): logs an toàn.

**Phạm vi:** API/SocketPolicy/timeout semantics có thể thay đổi theo major versions của MockWebServer, JDK, Spring và Resilience4j. Đối chiếu đúng dependency versions đang pin trong project. Ví dụ minh họa không thay thế việc biên dịch/chạy tests trong môi trường thực hành. Một fake server chứng minh client behavior với dữ liệu đã kiểm soát, không tự chứng minh provider thật tuân contract.

## 32. Tổng kết

Một HTTP client **chịu lỗi tốt** không phải client luôn retry đến khi thành công. Nó là client biết **khi nào chờ, khi nào thử lại, khi nào từ chối ngay, khi nào hủy, khi nào trả lỗi rõ ràng và khi nào phục hồi**. Khi mô phỏng slow headers/body, 429/503, disconnect, no response và overload bằng local fake server, chúng ta kiểm tra được điểm yếu trước khi chúng gây hậu quả trong production.

Kết quả quan trọng nhất của bài tập là một chuỗi bằng chứng: request thật đúng contract; retry không nhân tải vô hạn; bulkhead và breaker giới hạn blast radius; cancellation và connection lifecycle không gây leak; metrics/runbook cho phép phân biệt lỗi provider với local saturation. Những nguyên tắc này áp dụng khi dùng JDK HttpClient, Spring RestClient, Spring WebClient hoặc thư viện HTTP tương tự, với chính sách cụ thể được xác minh bằng test của transport đang dùng.











