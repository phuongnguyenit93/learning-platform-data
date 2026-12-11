# WebClient.Builder, ClientHttpConnector và cấu hình Spring Boot

Trong ứng dụng tích hợp dịch vụ, việc gọi `WebClient.builder().baseUrl(...).build()` trông đơn giản. Tuy nhiên một HTTP client dùng trong production còn phải xác định **transport nào thực sự mở kết nối**, **ai quản lý connection pool**, **timeout được áp dụng ở tầng nào**, **Spring Boot đã cấu hình codec/tracing ra sao**, và **làm thế nào gửi token, URI, body riêng cho từng request mà không làm lẫn trạng thái giữa các caller**.

Bài thuộc chương **Spring WebClient** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là thiết kế HTTP client tin cậy trên Java 21, Spring Framework 6.1 và Spring Boot 3.3, từ lựa chọn API, URI, header, phản hồi, xác thực đến timeout, retry, quản lý kết nối, quan sát và kiểm thử các tình huống mạng bất thường. Trọng tâm của bài là phân biệt trách nhiệm của **`WebClient.Builder`**, **`ClientHttpConnector`** và **Spring Boot auto-configuration**, sau đó áp dụng chúng vào một adapter gọi dịch vụ bên ngoài.

## 1. Ba tầng cần hiểu trước khi viết code

```mermaid
flowchart TB
    A["InventoryGateway / PaymentGateway"] --> B["WebClient đã build"]
    C["WebClient.Builder"] -->|"build()"| B
    D["Spring Boot auto-configuration + customizers"] --> C
    B --> E["URI / headers / ExchangeFilterFunction"]
    E --> F["ExchangeFunction và codecs"]
    F --> G["ClientHttpConnector"]
    G --> H["Reactor Netty / JDK HttpClient / Apache async"]
    H --> I["DNS, TCP, TLS, connection pool, HTTP"]
    I --> J["API / Gateway đối tác"]
```

| Thành phần | Trách nhiệm | Không nên nhầm với |
|---|---|---|
| `WebClient.Builder` | Cấu hình base URL, URI factory, headers mặc định, filters, codecs, observation và connector trước khi build | Connection pool hoặc HTTP request cụ thể |
| `WebClient` | Facade reactive đã được cấu hình, cho phép tạo request với `get()`, `post()`, `retrieve()`, `exchangeToMono()` | Một TCP connection |
| Request spec | URI, headers, body, token và chính sách riêng của lần gọi | Cấu hình toàn cục của builder |
| `ClientHttpConnector` | SPI nối WebClient với thư viện HTTP thực thi I/O | JSON serializer hoặc logic nghiệp vụ |
| HTTP transport | Mở/tái sử dụng connection, proxy, TLS, network timeouts, pooling | Hợp đồng API và quyết định retry nghiệp vụ |
| Spring Boot | Tạo/customize builder, codec, transport/resource và observation tùy classpath/config | Tự động biết tất cả timeout và contract của đối tác |

Ví dụ một `WebClient` có thể gửi 100 request đồng thời qua một connector Reactor Netty. Connector dùng một connection provider với nhiều kết nối; nó không mở một socket riêng chỉ vì có một instance WebClient. Ngược lại, hai WebClient khác nhau cũng có thể chia sẻ transport resources nếu được cấu hình như vậy.

**Nguyên tắc thiết kế:** tạo client được cấu hình rõ ràng tại startup; tái sử dụng WebClient; tạo URI/header/body riêng theo mỗi request; quản lý tài nguyên transport theo lifecycle.

## 2. Spring Boot 3.3 cung cấp WebClient.Builder như thế nào?

Khi WebClient và các dependency cần thiết có mặt trên classpath, Spring Boot 3.3 có auto-configuration cung cấp `WebClient.Builder` được áp dụng các `WebClientCustomizer` thích hợp.

Ví dụ Gradle trong một ứng dụng Boot có dependency management:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'
}
```

Starter WebFlux cung cấp WebClient và thường có Reactor Netty transport. Nếu cùng ứng dụng có cả `spring-boot-starter-web` và `spring-boot-starter-webflux`, Boot thường chọn **Spring MVC cho phía server**; việc thêm WebFlux để dùng WebClient không mặc nhiên chuyển toàn bộ ứng dụng thành reactive server.

Có ba điểm quan trọng:

1. Boot cung cấp **builder được cấu hình**, không phải một WebClient duy nhất dùng cho mọi đối tác.
2. Builder auto-configured thông thường ở **prototype scope**: mỗi injection point có thể điều chỉnh builder của mình độc lập.
3. Boot/ứng dụng có thể bổ sung codec, connector, observation và customizers. Nếu tự gọi `WebClient.builder()` ở mọi nơi, có thể bỏ qua những tích hợp đó.

Ví dụ cấu hình một WebClient bean dựa trên builder do Boot inject:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryClientConfig {

    @Bean
    WebClient inventoryWebClient(WebClient.Builder builder) {
        return builder
                .baseUrl("https://inventory.example.com")
                .defaultHeader("X-Client-Name", "order-service")
                .build();
    }
}
```

Bean `inventoryWebClient` được tái sử dụng. Nếu có Payment API với xác thực hoặc timeout khác nhau, có thể khai báo một bean riêng từ builder khác, thay vì gọi `builder.baseUrl(...)` liên tục khi nhiều request đang chạy.

### Khi nào dùng WebClient.builder() trực tiếp?

`WebClient.builder()` hoàn toàn hợp lệ về mặt API, ví dụ trong ứng dụng Spring thuần không dùng Boot. Nhưng trong ứng dụng Boot có chuẩn cấu hình/observability, nên ưu tiên builder được inject để nhận customizer và cấu hình đã quản lý.

```java
// Hợp lệ, nhưng không tự động bảo đảm nhận customizer của Boot:
WebClient standalone = WebClient.builder()
        .baseUrl("https://inventory.example.com")
        .build();
```

Nếu cố ý chọn cách này, cần tự xác nhận converter/codec, connector, limits, observation, TLS và resource lifecycle.

## 3. Vòng đời: Builder mutable, WebClient tái sử dụng, request riêng biệt

`WebClient.Builder` là đối tượng **mutable** dùng để tạo client. Không nên chia sẻ một builder rồi sửa base URL, connector hoặc filter từ nhiều thread đang phục vụ request.

Sau khi gọi `build()`, client có cấu hình cho việc gọi HTTP. Có thể dùng chung client đã build cho nhiều request đồng thời, miễn là filter, authentication provider, codec và connector được sử dụng theo cách an toàn.

```text
Startup:
  WebClient.Builder do Boot cung cấp
           ↓ cấu hình một lần
  WebClient inventory (bean singleton)
           ↓
Runtime:
  Thread / subscriber A → request A: URI A, headers A, token A
  Thread / subscriber B → request B: URI B, headers B, token B
           ↓
  cùng client, cùng transport policy
```

Một số phân biệt:

- **Builder prototype không có nghĩa mỗi request cần một WebClient mới.**
- `WebClient.mutate()` tạo builder từ cấu hình của WebClient hiện tại để tạo **client biến thể**.
- `WebClient.Builder.clone()` sao chép builder để cấu hình độc lập.
- Việc tạo client biến thể không tự nhân bản connector/connection provider: hai client có thể vẫn chia sẻ resource.
- Một `Mono` mô tả HTTP call thường là **cold publisher**. Subscribe nhiều lần có thể gửi nhiều HTTP request; cần đặc biệt cẩn trọng với `POST` có tác dụng phụ.

Ví dụ tạo một client biến thể có header ổn định:

```java
WebClient base = builder
        .baseUrl("https://inventory.example.com")
        .build();

WebClient admin = base.mutate()
        .defaultHeader("X-Caller-Purpose", "administration")
        .build();
```

Đây là hai cấu hình client, không phải cách thay token theo từng user. Token và idempotency key nên nằm trên request spec.

## 4. Các API của WebClient.Builder thường dùng

| API | Công dụng | Lưu ý sử dụng |
|---|---|---|
| `baseUrl(String)` | URL cơ sở cho request tương đối | Không để raw user input tự do chọn host |
| `defaultUriVariables(Map)` | Giá trị mặc định cho URI template | Không dùng để lưu request context động |
| `uriBuilderFactory(...)` | Điều khiển URI building/encoding | Có thể thay semantics của baseUrl/default variables |
| `defaultHeader(...)` | Header cố định dùng chung | Tránh đặt bearer token theo user ở đây |
| `defaultHeaders(...)` | Tùy chỉnh headers mặc định trong builder | Không sửa global headers lúc runtime |
| `defaultRequest(...)` | Tùy chỉnh request spec mặc định | Đảm bảo callback không giữ trạng thái lẫn giữa caller |
| `filter(...)` | Thêm `ExchangeFilterFunction` | Chạy đồng thời, tránh blocking/log secrets |
| `filters(...)` | Quản lý danh sách filters khi cấu hình | Thứ tự filters ảnh hưởng auth, retry, tracing |
| `clientConnector(...)` | Chọn HTTP I/O transport | Tác động pool, TLS, proxy, timeouts |
| `codecs(...)` | Tùy chỉnh encoder/decoder | Cần giới hạn bộ nhớ và hỗ trợ media type |
| `exchangeStrategies(...)` | Cấu hình strategies trực tiếp | Có thể ghi đè cấu hình codec của Boot |
| `observationRegistry(...)` | Liên kết observation | Cần nhất quán với Boot/Micrometer |

Ví dụ builder chung:

```java
import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = builder
        .baseUrl("https://inventory.example.com")
        .defaultHeader("X-Client-Name", "order-service")
        .defaultHeaders(h -> h.setAccept(
                List.of(MediaType.APPLICATION_JSON)))
        .filter(correlationIdFilter)
        .build();
```

`correlationIdFilter` ở ví dụ là một `ExchangeFilterFunction` stateless do ứng dụng khai báo (xem phần filters). Không cần cấu hình tất cả API cho mọi client; mỗi cấu hình nên có mục đích và test tương ứng.

## 5. ClientHttpConnector: transport adapter, không phải HTTP facade

`org.springframework.http.client.reactive.ClientHttpConnector` là giao diện do Spring WebFlux dùng để kết nối với transport HTTP thực tế. Connector được thiết lập tại thời điểm build WebClient.

Một số lựa chọn ở Spring Framework 6.1:

| Connector | Thư viện thực thi | Đặc điểm |
|---|---|---|
| `ReactorClientHttpConnector` | Reactor Netty `HttpClient` | Kiểm soát Netty connection provider, TLS, response timeout, proxy |
| `JdkClientHttpConnector` | JDK `java.net.http.HttpClient` | Dùng transport JDK 21, cấu hình connect timeout/SSL/proxy theo JDK |
| `HttpComponentsClientHttpConnector` | Apache HttpComponents **async** | Dùng Apache async client, không phải classic blocking client |
| `JettyClientHttpConnector` | Jetty reactive HTTP client | Dùng khi hệ thống quản lý Jetty HTTP transport |

Không phải mọi connector đều có sẵn chỉ vì Spring WebClient tồn tại: dependency trên classpath quyết định khả năng thực tế. Cách Spring Boot chọn default connector cũng phụ thuộc các thư viện và cấu hình liên quan.

**Đổi connector không làm đổi hợp đồng API**, nhưng có thể đổi những thứ vận hành quan trọng: TCP/TLS behavior, kết nối tái sử dụng, giới hạn pool, timeout phases và exception cause. Vì vậy cần kiểm thử lại timeout, proxy, mTLS, streaming và resource lifecycle khi đổi transport.

### Apache classic khác Apache async

`HttpComponentsClientHttpConnector` dành cho async Apache HTTP client. Nó không giống `HttpComponentsClientHttpRequestFactory` thường dùng với `RestClient`/`RestTemplate` blocking. Không đưa `CloseableHttpClient` classic vào connector reactive và mong nhận non-blocking behavior; phải tạo/start/close async client cùng resource tương ứng.

## 6. Reactor Netty: tùy chỉnh connector và connection provider

Spring Boot WebFlux thường có Reactor Netty khi dùng starter mặc định. Một cấu hình custom có thể sử dụng `ConnectionProvider` để giới hạn connection và thời gian chờ pool, cùng Reactor Netty `HttpClient` để đặt connect/response timeout.

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider provider =
        ConnectionProvider.builder("inventory-http")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();

HttpClient transport = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventory = builder
        .baseUrl("https://inventory.example.com")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .build();
```

Ý nghĩa:

- `maxConnections(40)`: giới hạn connections do provider quản lý theo cấu hình pool.
- `pendingAcquireTimeout(250 ms)`: thời gian chờ cấp một connection từ pool khi tài nguyên đã kín.
- `CONNECT_TIMEOUT_MILLIS = 600`: giới hạn **mở kết nối mới**, không bảo vệ request trên connection có sẵn khỏi response chậm.
- `responseTimeout(2s)`: giới hạn chờ response theo semantics của Reactor Netty; không đồng nghĩa deadline toàn bộ nghiệp vụ.
- WebClient sử dụng connector đã chọn; các request không cần trực tiếp thao tác Netty channel.

Các con số chỉ phục vụ minh họa. Giá trị thực tế nên xuất phát từ latency p95/p99 của upstream, pool occupancy, giới hạn đồng thời và SLA nghiệp vụ.

### Cấu hình pool phải có lifecycle

Ví dụ trên cần có nơi đóng `ConnectionProvider` khi ứng dụng ngừng. Trong Spring Boot, có thể khai báo resource dưới dạng bean:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class InventoryTransportConfig {
    @Bean(destroyMethod = "dispose")
    ConnectionProvider inventoryPool() {
        return ConnectionProvider.builder("inventory-http")
                .maxConnections(40)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();
    }

    @Bean
    WebClient inventoryClient(
            WebClient.Builder bootBuilder,
            @Qualifier("inventoryPool") ConnectionProvider pool) {

        HttpClient transport = HttpClient.create(pool)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 600)
                .responseTimeout(Duration.ofSeconds(2));

        return bootBuilder
                .baseUrl("https://inventory.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
```

Bean provider có `destroyMethod="dispose"`. Ứng dụng cần shutdown có kiểm soát: dừng nhận request mới, để in-flight requests hoàn tất hoặc bị hủy hợp lệ, rồi mới giải phóng transport resources. Không gọi `pool.dispose()` trong phương thức truy vấn tồn kho: những request khác có thể đang dùng pool.

Reactor Netty còn có event-loop resources. Nếu tùy chỉnh sâu và sở hữu toàn bộ tài nguyên Netty, hãy hiểu cơ chế `ReactorResourceFactory`, global resources và vòng đời. **Không cần tự tạo provider chỉ để bật pooling**; default transport đã có cơ chế quản lý tài nguyên, và Boot có thể quản lý lifecycle phù hợp. Pool riêng chỉ đáng dùng khi cần cô lập tải, quota, TLS hoặc thời gian chờ theo upstream.

## 7. JDK ClientHttpConnector trên Java 21

Nếu muốn sử dụng transport JDK thay vì Reactor Netty, Spring có `JdkClientHttpConnector`:

```java
import java.time.Duration;
import org.springframework.http.client.reactive.JdkClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

java.net.http.HttpClient jdk = java.net.http.HttpClient.newBuilder()
        .connectTimeout(Duration.ofMillis(600))
        .followRedirects(java.net.http.HttpClient.Redirect.NEVER)
        .build();

WebClient jdkBacked = builder
        .baseUrl("https://inventory.example.com")
        .clientConnector(new JdkClientHttpConnector(jdk))
        .build();
```

Tại đây connect timeout là cấu hình của JDK `HttpClient`. Nó chỉ liên quan thiết lập kết nối mới; nó không thay thế deadline cho một loạt request và việc giải mã body. Spring WebClient tiếp tục cung cấp DSL reactive, nhưng transport và exception causes khác Reactor Netty.

Trong Java 21, JDK HttpClient hỗ trợ API lifecycle như `close()` và `shutdown()`; nếu tự tạo client trong một Spring bean, cần quyết định ai đóng nó khi ứng dụng dừng. Không tự tạo một JDK client trên mỗi HTTP request, vì sẽ làm mất lợi ích tái sử dụng kết nối.

## 8. Cấu hình URI, header và token theo từng request

Một WebClient bean được cấu hình một lần, nhưng mỗi request có dữ liệu riêng: URI parameters, Authorization, correlation ID, body hoặc idempotency key.

Ví dụ `InventoryGateway`:

```java
import java.util.Map;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class InventoryGateway {
    private final WebClient client;

    public InventoryGateway(
            @Qualifier("inventoryClient") WebClient client) {
        this.client = client;
    }

    public Mono<Stock> getStock(String rawSku, String token) {
        return client.get()
                .uri(u -> u.path("/v1/stock")
                        .queryParam("sku", "{sku}")
                        .build(Map.of("sku", rawSku)))
                .headers(h -> h.setBearerAuth(token))
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .bodyToMono(Stock.class)
                .switchIfEmpty(Mono.error(
                        new IllegalStateException("Missing stock body")))
                .map(stock -> {
                    if (stock.sku() == null || stock.available() == null
                            || stock.available() < 0
                            || !rawSku.equals(stock.sku())) {
                        throw new IllegalStateException(
                                "Invalid stock contract");
                    }
                    return stock;
                });
    }

    public record Stock(String sku, Integer available) {}
}
```

Phương thức nhận `rawSku`, nghĩa là dữ liệu **chưa percent-encode**. URI template/builder xử lý tham số query theo quy tắc encoding đã cấu hình. Với dữ liệu có dấu `/`, `%`, dấu cách hoặc `+`, cần test request target thực tế để tránh biến đổi ý nghĩa hoặc encode hai lần.

`token` cũng là dữ liệu theo request, nên đặt qua `headers(...)`. Không dùng chung một `WebClient.Builder` rồi sửa `defaultHeader("Authorization", token)` trước từng call: token của tenant A có thể bị dùng cho tenant B.

**GET không có request body** nên thường không cần `Content-Type`; `Accept: application/json` mô tả representation mong nhận.

### POST dùng body và idempotency key

```java
public Mono<PaymentResult> createPayment(
        WebClient paymentClient,
        PaymentRequest body,
        String idempotencyKey,
        String token) {

    return paymentClient.post()
            .uri("/v1/payments")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .headers(h -> {
                h.setBearerAuth(token);
                h.set("Idempotency-Key", idempotencyKey);
            })
            .bodyValue(body)
            .retrieve()
            .bodyToMono(PaymentResult.class);
}
```

Trong đó `PaymentRequest` và `PaymentResult` là các DTO do ứng dụng định nghĩa. `bodyValue(...)` gửi body qua codec tương ứng. Nếu xảy ra timeout, không tự động subscribe/retry một `POST` có tác dụng phụ trừ khi upstream có hợp đồng idempotency/đối soát. **Một publisher cold được subscribe lại có thể gửi HTTP request lần nữa.**

## 9. Reactive pipeline không đồng nghĩa request bắt đầu ngay

Một lời gọi:

```java
Mono<Stock> stock = inventoryGateway.getStock("ABC-123", token);
```

thường mới **mô tả** các bước sẽ chạy. HTTP I/O bắt đầu khi có subscription (ví dụ từ Spring WebFlux controller, một subscriber hoặc phép kiểm thử `StepVerifier`). Đừng gọi `.subscribe()` trong tầng service rồi trả một kết quả khác, vì dễ mất quản lý lifecycle, error propagation và cancellation.

Với Spring MVC, có thể dùng WebClient rồi chặn kết quả ở ranh giới có kiểm soát nếu kiến trúc cần đồng bộ, nhưng **không gọi `.block()` trên reactive event-loop thread**. Nếu nghiệp vụ hoàn toàn đồng bộ, `RestClient` hoặc JDK HttpClient có thể đơn giản hơn; WebClient hữu ích khi tích hợp asynchronous/reactive cần phối hợp nhiều request.

### Nguy cơ subscribe nhiều lần

```text
Mono = mô tả một HTTP POST
  ├── subscriber A → POST lần 1
  └── subscriber B → POST lần 2
```

Đối với `GET` idempotent, nhiều subscription có thể chỉ gây tải không cần thiết; với `POST /payments`, chúng có thể tạo tác dụng phụ trùng lặp. Việc chia sẻ/caching publisher cần cân nhắc vòng đời và dữ liệu nhạy cảm; không dùng `cache()` tùy tiện cho response có token/tenant khác nhau.

## 10. Timeouts: connector, Reactor operator và deadline nghiệp vụ

Ba giai đoạn chậm thường bị gộp thành “HTTP timeout”, nhưng cần phân biệt:

| Loại giới hạn | Cấu hình ví dụ | Giải thích |
|---|---|---|
| Chờ pool cấp connection | `ConnectionProvider.pendingAcquireTimeout` | Khi connection đang được sử dụng hết |
| Thiết lập kết nối mới | `ChannelOption.CONNECT_TIMEOUT_MILLIS` hoặc JDK `connectTimeout` | Không áp vào server processing trên connection có sẵn |
| Chờ response | Reactor Netty `HttpClient.responseTimeout` | Theo semantics của transport; không đồng nghĩa deadline toàn bộ |
| Giới hạn publisher | Reactor `Mono.timeout(Duration)` | Chờ tín hiệu của pipeline tại vị trí operator |
| Deadline nghiệp vụ | Quản lý ở adapter/use case | Bao gồm mọi call, retry, backoff, parse, DB và thao tác nội bộ |

Ví dụ đặt giới hạn reactive:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

Mono<Stock> result = inventoryGateway.getStock("ABC-123", token)
        .timeout(Duration.ofSeconds(3));
```

`Mono.timeout` có thể hủy subscription khi hết hạn, nhưng không chứng minh server đã ngừng xử lý. Với Payment API, outcome có thể vẫn **UNKNOWN**, cần đối soát bằng transaction/idempotency key.

### Thứ tự timeout và retry có ý nghĩa

```java
import java.time.Duration;
import reactor.util.retry.Retry;

// Một ví dụ chính sách chỉ dành cho GET an toàn.
// retryPolicy được xác định dựa trên lỗi tạm thời và API contract.
Retry retryPolicy = Retry.backoff(2, Duration.ofMillis(100))
        .filter(InventoryRetryPolicy::isRetryable);

Mono<Stock> perAttemptTimeout =
        inventoryGateway.getStock("ABC-123", token)
                .timeout(Duration.ofMillis(800))
                .retryWhen(retryPolicy);

Mono<Stock> totalDeadline =
        inventoryGateway.getStock("ABC-123", token)
                .retryWhen(retryPolicy)
                .timeout(Duration.ofSeconds(2));
```

`InventoryRetryPolicy` là class ứng dụng định nghĩa hàm `isRetryable(Throwable)` để chỉ retry những lỗi phù hợp. Trường hợp đầu có timeout trong mỗi attempt; trường hợp sau đặt giới hạn ở ngoài cả chuỗi retry/backoff. Trong production có thể cần cả hai loại với một business deadline rõ ràng.

Không retry tất cả `WebClientRequestException` chỉ vì chúng liên quan transport: certificate mismatch và một số DNS/config failures có thể là lỗi bền vững. Với HTTP `429`/`503`, cân nhắc `Retry-After` và quota.

## 11. HTTP status, error body và lỗi giải mã

`retrieve()` cung cấp API ngắn gọn để giải mã body. Theo mặc định, response `4xx/5xx` được biến thành error signal `WebClientResponseException`. Lỗi request/transport thường xuất hiện qua `WebClientRequestException`, còn codec có thể báo `DecodingException`/lỗi liên quan.

### Ánh xạ 404 theo contract cụ thể

```java
return client.get()
        .uri("/v1/stock?sku={sku}", rawSku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.just(
                        new StockNotFoundException(rawSku)))
        .bodyToMono(Stock.class);
```

`StockNotFoundException` ở đây là exception do ứng dụng định nghĩa. Quy tắc ánh xạ `404` này chỉ hợp lệ nếu endpoint xác nhận `404` nghĩa là “SKU không tồn tại”. Một `404` ở Payment API có thể là sai route và cần chẩn đoán khác.

### Khi cần kiểm soát status và body

```java
public Mono<Stock> fetch(WebClient client, String rawSku) {
    return client.get()
            .uri("/v1/stock?sku={sku}", rawSku)
            .exchangeToMono(response -> {
                if (response.statusCode().value() == 404) {
                    return Mono.error(
                            new StockNotFoundException(rawSku));
                }
                if (response.statusCode().is2xxSuccessful()) {
                    return response.bodyToMono(Stock.class);
                }
                return response.createException()
                        .flatMap(ex -> Mono.error(ex));
            });
}
```

Trong ví dụ `StockNotFoundException` kế thừa `RuntimeException`, và `Stock` là DTO từ adapter. `exchangeToMono(...)` cho phép xử lý response rõ theo status. Cần đọc/giải phóng body theo cơ chế API, tránh giữ response hoặc `DataBuffer` vô hạn.

| Tình huống | Phân loại đúng | Hành động |
|---|---|---|
| Server trả `404` | HTTP response, status cụ thể | Ánh xạ theo contract |
| Gateway trả `504` | HTTP response từ gateway | Giữ status; không gọi là client timeout |
| Client bị timeout trước response | Transport/pipeline timeout | Không tự bịa HTTP status 504 |
| Server trả `200 text/html` thay JSON | Sai media type/hợp đồng | Không deserialize bừa thành DTO |
| Server trả JSON lỗi cú pháp | Decode error | Báo lỗi dữ liệu, không gán thành network error |
| Server trả JSON hợp lệ nhưng thiếu field | Schema/contract error | Validate DTO và không dùng dữ liệu sai |
| POST timeout sau khi server xử lý | Outcome chưa xác định | Idempotency/đối soát, không retry tự do |

Nếu response lỗi mang `application/problem+json`, có thể parse với schema lỗi riêng. Khi body lỗi sai cú pháp, cần **giữ HTTP status gốc**; không để lỗi deserialize của error-body che mất nguyên nhân `429` hoặc `503`.

## 12. Codecs và giới hạn bộ nhớ

WebClient dùng `ExchangeStrategies`/codecs để serialize/deserialize body. Khi response được gom vào một DTO, chuỗi hoặc danh sách, việc dùng API reactive **không loại bỏ chi phí bộ nhớ**.

Ví dụ cấu hình giới hạn codec:

```java
WebClient limited = builder
        .baseUrl("https://reports.example.com")
        .codecs(cfg -> cfg.defaultCodecs()
                .maxInMemorySize(1024 * 1024))
        .build();
```

Giá trị 1 MiB chỉ để minh họa; chọn theo kích thước body hợp đồng và giới hạn tải. Khi vượt giới hạn, decoder có thể báo `DataBufferLimitException` hoặc lỗi codec thích hợp.

Trong Spring Boot 3.3, có thể cấu hình chung:

```yaml
spring:
  codec:
    max-in-memory-size: 1MB
```

Ảnh hưởng cụ thể cần được xác minh trên builder được Boot auto-configured. Một WebClient tự tạo bằng `WebClient.builder()` hoặc tự thay `exchangeStrategies(...)` có thể không nhận cấu hình codec mong đợi.

### Streaming và lifecycle DataBuffer

`bodyToFlux(Dto.class)` có thể hữu ích khi upstream trả định dạng stream phù hợp codec. Trái lại, `toEntityList(Dto.class)` gom kết quả thành danh sách trong bộ nhớ. Nếu xử lý `DataBuffer` trực tiếp để ghi file, phải quản lý release tài nguyên khi hoàn tất, lỗi hoặc cancellation. Không để response chưa được tiêu thụ giữ connection vô hạn.

Bộ lọc hoặc decoder đọc body để log cũng có thể gây tiêu thụ stream nhiều lần hoặc rò rỉ buffer nếu xử lý không đúng. Ưu tiên log status, route template, bytes count và request ID an toàn.

## 13. ExchangeFilterFunction: stateless và bảo vệ thông tin

Filters được đăng ký trên builder và có thể thực thi đồng thời cho các request. Một filter không nên giữ `currentToken`, `currentUser` hay `lastRequestId` trong field dùng chung.

Ví dụ thêm correlation ID:

```java
import java.util.UUID;
import org.springframework.web.reactive.function.client.ClientRequest;
import org.springframework.web.reactive.function.client.ExchangeFilterFunction;

ExchangeFilterFunction correlationFilter = (request, next) -> {
    ClientRequest decorated = ClientRequest.from(request)
            .headers(headers -> {
                if (!headers.containsKey("X-Correlation-Id")) {
                    headers.set(
                            "X-Correlation-Id",
                            UUID.randomUUID().toString());
                }
            })
            .build();

    return next.exchange(decorated);
};
```

Filter này không ghi request context vào field. Với token người dùng, thông thường nên đặt trực tiếp trong request header hoặc dùng context propagation đúng framework, kiểm thử các trường hợp switch scheduler/asynchronous boundaries.

Các lỗi cần tránh:

- Filter gọi JDBC hoặc secret manager blocking trên event loop.
- Filter đọc toàn bộ body chỉ để log, rồi làm hỏng luồng body hoặc dùng quá nhiều bộ nhớ.
- Filter ghi `Authorization`, cookie, nội dung thanh toán hoặc dữ liệu cá nhân vào log.
- Filter thực hiện retry mọi method mà không xét idempotency.
- Sửa danh sách filter/builder trong lúc nhiều request đang chạy.

## 14. WebClientCustomizer và externalized configuration

Boot cho phép đăng ký một `WebClientCustomizer` để áp dụng thiết lập chung cho những builder do Boot tạo:

```java
import org.springframework.boot.web.reactive.function.client.WebClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CommonWebClientConfig {

    @Bean
    WebClientCustomizer clientIdentity() {
        return builder -> builder
                .defaultHeader("X-Service-Name", "order-service");
    }
}
```

Customizer nên dành cho metadata/chính sách chung. Nếu chỉ Payment API có mTLS hoặc Inventory API cần response timeout đặc biệt, đặt ở client bean hoặc connector tương ứng, không ép tất cả client dùng cùng transport.

Các customizer có thể được áp dụng theo thứ tự; nếu nhiều customizer thao tác một thuộc tính như connector, codec hoặc filters, cần xác định rõ quyền sở hữu và thứ tự cấu hình.

### Thuộc tính tự định nghĩa không tự động gắn vào connector

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
    connect-timeout: 600ms
    response-timeout: 2s
    max-connections: 40
```

Các property `integration.inventory.*` ở trên là **do ứng dụng định nghĩa**, không phải cấu hình mà Spring Boot tự động diễn giải thành Netty connection pool. Phải bind qua `@ConfigurationProperties` hoặc `@Value` rồi đưa vào builder/connector.

Ví dụ base URL:

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class InventoryEndpointConfig {

    @Bean
    WebClient inventoryEndpoint(
            WebClient.Builder builder,
            @Value("${integration.inventory.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

Trong ứng dụng lớn, `@ConfigurationProperties` cùng validation giúp kiểm tra URI hợp lệ, duration dương và pool size hợp lý. Đối với host từ cấu hình, vẫn phải kiểm soát scheme/host, redirect và cơ chế xác thực để giảm rủi ro SSRF hoặc rò rỉ credential.

## 15. Quan sát, giới hạn đồng thời và quản lý lifecycle

Spring Boot có thể tích hợp observation/Micrometer/tracing cho WebClient được build từ builder đã customizer. Nhưng điều này còn tùy các dependency, cấu hình và phiên bản thực tế. Tự thay builder/connector có thể khiến dữ liệu quan sát không còn như mong muốn; cần kiểm tra trace thực tế.

Các thuộc tính hữu ích:

| Thuộc tính/metric | Ví dụ | Mục đích |
|---|---|---|
| Downstream service | `inventory` | Phân biệt hệ thống phụ thuộc |
| URI template | `/v1/stock?sku={sku}` | Tránh cardinality cao |
| HTTP status | `503` hoặc không có | Chỉ ghi status nếu nhận response |
| Failure kind | `HTTP`, `CONNECT`, `TIMEOUT`, `DECODE` | Điều tra lỗi đúng tầng |
| Request duration | p95/p99 | Phân biệt latency tail |
| Connection pool leased/pending | Theo transport | Phát hiện pool saturation |
| Retry attempts | `1`, `2` | Biết retry khuếch đại tải không |
| Trace/correlation ID | ID không nhạy cảm | Đối chiếu qua gateway và API |

WebClient non-blocking không có nghĩa không thể quá tải. Một response lớn, số request đồng thời cao hoặc một filter blocking có thể chiếm CPU, memory, event loop hoặc pool. Nên giới hạn concurrency, body size, retry và tổng deadline theo capacity của cả ứng dụng lẫn upstream.

Khi tự sở hữu connection provider, Netty event loop hoặc JDK HttpClient, phải đóng chúng theo lifecycle ứng dụng. Không đóng trong một call, cũng không tạo mới per request. Khi thay TLS/proxy/endpoint, chuẩn bị cấu hình client mới và rollout có kiểm soát để request đang thực thi không dùng tài nguyên đã bị đóng sớm.

## 16. Kiểm thử WebClient từ logic tới đường truyền

Một unit test với fake exchange function có thể xác nhận logic parse/status/filter; nhưng nó **không chứng minh** pool, DNS, TCP connect timeout, TLS hoặc streaming hoạt động thực tế. Với những thuộc tính đó, cần HTTP mock server như WireMock/MockWebServer và connector tương tự production.

| Tình huống | Cần xác minh |
|---|---|
| Boot inject builder | Các customizer, header/observation dự kiến đã được áp dụng |
| Hai WebClient bean | Base URL và chính sách transport đúng từng đối tác |
| URI chứa `/`, `%`, `+`, `&` | Raw query/path được encode đúng, không double encode |
| Hai tenant cùng gửi request | Authorization header không bị lẫn |
| `200 application/json` | Decoder và schema validation hoạt động |
| `404`, `429`, `503` | Status được giữ và ánh xạ theo contract |
| `502 text/html` từ gateway | Không cố parse HTML thành JSON thành công |
| `200` với JSON lỗi cú pháp | Báo decode error |
| Body lớn quá mức | Codec memory limit chặn dữ liệu không phù hợp |
| Connection pool cạn | Phân biệt pool acquisition timeout với connect timeout |
| TCP connect stall | Connect timeout thực sự của transport |
| Server accept rồi giữ headers | Response timeout/pipeline timeout tương ứng |
| Response body stream bị cắt | Không dùng partial body, giải phóng tài nguyên |
| Subscription bị hủy | Không giữ connection/buffer vô hạn |
| Subscribe hai lần vào POST | Test phát hiện hai request, áp dụng idempotency |
| Timeout sau xử lý Payment | Không tạo giao dịch trùng hoặc gán outcome sai |
| Trace/log | Đúng correlation ID, không lộ token hoặc dữ liệu nhạy cảm |

### Ví dụ StepVerifier với mock HTTP server

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import reactor.test.StepVerifier;

StepVerifier.create(
        inventoryGateway.getStock("ABC-123", "test-token"))
        .assertNext(stock -> {
            assertEquals("ABC-123", stock.sku());
            assertTrue(stock.available() >= 0);
        })
        .verifyComplete();
```

Ví dụ giả định `reactor-test` là test dependency và `inventoryGateway` trỏ tới HTTP mock server đã khởi động với response JSON hợp lệ. Chỉ tạo `StepVerifier` không tự dựng server hoặc xác nhận connector configuration.

### Phân biệt test response và connect timeout

- **Response timeout:** mock server chấp nhận connection và request rồi cố ý trì hoãn trả headers. Test này không phải connect timeout.
- **Connect timeout:** cần proxy hoặc fault injection tạo kết nối mới không hoàn tất; handler ngủ sau khi accept connection không kiểm tra giai đoạn đó.
- **Pool timeout:** giới hạn pool nhỏ, giữ request/connection có kiểm soát và yêu cầu thêm connection; quan sát pending acquire.
- **TLS error:** test certificate mismatch hoặc trust store riêng; không tắt certificate verification để “fix”.
- **HTTP 504:** mock trả status 504 đúng thời gian; client phải ghi HTTP error, không nhầm thành timeout local.

## 17. Tình huống tổng hợp: Inventory và Payment

Một ứng dụng Spring Boot 3.3 dùng WebClient cho hai phụ thuộc:

- **Inventory API:** `GET /v1/stock`, đọc dữ liệu JSON, có thể retry hạn chế với lỗi tạm thời.
- **Payment API:** `POST /v1/payments`, có tác dụng phụ, cần idempotency key và chính sách TLS/timeout riêng.

```mermaid
flowchart TB
    A["WebClient.Builder từ Boot + customizers chung"] --> B["Inventory WebClient"]
    A --> C["Payment WebClient"]
    B --> D["Inventory Connector / Pool"]
    C --> E["Payment Connector / Pool"]
    D --> F["Inventory API"]
    E --> G["Payment API"]
    H["InventoryGateway: GET, raw SKU"] --> B
    I["PaymentGateway: POST, idempotency key"] --> C
```

Thiết kế hợp lý:

1. Inject builder của Boot để giữ codec/observation/customizer chung.
2. Build WebClient bean cho từng đối tác tại startup; cấu hình URI/connector/TLS/pool theo hợp đồng.
3. Đặt token, raw URI variables, correlation ID, payload và idempotency key trên **request riêng**.
4. Với Inventory, retry GET theo status/cause phù hợp, backoff và deadline; không retry vô hạn khi upstream quá tải.
5. Với Payment, khi timeout sau khi gửi request phải xem outcome là chưa xác định; đối soát hoặc thử lại theo contract với cùng idempotency key.
6. Quan sát pool, latency p95/p99, timeout phases, số lần retry và decode errors.
7. Kiểm thử qua mock HTTP server với connector tương tự production, không chỉ unit test publisher.
8. Khi ngừng ứng dụng, đóng custom resources theo lifecycle; khi đổi cấu hình transport, chuyển tải có kiểm soát.

Không phải mọi dịch vụ đều cần custom pool/connector. Nếu transport mặc định của Boot đã đáp ứng nhu cầu, giữ cấu hình ít và tập trung vào deadline, auth, error handling và test rõ ràng thường dễ vận hành hơn.

## 18. Câu hỏi tự kiểm tra

1. `WebClient.Builder`, `WebClient` và `ClientHttpConnector` khác nhau về trách nhiệm gì?
2. Tại sao Spring Boot auto-configured builder hữu ích hơn việc tạo client độc lập ở mọi adapter?
3. Prototype scope của builder có nghĩa một WebClient mới trên mỗi HTTP request không?
4. Khi nào nên dùng `webClient.mutate()` và khi nào chỉ đặt header trực tiếp vào request?
5. Những connector nào thường có trên Spring Framework 6.1 và chúng khác nhau về transport ra sao?
6. `pendingAcquireTimeout`, `CONNECT_TIMEOUT_MILLIS` và `responseTimeout` bảo vệ các giai đoạn nào?
7. Tại sao cần dispose một `ConnectionProvider` do ứng dụng tự tạo?
8. `Reactor Netty.responseTimeout` có tương đương `Mono.timeout` không?
9. Khi đặt `timeout` trước và sau `retryWhen`, tổng thời gian chờ thay đổi thế nào?
10. Vì sao bearer token theo tenant phải nằm trong request header, không được mutate builder dùng chung?
11. Vì sao hai subscription vào một publisher POST có thể tạo hai giao dịch?
12. `retrieve().onStatus(...)` khác `exchangeToMono(...)` ở quyền xử lý response ra sao?
13. Khi gặp `200 text/html` thay JSON, nên phân loại lỗi thế nào?
14. Tại sao reactive WebClient vẫn cần memory limit và concurrency limit?
15. `WebClientCustomizer` phù hợp cho cấu hình chung nào, và cấu hình nào nên thuộc từng đối tác?
16. Vì sao chỉ dùng `StepVerifier` không chứng minh connect timeout/pooling?
17. Khi nhận HTTP status 504, có nên ghi như timeout exception của client không?
18. Khi thay đổi connector/TLS, phải bảo đảm vòng đời các request đang chạy thế nào?

**Ghi nhớ:** `WebClient.Builder` xác định cấu hình facade; `WebClient` đã build có thể được tái sử dụng cho nhiều request; `ClientHttpConnector` kết nối facade tới transport thực thi DNS/TLS/connection pool/timeout. Spring Boot 3.3 hỗ trợ builder đã customizer và quản lý các tích hợp tương ứng, nhưng **không tự suy ra contract, retry safety hay deadline nghiệp vụ**. Cách tổ chức tin cậy là inject builder của Boot, cấu hình client theo đối tác ở startup, dùng dữ liệu riêng cho từng request, quản lý transport resources rõ lifecycle và kiểm thử cả reactive pipeline lẫn mạng thực.
