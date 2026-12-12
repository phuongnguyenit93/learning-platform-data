# Kiểm tra adapter HTTP với server giả lập tại ranh giới mạng

## 1. Bài toán: HTTP client có thực sự giao tiếp đúng không?

Giả sử một dịch vụ đặt hàng cần kiểm tra tồn kho tại hệ thống đối tác trước khi tạo đơn. `OrderService` gọi cổng nghiệp vụ `InventoryGateway.lookup(sku, warehouse, correlationId)`. Adapter triển khai cổng này bằng Spring `RestClient` hoặc `WebClient`: ghép URI, gửi HTTP request, đính kèm API key và correlation ID, nhận JSON, xử lý status code và trả về `StockLevel`.

Nếu test chỉ dùng Mockito để cấu hình `when(inventoryGateway.lookup(...)).thenReturn(...)`, chúng ta kiểm tra được **cách service phản ứng với kết quả đã cho**, nhưng không phát hiện các lỗi sau:

- Adapter gửi `GET /v1/stock` thay vì `GET /v1/stocks/{sku}`.
- Thiếu query parameter `warehouse`, encode sai SKU hoặc gọi nhầm host.
- Không gửi `X-Api-Key`, `Accept` hoặc correlation ID.
- JSON response đã đổi kiểu dữ liệu mà Jackson không parse được.
- HTTP 404 bị hiểu như tồn kho 0; 503 bị đưa thành lỗi nghiệp vụ không retry.
- Client thiếu connect/read timeout hoặc retry POST tạo side effect trùng.
- Spring configuration trỏ nhầm sang production endpoint khi chạy CI.

Ngược lại, gọi provider production trong mọi pull request sẽ tạo phụ thuộc vào mạng công cộng, rate limit, secrets, dữ liệu không xác định và môi trường thay đổi. Cách giải quyết phù hợp là **giữ adapter và HTTP client thật, thay dịch vụ ngoài bằng một HTTP server giả lập thực sự lắng nghe cổng TCP**.

Trong chương **HTTP client và dịch vụ ngoài**, module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` hướng tới xác minh tích hợp thật giữa API, service, database, messaging và dependency ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI. Server giả lập ở ranh giới mạng cho phép chúng ta kiểm soát phía nhà cung cấp mà vẫn kiểm tra đường giao tiếp của mã sản phẩm.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt mock Java method, HTTP mock server và sandbox/provider thật.
2. Xác định thành phần thuộc phạm vi kiểm thử adapter: URI, header, request body, client stack, HTTP status, JSON, exception mapping.
3. Khởi động WireMock hoặc OkHttp MockWebServer trên port động và đưa base URL vào Spring TestContext.
4. Viết JUnit test với `RestClient` thật gọi WireMock qua TCP, xác minh cả **request đã gửi** và **kết quả adapter trả về**.
5. Kiểm thử happy path, 404/429/503, response sai hợp đồng, timeout, retry và idempotency.
6. Áp dụng ý tưởng tương tự với `WebClient`/Reactor và `StepVerifier`.
7. Ghép HTTP mock server vào integration test xuyên API → service → PostgreSQL Testcontainers.
8. Quản lý vòng đời, security, contract verification và CI để test không “xanh giả”.

## 2. Bản đồ ranh giới: thay server ngoài, không thay adapter

```mermaid
flowchart LR
    S["OrderService thật"] -->|"InventoryGateway port"| A["HttpInventoryAdapter thật"]
    A -->|"RestClient / WebClient thật"| H["HTTP qua TCP localhost"]
    H --> W["WireMock server giả lập"]
    W -->|"Status + headers + JSON"| H
    H --> A
    A -->|"StockLevel hoặc domain error"| S
```

Ở đây:

- **Mã thật:** adapter, client configuration, URI builder, JSON serializer/deserializer, response/error mapping, timeout policy và HTTP transport.
- **Đối tác giả lập:** server trả status/body/headers/delay/fault theo stub được định nghĩa trong test.
- **Resource khác:** PostgreSQL hoặc Kafka có thể là thật qua Testcontainers khi scenario cần chúng, nhưng không bắt buộc trong test chỉ tập trung HTTP adapter.

| Cấp test | Thứ được thay | Có request HTTP qua socket? | Kết luận hợp lệ |
|---|---|---:|---|
| Unit test service | Mock `InventoryGateway` | Không | Service xử lý kết quả giả lập đúng |
| **Integration test HTTP adapter** | Mock server bên ngoài | **Có** | Adapter xây request và hiểu response/lỗi theo contract giả lập |
| API + DB integration | Mock provider; API/service/DB thật | Có, ở nhiều ranh giới | Workflow và persistence theo các assertions đã chạy |
| Provider contract/sandbox | Provider thực hoặc provider verification | Có | Provider đáp ứng một tập contract tại môi trường/version đã kiểm tra |

**Giới hạn quan trọng:** một WireMock test xanh **không chứng minh** provider thật đang online hoặc đã triển khai đúng contract. Mock server phản ánh chính những giả định mà nhóm cấu hình; cần provider verification và smoke/sandbox test nếu yêu cầu.

## 3. Chốt hợp đồng HTTP trước khi dựng stub

Hợp đồng giả định cho inventory provider:

| Thành phần | Điều kiện |
|---|---|
| Method | `GET` |
| Path | `/v1/stocks/{sku}` |
| Query | `warehouse=WH-HCM` hoặc mã kho được yêu cầu |
| Request headers | `Accept: application/json`, `X-Api-Key`, `X-Correlation-ID` |
| HTTP 200 | JSON có `sku`, `warehouse`, `available` không âm |
| HTTP 404 | Không nhận diện SKU, khác với SKU có `available=0` |
| HTTP 429 | Rate limit; có thể kèm `Retry-After` |
| HTTP 503 | Provider tạm thời không sẵn sàng |
| Timeout | Không có response đáng tin trước deadline |
| JSON lỗi | Không đúng schema hoặc sai SKU/warehouse |
| Business behavior | Chỉ GET dữ liệu, không được tạo shipment/payment side effect |

Ví dụ request:

```http
GET /v1/stocks/SKU-42?warehouse=WH-HCM HTTP/1.1
Host: localhost:<dynamic-port>
Accept: application/json
X-Api-Key: <synthetic-test-key>
X-Correlation-ID: it-corr-001
```

Response mẫu:

```json
{
  "sku": "SKU-42",
  "warehouse": "WH-HCM",
  "available": 7
}
```

Trong domain, có thể dùng:

```java
public record StockLevel(
    String sku, String warehouse, int available
) {}

public record PartnerStockReply(
    String sku, String warehouse, int available
) {}
```

Hai record hiện có field giống nhau để dễ hiểu. Trong ứng dụng thật, **DTO đối tác và model nghiệp vụ nên tách** để có thể thay đổi schema provider mà không làm lan rộng thay đổi tới domain.

### Các ca âm tính cần nói rõ trước khi test

Một adapter không nên tự đổi tất cả lỗi thành “available 0”. `404` nghĩa SKU không tồn tại; `503` nghĩa chưa lấy được dữ liệu; `200 available=0` mới là tồn kho hợp lệ bằng 0 theo ví dụ. Chính sách từ chối, fallback hoặc retry phải là quyết định nghiệp vụ riêng, không thể suy từ một số HTTP status chung.

## 4. Dùng port/adapter để test đúng thành phần

Interface nghiệp vụ:

```java
public interface InventoryGateway {
    StockLevel lookup(
        String sku, String warehouse, String correlationId
    );
}
```

Các nhóm test:

- Với `OrderService`: mock `InventoryGateway` để kiểm tra việc đặt hàng khi stock đủ, thiếu hoặc gateway lỗi.
- Với `HttpInventoryAdapter`: chạy adapter thật qua mock server HTTP; test method/path/header/JSON/error.
- Với full workflow: giữ `OrderService` và adapter thật, PostgreSQL thật; chỉ giả lập inventory provider.

**Sai lầm:** đặt tên `HttpInventoryAdapterIT` nhưng tạo `@Mock RestClient`, rồi verify `get()` được gọi. Đó là test tương tác của object, không có bằng chứng request qua network hay message converter xử lý JSON thật.

## 5. WireMock và MockWebServer có vai trò gì?

| Công cụ | Trường hợp phù hợp | Tính năng chính |
|---|---|---|
| **WireMock** | Nhiều request patterns, xác minh URL/header/body, lỗi/delay, trạng thái qua nhiều request | `stubFor`, request matching, `verify`, scenarios, faults |
| **OkHttp MockWebServer** | Server nhỏ, xếp response theo thứ tự, đọc từng request nhận được | `enqueue`, `takeRequest`, `RecordedRequest` |
| Mockito | Service unit test không cần network | Stubbing/verification method call |

WireMock chạy trong JVM JUnit nhưng **mở HTTP listening socket thật**, khác với mock bean. Không cần Docker chỉ để chạy WireMock. Testcontainers sẽ hữu ích khi cần thêm PostgreSQL, Kafka hoặc service container khác.

Khi test chỉ cần một số endpoint rõ ràng, WireMock standalone với dynamic port là đủ; không cần dựng full provider application hay làm test chậm vì khởi động những dependency ngoài phạm vi.

## 6. Cấu hình `RestClient` thật trong Spring

Ví dụ dùng **Spring Framework 6.1+ / Spring Boot 3.2+**. Một configuration trong ứng dụng tạo client với base URL, API key và timeout; test chỉ thay giá trị property, không thay cách gửi HTTP.

```java
import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
public class InventoryHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(
            @Value("${inventory.base-url}") String baseUrl,
            @Value("${inventory.api-key}") String apiKey) {

        SimpleClientHttpRequestFactory factory =
            new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(Duration.ofSeconds(1));
        factory.setReadTimeout(Duration.ofMillis(300));

        return RestClient.builder()
            .baseUrl(baseUrl)
            .requestFactory(factory)
            .defaultHeader("X-Api-Key", apiKey)
            .build();
    }

    @Bean
    HttpInventoryAdapter httpInventoryAdapter(
            RestClient inventoryRestClient) {
        return new HttpInventoryAdapter(inventoryRestClient);
    }
}
```

**Điểm thiết kế:**

- Cấu hình môi trường sở hữu `inventory.base-url`; adapter **không hard-code** host production.
- API key được cấp qua secret manager/runtime config; trong JUnit chỉ dùng `test-key` tổng hợp.
- `300 ms` là timeout ngắn **để minh họa và thử timeout**; production phải đặt dựa trên SLO, tải, mạng, pool và overall deadline. Timeout 300 ms không phải khuyến nghị phổ quát.
- Với Spring Boot có auto-configured `RestClient.Builder`, dự án có thể inject builder từ Boot để giữ observability/customizations. Ở ví dụ này dùng `RestClient.builder()` để chọn lọc Spring context đơn giản và hiển thị rõ cấu hình.
- Client stack khác có thể cần cấu hình connect/read timeout, connection pool, TLS và retry bằng API riêng; không copy mù các giá trị.
- Không mặc định có retry chỉ vì đã đặt read timeout.

## 7. Adapter production: từ response HTTP sang domain

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestClientResponseException;

public final class HttpInventoryAdapter implements InventoryGateway {
    private final RestClient restClient;

    public HttpInventoryAdapter(RestClient restClient) {
        this.restClient = restClient;
    }

    @Override
    public StockLevel lookup(
            String sku, String warehouse, String correlationId) {
        try {
            PartnerStockReply reply = restClient.get()
                .uri(builder -> builder
                    .path("/v1/stocks/{sku}")
                    .queryParam("warehouse", warehouse)
                    .build(sku))
                .header("X-Correlation-ID", correlationId)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(PartnerStockReply.class);

            if (reply == null
                || !sku.equals(reply.sku())
                || !warehouse.equals(reply.warehouse())
                || reply.available() < 0) {
                throw new PartnerContractException(
                    "Inventory response violates contract"
                );
            }
            return new StockLevel(
                reply.sku(), reply.warehouse(), reply.available()
            );
        } catch (RestClientResponseException ex) {
            int status = ex.getStatusCode().value();
            if (status == 404) {
                throw new UnknownSkuException(
                    "Partner does not know SKU", ex
                );
            }
            if (status == 429 || status >= 500) {
                throw new UpstreamUnavailableException(
                    "Inventory partner HTTP " + status, ex
                );
            }
            throw new PartnerContractException(
                "Inventory partner HTTP " + status, ex
            );
        } catch (ResourceAccessException ex) {
            throw new UpstreamUnavailableException(
                "Inventory transport failure", ex
            );
        } catch (RestClientException ex) {
            throw new PartnerContractException(
                "Cannot parse inventory response", ex
            );
        }
    }
}
```

Các exception domain minh họa (thay bằng error hierarchy thực tế trong dự án):

```java
class UnknownSkuException extends RuntimeException {
    UnknownSkuException(String message, Throwable cause) {
        super(message, cause);
    }
}

class UpstreamUnavailableException extends RuntimeException {
    UpstreamUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

class PartnerContractException extends RuntimeException {
    PartnerContractException(String message) {
        super(message);
    }
    PartnerContractException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

### Vì sao phân loại exception?

| Tình huống | Kết quả adapter ví dụ | Điều không nên làm |
|---|---|---|
| 200 available=0 | `StockLevel(...,0)` | Đánh đồng với provider outage |
| 200 JSON sai SKU hoặc tồn kho âm | `PartnerContractException` | Tin response sai, đặt nhầm hàng |
| 404 unknown SKU | `UnknownSkuException` | Retry vô hạn hoặc đổi thành 0 mà không có policy |
| 429/503 | `UpstreamUnavailableException` | Che HTTP status, đánh dấu SKU không có |
| Connection/read timeout | `UpstreamUnavailableException` | Cho rằng provider chưa xử lý gì |
| 401/403/400 | `PartnerContractException` theo mẫu | Retry với cùng credentials sai |
| 200 invalid JSON | `PartnerContractException` | Nuốt lỗi converter rồi trả object rỗng |

Những mapping này là **hợp đồng giả định**, không phải quy định HTTP chung cho mọi nhà cung cấp. Một dự án có thể dùng typed `Result` thay exception, hoặc phân loại 401 thành lỗi cấu hình riêng. Điều bắt buộc là mapping rõ, có thể kiểm tra và không làm mất thông tin về nguyên nhân.

**Bảo mật:** không đưa API key, authorization header hay response payload chứa PII vào exception message. Log nên có dependency name, HTTP status hoặc loại network error, correlation ID và đường dẫn đã làm sạch.

## 8. JUnit + Spring TestContext + WireMock server qua cổng động

Đây là ví dụ test thực hành chính. Nó dùng đúng `InventoryHttpConfiguration` và `HttpInventoryAdapter` ở mục 6–7, không dùng Mockito cho HTTP client. Spring chỉ tạo **context chọn lọc** cho adapter; WireMock lắng nghe TCP thật trên port được hệ điều hành cấp động.

Giả định dependency test gồm JUnit Jupiter, Spring Test, Jackson JSON converter, AssertJ và WireMock version tương thích.

```java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

import com.github.tomakehurst.wiremock.WireMockServer;

import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.wireMockConfig;
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Execution(ExecutionMode.SAME_THREAD)
@SpringJUnitConfig(InventoryHttpConfiguration.class)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class HttpInventoryAdapterIT {

    private static final WireMockServer partner =
        new WireMockServer(wireMockConfig().dynamicPort());

    static {
        // Server được start trước khi Spring đọc properties.
        partner.start();
    }

    @DynamicPropertySource
    static void partnerProperties(DynamicPropertyRegistry registry) {
        registry.add("inventory.base-url", partner::baseUrl);
        registry.add("inventory.api-key", () -> "test-key");
    }

    @Autowired HttpInventoryAdapter adapter;

    @BeforeEach
    void reset() {
        partner.resetAll();
    }

    @AfterAll
    static void shutdown() {
        partner.stop();
    }

    @Test
    void success_mapsResponseAndVerifiesHttpRequest() {
        partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
            .withQueryParam("warehouse", equalTo("WH-HCM"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-42",
                  "warehouse": "WH-HCM",
                  "available": 7
                }
                """)));

        StockLevel actual = adapter.lookup(
            "SKU-42", "WH-HCM", "it-corr-001"
        );

        assertThat(actual).isEqualTo(
            new StockLevel("SKU-42", "WH-HCM", 7)
        );

        partner.verify(1, getRequestedFor(
                urlPathEqualTo("/v1/stocks/SKU-42"))
            .withQueryParam("warehouse", equalTo("WH-HCM"))
            .withHeader("X-Api-Key", equalTo("test-key"))
            .withHeader(
                "X-Correlation-ID", equalTo("it-corr-001")
            )
            .withHeader(
                "Accept", containing("application/json")
            ));
    }

    @Test
    void unknownSku_maps404AndDoesNotPretendZeroStock() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/UNKNOWN"))
            .willReturn(aResponse()
                .withStatus(404)
                .withHeader("Content-Type", "application/json")
                .withBody("""
                    {"code":"SKU_NOT_FOUND"}
                    """)));

        assertThatThrownBy(() ->
            adapter.lookup("UNKNOWN", "WH-HCM", "it-corr-002")
        ).isInstanceOf(UnknownSkuException.class);

        partner.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/stocks/UNKNOWN")
        ));
    }

    @Test
    void unavailable503_mapsTypedTransientFailure() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-503"))
            .willReturn(aResponse()
                .withStatus(503)
                .withHeader("Retry-After", "3")));

        assertThatThrownBy(() ->
            adapter.lookup("SKU-503", "WH-HCM", "it-corr-003")
        ).isInstanceOf(UpstreamUnavailableException.class)
         .hasMessageContaining("503");

        partner.verify(1, getRequestedFor(
            urlPathEqualTo("/v1/stocks/SKU-503")
        ));
    }

    @Test
    void wrongBusinessFields_areContractViolation() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-42"))
            .willReturn(okJson("""
                {
                  "sku": "OTHER-SKU",
                  "warehouse": "WH-HCM",
                  "available": -5
                }
                """)));

        assertThatThrownBy(() ->
            adapter.lookup("SKU-42", "WH-HCM", "it-corr-004")
        ).isInstanceOf(PartnerContractException.class);
    }

    @Test
    void delayedResponse_hitsConfiguredReadTimeout() {
        partner.stubFor(get(urlPathEqualTo(
                "/v1/stocks/SKU-SLOW"))
            .willReturn(okJson("""
                {
                  "sku": "SKU-SLOW",
                  "warehouse": "WH-HCM",
                  "available": 1
                }
                """).withFixedDelay(1500)));

        // Client read timeout trong ví dụ: 300 ms.
        // Không assert số milliseconds elapsed chính xác.
        assertThatThrownBy(() ->
            adapter.lookup("SKU-SLOW", "WH-HCM", "it-corr-005")
        ).isInstanceOf(UpstreamUnavailableException.class);
    }
}
```

### 8.1. Vì sao đây là integration test tại ranh giới mạng?

- WireMock mở HTTP socket thật trên `localhost:<dynamic-port>`.
- Spring `@DynamicPropertySource` đưa URL của server giả lập vào client configuration.
- `RestClient` thật serialize request, tạo URI/headers, gửi network request và deserialize JSON.
- Adapter thật chuyển 200/404/503/timeout/contract mismatch thành domain result/error.
- WireMock `verify(...)` kiểm tra request thực tế mà server nhận được.

**Khi áp dụng vào dự án:** điều chỉnh package/import, DTO, các phiên bản thư viện và cấu hình test runtime tương ứng; ví dụ minh họa hành vi adapter thật qua WireMock, không thay thế bước biên dịch và chạy kiểm thử trong source code của ứng dụng.

### 8.2. Vòng đời mock server phải nhất quán với Spring context

- `partner.start()` chạy trước lúc Spring cần base URL; dynamic port tránh collision.
- `@BeforeEach partner.resetAll()` dọn stubs và request journal trước từng method.
- `@Execution(SAME_THREAD)` tránh hai method cùng reset state server khi chạy chồng.
- `@AfterAll` dừng server.
- `@DirtiesContext(AFTER_CLASS)` tránh Spring TestContext cache giữ `RestClient` với URL của server đã dừng.

Một lựa chọn khác là WireMock JUnit extension điều khiển start/stop. Dù dùng cách nào, phải xem **lifecycle của mock server** và **lifecycle của Spring ApplicationContext** cùng nhau. Context bị reuse qua class trong khi server per-class đã dừng là nguyên nhân phổ biến của connection refused chỉ xảy ra khi chạy cả suite.

## 9. MockWebServer: khi muốn đọc từng request đã nhận

OkHttp MockWebServer cung cấp queue response và request journal:

```java
MockWebServer server = new MockWebServer();
server.start();

try {
    server.enqueue(new MockResponse()
        .setResponseCode(200)
        .addHeader("Content-Type", "application/json")
        .setBody("""
            {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
            """));

    String baseUrl = server.url("/").toString();

    // Wiring RestClient production với baseUrl test,
    // rồi gọi HttpInventoryAdapter.lookup(...).

    RecordedRequest request =
        server.takeRequest(2, TimeUnit.SECONDS);

    assertThat(request).isNotNull();
    assertThat(request.getMethod()).isEqualTo("GET");
    assertThat(request.getPath())
        .isEqualTo("/v1/stocks/SKU-42?warehouse=WH-HCM");
} finally {
    server.shutdown();
}
```

Đây là **đoạn thao tác rút gọn**, không phải một class chạy độc lập: cần imports, adapter/configuration thật và phiên bản OkHttp MockWebServer phù hợp. API/package khác nhau theo phiên bản thư viện.

- `enqueue` rất thuận tiện để mô phỏng lần thứ nhất trả 503, lần thứ hai trả 200.
- `takeRequest(timeout)` giúp kiểm tra request thực được gửi, tránh chờ vô hạn.
- Nếu chỉ enqueue mà **không đọc/verify RecordedRequest**, adapter có thể gọi nhầm URI vẫn nhận body 200 và test xanh.
- WireMock thuận tiện hơn khi có nhiều endpoint, matcher query/header/body và stateful scenario; không bắt buộc dùng cả hai công cụ cùng lúc.

## 10. Xác minh request, không chỉ xác minh response

Một stub quá lỏng có thể khiến mọi request trả 200. Một adapter đổi nhầm method/path vẫn pass nếu test chỉ so `StockLevel.available`.

### Checklist request ở ranh giới

| Thuộc tính | Điều cần xác minh | Sai lệch có thể phát hiện |
|---|---|---|
| Method | GET/POST/PUT đúng | Refactor chọn nhầm HTTP method |
| Path | Version, resource path, path parameter | Đổi `/v1` → `/v2` thiếu kiểm soát |
| Query | warehouse, pagination, filters | Query bị bỏ hoặc encode sai |
| Headers | API key, Accept, Content-Type, correlation ID | Thiếu auth/tracing/format |
| Request body | JSON fields, kiểu dữ liệu và giá trị | Enum/date/decimal bị đổi |
| Request count | Chính xác 1 cho success/4xx không retry | Duplicate call, retry ngoài ý muốn |
| Error body | Code/status mapping theo contract | Không hiểu lỗi provider |
| Unmatched requests | Không có call nằm ngoài contract | Adapter gọi thêm endpoint lạ |

**Không kiểm tra chi tiết vô hại:** thứ tự header, thứ tự JSON properties hoặc thứ tự query parameters thường không được API contract yêu cầu. Nếu hệ thống dùng request signature/HMAC và canonicalization byte-for-byte, đó là ngoại lệ cần test riêng.

### URL encoding

Khi SKU có dấu cách, ký tự Unicode hoặc slash theo domain, cần test cách xây URI. Đừng nối chuỗi không encode:

```java
// Dễ sai với ký tự đặc biệt:
String url = baseUrl + "/v1/stocks/" + sku;

// Dùng URI builder/templates và xem request thực:
restClient.get()
    .uri(builder -> builder
        .path("/v1/stocks/{sku}")
        .queryParam("warehouse", warehouse)
        .build(sku));
```

Hành vi encode slash phụ thuộc URI template/client version. Nếu SKU không được chứa slash, validation có thể từ chối input từ đầu. Đừng giả định mọi URI builder tự đảm bảo đúng semantics của một identifier bất kỳ.

## 11. Ma trận test lỗi HTTP quan trọng

| Provider behavior | Adapter behavior minh họa | Cần retry? |
|---|---|---|
| 200, available=7 | `StockLevel(7)` | Không |
| 200, available=0 | `StockLevel(0)` | Không |
| 200, JSON thiếu/sai SKU | Contract violation | Không retry tự động vô hạn |
| 200, malformed JSON | Decode/protocol error | Theo policy |
| 204 No Content | Empty hoặc contract error tùy hợp đồng | Không mặc định |
| 400 | Request/client contract error | Thường không |
| 401/403 | Auth/configuration issue | Không retry cùng credential sai |
| 404 | Unknown SKU/domain rule | Không mặc định |
| 409 | Conflict cần diễn giải theo provider | Theo policy |
| 429 | Throttling, có thể có Retry-After | Có thể retry giới hạn |
| 500/502/503/504 | Transient upstream failure | Có thể retry giới hạn |
| Connection refused | Transport failure | Có thể theo policy |
| Read timeout | Không có response đáng tin | Có thể theo policy/idempotency |
| Redirect tới host khác | Security/protocol risk | Không tự gửi secret tới host lạ |

### Không được đánh đồng lỗi với dữ liệu nghiệp vụ

```java
// Anti-pattern: mọi lỗi đối tác đều thành "không còn hàng".
try {
    return adapter.lookup(sku, warehouse, correlationId);
} catch (Exception ignored) {
    return new StockLevel(sku, warehouse, 0);
}
```

Với lỗi 503 hoặc timeout, `available=0` không phải dữ liệu được provider xác nhận. Nếu business có chính sách “fail closed” để bảo vệ an toàn, nên biểu diễn rõ trạng thái **availability unknown** thay vì giả mạo kết quả inventory=0 và mất diagnostic.

### JSON invalid không chỉ là JSON parser fail

Body hợp lệ về cú pháp vẫn có thể sai nghĩa: `sku` khác request, `warehouse` khác kho hoặc `available=-5`. Integration test nên có **semantic validation** như trong adapter mục 7. Đó là lý do mock server test có giá trị vượt một unit test parser thuần.

## 12. Timeout và network fault: không phụ thuộc đồng hồ tuyệt đối

Có các deadline khác nhau:

- **Connect timeout:** không thiết lập connection tới server kịp.
- **Read/response timeout:** connection đã có, nhưng response/body không đến trước deadline.
- **Overall deadline:** tổng thời gian gồm connect, số lần retry, backoff và request processing.
- **Test verification timeout:** JUnit/StepVerifier chờ outcome không quá giới hạn.

Ở mục 8, WireMock delay 1500 ms và RestClient read timeout 300 ms. Test nên assert lỗi `UpstreamUnavailableException`, không yêu cầu elapsed time chính xác 300 ms: scheduler, TLS/transport và CI tải cao tạo sai số.

### 503 khác timeout

HTTP 503 là **response có status**, có thể đi với `Retry-After`. Timeout là **không nhận được response đáng tin**. Có thể gom vào nhóm unavailable ở domain, nhưng log/telemetry nên giữ chi tiết để biết dịch vụ đang báo bảo trì hay đường mạng bị nghẽn.

### Connection-refused test

Nếu muốn thử connection refused, dùng một port/resource riêng được chủ động đóng để tránh dừng WireMock chung giữa các tests. Khi mock server được chia sẻ, việc stop giữa một test có thể làm class khác fail sai nguyên nhân. Khi cần mô phỏng reset/malformed HTTP, dùng các fault mode mà phiên bản WireMock hỗ trợ và assert exception thực của client stack.

## 13. Retry, backoff và idempotency: phải kiểm tra toàn bộ chuỗi

Một adapter có thể dùng Resilience4j, Spring Retry hoặc Reactor `retryWhen`. Test retry cần bảo đảm:

1. Phân loại lỗi retryable (429/503/transport) và non-retryable (400/401/404 theo hợp đồng).
2. Tổng số HTTP attempts **bao gồm cả lần đầu**.
3. Số lần tối đa và overall deadline hữu hạn.
4. Backoff/jitter không làm quá tải nhà cung cấp.
5. Các header, request ID và idempotency key ổn định giữa những lần thử.
6. Sau response thành công, không gọi thêm lần nữa.

### WireMock scenario: 503 rồi 200

```java
partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .inScenario("temporarily-down")
    .whenScenarioStateIs(STARTED)
    .willReturn(aResponse().withStatus(503))
    .willSetStateTo("healthy"));

partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .inScenario("temporarily-down")
    .whenScenarioStateIs("healthy")
    .willReturn(okJson("""
        {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
        """)));
```

**Lưu ý:** adapter minh họa ở mục 7 **không tự retry**. Chỉ dùng scenario trên để kiểm tra hai calls nếu dự án đã có retry decorator thật; nếu chưa, test đúng phải nhận `UpstreamUnavailableException` ngay lần đầu. Không viết JUnit mong một behavior mà production code không thực hiện.

### POST không mặc nhiên an toàn để retry

Với API tạo thanh toán/đặt chỗ, read timeout có thể xảy ra **sau khi provider đã commit** nhưng trước khi client nhận response. Retry với một key mới có thể tạo side effect trùng. Nếu contract hỗ trợ `Idempotency-Key`, test cần kiểm tra cùng key được tái sử dụng ở mọi attempt và provider trả kết quả theo quy tắc duplicate.

Một mocked response 503 không chứng minh provider có idempotency thật; cần provider verification hoặc sandbox test cho semantics đó.

## 14. Cách áp dụng với `WebClient` và Reactor

Trong ứng dụng reactive, `WebClient` có thể đóng vai trò HTTP client. Nguyên tắc không đổi: giữ client và adapter thật, WireMock làm downstream HTTP server.

```java
import reactor.core.publisher.Mono;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

final class ReactiveInventoryAdapter {
    private final WebClient webClient;

    ReactiveInventoryAdapter(WebClient webClient) {
        this.webClient = webClient;
    }

    Mono<StockLevel> lookup(
            String sku, String warehouse, String correlationId) {
        return webClient.get()
            .uri(builder -> builder
                .path("/v1/stocks/{sku}")
                .queryParam("warehouse", warehouse)
                .build(sku))
            .header("X-Correlation-ID", correlationId)
            .accept(MediaType.APPLICATION_JSON)
            .retrieve()
            .bodyToMono(PartnerStockReply.class)
            .switchIfEmpty(Mono.error(
                new PartnerContractException("Empty response")
            ))
            .map(reply -> {
                if (!sku.equals(reply.sku())
                    || !warehouse.equals(reply.warehouse())
                    || reply.available() < 0) {
                    throw new PartnerContractException(
                        "Invalid response"
                    );
                }
                return new StockLevel(
                    reply.sku(), reply.warehouse(), reply.available()
                );
            });
    }
}
```

Đoạn này cố ý chỉ minh họa **happy path và response validation**. Một adapter production còn cần map `WebClientResponseException`, `WebClientRequestException`, retry/timeout policy và observability theo contract.

Test dùng Reactor Test:

```java
partner.stubFor(get(urlPathEqualTo("/v1/stocks/SKU-42"))
    .withQueryParam("warehouse", equalTo("WH-HCM"))
    .willReturn(okJson("""
        {"sku":"SKU-42","warehouse":"WH-HCM","available":7}
        """)));

StepVerifier.create(
        reactiveAdapter.lookup(
            "SKU-42", "WH-HCM", "it-reactive-001"
        ))
    .expectNext(new StockLevel("SKU-42", "WH-HCM", 7))
    .verifyComplete();

partner.verify(1, getRequestedFor(
    urlPathEqualTo("/v1/stocks/SKU-42")
));
```

**Điểm quan trọng:** `Mono` thường lazy. Nếu test chỉ gọi `lookup(...)` mà không subscribe, HTTP request có thể chưa được gửi. `StepVerifier` tạo subscription và kiểm tra `onNext`/`onComplete`/`onError`, nhưng không thay server giả lập. Không dùng `block()` trong WebFlux event loop; `withVirtualTime` cũng không làm TCP/WireMock chạy nhanh theo thời gian giả.

## 15. Mở rộng: API thật + service thật + PostgreSQL Testcontainers + WireMock

Nếu muốn kiểm tra luồng rộng hơn:

```mermaid
sequenceDiagram
    participant J as JUnit client
    participant A as Spring Boot API
    participant S as OrderService
    participant I as Inventory HTTP adapter
    participant W as WireMock provider
    participant P as PostgreSQL Testcontainers
    J->>A: POST /api/orders
    A->>S: placeOrder(...)
    S->>I: lookup(SKU-42, WH-HCM)
    I->>W: GET /v1/stocks/SKU-42?warehouse=WH-HCM
    W-->>I: 200 JSON available=7
    I-->>S: StockLevel(7)
    S->>P: INSERT order + outbox (transaction)
    P-->>S: COMMIT
    S-->>A: order receipt
    A-->>J: HTTP 201
    J->>P: SELECT order by requestId
    P-->>J: committed row
```

Một **khung cấu hình** cho integration test lớn:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderWithStubbedInventoryIT {

    // static PostgreSQLContainer<?> postgres: DB thật.
    // static WireMockServer partner: HTTP fake server.
    // Cả hai phải được khởi động trước khi context đọc property.

    @DynamicPropertySource
    static void integrationProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        registry.add("inventory.base-url", partner::baseUrl);
        registry.add("inventory.api-key", () -> "test-key");
    }

    // @Autowired TestRestTemplate http;
    // @Autowired JdbcTemplate jdbc;
    //
    // Given: WireMock stock=7, DB fixture committed.
    // When: POST tới embedded HTTP server trên RANDOM_PORT.
    // Then: response 201, WireMock nhận đúng GET,
    //       DB có đúng một order/outbox row đã commit.
}
```

Đây là **khung cấu hình chứ không phải class Java độc lập có thể compile**; cần định nghĩa container/mock server lifecycle, imports, fixture, endpoint và assertions thực tế. Khi triển khai:

- **Thật:** API, controller, service, adapter, RestClient, PostgreSQL Testcontainers.
- **Giả:** dịch vụ tồn kho bên ngoài, qua HTTP socket của WireMock.
- **Không được kết luận:** provider production có tồn kho 7 hoặc Kafka consumer đã xử lý event nếu không có broker và assertion tương ứng.

### Transaction và cleanup

Với `@SpringBootTest(RANDOM_PORT)`, HTTP request được xử lý ở server thread/transaction khác JUnit. `@Transactional` trên test method không rollback row mà server đã commit. Phải seed committed fixture, query DB sau request, cleanup theo requestId/FK và quản lý outbox/async writers.

Khi WireMock trả 503, test nên kiểm tra **không có partial commit** hoặc trạng thái pending đúng với chính sách sản phẩm. Đừng giả định một remote HTTP call được rollback cùng database transaction.

## 16. Kiểm chứng contract provider và giới hạn của server giả lập

Một mock server chỉ biết những responses **chúng ta tự lập trình**. Nếu cả consumer và stub cùng hiểu sai field, test vẫn xanh. Vì vậy nên kết hợp ba lớp:

1. **Consumer adapter test:** WireMock + adapter thật, deterministic trên CI.
2. **Provider contract verification:** provider build xác minh API/schema/interactions đã công bố, ví dụ consumer-driven contract hoặc OpenAPI conformance theo quy trình của team.
3. **Provider sandbox/smoke:** một số request an toàn đến provider thật khi cần chứng minh DNS, TLS, credential, gateway, quota và behavior ở môi trường thực.

WireMock file tự viết **không mặc nhiên** là một Pact contract đã được provider verify. Khi provider bổ sung field tùy chọn, test không nên fail vì thứ tự JSON thay đổi. Khi provider đổi field bắt buộc hoặc kiểu, test cần fail đúng.

### Chọn mức strictness phù hợp

- **Quá lỏng:** mọi request trả 200, adapter gửi sai path vẫn pass.
- **Quá chặt:** so thứ tự header/JSON properties mà provider không cam kết.
- **Vừa đủ:** kiểm tra URL/method/header/body có ý nghĩa hợp đồng, response mapping, error policy và số attempts.

## 17. Security: test không được làm lộ secret hoặc bỏ qua TLS thực

### API key và logs

Dùng giá trị giả `test-key` trong JUnit. Trong production, lấy token từ secret manager, không hard-code trong source, không đưa vào query string. RecordedRequest/WireMock journals có thể chứa headers nhạy cảm; chỉ upload artifact đã sanitize.

### Base URL và redirects

Nếu host/URL có thể bị điều khiển bởi input không tin cậy, adapter có nguy cơ SSRF. Test cần bảo đảm base URL được cấp qua cấu hình kiểm soát và redirect policy không gửi credentials sang host lạ. HTTP localhost test **không chứng minh** TLS/certificate/proxy/ingress production hoạt động; nếu đây là ranh giới mục tiêu, cần HTTPS mock server với certificate test hoặc sandbox phù hợp.

### Payload

Không đưa dữ liệu khách hàng thật vào WireMock JSON fixtures. Giữ các trường tối thiểu theo contract, dùng correlation IDs giả và tránh log đầy đủ body nếu có PII hoặc token.

## 18. Vận hành ổn định trên CI

### Cô lập mock-server state

- Dùng dynamic port thay vì `localhost:8080` cố định.
- Reset WireMock request journal/stubs trước mỗi method, **không reset giữa các attempts của cùng retry scenario**.
- Chạy các methods chia sẻ server state nối tiếp hoặc mỗi test có server/namespace riêng.
- Đồng bộ lifecycle giữa WireMock và Spring context; tránh cache RestClient gắn với port đã dừng.
- Đặt deadline hữu hạn cho HTTP call, polling và test process.
- Không phụ thuộc DNS bên ngoài: adapter phải trỏ đúng localhost mock server qua property test.

### Kiểm soát dependency thật

Khi test chỉ cần HTTP adapter, **không khởi động PostgreSQL/Kafka vô cớ**. Khi test cần DB và broker, dùng Testcontainers và xác minh readiness/migration/fixtures thật. Một WireMock stub sẵn sàng không đồng nghĩa Kafka listener hoặc PostgreSQL migration đã sẵn sàng.

### Ngăn CI xanh giả

- JUnit Jupiter engine và Gradle/Maven test task phải discovery `HttpInventoryAdapterIT`.
- Lưu JUnit XML và kiểm tra required tests không skipped.
- Đọc số testcases thực thi, không chỉ `BUILD SUCCESSFUL`.
- Nếu một test bị `@Disabled` do lỗi môi trường, không coi đó là bằng chứng adapter đã được kiểm tra.
- Phân loại lỗi setup (WireMock không bind/context fail), transport (connection timeout) và behavior (mapping sai).

### Bộ chẩn đoán tối thiểu

```text
TEST: HttpInventoryAdapterIT.success_mapsResponseAndVerifiesHttpRequest
RUN_ID: it-<unique>
PROVIDER: inventory (WireMock localhost dynamic port)
REQUEST: GET /v1/stocks/SKU-42?warehouse=WH-HCM
HEADERS: X-Correlation-ID=..., X-Api-Key=[REDACTED]
STUB RESPONSE: 200 application/json
EXPECTED RESULT: StockLevel(SKU-42,WH-HCM,7)
ACTUAL RESULT/ERROR: <from execution>
MOCK REQUEST COUNT: <observed>
SPRING CONTEXT / CLIENT CONFIG: <version, sanitized>
```

Không bịa `ACTUAL` khi test chưa chạy, không gửi API key thật và không ghi dữ liệu nhạy cảm vào báo cáo.

## 19. Bài tập: adapter gọi dịch vụ vận chuyển qua HTTP

Giả sử `ShippingGateway` phải gửi:

```http
POST /v2/shipments HTTP/1.1
Content-Type: application/json
Idempotency-Key: order-it-001
X-Correlation-ID: trace-it-001

{
  "orderId": "order-it-001",
  "destination": "HCM",
  "weightKg": "1.25"
}
```

Hợp đồng giả định: 201 trả shipment ID/status `accepted`; 400 reject không retry; 409 theo idempotency semantics; 429/503 có thể retry có giới hạn; timeout sau POST là kết quả không chắc chắn.

### Nhiệm vụ A — Happy path

Dùng WireMock/MockWebServer port động, giữ adapter và JSON serializer thật. Stub 201 và assert:

- POST đúng path, Content-Type và headers.
- Body có `orderId`, `destination`, `weightKg` **kiểu string** nếu contract yêu cầu.
- Adapter trả `ShipmentReceipt` đúng id/status.
- Mock server ghi nhận **đúng một** request.

### Nhiệm vụ B — Header và invalid response

Cố ý bỏ `Idempotency-Key` hoặc thay `Content-Type` trong adapter; test phải fail vì request verification. Stub HTTP 200 thiếu shipment ID; adapter phải báo contract violation, không chấp nhận receipt vô nghĩa.

### Nhiệm vụ C — 503, timeout và retry

Dựng scenario lần 1 trả 503, lần 2 trả 201. Nếu production có retry, assert hai requests, cùng idempotency key, kết quả thành công và deadline không vượt giới hạn. Với timeout sau POST, không khẳng định provider chưa tạo shipment; cần reconciliation/idempotency policy.

### Nhiệm vụ D — API/DB/outbox

Giữ `OrderService`, PostgreSQL Testcontainers và adapter thật, chỉ stub shipping provider. Khi provider trả 503, assert API error/pending theo contract và DB order/outbox có trạng thái phù hợp. Nếu đã gửi Kafka event, kiểm tra outbox/compensation; DB rollback **không** thu hồi HTTP request đã được provider nhận.

### Bảng evidence

| Boundary | Expected | Cần quan sát |
|---|---|---|
| Adapter → fake server | Method/path/headers/JSON | WireMock journal hoặc RecordedRequest |
| Fake server → adapter | Status/body/delay | Stub response + exception mapping |
| Adapter → domain | Receipt/typed error | JUnit assertions |
| API → service | Status/error JSON | TestRestTemplate/MockMvc/WebTestClient |
| Service → PostgreSQL | Commit/rollback/pending | JDBC/JPA readback sau transaction |
| Outbox/Kafka | Event hoặc trạng thái pending | Row/topic/projection theo mục tiêu |
| CI | Required test đã chạy, port không xung đột | JUnit XML, sanitized logs |

**Tiêu chí hoàn thành:** ít nhất một test thực hiện HTTP request **qua socket tới fake server**, kiểm tra request và response cùng lỗi; không mock chính HTTP adapter cần test và nêu rõ giới hạn đối với provider thật.

## 20. Checklist trước khi merge

- [ ] Adapter/port và contract endpoint đã được mô tả rõ?
- [ ] Test giữ RestClient/WebClient/HTTP adapter production thật?
- [ ] Fake server lắng nghe TCP trên dynamic port, không chỉ là mock bean?
- [ ] Base URL được inject, không hard-code provider production?
- [ ] Connect/read/overall deadlines có giới hạn và được test phù hợp?
- [ ] Method/path/query/headers/body/response mapping được kiểm tra?
- [ ] Request count và unmatched calls không bị bỏ qua?
- [ ] 200 với body invalid được đánh dấu contract error?
- [ ] 404 được phân biệt với available=0?
- [ ] 400/401/403 được phân loại khác 429/503/timeout?
- [ ] Retry có max attempts, backoff và deadline theo policy?
- [ ] Với POST retry, idempotency key không thay đổi?
- [ ] Với WebClient, publisher được subscribe và StepVerifier kiểm tra signals?
- [ ] Không log API key, token, PII hoặc payload nhạy cảm?
- [ ] Redirect/TLS/proxy được test riêng nếu là mục tiêu?
- [ ] Mock server reset/lifecycle khớp Spring context cache và parallel mode?
- [ ] DB/Kafka dùng resource thật khi mục tiêu cần, không bị mock ngoài ý muốn?
- [ ] HTTP API integration test assert DB state sau commit và cleanup đúng?
- [ ] Có provider contract verification/sandbox smoke khi cần kiểm tra provider thực?
- [ ] JUnit/Gradle/Maven thật sự discovery và chạy test, không bị skip?

## 21. Câu hỏi tự kiểm tra

**1. Mock `InventoryGateway` và WireMock có cùng ý nghĩa không?** Không. Mock gateway bỏ qua adapter; WireMock chỉ thay HTTP server ngoài, giữ adapter và transport thật.

**2. Vì sao dùng port động?** Tránh xung đột với process/job khác và bảo đảm mỗi test context biết URL thực của mock server.

**3. 200 với available=0 có nghĩa như timeout không?** Không. Một bên là response hợp lệ; bên kia không có dữ liệu đáng tin.

**4. Chỉ assert `StockLevel.available == 7` có bắt được URL/header sai không?** Không chắc. Cần verify request mock server đã nhận.

**5. RestClient mặc định trả null khi provider trả 404 không?** Không theo cấu hình thường gặp; `retrieve()` coi 4xx/5xx là lỗi và adapter phải map rõ.

**6. Timeout test cần đo đúng 300 ms không?** Không. Assert loại lỗi và deadline hữu hạn thay vì thời gian thực thi tuyệt đối dễ flaky.

**7. Một retry scenario 503→200 có nghĩa adapter mẫu tự retry không?** Không. Mã ví dụ không có retry; cần decorator/policy thật mới mong hai attempts.

**8. Retry POST sau timeout luôn an toàn không?** Không. Provider có thể đã commit side effect; cần idempotency/reconciliation contract.

**9. Vì sao WebClient phải được subscribe?** Reactive publisher thường lazy; StepVerifier hoặc WebFlux runtime phải subscribe thì request mới chạy.

**10. WireMock xanh chứng minh provider production đúng không?** Không. Nó xác minh consumer với giả định contract; cần provider verification hoặc sandbox checks khi phù hợp.

**11. `@DirtiesContext(AFTER_CLASS)` giúp gì?** Tránh cache Spring context giữ base URL của mock server per-class đã dừng.

**12. Vì sao không mock OrderService trong test API → DB → adapter?** Vì đó là mã cần kiểm chứng; mock sẽ cắt chuỗi tích hợp thực.

**13. Local DB rollback có hoàn tác remote HTTP payment/shipping call không?** Không. Remote side effect đã xảy ra phải được xử lý bằng idempotency, saga/compensation hoặc hợp đồng thích hợp.

**14. Có nên dùng API key thật khi chạy WireMock local không?** Không. Dùng giá trị test và kiểm tra secret injection của production bằng quy trình riêng.

**15. Khi nào chọn MockWebServer thay WireMock?** Khi muốn queue responses và inspect từng RecordedRequest đơn giản; WireMock thuận lợi cho matching và stateful scenarios phức tạp.

**Kết luận:** Kiểm tra adapter HTTP tại ranh giới mạng nghĩa là **giữ mã adapter và HTTP client thật, thay provider ngoài bằng một server có socket thật**. JUnit phải quan sát cả request lẫn response, từ path/query/header/body đến JSON mapping, status/error, timeout và retry. Dùng Spring TestContext để cấp dynamic base URL, quản lý vòng đời WireMock/MockWebServer, và tích hợp PostgreSQL/Kafka Testcontainers khi workflow đòi hỏi. Cuối cùng, hãy phân biệt rõ bằng chứng từ server giả lập với contract provider đã được xác minh, để CI ổn định mà không đưa ra kết luận vượt phạm vi kiểm thử.
