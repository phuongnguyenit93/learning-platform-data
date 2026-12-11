# Định nghĩa hợp đồng client bằng HTTP Interface và kiểm thử proxy

## 1. Bối cảnh bài tập tổng hợp

Một ứng dụng OrderService (Java 21, Spring Boot 3.3 / Spring Framework 6.1) gọi Inventory và Pricing qua HTTP. Inventory trả tồn kho, danh sách phân trang và kết quả giữ hàng; Pricing trả báo giá. Các dịch vụ yêu cầu xác thực, tenant, header đúng và chính sách timeout/retry theo từng operation.

Thay vì rải các lời gọi `RestClient.get().uri(...).retrieve()` khắp business logic, người học sẽ định nghĩa **HTTP Interface** bằng annotation, để `HttpServiceProxyFactory` tạo **proxy Java** thực thi interface và chuyển lời gọi phương thức thành HTTP request. Nhưng bài tập chỉ hoàn thành khi có test chứng minh proxy thực sự gửi đúng method, path, query, headers, JSON body; giữ nested generic response type; và phản ứng đúng trước lỗi HTTP, sai schema và lỗi mạng.

Bài thuộc chương **Bài tập tổng hợp** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Phạm vi module: thiết kế HTTP client tin cậy từ URI, header, phương thức, response tới xác thực, timeout, retry, quản lý kết nối, quan sát và kiểm thử mạng bất thường. Bài dùng **Java 21, Spring Framework 6.1, Spring Boot 3.3, JUnit 5, Spring Test, RestClient và WebClient**. Tất cả endpoints, business codes và dữ liệu dưới đây là **hợp đồng giả lập**, không phải API thật.

**Sản phẩm thực hành cần có:** hai HTTP Interface, hai cách tạo proxy (blocking/reactive), domain gateway có validation, mock HTTP/JSON fixtures, tests cho method/path/query/header/body/generic/status/error/timeout, ma trận lỗi, checklist và tiêu chí nghiệm thu.

## 2. Ba nghĩa của proxy không được nhầm

| Proxy | Nằm ở đâu? | Chức năng | Kiểm thử thế nào? |
|---|---|---|---|
| **HTTP Interface Java proxy** | JVM | Object implements Java interface do `HttpServiceProxyFactory` tạo | Gọi interface rồi assert HTTP exchange |
| **HTTP forward proxy** | Mạng | HTTP proxy, HTTPS CONNECT tunnel, proxy authentication | Test network với proxy server thật hoặc testbed |
| **Reverse proxy / API gateway** | Phía server | Routing, TLS termination, throttling | Integration test qua gateway/route |

**Trọng tâm** là Java HTTP Interface proxy. Không tuyên bố test `MockRestServiceServer` đã kiểm TLS handshake, corporate forward proxy, HTTPS CONNECT hoặc sidecar. Phần nâng cao phân biệt chúng với proxy đối tượng Java.

### 2.1. HTTP Interface khác server controller

`@GetExchange` và `@PostExchange` diễn tả **outbound** call; `@GetMapping` / `@PostMapping` ở Spring MVC diễn tả inbound controller. Interface không tự làm service provider; method call phải qua một HTTP adapter và transport cụ thể.

### 2.2. Proxy không thay domain adapter

HTTP Interface mô tả wire contract; gateway vẫn chịu trách nhiệm validate upstream DTO, kiểm tenant, map sang domain, định nghĩa timeout/retry, xử lý lỗi typed và bảo vệ thông tin nhạy cảm. `HttpServiceProxyFactory` không tự tạo kết nối pool hay giải quyết business idempotency.

## 3. Hợp đồng HTTP giả lập và tiêu chí đúng

| Operation | HTTP request | Headers | Success |
|---|---|---|---|
| Đọc SKU | `GET /v1/inventory/{sku}` | Authorization, X-Tenant-ID | 200 InventoryItem JSON |
| Duyệt trang | `GET /v1/inventory?limit=10&cursor=A` | Tương tự | 200 ApiEnvelope<PageData<InventoryItem>> |
| Giữ hàng | `POST /v1/reservations` | Auth, tenant, Idempotency-Key | 201 ReservationReceipt |
| Báo giá | `POST /v1/prices/quote` | Auth, tenant | 200 ApiEnvelope<PriceQuote> |

Ví dụ success GET:

```http
GET /v1/inventory/SKU-101 HTTP/1.1
Accept: application/json
Authorization: Bearer test-token-alice
X-Tenant-ID: tenant-alice

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-101","available":12,"warehouse":"HCM","version":7}
```

Success page:

```json
{
  "code":"SUCCESS",
  "requestId":"synthetic-req-1",
  "data":{
    "items":[
      {"sku":"SKU-101","available":12,
       "warehouse":"HCM","version":7}
    ],
    "hasMore":false,
    "nextCursor":null
  }
}
```

Giữ hàng:

```http
POST /v1/reservations HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer test-token-alice
X-Tenant-ID: tenant-alice
Idempotency-Key: reserve-ORDER-100

{"sku":"SKU-101","quantity":2,"orderId":"ORDER-100"}
```

Lỗi điển hình:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 2
Content-Type: application/problem+json

{"type":"about:blank","title":"Too Many Requests","status":429}
```

**Bất biến hợp đồng:** SKU nonblank; tồn kho ≥ 0; warehouse nonblank; version không âm; `data.items` bắt buộc không null, nhưng `items=[]` có thể thành công; `hasMore=true` thì `nextCursor` nonblank; `code != SUCCESS` không được coi success; giữ hàng phải dùng một Idempotency-Key ổn định theo business operation; credentials và tenant luôn request-scoped.

## 4. Sơ đồ trách nhiệm và kiểm thử

```mermaid
flowchart LR
    O["OrderService"] --> G["InventoryGateway"]
    G --> H["InventoryHttpApi Java interface"]
    H --> P["HttpServiceProxyFactory"]
    P --> A["RestClientAdapter / WebClientAdapter"]
    A --> N["HTTP transport + TLS/pool/proxy"]
    N --> S["Inventory upstream hoặc mock server"]
    G --> V["DTO contract validation"]
    V --> O
```

**Các điểm cần có test:** annotation binding (method/URI/header/body), adapter status và JSON conversion, generic type, domain validation, authorization isolation, transport timeout/retry/cancellation. Một test ở tầng Java proxy chưa chứng minh DNS/TLS/proxy network.

## 5. Yêu cầu môi trường và dependencies

- **Java 21**; Spring Boot 3.3.x với dependency management quản lý Spring Framework 6.1.x.
- `spring-boot-starter-web`: RestClient/HTTP Interface và Jackson converters.
- `spring-boot-starter-webflux`: WebClient và Reactor Netty nếu làm phần reactive.
- `spring-boot-starter-validation`: optional Jakarta Bean Validation.
- `spring-boot-starter-test`: JUnit Jupiter, Spring Test, MockRestServiceServer.
- `reactor-test`: StepVerifier.
- Local HTTP mock server (có thể dùng JDK `com.sun.net.httpserver.HttpServer`).
- Unit/adapter tests chạy offline, không gọi Internet hoặc đối tác production.

Ví dụ build.gradle dành cho **dự án thực hành riêng**:

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version '3.3.5'
    id 'io.spring.dependency-management' version '1.1.6'
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

repositories {
    mavenCentral()
}

dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
}

tasks.named('test') { useJUnitPlatform() }
```

Đây là version **minh họa trong nhánh Spring Boot 3.3**, không khẳng định mới nhất. Trong dự án thực, dùng BOM phù hợp; không trộn Spring Framework major khác hoặc Apache HC4/HC5 ngẫu nhiên. Có thể dùng WebClient outbound khi cả MVC starter và WebFlux starter đều có trên classpath; điều đó không tự làm ứng dụng chạy WebFlux server.

Cấu trúc project tham khảo, **không phải tệp được tạo trong lượt viết bài này**:

```text
src/main/java/example/outbound/
  http/InventoryHttpApi.java
  http/PricingHttpApi.java
  dto/InventoryItem.java
  dto/ApiEnvelope.java
  config/OutboundHttpConfiguration.java
  gateway/InventoryGateway.java
src/test/java/example/outbound/
  InventoryProxyContractTest.java
  ReactiveProxyContractTest.java
  InventoryGatewayTest.java
  LocalHttpIntegrationTest.java
src/test/resources/contracts/
  inventory-item-200.json
  inventory-page-200.json
  inventory-page-empty.json
  inventory-missing-items.json
  inventory-business-error.json
```

## 6. Java 21 DTOs với nullability rõ ràng

```java
package example.outbound.dto;

import java.math.BigDecimal;
import java.util.List;

public record InventoryItem(
        String sku,
        Integer available,
        String warehouse,
        Long version) {}

public record PageData<T>(
        List<T> items,
        Boolean hasMore,
        String nextCursor) {}

public record ApiEnvelope<T>(
        String code,
        T data,
        String requestId) {}

public record ReservationRequest(
        String sku, int quantity, String orderId) {}

public record ReservationReceipt(
        String reservationId, String state) {}

public record PriceQuote(
        String quoteId, BigDecimal total, String currency) {}

public record PriceQuoteRequest(
        List<String> skus, String currency) {}
```

**Khi triển khai dự án Java:** Mỗi `public record` ở ví dụ trên cần đặt trong một source file `.java` riêng có tên khớp record (hoặc điều chỉnh phạm vi truy cập và cấu trúc lớp theo Java). Khối mã gộp nhiều records để nhìn rõ toàn bộ contract, **không** nhằm là một source file có thể biên dịch nguyên xi. Các test/code ở những mục sau sử dụng các kiểu này sau khi bạn đã tổ chức file đúng.

**Wrapper types** `Integer`/`Long`/`Boolean` cho upstream response giúp bắt thiếu field (null) thay vì Java primitive mặc định 0/false làm sai ý nghĩa. Bản thân Jackson deserialization vào record **không đủ đảm bảo required fields**. `BigDecimal` dùng cho tiền; business rules về tiền, currency, precision và unit thuộc hợp đồng provider.

## 7. InventoryHttpApi: định nghĩa annotations chính xác

```java
package example.outbound.http;

import example.outbound.dto.*;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface InventoryHttpApi {

    @GetExchange("/inventory/{sku}")
    InventoryItem getItem(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Tenant-ID") String tenant,
            @RequestHeader("Authorization") String auth);

    @GetExchange("/inventory")
    ApiEnvelope<PageData<InventoryItem>> findPage(
            @RequestParam("limit") int limit,
            @RequestParam(value = "cursor", required = false)
                String cursor,
            @RequestHeader("X-Tenant-ID") String tenant,
            @RequestHeader("Authorization") String auth);

    @PostExchange(
            url = "/reservations",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ReservationReceipt reserve(
            @RequestBody ReservationRequest body,
            @RequestHeader("Idempotency-Key") String key,
            @RequestHeader("X-Tenant-ID") String tenant,
            @RequestHeader("Authorization") String auth);
}
```

| Annotation | Mapping | Điều test phải xác minh |
|---|---|---|
| `@HttpExchange` | Prefix /v1, Accept | Không trùng prefix/baseUrl |
| `@GetExchange` | GET + relative URI | Không thành POST hoặc path sai |
| `@PostExchange` | POST + request Content-Type | 201 success, JSON body |
| `@PathVariable` | SKU trong path | Encoding và đúng segment |
| `@RequestParam` | limit, cursor optional | Omit/null/encoding đúng |
| `@RequestHeader` | Auth, tenant, idempotency | Per-request isolation |
| `@RequestBody` | DTO JSON | Required fields và body bytes |

**Kiểm optional cursor:** khi cursor null, hợp đồng bài tập yêu cầu **không gửi query parameter** thay vì gửi `cursor=null`. Phải dùng test chứng minh behavior thực tế của Spring version đang dùng; `required=false` không phải giấy phép mặc nhiên rằng mọi decoder/adapter đều xử lý null như mong muốn. Có thể dùng overload riêng hoặc builder URI có kiểm soát nếu cần.

**URI encoding:** dùng template variable và query resolvers; test SKU/filters có Unicode, spaces, percent, slash và query delimiters theo contract. Không nối raw `"/inventory/" + userInput`; với dấu slash bên trong SKU, cần quyết định path encoding hoặc chuyển sang query parameter theo API thực.

## 8. PricingHttpApi: nested generic return type

```java
package example.outbound.http;

import example.outbound.dto.*;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;

@HttpExchange(
        url = "/v1/prices",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface PricingHttpApi {

    @PostExchange(
            url = "/quote",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ApiEnvelope<PriceQuote> quote(
            @RequestBody PriceQuoteRequest body,
            @RequestHeader("X-Tenant-ID") String tenant,
            @RequestHeader("Authorization") String auth);
}
```

Method return type là một phần của hợp đồng wire. `ApiEnvelope<PageData<InventoryItem>>` khác `ApiEnvelope<List<InventoryItem>>`, vì tầng `PageData` có `items/hasMore/nextCursor`. Khi test generic, phải có ít nhất một item và assert `instanceof InventoryItem`; một list rỗng không phát hiện lỗi decode thành `LinkedHashMap`.

## 9. Tạo synchronous proxy qua RestClientAdapter

```java
package example.outbound.config;

import example.outbound.http.*;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class OutboundHttpConfiguration {

    @Bean
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://inventory.partner.example")
                .build();
    }

    @Bean
    RestClient pricingRestClient(RestClient.Builder builder) {
        return builder.clone()
                .baseUrl("https://pricing.partner.example")
                .build();
    }

    @Bean
    InventoryHttpApi inventoryHttpApi(
            @Qualifier("inventoryRestClient") RestClient rest) {
        return HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(rest))
                .build()
                .createClient(InventoryHttpApi.class);
    }

    @Bean
    PricingHttpApi pricingHttpApi(
            @Qualifier("pricingRestClient") RestClient rest) {
        return HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(rest))
                .build()
                .createClient(PricingHttpApi.class);
    }
}
```

Spring Framework 6.1 có `HttpServiceProxyFactory.builderFor(HttpExchangeAdapter)`, `RestClientAdapter.create(restClient)` và `createClient(Interface.class)`. Proxy instance được tái sử dụng; không tạo proxy/client cho mỗi request. Spring-injected `RestClient.Builder` mang customizers/codec/observation của Boot; clone để mỗi downstream có trusted base URL riêng.

**Bảo mật:** Base URL lấy từ configuration/allowlist; không nhận URL tùy ý từ user mà dùng chung Bearer token. `@Qualifier` tránh tiêm nhầm Pricing RestClient vào Inventory proxy. Mỗi call truyền Authorization/tenant của principal hiện tại; không đặt token Alice trong singleton default headers.

### 9.1. HttpServiceProxyFactory không phải connection pool

HTTP Interface Java proxy dispatch qua RestClient, còn DNS, TCP/TLS, HTTP forward proxy, timeouts, pool, retry và response streaming nằm ở request factory/transport. Tạo proxy đúng chưa chứng minh kết nối thực tế đúng. Sử dụng các tầng test tương ứng.

## 10. Timeline một lời gọi proxy

```mermaid
sequenceDiagram
    participant O as OrderService
    participant G as InventoryGateway
    participant P as InventoryHttpApi proxy
    participant A as RestClientAdapter
    participant S as Inventory test server
    O->>G: getStock(SKU-101, Principal Alice)
    G->>P: getItem(sku, tenant, Bearer token)
    P->>A: Bind method, URI, headers, return type
    A->>S: GET /v1/inventory/SKU-101
    S-->>A: 200 JSON
    A-->>P: InventoryItem record
    P-->>G: InventoryItem
    G->>G: Validate required fields and identity
    G-->>O: StockLevel domain
```

Proxy test kiểm method-to-HTTP mapping và JSON codec. Gateway test kiểm business invariants/tenant/exception classification. Network test kiểm actual socket/timeouts/TLS/forward proxy. Không thay thế các tầng bằng một assert `assertNotNull(proxy)`.

## 11. Domain gateway: HTTP 200 chưa chắc dữ liệu hợp lệ

Business code nhận một domain object tin cậy thay vì phụ thuộc DTO nullable và business code của upstream. HTTP Interface định nghĩa wire contract; gateway kiểm ràng buộc.

```java
package example.outbound.gateway;

import example.outbound.dto.InventoryItem;
import example.outbound.http.InventoryHttpApi;
import java.util.Objects;

public record StockLevel(
        String sku, int available,
        String warehouse, long version) {}

public record CallerIdentity(
        String tenant, String token) {}

public final class UpstreamContractException
        extends RuntimeException {
    public UpstreamContractException(String code) {
        super(code);
    }
}

public final class InventoryGateway {
    private final InventoryHttpApi http;

    public InventoryGateway(InventoryHttpApi http) {
        this.http = http;
    }

    public StockLevel getStock(
            String sku, CallerIdentity identity) {

        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU_REQUIRED");
        }
        if (identity == null
                || identity.tenant() == null
                || identity.tenant().isBlank()
                || identity.token() == null
                || identity.token().isBlank()) {
            throw new IllegalArgumentException("IDENTITY_REQUIRED");
        }

        InventoryItem item = http.getItem(
                sku, identity.tenant(),
                "Bearer " + identity.token());

        if (item == null
                || !Objects.equals(item.sku(), sku)
                || item.available() == null
                || item.available() < 0
                || item.version() == null
                || item.version() < 0
                || item.warehouse() == null
                || item.warehouse().isBlank()) {
            throw new UpstreamContractException(
                    "INVALID_INVENTORY_ITEM");
        }

        return new StockLevel(
                item.sku(), item.available(),
                item.warehouse(), item.version());
    }
}
```

`CallerIdentity` là request-scoped context đã được xác thực. Không nhận token untrusted của người dùng rồi gửi đến host bất kỳ; không log Bearer, Cookie hoặc payload chứa PII.

### 11.1. Validate nested generic page

```java
static PageData<InventoryItem> requirePage(
        ApiEnvelope<PageData<InventoryItem>> envelope) {

    if (envelope == null) {
        throw new UpstreamContractException("EMPTY_ENVELOPE");
    }
    if (!"SUCCESS".equals(envelope.code())) {
        throw new UpstreamBusinessException(envelope.code());
    }

    PageData<InventoryItem> page = envelope.data();
    if (page == null || page.items() == null) {
        throw new UpstreamContractException("MISSING_ITEMS");
    }
    if (page.hasMore() == null) {
        throw new UpstreamContractException("MISSING_HAS_MORE");
    }
    if (page.hasMore()
            && (page.nextCursor() == null
                || page.nextCursor().isBlank())) {
        throw new UpstreamContractException("MISSING_CURSOR");
    }

    for (InventoryItem item : page.items()) {
        if (item == null
                || item.sku() == null
                || item.sku().isBlank()
                || item.available() == null
                || item.available() < 0) {
            throw new UpstreamContractException("INVALID_ITEM");
        }
    }
    return page;
}
```

`UpstreamBusinessException` là exception ứng dụng cần định nghĩa riêng. `items=[]` là kết quả hợp lệ khác `items=null` hoặc field vắng. Các quy tắc này thuộc contract giả lập; nếu provider có semantics khác thì cập nhật schema/test với lý do rõ ràng.

### 11.2. Tách lỗi ở biên

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| HTTP status | 401, 403, 429, 503 | Typed HTTP failure, retry theo operation |
| Transport | DNS, TLS, connect/read timeout, reset | Không tạo HTTP status giả |
| Decode/schema | JSON sai, `items` thiếu, amount sai | Contract failure, thường không retry |
| Business | HTTP 200 + `code=SESSION_EXPIRED` | Typed business/auth failure |

Không catch mọi exception rồi trả available=0. Điều đó biến lỗi tích hợp thành quyết định nghiệp vụ sai.

## 12. Kiểm thử Java proxy thực bằng MockRestServiceServer

Một **proxy contract test** phải tạo object qua `HttpServiceProxyFactory`, gọi method của object đó và để `MockRestServiceServer` quan sát request. Chỉ `Mockito.mock(InventoryHttpApi.class)` không kiểm được annotation binding.

### 12.1. Test GET method, URI, header và typed body

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class InventoryProxyContractTest {

    @Test
    void bindsMethodUriAndIdentityHeaders() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://inventory.partner.example");

        MockRestServiceServer mockHttp =
                MockRestServiceServer.bindTo(builder).build();

        mockHttp.expect(requestTo(
                "https://inventory.partner.example/v1/inventory/SKU-101"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andExpect(header("X-Tenant-ID", "tenant-alice"))
                .andExpect(header(
                    "Authorization", "Bearer synthetic-alice"))
                .andRespond(withSuccess(
                    """
                    {"sku":"SKU-101","available":12,
                     "warehouse":"HCM","version":7}
                    """,
                    MediaType.APPLICATION_JSON));

        InventoryHttpApi proxy =
                HttpServiceProxyFactory.builderFor(
                    RestClientAdapter.create(builder.build()))
                .build()
                .createClient(InventoryHttpApi.class);

        InventoryItem item = proxy.getItem(
                "SKU-101", "tenant-alice",
                "Bearer synthetic-alice");

        assertNotNull(item);
        assertEquals("SKU-101", item.sku());
        assertEquals(12, item.available());
        assertEquals("HCM", item.warehouse());
        assertEquals(7L, item.version());
        mockHttp.verify();
    }
}
```

`MockRestServiceServer.bindTo(RestClient.Builder)` thay request factory trong JVM; nó không mở socket TCP thật và không chứng minh TLS. Gắn mock trước khi `builder.build()`; mỗi test tạo builder/server/proxy riêng, không share expectations.

### 12.2. Vì sao Mockito-only test không đủ?

```java
// Chỉ kiểm gateway business logic, không kiểm @GetExchange.
InventoryHttpApi stub = mock(InventoryHttpApi.class);
when(stub.getItem(...))
        .thenReturn(new InventoryItem(...));
```

Test này không gửi HTTP request, không parse JSON, không kiểm URL. Cần cả **gateway unit test** và **proxy contract test**.

## 13. Test query parameters, null cursor và nested generic

Với một test có `mockHttp` và `proxy` được tạo như mục 12:

```java
mockHttp.expect(request -> {
    assertEquals(HttpMethod.GET, request.getMethod());
    assertEquals("/v1/inventory", request.getURI().getPath());

    var params = org.springframework.web.util.UriComponentsBuilder
            .fromUri(request.getURI())
            .build()
            .getQueryParams();

    assertEquals("10", params.getFirst("limit"));
    assertEquals("cur-A", params.getFirst("cursor"));
    assertEquals("tenant-alice",
            request.getHeaders().getFirst("X-Tenant-ID"));
}).andRespond(withSuccess(
        """
        {
          "code":"SUCCESS",
          "data":{
            "items":[
              {"sku":"SKU-101","available":12,
               "warehouse":"HCM","version":7}
            ],
            "hasMore":false,
            "nextCursor":null
          }
        }
        """,
        MediaType.APPLICATION_JSON));

ApiEnvelope<PageData<InventoryItem>> result =
        proxy.findPage(
                10, "cur-A", "tenant-alice",
                "Bearer synthetic-alice");

assertEquals("SUCCESS", result.code());
assertEquals(1, result.data().items().size());
assertInstanceOf(
        InventoryItem.class,
        result.data().items().get(0));
mockHttp.verify();
```

Test dùng ít nhất **một phần tử thật** để chứng minh `ApiEnvelope<PageData<InventoryItem>>` được decode đúng, không chỉ là `LinkedHashMap`.

### 13.1. Null cursor

Trong test riêng, gọi `proxy.findPage(10, null, ...)` và assert query chỉ chứa `limit=10`, **không có** `cursor` và không chứa literal `cursor=null`. Dùng `UriComponentsBuilder.fromUri(request.getURI()).build().getQueryParams()` để inspect. Nếu request binder của Spring version hiện dùng có semantics khác, điều chỉnh interface/URI construction theo contract chứ không nới test tùy tiện.

### 13.2. Encoding an toàn

Test SKU/filter chứa Unicode, dấu cách, percent, slash và query delimiters theo spec provider. So `request.getURI().getRawPath()` để thấy percent-encoding; không tự nối raw user SKU vào URL và không giả định slash trong một path variable luôn được xử lý giống nhau qua mọi proxy/server.

## 14. Test POST JSON, Content-Type và Idempotency-Key

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

mockHttp.expect(requestTo(
        "https://inventory.partner.example/v1/reservations"))
        .andExpect(method(HttpMethod.POST))
        .andExpect(header("Idempotency-Key", "reserve-ORDER-100"))
        .andExpect(header("X-Tenant-ID", "tenant-alice"))
        .andExpect(header(
                "Authorization", "Bearer synthetic-alice"))
        .andExpect(content().contentType(MediaType.APPLICATION_JSON))
        .andExpect(content().json(
                """
                {"sku":"SKU-101",
                 "quantity":2,
                 "orderId":"ORDER-100"}
                """))
        .andRespond(withStatus(HttpStatus.CREATED)
                .contentType(MediaType.APPLICATION_JSON)
                .body(
                    """
                    {"reservationId":"R-100","state":"HELD"}
                    """));

ReservationReceipt receipt = proxy.reserve(
        new ReservationRequest("SKU-101", 2, "ORDER-100"),
        "reserve-ORDER-100",
        "tenant-alice",
        "Bearer synthetic-alice");

assertEquals("R-100", receipt.reservationId());
assertEquals("HELD", receipt.state());
mockHttp.verify();
```

Cần imports `HttpMethod`, `MediaType`, `HttpStatus` và các DTO. **Nếu nghiệp vụ bắt buộc response chính xác 201**, method chỉ trả `ReservationReceipt` không cho caller xem status; đổi method thành `ResponseEntity<ReservationReceipt>` để kiểm status, hoặc thiết kế response/status handler ở adapter. Test mock 201 không tự làm runtime proxy reject 200 nếu DTO hợp lệ.

### 14.1. Retry POST không được đổi business key

Một intent giữ hàng phải giữ một Idempotency-Key qua các attempts khi provider hỗ trợ idempotency. Timeout sau gửi body có thể có remote outcome unknown; không tự tạo key mới rồi gửi lại mù.

## 15. HTTP status, business code và JSON contract errors

### 15.1. HTTP 429 + Retry-After

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClientResponseException;

mockHttp.expect(requestTo(
        "https://inventory.partner.example/v1/inventory/SKU-101"))
        .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", "2")
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(
                    """
                    {"title":"Too Many Requests","status":429}
                    """));

RestClientResponseException ex = assertThrows(
        RestClientResponseException.class,
        () -> proxy.getItem(
            "SKU-101", "tenant-alice",
            "Bearer synthetic-alice"));

assertEquals(429, ex.getStatusCode().value());
mockHttp.verify();
```

Default RestClient handling thường báo lỗi khi gặp 4xx/5xx; nếu app có custom status handler, assert đúng policy đã chọn. Không log toàn bộ body lỗi hoặc Authorization.

### 15.2. HTTP 200 nhưng business failure

```json
{"code":"SESSION_EXPIRED","requestId":"synthetic-3","data":null}
```

Gateway phải báo `UpstreamBusinessException` hoặc typed auth result; HTTP Interface proxy không tự biết `code=SESSION_EXPIRED` là lỗi nếu status là 200.

### 15.3. HTTP 200 nhưng schema đổi

```json
{"code":"SUCCESS","data":{"records":[],"hasMore":false}}
```

Nếu property `items` được đổi tên thành `records`, DTO có thể nhận `items=null` khi mapper tolerant unknown-field. Validator bắt `MISSING_ITEMS`; không tự thay null bằng list rỗng.

### 15.4. Bảng phân loại

| Response | Expected |
|---|---|
| 200 + valid DTO | Success |
| 200 + business FAILED | Business/auth failure |
| 200 + missing items | Contract violation |
| 200 + malformed JSON | Decode error |
| 204 No Content | Endpoint-specific |
| 401/403 | Auth/authz |
| 404 | Not found theo operation, không auto EOF |
| 409 | Conflict |
| 429 | Rate limit, bounded retries |
| 503 | Upstream HTTP error |
| DNS/TLS/socket reset | Transport failure, không có HTTP status giả |

Đừng chỉ `assertThrows(Exception.class)` — kiểm error category, status và số HTTP requests.

## 16. Unit test gateway bằng Mockito

```java
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;

@Test
void rejectsNegativeAvailable() {
    InventoryHttpApi stub = mock(InventoryHttpApi.class);

    when(stub.getItem(
            "SKU-101",
            "tenant-alice",
            "Bearer synthetic-alice"))
        .thenReturn(new InventoryItem(
            "SKU-101", -1, "HCM", 7L));

    InventoryGateway gateway = new InventoryGateway(stub);

    assertThrows(
        UpstreamContractException.class,
        () -> gateway.getStock(
            "SKU-101",
            new CallerIdentity(
                "tenant-alice", "synthetic-alice")));

    verify(stub).getItem(
            "SKU-101",
            "tenant-alice",
            "Bearer synthetic-alice");
}
```

Mockito unit test xác minh business validator mà không cần HTTP. Nó **bổ sung**, không thay proxy-contract test dùng MockRestServiceServer.

## 17. Authorization/tenant isolation trên một proxy singleton

Hai calls liên tiếp trên cùng proxy:

1. Alice: `Authorization=Bearer synthetic-alice`, `X-Tenant-ID=tenant-alice`.
2. Bob: `Authorization=Bearer synthetic-bob`, `X-Tenant-ID=tenant-bob`.
3. Assert hai HTTP requests có headers tương ứng; request Bob không giữ token Alice.
4. Nâng cao: gửi đồng thời bằng `CountDownLatch`/barrier, xác nhận request-local headers không cross-talk.
5. Không đặt Authorization user trong `RestClient.Builder.defaultHeader` của singleton đa tenant.
6. Nếu mTLS credentials/SSLContext khác nhau theo tenant, còn phải phân tách TLS identity/pool theo security policy.

Trường hợp proxy object tái sử dụng **không** có nghĩa credentials cũng được tái sử dụng. Test phải kiểm điều này chứ không chỉ thấy một bean singleton.

## 18. Generic contracts và schema evolution

| JSON change | Kỳ vọng |
|---|---|
| `items` thêm phần tử InventoryItem | Typed List, runtime element class đúng |
| `items=[]` | Success empty nếu hợp đồng cho phép |
| `items=null` | Contract failure |
| Không có `items` | Contract failure |
| `hasMore` vắng/null | Không được giả làm false/EOF |
| `hasMore=true`, cursor null | Contract failure |
| Thêm optional `watermark` | Tolerant/strict theo policy có test |
| Đổi `items` thành `records` | Breaking; fail hoặc explicit versioned mapping |
| `available` number thành string | Explicit coercion policy, không mặc định |
| Error body HTML khi 503 | HTTP error, không decode success JSON |

Test fixtures nên độc lập với serializer của chính ứng dụng, dựa trên OpenAPI/provider samples đã được xác thực. Roundtrip dùng cùng `ObjectMapper` hữu ích cho unit test codec nhưng **không chứng minh wire contract** của upstream.

## 19. Reactive HTTP Interface bằng WebClientAdapter

Để so blocking và reactive trên **cùng một wire contract**, thêm một giao diện khác có phương thức trả `Mono<T>`. Đừng ép `RestClientAdapter` trả `Mono<T>` như thể RestClient blocking là reactive HTTP transport.

```java
package example.outbound.http;

import example.outbound.dto.*;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange(
        url = "/v1",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface ReactiveInventoryHttpApi {

    @GetExchange("/inventory/{sku}")
    Mono<InventoryItem> getItem(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Tenant-ID") String tenant,
            @RequestHeader("Authorization") String auth);
}
```

Tạo proxy:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient client = WebClient.builder()
        .baseUrl("https://inventory.partner.example")
        .build();

ReactiveInventoryHttpApi proxy =
        HttpServiceProxyFactory.builderFor(
                WebClientAdapter.create(client))
        .build()
        .createClient(ReactiveInventoryHttpApi.class);
```

Spring WebClient có thể được cấu hình thông qua Spring Boot-injected `WebClient.Builder` để giữ codecs, observations và `ClientHttpConnector`. Constructor của proxy không mở kết nối. Mạng được thực thi khi publisher được **subscribe**.

### 19.1. Mono construction không phải HTTP request

```java
Mono<InventoryItem> mono = proxy.getItem(
        "SKU-101", "tenant-alice",
        "Bearer synthetic-alice");

// Chỉ tạo publisher, chưa chứng minh request đã gửi.
// Test phải subscribe bằng StepVerifier hoặc production subscriber.
```

Trong ứng dụng reactive, không gọi `block()` trên Reactor event loop. `Mono<InventoryItem>` phù hợp response một object; nếu root JSON là envelope thì method phải trả envelope (hoặc adapter sẽ map), không dùng `Flux<InventoryItem>` rồi hy vọng tự vào `data.items`.

### 19.2. Reactive error categories

- HTTP 4xx/5xx thường đi qua `WebClientResponseException` theo default retrieve behavior.
- Lỗi kết nối trước response thường đi qua `WebClientRequestException` hoặc cause chain tùy connector.
- Body decode failure là lỗi codec/JSON; không chuyển thành `Mono.empty()`.
- Một HTTP 204/no body có thể dẫn tới `Mono.empty()` ở decode boundary; nếu operation yêu cầu JSON body thì gateway phải `switchIfEmpty(Mono.error(...))`.
- Timeout/cancel phải chấm dứt subscription và release resources theo connector lifecycle.

## 20. Reactive proxy test qua JDK HttpServer trên loopback

Đây là **HTTP network integration test**, không chỉ mock Java method. Một server cục bộ nhận request TCP thực và trả JSON; `StepVerifier` chứng minh publisher được subscribe và decode thành `InventoryItem`.

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.test.StepVerifier;

class ReactiveProxyContractTest {

    @Test
    void proxyCallsRealLoopbackServer() throws Exception {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        AtomicInteger received = new AtomicInteger();

        server.createContext("/v1/inventory/SKU-101", exchange -> {
            received.incrementAndGet();
            assertEquals("GET", exchange.getRequestMethod());
            assertEquals("tenant-alice",
                    exchange.getRequestHeaders()
                            .getFirst("X-Tenant-ID"));

            byte[] bytes = """
                    {"sku":"SKU-101","available":12,
                     "warehouse":"HCM","version":7}
                    """.getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        });

        server.start();
        try {
            String baseUrl = "http://127.0.0.1:"
                    + server.getAddress().getPort();

            WebClient webClient = WebClient.builder()
                    .baseUrl(baseUrl)
                    .build();

            ReactiveInventoryHttpApi proxy =
                    HttpServiceProxyFactory.builderFor(
                        WebClientAdapter.create(webClient))
                    .build()
                    .createClient(ReactiveInventoryHttpApi.class);

            StepVerifier.create(proxy.getItem(
                    "SKU-101",
                    "tenant-alice",
                    "Bearer synthetic-alice"))
                    .assertNext(item -> {
                        assertEquals("SKU-101", item.sku());
                        assertEquals(12, item.available());
                        assertInstanceOf(
                                InventoryItem.class, item);
                    })
                    .verifyComplete();

            assertEquals(1, received.get());
        } finally {
            server.stop(0);
        }
    }
}
```

**Giới hạn:** JDK `HttpServer` minh họa HTTP/1.1 loopback, không tự cung cấp HTTPS/TLS, forward proxy CONNECT hoặc HTTP/2. Với JPMS có thể cần module `jdk.httpserver`. JUnit assertions trong handler chạy trên server thread; nếu muốn failure diagnostics rõ hơn, ghi nhận trạng thái vào `AtomicReference` rồi assert trên test thread. Không gán kết quả của loopback HTTP test thành chứng minh TLS client production đã đúng.

### 20.1. Cần kiểm request count

Nếu test gọi `proxy.getItem(...)` nhưng không subscribe, `received.get()` có thể vẫn là 0. `StepVerifier` hoàn tất mới chứng minh request được thực hiện theo Reactive Streams. Với nhiều subscriptions trên cùng cold publisher, không mặc nhiên giả định kết quả được cache/chia sẻ; test số requests tương ứng với expected publisher semantics.

## 21. Cancellation, slow body và timeout ở reactive proxy

Một HTTP GET có thể nhận headers sớm nhưng body bị gửi từng chunk rất chậm. Test phải đặt **deadline bao toàn body** theo mục tiêu nghiệp vụ, chứ không chỉ timeout kết nối.

Một adapter ví dụ:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public final class ReactiveInventoryGateway {
    private final ReactiveInventoryHttpApi proxy;

    public ReactiveInventoryGateway(
            ReactiveInventoryHttpApi proxy) {
        this.proxy = proxy;
    }

    public Mono<StockLevel> getStock(
            String sku, CallerIdentity identity) {

        return proxy.getItem(
                sku,
                identity.tenant(),
                "Bearer " + identity.token())
            .switchIfEmpty(Mono.error(
                    new UpstreamContractException(
                            "MISSING_RESPONSE_BODY")))
            .map(item -> {
                if (item == null
                        || item.available() == null
                        || item.available() < 0
                        || !sku.equals(item.sku())
                        || item.warehouse() == null
                        || item.version() == null) {
                    throw new UpstreamContractException(
                            "INVALID_INVENTORY_ITEM");
                }
                return new StockLevel(
                    item.sku(), item.available(),
                    item.warehouse(), item.version());
            })
            .timeout(Duration.ofSeconds(2));
    }
}
```

`timeout` ở đây đo publisher từ subscription tới terminal event, không phải riêng TCP connect/TLS handshake. Cần đối chiếu với connector connect/response timeout và overall business deadline (nếu retry/backoff thêm).

### 21.1. Kế hoạch cancellation test

1. Mock server gửi 200 headers, một phần body, sau đó giữ body chưa kết thúc.
2. Subscribe qua `StepVerifier` hoặc `BaseSubscriber`; cancel sau khi đã quan sát request in-flight, không cancel ngay trước khi nó gửi.
3. Kiểm connector ngừng/chấm dứt request, body buffers được release, active/pending pool trở về baseline trong một khoảng cleanup hợp lý.
4. Gửi GET mới để chứng minh client còn hoạt động.
5. Kiểm trace/metric ghi `cancel/timeout`, không ghi status 200 là logical success khi body chưa decode xong.

Không dùng `Thread.sleep()` tùy tiện để điều khiển các race quan trọng; ưu tiên `CountDownLatch`/controlled server barrier, deterministic timeouts và diagnostics.

### 21.2. Tránh hot side subscriptions vô chủ

Không gọi `proxy.getItem(...).subscribe()` tùy tiện rồi bỏ `Disposable`/cancel/error handler, nhất là trong service xử lý request user. Trả `Mono`/`Flux` cho caller hoặc tạo một boundary sở hữu lifecycle rõ. Khi dùng `exchangeToMono`, đọc body hoặc `releaseBody` đúng policy; nếu tự thao tác `DataBuffer`, release success/error/cancel/discard theo contract.

## 22. Loopback HTTP test cho RestClient proxy

Để bổ sung cho `MockRestServiceServer`, dùng `HttpServer` local như mục 20 rồi thay bằng `RestClient` có base URL `http://127.0.0.1:<ephemeral-port>`.

Test cần chứng minh:

- RestClient proxy tạo request qua TCP thật, được local server đếm.
- Proxy GET trả typed `InventoryItem` hoặc nested envelope đúng.
- HTTP 503/429 từ server được phân loại như HTTP error.
- Server close/reset khi body chưa hoàn tất tạo transport/decode failure, không empty success.
- Request timeout được kiểm qua cấu hình request factory/transport; không giả định HTTP Interface annotation tự đặt timeout.
- Body được tiêu thụ/đóng; sau lỗi, request tiếp vẫn hoạt động.
- Không kết nối Internet; mọi URLs đến loopback test server.

### 22.1. Một helper server response

```java
server.createContext("/v1/inventory/SKU-101", exchange -> {
    byte[] bytes = """
            {"sku":"SKU-101",
             "available":12,
             "warehouse":"HCM",
             "version":7}
            """.getBytes(StandardCharsets.UTF_8);

    exchange.getResponseHeaders().set(
            "Content-Type", "application/json");
    exchange.sendResponseHeaders(200, bytes.length);

    try (var output = exchange.getResponseBody()) {
        output.write(bytes);
    }
});
```

Chỉ dùng test HTTP server như thế này khi có timeout và `finally { server.stop(0); }` để tránh giữ sockets/JVM test runner. Nếu code test server viết sai và không close body, đó là **lỗi trong test harness**, không phải bằng chứng Spring proxy leak.

## 23. HTTP forward proxy là bài kiểm thử vận chuyển riêng

Java HTTP Interface proxy **khác** một corporate HTTP proxy ở tầng network. Nếu requirement là “ứng dụng đi ra Internet qua proxy”, cấu hình phải nằm ở HTTP client transport, không nằm trong `@HttpExchange`.

### 23.1. JDK HttpClient dùng ProxySelector

```java
import java.net.InetSocketAddress;
import java.net.ProxySelector;
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient jdkClient = HttpClient.newBuilder()
        .proxy(ProxySelector.of(
                new InetSocketAddress("127.0.0.1", 8088)))
        .connectTimeout(Duration.ofMillis(700))
        .build();
```

Để dùng transport này trong Spring `RestClient`, cấu hình `JdkClientHttpRequestFactory(jdkClient)` với RestClient builder, sau đó tạo HTTP Interface proxy **như cũ** qua `RestClientAdapter`:

```java
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient rest = RestClient.builder()
        .baseUrl("https://inventory.partner.example")
        .requestFactory(
                new JdkClientHttpRequestFactory(jdkClient))
        .build();
```

**Quan trọng:** Trên HTTP target, proxy nhận request theo HTTP proxy semantics; trên HTTPS target, thường có CONNECT tunnel trước TLS. Ví dụ ở đây chỉ chỉ ra nơi cấu hình, **không chạy được** nếu không có HTTP proxy thật ở `127.0.0.1:8088`.

### 23.2. Ma trận test HTTP proxy transport

| Test | Expected |
|---|---|
| Direct/no proxy | Origin được gọi trực tiếp theo policy |
| HTTP proxy route | Proxy server thấy request, origin qua proxy |
| HTTPS CONNECT | Proxy thấy CONNECT; TLS origin được verify |
| Proxy 407 | Phân loại lỗi proxy auth; không nhầm origin HTTP 401 |
| Proxy 502/504 | Proxy/gateway error khác upstream app error |
| Proxy unreachable | Connect/transport failure, không fake HTTP status |
| Bypass/NO_PROXY policy | Host nội bộ đi route được phép |
| Proxy credentials | Không gửi credentials tới origin ngoài yêu cầu |
| TLS inspection | Trust CA/hostname policy được phê duyệt; không trust-all |
| Proxy timeout | Trong overall operation deadline; no retry storm |

`MockRestServiceServer` không mở socket, nên **không thể** xác minh các tình huống CONNECT/DNS/TLS/proxy credentials. Cần proxy testbed riêng có logs và một HTTPS origin với chứng chỉ test được tin cậy. Một mock proxy trả HTTP 200 cho CONNECT nhưng không implement tunnel **không** đủ để test HTTPS thành công.

### 23.3. Spring WebClient forward proxy

Với Reactor Netty, proxy settings thuộc `reactor.netty.http.client.HttpClient` và `ProxyProvider`; WebClient nhận transport qua `ReactorClientHttpConnector`. Đừng truyền JDK `ProxySelector` cho WebClient Reactor Netty rồi giả định nó được sử dụng. Kiểm connector đang active, proxy env configuration, TLS hostname verification và request count thực.

## 24. HTTP Interface và connection pool lifecycle

`HttpServiceProxyFactory` không tạo pool riêng theo method. Với blocking RestClient, `ClientHttpRequestFactory` sở hữu cách thiết lập và reuse connections; với WebClient, `ClientHttpConnector`/Reactor Netty `ConnectionProvider` quản lý sockets.

### 24.1. Kiểm những lỗi lifecycle thường gặp

- Tạo `RestClient`/`WebClient` mới cho mỗi request → connection churn.
- Tạo `HttpServiceProxyFactory` trong method xử lý business → khởi tạo lặp và cấu hình khó kiểm.
- Không consume/close streaming response body → leased connection/pool pending tăng.
- HTTP error handler chỉ đọc status rồi bỏ body → có thể giữ socket.
- Retry ngay sau response mà chưa release body attempt trước.
- Cancel publisher giữa body nhưng không dọn DataBuffer/resource.
- Chia sẻ CookieStore/session giữa tenant không được phép.
- Global mutable Authorization header trên singleton.
- Không đóng Apache HC5 client/Netty provider khi application shutdown.

### 24.2. Blocking và reactive không được trộn không chủ đích

Nếu interface trả `Mono<T>`, caller phải subscribe trong reactive chain; không `.block()` trên event loop. Nếu interface trả `T` và dùng `RestClientAdapter`, đó là blocking call; nếu đang chạy trong reactive event loop phải đổi boundary/transport phù hợp. Tách test blocking và reactive để nhận diện thread starvation, timeout và cancellation.

## 25. Retry, idempotency và circuit breaker quanh HTTP proxy

HTTP Interface chỉ dispatch HTTP; chiến lược resiliency đặt trong gateway hoặc decorator quanh proxy, không “tự có” vì đã khai báo interface.

### 25.1. Safe retry matrix

| Operation/lỗi | Retry? | Lưu ý |
|---|---|---|
| Inventory GET 503 | Có thể | Bounded attempts, exponential backoff+jitter |
| Inventory GET 429 | Có thể | Retry-After, overall deadline, quota |
| Inventory GET TLS PKIX | Không | Sửa trust/cert, không tắt verification |
| Inventory GET JSON missing fields | Thường không | Contract drift, retry storm không giải quyết |
| Pricing quote POST 503 | Theo provider semantics | Không mặc định POST là idempotent |
| Reservation POST timeout | Không retry mù | Có thể đã giữ hàng; reconcile + same key |
| User cancellation | Không | Stop outstanding work, cleanup |
| Breaker OPEN | Không có HTTP attempt | Typed rejection; đo logical failure |

### 25.2. Test 503 rồi 200

Một local/mock server trả 503 cho lần đầu và JSON valid 200 lần thứ hai. Nếu gateway GET retry được và `maxAttempts=2`, assert:

1. Server nhận đúng **2** requests.
2. Cùng SKU, tenant, Authorization và query.
3. Kết quả cuối là typed DTO hợp lệ, không empty fallback.
4. Không phát attempt thứ ba.
5. Retry backoff và total deadline được kiểm trong một harness phù hợp.
6. Attempt lỗi được cleanup trước attempt tiếp.

### 25.3. Test schema mismatch không tạo retry storm

Server luôn trả HTTP 200 + JSON có `records` thay vì `items`. Expected: **contract failure** và thông thường đúng **1 HTTP attempt**. Không để `retryWhen` bắt mọi exception và thử vô hạn.

## 26. Observability: đo proxy HTTP attempt và logical operation

Một HTTP Interface proxy chỉ là một lớp Java invocation; metrics của transport có thể xuất hiện với `http.client.requests` khi Spring Boot auto-configured builders và Micrometer ObservationRegistry được dùng. Nhưng metric đó thường đo **HTTP attempt**, không mặc nhiên bao gồm domain validation, retries và fallback.

### 26.1. Bộ metrics tối thiểu

| Metric | Gắn theo | Nội dung |
|---|---|---|
| HTTP request count/rate | downstream, operation, status/outcome | Attempts |
| HTTP error rate | downstream, status family/error kind | 4xx/5xx |
| Transport/decode failures | downstream, error kind | No response/invalid body |
| HTTP client p50/p95/p99 | downstream, operation | Attempt duration |
| Logical operation p50/p95/p99 | downstream, operation | Gồm retry/backoff/validation |
| Retry attempts | downstream, operation | Amplification |
| Pool active/idle/pending | connector/downstream | Resource pressure |
| Circuit breaker rejects | downstream | Failures without HTTP |
| Body bytes decoded | operation | Payload footprint |

Không dùng raw URL, SKU, tenant ID, Bearer token hoặc request ID làm metrics labels; cardinality/PII rủi ro. Khi log/tracing dùng request correlation ID, cần redaction và scope retention hợp lý.

### 26.2. Testing observability

- Mock 1 success GET → HTTP attempt count 1, logical success 1.
- Retry 503→200 → HTTP attempts 2, logical operation 1.
- Circuit breaker OPEN → HTTP attempts 0, logical failure/reject 1.
- HTTP 200 + schema invalid → HTTP status success nhưng logical failure.
- Cancel mid-body → logical cancelled/timeout, không success chỉ vì nhận headers.
- TLS handshake fail → transport error; không tạo HTTP 503 giả.

Các assertions metric chỉ có ý nghĩa khi ứng dụng thực sự bật instruments/ObservationRegistry và định nghĩa timer boundaries; không mặc định Java proxy tự có tất cả các timers kể trên.

## 27. Ma trận kiểm thử chấp nhận cho HTTP Interface proxy

Mỗi dòng là một **scenario có oracle**, không chỉ “test pass”. Tối thiểu các dòng đánh dấu bắt buộc trong mục 29; các trường hợp nâng cao tùy thời lượng lab.

| ID | Điều kiện / fixture | Expected |
|---|---|---|
| P01 | Factory tạo InventoryHttpApi từ RestClientAdapter | Object được tạo và gọi được |
| P02 | Factory tạo PricingHttpApi | Đúng interface/base URL |
| P03 | GET SKU-101 | HTTP GET đúng path |
| P04 | GET Accept JSON | Accept header đúng |
| P05 | GET tenant Alice | X-Tenant-ID đúng |
| P06 | GET Authorization Alice | Bearer synthetic đúng request |
| P07 | GET Bob sau Alice | Không dùng nhầm credential của Alice |
| P08 | Concurrent Alice/Bob | Không cross-talk tenant/token |
| P09 | GET with cursor | limit/cursor đúng query |
| P10 | GET cursor null | Omit cursor theo contract |
| P11 | Query Unicode/special chars | Encode đúng, không double encoding |
| P12 | Path SKU có slash | Theo encoding policy/contract |
| P13 | GET response InventoryItem | Runtime DTO fields đúng |
| P14 | GET wrong SKU in response | Gateway ContractViolation |
| P15 | GET available null | ContractViolation, không thành 0 |
| P16 | GET available negative | ContractViolation |
| P17 | GET warehouse blank | ContractViolation |
| P18 | GET version missing | ContractViolation |
| P19 | FindPage typed envelope | PageData<InventoryItem> thật |
| P20 | FindPage one item | Element instanceof InventoryItem |
| P21 | FindPage items=[] | Empty-success hợp lệ |
| P22 | FindPage items=null | ContractViolation |
| P23 | FindPage items missing | ContractViolation |
| P24 | FindPage data=null | ContractViolation |
| P25 | FindPage hasMore null | ContractViolation |
| P26 | FindPage hasMore=true, cursor absent | ContractViolation |
| P27 | Page empty nhưng hasMore=true | Paginator không dừng nếu provider cho phép |
| P28 | Page cursor trùng lặp | Guard chống cursor cycle |
| P29 | POST reserve đúng JSON | Body fields và Content-Type đúng |
| P30 | POST Idempotency-Key | Key ổn định theo business intent |
| P31 | POST response 201 | Receipt đúng; status policy rõ |
| P32 | POST 409 conflict | Typed conflict, không fake success |
| P33 | Pricing quote nested envelope | Generic PriceQuote và BigDecimal đúng |
| P34 | HTTP 200 + business FAILED | Business error |
| P35 | HTTP 200 + invalid JSON | Decode error |
| P36 | HTTP 200 + wrong root array | Mapping error |
| P37 | HTTP 200 + records thay items | Breaking schema bị phát hiện |
| P38 | HTTP 200 + optional field mới | Tolerant/strict theo policy |
| P39 | HTTP 204/no body | Contract-specific |
| P40 | HTTP 401/403 | Auth/authz failure |
| P41 | HTTP 404 | NotFound theo operation |
| P42 | HTTP 429 + Retry-After | Bounded throttle policy |
| P43 | HTTP 503 rồi 200 | GET retry đúng 2 attempts |
| P44 | HTTP 503 luôn | Max retries/deadline được giữ |
| P45 | JSON schema invalid | Không retry storm |
| P46 | DNS/connect reset | Transport failure, no fake 503 |
| P47 | Slow headers | Response/connect deadlines theo transport |
| P48 | Slow streaming body | Full-body/overall deadline |
| P49 | Cancel after response headers | Cleanup active response/pool |
| P50 | Reactive Mono chưa subscribe | Chưa có network request |
| P51 | Reactive StepVerifier success | Emits DTO rồi complete |
| P52 | Reactive malformed JSON | Emits error, không Mono.empty |
| P53 | Reactive 204/no body | Gateway maps empty theo contract |
| P54 | HTTP proxy transport direct | Route đúng, không Java proxy confusion |
| P55 | Forward proxy CONNECT/407 | Chỉ trong proxy testbed, classify đúng |
| P56 | TLS server SAN mismatch | Fail certificate verification |
| P57 | Logging lỗi auth | Không lộ Bearer/Cookie/PII |
| P58 | Pool/concurrent load | Bounded active/pending và resource cleanup |
| P59 | Circuit breaker OPEN | No HTTP request, logical rejection |
| P60 | Application shutdown | HTTP client/connector/provider cleanup |

**Lưu ý đo:** P54–P56, P58 và P60 yêu cầu transport/testbed riêng; MockRestServiceServer không cung cấp socket/TLS/proxy. Nếu không có testbed, ghi trạng thái **NOT RUN** thay vì đánh dấu PASS.

### 27.1. Các ca kiểm thử nào bắt lỗi nguy hiểm nhất?

- **Sai base URL/Authorization:** Gửi credentials tới downstream nhầm host.
- **Generic bị erasure:** List element thành LinkedHashMap, lỗi muộn.
- **items missing được default thành empty:** Đánh dấu đồng bộ hoàn tất sai và mất dữ liệu.
- **POST timeout bị retry với idempotency key mới:** Có thể giữ hàng/thanh toán nhiều lần.
- **Cancel giữa body nhưng không cleanup:** Connection pool cạn, FDs tăng.
- **429/503 retry vô hạn:** Khuếch đại overload.
- **HTTP proxy 407 bị coi là origin 401:** Làm sai quy trình xác thực.

## 28. Lộ trình làm bài theo từng mốc

### Mốc A — Hợp đồng và dữ liệu

1. Vẽ sơ đồ request/response cho bốn operations trong mục 3.
2. Tạo DTO records và independent JSON fixtures (200 item, 200 page, empty page, missing items, 429).
3. Xác định required, optional, nullability, body limits, business codes, version compatibility.
4. Viết `InventoryHttpApi` và `PricingHttpApi` đúng annotation, chưa cần gọi mạng.
5. Review naming/method/query/header/body contract với người đóng vai provider.

**Điều kiện qua mốc:** Một người khác đọc interface có thể suy được wire request, return type và assumptions; không có raw dynamic host do user kiểm soát.

### Mốc B — Tạo proxy và test GET

1. Tạo RestClient qua builder có trusted base URL.
2. Gắn MockRestServiceServer vào builder.
3. Tạo HTTP Interface proxy bằng `HttpServiceProxyFactory.builderFor(RestClientAdapter.create(rest))`.
4. Test GET item và `findPage`.
5. Assert method, URI path, query, Accept, Authorization, tenant và DTO fields.
6. Test runtime generic element type với ít nhất một item.

**Điều kiện qua mốc:** Các test P01–P07, P09–P10, P13, P19–P21 đạt.

### Mốc C — POST và status/error branches

1. Test reservation JSON Content-Type/body/key và response 201.
2. Thêm gateway validate quantity/SKU/idempotency scope.
3. Test 401, 403, 404, 409, 429, 503 và business FAILED.
4. Test response JSON sai schema, missing/null và list rỗng hợp lệ.
5. Test không log secrets và không đổi lỗi thành empty success.

**Điều kiện qua mốc:** P15–P16, P22–P26, P29–P45 theo phạm vi hỗ trợ.

### Mốc D — Reactive proxy

1. Tạo `ReactiveInventoryHttpApi` trả Mono.
2. Tạo proxy bằng `WebClientAdapter`.
3. Chạy test với local JDK HttpServer và StepVerifier.
4. Test malformed body, HTTP 503, no body và cancellation.
5. Chứng minh chỉ tạo Mono chưa thực hiện HTTP.
6. Ghi chú streaming resource lifecycle và `timeout` boundary.

**Điều kiện qua mốc:** P50–P53, và có bằng chứng body cleanup cho cancellation.

### Mốc E — Faults và vận hành

1. Dùng local server mô phỏng 503→200, 503 lặp lại, slow headers, truncated body và reset.
2. Thêm bounded retry chỉ cho safe GET operations.
3. Thêm operation deadline, size limits và pool/concurrency budgets.
4. Tạo dashboard/meter assertions theo downstream và operation; tách HTTP attempts với logical calls.
5. Optional: transport forward proxy, CONNECT/407, mTLS/TLS trust bằng testbed riêng.

**Điều kiện qua mốc:** Có runbook ngắn khi upstream lỗi, request count đúng, timeout/cancel không rò resources, không có retries không giới hạn.

## 29. Bài tập bắt buộc và mở rộng

### Bài tập 1 — HTTP Interface blocking đầy đủ

**Cho trước:** Contract mục 3 và DTO mục 6.

**Yêu cầu:**

- Implement Inventory/Pricing HTTP Interfaces với đầy đủ GET, POST, query, header và nested generic return type.
- Tạo Spring beans tương ứng bằng RestClientAdapter.
- Viết ít nhất **5** tests với MockRestServiceServer: GET item, findPage có cursor, findPage không cursor, POST JSON, 429.
- Test gửi đúng Authorization/tenant của hai identities.
- Trong mỗi positive test, kiểm business fields chứ không chỉ non-null.

**Kết quả nộp:** Interface code, config, test report, JSON fixtures độc lập.

### Bài tập 2 — Fail-closed data contract

**Cho trước:** Các fixtures `items=[]`, `items:null`, missing items, missing hasMore, business code FAILED.

**Yêu cầu:**

- Map đúng valid success, list rỗng hợp lệ.
- Reject missing/null required.
- Phân biệt HTTP error, JSON decode, business error.
- Assert exception type/error code ổn định thay vì exception message thư viện dài.
- Không retry contract invalid data.
- Một test buộc fail nếu đổi typed generic thành raw ApiEnvelope.

**Kết quả nộp:** Gateway validator + JUnit unit tests và regression fixtures.

### Bài tập 3 — WebClientAdapter + StepVerifier

**Yêu cầu:**

- Proxy trả `Mono<InventoryItem>` với WebClientAdapter.
- Test cục bộ bằng HttpServer không dùng Internet.
- Assert `requestCount==1` sau StepVerifier complete.
- Test 204/malformed JSON/503.
- Test slow body/cancellation trong controlled harness.
- Không `.block()` trên event loop, không tạo side subscription vô chủ.

**Kết quả nộp:** Reactive interface, proxy creation, test cancellation notes.

### Bài tập 4 — HTTP proxy tầng mạng (nâng cao)

**Yêu cầu:**

- Tạo một forward proxy local chỉ cho phép HTTP test origin.
- Configure JDK HttpClient ProxySelector và RestClient JDK request factory.
- Test request đi qua proxy, direct bypass khi policy cho phép.
- Với HTTPS, dùng **testbed hỗ trợ CONNECT+TLS tunnel thật** và chứng chỉ CA được trust để kiểm 407/CONNECT; không sử dụng trust-all manager.
- Viết đoạn ngắn giải thích Java HTTP Interface proxy **không** thay thế forward proxy.

**Kết quả nộp:** Sơ đồ route và evidence network test; nếu chưa có testbed, ghi NOT RUN + lý do.

### Bài tập 5 — Incident simulation (nâng cao)

**Yêu cầu:**

- Mock 503→200 và verify đúng 2 GET attempts, backoff bounded.
- Mock body chậm và cancellation, xác minh cleanup.
- Đo pool active/pending, FD trend khi chạy nhiều batches theo environment phù hợp.
- Ghi incident runbook phân biệt status 503 với TLS/socket error và response body leak.
- Không replay Payment/Reservation POST không có idempotency guarantee.

**Kết quả nộp:** Test matrix, metrics snapshot và quyết định mitigation có căn cứ.

## 30. Thang đánh giá bài thực hành (100 điểm)

| Tiêu chí | Điểm | Điều kiện đạt |
|---|---:|---|
| Interface annotations và wire contract | 20 | URI, method, query, headers, body đúng |
| Tạo Java proxy qua HttpServiceProxyFactory | 10 | RestClientAdapter đúng, bean/qualifier an toàn |
| Generic DTO và validation | 15 | Nested type đúng, missing/null/empty khác nhau |
| Proxy contract tests | 20 | MockRestServiceServer assert cả method/path/body/auth |
| Reactive proxy và local HTTP test | 10 | WebClientAdapter + StepVerifier, request thực |
| Error taxonomy + retry/idempotency | 10 | HTTP/transport/schema/business tách rõ |
| Identity/TLS/proxy security | 5 | Không leak token, không trust-all |
| Test quality/observability/lifecycle | 10 | Fault cases, timeouts, cleanup, báo cáo reproducible |
| **Tổng** | **100** | |

**Điều kiện không được bỏ qua:** Nếu test dùng Mockito stub của HTTP interface nhưng **không** gọi proxy do factory tạo, bài chưa chứng minh yêu cầu trung tâm. Nếu bản thực hành tắt TLS hostname verification hoặc dùng credentials thật trong repo, coi là lỗi bảo mật cần khắc phục dù điểm code còn lại cao.

### 30.1. Mức hoàn thành

- **Cơ bản:** Tạo interface và proxy RestClient, GET/POST success và 5 tests.
- **Khá:** Đủ nested generics, validation, identity isolation, 4xx/5xx và JSON regression.
- **Tốt:** Có WebClientAdapter, local server, cancellation/timeout và retry limits.
- **Xuất sắc:** Có controlled proxy/TLS testbed, pooling/metrics/incident simulation và compatibility gate.

## 31. Debug khi proxy không tạo đúng request

| Triệu chứng | Kiểm tra |
|---|---|
| Proxy bean không tạo được | @HttpExchange/@GetExchange, interface method signature, adapter factory |
| Missing bean / NoUniqueBeanDefinition | @Qualifier, Inventory/Pricing RestClient names |
| Request đến nhầm host | Base URL, builder clone, qualifier, redirects |
| 404 dù mock path có tồn tại | Prefix /v1 bị lặp hoặc URI template sai |
| Query cursor thành literal null | Nullable @RequestParam binder/URI construction |
| Authorization header không đúng | Request-scoped token, default header leakage |
| GET bị gửi thành POST | Annotation method mapping |
| Content-Type không phải JSON | @PostExchange contentType, message converters |
| 200 nhưng DTO null | Empty body, wrong root hoặc converter |
| LinkedHashMap khi lấy generic element | Raw return type, sai declared generics |
| 200 nhưng available=null | Required field missing, validator chưa chạy |
| HTTP 429 trả empty list | Catch-all fallback hoặc error mapping sai |
| WebClient test không nhận request | Mono chưa subscribe |
| WebClient test treo | Server không đóng response, timeout/cancel thiếu |
| TLS errors ở loopback | Dùng HTTPS nhưng thiếu test CA/SAN/truststore |
| Forward proxy test không hoạt động | HTTP Interface proxy bị nhầm với network proxy |
| Proxy 407 không thành HttpResponse | CONNECT negotiation error ở transport |
| p99 cao sau retries | Logical timer bao backoff, pool wait hoặc server slow |
| Pool connections tăng | Client lifecycle, response body cleanup, retry storm |

### 31.1. Checklist điều tra theo thứ tự

1. Quan sát exact HTTP method và URI thực tế ở mock/server.
2. Xem headers/Content-Type/Accept an toàn, không log secrets.
3. Xem JSON root, Content-Type và byte length.
4. Kiểm declared return type/generic arguments.
5. Kiểm actual converter/codec được Boot-managed builder dùng.
6. Kiểm status handlers và error paths.
7. Kiểm response body đã được consume/released.
8. Kiểm network route: direct/proxy, TLS, redirect, gateway.
9. Kiểm timeout/retry/bulkhead; không gán mọi lỗi cho annotation.
10. Thêm fixture/test cho lỗi vừa tìm, rồi mới sửa adapter.

## 32. Checklist nghiệm thu trước khi bàn giao

- [ ] Interface dùng `@HttpExchange` và các method-specific exchanges.
- [ ] Có `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` đúng scope.
- [ ] URI/base URL đến trusted origins, không nối raw user URL.
- [ ] GET request đúng method/path/query/Accept.
- [ ] POST đúng JSON body/Content-Type/Idempotency-Key.
- [ ] Auth token/tenant per request, không lộ giữa Alice và Bob.
- [ ] Spring proxy tạo qua `HttpServiceProxyFactory` thật.
- [ ] Blocking path dùng `RestClientAdapter`.
- [ ] Reactive path dùng `WebClientAdapter` và Mono/Flux phù hợp.
- [ ] RestClient/WebClient instance và transport reuse theo application lifecycle.
- [ ] Bean injection có qualifiers khi có nhiều RestClients cùng type.
- [ ] Test thực sự gọi proxy, không chỉ Mockito stub.
- [ ] Test dùng `MockRestServiceServer` check method/path/headers/body.
- [ ] Test generic response có ít nhất một element typed.
- [ ] Test `items=[]`, `items=null`, missing `items` khác nhau.
- [ ] Test hasMore/cursor cross-field validation.
- [ ] Test HTTP 401/403/404/429/503 và error DTO riêng.
- [ ] Test HTTP 200 + business failure và wrong JSON schema.
- [ ] Test exact HTTP status khi contract yêu cầu (vd. 201).
- [ ] Test Spring converter config phù hợp production.
- [ ] Test HTTP loopback bằng server ephemeral port + shutdown.
- [ ] Reactive test subscribe/StepVerifier và cancellation.
- [ ] Test timeout/connection reset/slow body theo budget.
- [ ] Response bodies/release/cancel có owner và không leak resources.
- [ ] Retry có max attempts/backoff/deadline, không retry schema errors.
- [ ] POST side effects có idempotency/reconciliation.
- [ ] Forward proxy vs Java proxy được phân biệt bằng tests.
- [ ] HTTPS trust/hostname verification không bị tắt.
- [ ] Không log/store Bearer token, Cookie hoặc production PII.
- [ ] HTTP attempts khác logical operations được đo riêng.
- [ ] Mock tests offline deterministic; không gọi provider production.
- [ ] JSON fixtures độc lập với DTO serializer, có version/source.
- [ ] Test report ghi PASS/FAIL/NOT RUN chính xác.
- [ ] Không tuyên bố TLS/CONNECT đã test qua MockRestServiceServer.
- [ ] Chỉ cập nhật tài liệu/bài được giao, không tự chạy QA học thuật khác bước.

## 33. Câu hỏi tự kiểm tra

1. HTTP Interface Java proxy khác HTTP forward proxy như thế nào?
2. `HttpServiceProxyFactory` làm gì và không làm gì?
3. `@HttpExchange` và `@GetMapping` khác nhau về hướng lưu lượng?
4. Khi nào dùng `@GetExchange` và `@PostExchange`?
5. Vì sao `@PathVariable` tốt hơn nối raw URL string?
6. `@RequestParam(required=false)` phải kiểm behavior gì?
7. Content-Type và Accept khác nhau ở request nào?
8. Vì sao Authorization phải request-scoped trong multi-tenant app?
9. Dùng `@Qualifier` giải quyết rủi ro gì với hai RestClient beans?
10. Spring-injected RestClient.Builder có ích gì so với tự tạo builder?
11. `RestClientAdapter` và `WebClientAdapter` khác nhau ở execution model nào?
12. Vì sao RestClient HTTP Interface trả DTO blocking?
13. Vì sao WebClient HTTP Interface trả Mono cần subscribe?
14. `MockRestServiceServer` có tạo socket và TLS handshake thật không?
15. Làm sao chứng minh test gọi proxy thật thay vì Mockito stub?
16. `server.verify()` kiểm điều gì?
17. Vì sao test generic phải có một InventoryItem thực?
18. Khi nào `LinkedHashMap` xuất hiện thay vì InventoryItem?
19. `ApiEnvelope<PageData<InventoryItem>>` đòi root JSON shape nào?
20. `items=[]` và `items:null` khác gì?
21. Missing hasMore có được coi là EOF không?
22. Vì sao HTTP 200 chưa bảo đảm business success?
23. Khi nào cần return ResponseEntity thay vì DTO thuần?
24. HTTP 429 và 503 khác schema invalid như thế nào khi retry?
25. Reservation POST timeout có thể dẫn tới trạng thái nào?
26. Làm sao giữ Idempotency-Key qua retry?
27. `StepVerifier.verifyComplete()` chứng minh điều gì?
28. Test HTTP loopback khác MockRestServiceServer như thế nào?
29. Vì sao HTTP loopback không tự test HTTPS CONNECT?
30. Proxy 407 khác origin 401 như thế nào?
31. Vì sao một proxy testbed phải implement CONNECT tunnel thật?
32. Khi nào cần test TLS SAN mismatch?
33. Vì sao không dùng trust-all manager để làm integration test xanh?
34. Cancellation sau response headers cần cleanup gì?
35. Nếu Mono chưa subscribe, connection pool đã dùng chưa?
36. WebClient `.block()` trên event loop có rủi ro gì?
37. Retry 503→200 với maxAttempts=2 nên thấy bao nhiêu HTTP requests?
38. Circuit breaker OPEN có HTTP attempt nào không?
39. Vì sao metrics nên phân biệt HTTP attempt với logical operation?
40. Có thể dùng request ID hoặc raw tenant ID làm Prometheus labels không?
41. Vì sao body error vẫn cần byte limit/cleanup?
42. Spring HTTP Interface proxy có tự quản lý toàn bộ connection pools không?
43. Dữ liệu JSON đúng shape nhưng sai tenant có được chấp nhận không?
44. Một breaking rename `items→records` cần test gì?
45. Vì sao test không được tự chấp nhận snapshot mới khi schema drift?
46. Khi nào một bài thực hành nên báo NOT RUN thay vì PASS?
47. Cần gì trong báo cáo test để có thể chạy lại offline?
48. Proxy Java có thể tái sử dụng mà không chia sẻ user credentials sai không?
49. Nếu một test 200 pass mà 503 fail, nên kiểm lớp nào trước?
50. Vì sao cần tách lỗi HTTP/transport/decode/business trong gateway?

## 34. Tài liệu chuẩn và nguồn tham khảo

Các nguồn này dùng để đối chiếu API cho **Spring Framework 6.1/Spring Boot 3.3/Java 21**; kiểm đúng patch versions/transport theo dependency management của dự án.

- **Spring HTTP Interface:** [Spring REST Clients — HTTP Interface](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface) — khai báo service interface, annotations, proxy factory.
- **HttpServiceProxyFactory:** [Spring Framework 6.1 Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/invoker/HttpServiceProxyFactory.html) — `builderFor`, `createClient`.
- **RestClientAdapter:** [Spring 6.1 Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/support/RestClientAdapter.html) — HTTP Interface blocking adapter.
- **WebClientAdapter:** [Spring 6.1 Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/reactive/function/client/support/WebClientAdapter.html) — reactive adapter.
- **HTTP exchange annotations:** [GetExchange](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/annotation/GetExchange.html), [PostExchange](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/annotation/PostExchange.html), [HttpExchange](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/service/annotation/HttpExchange.html).
- **RestClient:** [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — status/error handling, request factories, entity responses.
- **WebClient:** [Spring WebFlux Client](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — subscription, body decoding, error handling.
- **MockRestServiceServer:** [Spring Test Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — mock REST HTTP exchange trong JVM.
- **Spring Boot 3.3:** [Reference](https://docs.spring.io/spring-boot/3.3/reference/index.html) — test dependencies, auto-configured builders, observations.
- **Reactor StepVerifier:** [Reactor Test](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html) — reactive success/error/cancel assertions.
- **Java SE 21 HttpServer:** [JDK HTTP Server](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html) — local socket test server.
- **Java SE 21 HttpClient:** [HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — proxy selector, TLS settings, timeout/lifecycle.
- **HTTP Semantics:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) — methods, statuses, authorization, Retry-After.
- **HTTP/1.1:** [RFC 9112](https://www.rfc-editor.org/rfc/rfc9112) — request formatting, connection persistence.
- **TLS 1.3:** [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) — TLS negotiation, resumption và security context.
- **JSON Schema:** [Specification](https://json-schema.org/specification) — required, nullability, generic nested JSON shapes.

**Giới hạn thực thi:** Các khối code là ví dụ hướng dẫn, một số đoạn là phần thân test hoặc dùng helper/exception đã giới thiệu ở các mục khác; khi triển khai cần imports, Spring beans, local test fixtures và dependency versions phù hợp. Trong lượt viết học liệu này không chạy Gradle/JUnit, không tạo các tệp project minh họa, không thực hiện Content QA thuộc STEP 6. Không được gọi API thật bằng credentials hoặc làm benchmark gây tải ngoài quyền cho phép.

**Ghi nhớ:** **HTTP Interface là hợp đồng outbound; `HttpServiceProxyFactory` tạo proxy Java thực thi hợp đồng đó, không phải HTTP forward proxy và không tự thay thế connection pool, timeout, validation hay bảo mật.** Kiểm thử proxy phải gọi object thật qua `RestClientAdapter`/`WebClientAdapter`, assert method/URI/query/headers/JSON body, nested generic DTO và errors; tách gateway validation khỏi HTTP mapping. Sử dụng `MockRestServiceServer` cho contract tests, `HttpServer` loopback và `StepVerifier` cho network/reactive tests, testbed riêng cho proxy CONNECT/TLS. Không nuốt lỗi thành empty success, không dùng token mặc định xuyên tenants, không retry POST side effects mù. Chỉ công nhận hoàn thành khi kết quả có fixtures, test matrix và bằng chứng readback/CI rõ ràng.
