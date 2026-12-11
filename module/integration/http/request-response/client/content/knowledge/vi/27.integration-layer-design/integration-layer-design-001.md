# Tách cấu hình transport, client giao tiếp và điều phối nghiệp vụ

## 1. Bài toán: một service làm cả kết nối HTTP lẫn quyết định nghiệp vụ

Trong chương **Thiết kế tầng tích hợp** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, nội dung học tập tập trung thiết kế HTTP client tin cậy cho ứng dụng tích hợp: URI, header, method, response, xác thực, timeout, retry, connection pooling và kiểm thử lỗi mạng bất thường.

Một ứng dụng Checkout phải lấy thông tin sản phẩm từ Catalog, nhận báo giá từ Shipping, rồi gọi Billing để xử lý thanh toán. Phiên bản đầu dễ dồn tất cả công việc vào một method:

~~~java
public CheckoutReceipt checkout(CheckoutCommand command) {
    // Tạo HttpClient mới.
    // Nối URL Catalog/Shipping/Billing.
    // Tự lấy access token và viết Authorization header.
    // Parse HTTP 200/400/409/429/503.
    // Retry các lỗi mạng ngay trong vòng while.
    // Tính tiền, quyết định có tạo order, cập nhật database.
    // Trả ResponseEntity cho caller.
    // ...
}
~~~

Khi đó, một thay đổi TLS/proxy làm Checkout phải sửa; upstream đổi JSON response khiến logic tính tiền thay đổi; một lỗi timeout Billing có thể bị retry như một GET an toàn dù payment thực tế đã được tạo.

**Ba nhóm trách nhiệm cần tách:**

1. **Transport configuration**: tạo và quản lý HTTP client/connector, TLS, proxy, pool, connect/read timeout, redirect và resources.
2. **Client giao tiếp upstream (HTTP adapter)**: biết endpoints, method, URI template, headers, request/response DTO, HTTP status và lỗi của từng nhà cung cấp.
3. **Điều phối nghiệp vụ (application orchestration)**: quyết định gọi ai, theo thứ tự nào, kết hợp kết quả, dùng deadline và idempotency, xử lý partial failure/saga và trả domain outcome.

Tách trách nhiệm không nhất thiết phải tạo nhiều microservices hoặc nhiều module build. Nó có thể được thực hiện trong một ứng dụng Spring hoặc Java thuần với interfaces, constructors và quy tắc dependency rõ.

### 1.1. Kết quả học tập

Người học có thể:

- Xác định ai sở hữu transport, HTTP protocol, domain ports và business workflow.
- Cấu hình clients theo upstream với TLS, pool, credentials và timeout rõ ràng.
- Chuyển DTO của vendor thành data/domain errors có kiểu, không làm domain import HTTP classes.
- Phân bổ retry/bulkhead/deadline ở đúng tầng, tránh nhân đôi attempts hoặc lặp side effects.
- Dùng Spring RestClient/WebClient và JDK HttpClient mà không trộn HTTP setup vào use case.
- Test orchestration bằng fake ports, test adapter với HTTP server giả và test transport thật với lỗi mạng.
- Kiểm soát N+1/fan-out, authorization scope và logs/metrics trong tầng tích hợp.
- Thiết kế lifecycle/shutdown và cập nhật cấu hình an toàn khi upstream thay đổi.

### 1.2. Một câu hỏi nhanh

Khi Billing trả HTTP 409, ai hiểu đó là “payment đã tồn tại”? Khi proxy đổi, ai sửa cấu hình? Khi retry một POST đã gửi body nhưng bị timeout, ai quyết định có thể lặp lại? Nếu chỉ có một class trả lời cả ba câu, ranh giới đang chưa rõ.

## 2. Kiến trúc logic và hướng phụ thuộc

~~~mermaid
flowchart TB
    ENTRY["Controller / Message Consumer"] --> USE["CheckoutUseCase — orchestration"]
    USE --> CPORT["CatalogPort"]
    USE --> SPORT["ShippingPort"]
    USE --> BPORT["BillingPort"]
    CPORT --> CAD["CatalogHttpAdapter"]
    SPORT --> SAD["ShippingHttpAdapter"]
    BPORT --> BAD["BillingHttpAdapter"]
    CAD --> CC["Catalog RestClient"]
    SAD --> SC["Shipping WebClient"]
    BAD --> BC["Billing RestClient"]
    CC --> TC["Transport configuration"]
    SC --> TC
    BC --> TC
    TC --> OUT["Upstream HTTPS endpoints"]
    SEC["Credential provider / secrets"] -.-> CAD
    SEC -.-> BAD
    O11Y["Tracing, metrics, redaction"] -.-> TC
    O11Y -.-> CAD
    O11Y -.-> SAD
    O11Y -.-> BAD
~~~

Sơ đồ biểu diễn sự phụ thuộc **logic** chứ không nhất thiết cả ba clients dùng chung một pool. Trong production, Catalog/Billing có thể dùng TLS contexts, token sources hoặc network routes khác nhau. Một upstream có thể có nhiều adapters dùng cùng transport.

### 2.1. Ma trận trách nhiệm

| Tầng | Chịu trách nhiệm | Tránh làm |
| --- | --- | --- |
| Transport | TLS, proxy, connections, executor, pooling, connect timeout, redirects | Quy tắc xác nhận thanh toán |
| HTTP adapter | Endpoint, URI, headers, DTO, HTTP status, error mapping | Tự quyết định tất cả retry của workflow |
| Application orchestration | Thứ tự calls, deadline, required/optional dependencies, idempotency, saga, result | Tạo TCP client, xử lý `HttpHeaders` thủ công |
| Domain/ports | Ngữ nghĩa nghiệp vụ, typed ports/errors | Import `WebClientResponseException` |
| Cross-cutting infrastructure | Tokens, secrets, tracing/metrics, bulkheads | Tự đưa ra quyết định domain ngoài policy |

### 2.2. Hướng dependency

~~~text
application use case ---> domain/application ports
HTTP adapter -----------> port interface (implements)
HTTP adapter -----------> HTTP library / transport
Spring configuration ---> tạo và wire transport + adapters + use case
~~~

Đây là một biến thể ports-and-adapters/hexagonal architecture. Mục tiêu không phải “interface hóa mọi method”, mà là ngăn chính sách nghiệp vụ phụ thuộc những chi tiết hay thay đổi như RestClient, URI và HTTP status của vendor.

### 2.3. Một endpoint HTTP không đồng nghĩa một port

Port nên phản ánh **năng lực ứng dụng cần**: `CatalogPort.loadProduct(ProductId)`, `ShippingPort.quote(...)`, `BillingPort.createPayment(...)`. Một HTTP adapter có thể gọi nhiều endpoints để thực thi một năng lực, miễn lifecycle/timeout/fan-out được kiểm soát.

## 3. Phân loại thay đổi để đặt code đúng lớp

| Điều thay đổi | Lớp hợp lý |
| --- | --- |
| Base URL staging/prod đổi | Configuration |
| Thay trust store/mTLS certificate | Transport/secret infrastructure |
| Proxy, HTTP2, keep-alive, pool max | Transport |
| Vendor đổi `GET /v1/products/{id}` thành `/v2/...` | HTTP adapter |
| Vendor rename `price_cents` | DTO/mapper tại adapter |
| Vendor trả 429 và Retry-After | HTTP adapter parse + shared retry policy |
| Phí ship không lấy được, có cho checkout tiếp? | Application orchestration |
| Payment cần idempotency key dựa trên order | Domain/application workflow + adapter header |
| Thay cách xác định thuế | Domain |
| Public API phải trả 422 thay vì 409 | Controller/API error mapper |
| Thêm trace ID và metrics cho upstream | Cross-cutting instrumentation |
| Tách quyền tenant A/B | Authentication/authorization, adapter credential scope |

### 3.1. Ví dụ HTTP 404

Catalog adapter nhận `404 Not Found` từ vendor và chuyển thành `ProductNotFound(productId)`. CheckoutUseCase quyết định phải dừng, còn public API controller trả status theo **contract của ứng dụng**. Không mặc định chuyển nguyên HTTP 404 của vendor ra public API vì hai hợp đồng có thể khác nhau.

### 3.2. Ví dụ timeout Billing

HTTP adapter phân biệt connect timeout, response timeout, transport reset và status 503. Nhưng application use case biết payment POST đã có idempotency key nào và remote outcome có thể không xác định. **Không retry POST chỉ vì HTTP adapter thấy IOException**, và không coi timeout là chắc chắn thanh toán thất bại.

### 3.3. Ví dụ token hết hạn

Credential provider biết cache/refresh token; adapter biết chèn Authorization và phát hiện 401; application policy quyết định có được replay operation sau re-auth không. Mỗi tầng có một phần trách nhiệm. Tránh interceptor tự đăng nhập lại vô hạn cho mọi request, đặc biệt những method gây side effects.

## 4. Anti-pattern: “God HTTP Service” và trừu tượng hóa giả

~~~java
@Service
public final class CheckoutService {
    public Receipt checkout(String orderId) {
        // 1. new HttpClient ngay trong request.
        // 2. Ghép URL bằng string + orderId.
        // 3. Lấy token, thêm header.
        // 4. Deserialize JSON từ Catalog/Shipping/Billing.
        // 5. Retry mọi exception trong một vòng while.
        // 6. Quyết định trạng thái đơn hàng.
        // 7. Trả public ResponseEntity.
        return null;
    }
}
~~~

Vấn đề: mỗi thay đổi có thể buộc sửa cùng class, test nghiệp vụ phải mock HTTP sâu, lỗi liên kết với vendor lan sang domain, connection pool bị churn, và retry có nguy cơ tạo duplicate payments.

### 4.1. Đổi tên file không phải tách trách nhiệm

Ba classes tên `TransportService`, `IntegrationService` và `CheckoutService` vẫn không giúp gì nếu tất cả dùng global mutable URL/token, tự phát request và xử lý cùng business rules. Tách đúng phải thể hiện ở **API surface**, dependency direction, ownership và tests.

### 4.2. Generic request API không nên rò lên use case

~~~java
// Không phù hợp cho application use case:
Object invoke(String url, String method, Object body);
Map<String, Object> request(String path, Map<String, String> headers);
~~~

Một generic HTTP helper có thể hữu ích dưới adapter, nhưng nếu CheckoutUseCase phải tự cast Map và đọc vendor error code thì chưa có ranh giới protocol. Tầng nghiệp vụ cần typed contracts và ngữ nghĩa rõ.

### 4.3. Không coi nhiều layer là mục tiêu tự thân

Một ứng dụng gọi một service với một endpoint có thể chỉ cần một adapter nhỏ. Đừng ép toàn bộ port/factory/mapper/repository/registry/service hierarchy nếu không có lý do đổi vendor, bảo mật, kiểm thử hoặc ownership. **Ít lớp nhưng rõ trách nhiệm** tốt hơn nhiều lớp chỉ chuyển tiếp method.

## 5. Transport configuration: thiết lập cách giao tiếp qua mạng

Transport quyết định **cách bytes đi qua mạng**, không quyết định “nên tạo invoice hay không”.

Những trách nhiệm chính:

1. Chọn HTTP stack: JDK HttpClient, Apache HC5, Reactor Netty, Jetty, OkHttp.
2. TLS validation, trust material, client certificates/mTLS, certificate rotation.
3. Proxy, network route, egress allowlist và redirects.
4. Connection pool, HTTP/1.1 keep-alive, HTTP/2 multiplexing, idle/TTL eviction.
5. Connect, pool-acquire và response/read timeouts theo từng implementation.
6. Executor/event loops/schedulers và lifecycle shutdown.
7. Cookie jar hoặc HTTP response cache nếu hợp đồng cần và đúng security scope.
8. Transport diagnostics và instrumentation được redact.
9. Resource ownership: socket, streams, pooled buffers, file handles.
10. Sự tách biệt per-upstream khi TLS/credential/pool khác nhau.

### 5.1. Client scope hợp lý

| Tình huống | Lựa chọn |
| --- | --- |
| Stateless JSON API cùng host/TLS/timeout | Reusable client/connector theo dependency |
| Nhiều endpoints cùng service | Có thể chung transport và tách adapters theo năng lực |
| Hai vendors có mTLS cert khác nhau | Tách TLS context/transport |
| Nhiều users với session cookies | Tách cookie state theo user, dù transport có thể share có kiểm soát |
| Background bulk download và interactive API | Cân nhắc separate pools/bulkheads để không starve |
| API có retry/timeout/quota khác biệt | Tách policy profile theo operation/dependency |

Một singleton toàn JVM không phải chuẩn bất biến; per-request HttpClient cũng thường là sai. Chia sẻ theo **trust/configuration boundary** và quản lý lifecycle rõ.

### 5.2. Transport timeout khác operation deadline

| Loại | Ý nghĩa |
| --- | --- |
| Connect timeout | Chỉ áp khi tạo kết nối mới, không nhất thiết khi reuse connection |
| Pool acquire timeout | Giới hạn chờ lease từ pool |
| Response timeout | Phụ thuộc thư viện: chờ response/headers/first byte |
| Read-idle timeout | Phát hiện upstream ngưng gửi bytes |
| Per-attempt timeout | Giới hạn một HTTP attempt |
| Logical operation deadline | Tổng list call, subcalls, retries, backoff, parse và orchestration |

Ví dụ trong JDK HttpClient, `connectTimeout` không có tác dụng trên pooled connection vốn đã tồn tại. Và khi `BodyHandlers.ofInputStream()` trả response sau headers, việc đọc stream phía caller có lifecycle riêng: **đừng cho rằng request timeout tự bảo vệ mọi bước xử lý file sau đó**.

## 6. HTTP adapter: dịch giao thức vendor sang hợp đồng nội bộ

Một HTTP adapter sở hữu:

- Endpoint paths, HTTP method, URI template và encoding.
- Query/headers như Accept, Content-Type, API version, If-None-Match.
- DTO request/response của vendor và mapping schema vào domain.
- Parsing HTTP status, error body có giới hạn và vendor-specific codes.
- Gắn credential đúng origin/scope qua một provider đã được kiểm soát.
- Quản lý body stream và release response ở success/error/cancel.
- Xử lý protocol detail như pagination cursors, Retry-After, ETag và idempotency header.
- Dependency metrics/traces không lộ secret.
- Contract tests để bắt thay đổi của upstream.

### 6.1. API nội bộ có kiểu thay vì generic invoke

Tốt:

~~~java
Product findProduct(ProductId productId);
ShippingQuote quoteShipping(ShippingRequest request);
PaymentOutcome createPayment(
        PaymentCommand command, IdempotencyKey idempotencyKey);
~~~

Không nên lộ generic HTTP API lên use case:

~~~java
ResponseEntity<JsonNode> get(
        String arbitraryUrl, HttpHeaders vendorHeaders);
Object invoke(String method, String path, Object requestBody);
~~~

Một generic helper có thể tồn tại bên trong infrastructure, nhưng CheckoutUseCase không nên cast `Map` hoặc kiểm vendor error codes.

### 6.2. DTO vendor khác domain model

~~~text
VendorProductResponse:
  sku = "SKU-17"
  price_minor = 125000
  currency_code = "VND"
        |
        | validate + map
        v
Product(ProductId, Money)
        |
        v
CheckoutUseCase
~~~

Tầng adapter kiểm currency hợp lệ, amount không âm, nullability, encoding, field limits. Nếu vendor đổi `price_minor` thành `price_cents`, chỉ adapter/mapper cần thay, không phải toàn bộ business flow. Không tự nghĩ mọi money unit là cent: VND và các currency có quy tắc minor units khác nhau.

### 6.3. ResponseEntity, ClientResponse chỉ là infrastructure type

Spring `ResponseEntity`, `ClientResponse`, `WebClientResponseException` và JDK `HttpResponse` hữu ích trong adapter, nhưng không phải API của domain. Nếu use case gọi `response.getStatusCode() == 404` để biết sản phẩm không tồn tại, protocol đã rò qua ranh giới.

## 7. Điều phối nghiệp vụ: chọn thứ tự, policy và kết quả

Application orchestration biết **người dùng muốn làm gì**. Chẳng hạn khi checkout:

1. Validate command, authenticated principal và idempotency.
2. Lấy thông tin Catalog cho sản phẩm được yêu cầu.
3. Xin Shipping quote, xác minh currency và thời hạn báo giá.
4. Tính tổng tiền theo business rules.
5. Ghi trạng thái order phù hợp với transaction boundary.
6. Gọi Billing với một idempotency key ổn định.
7. Nếu Billing trả outcome unknown do network timeout, ghi pending/reconciliation thay vì tạo payment mới.
8. Trả CheckoutReceipt hoặc business failure có kiểu.

Adapter chỉ giúp thực hiện các calls. Transport chỉ giúp gửi/nhận bytes. **Không tầng nào nên lén quyết định một payment đã thành công chỉ vì HTTP status 200** nếu response body/business contract không xác nhận.

### 7.1. Required và optional dependencies

| Tình huống | Policy có thể hợp lệ | Chủ sở hữu quyết định |
| --- | --- | --- |
| Preview shipping estimate lỗi | Trả “tạm chưa có giá” với partial indicator | Use case |
| Submit checkout cần tổng chính xác | Dừng, không tự đặt phí ship 0 | Use case |
| Catalog không có product | Trả business not found | Adapter map, use case quyết định |
| Billing HTTP 409 duplicate idempotency | Đối soát payment theo key | Use case + Billing contract |
| Billing network timeout sau POST | Unknown outcome, reconcile | Use case |
| Product image unavailable | Có thể dùng placeholder | Use case/UI contract |
| 429 từ Shipping | Hạn mức/Retry-After | Adapter parse + operation policy |

### 7.2. Không dùng catch-all để “tăng availability”

~~~java
try {
    return billing.createPayment(command, key);
} catch (Exception ignored) {
    return PaymentOutcome.SUCCESS;
}
~~~

Đây là lỗi nghiêm trọng: exception có thể do network, schema lỗi, security hoặc bug. Nếu nghiệp vụ cho phép best effort, phải trả một trạng thái rõ `UNKNOWN/PENDING` với telemetry và reconciliation, không giả SUCCESS.

## 8. Application ports và domain types: ví dụ tối giản

Định nghĩa các types độc lập HTTP/Spring:

~~~java
import java.util.Currency;

public record ProductId(String value) {
    public ProductId {
        if (value == null ||
                !value.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Bad ProductId");
        }
    }
}

public record Money(long minorUnits, Currency currency) {
    public Money {
        if (minorUnits < 0 || currency == null) {
            throw new IllegalArgumentException("Invalid money");
        }
    }
}

public record Product(ProductId id, Money unitPrice) {}
public record ShippingQuote(Money charge, String quoteId) {}
public record CheckoutCommand(
        ProductId productId, int quantity, String addressId) {}
public record CheckoutReceipt(
        String orderId, String paymentStatus) {}
~~~

Một port là dependency của use case:

~~~java
public interface CatalogPort {
    Product getProduct(ProductId id);
}

public interface ShippingPort {
    ShippingQuote quote(
            ProductId id, int quantity, String addressId);
}

public interface PaymentPort {
    PaymentOutcome authorize(
            String orderId,
            Money amount,
            String idempotencyKey);
}

public record PaymentOutcome(
        String paymentId, String status) {}
~~~

Đối với code production, có thể dùng enum cho payment status và validation chặt hơn, như các statuses `AUTHORIZED`, `DECLINED`, `UNKNOWN`. Các snippets biểu diễn nhiều top-level types để dễ đọc; Java yêu cầu đặt public top-level declarations trong files tương ứng khi biên dịch.

### 8.1. Model lỗi tách biệt HTTP và business

~~~java
public enum DependencyProblem {
    NOT_FOUND,
    UNAUTHORIZED,
    FORBIDDEN,
    RATE_LIMITED,
    TEMPORARY_UNAVAILABLE,
    NETWORK_FAILURE,
    INVALID_RESPONSE,
    UNKNOWN_REMOTE_OUTCOME
}

public final class RemoteDependencyException
        extends RuntimeException {
    private final String dependency;
    private final DependencyProblem problem;

    public RemoteDependencyException(
            String dependency,
            DependencyProblem problem) {
        super(dependency + " failed: " + problem);
        this.dependency = dependency;
        this.problem = problem;
    }

    public String dependency() { return dependency; }
    public DependencyProblem problem() { return problem; }
}
~~~

Đây là lỗi **cấp adapter/application boundary**, không thay mọi domain errors. `NOT_FOUND` của Catalog có thể được map sang `ProductNotFound`; `NETWORK_FAILURE` có thể được orchestration trả `ServiceTemporarilyUnavailable`. Không đưa raw URL, token, cookies, full response body hoặc stack trace nhạy cảm vào public exception messages.

### 8.2. Typed result hay exception?

Cả hai có thể phù hợp:

- **Exceptions có kiểu** cho transport/contract failures, không mong đợi trong flow thông thường.
- **Domain result/enum** cho kết quả nghiệp vụ như thanh toán bị từ chối hoặc sản phẩm hết hàng.
- **Outcome UNKNOWN** cho POST có kết quả từ xa không rõ, cần reconciliation.

Không sử dụng `null` cho cả “không tìm thấy”, “không có quyền”, “timeout” và “chưa có kết quả”.

## 9. Cấu hình bên ngoài: URI, timeout, quota và secrets

Một triển khai Spring Boot có thể dùng cấu hình riêng theo upstream, thay vì một biến toàn cục `HTTP_TIMEOUT` cho mọi dependency.

~~~yaml
integration:
  catalog:
    base-url: https://catalog.partner.example
    connect-timeout: 3s
    request-timeout: 2s
    max-response-bytes: 65536
  shipping:
    base-url: https://shipping.partner.example
    connect-timeout: 3s
    response-timeout: 4s
    max-in-memory-bytes: 262144
  billing:
    base-url: https://billing.partner.example
    connect-timeout: 3s
    request-timeout: 5s
    max-response-bytes: 65536
~~~

Đây là **schema của ứng dụng**, không phải những property names mặc định của Spring Boot. Cần định nghĩa class binding, validate value và tạo clients từ cấu hình này.

### 9.1. ConfigurationProperties và validation

~~~java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.catalog")
public record CatalogProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration requestTimeout,
        int maxResponseBytes) {

    public CatalogProperties {
        if (baseUrl == null ||
                !"https".equalsIgnoreCase(baseUrl.getScheme())
                || baseUrl.getHost() == null
                || connectTimeout == null
                || connectTimeout.isZero()
                || connectTimeout.isNegative()
                || requestTimeout == null
                || requestTimeout.isZero()
                || requestTimeout.isNegative()
                || maxResponseBytes < 1) {
            throw new IllegalArgumentException(
                    "Invalid Catalog configuration");
        }
    }
}
~~~

Trong application dùng Spring Boot, đăng ký `@ConfigurationPropertiesScan` ở entrypoint hoặc `@EnableConfigurationProperties(CatalogProperties.class)` tại configuration. Value được kiểm **fail fast lúc startup** để không khởi động với URL HTTP hoặc timeout âm.

### 9.2. Base URL không được coi là SSRF policy

`baseUrl` giúp loại bỏ hardcoded URL, nhưng nếu application chấp nhận absolute URI từ user input, request có thể đi ra một host khác. Adapter nên tự dựng đường dẫn từ ID đã validate, không cung cấp phương thức `get(String arbitraryUrl)` cho mọi caller. Chặn redirects/egress ngoài allowlist ở nơi phù hợp.

### 9.3. Credentials khác cấu hình không nhạy cảm

Không lưu API key, token, keystore password dạng plaintext trong YAML được commit. Dùng secret provider, environment injection phù hợp với threat model, hoặc workload identity. Credential rotation là lifecycle riêng; token/signed headers nên được chọn cho từng request hoặc phiên được quản lý, không cache một Bearer token vĩnh viễn từ lúc startup.

### 9.4. Quota không chỉ là timeout

Config có thể thêm `maxConcurrentRequests`, `requestsPerSecond`, `maxRetryAttempts` và `maxInFlightBytes`. Những policy này nên có defaults theo dependency và cho operation override **trong giới hạn an toàn**, không để caller tùy ý tăng vô hạn.

## 10. Spring: composition root tạo JDK transport và RestClient

Ví dụ sau dùng Spring Framework 6.1+ và Java 21 để minh họa lifecycle. Spring `RestClient.Builder.requestFactory(...)` chọn transport cụ thể, thay vì phụ thuộc lựa chọn tự động từ classpath.

~~~java
import java.net.http.HttpClient;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(CatalogProperties.class)
public class PartnerClientConfiguration {

    @Bean(destroyMethod = "close")
    public HttpClient catalogTransport(CatalogProperties props) {
        return HttpClient.newBuilder()
                .connectTimeout(props.connectTimeout())
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean("catalogRestClient")
    public RestClient catalogRestClient(
            @Qualifier("catalogTransport") HttpClient transport,
            CatalogProperties props) {

        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(transport);

        factory.setReadTimeout(props.requestTimeout());

        return RestClient.builder()
                .baseUrl(props.baseUrl().toString())
                .requestFactory(factory)
                .defaultHeader("Accept", "application/json")
                .build();
    }
}
~~~

**Version notes quan trọng:**

- Java 21 `HttpClient` có lifecycle methods `close/shutdown`; với Java 17 không dùng `@Bean(destroyMethod="close")` như trên mà chưa kiểm JDK API. Có thể tách lifecycle config theo JDK version.
- `JdkClientHttpRequestFactory.setReadTimeout` của Spring có semantics theo factory/JDK; kiểm Javadoc version cụ thể, đừng coi đó là overall deadline của Checkout.
- RestClient được build một lần, có thể dùng nhiều requests đồng thời. Không gọi `new RestClient.Builder` ở mọi request hoặc đóng underlying HttpClient sau mỗi call.
- Cấu hình Bearer token nên ở credential provider/interceptor phù hợp với từng request và security context; ví dụ trên cố ý không hardcode token.
- Nếu cần certificate pinning, custom SSL context/mTLS, proxy hoặc observability, cấu hình transport/adapter rõ và kiểm đúng library version.

### 10.1. Tại sao chỉ một transport bean cho Catalog?

Catalog có một trust boundary, fixed base URL và timeout profile. Nếu Billing yêu cầu mTLS và deadline khác, nên có `billingTransport` riêng, không tự dùng chung `catalogTransport` chỉ vì cả hai là HTTPS.

### 10.2. Spring Boot và mặc định connector

Spring Boot và Spring Framework có thể chọn underlying client dựa vào dependency trên classpath hoặc cấu hình Boot version. Để reproducible behavior (TLS, redirects, timeout), nên chọn request factory rõ hoặc xác minh runtime actual factory; không mặc định tất cả RestClient đều dùng JDK hoặc Apache.

### 10.3. Tên bean và injection

Khi có nhiều `RestClient` beans, dùng `@Qualifier("catalogRestClient")` hoặc custom qualifier. Không truyền nhầm Billing RestClient cho Catalog adapter; lỗi này vừa có thể gọi sai endpoint vừa làm rò auth headers.

## 11. CatalogHttpAdapter với Spring RestClient: kiểm status và map DTO

Ví dụ dưới đây thực thi `CatalogPort` bằng RestClient đã cấu hình ở mục 10. Upstream JSON giả định:

~~~http
GET /v1/products/SKU-17 HTTP/1.1
Host: catalog.partner.example
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{"sku":"SKU-17","price_minor":125000,"currency_code":"VND"}
~~~

### 11.1. Adapter code

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.Currency;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;

record CatalogProductDto(
        @JsonProperty("sku") String sku,
        @JsonProperty("price_minor") long priceMinor,
        @JsonProperty("currency_code") String currencyCode) {}

@Component
public final class CatalogHttpAdapter implements CatalogPort {
    private static final int MAX_BYTES = 64 * 1024;

    private final RestClient client;
    private final ObjectMapper json;

    public CatalogHttpAdapter(
            @Qualifier("catalogRestClient") RestClient client,
            ObjectMapper json) {
        this.client = client;
        this.json = json;
    }

    @Override
    public Product getProduct(ProductId id) {
        try {
            return client.get()
                    .uri("/v1/products/{id}", id.value())
                    .accept(MediaType.APPLICATION_JSON)
                    .exchange((request, response) -> {
                        int status = response.getStatusCode().value();

                        if (status == 404) {
                            throw failure(DependencyProblem.NOT_FOUND);
                        }
                        if (status == 401 || status == 403) {
                            throw failure(status == 401
                                    ? DependencyProblem.UNAUTHORIZED
                                    : DependencyProblem.FORBIDDEN);
                        }
                        if (status == 429) {
                            throw failure(DependencyProblem.RATE_LIMITED);
                        }
                        if (status >= 500) {
                            throw failure(
                                    DependencyProblem.TEMPORARY_UNAVAILABLE);
                        }
                        if (status != 200) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        MediaType type =
                                response.getHeaders().getContentType();
                        if (type == null ||
                                !MediaType.APPLICATION_JSON
                                        .isCompatibleWith(type)) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        // Giới hạn actual response bytes.
                        byte[] bytes = response.getBody()
                                .readNBytes(MAX_BYTES + 1);
                        if (bytes.length > MAX_BYTES) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        CatalogProductDto dto =
                                json.readValue(
                                        bytes, CatalogProductDto.class);

                        if (dto == null ||
                                !id.value().equals(dto.sku()) ||
                                dto.currencyCode() == null ||
                                dto.priceMinor() < 0) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }

                        try {
                            Currency currency = Currency.getInstance(
                                    dto.currencyCode());
                            return new Product(
                                    id,
                                    new Money(
                                            dto.priceMinor(), currency));
                        } catch (IllegalArgumentException badCurrency) {
                            throw failure(
                                    DependencyProblem.INVALID_RESPONSE);
                        }
                    });
        } catch (ResourceAccessException transportError) {
            throw failure(DependencyProblem.NETWORK_FAILURE);
        }
    }

    private static RemoteDependencyException failure(
            DependencyProblem problem) {
        return new RemoteDependencyException("catalog", problem);
    }
}
~~~

**Điểm đáng chú ý:**

- Trả `Product`, không trả `ResponseEntity` hoặc raw JSON.
- Dùng URI variable để encode product ID; product ID cũng đã validate tại domain boundary.
- `exchange()` cho caller tự kiểm 200/404/429/5xx. **Status handlers cấu hình cho `retrieve()` không áp dụng ở `exchange()`**.
- Khi nhận lỗi không cố deserialize một error page thành `CatalogProductDto`.
- Giới hạn bytes trong lúc đọc. Production còn phải giới hạn error body, headers và decompressed size theo contract.
- Kiểm response ID tương ứng ID được yêu cầu để tránh mapping dữ liệu khác identity.
- Không làm HTTP retry tại `getProduct`. Tầng policy quyết định retry cho operation này.
- Thời gian, DNS, TLS, proxy, client pool nằm trong cấu hình transport; adapter không tạo client mới.

### 11.2. Các giới hạn minh họa cần mở rộng

- `ResourceAccessException` đại diện một số I/O failures trong Spring; các runtime errors khác có thể đến từ message converters/interceptors. Không bắt mọi exception rồi gán NETWORK_FAILURE.
- Với response `gzip`, `Content-Length` có thể nói về compressed body. Giới hạn byte thực sau giải nén, test connector production.
- Java type `long priceMinor` không biểu diễn được “trường bị thiếu” khác 0 khi Jackson map primitive. Nếu contract bắt buộc, dùng `Long`/validation hoặc schema-aware deserializer.
- Chỉ validate `Currency.getInstance` chưa đủ: phải bảo đảm currency nằm trong tập business cho phép.
- Retry-After của 429/503 có thể cần giữ **metadata an toàn** trong exception, không log raw headers.
- Upstream redirects phải tắt/kiểm host, không tự dùng URL do vendor trả để truy cập host ngoài policy.

## 12. Orchestrator: điều phối bằng ports, không biết HTTP status

Use case cần các ports và một repository quản lý trạng thái đơn. Ví dụ minh họa:

~~~java
public interface CheckoutRepository {
    String getOrCreateOrderId(
            String authenticatedCustomerId,
            String clientOperationKey);
    void markAuthorized(String orderId, String paymentId);
    void markPendingReconciliation(String orderId);
}

public final class CheckoutUseCase {
    private final CatalogPort catalog;
    private final ShippingPort shipping;
    private final PaymentPort billing;
    private final CheckoutRepository orders;

    public CheckoutUseCase(
            CatalogPort catalog,
            ShippingPort shipping,
            PaymentPort billing,
            CheckoutRepository orders) {
        this.catalog = catalog;
        this.shipping = shipping;
        this.billing = billing;
        this.orders = orders;
    }

    public CheckoutReceipt execute(
            String authenticatedCustomerId,
            String clientOperationKey,
            CheckoutCommand command) {

        if (authenticatedCustomerId == null ||
                authenticatedCustomerId.isBlank() ||
                clientOperationKey == null ||
                clientOperationKey.isBlank() ||
                command.quantity() < 1 ||
                command.quantity() > 100) {
            throw new IllegalArgumentException(
                    "Invalid checkout command");
        }

        // Các ports che giấu HTTP/JSON vendor specifics.
        Product product = catalog.getProduct(
                command.productId());
        ShippingQuote quote = shipping.quote(
                command.productId(),
                command.quantity(),
                command.addressId());

        if (!product.unitPrice().currency()
                .equals(quote.charge().currency())) {
            throw new IllegalStateException(
                    "Currency mismatch");
        }

        long items = Math.multiplyExact(
                product.unitPrice().minorUnits(),
                command.quantity());
        long totalMinor = Math.addExact(
                items, quote.charge().minorUnits());

        Money amount = new Money(
                totalMinor, product.unitPrice().currency());

        // Đây phải là một thao tác idempotent ở repository.
        String orderId = orders.getOrCreateOrderId(
                authenticatedCustomerId, clientOperationKey);

        // Một key ổn định theo logical order.
        // Production dùng hệ thống tạo/ghi key chống collisions.
        String paymentKey = "authorize:" + orderId;

        try {
            PaymentOutcome outcome = billing.authorize(
                    orderId, amount, paymentKey);

            if ("AUTHORIZED".equals(outcome.status())) {
                orders.markAuthorized(
                        orderId, outcome.paymentId());
                return new CheckoutReceipt(
                        orderId, "AUTHORIZED");
            }
            if ("UNKNOWN".equals(outcome.status())) {
                orders.markPendingReconciliation(orderId);
                return new CheckoutReceipt(
                        orderId, "PENDING_RECONCILIATION");
            }

            // DECLINED/FAILED phải được map theo domain contract.
            return new CheckoutReceipt(orderId, "DECLINED");
        } catch (RemoteDependencyException error) {
            if (error.problem() ==
                    DependencyProblem.UNKNOWN_REMOTE_OUTCOME) {
                orders.markPendingReconciliation(orderId);
                return new CheckoutReceipt(
                        orderId, "PENDING_RECONCILIATION");
            }
            throw error;
        }
    }
}
~~~

### 12.1. Vì sao retry Billing không nằm trong catch?

Nếu Billing nhận POST và tạo authorization nhưng response bị mất, một attempt mới với key khác có thể tạo payment trùng. Orchestrator phải ghi **idempotency key** và có khả năng truy vấn/reconcile trạng thái remote; việc retry chỉ an toàn nếu Billing contract đảm bảo idempotent theo key. Network exception không chứng minh transaction phía bên kia đã rollback.

### 12.2. Đây chưa phải saga production hoàn chỉnh

Ví dụ chưa có transaction outbox, concurrency locks, state transitions đầy đủ, chống double spending hoặc xử lý crash sau remote success nhưng trước `orders.markAuthorized`. Ở production:

1. Khóa/định danh logical operation và lưu idempotency key bền vững.
2. Phân tách local DB transaction khỏi network I/O.
3. Ghi trạng thái PENDING trước external side effect khi cần.
4. Truy vấn Billing bằng key để reconcile nếu outcome unknown.
5. Dùng state machine chặn double authorize hoặc “đơn đã trả tiền” bị ghi đè.
6. Có retry job được kiểm soát cùng quyền truy cập và audit.
7. Nếu cần compensation, mô hình refund/cancel và eventual consistency, không giả distributed transaction.

Những quyết định này thuộc use case/application domain, **không thuộc connection pool hoặc RestClient interceptor**.

## 13. Error taxonomy: các lỗi giống HTTP nhưng không cùng ý nghĩa

Một tầng tích hợp bền vững cần giữ nguyên mức độ chắc chắn và khả năng retry.

| Nguồn | Ví dụ | Adapter mapping | Use case thường làm gì |
| --- | --- | --- | --- |
| HTTP 404 Catalog | Không có SKU | NOT_FOUND/ProductMissing | Dừng checkout |
| HTTP 404 Billing | Payment ID không tồn tại | Billing-specific result | Có thể reconcile bằng order key |
| HTTP 401 | Token sai/hết hạn | UNAUTHORIZED | Re-auth có giới hạn nếu được phép |
| HTTP 403 | Không có quyền | FORBIDDEN | Không retry mù |
| HTTP 409 | Resource conflict | Domain/vendor conflict | Đối soát operation |
| HTTP 422 | Dữ liệu bị từ chối | Validation failure | Báo caller sửa request |
| HTTP 429 | Rate limit | RATE_LIMITED + sanitized Retry-After | Budget-aware wait/retry |
| HTTP 503 | Upstream unavailable | TEMPORARY_UNAVAILABLE | Retry read/idempotent có giới hạn |
| TCP connect timeout | Chưa gửi request tới app server thành công | NETWORK_FAILURE | Có thể retry read |
| Read timeout sau POST body | Outcome remote unknown | UNKNOWN_REMOTE_OUTCOME | Reconcile/avoid duplicate |
| TLS certificate mismatch | Không trust origin | Security/transport failure | Không tắt verification |
| JSON/schema sai | HTTP 200 nhưng body không hợp contract | INVALID_RESPONSE | Fail/alert, không dùng data |
| Local deadline exceeded | Operation hết thời gian | CANCELLED/DEADLINE_EXCEEDED | Ngừng subcalls và report |

### 13.1. Phân loại retryable không chỉ dựa vào lỗi

`NETWORK_FAILURE` ở GET Catalog có thể retry, nhưng `NETWORK_FAILURE` sau POST Billing có thể có remote outcome unknown. Vì vậy một flag `retryable=true` chung cho mọi operation là quá đơn giản. Quyết định cần xét method semantics, body replayability, idempotency key, stage, deadline và retry policy.

### 13.2. Đừng lan nguyên lỗi vendor ra public API

Vendor có thể trả:

~~~json
{
  "code":"BILLING_DUPLICATE_778",
  "message":"Duplicate payment against internal provider id 91627"
}
~~~

Public API không nên trả nguyên response chứa thông tin nhà cung cấp hoặc định danh nội bộ. Adapter chuyển sang domain error metadata an toàn; controller mapping trả mã lỗi của hệ thống mình, correlation ID và hướng dẫn phù hợp.

### 13.3. Error body cũng là input không tin cậy

Không giả định 4xx/5xx luôn trả JSON đúng schema. Nó có thể là HTML error page, body lớn, binary hoặc empty. Chỉ đọc body lỗi có giới hạn, tránh log raw. Khi không parse được vendor code, vẫn giữ HTTP status/route template/dependency identifier theo metadata an toàn.

## 14. Ownership của timeout, retry, circuit breaker và idempotency

### 14.1. Ma trận chính sách

| Chính sách | Nơi cấu hình chính | Nơi đưa ra quyết định cuối |
| --- | --- | --- |
| Connect timeout | Transport | Không phụ thuộc use case |
| Pool acquire/idle | Transport pool | Infrastructure |
| Per-attempt response/read timeout | Transport/client adapter | Infrastructure theo operation profile |
| Total logical deadline | Application orchestration | Use case |
| Retry conditions | Resilience/dependency policy | Dựa trên operation semantics |
| Retry-After parse | Adapter | Policy quyết định delay |
| Idempotency key | Application/domain | Use case lưu và quản lý |
| Circuit breaker | Shared dependency infrastructure | Chính sách vận hành, không thay domain outcome |
| Bulkhead/rate limit | Dependency-scoped resilience | Infrastructure + quotas nghiệp vụ |
| Fallback/cached data | Application + cache policy | Use case/contract |
| Compensation/reconciliation | Application orchestration | Domain workflow |

### 14.2. Một logical operation có thể có nhiều attempts

~~~mermaid
sequenceDiagram
    participant U as CheckoutUseCase
    participant P as PaymentPort adapter
    participant H as HTTP transport
    participant B as Billing service
    U->>P: authorize(orderId, key)
    P->>H: POST /authorizations attempt 1
    H->>B: HTTP body sent
    Note over B,H: Response lost / network timeout
    H-->>P: IOException / unknown outcome
    P-->>U: UNKNOWN_REMOTE_OUTCOME
    U->>U: Persist PENDING_RECONCILIATION
    U->>P: lookupByIdempotencyKey(key) (separate safe operation)
    P->>B: GET/lookup endpoint
    B-->>P: Existing authorization found
    P-->>U: Authorized payment outcome
~~~

Ví dụ sơ đồ là một workflow có lookup endpoint được Billing hỗ trợ. Không tự thêm method `lookupByIdempotencyKey` khi vendor không có; nếu không có API đối soát, thiết kế manual reconciliation và policies phù hợp.

### 14.3. Retry ở nhiều tầng gây storm

Nếu API gateway retry 3 lần, RestClient interceptor retry 3, và use case retry 3 nữa, một logical operation có thể tạo tới 27 attempts (nếu mỗi tầng hiểu “3 attempts”). Chọn **một owner** cho retry, nhất quán với overall budget, và đo network attempts thay vì chỉ method calls.

### 14.4. Tránh retry trong generic transport

Transport không biết một POST đã gây side effect hay chưa. Nếu transport/library có retry tự động cho lỗi socket, xác minh cụ thể method/body/status được retry; vô hiệu hoặc giới hạn khi không an toàn. Với GET read-only, retry có thể hợp lý; với Billing POST phải có idempotency contract.

## 15. Authentication và security boundary: token là theo upstream, không theo ứng dụng

Một HTTP client có thể gọi:

- Catalog bằng OAuth2 service-account token audience Catalog.
- Shipping bằng API key giới hạn Shipping.
- Billing bằng mTLS cùng idempotency header.
- Một đối tác legacy bằng CookieManager/HttpClientContext per session.

Không dùng một global default Authorization header cho mọi URL chỉ vì cả clients cùng chạy trong một JVM.

### 15.1. Credential provider

~~~java
public interface AccessTokenProvider {
    String tokenFor(String authorizedAudience);
}
~~~

Adapter được cấu hình với audience cố định (ví dụ `catalog-api`) hoặc nhận một security context đã được xác thực; provider sở hữu refresh/expiry/single-flight. Application service không tự tìm secret trong YAML hoặc ghi token ra logs.

### 15.2. Chèn header ở adapter hoặc filter an toàn

~~~java
return catalogRestClient.get()
        .uri("/v1/products/{id}", id.value())
        .headers(headers ->
                headers.setBearerAuth(
                        tokens.tokenFor("catalog-api")))
        .retrieve()
        .body(CatalogProductDto.class);
~~~

Đây là snippet minh họa phần auth wiring, không thay cho response validation của §11. `AccessTokenProvider` trả token đã được quản lý. Khi dùng multi-tenant delegated access, không cache token ở static field hay hardcode token lúc khởi tạo RestClient. Không để caller truyền arbitrary audience/URL.

### 15.3. Redirects và SSRF

Một request có Authorization hoặc Cookie phải kiểm redirect hops trước khi follow. Một 302 sang host không tin cậy có thể làm lộ credential nếu copy headers thủ công. `baseUrl` không là SSRF boundary khi ứng dụng chấp nhận absolute URI. Đặt fixed origin, validate host/scheme/port, egress policy và không forward credentials sang origin khác.

### 15.4. TLS không phải “bật một flag”

TLS client cần trust chain/hostname verification hợp lệ, certificate rotation và mTLS khi contract yêu cầu. Đừng tắt trust manager/hostname verification để “sửa” lỗi staging. Một cert/key thuộc Billing không nên được tải trong transport Catalog trừ khi security architecture chủ ý cho phép.

## 16. Spring WebClient: transport Reactor Netty và reactive adapter là hai phần

`WebClient` là API HTTP non-blocking của Spring. Tương tự RestClient, phải tách **transport/connector** khỏi **code biết endpoint và business DTO**. Không xem WebClient chỉ là một RestClient có thêm `Mono`: event-loop, cancellation và pooled buffer ownership khác nhau.

### 16.1. Cấu hình connection pool theo upstream

~~~java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration(proxyBeanMethods = false)
public class ShippingWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    public ConnectionProvider shippingConnectionPool() {
        return ConnectionProvider.builder("shipping-pool")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(300))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean("shippingWebClient")
    public WebClient shippingWebClient(
            @Qualifier("shippingConnectionPool")
            ConnectionProvider pool) {

        reactor.netty.http.client.HttpClient transport =
                reactor.netty.http.client.HttpClient.create(pool)
                        .responseTimeout(Duration.ofSeconds(4))
                        .followRedirect(false);

        return WebClient.builder()
                .baseUrl("https://shipping.partner.example")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

Đây là values minh họa, không phải production defaults. Trong hệ thống thật, base URL, pool/timeout/TLS/proxy, codec max-in-memory và credentials lấy từ validated properties/secret provider. `responseTimeout` của Reactor Netty không thay thế overall deadline của Checkout. HTTP/2 multiplexing, connection pool và rate limiter là các giới hạn khác nhau.

### 16.2. Adapter reactive trả model nghiệp vụ

~~~java
import java.util.Currency;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record ShippingQuoteDto(
        long chargeMinor, String currency, String quoteId) {}

interface ReactiveShippingPort {
    Mono<ShippingQuote> quote(
            ProductId id, int quantity, String addressId);
}

@Component
final class ShippingWebClientAdapter
        implements ReactiveShippingPort {

    private final WebClient client;

    ShippingWebClientAdapter(
            @Qualifier("shippingWebClient") WebClient client) {
        this.client = client;
    }

    @Override
    public Mono<ShippingQuote> quote(
            ProductId id, int quantity, String addressId) {

        if (quantity < 1 || quantity > 100 ||
                addressId == null ||
                !addressId.matches("[A-Za-z0-9_-]{1,64}")) {
            return Mono.error(new IllegalArgumentException(
                    "Invalid quote arguments"));
        }

        return client.get()
                .uri(builder -> builder.path("/v1/quotes")
                        .queryParam("productId", id.value())
                        .queryParam("quantity", quantity)
                        .queryParam("addressId", addressId)
                        .build())
                .retrieve()
                .onStatus(code -> code.value() == 429,
                        response -> response.releaseBody()
                                .thenReturn(new RemoteDependencyException(
                                        "shipping",
                                        DependencyProblem.RATE_LIMITED)))
                .onStatus(code -> code.is5xxServerError(),
                        response -> response.releaseBody()
                                .thenReturn(new RemoteDependencyException(
                                        "shipping",
                                        DependencyProblem.TEMPORARY_UNAVAILABLE)))
                .bodyToMono(ShippingQuoteDto.class)
                .switchIfEmpty(Mono.error(
                        new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE)))
                .map(dto -> {
                    if (dto.currency() == null ||
                            dto.chargeMinor() < 0 ||
                            dto.quoteId() == null ||
                            dto.quoteId().isBlank()) {
                        throw new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE);
                    }

                    try {
                        return new ShippingQuote(
                                new Money(
                                    dto.chargeMinor(),
                                    Currency.getInstance(dto.currency())),
                                dto.quoteId());
                    } catch (IllegalArgumentException invalidCurrency) {
                        throw new RemoteDependencyException(
                                "shipping",
                                DependencyProblem.INVALID_RESPONSE);
                    }
                });
    }
}
~~~

Đây là client adapter minh họa, còn 401/403/404 đang theo default `retrieve()` status behavior; production phải map các trạng thái này vào một taxonomy thống nhất. Giới hạn response bytes và codec memory, validate Content-Type/headers nếu contract yêu cầu, test lỗi timeout/cancel trên connector thực.

### 16.3. Reactive orchestration và phối hợp những calls độc lập

~~~java
Mono<CheckoutPreview> preview(
        ReactiveCatalogPort catalog,
        ReactiveShippingPort shipping,
        CheckoutCommand input) {

    return Mono.zip(
            catalog.getProduct(input.productId()),
            shipping.quote(
                    input.productId(),
                    input.quantity(),
                    input.addressId()))
            .map(pair -> toPreview(
                    pair.getT1(), pair.getT2()));
}
~~~

`ReactiveCatalogPort` và `toPreview` là interfaces/helper của application. `Mono.zip` phù hợp hai read calls **độc lập**. Không tự song song hóa bước Billing POST nếu application phải lưu order/idempotency state trước. Không gọi `block()` hoặc RestClient blocking ngay trên Reactor Netty event-loop.

### 16.4. Cancellation không rollback remote side effect

Khi caller cancel Mono, upstream publishers có thể bị cancel và HTTP response resources được release, nhưng nếu POST đã đến server thì cancel **không hoàn tác** giao dịch. Idempotency/reconciliation vẫn là trách nhiệm của use case.

## 17. JDK HttpClient thuần: cùng port, không cần Spring

Java thuần vẫn áp dụng dependency injection qua constructors và cùng `CatalogPort`:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Currency;

public final class JdkCatalogAdapter implements CatalogPort {
    private static final int MAX_BYTES = 64 * 1024;

    private final HttpClient http;
    private final ObjectMapper json;
    private final String trustedBase;

    public JdkCatalogAdapter(
            HttpClient http,
            ObjectMapper json,
            String trustedBase) {
        this.http = http;
        this.json = json;
        this.trustedBase = trustedBase;
    }

    @Override
    public Product getProduct(ProductId id) {
        // ProductId đã giới hạn ký tự hợp lệ.
        URI target = URI.create(
                trustedBase + "/v1/products/" + id.value());

        HttpRequest request = HttpRequest.newBuilder(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<InputStream> response = http.send(
                    request, HttpResponse.BodyHandlers.ofInputStream());

            try (InputStream in = response.body()) {
                if (response.statusCode() == 404) {
                    throw new RemoteDependencyException(
                            "catalog", DependencyProblem.NOT_FOUND);
                }
                if (response.statusCode() != 200) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.TEMPORARY_UNAVAILABLE);
                }

                byte[] raw = in.readNBytes(MAX_BYTES + 1);
                if (raw.length > MAX_BYTES) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }

                CatalogProductDto dto = json.readValue(
                        raw, CatalogProductDto.class);
                if (dto == null || dto.currencyCode() == null ||
                        !id.value().equals(dto.sku()) ||
                        dto.priceMinor() < 0) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }

                try {
                    return new Product(
                            id, new Money(dto.priceMinor(),
                                    Currency.getInstance(
                                            dto.currencyCode())));
                } catch (IllegalArgumentException badCurrency) {
                    throw new RemoteDependencyException(
                            "catalog",
                            DependencyProblem.INVALID_RESPONSE);
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new RemoteDependencyException(
                    "catalog", DependencyProblem.NETWORK_FAILURE);
        } catch (java.io.IOException io) {
            throw new RemoteDependencyException(
                    "catalog", DependencyProblem.NETWORK_FAILURE);
        }
    }
}
~~~

Trong composition root, validate `trustedBase` **trước khi tạo adapter**: HTTPS, fixed host/port, không nhận arbitrary user-supplied URL, quy tắc slash/path rõ. Ví dụ nối chuỗi chỉ an toàn vì `ProductId` có charset rất hẹp và origin đã được kiểm. Dùng URI builder chuẩn khi IDs/phần đường dẫn có charset rộng.

### 17.1. Những điều thay đổi khi dùng JDK thay Spring

- Tự xây `HttpRequest`, chọn `BodyHandler`, kiểm HTTP status, parse JSON và map lỗi.
- Không có message converter/filter của Spring; nhưng `CatalogPort` và CheckoutUseCase không thay đổi.
- Dùng lại cùng HttpClient để reuse connections; Java 21 có `close/shutdown`, Java 17 không có API lifecycle tương tự.
- Đóng InputStream trên mọi nhánh. Không nuốt `InterruptedException` mà không phục hồi interrupt flag.
- Bổ sung header/content-type/response length checks, reason-specific error mapping và diagnostics theo production contract.

## 18. Connection pooling, cookie và lifecycle có chủ sở hữu rõ

### 18.1. Per-request client là anti-pattern

~~~java
// Sai với traffic thường xuyên:
HttpClient client = HttpClient.newHttpClient();
HttpResponse<?> response = client.send(request, handler);
~~~

Tạo client liên tục làm giảm reuse socket/TLS sessions và có thể tăng DNS/TCP/TLS overhead. Dựng client ở configuration/composition root rồi inject vào adapter.

### 18.2. Share transport không đồng nghĩa share session

| Resource | Có thể share? | Điều kiện |
| --- | --- | --- |
| TCP/TLS connections | Có thể | Cùng route/security transport boundary |
| JDK HttpClient | Có thể | Cùng immutable config và trust boundary |
| CookieStore/CookieJar | Không share mù giữa users | Per principal/session policy |
| Bearer token | Chỉ cùng audience/scope/principal | Credential provider sở hữu |
| HTTP response cache | Chỉ khi private data được phân tách | Auth/tenant/Vary/key policy |
| Bulkhead | Theo dependency/quota | Không để batch job starve interactive |
| Retry budget | Theo logical operation | Không reset vô hạn qua layers |
| TLS client certificate | Theo upstream trust requirement | Không tự dùng Billing cert cho Catalog |

### 18.3. Body ownership

- JDK `BodyHandlers.ofInputStream()`: caller sở hữu InputStream, phải đọc/đóng.
- Spring `RestClient.exchange()`: xử lý response trong callback; status handlers của `retrieve()` không áp dụng.
- Spring `WebClient.exchangeToMono()`: response body phải được tiêu thụ/release theo publisher lifecycle.
- Apache HttpClient 5: response handler hoặc response close theo API version.
- Download file: temp file và output stream/channel có owner riêng, cleanup cả error/cancel.

Không return raw InputStream từ một RestClient exchange callback đã kết thúc để caller ngoài đọc tiếp. Đóng body sớm đôi khi làm connection không được reuse, nhưng không nên để rò resources chỉ để tăng pool hit rate.

### 18.4. Graceful shutdown

Stop nhận tác vụ mới, cho in-flight operations hoàn tất trong grace period, hủy calls còn lại theo policy, lưu pending reconciliation, rồi đóng HTTP clients/connection providers/executors **một lần bởi chủ sở hữu**. Không đóng transport mỗi request. Không để background retries hoặc stream writers tiếp tục sau khi credential context đã bị thu hồi.

## 19. Observability: business operation khác HTTP attempt

Một logical Checkout có thể có:

~~~text
Checkout operation
  ├─ CatalogPort.getProduct
  │   ├─ HTTP attempt 1: 503
  │   └─ HTTP attempt 2: 200
  ├─ ShippingPort.quote
  │   └─ HTTP attempt 1: 200
  └─ PaymentPort.authorize
      └─ HTTP attempt 1: network timeout
          └─ state PENDING_RECONCILIATION
~~~

Một inbound checkout không phải 4 checkouts chỉ vì có 4 network attempts. Instrumentation nên phân biệt logical operation, dependency call và physical attempt.

~~~json
{
  "event": "outbound_dependency_attempt",
  "operation": "checkout",
  "dependency": "billing",
  "routeTemplate": "/v1/authorizations",
  "httpMethod": "POST",
  "attempt": 1,
  "networkOutcome": "READ_TIMEOUT",
  "businessOutcome": "PENDING_RECONCILIATION",
  "durationMillis": 2413,
  "correlationId": "safe-example-id"
}
~~~

### 19.1. Metrics đề xuất

| Metric | Ý nghĩa |
| --- | --- |
| `outbound_http_attempts_total` | Physical calls theo dependency/status |
| `outbound_http_latency_seconds` | p50/p95/p99 một attempt |
| `dependency_operations_total` | Logical port calls/outcomes |
| `dependency_retries_total` | Additional attempts |
| `dependency_circuit_state` | Closed/Open/Half-open |
| `dependency_bulkhead_active` | Số active permits |
| `dependency_bulkhead_rejections_total` | Calls bị từ chối |
| `dependency_pool_pending_acquires` | Connection wait queue |
| `dependency_rate_limit_rejections_total` | Quota/bulkhead pressure |
| `checkout_business_outcomes_total` | AUTHORIZED/DECLINED/PENDING |
| `reconciliation_pending_count` | Unknown remote outcomes chưa đối soát |

Không dùng raw URI chứa PII, customer ID, tenant ID, access token, Cookie hoặc request body làm metric labels. Các lớp có thể dùng OpenTelemetry/Micrometer instrumentation nhưng log/traces phải redact secrets.

### 19.2. Interceptor không phải use case

Một filter có thể thêm correlation header, đo latency và sanitize logs. Nó không nên âm thầm retry Payment POST hoặc đổi HTTP 409 thành “đã thanh toán” nếu thiếu idempotency/business context.

## 20. Unit test orchestration bằng fake ports

Nhờ application phụ thuộc `CatalogPort`/`ShippingPort`/`PaymentPort`, có thể kiểm CheckoutUseCase mà không cần HTTP server.

~~~java
final class FakeCatalog implements CatalogPort {
    int calls;

    @Override
    public Product getProduct(ProductId id) {
        calls++;
        return new Product(
                id,
                new Money(
                        125_000,
                        java.util.Currency.getInstance("VND")));
    }
}

final class FakeShipping implements ShippingPort {
    @Override
    public ShippingQuote quote(
            ProductId id, int qty, String addressId) {
        return new ShippingQuote(
                new Money(
                        20_000,
                        java.util.Currency.getInstance("VND")),
                "quote-fake");
    }
}

final class FakePayment implements PaymentPort {
    String lastKey;
    Money lastAmount;

    @Override
    public PaymentOutcome authorize(
            String orderId, Money amount, String key) {
        lastKey = key;
        lastAmount = amount;
        return new PaymentOutcome(
                "payment-fake", "AUTHORIZED");
    }
}
~~~

Với fake `CheckoutRepository`, các test nghiệp vụ nên assert:

1. Quantity 2, unit price 125.000 VND và ship 20.000 VND tạo amount 270.000 VND.
2. Khi Catalog không có Product, không gọi Shipping/Billing.
3. Shipping là bắt buộc nên không gọi Billing nếu quote không xác minh.
4. Billing outcome UNKNOWN tạo trạng thái PENDING_RECONCILIATION.
5. Cùng clientOperationKey không tạo order mới hoặc key thanh toán mới.
6. Currency mismatch không cho phép authorize.
7. Hai requests đồng thời cùng idempotency key không tạo double authorization theo repository contract.

### 20.1. Chỉ mock đúng ranh giới

`CheckoutUseCaseTest` không cần verify `HttpHeaders.setBearerAuth`, SSL config hoặc HTTP 429. Những điều đó thuộc adapter/transport tests. Ngược lại, test riêng adapter không cần mô phỏng cả saga thanh toán.

### 20.2. Fake repository không chứng minh transaction production

In-memory fake có thể giúp test quy tắc, nhưng để chứng minh idempotent concurrent writes/unique constraints và crash recovery cần integration test với DB/transaction phù hợp. Không biến một fake thành bằng chứng “exactly once”.

## 21. HTTP adapter contract tests: dùng local server thay vì mock toàn use case

Adapter cần chứng minh nó giao tiếp đúng HTTP protocol: method/path, URI variable encoding, Accept/Content-Type, status, error body, response schema, auth scope và body cleanup.

### 21.1. MockWebServer test ví dụ

Với thư viện test như OkHttp MockWebServer, có thể test RestClient adapter mà không gọi vendor thật:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

@Test
void catalogAdapterMaps200ToDomainProduct() throws Exception {
    MockWebServer server = new MockWebServer();
    server.start();
    try {
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody(
                    "{\"sku\":\"SKU-17\","
                    + "\"price_minor\":125000,"
                    + "\"currency_code\":\"VND\"}"));

        RestClient http = RestClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

        CatalogPort adapter = new CatalogHttpAdapter(
                http, new ObjectMapper());

        Product result = adapter.getProduct(
                new ProductId("SKU-17"));

        assertEquals("SKU-17", result.id().value());
        assertEquals(125_000, result.unitPrice().minorUnits());

        RecordedRequest received = server.takeRequest();
        assertEquals("GET", received.getMethod());
        assertEquals(
                "/v1/products/SKU-17", received.getPath());
        assertEquals(
                "application/json", received.getHeader("Accept"));
    } finally {
        server.shutdown();
    }
}
~~~

Ví dụ dùng API MockWebServer truyền thống; với MockWebServer 5/Kotlin hoặc phiên bản khác, kiểm package/method signatures theo dependency version. Test này xác minh **adapter behavior qua HTTP**, không cần chạy Catalog production.

### 21.2. Những trường hợp bắt buộc cho Catalog adapter

| Response từ test server | Cần assert |
| --- | --- |
| 200 + JSON hợp lệ | Map chính xác Product/Money |
| 200 + SKU không khớp request | INVALID_RESPONSE |
| 200 + price âm | Reject |
| 200 + currency sai | INVALID_RESPONSE |
| 200 + Content-Type HTML | Reject |
| 200 + JSON quá max bytes | Reject trước khi OOM |
| 200 + JSON thiếu field bắt buộc | Reject thay vì default giả |
| 204 No Content | Không tạo Product rỗng |
| 404 | NOT_FOUND được map rõ |
| 401/403 | Auth failure, không tự logout user khác |
| 429 + Retry-After | RATE_LIMITED và metadata an toàn nếu cần |
| 500/503 | TEMPORARY_UNAVAILABLE |
| Malformed JSON | Contract/parse error, không coi NOT_FOUND |
| TCP reset giữa body | Không trả Product cắt cụt |
| Timeout | NETWORK_FAILURE với cause/trace phù hợp |
| 302 sang origin lạ | Không forward bearer token hoặc gọi host lạ |

### 21.3. MockRestServiceServer có đủ không?

`MockRestServiceServer` của Spring phù hợp unit/integration ở tầng RestClient, nhưng một số behavior như TLS, DNS, redirect, pool, JDK request factory, socket resets có thể **không đi qua transport thật**. Dùng local HTTP server với chính request factory production cho các case mạng và security quan trọng.

### 21.4. Contract tests cũng kiểm phiên bản API

Nếu vendor đổi response từ `price_minor` sang `price_cents`, test 200 với JSON mới phải bắt mapping break (hoặc validate migration). Không để ObjectMapper tự gán trường primitive vắng mặt thành 0 khiến sai tiền.

## 22. Test transport configuration bằng lỗi mạng thực tế có kiểm soát

Transport test không cần cả use case Checkout. Nó cần xác minh các thuộc tính của HTTP stack được build qua configuration:

1. **Fixed HTTPS origin:** endpoint tuyệt đối ngoài allowlist không được gọi.
2. **Hostname verification và trust:** certificate sai bị reject, không tắt TLS để pass test.
3. **mTLS:** upstream yêu cầu client certificate được xác minh bằng test cert hợp lệ.
4. **Redirect:** response 302 tới host khác không làm lộ Authorization/Cookie.
5. **Connect timeout:** kết nối không thiết lập được phải kết thúc theo budget.
6. **Read-idle/response timeout:** peer không gửi data/headers đúng hạn phải báo lỗi.
7. **Pool exhaustion:** chờ lease bị giới hạn, không queue vô hạn.
8. **Keep-alive reuse:** nhiều requests dùng cùng client, không rò connections/streams.
9. **Shutdown:** in-flight/cancel semantics đúng version, không mở transport mới sau shutdown.
10. **HTTP2 fallback/ALPN:** nếu có yêu cầu H2, xác minh behavior thực khi upstream chỉ hỗ trợ H1.
11. **Proxy routing:** requests đi đúng proxy khi policy cấu hình, credentials không forward sai.
12. **Response body cleanup:** status 404/429 và byte limit failure không làm pool mắc kẹt.

### 22.1. Những thứ mock thuần không chứng minh

Một Mockito mock `RestClient` không chứng minh config TLS hoặc pooling; cũng không chứng minh reactor cancellation đã release `DataBuffer`. Tách loại test:

| Test | Scope | Công cụ |
| --- | --- | --- |
| Domain unit | Business rule | Fake ports |
| HTTP adapter contract | Methods/headers/status/DTO | Local test server |
| Transport integration | TLS, pool, redirects, timeout | Real HTTP stack + controlled server |
| End-to-end staging | Hợp đồng triển khai và auth | Test environment/contract provider |
| Chaos/fault testing | Reset/delay/429/503/rate bursts | Fault injection có budget |

Không chạy lỗi cố ý trực tiếp vào production credentials hoặc upstream của đối tác nếu chưa có thỏa thuận kiểm thử.

### 22.2. Test cùng transport được cấu hình thực

Nếu test adapter dùng một `RestClient.builder().build()` mặc định trong khi production dùng Apache HC5 pool với proxy/mTLS, các kết quả về redirect/timeout có thể không đại diện production. Import factory/connector configuration tương ứng hoặc tạo test profile chỉ thay origin/trust fixture, không đổi HTTP stack một cách vô ý.

## 23. Tách retry policy khỏi HTTP call nhưng không tách khỏi semantics

Một strategy hữu ích là adapter trả typed failure và resilience policy quyết định attempts dựa trên dependency/operation:

~~~java
enum OperationKind {
    SAFE_READ,
    IDEMPOTENT_WRITE,
    NON_IDEMPOTENT_WRITE
}

record CallPolicy(
        OperationKind kind,
        int maxAttempts,
        java.time.Duration overallDeadline) {}
~~~

Policy này chưa đủ cho production: cần Retry-After, backoff, jitter, response/body replayability, auth refresh, rate limits và idempotency key. Nhưng nó tránh thiết kế `retryEveryHttpCall=true` thiếu ngữ nghĩa.

### 23.1. Áp chính sách vào đúng nơi

| Failure | SAFE_READ | IDEMPOTENT_WRITE đã có key | NON_IDEMPOTENT_WRITE |
| --- | --- | --- | --- |
| Connect failure trước send | Có thể retry | Có thể retry khi contract cho phép | Đánh giá transport stage |
| HTTP 429 | Retry theo Retry-After/budget | Theo contract | Không retry mặc định |
| HTTP 503 | Bounded retry có thể hợp lý | Theo idempotency contract | Không retry mù |
| Timeout sau gửi request body | Có thể retry read | Chỉ an toàn với key/reconciliation | Outcome unknown |
| HTTP 400/422 | Không retry | Không retry | Không retry |
| HTTP 401/403 | Re-auth có giới hạn nếu phù hợp | Không tự replay mutation | Không retry mù |
| Local deadline exceeded | Stop | Stop, reconcile nếu cần | Stop, outcome theo contract |

Đừng suy connect failure luôn chứng minh “server chưa xử lý” nếu HTTP library báo một IOException chung không rõ stage. Khi không thể xác định remote outcome của mutation, **giữ trạng thái unknown** là lựa chọn thận trọng.

### 23.2. Retry storm nhiều tầng

Một gateway retry 3 attempts, client interceptor retry 3 attempts và use case retry 3 attempts có thể tạo 27 physical HTTP attempts. Chọn một owner cho retry, chia budget từ overall deadline, giới hạn concurrent retries và đo số attempts thực tế.

### 23.3. Circuit breaker không thay business fallback

Circuit breaker ngừng gọi dependency đã lỗi nhiều; nó không tự quyết định nên hoàn tất Checkout với phí vận chuyển 0 hay không. Adapter có thể map `CallNotPermittedException` thành dependency unavailable, use case quyết định fail/partial theo contract.

## 24. Cross-cutting concerns: dùng chung chính sách, không làm rò dependency

Có thể reuse thư viện cấu hình/logic cho nhiều adapters:

- URI builder conventions, headers whitelist và trust policies.
- Typed `RemoteDependencyException` hoặc outcome taxonomy.
- Sanitized logging/tracing/Micrometer instrumentation.
- Shared bounded response readers.
- Retry/bulkhead/rate-limit executor với policy profile theo operation.
- Credential provider interface và token rotation.
- Timeout/deadline context propagation.
- Reusable test fixtures, contract validators và fake upstreams.

Tuy nhiên, mỗi upstream vẫn có:

- Credential audience và auth scheme riêng.
- Endpoint/path/DTO/error code riêng.
- Pool/quota/latency/response-size profile.
- Retry-safe operations và idempotency guarantees khác nhau.
- Customer/tenant data visibility khác nhau.

### 24.1. Không xây “universal remote API gateway” quá trừu tượng

Một class `HttpIntegrationFactory<T,E>` với hàng chục generic parameters, retry flags và callbacks có thể khó review hơn ba adapters rõ ràng. Tái sử dụng **mechanism** (e.g. executor, metrics, HTTP error parser) nhưng giữ **policy và contract** minh bạch theo dependency.

### 24.2. Thứ tự filters/interceptors ảnh hưởng behavior

Ví dụ:

~~~text
Application use case
   ↓
Logical retry policy
   ↓
Bulkhead/rate limiter
   ↓
Credential insertion / trace propagation
   ↓
HTTP serialization + transport
   ↓
Response parsing / error mapping
   ↑
Domain outcome
~~~

Đây là một flow khái niệm, không phải yêu cầu mọi interceptor được cài đặt chính xác theo thứ tự đó. Nếu retry wrapper bao ngoài bulkhead, mỗi attempt có thể acquire permit; nếu bulkhead bao toàn operation, permit bị giữ qua backoff. Cả hai có trade-off; quyết định dựa trên quota, queueing và SLO. **Không cài hai wrappers cùng retry** chỉ vì hai libraries đều hỗ trợ.

### 24.3. Response sizes và streaming

Một helper đọc JSON nhỏ có `MAX_BYTES` không phù hợp file download 2 GiB. Tầng transport/adapter nên có API streaming riêng, temp file và checksum/atomic publish, còn application use case điều phối quá trình và quyền truy cập. Không trả `byte[]` cực lớn chỉ để domain “không thấy HTTP”.

## 25. N+1 và fan-out: orchestration có quyền chọn batch, adapter thực thi HTTP

Một page 100 orders có thể gây:

~~~text
1 GET /orders
+100 GET /shipments/{id}
=101 outbound HTTP calls
~~~

Dù adapter per-ID tốt, orchestration loop vẫn gây N+1. Thiết kế port có khả năng batch:

~~~java
public interface ShippingStatusReader {
    Map<String, ShippingStatus> getStatuses(
            List<String> orderIds);
}
~~~

Use case:

1. Lấy một page đã giới hạn.
2. Dedupe IDs trong cùng tenant/scope.
3. Gọi `getStatuses` trên danh sách/chunks hợp đồng.
4. Validate missing/duplicate/unrequested IDs.
5. Merge theo ID vào thứ tự page ban đầu.
6. Trả partial/error theo business policy.

Adapter chịu trách nhiệm chuyển batch port sang `POST /shipments:batchGet` hoặc GET query hợp lệ, còn application quyết định có cần Shipping statuses/partial fallback không.

### 25.1. Connection pooling không sửa N+1

HTTP/2 multiplexing và keep-alive giúp nhiều calls hiệu quả hơn, nhưng tổng request count vẫn là N. Batching, caching, request coalescing, DataLoader và materialized read model mới là những phương án giảm fan-out. Cần đo upstream DB query count: một batch HTTP endpoint có thể vẫn chạy N SQL queries nội bộ.

### 25.2. Không gom mọi pages vào một batch khổng lồ

Một page/window là đơn vị xử lý hữu hạn. Giới hạn pageSize, maxPages, maxItems, batchItems, requestBytes, responseBytes, concurrency và overall deadline; dừng theo nextCursor contract. Với export lớn, stream output thay vì `collectList()` mọi pages.

## 26. Cấu hình đa môi trường, multi-tenant và xoay vòng credentials

Một lỗi dễ gặp là config vận hành đúng cho một tenant rồi vô tình chia sẻ state khi hệ thống mở rộng.

### 26.1. Tách rõ ba chiều

| Chiều | Ví dụ | Yêu cầu |
| --- | --- | --- |
| Environment | local/staging/prod | Base URL/cert/keys riêng |
| Upstream | Catalog/Shipping/Billing | Pool, auth audience, quota riêng |
| Principal/tenant | Tenant A/Tenant B | Scope token/cookie/cache và authorization riêng |

Một RestClient có thể được reuse nếu requests mang token được tạo **cho từng authorized principal** và không giữ session state sai. Nếu connector dùng client certificate riêng theo tenant hoặc cookie jar per session, có thể phải tách transport hoặc tạo một registry với quotas/eviction và lifecycle.

### 26.2. Config rotation không phải sửa object sống tùy ý

Thay base URL/cert/timeout tại runtime phải quy định:

- Có rebuild transport/SSL context/pool hay không?
- Các in-flight calls cũ hoàn tất hay bị cancel?
- Tokens và certificate cũ được revoke/expire lúc nào?
- Có thể rollback và audit config version không?
- Có tăng số client instances và rò threads/sockets khi rotate không?

Với cấu hình tĩnh, dùng immutable validated properties và rolling restart thường dễ kiểm soát. Với dynamic rotation, cần owner của lifecycle và atomic switch, không mutate toàn bộ shared RestClient trong lúc concurrent requests đang chạy.

### 26.3. Token/audience không được dựa trên URL user nhập

Nếu client có credential selector `tokenFor(audience)`, audience phải đến từ trusted adapter configuration; không cho caller cung cấp arbitrary host/audience để nhận token của service khác. Auth context phải được propagation đúng, không dựa vào mutable global ThreadLocal trong reactive pipeline.

### 26.4. Cấu hình secrets khi debug

Không log nguyên Spring Environment, HTTP headers, truststore passwords, API keys hoặc bearer tokens. Actuator/config endpoints, tracing baggage và exception messages cũng cần xem xét redaction. Chọn metrics labels dependency/operation thay vì customer/token.

## 27. Lộ trình refactor từ HTTP service nguyên khối

Khi ứng dụng đã chạy production, không nhất thiết đổi mọi clients và use cases cùng một lúc. Có thể tiến dần theo nguyên tắc **giữ hành vi, đổi cấu trúc, kiểm thử từng bước**.

| Giai đoạn | Việc làm | Bằng chứng hoàn thành |
| --- | --- | --- |
| 1. Khảo sát | Vẽ calls/owners hiện tại, trace dependency graph | Biết URL, auth, retry, timeout và số attempts thực |
| 2. Baseline tests | Đóng băng cases 200/4xx/5xx/timeout | Contract & outcome tests pass |
| 3. Trích configuration | Cấu hình fixed base URL/SSL/pool/timeout | Không tạo HTTP client per request |
| 4. Tách adapter | Đưa URI/DTO/status mapping vào class riêng | Use case không import HTTP classes |
| 5. Định nghĩa ports | API domain theo năng lực ứng dụng | Fake port tests chạy không cần network |
| 6. Đưa policy về đúng owner | Retry, deadline, idempotency, fallback | Không có retry kép/side effect lặp |
| 7. Thêm observability | Logical operation vs physical attempts | Có metrics/tracing per dependency |
| 8. Test network thực | Redirect/TLS/pool/connection reset/oversized body | Integration fault matrix pass |
| 9. Canary/feature flag | So sánh old/new adapters | Không tăng p95/p99, error/security regressions |
| 10. Loại bỏ code cũ | Xóa client tạo per request và raw mappings | Ownership rõ, không còn duplicated helpers |

### 27.1. Strangler migration cho từng upstream

Bắt đầu với Catalog là read-only, dễ đo và retry; giữ Billing mutation cho đến khi có đầy đủ idempotency/reconciliation contracts. Không migrate Billing bằng cách thay client và bật retry mọi 5xx chỉ vì Catalog đã hoạt động tốt.

### 27.2. Đổi implementation mà không đổi use case

~~~java
CatalogPort catalog =
        featureFlag.useNewCatalogAdapter()
                ? new JdkCatalogAdapter(transport, mapper, base)
                : legacyCatalogAdapter;
~~~

Đây là sơ đồ wiring minh họa. Trong Spring, dùng một conditional bean/adapter composition rõ và giữ từng instance lifecycle. Không new per request bằng feature flag, không khởi tạo hai pools vô hạn và nhớ rằng hai adapters có thể có behavior khác về redirect/cookies/timeout.

### 27.3. Side-by-side comparison cần tránh duplicate writes

Với GET Catalog, có thể shadow-read có giới hạn để so response schema/latency (không rò credentials). Với Billing POST, **không shadow-send cùng một operation tới cả adapter mới và cũ** vì có thể gây side effects trùng; dùng mock/test environment hoặc read-only verification endpoint.

### 27.4. Đừng chuyển luôn HTTP error thành public API status

Nếu service cũ vô tình trả HTTP 404 của Billing cho caller, migration là cơ hội sửa semantic boundary, nhưng thay public contract có thể là breaking change. Cần version API/test consumer và rollout có chủ đích.

## 28. Ma trận kiểm thử xuyên lớp

| Tình huống | Test layer chính | Kết quả cần chứng minh |
| --- | --- | --- |
| Product price đúng | Adapter contract | DTO → Money hợp lệ |
| Product 404 | Adapter + orchestration | NOT_FOUND, không gọi Billing |
| Catalog 429/503 | Adapter/resilience | Typed error, bounded retry theo policy |
| Billing timeout sau body | Use case + adapter | UNKNOWN/PENDING, không duplicate authorize |
| Billing 409 idempotency | Billing adapter/contract | Reconcile đúng existing payment |
| Invalid currency | Adapter/domain | Reject, không dùng amount sai |
| Shipping optional vs required | Use case | Partial/fail theo contract |
| Token expired | Credential provider + adapter | Refresh giới hạn, không cross-tenant |
| Redirect sang origin khác | Transport integration | Không gửi credentials sang host lạ |
| mTLS cert mismatch | Transport integration | Fail TLS validation |
| Pool exhausted | Transport integration | Bounded acquire wait, no leaked connections |
| Response body quá lớn | Adapter integration | Reject, bounded memory |
| Malformed JSON | Adapter | INVALID_RESPONSE, không giả NOT_FOUND |
| Duplicate HTTP retry layers | Resilience integration | Attempts không vượt operation budget |
| Many inbound requests | Load test | Global bulkhead, queue bounded |
| N+1 list aggregation | Use case/integration | Batch requests theo ID/chunk |
| User A/B cùng service | Security integration | Ports/cache/cookies đúng scope |
| Controller response | API contract | Không leak upstream status/body/secret |
| Shutdown khi có streaming | Lifecycle | Release body/file/connection/worker |
| Config changes | Startup/rotation test | Validation fail-fast, owner lifecycle |

### 28.1. Assertions không nên chỉ là HTTP 200

Một upstream 200 có thể mang JSON schema sai, ID không khớp hoặc business error trong body. Test phải assert đúng domain result, tenant identity, status mapping, số attempts và resource cleanup.

### 28.2. Load/fault test cũng xem thứ tự side effects

Giả lập Catalog chậm, Shipping timeout và Billing trả 409; verify operation không gọi Billing trước khi amount được xác minh, không commit domain success trước remote confirmation, và không tạo token/idempotency key mới trong mỗi retry.

### 28.3. Test boundary “không gọi HTTP”

Một unit test CheckoutUseCase dùng fake ports cần chạy dù không có network/proxy/TLS. Nếu phải khởi tạo WebClient real chỉ để test tính tiền, infrastructure đang rò lên application layer.

### 28.4. Resource cleanup

Khi adapter nhận 404/429 hoặc decoder reject body, sau hàng nghìn requests client vẫn có thể tiếp tục gửi request mới qua pool. Với WebClient/Netty, kiểm direct-memory leak detection trong test; với JDK InputStream, kiểm try-with-resources; với file streaming, temp cleanup khi cancel.

## 29. Bài tập thiết kế: hệ thống Order–Catalog–Shipping–Billing

Giả sử một ứng dụng cung cấp hai use cases:

**(A) Xem trước đơn hàng:** lấy Product, giá, Shipping Quote và thông báo điều kiện giao hàng.

**(B) Xác nhận thanh toán:** tạo hoặc tìm order theo idempotency key, gọi Billing và ghi kết quả; Billing timeout có thể để lại trạng thái unknown.

Các upstream có đặc điểm:

- Catalog: read-only GET, dùng Bearer token với audience Catalog.
- Shipping: GET quote; API có 429 và giới hạn 20 requests/giây.
- Billing: mTLS + POST authorize với `Idempotency-Key`; hỗ trợ lookup theo key.
- Một service tạo báo cáo theo trang có thể gọi Catalog nhiều lần nếu không batch.
- Hệ thống phục vụ nhiều tenants; mỗi tenant có quyền và token scope riêng.

### 29.1. Nhiệm vụ kiến trúc

1. Vẽ sơ đồ ba tầng: transport, HTTP adapters, orchestration.
2. Định nghĩa `CatalogPort`, `ShippingPort` và `PaymentPort` bằng domain types.
3. Tạo configuration properties cho Catalog, Shipping, Billing với validated HTTPS origins và timeout/quotas.
4. Cấu hình pool/connector riêng khi TLS/mTLS hoặc latency profile khác.
5. Tạo HTTP adapters xây URI bằng variable encoding, parse bounded responses và map errors.
6. Tách vendor DTO khỏi domain Money/Product/ShippingQuote/PaymentOutcome.
7. Cho CheckoutUseCase nhận ports qua constructor, không import RestClient/WebClient.
8. Khi Billing timeout, dùng outcome unknown và reconciliation by key.
9. Đặt overall deadline cho preview, deadline và state machine riêng cho payment flow.
10. Xác định operation nào retry được: Catalog GET, Shipping GET, Billing POST chỉ theo key/contract.
11. Dùng token provider theo audience; không chuyển Catalog token sang Billing.
12. Kiểm redirects/SSRF và không nhận arbitrary URL từ request của người dùng.
13. Bổ sung global bulkhead/rate limiter cho Shipping.
14. Tránh N+1 trong list view bằng batch lookup hoặc cache đúng tenant.
15. Viết unit tests cho use case bằng fake ports.
16. Viết adapter contract tests với local HTTP test server.
17. Test TLS/pool/connection resets trên transport thật.
18. Ghi logical operation ID, attempt number, duration và domain outcome không lộ secret.
19. Thiết kế graceful shutdown và pending reconciliation runbook.
20. Chọn strategy rollout/rollback cho migration từ code cũ.

### 29.2. Tiêu chí đạt

- CheckoutUseCase không import `HttpClient`, `RestClient`, `WebClient` hoặc `HttpStatus`.
- URL, header và JSON mapping chỉ nằm ở adapter/config.
- Connection pool không được tạo lại trên mỗi request.
- Một lỗi Catalog 404 không làm Billing được gọi.
- Một Billing timeout không gây double payment.
- Người dùng A không dùng token/cookie/cache của B.
- Logs và traces tách logical operations với network attempts.
- Mocked unit tests và local HTTP contract tests xác nhận từng boundary.
- Batch/list flow có giới hạn fan-out, deadline và không trộn tenant.
- Không cần thay domain model khi đổi JDK HTTP stack sang Spring hoặc ngược lại.

## 30. Những anti-pattern phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use case tự new HttpClient | Không reuse pool, khó test | Inject transport ở composition root |
| Business method tự ghép URL | Path injection/SSRF và coupling | Adapter dùng URI variables |
| API trả ResponseEntity của vendor | Public contract bị coupling | Domain result + controller mapper |
| Mọi 4xx đều là NotFound | Mất auth/rate/error semantics | Typed per-status mapping |
| 200 được coi luôn thành công nghiệp vụ | Có thể body là business failure | Validate response DTO/outcome |
| Catch Exception và return null | Ẩn remote outcome/bug | Typed failures |
| Global Bearer token cho mọi upstream | Lộ credential/sai audience | Per-upstream token provider |
| Share session cookie jar giữa tenants | Cross-tenant security breach | Partition state theo principal |
| Config TLS bằng trust-all | MITM/cert bypass | Trust material + verification đúng |
| Base URL coi là SSRF boundary | Absolute URI có thể bypass | Fixed routes + egress controls |
| Retry POST Billing tự động | Duplicate payment | Idempotency/reconciliation |
| Hai lớp cùng retry | Retry storm | Một owner và overall budget |
| Không có global bulkhead | Nhiều inbound calls flood vendor | Dependency-scoped quota |
| Đặt timeout=5s ở mọi tầng | Tổng operation vẫn vượt deadline | Remaining-time budgeting |
| Interceptor tự quyết định business fallback | Silent wrong outcome | Use case owns partial/fallback |
| DTO vendor đi thẳng vào domain | Schema drift lan toàn code | Adapter mapping/validation |
| Port có method call(url,body) | Coupling vẫn tồn tại | Typed capability interfaces |
| WebClient block trên event loop | Saturation và latency | Reactive chain/bounded scheduler |
| Trả InputStream ngoài exchange callback | Dùng stream sau close | Resource ownership rõ |
| Test use case chỉ bằng HTTP mock | Test chậm/brittle | Fake ports |
| Chỉ mock RestClient, không test network | Bỏ sót TLS/redirect/pool lỗi | Local integration server |
| Coi pooling là sửa N+1 | Requests vẫn nhiều | Batch/expand/read model |
| Không version schema/error taxonomy | Silent failures | Contract tests và telemetry |
| Không đóng client khi shutdown | Resource leaks | Lifecycle ownership |

## 31. Checklist production cho tầng tích hợp

1. Có sơ đồ transport → adapter → application orchestration và dependency direction rõ không?
2. Các ports có phản ánh capability của use case, không rò HTTP library types không?
3. URL/trust/credential/timeout/limit được cấu hình theo từng upstream không?
4. Cấu hình được validate fail-fast và không chứa secret plaintext trong source không?
5. Transport có owner, được reuse và đóng đúng lifecycle không?
6. Các adapter có URI encoding, header allowlist và redirect/SSRF policy rõ không?
7. Adapter có bounded response parse, validate content/schema/ID/currency không?
8. HTTP 401/403/404/409/422/429/503 có được mapping theo contract không?
9. Error bodies/headers có được đọc/log an toàn và giới hạn không?
10. Credential provider có token rotation và audience/scope isolation không?
11. TLS/hostname verification và mTLS secrets có được quản lý an toàn không?
12. Body stream/pooled buffers/temp file có được release trên error/cancel không?
13. Per-attempt timeout và total logical operation deadline có được phân biệt không?
14. Retry chỉ áp cho operation có semantics an toàn/idempotency contract đúng không?
15. Có đúng một owner của retry và ghi physical attempts không?
16. Circuit breaker/bulkhead/rate limiter có cấu hình theo dependency/quota không?
17. Billing/payment timeout có được phân loại unknown và reconcile không?
18. Local DB transaction và remote side effect có state machine/saga rõ không?
19. N+1/fan-out khi tổng hợp trang có được kiểm soát bằng batching/dedupe không?
20. Có cache/cookie/credential isolation giữa tenants và environments không?
21. Observability có logical operation, adapter attempt, transport/pool metrics không?
22. Tracing/logging có redact Authorization/Cookie/keys/PII không?
23. Unit tests orchestration có chạy bằng fake ports, không cần HTTP server không?
24. Adapter contract tests có kiểm method/path/status/schema/missing fields không?
25. Transport integration tests có TLS, redirect, socket reset, timeout/pool/close không?
26. Có workload/chaos tests cho saturation, retries, cancellation và shutdown không?
27. Có runbook cho auth refresh, vendor 429/503, cert rotation và unknown payments không?
28. Có canary/rollback khi thay adapter/transport ở production không?
29. Có versioned API/error mapping và documented retry/idempotency policy không?
30. Người vận hành có thể xác định rõ một lỗi thuộc transport, protocol hay business policy không?

## 32. Tài liệu tham khảo chính thức

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, builder, request factories, `exchange()` và status handling.
- [Spring Framework 6.1 — RestClient.Builder Javadoc](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/web/client/RestClient.Builder.html): `requestFactory`, interceptors, headers.
- [Spring Framework 6.1 — JdkClientHttpRequestFactory](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/http/client/JdkClientHttpRequestFactory.html): JDK adapter và `setReadTimeout`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive requests/responses, configuration.
- [Spring Framework — WebClient exchange](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html): `exchangeToMono()`, body lifecycle.
- [Spring Framework — WebClient filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): ExchangeFilterFunction và cross-cutting behavior.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html): client builder/integration và transport selection theo version.
- [Spring Boot — Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html): externalized configuration, typed binding, validation.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): reuse, lifecycle, transport settings.
- [Java 21 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): connectTimeout, proxy, SSL, redirects, executor.
- [Java 21 — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html): body ownership.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pools, responseTimeout, redirects.
- [Project Reactor — Core Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`/`Flux`, backpressure và cancellation.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET/POST, safe/idempotent semantics, status codes.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): framing and connection behavior.
- [OWASP — API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/): broken authorization và unsafe API consumption.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): endpoint allowlist, redirects và egress.
- [OpenTelemetry — HTTP Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/http/http-spans/): HTTP tracing conventions.

Các class/DTO và hợp đồng Catalog, Shipping, Billing trong bài là **ví dụ học tập**, không phải SDK/vendor endpoint thực. Các thư viện Spring/JDK/Netty có thay đổi theo version: luôn kiểm Javadoc của dependency đang triển khai, đặc biệt timeout/lifecycle/connector defaults. Phần QA học thuật chuyên sâu thuộc bước kiểm tra nội dung sau khi soạn tài liệu.

## 33. Ghi nhớ

1. **Transport configuration** sở hữu TLS, proxy, connection pool, connector, timeout kỹ thuật và lifecycle.
2. **HTTP adapter** sở hữu endpoint, method, headers, DTO, response/status/error mapping của upstream.
3. **Application orchestration** sở hữu thứ tự calls, idempotency, total deadline, business fallback, saga/reconciliation.
4. **Domain ports phải có kiểu và ngữ nghĩa**, không chỉ bọc một generic `invoke(url)`.
5. **Share transport không đồng nghĩa share token/cookie/cache state** giữa upstream hoặc tenants.
6. **Đóng body stream đúng ownership**, không để response leak khi gặp HTTP 404, size cap hoặc cancellation.
7. **HTTP timeout không chứng minh remote mutation thất bại**; POST có thể có unknown outcome.
8. **Retry phải theo method/idempotency contract và budget**, không bật trong nhiều layers.
9. **Không tự biến vendor HTTP status thành public API status**; use case/controller có contract riêng.
10. **Reactive clients cần reactive ownership**, không block event loop hoặc coi cancel là transaction rollback.
11. **Batch, cache và giới hạn fan-out thuộc quyết định ứng dụng**, client adapter thực thi protocol.
12. **Port fake tests kiểm nghiệp vụ; local HTTP tests kiểm adapter; transport integration tests kiểm mạng**.
13. **Observability phân biệt business operation, logical port call và physical HTTP attempt**.
14. **Refactor từng upstream, canary và đo correctness**, đặc biệt tránh shadow write/retry payment trùng.
15. **Sự tách lớp tốt làm lỗi dễ định vị**, security scope rõ và thay transport mà không đổi business rules.

Khi tầng tích hợp được tổ chức theo **cấu hình transport → client giao tiếp → điều phối nghiệp vụ**, mỗi thay đổi có một nơi sở hữu phù hợp: TLS/proxy/pool không lẫn vào Checkout, JSON/status của vendor không trở thành ngôn ngữ domain, và retry/payment outcomes không bị quyết định bởi một interceptor thiếu ngữ cảnh. Kiến trúc này giúp HTTP client dễ kiểm thử, quan sát, thay thế và chịu lỗi mạng bất thường mà vẫn giữ đúng ý nghĩa nghiệp vụ.











