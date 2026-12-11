# Cấu hình base URL, timeout và thông tin xác thực theo từng nhà cung cấp

## 1. Vì sao mỗi nhà cung cấp cần một cấu hình HTTP client riêng?

Một ứng dụng Order tích hợp Inventory, Billing và Shipping. Ba nhà cung cấp có những đặc điểm khác nhau:

| Provider | Base URL | Authentication | Network policy |
| --- | --- | --- | --- |
| Inventory | `https://inventory.partner-a.example` | OAuth 2.0 client credentials | Response nhanh, lưu lượng lớn |
| Billing | `https://billing.partner-b.example/api` | API key riêng | Response có thể chậm hơn, không retry POST mù |
| Shipping | `https://shipping.partner-c.example` | mTLS + client certificate | Timeout/handshake và certificate rotation riêng |

Nếu ứng dụng dùng một `RestClient`/`WebClient` global với base URL, token, timeout và retry dùng chung, lỗi cấu hình ở một provider có thể ảnh hưởng tất cả provider. Ví dụ:

- Token của Inventory bị gắn nhầm vào request Billing.
- Billing chậm khiến timeout toàn ứng dụng bị tăng, làm Inventory giữ connection quá lâu.
- Thay API key của Shipping làm thay đổi cấu hình của một client khác.
- Một redirect từ provider này khiến credentials bị gửi sang host khác.
- Retry policy cho GET bị áp nhầm vào lệnh thanh toán POST.
- Một connection pool dùng chung bị provider chậm chiếm hết capacity.

**Integration layer cần cấu hình theo từng provider và từng trust boundary.** Mỗi provider có base URL, credentials, timeout, pool, TLS, retry và observability policy riêng; adapter chịu trách nhiệm chuyển đổi giữa domain model và hợp đồng của provider.

Bài thuộc chương **Thiết kế tầng tích hợp** của module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**. Module học thiết kế HTTP client tin cậy từ URI, headers, methods, response, authentication, timeout, retry và connection management; thực hành JDK HttpClient, Spring RestClient/WebClient, xử lý lỗi và kiểm thử tình huống mạng bất thường.

Sau bài học, bạn có thể:

1. Thiết kế cấu hình typed, externalized và được validate cho từng provider.
2. Kiểm tra base URL, URI resolution, path prefix và ngăn URL do user điều khiển vượt trust boundary.
3. Tạo HTTP client có tên riêng cho từng provider bằng RestClient, WebClient và JDK HttpClient.
4. Phân biệt connect timeout, response/read timeout, pool-acquire timeout và overall deadline.
5. Quản lý API key, Basic credentials, OAuth 2.0 client credentials và mTLS an toàn.
6. Xử lý secret rotation, token refresh, multi-tenant identity và client lifecycle.
7. Thiết kế startup validation, observability, integration tests và rollout cấu hình.

> **Phạm vi:** Ví dụ dùng Java 17+, Spring Framework 6.x/Spring Boot 3.x, Jackson, JDK HttpClient và Reactor Netty. Tên API có thể khác theo minor version và HTTP connector. Code minh họa các ranh giới chính; dự án thực tế phải xác nhận connector, pool, timeout, TLS và OAuth implementation đúng dependency đang sử dụng. `SPECIAL_NOTE` của bài được truyền rỗng.

## 2. Cấu hình là một phần của hợp đồng tích hợp

Một provider configuration không chỉ là URL và password. Nó mô tả **đích đến, identity, ngân sách thời gian, giới hạn tài nguyên và chính sách lỗi**:

```mermaid
flowchart TD
    A["Provider configuration"] --> B["Destination"]
    A --> C["Authentication"]
    A --> D["Timeout / deadline"]
    A --> E["Connection pool"]
    A --> F["TLS / proxy"]
    A --> G["Retry / circuit breaker"]
    A --> H["Observability"]
    B --> I["Named HTTP client"]
    C --> I
    D --> I
    E --> I
    F --> I
    G --> J["Provider adapter"]
    H --> J
    I --> J
    J --> K["Domain service"]
```

Nên phân biệt:

- **Static provider configuration:** base URL, connect timeout, response timeout, pool size, token endpoint, auth mode, TLS trust policy.
- **Secret material:** API key, client secret, password, private key. Được cấp từ secret manager/secret volume/workload identity.
- **Per-request data:** business identifier, correlation ID, access token đã cấp, request deadline. Không ghi ngược vào global configuration.
- **Domain policy:** endpoint nào được gọi, method nào idempotent, amount/status semantics. Không để một config toggle vô tình thay business rules.

### 2.1. Một cấu trúc cấu hình minh họa

```yaml
integration:
  providers:
    inventory:
      base-url: https://inventory.partner-a.example
      connect-timeout: 2s
      response-timeout: 3s
      overall-timeout: 5s
      pool:
        max-connections: 80
        pending-acquire-timeout: 500ms
      auth:
        type: OAUTH2_CLIENT_CREDENTIALS
        registration-id: inventory
        token-refresh-skew: 60s
      retry:
        max-attempts: 2
        retryable-statuses: [502, 503, 504]

    billing:
      base-url: https://billing.partner-b.example/api
      connect-timeout: 3s
      response-timeout: 8s
      overall-timeout: 10s
      pool:
        max-connections: 30
        pending-acquire-timeout: 1s
      auth:
        type: API_KEY
        header-name: X-Partner-Key
        secret-ref: billing-api-key
      retry:
        max-attempts: 1
        retryable-statuses: []

    shipping:
      base-url: https://shipping.partner-c.example
      connect-timeout: 3s
      response-timeout: 6s
      overall-timeout: 8s
      auth:
        type: MTLS
        key-store-ref: shipping-client-identity
        trust-store-ref: shipping-trust
```

Đây là **schema do ứng dụng định nghĩa**, không phải các Spring Boot properties có sẵn tự động. Ứng dụng phải bind, validate và dùng các giá trị này để tạo đúng client/connector. `secret-ref`, `key-store-ref` và `trust-store-ref` là tên tham chiếu; chúng không chứa secret value.

### 2.2. Không dùng một `defaultTimeout` toàn cục cho mọi provider

Timeout cần phản ánh SLA, network path, payload size, operation type và caller deadline. Billing có thể có response chậm hơn Inventory; Shipping có thể tốn thời gian TLS handshake. Một global timeout có thể:

- Quá ngắn với provider chậm hợp lệ.
- Quá dài với provider nhanh nhưng đang lỗi, làm giữ thread/socket.
- Không tính thời gian chờ pool/token acquisition.
- Bỏ qua overall deadline của request từ caller.

**Mỗi provider có baseline riêng; mỗi operation có thể dùng deadline nhỏ hơn baseline đó.**

## 3. Externalize cấu hình nhưng giữ schema có kiểu

Không hardcode production URL/credentials trong Java:

```java
// Anti-pattern
RestClient client = RestClient.builder()
        .baseUrl("https://billing.partner-b.example")
        .defaultHeader("X-Partner-Key", "real-secret-value")
        .build();
```

Lựa chọn tốt hơn:

- Base URL và timeout đọc từ cấu hình môi trường.
- Credentials được lấy từ secret manager hoặc secret volume.
- Cấu hình được bind thành typed object (`URI`, `Duration`, enum, integer).
- Validation chạy khi startup để phát hiện cấu hình sai trước khi nhận traffic.
- Mỗi client được tạo từ một immutable provider configuration.
- Secret không xuất hiện trong `toString()`, logs, exception message hoặc metrics.

### 3.1. Cấu hình Spring Boot theo provider

Một record typed cho Inventory:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "integration.providers.inventory")
public record InventoryProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration responseTimeout,
        @NotNull Duration overallTimeout,
        @Valid @NotNull Pool pool,
        @Valid @NotNull Auth auth) {

    public record Pool(
            @Positive int maxConnections,
            @NotNull Duration pendingAcquireTimeout) {}

    public enum AuthType {
        OAUTH2_CLIENT_CREDENTIALS
    }

    public record Auth(
            @NotNull AuthType type,
            @NotBlank String registrationId,
            @NotNull Duration tokenRefreshSkew) {}
}
```

Đăng ký properties:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(InventoryProperties.class)
class InventoryConfiguration {}
```

Trong production nên bổ sung Bean Validation (`@Positive`, `@NotBlank`, custom validators) và constructor checks cho quan hệ giữa các field. `@NotNull` chỉ kiểm tra có giá trị, không bảo đảm duration dương, URL đúng host, pool size hợp lý hoặc token refresh skew phù hợp.

### 3.2. Dùng URI thay vì String cho base URL

Bind thành `URI` giúp kiểm tra cú pháp sớm. Tuy nhiên, `URI` hợp lệ về cú pháp **chưa chắc an toàn hoặc đúng contract**. Ví dụ `file:///etc/passwd`, `http://user:pass@host`, URL có fragment hoặc host tùy ý vẫn có thể parse được.

Tạo một validator riêng:

```java
import java.net.URI;

public final class ProviderUrlValidator {
    private ProviderUrlValidator() {}

    public static URI requireHttpsBaseUrl(URI uri) {
        if (uri == null
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null
                || uri.getQuery() != null
                || uri.getFragment() != null
                || !uri.equals(uri.normalize())
                || (uri.getPort() != -1
                    && (uri.getPort() < 1 || uri.getPort() > 65535))) {
            throw new IllegalArgumentException(
                    "Provider base URL is invalid");
        }
        return uri;
    }
}
```

Ví dụ này nhận **HTTPS base URL có host**, cho phép API prefix cố định trong path nhưng không có userinfo/query/fragment, dot-segment chưa normalize hoặc port sai. API prefix phải đến từ cấu hình provider đã phê duyệt, không từ caller; production còn cần allowlist host/port theo môi trường. Nếu muốn chỉ cho origin thuần, bổ sung rule từ chối path khác rỗng.

### 3.3. Không đưa secret vào base URL

Tránh:

```text
https://username:password@billing.partner-b.example/api
https://billing.partner-b.example/api?api_key=...
```

Credentials trong URL có thể xuất hiện trong exception, access log, tracing attributes, proxy logs và browser/history tooling. Dùng header/authenticator/credential provider đúng contract; secret chỉ được đưa vào request sau khi xác định destination đã được tin cậy.

## 4. Quy tắc base URL và URI resolution

Base URL có thể là origin thuần hoặc gồm API prefix:

```text
Origin:
  https://billing.partner-b.example

API prefix:
  https://billing.partner-b.example/api/v2

Endpoint:
  /invoices/{invoiceId}
```

Một lỗi phổ biến là ghép string:

```java
String url = baseUrl + "/" + path;
```

Nó dễ tạo `//`, bỏ prefix, encode sai path segment hoặc đưa ký tự đặc biệt vào query/path.

### 4.1. Leading slash có thể làm mất base path

Khi resolve URI tương đối:

```java
URI base = URI.create("https://billing.example/api/v2/");

System.out.println(base.resolve("invoices/42"));
// https://billing.example/api/v2/invoices/42

System.out.println(base.resolve("/invoices/42"));
// https://billing.example/invoices/42
```

Path bắt đầu bằng `/` thay thế path hiện tại từ root. Vì vậy, contract cần quy định API prefix nằm ở đâu và cách endpoint path được nối. Đừng phụ thuộc ngầm vào `RestClient.baseUrl`/`WebClient.baseUrl` để xử lý mọi combination; test URI cuối cùng.

### 4.2. Encode path segment, không encode cả URI tùy tiện

Một identifier có thể chứa dấu `/`, `?`, `%` hoặc Unicode. Nếu nó là một path segment, encode như **một segment**:

```java
import java.net.URI;
import org.springframework.web.util.UriComponentsBuilder;

URI base = URI.create("https://inventory.partner-a.example");
String sku = "part/blue 42";

URI target = UriComponentsBuilder.fromUri(base)
        .pathSegment("v1", "stocks", sku)
        .build()
        .encode()
        .toUri();
```

Không nối identifier trực tiếp vào path string. Đồng thời, không encode hai lần: `%2F` có thể thành `%252F`, làm provider nhận sai ID. Test encoded slash, Unicode, spaces, percent, reserved characters theo contract upstream.

### 4.3. Base URL do cấu hình quyết định, không do caller tùy ý

Không cho request truyền `baseUrl` tùy ý rồi dùng client service credentials gọi tới đó. Đây là đường SSRF và credential forwarding. Chọn provider từ registry/enum nội bộ; base URL lấy từ cấu hình được allowlist. Nếu use case thật sự cần dynamic destination (webhook/fetch URL), cần SSRF guard chuyên dụng, DNS/IP validation, redirect revalidation và egress policy độc lập.

### 4.4. Redirect có thể vượt trust boundary

Provider có thể trả `Location` sang host khác. Client có thể tự follow redirect tùy cấu hình; credentials, cookies hoặc signed headers có nguy cơ đi sai đích nếu implementation xử lý không đúng. Với service-to-service clients:

- Tắt auto redirect hoặc chỉ cho phép same-origin redirects đã validate.
- Revalidate scheme/host/port mỗi hop.
- Không forward Authorization/API key/client certificate tới host không được phép.
- Giới hạn số redirect và giữ overall deadline.
- Test 301/302/307/308 với cross-origin và HTTPS downgrade.

## 5. Mô hình provider registry và named adapters

Không truyền chuỗi tên tùy ý xuyên qua business logic. Tạo adapter cụ thể:

```java
public interface InventoryPort {
    Stock findStock(String sku);
}

public interface BillingPort {
    Invoice createInvoice(CreateInvoice command);
}

public interface ShippingPort {
    Shipment createShipment(CreateShipment command);
}
```

Mỗi adapter sở hữu:

- Provider base URL và endpoint paths.
- Provider authentication strategy.
- HTTP client/connector và connection pool riêng.
- Timeout/deadline và retry policy phù hợp operation.
- Mapping wire DTO ↔ domain model.
- Error classification và telemetry.

Domain service chỉ phụ thuộc `InventoryPort`, `BillingPort`, `ShippingPort`; không biết token endpoint, API key header hoặc Reactor Netty proxy configuration.

### 5.1. Registry không được chứa mutable credentials theo request

Một map `providerName -> ClientConfig` có thể immutable sau startup. Credentials được cấp thông qua credential/token provider có lifecycle rõ; không dùng singleton field kiểu `currentApiKey` rồi thay giá trị theo tenant hoặc request. Khi có nhiều identities, key client/cache theo registration/tenant identity và tách connection pools khi security boundary yêu cầu.

### 5.2. Provider selection phải là allowlist

Ví dụ:

```java
public enum ProviderId {
    INVENTORY,
    BILLING,
    SHIPPING
}
```

Không nhận `"https://some-host"` từ request rồi chọn client bằng URL. Input bên ngoài chỉ được chọn một provider ID đã được phê duyệt; server-side registry quyết định base URL và credentials.

## 6. Timeout: phân biệt từng giai đoạn của một outbound call

Một request thực tế có thể trải qua:

```text
Caller deadline
  -> chờ bulkhead / concurrency permit
  -> lấy token hoặc credential
  -> chờ connection pool
  -> DNS lookup
  -> TCP connect
  -> TLS handshake
  -> gửi request
  -> chờ response headers
  -> đọc response body
  -> decode / validate
```

Không có một timeout đơn lẻ nào tự động giới hạn mọi giai đoạn trên trong mọi HTTP stack.

| Timeout | Ý nghĩa | Ví dụ lỗi |
| --- | --- | --- |
| Pool acquire | Chờ connection/stream slot | Pool bão hòa |
| Connect | Mở TCP connection | Connection refused/timeout |
| TLS handshake | Thỏa thuận TLS/certificate | Handshake chậm |
| Response/read | Chờ phản hồi hoặc khoảng đọc I/O | Provider chậm/stream đứng |
| Request timeout | Giới hạn request theo semantics của client | Không nhận response đúng hạn |
| Token acquisition | Lấy/refresh access token | Authorization server chậm |
| Overall deadline | Tổng ngân sách của operation | Các bước riêng lẻ cộng lại vượt SLA |

### 6.1. Deadline phải giảm dần qua từng bước

Ví dụ caller cho phép tối đa 5 giây:

```text
T = 5,000 ms

Pool acquire         200 ms
Token cache/refresh  300 ms
Connect + TLS        700 ms
Response/body      2,000 ms
Decode/validation    100 ms
Remaining budget   1,700 ms
```

Nếu request phải retry, attempt sau dùng **remaining budget**, không nhận lại 5 giây từ đầu. Nếu token refresh tốn 1 giây và lần gọi provider đầu tốn 3 giây, chỉ còn 1 giây; retry 3 giây nữa sẽ vi phạm deadline dù từng timeout component riêng lẻ có vẻ hợp lệ.

### 6.2. Dùng monotonic clock để tính deadline

Không tính elapsed time bằng wall clock `Instant.now()` vì clock có thể được đồng bộ/điều chỉnh. Dùng `System.nanoTime()` cho khoảng thời gian:

```java
import java.time.Duration;

public final class Deadline {
    private final long deadlineNanos;

    private Deadline(long deadlineNanos) {
        this.deadlineNanos = deadlineNanos;
    }

    public static Deadline after(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException(
                    "Deadline budget must be positive");
        }
        return new Deadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = deadlineNanos - System.nanoTime();
        if (nanos <= 0) {
            throw new DeadlineExceededException();
        }
        return Duration.ofNanos(nanos);
    }
}

class DeadlineExceededException extends RuntimeException {}
```

Đây là helper minh họa trong một process; không truyền giá trị `nanoTime` qua network hoặc lưu như timestamp. Khi gọi downstream, truyền **remaining duration** và giữ một deadline logical cho operation. Cần xử lý overflow/maximum budget khi nhận duration từ caller; không cho client gửi deadline vô hạn hoặc tùy ý lớn.

### 6.3. Response timeout không nhất thiết là overall deadline

Một số transport định nghĩa response timeout là thời gian chờ response hoặc giới hạn giữa các lần đọc socket. Với streaming response, mỗi chunk có thể tới đúng hạn nhưng tổng stream kéo dài rất lâu. Dùng overall deadline ở layer operation để giới hạn tổng thời gian; dùng read/response timeout để phát hiện connection im lặng.

## 7. Tạo RestClient riêng cho từng provider

Với Spring Framework 6.1+, `RestClient` có thể dùng request factory dựa trên JDK HttpClient. Ví dụ Inventory:

```java
import java.net.http.HttpClient;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class InventoryHttpConfiguration {

    @Bean
    HttpClient inventoryJdkHttpClient(
            InventoryProperties properties) {
        return HttpClient.newBuilder()
                .connectTimeout(properties.connectTimeout())
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    @Bean
    RestClient inventoryRestClient(
            InventoryProperties properties,
            @Qualifier("inventoryJdkHttpClient")
            HttpClient inventoryJdkHttpClient,
            InventoryAuthInterceptor authInterceptor) {
        JdkClientHttpRequestFactory factory =
                new JdkClientHttpRequestFactory(
                        inventoryJdkHttpClient);
        factory.setReadTimeout(properties.responseTimeout());

        return RestClient.builder()
                .baseUrl(properties.baseUrl().toString())
                .requestFactory(factory)
                .requestInterceptor(authInterceptor)
                .build();
    }
}
```

`JdkClientHttpRequestFactory` là ví dụ cho Spring 6.1+; với Spring 6.0 hoặc connector khác, cấu hình timeout tương ứng khác nhau. `setReadTimeout`/request timeout của factory **không thay thế overall deadline** bao gồm token lookup, application queue, retries và decode. Hãy kiểm tra semantics của factory và JDK runtime đang dùng.

### 7.1. Qualifier cho nhiều client cùng type

Nếu application có nhiều `RestClient` beans, inject bằng tên/qualifier:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
class InventoryAdapter {
    private final RestClient client;

    InventoryAdapter(
            @Qualifier("inventoryRestClient")
            RestClient client) {
        this.client = client;
    }
}
```

Không dựa vào `@Primary` cho tất cả integration adapters: một adapter quên qualifier có thể âm thầm gọi nhầm provider. Với nhiều clients, tên bean/qualifier nên rõ theo provider và được test bằng context startup.

### 7.2. Request-specific deadline

Một `RestClient` bean được chia sẻ; timeout per-request phụ thuộc request factory và API connector. Nếu factory chỉ cấu hình timeout cố định, caller deadline nhỏ hơn phải được áp bằng wrapper/cancellation phù hợp hoặc dùng client/transport hỗ trợ per-request timeout. Không mutate shared factory timeout trên mỗi request vì requests đồng thời sẽ ghi đè cấu hình của nhau.

## 8. WebClient với Reactor Netty: pool, connect và response timeout

Ví dụ cấu hình riêng cho Inventory:

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
class InventoryWebClientConfiguration {

    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryConnectionProvider(
            InventoryProperties properties) {
        return ConnectionProvider.builder("inventory-pool")
                .maxConnections(
                        properties.pool().maxConnections())
                .pendingAcquireTimeout(
                        properties.pool().pendingAcquireTimeout())
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(5))
                .build();
    }

    @Bean
    WebClient inventoryWebClient(
            InventoryProperties properties,
            @Qualifier("inventoryConnectionProvider")
            ConnectionProvider inventoryConnectionProvider,
            InventoryAuthExchangeFilter authFilter) {
        HttpClient nettyClient = HttpClient
                .create(inventoryConnectionProvider)
                .option(
                        ChannelOption.CONNECT_TIMEOUT_MILLIS,
                        Math.toIntExact(
                                properties.connectTimeout()
                                        .toMillis()))
                .responseTimeout(properties.responseTimeout())
                .followRedirect(false);

        return WebClient.builder()
                .baseUrl(properties.baseUrl().toString())
                .clientConnector(
                        new ReactorClientHttpConnector(nettyClient))
                .filter(authFilter.filter())
                .build();
    }
}
```

API như `ConnectionProvider`, `responseTimeout` và redirect configuration phụ thuộc Reactor Netty version; `@Bean(destroyMethod="dispose")` giúp đóng pool theo application lifecycle. Không gọi `dispose()` sau mỗi request. Nếu Spring Boot tự quản lý shared resources, phải xác định rõ resource owner để không dispose hai lần hoặc để pool sống sau shutdown.

### 8.1. Áp overall deadline ở reactive operation

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<Stock> findStock(String sku, Duration remaining) {
    return inventoryWebClient.get()
            .uri("/v1/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(Stock.class)
            .timeout(remaining);
}
```

`Mono.timeout` giới hạn thời gian chờ publisher ở layer reactive. Khi timeout xảy ra, cancellation được gửi upstream; resource cleanup phụ thuộc connector/body consumption. Kiểm thử rằng socket/response/body được release. `remaining` phải là budget đã tính sau queue/token acquisition, không phải timeout mới được reset ở mỗi retry.

### 8.2. Pool acquire timeout là một phần của latency

Khi `pendingAcquireTimeout` hết hạn, request có thể thất bại **trước khi connect tới provider**. Phân loại đây là pool saturation, không gán thành Inventory connection timeout. Quan sát active/idle/pending connections, acquisition duration, response latency và concurrency để tìm nguyên nhân.

## 9. JDK HttpClient độc lập: connect timeout và request timeout

Với JDK HttpClient:

```java
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.time.Duration;
import java.net.URI;

HttpClient inventoryClient = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(
                "https://inventory.partner-a.example/v1/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(3))
        .GET()
        .build();
```

- `HttpClient.Builder.connectTimeout` áp dụng khi cần thiết lập connection mới.
- `HttpRequest.Builder.timeout` là timeout gắn với request theo semantics JDK; không coi là deadline cho toàn bộ business operation gồm token retrieval, retry/backoff và downstream processing.
- Client nên được reuse để tận dụng connection management; không tạo một `HttpClient` mới cho từng call.
- `followRedirects(NEVER)` phù hợp khi credentials phải ở đúng provider; nếu cần redirect, tự kiểm origin policy.

### 9.1. Async cancellation cần kiểm thử

Với `sendAsync`, caller timeout/cancel và network cancellation là các hành vi cần xác minh trên JDK version/runtime. `CompletableFuture.orTimeout` chỉ làm future hoàn tất exceptionally theo timeout; **không mặc định đồng nghĩa socket/HTTP exchange đã bị cancel**. Dùng cancellation API phù hợp và test resource cleanup, nhất là streaming body.

## 10. Connection pool và bulkhead theo provider

Pool riêng tạo isolation:

```mermaid
flowchart TD
    A["Order Service"] --> B["Inventory adapter"]
    A --> C["Billing adapter"]
    A --> D["Shipping adapter"]
    B --> E["Inventory pool: 80"]
    C --> F["Billing pool: 30"]
    D --> G["Shipping pool: riêng"]
    E --> H["Inventory host"]
    F --> I["Billing host"]
    G --> J["Shipping host"]
```

Nếu Billing chậm, connection pool Billing có thể bão hòa mà không chiếm hết pool Inventory. Tuy nhiên, pool riêng không tự giới hạn số request chờ ở application layer; nên có bulkhead/semaphore/queue bound phù hợp.

### 10.1. Chọn pool size theo concurrency và latency

Một điểm bắt đầu để ước lượng:

```text
Concurrent in-flight calls ≈ arrival rate × average latency

Ví dụ:
  40 calls/second × 0.5 second ≈ 20 concurrent calls
```

Đây là Little's Law cho hệ thống ổn định, **không phải công thức chọn pool size cuối cùng**. Cần đo p95/p99, burst, HTTP/2 multiplexing, provider quota, connection reuse, retries và per-route constraints. Pool quá lớn có thể làm upstream quá tải; pool quá nhỏ gây pending acquire timeout.

### 10.2. Max connection không phải max concurrent request

HTTP/2 có thể multiplex nhiều streams trên một TCP connection; HTTP/1.1 thường dùng connection khác nhau cho concurrent exchanges tùy pool. Ý nghĩa `maxConnections` phụ thuộc transport/protocol. Kiểm tra connector thực tế và giới hạn concurrency ở application layer theo provider quota.

### 10.3. Không tạo client mỗi request

Tạo client mỗi request gây:

- Mất connection reuse và TLS session reuse.
- Tăng DNS/TCP/TLS handshakes.
- Tăng ephemeral port/socket pressure.
- Khó quản lý lifecycle và leak.
- Làm cấu hình timeout/proxy/auth không nhất quán.

Tạo client ở startup/configuration lifecycle, reuse cho provider, đóng/dispose khi application shutdown.

## 11. Chọn authentication strategy theo hợp đồng provider

Không có một authentication mechanism chung cho mọi đối tác:

| Mechanism | Credential đặt ở đâu | Thành phần Java thường dùng | Lưu ý |
| --- | --- | --- | --- |
| API key | Header riêng hoặc contract-defined query (ưu tiên header) | Request interceptor/filter | Key riêng cho provider; rotate có kiểm soát |
| Basic | `Authorization: Basic ...` | Authenticator/credential provider | Chỉ qua TLS; không tự tạo header loggable |
| OAuth 2.0 client credentials | `Authorization: Bearer ...` | Spring Security OAuth2 client manager/token provider | Cache, refresh, scope/audience riêng |
| mTLS | Client certificate/private key trong TLS handshake | `SSLContext`/`KeyManager` | Không thay thế authorization ở HTTP layer |
| Signed request | Signature header/canonical request | Provider-specific signer | Clock skew, canonicalization, key version |

Mỗi provider config phải khai báo rõ `auth.type`; không suy luận mechanism từ tên header hoặc response 401. **401 từ origin**, **407 từ proxy** và **TLS handshake failure** là ba lỗi ở ba lớp khác nhau.

### 11.1. Credentials gắn với provider, không gắn với toàn ứng dụng

Ví dụ:

```text
Inventory:
  OAuth registration = inventory
  scopes = inventory.read

Billing:
  API key reference = billing-api-key

Shipping:
  client identity = shipping-client-certificate
```

Không dùng chung một bearer token hoặc API key chỉ vì ba dịch vụ thuộc cùng một doanh nghiệp. Token có audience, scope, issuer, expiration và tenant context; API key có quyền và quota riêng.

### 11.2. Tách origin credentials khỏi proxy credentials

Nếu outbound đi qua forward proxy:

- `Authorization` xác thực với origin.
- `Proxy-Authorization` xác thực với proxy.
- mTLS certificate xác thực TLS client identity ở handshake.

Không đưa proxy password vào origin header, không dùng origin bearer token để trả 407, và không ghi bất kỳ giá trị nào trong logs.

## 12. API key: cấp phát theo provider và chỉ gắn vào đúng host

Tạo abstraction cho credential:

```java
public interface ApiKeyProvider {
    String currentKey();
}

public final class BillingApiKeyInterceptor
        implements org.springframework.http.client.ClientHttpRequestInterceptor {
    private final ApiKeyProvider keyProvider;

    public BillingApiKeyInterceptor(ApiKeyProvider keyProvider) {
        this.keyProvider = keyProvider;
    }

    @Override
    public org.springframework.http.client.ClientHttpResponse intercept(
            org.springframework.http.HttpRequest request,
            byte[] body,
            org.springframework.http.client.ClientHttpRequestExecution execution)
            throws java.io.IOException {
        String key = keyProvider.currentKey();
        if (key == null || key.isBlank()) {
            throw new IllegalStateException(
                    "Billing API credential is unavailable");
        }
        request.getHeaders().set("X-Partner-Key", key);
        return execution.execute(request, body);
    }
}
```

Interceptor chỉ được đăng ký vào **Billing RestClient**. Không dùng nó cho Inventory hoặc client global. `ApiKeyProvider` có thể đọc secret từ secret manager/cache; tránh gọi secret manager đồng bộ trên mỗi request nếu gây latency, nhưng phải hỗ trợ refresh/rotation theo lifecycle.

### 12.1. Validate destination trước khi gắn API key

Không gắn key vào một request có thể đổi host do caller điều khiển hoặc redirect. Client phải dùng base URL allowlisted và policy redirect chặt. Nếu interceptor áp dụng cho mọi URI, thêm kiểm tra origin theo provider config hoặc đảm bảo URI được tạo hoàn toàn bởi adapter đáng tin cậy.

### 12.2. Query API key chỉ khi provider bắt buộc

Một số legacy API yêu cầu query key. Query string thường xuất hiện trong access logs, proxy logs, tracing attributes và exception message. Nếu không thể thay đổi provider contract:

- Chỉ dùng HTTPS.
- Tắt/log-sanitize raw URI ở mọi layer.
- Không theo redirect cross-origin.
- Không ghi URL vào error message/metrics.
- Có migration plan chuyển sang header hoặc OAuth.

## 13. Basic authentication: header được tạo ở đúng boundary

Basic auth là base64 encoding của username/password, **không phải encryption**. Chỉ dùng qua TLS và theo provider contract:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpHeaders;

String username = credentialProvider.username();
char[] password = credentialProvider.password();

// API này nhận String; tránh log headers hoặc giá trị đã encode.
String basic = HttpHeaders.encodeBasicAuth(
        username,
        new String(password),
        StandardCharsets.UTF_8);

headers.set(HttpHeaders.AUTHORIZATION, basic);
```

Ví dụ cho thấy ranh giới tạo header; `char[]` có thể giúp quản lý vòng đời trong một số secret providers nhưng khi chuyển sang `String` thì không thể xóa nội dung khỏi immutable string. Nếu transport hỗ trợ credential provider/authenticator, ưu tiên cơ chế đó để tránh tự giữ chuỗi lâu dài. Không ghi header đã encode — Base64 decode được.

### 13.1. Basic auth không được gửi qua redirect tùy tiện

Nếu server trả redirect sang một origin khác, không tự copy `Authorization`. Dùng `NEVER` redirect hoặc allowlist same-origin và revalidate destination. Cross-origin redirects phải được xem như một lần tích hợp mới, có policy credentials riêng.

## 14. OAuth 2.0 client credentials: token lifecycle là một dependency

Service-to-service OAuth thường gồm:

```mermaid
sequenceDiagram
    participant A as Order Adapter
    participant T as Token Provider
    participant AS as Authorization Server
    participant P as Inventory API
    A->>T: token(registration=inventory, scope=inventory.read)
    T->>T: Kiểm tra cache + expiry skew
    alt Token còn hợp lệ
        T-->>A: Cached access token
    else Cần cấp mới
        T->>AS: Client credentials grant
        AS-->>T: Access token + expires_in
        T->>T: Cache theo registration/scope/audience
        T-->>A: Access token
    end
    A->>P: Authorization: Bearer token
    P-->>A: Response
```

Token provider cần:

- Client registration và token endpoint đúng provider.
- Scope/audience/resource parameter theo hợp đồng.
- Secret client lấy từ secret store, không hardcode.
- Cache theo identity tuple (registration, client, scope, audience/tenant nếu cần).
- Refresh trước expiry với safety skew.
- Đồng bộ concurrent refresh (single-flight) để tránh token storm.
- Timeout/retry riêng cho authorization server.
- Không log access token, client secret hoặc raw token response.

### 14.1. Spring Security OAuth2 client manager

Với Spring Security, có thể dùng `OAuth2AuthorizedClientManager` cho RestClient interceptor:

```java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;

public final class InventoryOAuthInterceptor {
    private final OAuth2AuthorizedClientManager manager;

    public InventoryOAuthInterceptor(
            OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    public ClientHttpRequestInterceptor interceptor() {
        return (request, body, execution) -> {
            OAuth2AuthorizeRequest authorizeRequest =
                    OAuth2AuthorizeRequest
                            .withClientRegistrationId("inventory")
                            .principal("order-service")
                            .build();
            OAuth2AuthorizedClient authorized =
                    manager.authorize(authorizeRequest);
            if (authorized == null
                    || authorized.getAccessToken() == null) {
                throw new IllegalStateException(
                        "Inventory authorization unavailable");
            }
            request.getHeaders().setBearerAuth(
                    authorized.getAccessToken().getTokenValue());
            return execution.execute(request, body);
        };
    }
}
```

Đây là skeleton: cần cấu hình đúng manager/client registration cho `client_credentials` và `AuthorizedClientService` phù hợp service application. Với reactive WebClient, dùng reactive authorized-client manager/filter tương ứng, không gọi blocking manager trên event loop. Cấu hình registration phải dùng client ID/secret được inject an toàn; manager xử lý lifecycle/cache theo cấu hình thực tế.

### 14.2. Token endpoint là một provider khác

Token acquisition có thể thất bại do DNS/TLS/timeout/invalid client/scope. Phân loại riêng:

| Lỗi | Ý nghĩa | Hành vi |
| --- | --- | --- |
| Token endpoint connect timeout | Authorization server không reachable | Fail theo deadline; có thể retry giới hạn |
| `invalid_client` | Client identity/secret sai | Không retry liên tục; alert/rotate |
| `invalid_scope` | Cấu hình scope sai | Fail fast, sửa config |
| `invalid_grant` | Grant không hợp lệ theo flow | Điều tra registration/identity |
| Token hết hạn | Cache/lifecycle issue hoặc provider reject | Reauthorize đúng flow một lần nếu policy cho phép |
| Resource server 403 | Token có thể hợp lệ nhưng thiếu quyền | Không refresh vô hạn |

**401 không phải lúc nào cũng có nghĩa token hết hạn.** Có thể sai audience, issuer, signature, clock skew hoặc credentials. Chỉ refresh một lần khi response/contract chỉ rõ token invalid/expired và request replay an toàn.

### 14.3. Không để token refresh làm recursive authentication

Token client không được dùng chính Inventory `WebClient` có OAuth filter để gọi token endpoint; nếu không, token provider lại cần token để lấy token. Tạo **token HTTP client riêng**, không gắn resource-server bearer filter, với TLS, timeout và credentials riêng.

### 14.4. Không cache token bằng một biến static toàn cục

Token cache cần key theo registration/client/scope/audience/tenant identity. Một static `currentToken` có thể gửi token tenant A cho tenant B hoặc Inventory token sang Billing. Dùng Spring Security authorized client manager/cache phù hợp hoặc một token provider có key rõ ràng, concurrency-safe và eviction policy.

## 15. mTLS: client identity và server trust là hai cấu hình khác nhau

Với mutual TLS:

- **KeyStore/KeyManager:** client certificate + private key mà ứng dụng trình ra.
- **TrustStore/TrustManager:** CA/certificate mà client tin cậy để xác minh server (hoặc proxy TLS).
- **Hostname verification:** kiểm tra certificate đúng hostname đích.
- **HTTP authorization:** API vẫn có thể yêu cầu bearer token, API key hoặc role sau TLS.

Không nhầm “TLS handshake thành công” với “đã được phép gọi endpoint”. mTLS xác thực client identity ở transport layer; authorization nghiệp vụ vẫn do API quyết định.

### 15.1. SSLContext riêng cho provider

JDK HttpClient có thể dùng SSLContext đã cấu hình theo provider:

```java
import java.net.http.HttpClient;
import javax.net.ssl.SSLContext;
import java.time.Duration;

SSLContext shippingSslContext =
        shippingTlsMaterial.buildSslContext();

HttpClient shippingClient = HttpClient.newBuilder()
        .sslContext(shippingSslContext)
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
```

`shippingTlsMaterial.buildSslContext()` là factory của ứng dụng đọc key/trust material từ secret/certificate provider và tạo `KeyManager`/`TrustManager`; không dùng trust-all hoặc `NoopHostnameVerifier`. Không chia sẻ private key giữa providers nếu security model yêu cầu identities tách biệt.

### 15.2. Rotation certificate

Certificate có expiry/rotation schedule. Theo dõi not-after, issuer, serial/key version và expiry alert mà không log private key. Khi rotate:

1. Nạp certificate mới và xác minh chain/hostname/client identity.
2. Nếu provider hỗ trợ overlap, rollout trust/identity theo giai đoạn.
3. Rebuild/reload SSLContext/client theo khả năng của transport.
4. Warm up và kiểm tra handshake.
5. Loại certificate cũ sau khi tất cả replicas chuyển đổi.

Không mặc định thay file keystore trên disk làm SSLContext hiện hữu tự reload. Nhiều clients giữ TLS context trong memory; cần lifecycle/recreation có kiểm soát.

## 16. Secret management và rotation không làm gián đoạn traffic

Base URL và timeout thường có thể đặt trong config map/environment. API key, client secret, password và private key phải có **secret lifecycle** riêng:

```mermaid
flowchart LR
    A["Secret manager / workload identity"] --> B["Credential provider"]
    B --> C["Immutable provider client"]
    C --> D["Outbound request"]
    A --> E["Rotation event"]
    E --> B
    B --> F["Refresh/rebuild policy"]
    F --> C
```

### 16.1. Không commit secret vào application.yml

Ví dụ placeholder:

```yaml
integration:
  providers:
    billing:
      base-url: https://billing.partner-b.example
      auth:
        type: API_KEY
        header-name: X-Partner-Key
        api-key: BILLING_API_KEY_INJECTED_BY_SECRET_PROVIDER
```

`BILLING_API_KEY_INJECTED_BY_SECRET_PROVIDER` là placeholder cho giá trị được inject từ secret provider của môi trường triển khai; nó không được lưu trong repository, Docker image, build args, source map hoặc log config dump. Với Kubernetes, có thể dùng Secret volume, external secrets integration hoặc workload identity; mỗi cách có threat model và RBAC riêng.

### 16.2. Secret reference khác secret value

Một cấu hình có thể chỉ lưu `secret-ref: billing-api-key`; credential provider giải quyết reference thành secret runtime. Ưu điểm:

- Cấu hình deployment không cần chứa credential.
- Có thể rotate secret mà không đổi source.
- Audit việc ai/ứng dụng nào truy cập secret.
- Có thể tách quyền đọc secret theo workload/provider.

Nhưng secret reference cũng cần validation: reference phải tồn tại, workload có quyền đọc và secret version đúng. Không in resolved value trong startup diagnostics.

### 16.3. Rotation API key theo hai-phase

Nếu provider cho phép đồng thời key cũ/mới:

1. Provider phát hành key mới, key cũ còn hiệu lực trong overlap window.
2. Secret manager cập nhật version mới.
3. Credential provider refresh key và các replicas bắt đầu dùng key mới.
4. Smoke test từng provider/replica, theo dõi 401/403.
5. Provider revoke key cũ sau khi rollout hoàn tất.
6. Ghi audit event chỉ gồm key reference/version, không ghi key value.

Nếu provider chỉ cho một key active, cần coordinated cutover và rollback plan; không tự thử cả key cũ/mới vô hạn trên mỗi request.

### 16.4. Rotation không nên mutate shared headers

Không làm:

```java
// Anti-pattern: shared mutable client state
sharedHeaders.set("X-Partner-Key", newKey);
```

Thay đổi `defaultHeader`/shared mutable state khi request đồng thời có thể tạo race hoặc request dùng key cũ/mới không xác định. Dùng `ApiKeyProvider.currentKey()` lấy snapshot credential cho mỗi request, hoặc rebuild client/config atomically theo cơ chế có kiểm soát.

### 16.5. Credential outage và stale secret

Nếu secret manager tạm unavailable, policy phải xác định:

- Có tiếp tục dùng credential đã cache còn hợp lệ không?
- Cache tối đa bao lâu?
- Khi hết hạn, fail fast hay degraded mode?
- Có alert theo secret reference/version không?

Không cache password/API key vô hạn chỉ để “service vẫn chạy”. Với token đã expiry, không tiếp tục dùng sau expiry vì có thể gây 401 storm và vi phạm security contract.

## 17. Startup validation: fail fast trước khi nhận traffic

Một ứng dụng nên validate toàn bộ provider config khi startup:

| Nhóm | Kiểm tra |
| --- | --- |
| Base URL | Absolute URI, HTTPS ở production, host allowlist, port/path hợp lệ, không userinfo/query/fragment |
| Timeout | Dương, có upper bound, overall timeout đủ cho component budget |
| Pool | Max connections dương, pending queue bounded, idle/lifetime hợp lý |
| Auth type | Được hỗ trợ và có đúng fields bắt buộc |
| Secret reference | Tồn tại, workload có quyền, secret version đọc được |
| OAuth | Token URI HTTPS/allowlisted, registration/scope/audience rõ |
| mTLS | KeyStore/trust material parse được, certificate còn hạn, hostname verification bật |
| Retry | Max attempts bounded, statuses rõ, method/idempotency phù hợp |
| Redirect | Policy rõ, không forward credentials cross-origin |
| Observability | Upstream alias/route template/error category có bounded cardinality |

### 17.1. Validate quan hệ giữa các timeout

Ví dụ:

```java
static void validateTimeouts(
        Duration connect,
        Duration response,
        Duration overall) {
    if (connect == null || response == null || overall == null
            || connect.isZero() || connect.isNegative()
            || response.isZero() || response.isNegative()
            || overall.isZero() || overall.isNegative()) {
        throw new IllegalArgumentException(
                "Timeouts must be positive");
    }
    if (connect.compareTo(overall) >= 0
            || response.compareTo(overall) > 0) {
        throw new IllegalArgumentException(
                "Component timeout exceeds overall budget");
    }
}
```

Đây là baseline minh họa, không phải mọi flow đều cần connect timeout nhỏ hơn overall; token acquisition, TLS handshake, pool wait và retry còn cần budget riêng. Một phép cộng component timeout cũng có thể lớn hơn overall vì không phải mọi giai đoạn chạy tuần tự hoặc đều sử dụng hết budget. Validate theo **operation budget model** thực tế, không chỉ cộng các con số.

### 17.2. Validate auth type bằng discriminated configuration

Nếu `auth.type=API_KEY`, cần header name hợp lệ và secret reference; nếu `OAUTH2_CLIENT_CREDENTIALS`, cần registration/token endpoint/scope; nếu `MTLS`, cần key/trust references. Không cho config vừa API key vừa OAuth credentials mà không có precedence rõ. Unknown auth type phải làm startup **fail closed**, không silently chuyển sang no-auth.

### 17.3. Không gọi provider trong startup để “test credential” vô hạn

Một readiness/smoke check có thể hữu ích, nhưng startup không nên phụ thuộc mọi provider luôn online nếu service vẫn có thể phục vụ request khác. Tách:

- **Configuration validation:** local checks, secret reference access và client construction.
- **Liveness:** process còn sống.
- **Readiness:** ứng dụng sẵn sàng theo policy; có thể đánh giá dependency critical.
- **Provider health:** health indicator riêng theo provider, có timeout và cache để không spam.

Không làm một provider không critical khiến toàn service restart loop. Ngược lại, provider critical cho payment có thể cần fail readiness khi credentials không hợp lệ.

## 18. Retry policy theo provider và operation

Timeout/retry không phải thuộc tính chung cho mọi request:

| Operation | Retry considerations |
| --- | --- |
| Inventory GET stock | Thường idempotent; có thể retry một số network/502/503/504 trong deadline |
| Billing POST create payment | Cần idempotency key và provider contract; không retry mù khi outcome unknown |
| Shipping POST create label | Xác nhận idempotency/replay contract; tránh tạo nhãn trùng |
| OAuth token request | Retry giới hạn với network/transient errors; invalid_client/scope không retry |
| API key 401/403 | Thường config/permission issue; không retry liên tục |
| mTLS handshake failure | Certificate/trust/config issue; retry không sửa được |

### 18.1. Retry budget phải nằm trong overall deadline

Ví dụ:

```text
Overall deadline: 5 seconds

Attempt 1: 1.2 s
Backoff:    0.2 s
Attempt 2: 1.5 s
Remaining:  2.1 s
```

Attempt sau chỉ được chạy nếu đủ remaining budget. Dùng exponential backoff có jitter và max attempts nhỏ; không nhân số retries qua nhiều tầng (HTTP client + service mesh + gateway + caller) mà không tính tổng attempts.

### 18.2. Timeout sau POST có outcome không xác định

Client timeout không chứng minh provider chưa xử lý request. Provider có thể đã charge/payment/created shipment rồi response bị mất. Cần idempotency key ổn định cho logical operation, query trạng thái hoặc reconciliation endpoint. Không phát một idempotency key mới ở mỗi retry nếu mục tiêu là tránh duplicate side effects.

### 18.3. Retry auth refresh tối đa có giới hạn

Khi resource server trả 401:

1. Phân biệt token expired/invalid với audience/scope/config error theo contract.
2. Invalidate/refresh token đúng registration một lần nếu được phép.
3. Replay request chỉ khi method/body replayable và operation idempotent hoặc có idempotency key.
4. Không lặp refresh khi response tiếp tục 401.
5. 403 thiếu quyền không phải trigger refresh mặc định.

### 18.4. Circuit breaker và bulkhead theo dependency

Inventory và Billing có error rate/latency khác nhau; nên có circuit breaker/bulkhead theo provider hoặc dependency route. Không gom 401 auth configuration, 400 validation và 503 availability thành một lỗi chung. Breaker cần bỏ qua business 4xx theo policy và ghi nhận đúng transport/5xx failures.

## 19. Observability theo provider, không để lộ credentials

Một HTTP client production cần biết request đang gọi provider nào và lỗi xảy ra ở giai đoạn nào. Log/metrics nên dùng metadata đã chuẩn hóa:

| Field/metric | Ví dụ | Mục đích |
| --- | --- | --- |
| `provider` | `inventory`, `billing`, `shipping` | Phân biệt dependency |
| `operation` | `get-stock`, `create-invoice` | Business operation |
| `route` | `/v1/stocks/{sku}` | Không chứa identifier động |
| `auth_type` | `OAUTH2_CLIENT_CREDENTIALS` | Chẩn đoán cấu hình |
| `timeout_phase` | `POOL_ACQUIRE`, `CONNECT`, `RESPONSE` | Phân biệt giai đoạn |
| `status_class` | `2xx`, `4xx`, `5xx` | Phân loại HTTP |
| `error_category` | `TOKEN_EXPIRED`, `TLS_FAILURE` | Phân loại nguyên nhân |
| `duration_ms` | `84` | Latency |
| `attempt` | `1` | Retry count |
| `pool_pending` | `3` | Saturation |
| `credential_version` | `billing-key-v7` | Theo dõi rotation, nếu được phép |

### 19.1. Không đưa secrets vào logs hoặc metric labels

Không ghi:

- API key, Bearer token, Basic header, client secret hoặc password.
- Private key, raw certificate key material hoặc token response.
- Query string chứa credentials, full URL user-provided hoặc raw request/response body.
- Raw exception message nếu nó có thể chứa URI/header/body.
- Tenant ID/customer ID/request ID làm metric label có cardinality cao.

Có thể ghi `secret_reference` hoặc version alias nếu tổ chức cho phép, nhưng không ghi secret value. Tránh `toString()` trên properties object chứa secret.

### 19.2. Log một failure event có cấu trúc

```java
log.warn(
        "provider_call_failed provider={} operation={} "
        + "route={} phase={} category={} attempt={} duration_ms={}",
        "billing",
        "create-invoice",
        "/v1/invoices",
        "RESPONSE",
        "UPSTREAM_TIMEOUT",
        1,
        elapsedMillis);
```

Không log request object để có thêm thông tin. Route template/upstream alias đến từ adapter config; không lấy raw path do caller điều khiển. Redact headers/body ở mọi logger layer, bao gồm HTTP wire logger và tracing instrumentation.

### 19.3. Metrics phải bounded cardinality

Metric tags nên dùng tập giá trị hữu hạn: provider ID, operation name, route template, method, status class, auth type, error category. Không dùng raw base URL có tenant host, API key version tùy ý, access token, full URI hoặc ID theo từng request làm label.

### 19.4. Theo dõi config drift và secret rotation

Có thể ghi config fingerprint đã loại secret (ví dụ hash của normalized non-secret fields) để phát hiện replica chạy cấu hình khác nhau. Không hash secret rồi log fingerprint nếu điều đó tạo side-channel/credential correlation không được phê duyệt. Theo dõi key version/reference alias và deployment version thay cho secret value.

## 20. Cấu hình theo môi trường và triển khai

Local, CI, staging và production có network/credentials khác nhau; giữ cùng schema và thay values qua nguồn cấu hình được kiểm soát:

| Môi trường | Base URL | Credentials | Timeout/diagnostics |
| --- | --- | --- | --- |
| Local | Sandbox/mock server | Test credentials giả | Ngắn, wire debug chỉ với dữ liệu giả |
| CI | Test fixture/container | Secret ephemeral | Deterministic timeout, không dùng production secret |
| Staging | Provider sandbox/staging | Staging identity riêng | Gần production, test rotation/TLS |
| Production | Host allowlisted | Secret manager/workload identity | SLO-based, wire/body logging tắt mặc định |

### 20.1. Profile không được mang theo production secret vào CI

Không copy `application-prod.yml` chứa resolved secrets sang test. Dùng placeholder/reference và secret store riêng. CI credentials phải có scope/quota thấp, có thể revoke tự động và chỉ truy cập sandbox.

### 20.2. Container environment và secret injection

Một deployment có thể đưa non-secret config vào environment:

```yaml
env:
  - name: INVENTORY_BASE_URL
    value: "https://inventory.partner-a.example"
  - name: INVENTORY_CONNECT_TIMEOUT
    value: "2s"
  - name: INVENTORY_RESPONSE_TIMEOUT
    value: "3s"
  - name: BILLING_API_KEY
    valueFrom:
      secretKeyRef:
        name: billing-credentials
        key: api-key
```

Đây là đoạn env minh họa trong Kubernetes container spec, không phải manifest hoàn chỉnh. Secret env có thể xuất hiện trong process inspection/diagnostics; tùy môi trường có thể dùng secret volume/external secret integration/workload identity. Không in toàn bộ environment khi debug.

### 20.3. Không giả mọi HTTP stack đọc cùng environment proxy

Nếu deployment có `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, không suy ra mọi JDK/Apache/OkHttp/Reactor Netty clients đều đọc cùng semantics. Cấu hình proxy theo từng transport/client đã chọn và test route thực tế. Proxy credentials tách khỏi provider origin credentials.

### 20.4. Một ứng dụng có thể cần nhiều client cho cùng provider

Ví dụ Billing có token endpoint và resource API:

- `billingTokenClient`: chỉ gọi authorization server, không gắn resource bearer interceptor.
- `billingResourceClient`: gọi Billing API, gắn bearer/API-key theo contract.

Hai clients có thể có timeout, base URL, TLS trust và connection pool khác nhau. Đừng dùng resource client để gọi token endpoint rồi tạo authentication recursion.

## 21. Kiểm thử cấu hình trước khi rollout

Kiểm thử cần chứng minh **client thật dùng đúng cấu hình**, không chỉ kiểm tra object properties đã bind:

1. Base URL đúng provider và path prefix không bị mất.
2. Inventory request chỉ mang Inventory credentials.
3. Billing API key không xuất hiện ở Inventory/Shipping logs hoặc requests.
4. Redirect cross-origin không nhận Authorization/API key.
5. Connect timeout, response timeout và overall deadline được phân biệt.
6. Pool acquire timeout và resource cleanup hoạt động.
7. Token cache refresh đúng registration/scope/audience.
8. Secret rotation chuyển key/certificate theo lifecycle.
9. mTLS dùng đúng client certificate và truststore.
10. Unknown auth type/URL/timeout config làm startup fail.
11. Retry không vượt overall deadline hoặc tạo duplicate POST.
12. Observability không ghi secret/raw URL/body.

### 21.1. Unit test base URL validation

```java
import static org.junit.jupiter.api.Assertions.*;

import java.net.URI;
import org.junit.jupiter.api.Test;

class ProviderUrlValidatorTest {
    @Test
    void acceptsAllowlistedHttpsOriginShape() {
        URI uri = ProviderUrlValidator.requireHttpsBaseUrl(
                URI.create("https://inventory.example.com/api/v1/"));
        assertEquals("inventory.example.com", uri.getHost());
        assertEquals("/api/v1/", uri.getPath());
    }

    @Test
    void rejectsHttpInProductionPolicy() {
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create("http://inventory.example.com")));
    }

    @Test
    void rejectsUserInfoAndQuery() {
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create(
                                "https://user:pass@inventory.example.com")));
        assertThrows(IllegalArgumentException.class,
                () -> ProviderUrlValidator.requireHttpsBaseUrl(
                        URI.create(
                                "https://inventory.example.com?key=secret")));
    }
}
```

Validator mẫu kiểm hình dạng URI, chưa kiểm host allowlist cụ thể. Bổ sung expected host/port per environment và test `localhost`, IP literal, trailing dot, IDN/punycode, IPv6, alternate port và host lookalike.

### 21.2. Integration test chứng minh không gửi nhầm credentials

Dùng MockWebServer/WireMock hoặc test HTTP server riêng:

```java
// Pseudocode: start hai local mock servers với ports khác nhau.
inventoryServer.enqueue(response(200, "{\"available\":5}"));
billingServer.enqueue(response(200, "{\"invoiceId\":\"inv-42\"}"));

inventoryAdapter.findStock("SKU-42");
billingAdapter.createInvoice(command);

RecordedRequest inventory = inventoryServer.takeRequest();
RecordedRequest billing = billingServer.takeRequest();

assertNotNull(inventory.getHeader("Authorization"));
assertNull(inventory.getHeader("X-Partner-Key"));
assertNotNull(billing.getHeader("X-Partner-Key"));
assertNull(billing.getHeader("Authorization"));
```

Đây là pseudocode cho test harness; dùng credentials giả và assert chính xác header/body đã được gửi. Thêm test sai provider/base URL/redirect để chứng minh key không rời trust boundary.

### 21.3. Kiểm thử timeout với server có thể điều khiển

Fake server có thể:

- Không accept TCP hoặc đóng socket ngay.
- Chấp nhận kết nối nhưng delay response headers.
- Gửi headers rồi stream body nhỏ giọt.
- Gửi response body lớn hoặc không kết thúc.
- Trả 429/503 và `Retry-After`.
- Redirect sang host khác.

Assert timeout phase, total elapsed time, retry attempts, cancellation, pool leased/pending sau failure và body/connection cleanup. Không chỉ `assertThrows` rồi kết luận network resource đã được release.

### 21.4. Kiểm thử OAuth token refresh và concurrent calls

Fake authorization server trả token có expiry ngắn; tạo nhiều concurrent requests:

- Chỉ một refresh được thực hiện cho cùng cache key nếu single-flight được thiết kế.
- Token cache không dùng chung giữa registration/scope/audience/tenant.
- Khi token hết hạn, refresh theo skew.
- `invalid_client` không tạo vòng retry vô hạn.
- Resource server 401 không trigger refresh liên tục.
- Token endpoint không gọi qua resource client có bearer filter.
- Không có token/client secret trong captured logs/traces.

### 21.5. Kiểm thử mTLS

Trong test environment, dùng CA/certificate giả có lifecycle riêng:

- Server chỉ chấp nhận client cert đúng provider.
- Client từ chối server certificate không trusted hoặc hostname sai.
- Certificate hết hạn dẫn tới lỗi TLS rõ ràng.
- Client cert mới hoạt động sau rotation/rebuild SSLContext.
- Inventory client không trình certificate của Shipping.

Không dùng production private key trong test fixtures và không bật trust-all để test chạy qua.

## 22. Phân loại lỗi theo provider và giai đoạn

Khi gọi nhiều provider, exception tổng quát như `ResourceAccessException` hoặc `WebClientRequestException` chưa đủ để quyết định retry/fallback. Chuẩn hóa error category ở adapter:

| Category | Nguồn | Ví dụ | Retry mặc định |
| --- | --- | --- | --- |
| `CONFIG_INVALID` | Startup/config | Base URL sai, timeout âm | Không |
| `SECRET_UNAVAILABLE` | Secret provider | Không đọc được API key | Không retry request vô hạn |
| `AUTH_TOKEN_FAILURE` | Authorization server | `invalid_client`, token endpoint timeout | Tùy subtype; bounded |
| `ORIGIN_UNAUTHORIZED` | Provider API | 401 | Refresh một lần nếu đúng expired-token contract |
| `ORIGIN_FORBIDDEN` | Provider API | 403 scope/permission | Không mặc định |
| `PROXY_AUTH_FAILURE` | Forward proxy | 407 | Không dùng origin token |
| `TLS_VALIDATION_FAILURE` | TLS layer | PKIX/hostname/mTLS | Không |
| `POOL_ACQUIRE_TIMEOUT` | Client pool | Không lấy được connection | Chỉ nếu còn budget và overload đã giảm |
| `CONNECT_TIMEOUT` | TCP connect | Provider/proxy không reachable | Có giới hạn |
| `RESPONSE_TIMEOUT` | Provider/stream | Response chậm | Chỉ theo method/idempotency |
| `UPSTREAM_5XX` | Provider/gateway | 502/503/504 | Có thể bounded |
| `RATE_LIMITED` | Provider | 429 + Retry-After | Theo quota/deadline |
| `CONTRACT_VIOLATION` | JSON/domain mapping | Invalid timestamp/amount/enum | Không retry mù |
| `CALLER_CANCELLED` | Caller | Request không còn cần | Không |
| `DEADLINE_EXCEEDED` | Operation budget | Tổng thời gian hết | Không |

### 22.1. Error response không nên chứa cấu hình nội bộ

Không trả ra caller:

- Internal base URL, token endpoint, proxy host hoặc credential reference nhạy cảm.
- Raw exception stack/message từ transport.
- API key/token/certificate details.
- Response body chưa sanitize từ provider.

Map sang problem code/description ổn định, thêm correlation ID đã validate để người vận hành tra cứu. Logs có thể ghi provider alias và error category theo policy, không dump secrets.

### 22.2. Không dùng một fallback chung cho mọi provider

Inventory có thể có cache đọc-only; Billing có thể phải từ chối payment khi không kết nối được; Shipping có thể cho phép lưu job vào durable queue. Fallback là **business decision theo operation**, không phải tự động direct-call một host khác hoặc trả dữ liệu giả.

## 23. Runbook: provider vừa đổi URL, secret hoặc certificate

Khi deployment mới làm provider calls tăng timeout/401/TLS failure:

1. **Xác định provider và client bean:** request đi qua Inventory/Billing/Shipping adapter nào? Có bị inject nhầm `RestClient`/`WebClient` không?
2. **Kiểm effective base URL:** scheme/host/port/path prefix, DNS, allowlist và environment source.
3. **Kiểm route/redirect:** client có follow redirect không, final host có đổi không?
4. **Kiểm timeout phase:** pool acquire, connect, TLS handshake, response, token acquisition hay overall deadline?
5. **Kiểm auth type:** API key, OAuth, Basic hay mTLS có đúng contract provider không?
6. **Kiểm secret version:** secret reference/version của từng replica; không in resolved value.
7. **Kiểm OAuth registration:** token URI, client ID alias, scope, audience, expiry skew và cache key.
8. **Kiểm TLS:** client cert/truststore/hostname, expiry, issuer và JDK/connector runtime.
9. **Kiểm pool:** pending/leased, max connections, body cleanup, concurrency và upstream quota.
10. **Kiểm retry amplification:** attempts ở application, HTTP connector, gateway/service mesh và caller.
11. **Áp sửa đúng provider:** cập nhật config/secret/client lifecycle; tránh thay global system properties.
12. **Chạy smoke tests:** success, wrong credentials, timeout, redirect, TLS failure và body cleanup.
13. **Rollout canary:** một nhóm replica trước; theo dõi error categories, latency, pool và secret version alias.
14. **Xác nhận hoàn tất:** tất cả replicas dùng config mong muốn; key/certificate cũ revoke sau overlap window.

### 23.1. Khi base URL thay đổi

- Xác minh host mới thuộc danh sách được provider/security owner phê duyệt.
- Cập nhật allowlist, DNS/egress/proxy policy và certificate trust/SAN.
- Kiểm tra path prefix, trailing slash, redirects và API version.
- Không dùng base URL lấy từ response hoặc user input.
- Chạy contract smoke test trên host mới trước khi chuyển toàn bộ traffic.

### 23.2. Khi secret bị rotate nhưng vẫn có 401

- Kiểm tra mọi replicas đã nhận secret version mới chưa.
- Kiểm tra key có đúng provider/environment/tenant không.
- Kiểm tra header name, audience, scope, issuer và auth scheme.
- Xác minh provider đã kích hoạt key mới và overlap window còn hiệu lực.
- Không thử credential vô hạn hoặc log header để “so sánh”.
- Nếu token cũ được cache, invalidate theo registration đúng cách; không xóa toàn bộ cache nếu có nhiều tenants/clients.

### 23.3. Khi mTLS lỗi sau certificate rotation

- Xác định TLS failure ở client certificate hay server trust chain.
- Kiểm expiry, SAN/hostname, issuer, chain, key usage và client identity mapping.
- Xác minh SSLContext/client đã reload certificate mới.
- Kiểm provider có trust certificate mới chưa.
- Không tắt hostname verification hoặc cài trust-all để phục hồi tạm.

## 24. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Một global base URL/client cho mọi provider | Gọi nhầm host/credentials | Named client + adapter riêng |
| URL hardcode trong code | Khó đổi môi trường, rebuild | Externalized typed config |
| Secret trong URL/query/source | Rò log/trace/repository | Secret provider + auth header/TLS |
| Caller gửi base URL tùy ý | SSRF, credential forwarding | Provider ID allowlist |
| Một timeout toàn cục | Provider nhanh/chậm bị ảnh hưởng lẫn nhau | Timeout theo provider/operation |
| Chỉ đặt connect timeout | Response/queue/overall có thể treo | Full timeout budget |
| Mutate timeout trên shared factory | Race giữa requests | Immutable client, per-request budget |
| Tạo HTTP client mỗi request | Không reuse connection, socket pressure | Reuse client theo lifecycle |
| Dùng một token cache static | Lẫn scope/audience/tenant | Cache key đầy đủ |
| Dùng resource client gọi token endpoint | Recursive auth | Token client riêng |
| Gắn API key vào mọi request | Credential leak cross-provider | Interceptor/filter chỉ cho provider |
| Auto-follow redirect với credentials | Forward secret sang origin khác | Redirect policy chặt |
| Trust-all certificate | MITM | Truststore/hostname validation |
| Retry POST mù sau timeout | Duplicate payment/shipment | Idempotency key/reconciliation |
| Retry 401/403 vô hạn | Auth storm | Phân loại, refresh giới hạn |
| Một pool dùng chung không giới hạn | Một provider chiếm capacity | Pool/bulkhead theo provider |
| Log toàn bộ config object | Lộ secret | Safe config projection |
| Startup gọi tất cả provider liên tục | Restart loop khi dependency tạm down | Local validation + health riêng |
| Dùng HTTP 2xx làm success duy nhất | JSON/domain invalid vẫn được coi thành công | Contract validation |

## 25. Checklist cấu hình provider trước production

1. **Ownership:** Có provider ID, business owner và technical owner rõ?
2. **Base URL:** Absolute URI, HTTPS, host/port allowlist, API prefix và redirect policy được test?
3. **URI building:** Path segments/query values được encode đúng, không double-encode?
4. **SSRF:** Không dùng destination tùy ý từ caller; DNS/IP/redirect policy phù hợp?
5. **Typed config:** URL/Duration/auth mode/pool/retry bind đúng kiểu?
6. **Validation:** Unknown auth type, URL sai hoặc timeout không hợp lệ làm startup fail?
7. **Isolation:** Mỗi provider có client/adapter/connection pool riêng khi cần?
8. **Timeouts:** Pool/connect/TLS/response/request/overall deadline được phân biệt?
9. **Deadline:** Token acquisition/retry/backoff dùng remaining budget?
10. **Authentication:** API key/Basic/OAuth/mTLS đúng provider contract?
11. **OAuth:** Registration, token URI, scope, audience, expiry skew và cache key đúng?
12. **mTLS:** KeyManager/TrustManager/hostname verification và certificate lifecycle đúng?
13. **Secrets:** Secret không commit, không log, có reference/version và rotation plan?
14. **Concurrency:** Token refresh single-flight, pool/bulkhead bounded, không shared mutable credentials?
15. **Retry:** Method idempotency, replayable body, max attempts, jitter và deadline rõ?
16. **Redirect:** Không forward credential cross-origin hoặc downgrade HTTPS?
17. **Observability:** Provider/route/error phase có bounded labels; không raw URL/header/body?
18. **Lifecycle:** Client/pool/SSLContext được đóng/reload đúng application lifecycle?
19. **Tests:** Mock provider chứng minh đúng base URL/header/timeout/redirect/rotation?
20. **Rollout:** Canary, rollback, provider health và config drift monitoring sẵn sàng?

## 26. Bài tập tình huống

**Bối cảnh:** Order Service tích hợp ba provider. Inventory dùng OAuth client credentials, Billing dùng API key, Shipping dùng mTLS. Sau một deployment:

- Inventory trả 401 ở một số pods.
- Billing request timeout tăng từ 500 ms lên 8 giây.
- Shipping handshake fail sau khi certificate được rotate.
- Một số request Billing có `X-Partner-Key` trong logs.
- Các adapter đang inject một `RestClient` bean `@Primary` chung.

**Yêu cầu:**

1. Vì sao một `RestClient` global làm tăng nguy cơ gửi nhầm credentials/base URL?
2. Thiết kế ba provider properties và named clients.
3. Nêu cách kiểm tra effective base URL/host/path prefix theo từng pod.
4. Phân biệt connect timeout, response timeout, pool acquire timeout và overall deadline.
5. Xác định nguyên nhân có thể gây 401 chỉ trên một số Inventory pods.
6. Vì sao Billing timeout tăng có thể do pool/response timeout config chứ không phải API key?
7. Khi Shipping mTLS fail sau rotation, cần kiểm certificate, trust chain và SSLContext như thế nào?
8. Làm sao ngăn `X-Partner-Key` xuất hiện trong logs/traces?
9. Nếu Billing POST timeout sau khi provider có thể đã tạo invoice, retry phải dựa vào điều gì?
10. Đề xuất test chứng minh client không forward credential qua redirect cross-origin.

**Gợi ý lời giải:**

- Tách `InventoryRestClient`, `BillingRestClient`, `ShippingWebClient`/JDK client và inject bằng qualifier/adapter cụ thể; tránh `@Primary` làm default cho mọi provider.
- Kiểm tra config source/secret version từng replica, OAuth registration/scope/audience/token cache và đồng bộ refresh để xử lý 401 lệch pod.
- So timeout/pool config và đo từng phase; API key thường không giải thích response latency tăng lên 8 giây nếu authentication vẫn thành công.
- Kiểm client certificate expiry/chain/SAN/key usage, trust của provider và việc SSLContext đã được rebuild/reload.
- Redact header ở app/wire logs/traces, dùng allowlist event metadata, test canary marker qua tất cả sinks.
- POST retry cần idempotency key ổn định, provider support và reconciliation; timeout không chứng minh provider chưa xử lý.
- Mock server trả 302/307 tới host khác, assert không có API key/Authorization ở server thứ hai.

## 27. Tổng kết

**Cấu hình HTTP client theo từng nhà cung cấp là cách giữ đúng destination, identity và ngân sách tài nguyên của mỗi dependency.**

- **Base URL** phải đến từ typed, allowlisted configuration; URI builder và redirect policy phải giữ đúng path và trust boundary.
- **Timeout** cần được phân tách theo pool, connect, TLS, response và overall deadline. Retry dùng remaining budget, không reset thời gian.
- **Authentication** là policy theo provider: API key, Basic, OAuth 2.0 client credentials và mTLS có lifecycle khác nhau. Origin credentials, proxy credentials và TLS identity không được trộn.
- **Secret management** cần secret references, access control, rotation, token cache key đúng và certificate lifecycle. Không hardcode hoặc log resolved secrets.
- **Isolation** gồm named adapters, client/connection pool riêng, bulkhead và circuit breaker theo dependency.
- **Retry** phải dựa trên error category, method idempotency, body replayability, idempotency key và provider contract.
- **Validation và observability** cần phát hiện config drift, timeout phase, auth failure và contract errors mà không lộ credentials.
- **Kiểm thử/rollout** phải chứng minh request thật đi đúng host, mang đúng identity, obey deadline, không forward secret qua redirect và cleanup resources.

Trong module **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`**, integration layer đáng tin cậy khi mỗi provider có **một cấu hình rõ ràng, một identity đúng phạm vi, một deadline hữu hạn và một adapter kiểm soát hợp đồng**. Cách tổ chức này giúp thay đổi URL, credential, timeout hoặc certificate của một đối tác mà không làm các tích hợp còn lại bị ảnh hưởng ngoài ý muốn.
