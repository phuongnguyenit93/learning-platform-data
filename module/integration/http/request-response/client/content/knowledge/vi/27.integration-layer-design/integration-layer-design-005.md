# Tránh biến client tích hợp thành lớp tiện ích dùng chung quá rộng

Một ứng dụng bán hàng Java 21 cần gọi ba hệ thống: **Inventory** để kiểm tra tồn kho, **Pricing** để lấy báo giá và **Payment** để yêu cầu thu tiền. Nhóm phát triển bắt đầu bằng một hàm tiện ích:

```java
<T> T call(
        String url,
        String method,
        Object body,
        Map<String, String> headers,
        Class<T> responseType);
```

Sau vài tháng, hàm này có thêm `retryCount`, `fallbackValue`, `tenantId`, `cookies`, `disableTlsVerification`, `ignore404`, `timeoutMs`, `parseEnvelope`, `useCache` và một loạt cờ khác. Cùng một hàm vừa gọi GET tồn kho, vừa dùng cookie đăng nhập người dùng, vừa POST thanh toán, vừa parse hàng loạt định dạng JSON khác nhau. Khi Payment timeout nhưng server đã thu tiền, tiện ích tự thử lại vì `retryCount=3`; trong khi GET Inventory lại trả danh sách rỗng sau lỗi 503 do cờ `fallbackValue`. HTTP client “tái sử dụng” nhiều nhưng ranh giới nghiệp vụ bị xóa nhòa.

Bài thuộc chương **Thiết kế tầng tích hợp** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Module hướng đến HTTP client đáng tin cho ứng dụng tích hợp dịch vụ: thiết kế URI, headers, HTTP method, response, xác thực, timeout, retry, connection reuse, quan sát và kiểm thử mạng bất thường. Các ví dụ dùng **Java 21**, **Spring Framework 6.1 / Spring Boot 3.3**, **JDK HttpClient**, **Spring RestClient/WebClient** và một số tình huống Apache HttpClient 5.

**Mục tiêu:** Xây tầng tích hợp có **cohesion cao trong từng adapter và coupling thấp với domain**, tránh biến client tích hợp thành một “God utility” biết quá nhiều giao thức, danh tính, lỗi và nghiệp vụ. **Dùng chung cơ chế có thể dùng chung; giữ riêng quyết định theo hợp đồng downstream.**

## 1. Vì sao một HTTP utility quá rộng là vấn đề kiến trúc?

Một wrapper nhỏ cho HTTP thường bắt đầu hợp lý: tránh lặp tạo client, timeout config, correlation ID. Nhưng khi một utility biết mọi upstream, nó dễ trở thành điểm tập trung lỗi:

- Thêm retry cho một API vô tình đổi semantics của API khác.
- Một header `Authorization`/`Cookie` mặc định bị gửi sang host không liên quan.
- Status `404` của Inventory là “không có SKU”, còn `404` của Payment có thể là transaction không tồn tại; utility ép chung thành `Optional.empty()`.
- Một `String url` bất kỳ đi qua retry/proxy/auth interceptor tạo nguy cơ SSRF và rò credentials.
- Thay field `data` của JSON envelope Pricing làm hỏng parser chung cho Orders.
- Một fallback trả `null` hoặc list rỗng che timeout, khiến business logic coi đó là dữ liệu thật.
- Unit tests phải mock cấu trúc HTTP thay vì kiểm business contract của một dependency.
- Logging generic ghi toàn request/response chứa PII, API keys hoặc session cookies.
- Mỗi upstream có quota/timeout/circuit breaker khác nhau nhưng utility chỉ có một set thông số toàn cục.

**Lỗi thiết kế không phải vì có một thư viện HTTP dùng chung.** Vấn đề là tầng dùng chung đã nhận trách nhiệm **quyết định nghiệp vụ và chính sách kết nối của các downstream khác nhau**.

### 1.1. Triệu chứng của “God HTTP client”

```java
// ANTI-PATTERN: API trông linh hoạt nhưng không có contract rõ.
Object result = UniversalHttpHelper.execute(
        "PAYMENT",
        "POST",
        "/transactions",
        payload,
        true,     // shouldRetry
        true,     // ignore4xx
        null,     // fallback
        true,     // parseEnvelope
        3000);    // timeoutMs
```

Độc giả phải tra tài liệu hoặc đọc utility implementation mới biết 9 đối số nghĩa gì. `Object` và các boolean flags làm mất type safety; identifier `"PAYMENT"` cho phép caller ghép nhầm method/URL/policy. Khi đổi tính năng, ảnh hưởng lan rộng nhiều services.

### 1.2. Đo độ rộng bằng trách nhiệm thay vì số dòng

Một adapter 400 dòng có DTO/validation/mapping của **một upstream** có thể dễ duy trì hơn tiện ích 120 dòng xử lý 12 upstream với nhiều cờ. Số dòng thấp không chứng minh coupling thấp.

Dấu hiệu đáng lo: mỗi lần thêm upstream đều phải chỉnh `switch (serviceName)`, `if (path.contains(...))`, bảng lỗi chung hoặc các biến shared global về auth, retry, cache và response shape.

## 2. Tầng nào nên dùng chung, tầng nào phải giữ riêng?

| Mối quan tâm | Có thể dùng chung ở hạ tầng? | Nên quyết định ở đâu? |
|---|---|---|
| TCP/TLS/HTTP framing | Có; JDK/Apache/Reactor transport | HTTP client library |
| Connection pooling | Có thể dùng chung khi cùng trust/config phù hợp | Client/connector configuration |
| JSON ObjectMapper được cấu hình an toàn | Có nếu contracts tương thích | Shared codec infrastructure, per-API DTO |
| Structured logging, tracing | Có qua instrumentation chung | Shared infrastructure, redact per operation |
| Correlation ID propagation | Có với allowlist rõ | Common request filter/interceptor |
| Retry engine, backoff implementation | Có thể tái sử dụng **cơ chế** | Mỗi adapter chọn predicate và budgets |
| Connect/read timeout defaults | Có giá trị mặc định | Per-upstream overrides, overall deadline |
| Domain endpoint paths | Không nên nhúng vào utility chung | Upstream adapter |
| Auth credential scope | Không dùng một credential global | Per-upstream/per-request auth provider |
| Cookie/session state | Không chia sẻ user sessions | Session vault partitioned, per-request |
| HTTP status -> domain failure | Khác nhau theo API | Adapter |
| Business envelope schema | Khác nhau theo API/version | Adapter DTO/mapper |
| Idempotency/retry POST | Quyết định theo operation | Adapter và application workflow |
| Cache key/TTL/fallback | Có thể dùng cache engine chung | Per-domain policy/authorization |
| Circuit breaker/bulkhead names | Có thể dùng library chung | Per-downstream/per-operation |
| Pagination cursor/EOF | Theo hợp đồng API | Adapter/paginator của API |
| Streaming vs buffering | Transport hỗ trợ chung | Per-operation response handling |
| Metrics tags cơ bản | Có | Shared convention, per-operation classification |
| Domain fallback | Không áp một fallback chung | Application/domain rule |

**Công thức thiết kế:** *Chia sẻ cơ chế; tách chính sách.* Có thể tái sử dụng cùng Resilience4j, cùng HTTP engine và cùng metrics conventions. Nhưng chính sách retry của Inventory GET và Payment POST phải được chọn riêng vì tác dụng phụ và độ rõ ràng của kết quả khác nhau.

## 3. Tạo ranh giới theo năng lực nghiệp vụ và upstream contract

Tầng tích hợp thường được chia thành ba lớp logic:

1. **Application/domain port** — giao diện biểu đạt điều ứng dụng cần, không nhắc HTTP status, URI hoặc headers.
2. **Outbound adapter** — triển khai port theo API bên ngoài; sở hữu URI templates, DTOs, authentication, status mapping, contract validation.
3. **Shared HTTP infrastructure** — tạo transports, connection factories, metrics/trace common interceptors, codec và configuration utilities an toàn.

```mermaid
flowchart TB
    O["OrderApplicationService"] --> I["InventoryPort: availability(sku, qty)"]
    O --> P["PricingPort: quote(cart)"]
    O --> C["PaymentPort: charge(paymentCommand)"]
    I --> IA["InventoryRestAdapter"]
    P --> PA["PricingRestAdapter"]
    C --> CA["PaymentRestAdapter"]
    IA --> H["HTTP infrastructure / transport factories"]
    PA --> H
    CA --> H
    IA --> ID["Inventory REST API"]
    PA --> PD["Pricing REST API"]
    CA --> CD["Payment REST API"]
    H -.-> M["Metrics, TLS, pool, codec, tracing"]
```

**Dependency rule:** Business code phụ thuộc vào **capability interface**, không biết URL, Spring `RestClient`, Reactor `Mono` hay `HttpResponse` trừ khi ứng dụng chủ động chọn reactive contract. Adapter phụ thuộc ra ngoài tới HTTP library và DTO.

### 3.1. Định nghĩa ports theo việc cần làm, không theo HTTP verbs

Mẫu domain-oriented:

```java
public interface InventoryPort {
    Availability checkAvailability(
            StockQuery query, RequestContext context);
}

public interface PricingPort {
    Quote quote(
            QuoteRequest request, RequestContext context);
}

public interface PaymentPort {
    PaymentOutcome charge(
            ChargeCommand command, RequestContext context);
}
```

Các types:

```java
import java.math.BigDecimal;
import java.util.List;

public record RequestContext(
        String tenantId,
        String principalId,
        String correlationId) {}

public record StockQuery(
        String sku, int requiredQuantity) {}

public record Availability(
        String sku,
        int availableQuantity,
        boolean sufficient) {}

public record QuoteLine(
        String sku, int quantity) {}

public record QuoteRequest(
        List<QuoteLine> lines,
        String currency) {}

public record Quote(
        BigDecimal total,
        String currency) {}

public record ChargeCommand(
        String orderId,
        BigDecimal amount,
        String currency,
        String idempotencyKey) {}

public enum PaymentOutcome {
    SUCCEEDED,
    DECLINED,
    PENDING_RECONCILIATION
}
```

Các types là **model minh họa**, có thể cần Bean Validation, currency/amount invariants, tenant authorization và richer payment states trong domain thật.

### 3.2. Những gì ports không nên phơi ra mặc định

Tránh:

```java
public interface UniversalGateway {
    ResponseEntity<Object> call(
            String service,
            HttpMethod method,
            String path,
            HttpHeaders headers,
            Object body);
}
```

Interface này không che HTTP khỏi domain; nó chỉ chuyển các cấu trúc HTTP sang một vị trí mới và buộc business quyết định những việc thuộc adapter.

Bên cạnh đó, không nên expose raw `HttpResponse<String>`/`ClientResponse` cho business chỉ để đọc `statusCode()` và tự phân loại “thiếu SKU”. Chỉ expose HTTP thông tin khi đó thực sự là **một phần công khai của contract**, ví dụ ETag/proxy operation dành cho client HTTP service.

### 3.3. Ranh giới không cần một class cho từng URL

Không nhất thiết tạo một adapter class cho mọi endpoint. Một adapter `InventoryRestAdapter` có thể sở hữu các endpoint cùng API và chính sách: availability, reserve, release, batchLookup. Ngược lại cùng một vendor có Payment API và Reporting API với SLO/credential/side effects rất khác; nên tách chúng thành hai adapters/policies.

Tư duy **cohesion theo hợp đồng và failure domain**, không phải máy móc 1 class/endpoint hay 1 giant class/vendor.

## 4. Đừng trộn DTO của upstream vào domain model

HTTP response có thể là:

```json
{
  "status": "OK",
  "payload": {
    "sku": "SKU-1",
    "freeToSell": 12,
    "warehouse": "W1"
  },
  "requestId": "inv-712"
}
```

Nhưng domain cần `Availability(sku, availableQuantity, sufficient)`. Adapter làm nhiệm vụ dịch:

```text
HTTP response bytes
    ↓
Inventory API DTO (status, payload, freeToSell)
    ↓ Validate envelope, fields, identity/scope
Inventory domain mapping
    ↓
Availability(sku, availableQuantity, sufficient)
```

Nếu business trực tiếp giữ `InventoryApiResponse`, khi đối tác đổi field `freeToSell` thành `availableQuantity`, hàng loạt lớp không liên quan bị ảnh hưởng. Ngược lại, adapter cô lập thay đổi ở chính nó.

### 4.1. Anti-corruption layer có ý nghĩa khi nào?

Trong Domain-Driven Design, một anti-corruption layer (ACL) ngăn mô hình đối tác xâm lấn domain của mình. Không phải mọi microservice cần một hệ thống DDD phức tạp; đôi khi adapter + DTO mapper + typed errors đã đủ. Mục tiêu là **dịch ngôn ngữ bên ngoài sang ý nghĩa mà ứng dụng hiểu**, không phải thêm nhiều tầng chỉ để đẹp sơ đồ.

### 4.2. Không tạo “GenericResponse<T>” làm hợp đồng toàn tổ chức vô điều kiện

Các downstream có thể dùng envelopes:

```json
{"code":"SUCCESS","data":{"items":[{"sku":"SKU-1"}]}}
```

```json
{"result":{"ok":true,"amount":250000},"error":null}
```

```json
{"paymentStatus":"ACCEPTED","chargeId":"ch_123"}
```

Đừng ép cả ba thành một `UniversalResponse<T>` bằng logic `if (node.has("data")) ... else if...` nếu các quy tắc khác nhau. Có thể chia sẻ **một generic envelope DTO** giữa những endpoints thật sự dùng cùng schema, nhưng versioning, nullable fields, business codes và validation vẫn thuộc adapter thích hợp.

## 5. Một HTTP utility quá rộng thường phình to qua những thay đổi nhỏ

```mermaid
flowchart LR
    A["HTTP GET helper"] --> B["Add POST + body"]
    B --> C["Add global retry"]
    C --> D["Add per-service headers"]
    D --> E["Add cookies and token refresh"]
    E --> F["Add parse all envelopes"]
    F --> G["Add generic fallback/cache"]
    G --> H["God client: all dependencies coupled"]
```

Điều đáng lo không phải số method, mà là **tần suất phải sửa tiện ích chung khi đổi hợp đồng một đối tác**.

### 5.1. Bốn phép thử nhanh về ranh giới

- **Thử thay upstream:** Nếu Inventory đổi domain và JSON schema, có cần sửa code Payment/OrderService không? Nếu có, integration boundary chưa tốt.
- **Thử đổi retry:** Nếu Payment cấm retry charge POST, có cần đổi policy của Inventory GET không? Nếu có, policy đang trộn.
- **Thử đổi identity:** Nếu Pricing cần OAuth token khác Inventory, có nguy cơ token sang nhầm host không? Nếu có, credentials chưa cô lập.
- **Thử kiểm thử:** Có thể test OrderService bằng `FakeInventoryPort` mà không biết HTTP details không? Nếu không, ports có thể quá kỹ thuật.

### 5.2. Không giấu mọi thứ sau reflection và String

Một framework metadata-driven có thể hữu ích khi rất nhiều endpoints thực sự **đồng nhất schema, auth và error semantics**. Nhưng khi interface cho phép caller truyền bất kỳ `Class<T>`, URL, HTTP verb, status mapping và body, integration-specific rules bị đẩy lên caller.

Tránh “abstract first”; hãy xác định **tính lặp đã được chứng minh** qua nhiều adapters rồi chỉ trích xuất phần ổn định. Generic hóa sớm làm tăng số nhánh và cờ phải duy trì.

## 6. Tách rõ policy và mechanism trong một dự án Spring Boot 3.3

Một cấu trúc logic minh họa (không bắt buộc phải trùng thư mục vật lý):

```text
application/
  order/OrderApplicationService
  port/InventoryPort
  port/PricingPort
  port/PaymentPort

integration/
  inventory/
    InventoryRestAdapter
    InventoryWireResponse
    InventoryHttpMapper
    InventoryClientConfiguration
  pricing/
    PricingRestAdapter
    PricingWireResponse
    PricingClientConfiguration
  payment/
    PaymentRestAdapter
    PaymentWireResponse
    PaymentClientConfiguration

infrastructure/
  http/
    HttpClientMetricsConfiguration
    TrustedOriginValidator
    TraceHeaderPropagator
    CommonTransportFactory
```

Dòng thư mục này chỉ là **sơ đồ thiết kế**, không phải yêu cầu tạo file trong workspace hiện tại. Điều quan trọng là dependency directions:

- `application` gọi ports.
- `integration.<upstream>` implements ports.
- `infrastructure.http` hỗ trợ cơ chế chung.
- Không tạo import vòng từ `infrastructure.http` ngược sang `application.order` chỉ để “đoán” trạng thái đơn hàng.

### 6.1. Shared infrastructure nên giữ API nhỏ

Ví dụ interface chung chỉ làm việc thuần kỹ thuật:

```java
public interface TrustedOriginPolicy {
    void requireAllowed(java.net.URI uri);
}

public interface TraceMetadataProvider {
    java.util.Map<String, String> approvedHeaders(
            String correlationId);
}
```

Không thêm `getCartForUser`, `interpretPaymentDecline` hay `refreshPartnerSession` vào shared infrastructure; đó là nhiệm vụ cụ thể của adapter/identity provider.

### 6.2. Thay vì một config khổng lồ, quản lý cấu hình per dependency

```yaml
partners:
  inventory:
    base-url: https://inventory.partner.example
    connect-timeout: 500ms
    response-timeout: 1500ms
    max-attempts: 3
  pricing:
    base-url: https://pricing.partner.example
    connect-timeout: 500ms
    response-timeout: 2s
    max-attempts: 2
  payment:
    base-url: https://payment.partner.example
    connect-timeout: 800ms
    response-timeout: 3s
    charge-retry-enabled: false
```

Đây là cấu hình **minh họa**, không tự tạo TLS/pool/retry behavior nếu không có code đọc và thực thi nó. Các khóa cũng phải được bind/validate, có defaults và sensible upper bounds. Đừng suy từ tên property `response-timeout` rằng mọi connector tự hiểu nó như một total deadline.

## 7. Spring configuration: client riêng theo upstream, transport reuse có kiểm soát

Một shared Spring `RestClient` có default headers cho mọi downstream có thể gây credential leak. Thay vào đó đăng ký **một configured client per dependency**. Có thể cùng dùng metrics/interceptor cơ sở nhưng mỗi client có riêng base URL, connector/request factory và policy.

Ví dụ cấu hình ngắn:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.http.MediaType;

@Configuration
public class PartnerClientsConfiguration {

    @Bean("inventoryRestClient")
    RestClient inventoryRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    @Bean("pricingRestClient")
    RestClient pricingRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://pricing.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }

    @Bean("paymentRestClient")
    RestClient paymentRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://payment.partner.example")
                .defaultHeader(
                        "Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

Trong Spring Boot 3.3, `RestClient.Builder` được auto-configured khi dependencies phù hợp, thường được inject dưới dạng builder có thể được cấu hình riêng; cần **xác minh scope và customizers thực tế**, không mutate **một builder singleton** rồi tạo các clients khác nhau đồng thời. Có thể dùng `builder.clone()` khi cần bắt đầu từ một base builder và giữ cấu hình độc lập. Các URL và secrets ở production phải đi qua validated configuration, không hardcode.

**Lưu ý:** Mẫu chỉ tách base URLs/headers; **chưa cấu hình** connection pooling, TLS, response timeouts, retries, credential providers, rate limits hoặc logging. Một bài học kiến trúc không nên ngầm khẳng định bean name đủ để bảo đảm policy isolation.

### 7.1. Đừng gắn token người dùng vào defaultHeader singleton

```java
// SAI khi nhiều user/tenant cùng dùng một client:
RestClient shared = RestClient.builder()
        .defaultHeader(
                "Authorization", "Bearer " + aliceAccessToken)
        .build();
```

Với delegated user identity, mỗi request lấy credential theo **verified principal/tenant** và gắn bằng request-local headers trong chính adapter, không giữ `lastToken` hoặc `currentCookie` trong singleton fields.

### 7.2. Base URL không phải SSRF validator tự động

Nếu adapter cho caller truyền `String url` hoặc một `URI` absolute từ response, URI có thể ghi đè base URL. Cần validate scheme/host/port/path/redirect theo allowlist. Không cho business code điều khiển URL tùy ý chỉ vì RestClient có configured base URL.

### 7.3. Bean scope và lifecycle

HTTP clients/connection pools thường được cấu hình một lần và tái sử dụng; không tạo một new `HttpClient`, `CloseableHttpClient` hay `WebClient` cho mỗi request. Tách client **không đồng nghĩa** tạo mỗi lần gọi. Nếu tách thành nhiều beans, vẫn phải đặt giới hạn tổng sockets/threads/leased connections và đóng transports thuộc sở hữu của ứng dụng khi shutdown.

## 8. InventoryRestAdapter: làm chủ HTTP contract của một upstream

Giả sử Inventory API trả:

```http
GET /v1/stock/SKU-1 HTTP/1.1
Host: inventory.partner.example
Accept: application/json
```

```json
{
  "status": "OK",
  "payload": {
    "sku": "SKU-1",
    "freeToSell": 12
  }
}
```

Adapter tách DTO bên ngoài khỏi domain và ánh xạ lỗi riêng:

```java
public record InventoryWireResponse(
        String status, StockPayload payload) {}

public record StockPayload(
        String sku, Integer freeToSell) {}
```

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

@Component
public final class InventoryRestAdapter implements InventoryPort {
    private final RestClient client;
    private final InventoryCredentialProvider credentials;

    public InventoryRestAdapter(
            @Qualifier("inventoryRestClient") RestClient client,
            InventoryCredentialProvider credentials) {
        this.client = client;
        this.credentials = credentials;
    }

    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        if (query == null || query.sku() == null
                || query.sku().isBlank()
                || query.requiredQuantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid stock query");
        }
        try {
            InventoryWireResponse wire = client.get()
                    .uri(builder -> builder
                            .path("/v1/stock/{sku}")
                            .build(query.sku()))
                    .headers(h -> h.setBearerAuth(
                            credentials.tokenFor(context)))
                    .accept(MediaType.APPLICATION_JSON)
                    .retrieve()
                    .body(InventoryWireResponse.class);

            if (wire == null
                    || !"OK".equals(wire.status())
                    || wire.payload() == null
                    || wire.payload().freeToSell() == null
                    || wire.payload().freeToSell() < 0
                    || !query.sku().equals(wire.payload().sku())) {
                throw new InventoryContractViolation();
            }

            int quantity = wire.payload().freeToSell();
            return new Availability(
                    wire.payload().sku(),
                    quantity,
                    quantity >= query.requiredQuantity());

        } catch (HttpClientErrorException.NotFound ex) {
            throw new InventorySkuNotFound(query.sku(), ex);

        } catch (RestClientResponseException ex) {
            throw new InventoryHttpFailure(
                    ex.getStatusCode().value(), ex);

        } catch (ResourceAccessException ex) {
            throw new InventoryTransportFailure(ex);
        }
    }
}
```

`InventoryCredentialProvider` và các `Inventory...` exceptions là thành phần ứng dụng tự định nghĩa. Đây là ví dụ kiến trúc cần thêm package/import và implementation tương ứng, không phải một file độc lập có thể build ngay.

**Những trách nhiệm được giữ đúng chỗ:**

- URI path và JSON schema thuộc `InventoryRestAdapter`.
- `InventoryPort` chỉ nói về availability, không lộ `HttpHeaders`/`ResponseEntity`.
- `Integer freeToSell` cho phép phân biệt missing field với số lượng 0.
- URI builder encode SKU, không nối raw path lấy từ user.
- Bearer credential được lấy cho đúng **verified tenant/principal** và gắn per request; không dùng một token người dùng mặc định toàn client.
- `404` có thể là SKU không tồn tại **nếu contract quy định**; `503` không được map thành “hết hàng”.
- `ResourceAccessException` mô tả lỗi truy cập/transport ở tầng Spring; không tự bịa một HTTP 504.
- Phải cấu hình timeout, size cap, retry, trace redaction và pool ở tầng HTTP riêng.

Nếu đối tác đổi `freeToSell` thành `availableQuantity`, thay DTO/mapper và tests của Inventory; CheckoutService và Payment adapter không nhất thiết phải sửa.

## 9. Pricing adapter: generic envelope và currency có nghĩa nghiệp vụ riêng

Pricing có thể trả schema khác:

```json
{
  "code": "SUCCESS",
  "data": {
    "total": 249900.50,
    "currency": "VND",
    "validUntil": "2026-12-11T12:00:00Z"
  }
}
```

Mẫu DTO:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record PricingEnvelope<T>(String code, T data) {}

public record PricingWireQuote(
        BigDecimal total,
        String currency,
        Instant validUntil) {}
```

Đọc generic type bằng `ParameterizedTypeReference` của Spring:

```java
private static final ParameterizedTypeReference<
        PricingEnvelope<PricingWireQuote>> QUOTE_TYPE =
        new ParameterizedTypeReference<>() {};

PricingEnvelope<PricingWireQuote> wire =
        pricingRestClient.post()
                .uri("/v1/quotes")
                .contentType(MediaType.APPLICATION_JSON)
                .body(pricingWireRequest)
                .retrieve()
                .body(QUOTE_TYPE);
```

`pricingRestClient` và `pricingWireRequest` là biến của adapter; phần code cần import tương ứng.

Adapter phải kiểm business code, currency, BigDecimal precision, quote expiry và quyền tenant. Cache pricing có thể cần key gồm tenant, quantity, promotion, tax region, currency, user tier và timestamp; một cache URL-only sẽ gây sai giá hoặc rò thông tin. Không đưa cache key logic hoặc giá ưu đãi vào `UniversalHttpHelper`.

**POST /quotes không tự động retry an toàn**: một upstream có thể tạo quote ID hoặc ghi log/action mỗi lần gọi. Phân loại idempotency theo hợp đồng thật, không theo cảm giác “chỉ đọc giá”.

## 10. Payment adapter: cùng HTTP nhưng khác semantics của retry

Payment có side effects. Ví dụ:

```http
POST /v1/charges HTTP/1.1
Host: payment.partner.example
Idempotency-Key: checkout-intent-92
Content-Type: application/json

{"orderId":"O-100","amount":249900.50,"currency":"VND"}
```

Nếu socket timeout **sau khi body được gửi**, không có căn cứ kết luận server chưa thu tiền. Global retry `maxAttempts=3` có thể gây double charge nếu upstream không hỗ trợ idempotency theo contract.

```java
PaymentWireResponse wire =
        paymentRestClient.post()
                .uri("/v1/charges")
                .header(
                        "Idempotency-Key",
                        command.idempotencyKey())
                .contentType(MediaType.APPLICATION_JSON)
                .body(new ChargeWireRequest(
                        command.orderId(),
                        command.amount(),
                        command.currency()))
                .retrieve()
                .body(PaymentWireResponse.class);
```

`PaymentWireResponse` và `ChargeWireRequest` là wire DTO thuộc Payment adapter. Key phải ổn định cho **cùng payment intent**, được ứng dụng tạo/lưu và xác minh theo hợp đồng upstream, không sinh UUID mới ở mỗi HTTP attempt.

### 10.1. Bảng phân loại payment outcome

| Response/failure | Có thể biết chắc gì? | Hướng xử lý |
|---|---|---|
| HTTP 200/201 + paid thành công hợp lệ | Server xác nhận trạng thái theo contract | Persist SUCCEEDED |
| HTTP 402/422 + decline code hợp lệ | Có thể xác nhận DECLINED | Không retry charge mù |
| HTTP 409 | Có thể conflict hoặc duplicate intent | Đối chiếu contract/idempotency |
| HTTP 503 sau POST | Remote outcome có thể chưa rõ | Query status/reconcile |
| Timeout sau gửi body | Remote outcome chưa biết | PENDING_RECONCILIATION |
| Decode lỗi sau khi upstream xử lý | Remote có thể đã commit | Reconcile, không tạo charge mới |
| TLS trust failure | Không đủ tin cậy về peer | Fail closed, không disable TLS |

Dù có idempotency key, phải xác minh upstream lưu key/response bao lâu, scope theo account nào và duplicate request xử lý ra sao. Không có idempotency guarantee thì automatic retries của POST không an toàn.

### 10.2. Checkout orchestration thuộc ứng dụng

```java
public final class CheckoutService {
    private final InventoryPort inventory;
    private final PricingPort pricing;
    private final PaymentPort payment;

    public CheckoutService(
            InventoryPort inventory,
            PricingPort pricing,
            PaymentPort payment) {
        this.inventory = inventory;
        this.pricing = pricing;
        this.payment = payment;
    }

    public PaymentOutcome checkout(
            StockQuery stockQuery,
            QuoteRequest quoteRequest,
            ChargeCommand charge,
            RequestContext context) {

        Availability stock =
                inventory.checkAvailability(stockQuery, context);
        if (!stock.sufficient()) {
            throw new InsufficientStock();
        }

        Quote quote = pricing.quote(quoteRequest, context);
        if (!quote.currency().equals(charge.currency())
                || quote.total().compareTo(charge.amount()) != 0) {
            throw new QuoteMismatch();
        }

        return payment.charge(charge, context);
    }
}
```

`InsufficientStock` và `QuoteMismatch` là domain exceptions. Đây chỉ là cấu trúc **ports và orchestration**, **chưa bảo đảm checkout atomic**, stock reservation, pricing freshness, concurrency, saga compensation hoặc payment reconciliation. Những vấn đề ấy cần workflow nghiệp vụ rõ, không đẩy xuống utility HTTP.

## 11. Dùng chung hạ tầng nhỏ, không dùng chung mọi hợp đồng

Những components có thể chia sẻ:

- Transport factories và lifecycle.
- Safe HTTP tracing và structured metrics.
- Correlation ID propagation với header allowlist.
- Trusted origin/redirect validator để chống SSRF.
- Codec/ObjectMapper modules + parser limits phù hợp.
- Timeout configuration validation/deadline helpers.
- Resilience4j backoff/circuit-breaker **engine**, không phải một policy áp tất cả.
- Body-size guard, error preview limiter, test mock server/fault injection.
- TLS defaults và secret management theo trust boundary.

Không đưa các trách nhiệm sau vào shared infrastructure:

- `interpretPaymentDecline`.
- `priceAfterMembershipDiscount`.
- `isInventoryNotFound`.
- `mapPartnerEnvelopeToQuote`.
- `shouldRetryChargeWithNewKey`.
- `filterOrdersByTenant`.
- `refreshEndUserSession` qua một global cookie jar.

Một utility lý tưởng chỉ giải quyết **vấn đề transport ổn định giữa những downstream**. Không nên chứa `switch(serviceType)` với 20 nhánh business error mapping.

### 11.1. Khung lỗi kỹ thuật chung, ý nghĩa lỗi theo adapter

```java
public enum TransportFailureKind {
    DNS,
    CONNECT_TIMEOUT,
    TLS_HANDSHAKE,
    POOL_ACQUIRE_TIMEOUT,
    RESPONSE_TIMEOUT,
    CONNECTION_RESET,
    CANCELLED,
    UNKNOWN_NETWORK
}

public record UpstreamHttpError(
        int status,
        String logicalService,
        String operation,
        String safeErrorCode) {}
```

Các loại lỗi này có thể là **nội bộ** tầng integration. Business code nhận `InventoryUnavailable`, `QuoteExpired`, `PaymentOutcomeUnknown` khi tương ứng, không cần biết `ResourceAccessException` hay 503 nếu không có lý do.

### 11.2. Không giấu lỗi thành dữ liệu

```java
// SAI: server 503 hoặc timeout trở thành "hết hàng".
try {
    return checkStock();
} catch (Exception ex) {
    return new Availability("SKU-1", 0, false);
}
```

Nếu nghiệp vụ cho phép stale stock để **hiển thị thông tin tham khảo**, dùng result có provenance như `AvailabilitySnapshot(available, observedAt, stale)` và để business quyết định có cho checkout hay không. Không trả fallback như dữ liệu authoritative chỉ vì một utility có cờ `ignoreErrors=true`.

## 12. Timeout theo upstream và overall business deadline

Một request timeout toàn cục 3 giây không phù hợp mọi workflow:

| Tầng | Ý nghĩa | Ai nên sở hữu |
|---|---|---|
| Pool acquire timeout | Chờ connection lease | Transport/pool |
| TCP connect timeout | Mở socket | Client config theo upstream |
| TLS handshake timeout | Thiết lập kênh TLS | Connector config |
| Response/read timeout | Chờ headers/body theo semantics transport | Client/operation |
| Retry elapsed budget | Max số attempts và chờ backoff | Adapter policy |
| Overall checkout deadline | Tổng Inventory→Pricing→Payment | Application |
| Streaming transfer deadline | Toàn thời gian file download/upload | Operation + job |
| Upstream quota/rate limit | Tải cho từng partner/account | Adapter/resource policy |

Nếu deadline checkout 4 giây, Inventory đã dùng 1,5 giây và Pricing dùng 1 giây, Payment không mặc nhiên còn 3 giây riêng nữa. Propagate deadline hoặc remaining budget có ý nghĩa nghiệp vụ.

### 12.1. Worst-case retries có thể vượt SLO

Nếu một request có timeout 2 giây và thực hiện 3 attempts, riêng thời gian mạng đã có thể gần 6 giây, chưa tính backoff, pool acquire, TLS, JSON decode và sink. Có thể hết deadline giữa backoff; phải ngừng trước attempt tiếp theo.

### 12.2. Streaming có lifecycle khác JSON nhỏ

JDK `BodyHandlers.ofInputStream()` trả InputStream cần được đọc/đóng; RestClient `exchange(...)` xử lý body trong callback rồi đóng response; WebClient có `DataBuffer` và cancellation semantics. Không giấu file download 3 GB sau `byte[] download(String url)` rồi gọi đó là “general purpose HTTP helper”.

## 13. Retry, idempotency và hiện tượng retry xếp tầng

Nếu transport retry 3 attempts, adapter decorator retry 3 và application retry 3:

\[
3\times3\times3=27\text{ HTTP attempts}
\]

Lỗi dịch vụ đối tác có thể bị khuếch đại bởi chính các clients đang “phục hồi”. Phải xác định tầng nào sở hữu retry và budget.

| Operation | HTTP method điển hình | Chính sách hợp lý |
|---|---|---|
| Inventory availability | GET | Retry transient có giới hạn khi còn deadline |
| Pricing quote | POST | Xem idempotency/side effects của quote contract |
| Payment charge | POST | Không retry mù; idempotency và reconciliation |
| Payment status | GET | Retry transient bounded, rate limit |
| Report download | GET | Retry/resume theo snapshot/range policy |
| Session login | POST | Giới hạn login retries và rotation handling |
| Inventory reserve | POST | Idempotency key/operation ID nếu hợp đồng cho phép |

### 13.1. Bất biến qua attempts

Một retry phải giữ cùng:

- Tenant/principal/service credential hợp lệ.
- URI/query/filter/snapshot/cursor cho pagination.
- Payment idempotency key của cùng business intent.
- Request body hoặc nguồn body replayable, không một InputStream đã đọc hết.
- Overall deadline, không reset time budget.
- Đúng trace context/attempt number, không leak secrets.
- Đóng/cancel response trước khi retry.

### 13.2. Tránh toàn cục hóa retry/fallback

Global `retryOnException(Exception.class)` có thể retry cả lỗi JSON schema, 401, TLS trust failure hoặc POST đã commit. Global fallback `null`/empty list làm mất khả năng phân biệt dependency unavailable và dataset empty.

Dùng cơ chế backoff/jitter chung nhưng **chọn predicate, maxAttempts, Retry-After handling, budget, idempotency và fallback riêng từng operation**.

## 14. Circuit breaker, bulkhead và pool isolation theo failure domain

Một circuit breaker chung có thể mở vì Pricing 503, rồi vô tình chặn cả Inventory và Payment. Một pool không có concurrency budget có thể để 50 report downloads chiếm hết năng lực phục vụ charge.

```text
inventory-read:
  breaker + bounded GET retries, short deadline

pricing-quote:
  breaker + quote-specific timeout/contract

payment-charge:
  breaker + outcome reconciliation policy
  no blanket POST retry

report-download:
  separate concurrency quota + disk budget
```

Không nhất thiết mỗi endpoint cần một physical pool; tách **resilience policy và concurrency resource budget** theo dependency/capability quan trọng. Có thể dùng chung connector engine nếu các SLO và trust boundaries phù hợp.

HTTP/2 có nhiều concurrent streams trên một physical connection; vì vậy số sockets không phải toàn bộ concurrency metric. Cần giới hạn active operations, queue depth, direct buffers, disk sink và downstream rate quota.

### 14.1. Breaker không sửa được lỗi schema

Nếu Pricing đổi JSON contract, circuit breaker có thể giảm tải nhưng không làm decoder hiểu schema mới. Cần contract tests, versioned adapters và fail closed, không che mapping error bằng fallback giá giả.

### 14.2. Bulkhead khác rate limit

Bulkhead chặn số operations đồng thời; rate limiter giới hạn request rate theo thời gian. Một service có 5 kết nối vẫn có thể bắn nhiều requests/s hơn quota; và một stream kéo dài nhiều phút có thể chiếm capacity dù request rate thấp. Thiết kế cả hai khi upstream có giới hạn tương ứng.

## 15. Quy tắc lỗi theo operation, không theo “mọi 404”

| HTTP/transport | Inventory | Pricing | Payment |
|---|---|---|---|
| 404 | SKU not found nếu contract nói vậy | Quote ID not found | Charge ID unknown, có thể query/reconcile |
| 409 | Reservation conflict | Pricing state conflict | Duplicate key/idempotency conflict |
| 422 | Invalid stock query | Invalid cart/promo | Validation hoặc decline theo error body |
| 429 | Rate-limited read | Rate-limited quote | Rate-limited payment; outcome context |
| 503 | Inventory unavailable | Pricing unavailable | Charge outcome có thể unknown |
| Timeout | Không xác nhận được stock | Không có quote mới đáng tin | Có thể tiền đã thu |
| JSON decode failure | Không có valid availability | Không có valid quote | Có thể response thu tiền đã mất |
| 200 với business code ERROR | Phụ thuộc schema Inventory | Quote business rejection | Payment status theo contract |

Một universal helper gọi `status==404 ? Optional.empty() : throw ...` không có đủ thông tin để chọn đúng cho cả ba.

**Status code là tín hiệu hạ tầng; ý nghĩa đối với nghiệp vụ phụ thuộc operation và hợp đồng API.** Giữ safe status trong diagnostics/metrics, nhưng business port không phải trả `ResponseEntity<Object>` chỉ vì Spring cung cấp sẵn kiểu đó.

## 16. JDK HttpClient Java 21: tái sử dụng engine nhưng giữ adapter có kiểu

Không bắt buộc dùng Spring RestClient. JDK `java.net.http.HttpClient` đủ cho nhiều integrations nếu ứng dụng kiểm soát JSON decode, error mapping, deadlines và lifecycle.

### 16.1. Tạo JDK HTTP engine theo trust/route policy

```java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(500))
        .followRedirects(HttpClient.Redirect.NEVER)
        .version(HttpClient.Version.HTTP_2)
        .build();
```

Client có thể tái sử dụng và gửi nhiều immutable `HttpRequest`. `HTTP_2` là preference, có thể fallback theo negotiation/protocol; không mặc định mọi endpoint hỗ trợ HTTP/2. `Redirect.NEVER` tránh tự động mang credentials tới URL ngoài ý muốn, nhưng nếu code tự follow redirects thì vẫn phải validate từng Location.

**Không gắn CookieManager user sessions chung** nếu transport phục vụ nhiều người dùng. Mỗi request cần identity context và header riêng. Nếu upstreams có TLS credentials hoặc proxy policies khác nhau, có thể phải tạo clients/connection resources riêng theo trust boundary.

### 16.2. JDK adapter typed cho GET nhỏ

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class InventoryJdkAdapter implements InventoryPort {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final InventoryCredentialProvider credentials;

    public InventoryJdkAdapter(
            HttpClient http,
            ObjectMapper mapper,
            InventoryCredentialProvider credentials) {
        this.http = http;
        this.mapper = mapper;
        this.credentials = credentials;
    }

    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        URI trustedUri = URI.create(
                "https://inventory.partner.example/v1/stock/")
                .resolve(encodePathSegment(query.sku()));

        HttpRequest request = HttpRequest.newBuilder(trustedUri)
                .timeout(Duration.ofSeconds(2))
                .header("Accept", "application/json")
                .header("Authorization",
                        "Bearer " + credentials.tokenFor(context))
                .GET()
                .build();

        try {
            HttpResponse<String> response = http.send(
                    request, HttpResponse.BodyHandlers.ofString());

            if (response.statusCode() == 404) {
                throw new InventorySkuNotFound(query.sku());
            }
            if (response.statusCode() != 200) {
                throw new InventoryHttpFailure(
                        response.statusCode());
            }

            InventoryWireResponse wire =
                    mapper.readValue(
                            response.body(),
                            InventoryWireResponse.class);

            return validatedAvailability(query, wire);

        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new InventoryInterrupted(ex);

        } catch (IOException ex) {
            throw new InventoryTransportOrDecodeFailure(ex);
        }
    }
}
```

**Lưu ý để code production đúng:** `encodePathSegment` và `validatedAvailability` là helpers ứng dụng, phải encode URI **một path segment** đúng chuẩn, không đơn giản dùng `URLEncoder` cho path; check trusted origin sau khi resolve. Exceptions minh họa phải được định nghĩa; `IOException` từ network và Jackson decode có thể nên được tách thành lỗi khác trong code thật. `ofString()` buffer response toàn bộ — phù hợp JSON nhỏ có byte cap; file lớn cần `ofInputStream()/ofFile()`.

Không cần đưa `HttpClient` vào mọi business service. Chỉ adapter này biết transport và Jackson.

### 16.3. JDK async không tự tạo reactive business contract

`sendAsync(...)` trả `CompletableFuture<HttpResponse<T>>`. Có thể dùng cho fan-out HTTP calls, nhưng phải thiết kế cancellation, executor, timeout và error propagation. Nếu domain thật sự async, port có thể trả `CompletionStage<Availability>`; không ép business code chuyển sang reactive chỉ vì HTTP engine hỗ trợ async.

Với Java 21 virtual threads, blocking `HttpClient.send()` cũng có thể phù hợp cho một số workloads; vẫn cần connection/bulkhead/deadline budgets. **Virtual threads không làm HTTP requests miễn phí**, không sửa errors và không tách cookie jars.

## 17. WebClient: reactive adapter, không tạo “UniversalMonoClient”

Spring `WebClient` tiện cho reactive flows, SSE và streaming. Tuy nhiên generic helper kiểu `Mono<Object> request(String method,URI uri,Object body)` vẫn mắc đúng lỗi kiến trúc của synchronous “God utility”.

### 17.1. Cổng reactive có kiểu theo use case

Nếu application thực sự reactive:

```java
public interface ReactivePricingPort {
    Mono<Quote> quote(
            QuoteRequest request, RequestContext context);
}
```

Adapter:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public final class PricingWebClientAdapter
        implements ReactivePricingPort {

    private final WebClient webClient;
    private final PricingCredentialProvider credentials;

    public PricingWebClientAdapter(
            WebClient webClient,
            PricingCredentialProvider credentials) {
        this.webClient = webClient;
        this.credentials = credentials;
    }

    @Override
    public Mono<Quote> quote(
            QuoteRequest request,
            RequestContext context) {

        return Mono.defer(() -> webClient.post()
                .uri("/v1/quotes")
                .headers(h -> h.setBearerAuth(
                        credentials.tokenFor(context)))
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(toWireRequest(request))
                .retrieve()
                .bodyToMono(QUOTE_TYPE)
                .switchIfEmpty(Mono.error(
                        new PricingContractViolation()))
                .map(this::validatedQuote));
    }
}
```

`QUOTE_TYPE` là `ParameterizedTypeReference<PricingEnvelope<PricingWireQuote>>` đã định nghĩa trong adapter, còn `toWireRequest/validatedQuote` là methods phải implement. `PricingCredentialProvider` là dependency cấp token đúng scope. `Mono.defer` giữ việc xây request và lookup credentials tại thời điểm subscription; **không có nghĩa nó tự xác minh identity**.

### 17.2. Không block trên Reactor Netty event loop

`Mono.block()` trong xử lý reactive pipeline có thể block thread không phù hợp, gây nghẽn event loop hoặc exception tùy ngữ cảnh. Chọn contract đồng bộ/async rõ ở application boundary; không trộn RestClient với WebClient chỉ vì wrapper chung có cờ `async=true`.

Nếu phải dùng blocking dependency trong reactive app, cách ly qua scheduler/bounded executor phù hợp và đánh giá lại concurrency/cancellation semantics. Không đưa database/file blocking vào Netty event loop.

### 17.3. Timeout và connector phải được cấu hình riêng

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 500)
        .responseTimeout(Duration.ofSeconds(2));

WebClient pricingClient = WebClient.builder()
        .baseUrl("https://pricing.partner.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
```

Ví dụ minh họa connector policy, chưa gồm pool acquire timeout, TLS/proxy, data buffer limits, request-level deadline hoặc credential policy. Không dùng một Reactor Netty connector có TLS identities khác nhau cho mọi upstream chỉ để “ít beans”.

### 17.4. BodyToMono generic không hiểu mọi JSON envelope

Nếu downstream trả `{"data":{"items":[...]}}`, `bodyToMono(List<OrderDto>)` không tự nhảy vào `data.items`. Dùng DTO/envelope cụ thể và `ParameterizedTypeReference<ApiEnvelope<PageData<OrderDto>>>`. Tránh `bodyToMono(Object.class)`, `Map<String,Object>` rồi cast trong nhiều business methods.

### 17.5. Reactive cancellation và resource release

WebClient publisher có thể bị cancel khi caller không còn quan tâm. Adapter/sink cần giải phóng response body/DataBuffers, temp files và connection slots theo lifecycle. Đừng biến `onErrorResume(ex -> Mono.empty())` thành “thành công không có dữ liệu” cho mọi lỗi. Giữ đủ thông tin để application biết *cancellation*, *HTTP failure*, *decode failure* hay *business empty result*.

## 18. Identity, TLS, proxy và SSRF: không giao quyền định tuyến cho generic helper

Một “utility dùng chung” nhận bất kỳ `url` và tự gắn bearer token là rủi ro cao:

```java
// ANTI-PATTERN:
// URL do caller chỉ định nhưng token mang scope nội bộ.
helper.get(arbitraryUrl, globalServiceToken);
```

Nếu URL trỏ sang một host ngoài allowlist hoặc một metadata service nội bộ, request có thể gây SSRF và rò credential.

### 18.1. Nguyên tắc chống SSRF

- Endpoint origin lấy từ trusted configuration theo logical service, không từ raw user input.
- URI templates encode path/query values theo đúng context.
- Validate scheme HTTPS, host/port, paths và redirects; không cho userinfo trong target URI.
- Nếu API trả `Link rel=next` hoặc redirect Location, kiểm lại origin và credential forwarding.
- Không tắt certificate/hostname verification khi gặp PKIX error.
- TLS client identities/mTLS keys phải theo upstream account/trust boundary.
- Proxy credentials khác origin credentials; không đẩy `Proxy-Authorization` sang upstream.
- Không log Authorization/Cookie, refresh token, API key, private key hoặc session cookie.
- Không forward toàn inbound browser Cookie header tới mọi partner.
- Request headers có thể do user nhập phải được validate để tránh header injection.

### 18.2. Multi-tenant request context phải bất biến

```java
public record RequestContext(
        String tenantId,
        String principalId,
        String correlationId) {}
```

Context phải được tạo từ authenticated/authorized principal, **không phải** query parameter `tenantId` chưa kiểm chứng. Adapter nhận context rõ ràng thay vì đọc `static currentTenant` hoặc singleton mutable cookie field. Với Reactor, ThreadLocal không bảo đảm propagation qua `publishOn/flatMap`; truyền context explicit hoặc dùng Reactor Context theo cơ chế được test.

### 18.3. Cookie jar không đồng nhất với HTTP client instance

Một shared JDK `CookieManager` hoặc Apache HC5 `CookieStore` phục vụ nhiều user có thể trộn session. **Tái sử dụng transport nhưng không dùng chung user authentication state.** Nếu upstream cần cookie-authenticated user sessions, dùng session vault phân vùng theo tenant/principal/session/upstream và request-local Cookie header với parser/scope đúng, hoặc per-session client lifecycle có giới hạn.

## 19. Pagination, streaming và caching: chính sách không thể “generic-all”

Tầng tích hợp có thể có nhiều loại traffic:

| Operation | Hình dạng dữ liệu | Trách nhiệm thuộc adapter |
|---|---|---|
| Inventory GET | JSON object nhỏ | DTO + validation |
| Pricing POST | Envelope generic chứa quote | Type token + business status |
| Orders list | Cursor/hasMore, nhiều pages | EOF, maxPages, cycle guard |
| Report download | File GB | Stream to temp, checksum, deadline |
| Notifications | NDJSON/SSE | Flux stream, cancellation, reconnect |
| User profile | Personalized JSON | Auth context/cache isolation |
| Payment charge | Side effect | Idempotency/reconciliation |

Không đặt một method kiểu `getAll(url, pageSize, Class<T>)` có mặc định “dừng ở trang rỗng” cho mọi APIs; một số endpoints có empty nonterminal pages. Một generic `download(url) -> byte[]` cũng không an toàn cho file lớn.

### 19.1. Phân trang phải giữ đúng contract và guards

Adapter xác định `page` từ 0 hay 1, `nextCursor` opaque, `hasMore`, HTTP Link rel=next và meta consistency; paginator có maxPages, maxItems, deadline và cursor-cycle detection. Nếu chạm maxPages mà còn next, trả incomplete/typed error, không complete. Đây là phần **gần hợp đồng downstream**, không phải retry utility chung.

### 19.2. Streaming cần bounded memory end-to-end

Một `Flux<DataBuffer>` rồi `collectList()` không còn streaming bounded memory. Một `BodyHandlers.ofByteArray()` cho PDF 2 GB có thể gây OOM. Adapter file/report phải chọn streaming sink, temp file/atomic publish, size/disk quota, response close/cancellation. Business có thể nhận `ReportFileReference` hoặc `Mono<ReportFileReference>` thay vì full byte[].

### 19.3. Cache key phải phản ánh business identity

Pricing response có thể phụ thuộc promotion, tenant và currency; Inventory phụ thuộc warehouse và freshness; User Profile phụ thuộc principal. Cache engine chung không được tự động dùng `URL.toString()` làm key cho mọi response. Nếu response cá nhân hóa, phải có identity-aware key hoặc no-store policy. `Cache-Control` của HTTP không tự quản Redis/Spring Cache custom entries.

## 20. Observability: dùng chung convention, không dùng chung ý nghĩa lỗi

Mỗi outbound operation nên có observability đủ để trả lời: upstream nào lỗi, operation gì, trạng thái thực, retries bao nhiêu, mất bao lâu, dừng do business hay transport?

| Field gợi ý | Ví dụ | Quy tắc |
|---|---|---|
| `downstream.service` | partner-inventory | Logical name ổn định |
| `operation` | check-availability | Không dùng raw URL |
| `http.request.method` | GET | HTTP thực |
| `http.response.status_code` | 503 | HTTP thực, không business fake |
| `dependency.failure_kind` | TRANSPORT/HTTP/CONTRACT | Phân loại rõ |
| `business.outcome` | STOCK_UNKNOWN | Chỉ nơi có domain semantics |
| `retry.attempts` | 2 | Kể attempt đầu rõ |
| `circuit_breaker.state` | CLOSED/OPEN | Theo breaker riêng |
| `pool.pending` | 3 | Pressure |
| `operation.duration_ms` | 1250 | Tổng operation |
| `fallback.used` | true | Không ẩn stale fallback |
| `tenant.scope.ref` | opaque non-sensitive | Chỉ khi cardinality phù hợp |
| `request.correlation_id` | approved opaque ID | Không log session secrets |

Các tên metrics chỉ là conventions gợi ý, không nói Micrometer/OpenTelemetry tự tạo đúng từng trường. Đừng dùng request ID, user ID, token, URI query hay raw exception message làm high-cardinality metric labels.

### 20.1. Shared interceptor chỉ nên biết hạ tầng

Interceptor có thể tạo span, đưa traceparent/correlation headers được phê duyệt, đo durations, redact credentials. Nó **không nên** quyết định `409=payment already charged` hoặc `404=SKU not found`. Những nghĩa này thuộc adapter.

### 20.2. Tracing không thay deadline

Một trace dài cho biết request chậm, nhưng không ngăn HTTP client retry quá SLO. Metrics/logging thuộc observability; timeout, cancellation và bulkheads là controls riêng. Dùng cả hai.

## 21. Kiểm thử ba cấp: application, adapter, transport

Phân tầng tests giúp biết lỗi thuộc đâu và không khóa business vào implementation HTTP cụ thể.

### 21.1. Application unit test dùng fake ports

```java
final class FakeInventoryPort implements InventoryPort {
    @Override
    public Availability checkAvailability(
            StockQuery query, RequestContext context) {
        return new Availability(
                query.sku(), 10, true);
    }
}
```

Với PricingPort/PaymentPort cũng tạo fakes; test CheckoutService có thể chứng minh:

- Không charge khi stock không đủ.
- Không charge khi quote total/currency không khớp.
- Payment.charge chỉ được gọi đúng một lần với cùng intent/key.
- Payment pending reconciliation không bị coi là declined/succeeded.
- OrderApplicationService không cần MockRestServiceServer để test business rule.

Đó là lợi ích của port: **test domain mà không giả lập URI, JSON hay HTTP status**.

### 21.2. Adapter contract test dùng Spring MockRestServiceServer

Với Spring Framework 6.1 `MockRestServiceServer` có thể bind vào RestClient.Builder trong cấu hình test phù hợp, rồi kiểm adapter gọi URI, method và decode/mapping. Ví dụ minh họa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

@Test
void inventoryAdapterMapsWireToAvailability() {
    RestClient.Builder builder = RestClient.builder()
            .baseUrl("https://inventory.partner.example");

    MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

    server.expect(requestTo(
            "https://inventory.partner.example/v1/stock/SKU-1"))
            .andRespond(withSuccess(
                    """
                    {
                      "status":"OK",
                      "payload":{
                        "sku":"SKU-1",
                        "freeToSell":12
                      }
                    }
                    """,
                    MediaType.APPLICATION_JSON));

    RestClient client = builder.build();
    // Tạo InventoryRestAdapter với fake credential provider
    // và RestClient này, rồi gọi port:
    InventoryPort adapter =
            testInventoryAdapter(client, fakeCredentials());

    Availability result = adapter.checkAvailability(
            new StockQuery("SKU-1", 5),
            testRequestContext());

    assertEquals(12, result.availableQuantity());
    server.verify();
}
```

Các helper `testInventoryAdapter`, `fakeCredentials`, `testRequestContext` là test fixtures ứng dụng cần implement. Ví dụ minh họa cách kiểm mapping và request boundary, không phải test độc lập có thể copy chạy ngay. Có thể thêm assertion Authorization đã redacted, request method, Content-Type và 404/503 mapping.

### 21.3. HTTP integration test dùng mock server thật

MockRestServiceServer chưa chứng minh TLS handshake, connection pool lease, proxy, timeout thật hoặc stream cancellation. Dùng mock HTTP server phù hợp để test:

- Status 429/503, Retry-After, body rỗng/sai Content-Type.
- Slow headers, slow body, socket reset giữa response.
- Redirect sang host ngoài allowlist, SSRF attempt.
- TLS certificate mismatch, mTLS identity.
- Multipart upload/file streaming, memory limits.
- Concurrent 50 user requests, cookie/session isolation.
- Connection pool exhaustion, cancellation và graceful shutdown.
- Retry layering và idempotency-key stability.
- HTTP/2 multiplexing khi thực sự sử dụng.

Test should assert **behavior đúng ở adapter** và số network attempts, không chỉ `HTTP 200`. Với Payment timeout, assert không tự sinh charge request thứ hai nếu contract cấm.

### 21.4. Architecture test giữ dependency direction

Có thể dùng ArchUnit, static checks hoặc code review quy tắc:

- Application/domain không import `org.springframework.web.client.RestClient`, `WebClient`, `java.net.http.HttpResponse` khi port contract không cần.
- Các upstream DTO nằm trong package integration tương ứng.
- Shared HTTP infrastructure không import business adapters để phân loại lỗi riêng.
- Không có application code gọi arbitrary URI qua generic helper.
- Không lộ `Object`/raw Map/ResponseEntity trong business port khi có typed domain model.
- Không có global CookieManager cho delegated sessions.
- Không có unsafe SSL trust-all helper.

Các quy tắc nên phù hợp với architecture đã chọn, không phải cấm công nghệ một cách máy móc; ví dụ app reactive có thể chủ động để port trả `Mono<Quote>`, đó là lựa chọn interface chứ không mặc nhiên là lỗi.

## 22. Khi nào một HTTP helper dùng chung lại là lựa chọn tốt?

Không nên cực đoan: **không phải mọi abstraction chung đều sai**. Một helper có thể hữu ích nếu nó có trách nhiệm nhỏ, contract rõ và không chứa business decisions.

### 22.1. Các trường hợp có lý

| Dùng chung | Điều kiện |
|---|---|
| Tạo `RestClient.Builder`/HttpClient với TLS/metrics defaults | Có validated configuration và secret isolation |
| Áp `requestId` hoặc trace headers | Chỉ headers allowlisted, không log credentials |
| Bounded error preview | Không quyết định nghĩa business code |
| Thực thi retry primitive | Caller đưa policy cho operation và budget rõ |
| URI origin validation | Kiểm scheme/host/port/redirect, không nhận URL bừa |
| Jackson ObjectMapper configuration | Modules/limits phù hợp nhiều adapters |
| Connection pool factory | Lifecycle và resource budgets rõ |
| Mock HTTP test fixtures | Không gắn business logic |

### 22.2. Đặt câu hỏi về mặt thay đổi

Nếu thay một quy tắc của Inventory buộc sửa shared utility, rồi khiến Pricing tests fail dù Pricing contract không đổi, abstraction có thể sai. Nếu nâng tracing headers và cả ba adapters đều hưởng lợi mà không phải sửa mapping, shared infrastructure có ranh giới hợp lý.

**Thử nghiệm "reason to change":** Một class nên có nguyên nhân thay đổi tương đối nhất quán. `InventoryRestAdapter` thay vì Inventory API đổi; `CommonHttpTracing` thay vì tracing spec đổi. `UniversalHttpClient` thay vì bất cứ API nào đổi là dấu hiệu coupling cao.

### 22.3. Khi generic gateway là chính sản phẩm

Một reverse proxy, API gateway, observability proxy hoặc HTTP debugging tool **có thể** cần API nhận arbitrary method/URI/headers; đó là **hợp đồng sản phẩm của nó**, không phải một anti-pattern tự động. Nhưng nó phải có origin policy, auth scopes, header filtering, size limits, quotas, streaming và routing rõ.

Ngược lại, một OrderService biết trước Inventory/Pricing/Payment không cần giả làm transparent HTTP proxy. Đừng dùng nhu cầu của gateway để biện hộ cho `Object execute(String url, ...)` trong domain service.

## 23. Refactor một “God HTTP client” đang tồn tại mà không làm gián đoạn hệ thống

Không cần thay toàn bộ trong một lần. Dùng cách **strangler/migrate by operation**, đi từ những use cases rủi ro và dễ kiểm chứng.

### Bước 1. Lập bản đồ outbound dependencies

Tạo bảng cho tất cả operations đang gọi shared utility:

| Operation | Upstream | HTTP method | Auth mode | Response shape | Retry? | Dữ liệu nhạy cảm? |
|---|---|---|---|---|---|---|
| stock lookup | Inventory | GET | Service token | Inventory JSON | Bounded | Tenant |
| quote | Pricing | POST | Scoped OAuth | Envelope | Theo contract | Cart/price |
| charge | Payment | POST | mTLS + key | Payment status | No blanket retry | Payment |
| report download | Reporting | GET | Service OAuth | Binary file | Range/GET safe | PII |
| feed subscribe | Events | GET | Delegated token | NDJSON/SSE | Reconnect | User |

Không dùng một `maxAttempts`/timeout/fallback global cho các rows khác biệt.

### Bước 2. Viết characterization tests trước khi đổi code

Ghi nhận behavior hiện tại bằng HTTP mock server:

- Paths, query encoding và headers/Authorization.
- Status 2xx/4xx/5xx và business code.
- Missing fields, error envelopes, size limits.
- Timeout/retry behavior hiện tại, kể cả **bug cần sửa**.
- Multi-tenant cookie/cache isolation.
- Payment attempt counts và idempotency.
- File streaming/cancellation.

Characterization test có thể ghi lại lỗi cũ để hiểu blast radius, nhưng acceptance tests mới phải mô tả **behavior mong muốn**; không "đóng băng" lỗ hổng chỉ vì test cũ pass.

### Bước 3. Đặt port nhỏ tại application boundary

Ví dụ thay:

```java
Object data = commonHttp.call(
        service, "GET", url, null, headers, Object.class);
```

bằng:

```java
Availability stock =
        inventoryPort.checkAvailability(query, context);
```

Chưa cần đổi HTTP engine. Adapter mới vẫn có thể dùng **transport đã được quản lý** để giảm rủi ro migration, miễn không tiếp tục thừa hưởng state/policy sai.

### Bước 4. Di chuyển từng operation sang adapter

Ưu tiên:

1. Payment charge, login/session và các operations có side effects/rủi ro bảo mật.
2. Personalized APIs cần tách cookie/tenant/cache.
3. Các APIs có error envelope và fallback khác nhau.
4. High-volume read APIs, pagination/streaming cần budgets.
5. Những endpoint còn lại.

Đừng sửa toàn ứng dụng bằng một search-and-replace trả `Object` hoặc một generic interface mới nhưng giữ nguyên 15 cờ.

### Bước 5. So sánh behavior với mock server/staging

Với một operation, chạy unit tests, adapter contract tests, TLS/proxy integration tests cần thiết. Kiểm:

- Request count và retry layering.
- Auth scope/redirect leak.
- Type of DTO elements, không phải `LinkedHashMap`.
- Errors không bị đổi thành success fallback.
- Timeout/deadline, pool leases và cancellation.
- Tenant/cache isolation.
- Idempotency key stability.

### Bước 6. Loại bỏ nhánh utility đã không còn ai dùng

Sau khi tất cả call sites của operation dùng port/adapter, xóa logic business trong shared utility (nếu không còn phụ thuộc) và để lại hạ tầng kỹ thuật ổn định. Chỉ Prime/đội sở hữu code quyết định triển khai; bài này giải thích quy trình, không thực hiện refactor repository khác.

### 23.1. Có thể dùng feature flag không?

Có, với read-only operations an toàn và observable, có thể dùng gradual rollout hoặc shadow-read so sánh dữ liệu **trong scope cho phép**. Không shadow-call một POST charge vì sẽ tạo side effects. Khi traffic có PII/financial data, shadowing có thêm rủi ro privacy, idempotency, quota và consistency; không bật chỉ để so sánh tiện.

### 23.2. Không bắt buộc mỗi port thành microservice

Các port và adapters là **ranh giới module trong cùng ứng dụng**. Chúng không đòi tách deployment, tạo thêm mạng hoặc thêm event bus. Tối ưu mục tiêu là kiểm soát thay đổi và testability, không tăng số dịch vụ.

## 24. Contract ownership, versioning và tương thích

Một shared utility có thể gây hiệu ứng dây chuyền khi upstream đổi version API. Thiết kế per-upstream giúp cô lập schema changes.

### 24.1. Wire DTO khác domain DTO

Inventory API v1:

```json
{"status":"OK","payload":{"sku":"SKU-1","freeToSell":12}}
```

Inventory API v2:

```json
{"state":"AVAILABLE","stock":{"sku":"SKU-1","available":12}}
```

Cả hai có thể map về `Availability` nếu nghĩa nghiệp vụ tương đương. Adapter v1/v2 hoặc version-aware mapper là nơi xử lý. Domain không cần biết key `payload` hay `stock`.

### 24.2. Đừng “giải quyết” mọi schema bằng Map<String,Object>

```java
Map<String, Object> response = commonHttp.get(url);
Object value = response.get("data");
```

Đoạn code dễ dùng nhưng type safety kém, lỗi mapping xảy ra muộn và khó xác minh. Với JSON envelope generic, dùng Jackson `TypeReference<ApiEnvelope<PageData<OrderDto>>>` hoặc Spring `ParameterizedTypeReference<...>`, validate null/missing, error code và field semantics tại adapter.

### 24.3. Một vendor có nhiều API versions

Có thể tách `InventoryV1Adapter` và `InventoryV2Adapter` cùng triển khai `InventoryPort`; dùng cấu hình/chuyển đổi hợp lệ để chọn. Nếu mỗi adapter chỉ khác một vài field mapping, có thể reuse mapper helpers, nhưng không che version mismatch bằng raw casting hay lỗi mặc định.

### 24.4. OpenAPI-generated client không thay domain port

Generated clients giúp schema typing và API endpoint boilerplate. Nhưng có thể vẫn cần:

- Map wire DTO sang domain.
- Business code validation.
- Timeout/retry/circuit breaker policy theo operation.
- Auth identity/tenant isolation.
- Cache/fallback semantics.
- Lifecycle và observability.
- Contract tests, đặc biệt khi provider implementation khác schema.

Có thể wrap generated client sau một domain port; không buộc business services phụ thuộc vào toàn bộ API spec của vendor.

## 25. Một use case toàn diện: sự cố Pricing không được làm Payment mất kiểm soát

Giả sử CheckoutService có deadline tổng 4 giây và ba dependencies:

```text
Inventory: 120 ms → 200 OK, 12 units available
Pricing:   503 → retry theo policy → 503 → breaker mở
Payment:   chưa được gọi vì chưa có quote hợp lệ
```

**Thiết kế đúng:**

- `InventoryRestAdapter` map stock theo contract.
- `PricingRestAdapter` báo `PricingUnavailable` và gắn safe diagnostics; domain từ chối checkout khi thiếu quote đúng.
- `PaymentRestAdapter` không được gọi vì precondition chưa đạt.
- Breaker Pricing mở không làm breaker Payment hoặc Inventory mở.
- Logging không chứa payload/tokens.
- Checkout trả trạng thái lỗi phụ thuộc với retry guidance nếu business cho phép.
- Không áp fallback “quote=0” chỉ vì generic utility đã đăng ký default.
- Deadline còn lại được tính theo toàn workflow, không reset vô hạn ở retries.

Biến thể: Pricing thành công nhưng Payment timeout sau khi gửi POST charge:

```text
Inventory OK
Pricing OK
Payment POST body sent
Socket read timeout
Remote charge state UNKNOWN
```

**Thiết kế đúng:** `PaymentPort` báo outcome chưa rõ, application lưu payment intent/idempotency key và thực hiện status inquiry/reconciliation theo contract. Không gọi `UniversalHttpHelper.retry(POST)` tạo key mới. Đây chính là lý do client integration không được chứa một phương thức retry/exception mapper duy nhất cho mọi APIs.

### 25.1. Failure domain tách khỏi transaction boundary

Cô lập Integration adapter/HTTP client không biến distributed checkout thành một ACID transaction. Có thể cần saga, reservation, outbox, idempotent operations và reconciliation. Không nhầm “tầng HTTP trả success” với “giao dịch nghiệp vụ đã commit an toàn”.

### 25.2. Một service quan sát cùng một nguồn sự thật

Nếu Inventory read trả stale cache còn Pricing quote mới, app phải quyết định chấp nhận độ lệch dữ liệu tới mức nào. Shared transport metrics không giải quyết consistency; port có thể mang timestamp/version/provenance để business kiểm.

## 26. Ma trận kiểm thử kiến trúc và network faults

| Tình huống | Thiết lập | Điều cần chứng minh |
|---|---|---|
| Inventory đổi JSON field | Wire contract fixture v2 | Chỉ mapper/adapter Inventory đổi |
| Pricing đổi HTTP 200 business code | New error envelope | Pricing failure đúng, không fallback zero |
| Payment POST response mất | Server nhận body rồi reset | Không tự charge lại với key mới |
| Payment duplicate request | Cùng idempotency key | Reconcile theo partner contract |
| Inventory GET 503 | HTTP mock | Bounded retry, không coi stock=0 |
| Pricing POST 503 | HTTP mock | Retry đúng contract, không blanket |
| HTTP 429 + Retry-After | Vendor throttles | Tôn trọng quota và deadline |
| HTTP 401 | Expired token | Refresh đúng scope, không dùng user khác |
| HTTP 403 | Unauthorized tenant | Không fallback service-admin |
| HTTP 404 Inventory | Unknown SKU | Map typed not-found, không HTTP class ra domain |
| HTTP 404 Payment | Unknown charge | Không dùng Inventory not-found mapper |
| TLS invalid certificate | HTTPS mock | Fail closed, không trust-all |
| Proxy 407 | Corporate proxy | Proxy error, không map generic 503 |
| Redirect sang host lạ | 302 Location outside allowlist | Không leak bearer/Cookie |
| Session cookies Alice/Bob | Concurrent calls | Tách session state dù chung pool |
| Cache key thiếu tenant | Same URI, different users | Không cross-user data |
| JSON root mismatch | Array vs envelope | Contract failure, không raw cast |
| Error body rất lớn | HTML 10 MB | Bounded error capture |
| File response 1 GB | Slow streaming | Không heap-buffer toàn body |
| Cancel giữa response | Client stops | Streams/buffers/leases được release |
| Slow upstream | Server drip bytes | Overall deadline cắt đúng |
| Pool exhausted | Many parallel requests | Bounded wait/bulkhead/failure |
| Retry xếp ba tầng | Mock counts HTTP calls | Không amplification không mong muốn |
| Circuit Pricing OPEN | 503 threshold | Inventory/Payment không bị chặn vô cớ |
| Metrics/trace redaction | Request with secrets | Không lộ Authorization/Cookie |
| Schema change Inventory | DTO fixture mới | Domain port/API vẫn ổn định |
| Upgrade HTTP library | JDK→Apache/RestClient | Application behavior không đổi |
| Parallel tenants | 100 principals | Identity và cached responses không trộn |
| Shutdown | Active network work | Client/pool lifecycle xử lý đúng |
| Multiple subscribers reactive | WebClient flux | Không share mutable per-user state |

### 26.1. Đếm số network attempts, không chỉ status 200

Với `maxAttempts=3`, mock server cần assert request count tối đa 3 tại tầng policy cuối, kể cả các decorator khác. Chỉ assert outcome “success after retry” không chứng minh không có HTTP attempt amplification.

### 26.2. Chứng minh domain không phụ thuộc HTTP

Một architecture test nên cho thấy OrderApplicationService vẫn compile/test khi thay `InventoryRestAdapter` bằng `FakeInventoryPort` mà không nhập RestClient/HttpHeaders/ResponseEntity vào domain.

### 26.3. Không dùng live production credentials để fault-inject

TLS, cookie leak, payment timeout và POST idempotency tests dùng local/mock vendor sandbox với synthetic credentials và synthetic card/order data. Không tái hiện tình huống double charge bằng tài khoản sản xuất; quan sát production bằng metrics/logs đã redacted.

## 27. Checklist review trước khi thêm một integration client

- [ ] Có owner rõ cho upstream contract và endpoint version.
- [ ] Application cần một business capability gì? Port có tên theo intent?
- [ ] Port không nhận arbitrary URL/method/Object nếu không cần proxy semantics.
- [ ] Wire DTO/envelope và domain DTO được phân biệt rõ.
- [ ] Adapter chịu trách nhiệm URI templates/query encoding.
- [ ] HTTP status, transport error, decode error và business error được phân loại riêng.
- [ ] HTTP 200 + business failure không bị tính success.
- [ ] Không dùng generic fallback null/empty/false để che dependency failure.
- [ ] Client/connector được tái sử dụng; không tạo mới mỗi request.
- [ ] TLS trust, hostname verification và mTLS scope đúng upstream.
- [ ] Không gắn token người dùng vào global default headers.
- [ ] CookieStore/session state không chia sẻ giữa delegated user sessions.
- [ ] Endpoint/redirect/next links có allowlist chống SSRF.
- [ ] Không forward raw browser Cookie/Authorization sang service khác.
- [ ] Timeout connect/pool/read/operation đã phân biệt.
- [ ] Có overall deadline cho workflow liên chuỗi.
- [ ] Retry owner rõ; không có retry xếp tầng ngoài budget.
- [ ] Quyết định idempotency theo operation, nhất là POST/Payment.
- [ ] POST unknown outcome có reconciliation thay vì retry mù.
- [ ] Circuit breaker/bulkhead/rate limit theo failure domain và quota.
- [ ] Không dùng một breaker chung chặn mọi upstream.
- [ ] Cache key có tenant/scope/query/version hoặc explicit no-store.
- [ ] File streaming không buffer toàn body; có temp/size/quota/cancel.
- [ ] Pagination có EOF contract, maxPages, maxItems và cycle guard.
- [ ] JSON generic types dùng TypeReference/ParameterizedTypeReference đúng.
- [ ] Request/response/error logging được redacted.
- [ ] Tracing/metrics có operation name/stop reason, không raw URL/token.
- [ ] DTO/API schema changes được test bằng independent fixtures.
- [ ] Application tests mock ports không mock HTTP.
- [ ] Adapter tests kiểm URI/status/DTO/error mapping.
- [ ] Integration tests bao gồm 429/503/TLS/timeout/cancel/redirect.
- [ ] Không có shared mutable headers/currentUser/currentCookie.
- [ ] Có chính sách cleanup và close client/pool của từng adapter.
- [ ] Khi nâng SDK/library, domain API không bị ảnh hưởng ngoài dự kiến.
- [ ] Có lý do cụ thể và được review trước khi mở rộng shared HTTP utility.

## 28. Những sai lầm và biện pháp sửa

| Anti-pattern | Hậu quả | Thiết kế thay thế |
|---|---|---|
| UniversalHttpHelper nhận mọi URL/method/body | Sai policy, SSRF, mất type safety | Typed adapter và trusted origin |
| Một interface `execute(String,Object,Class)` | Business hiểu HTTP details | Port theo intent nghiệp vụ |
| Mỗi upstream mới thêm một `switch(service)` | Blast radius lớn | Adapter riêng |
| Dùng raw `Map<String,Object>` mọi responses | Cast lỗi muộn | Typed DTO + validator |
| Dùng global retry=3 mọi HTTP methods | Double charge hoặc retry storm | Operation-specific retry |
| POST timeout coi là failed transaction | Double side effects | Unknown outcome + reconciliation |
| 404 luôn là Optional.empty | Sai meaning giữa APIs | Per-adapter status mapping |
| 503 thành List.of()/false | Silent incomplete data | Typed dependency failure |
| Global bearer token defaultHeader | Cross-host/user leakage | Per-request credential scope |
| Shared user CookieManager | Cross-user session leakage | Partitioned session store |
| Trust-all TLS helper | Credential interception | Secure TLS defaults |
| Bất kỳ Link next URL đều được gọi | SSRF | URI allowlist + redirect validation |
| Một breaker cho mọi upstream | Cross-service failure cascade | Named breaker/failure domain |
| Một pool cho mọi tải không quota | Starvation | Bounded concurrency/isolation |
| Default timeout giống nhau | SLO không phù hợp | Per-client budget/deadline |
| Trả ResponseEntity<Object> cho business | Leaky abstraction | Domain result/exceptions |
| Cache URI-only | Trả dữ liệu sai tenant | Identity-aware cache/no-store |
| Dùng Flux rồi collectList vô hạn | Memory blowup | Streaming bounded sink |
| Cookie/token đọc từ mutable static field | Race/context leak | Immutable RequestContext |
| Mỗi request tạo RestClient/HttpClient | Pool overhead | Application-scoped clients |
| Cố dùng một DTO envelope cho mọi vendor | Schema mismatches | Per-vendor wire DTO |
| Mock HTTP trong mọi domain unit test | Tests cứng vào transport | Fake ports |
| Chỉ test status 200 | Không phát hiện business/schema failure | Contract/fault tests |
| Shared utility ghi full body để debug | Lộ PII và buffer lớn | Redacted structured logs |
| Nâng thư viện phá domain APIs | Coupling quá cao | Stable port + replace adapter |

## 29. Câu hỏi tự kiểm tra

1. Một HTTP utility dùng chung quá rộng thường bắt đầu từ nhu cầu hợp lý nào?
2. Dấu hiệu nào cho thấy shared helper đã thành “God HTTP client”?
3. “Dùng chung cơ chế, tách riêng chính sách” nghĩa là gì?
4. Connection pool và cookie jar khác nhau thế nào về phạm vi chia sẻ?
5. Vì sao interface `execute(String url,Object body)` là leaky abstraction với OrderService?
6. Thế nào là một business-oriented outbound port?
7. Nên đặt URI templates và HTTP status mapping ở đâu?
8. Wire DTO nên xuất hiện trực tiếp trong domain không? Vì sao?
9. Khi nào một adapter có thể bao nhiều endpoints?
10. Có nhất thiết một vendor chỉ được dùng một RestClient bean không?
11. Một generic `ApiEnvelope<T>` có an toàn cho mọi vendor không?
12. Thay schema Inventory v1→v2 nên ảnh hưởng những tầng nào?
13. Vì sao `freeToSell` nên dùng Integer trong wire DTO khi cần phát hiện missing?
14. HTTP 404 của Inventory có nghĩa giống HTTP 404 của Payment không?
15. Nếu Payment POST timeout, có thể kết luận payment failed không?
16. Idempotency key nên được tạo lại mỗi retry không?
17. Vì sao global retry=3 có thể nguy hiểm khi có 3 retry layers?
18. Circuit breaker toàn ứng dụng có thể chặn nhầm upstream thế nào?
19. Bulkhead khác rate limiter ở đâu?
20. Request timeout per page có thay overall checkout deadline không?
21. Vì sao tải file lớn không nên trả byte[] từ general utility?
22. GET page rỗng có luôn nghĩa pagination EOF không?
23. Một bearer token defaultHeader của Alice dùng chung cho Bob có rủi ro gì?
24. Base URL configured có tự chống SSRF nếu vẫn nhận absolute URI không?
25. Vì sao Reactor Context/ThreadLocal cần được xem xét khi dùng WebClient?
26. RestClient và WebClient nên được dùng đồng thời khi nào?
27. Client factory chung có thể xử lý những concerns nào?
28. Error mapper chung có nên quyết định payment decline không?
29. Fallback stock=0 khi HTTP 503 sai ở điểm nào?
30. Cache key URL-only có thể gây cross-tenant leak ra sao?
31. Chỉ test status 200 có chứng minh integration đúng contract không?
32. Architecture tests nên cấm những dependency directions nào?
33. Generated OpenAPI client có thay thế domain port không?
34. Characterization tests có ích thế nào trước khi refactor?
35. Vì sao không nên shadow-call một POST charge?
36. Refactor theo từng operation có lợi ích gì so với big bang rewrite?
37. Khi nào generic gateway nhận arbitrary HTTP methods thực sự hợp lý?
38. Một physical HTTP/2 connection có thể có bao nhiêu concurrent operations?
39. Khi nào nên dùng token/session vault thay vì một CookieManager singleton?
40. Làm sao đo “blast radius” khi đổi một contract downstream?

## 30. Tài liệu và API tham khảo

- **Java SE 21 HttpClient:** [Oracle Javadoc — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html), [HttpRequest](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.html), [HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html). Tách shared engine khỏi request-specific identity, status/body contract.
- **Spring Framework 6.1 RestClient:** [REST clients reference](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) và [RestClient Javadoc](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/client/RestClient.html). Tham khảo builder, retrieve, exchange, converters, generic response types.
- **Spring WebClient:** [Reference](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html), [WebClient Javadoc 6.1](https://docs.spring.io/spring-framework/docs/6.1.0/javadoc-api/org/springframework/web/reactive/function/client/WebClient.html). Reactor publishers, connector, codec/cancellation.
- **Spring Boot 3.3:** [Spring Boot 3.3 reference](https://docs.spring.io/spring-boot/3.3/reference/index.html), cấu hình RestClient.Builder, WebClient.Builder, configuration properties và observability.
- **Apache HttpClient 5:** [HttpComponents](https://hc.apache.org/httpcomponents-client-5.5.x/index.html), connection manager, request execution context, cookie stores và timeout semantics; kiểm version thực tế trong dependency tree.
- **Resilience4j:** [Guide](https://resilience4j.readme.io/), circuit breaker, retry, rate limiter và bulkhead patterns; chọn policy theo operation.
- **HTTP standards:** [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110) về HTTP methods/status/idempotency; [RFC 9111](https://www.rfc-editor.org/rfc/rfc9111) về cache semantics; [RFC 8288](https://www.rfc-editor.org/rfc/rfc8288) về Link next và pagination.
- **RFC 9457:** [Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), định dạng lỗi HTTP có cấu trúc; không mặc định mọi vendor áp dụng.
- **Domain patterns:** Ports and Adapters / Hexagonal Architecture, Domain-Driven Design anti-corruption layer, Strangler Fig migration, Saga và transactional outbox patterns. Đây là định hướng thiết kế; lựa chọn mức trừu tượng phải phù hợp quy mô hệ thống.

**Giới hạn áp dụng:** Code trong bài mang tính giảng dạy cho Java 21, Spring Framework 6.1 và Spring Boot 3.3; cần bổ sung packages/imports/DTOs/exceptions và xác minh connector, timeout, TLS, retry, JSON contract, quota trong runtime của dự án. Đây là nội dung kiến thức STEP 4; Content QA/refactor chuyên môn ở STEP 6 được thực hiện riêng.

**Ghi nhớ:** Tránh biến tầng tích hợp thành một tiện ích có quyền gọi mọi URL, áp mọi retry, parse mọi envelope và quyết định mọi fallback. **Cố định ranh giới ở typed application/domain port và adapter theo upstream capability**, còn tái sử dụng các phần transport thuần kỹ thuật: TLS defaults, pooling, trace, metrics, codecs và retry primitives. Inventory, Pricing và Payment phải giữ **identity, HTTP contract, lỗi, timeout, idempotency và circuit breaker policies riêng**. Một thiết kế tốt cho phép đổi HTTP engine hoặc schema của một đối tác mà không buộc business code và các adapters khác thay đổi; đồng thời tránh credential leakage, retry storm, silent fallback và double side effects.
