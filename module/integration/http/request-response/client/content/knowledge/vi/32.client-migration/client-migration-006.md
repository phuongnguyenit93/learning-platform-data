# Chuyển client viết tay sang HTTP Interface hoặc OpenFeign

Một service Java đang gọi API đối tác bằng các lớp viết tay: tự ghép URI, tạo `HttpRequest`, gắn headers, parse JSON, đổi status thành exception và thêm retry ở một helper dùng chung. Sau vài năm, mỗi partner có một biến thể riêng; có nơi timeout được cấu hình ở request, có nơi ở client, có nơi không có timeout. Nhóm muốn chuyển sang Spring HTTP Interface hoặc Spring Cloud OpenFeign để giảm mã lặp và làm contract rõ hơn.

Đây là một thay đổi **kiến trúc adapter**, không đơn thuần là đổi cú pháp gọi HTTP. Nếu chỉ thay đoạn `client.send(...)` bằng một proxy interface mà quên proxy/TLS, authentication, URI encoding, status mapping, retry, connection pool, metrics và deadline, service có thể compile và unit test vẫn xanh nhưng hành vi production đã đổi.

Bài học thuộc chương **Chuyển đổi client** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**: thiết kế HTTP client tin cậy cho tích hợp dịch vụ từ URI, headers, method, response tới authentication, timeout, retry, connection management, observability và kiểm thử mạng bất thường; thực hành JDK `HttpClient`, Spring `RestClient`/`WebClient` và các client abstraction liên quan. Bài này tập trung **chuyển client viết tay sang Spring HTTP Interface hoặc OpenFeign**, giữ nguyên hành vi wire và vận hành trong suốt migration. `SPECIAL_NOTE` được để trống.

> **Nguyên tắc:** Trước khi đổi implementation, ghi lại contract HTTP và hành vi lỗi hiện tại. Sau migration, cùng một input phải tạo cùng request semantics, cùng auth boundary, cùng deadline/retry policy và cùng domain outcome — trừ những thay đổi có chủ đích đã được review.

## 1. Hai lựa chọn declarative không phải cùng một sản phẩm

Spring Framework có **HTTP Service Clients (HTTP Interfaces)**: khai báo một Java interface bằng các annotations như `@HttpExchange`, `@GetExchange`, `@PostExchange`, rồi tạo proxy thông qua `HttpServiceProxyFactory` và một adapter/connector như `RestClient`, `WebClient` hoặc `RestTemplate`.

**Spring Cloud OpenFeign** tích hợp OpenFeign vào hệ sinh thái Spring Cloud. Interface dùng `@FeignClient`, `@RequestMapping`/`@GetMapping`/`@PostMapping`, các Spring MVC contract annotations, cùng các extension như `RequestInterceptor`, `ErrorDecoder`, `Retryer`, load balancing và circuit breaker integration tùy cấu hình/version.

| Tiêu chí | Spring HTTP Interface | Spring Cloud OpenFeign |
| --- | --- | --- |
| Nguồn API | Spring Framework | Spring Cloud OpenFeign + OpenFeign core |
| Khai báo contract | `@HttpExchange`, `@GetExchange`, `@PostExchange` | `@FeignClient`, Spring MVC mapping annotations |
| Transport | Adapter cho `RestClient`, `WebClient`, `RestTemplate` | Feign client + configured Client/transport |
| Blocking/reactive | Phụ thuộc adapter và kiểu return được hỗ trợ | Spring Cloud OpenFeign chủ yếu blocking |
| Service discovery/load balancing | Cấu hình qua transport/LoadBalancer integration thích hợp | Tích hợp Spring Cloud LoadBalancer khi được bật |
| Error mapping | Status handlers/response exceptions theo adapter | `ErrorDecoder` |
| Request customization | `RestClient` interceptors, `WebClient` filters, adapter | `RequestInterceptor`, capabilities, client config |
| Retry | Do transport/application policy | Feign `Retryer`; Spring Cloud default policy cần được xác minh |
| Circuit breaker | Tích hợp theo kiến trúc ứng dụng | Có thể tích hợp Spring Cloud CircuitBreaker khi starter/flag phù hợp |
| Version alignment | Theo Spring Framework/Spring Boot BOM | Phải khớp Spring Cloud release train với Spring Boot |
| Độ phụ thuộc hệ sinh thái | Framework-level abstraction | Thêm Spring Cloud/Feign dependency và conventions |

Không có lựa chọn nào luôn tốt hơn. HTTP Interface phù hợp khi ứng dụng đã dùng Spring Framework clients và muốn contract declarative mỏng, tự chọn transport. OpenFeign phù hợp khi hệ thống đã sử dụng Spring Cloud, cần conventions/LoadBalancer/capabilities của Feign và team hiểu rõ lifecycle của các extension đó.

### 1.1. Version compatibility phải được kiểm tra trước

- Spring Framework 6.0 giới thiệu HTTP Interface và `HttpServiceProxyFactory`; adapter hỗ trợ `WebClient`/`RestTemplate` tùy API version.
- `RestClient` được giới thiệu từ Spring Framework 6.1; `RestClientAdapter` và `RestClient`-based HTTP Interface dùng được từ dòng này.
- Spring Boot 3.x quản lý phiên bản Spring Framework theo BOM. Không tự nâng một dependency Spring Framework riêng lẻ nếu làm lệch dependency management.
- Spring Cloud OpenFeign phụ thuộc Spring Cloud release train tương thích với Spring Boot release train. Chọn BOM tương ứng; không ghép ngẫu nhiên phiên bản `spring-cloud-starter-openfeign`, Feign core và Spring Framework.
- Ví dụ bài dùng cú pháp Spring Framework 6.1+/Spring Boot 3.x khi dùng `RestClient`; OpenFeign ví dụ theo annotation model Spring Cloud OpenFeign 4.x. Kiểm tra API/version thực trong dự án trước khi copy.

Không dùng `latest` hoặc version số tự đặt trong production build. Dùng Spring Boot/Spring Cloud BOM tương thích và khóa version trong dependency lock/CI theo chính sách tổ chức.

## 2. Khi nào nên giữ client viết tay?

Declarative interface giảm boilerplate nhưng không tự làm một client phức tạp trở nên đơn giản. Một adapter viết tay vẫn có thể hợp lý nếu:

- Protocol không phải HTTP request/response thông thường (custom streaming, signed canonicalization đặc biệt, multipart streaming phức tạp).
- Request flow có state machine nhiều bước, dynamic authentication hoặc request body streaming một lần.
- Cần điều khiển rất cụ thể transport, pooling, cancellation và backpressure.
- Client là thư viện nền tảng cần hỗ trợ nhiều framework/transport mà không muốn phụ thuộc Spring.
- Abstraction mới làm mất khả năng quan sát/kiểm soát quan trọng của transport hiện tại.

Ngược lại, một gateway chỉ gọi vài endpoints với URI/header/body/status ổn định thường có thể dùng HTTP Interface hoặc OpenFeign. Đừng tạo interface cho mọi HTTP call chỉ để giảm vài dòng code; abstraction phải giúp **contract, testability và ownership** rõ hơn.

### 2.1. Cây quyết định ban đầu

```mermaid
flowchart TD
    A["Client viết tay hiện tại"] --> B{"Ứng dụng dùng Spring Framework?"}
    B -->|Không| C["Giữ adapter / chọn client library độc lập"]
    B -->|Có| D{"Đã dùng Spring Cloud OpenFeign?"}
    D -->|Có| E{"Cần Feign ecosystem / LoadBalancer?"}
    E -->|Có| F["Cân nhắc OpenFeign"]
    E -->|Không| G["Cân nhắc HTTP Interface"]
    D -->|Không| H{"Cần reactive end-to-end?"}
    H -->|Có| I["HTTP Interface + WebClient"]
    H -->|Không| J["HTTP Interface + RestClient"]
    F --> K["Giữ nguyên contract, test và migrate từng adapter"]
    G --> K
    I --> K
    J --> K
```

Đây là decision aid, không thay kiểm tra version, support policy và dependency graph của dự án. Nếu service dùng OpenFeign ở nhiều module, chuyển một client riêng sang HTTP Interface có thể tăng số mô hình vận hành; lợi ích cần lớn hơn chi phí đó.

## 3. Ví dụ client viết tay: contract đang bị ẩn trong code

Một client imperative có thể trông như sau:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HandwrittenOrdersClient {
    private final HttpClient http;
    private final ObjectMapper mapper;
    private final String baseUrl;
    private final String token;

    public HandwrittenOrdersClient(
            HttpClient http,
            ObjectMapper mapper,
            String baseUrl,
            String token) {
        this.http = http;
        this.mapper = mapper;
        this.baseUrl = baseUrl;
        this.token = token;
    }

    public PartnerOrderDto getOrder(String id)
            throws IOException, InterruptedException {
        URI uri = URI.create(
            baseUrl + "/v1/orders/" + id);

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(3))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + token)
            .GET()
            .build();

        HttpResponse<String> response = http.send(
            request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 404) {
            throw new PartnerOrderNotFoundException(id);
        }
        if (response.statusCode() < 200 ||
                response.statusCode() >= 300) {
            throw new PartnerApiException(
                response.statusCode(), response.body());
        }
        return mapper.readValue(
            response.body(), PartnerOrderDto.class);
    }
}
```

Đoạn code ngắn nhưng chứa nhiều quyết định:

1. Nối URI bằng string (có thể sai khi `id` chứa `/`, `%`, `+`, Unicode).
2. Token được giữ trong field, có nguy cơ stale token và không tách tenant.
3. Timeout 3 giây là timeout mỗi request, chưa chắc là deadline toàn operation.
4. `404` được map riêng, các status khác thành exception chung.
5. Body lỗi được đưa nguyên vào exception (có nguy cơ chứa PII/secret).
6. Không có explicit proxy/TLS config ở class này; nó ẩn trong `HttpClient` được inject.
7. Retry/pool/observability có thể ở wrapper khác, không hiện trong method.

Khi migration, **đừng vô tình xóa các hành vi này hoặc giữ cả những hành vi không an toàn chỉ vì chúng đang tồn tại**. Phân loại từng behavior thành contract cần giữ, bug cần sửa có chủ đích, hoặc chi tiết implementation không quan trọng.

Các snippet sau giả định DTO/command types tương ứng tồn tại trong adapter:

```java
import java.math.BigDecimal;

public record PartnerOrderDto(
    String id,
    String state) {}

public record CreateOrderRequest(
    BigDecimal amount,
    String currency) {}
```

Trong dự án, đặt mỗi public top-level record vào file riêng và mở rộng fields theo response/request schema thực. `PartnerOrderMapper`, `PartnerOrder` và các custom exceptions là domain types của ứng dụng, không phải classes do Spring tự sinh.

## 4. Lập inventory trước khi tạo interface

Trước khi chọn annotations, lập một bảng cho từng operation:

| Hạng mục | Cần ghi lại | Ví dụ |
| --- | --- | --- |
| Operation | Tên use case/domain | `getOrder(id)` |
| Method/URI | HTTP method, route template, query | `GET /v1/orders/{id}` |
| Encoding | Path/query rules, repeated parameters | ID `A/B` được encode thế nào? |
| Headers | Accept, Content-Type, tenant/correlation, custom | `Accept: application/json` |
| Authentication | Token source, audience/scope, refresh | OAuth2 client credentials |
| Request body | DTO, charset, multipart/streaming | JSON `CreateOrderRequest` |
| Response | DTO, status variants, empty body | 200 DTO, 404 domain not found |
| Error mapping | Status → domain exception | 429 rate limited, 503 unavailable |
| Timeout | Connect, response/read, operation deadline | Connect 1s, operation 3s |
| Retry | Status/exception, max attempts, jitter | GET 503 retry once |
| Redirect | Follow/stop, allowed origins | Stop by default |
| Transport | JDK, HC5, Reactor Netty, proxy, TLS | JDK HTTP/1.1 |
| Pool | Max connections, pending, idle eviction | Per partner |
| Observability | Metrics, trace, log redaction | operation + attempt metrics |
| Tests | Unit, wire, fault, contract | MockWebServer + sandbox |

### 4.1. Đừng migration dựa trên việc “đọc code thấy có vẻ vậy”

Một behavior có thể nằm ở:

- `HttpClient.Builder` hoặc JVM system properties.
- `ClientHttpRequestFactory` / Apache HC5 pool.
- `WebClient` `ExchangeFilterFunction` / Reactor Netty `ConnectionProvider`.
- `RequestInterceptor`, `ErrorDecoder`, `Retryer` của Feign.
- Spring Security OAuth2 client manager.
- Resilience4j retry/circuit breaker/bulkhead.
- Gateway/service mesh/forward proxy.
- Load balancer và DNS.

Hãy đọc đúng bean/configuration được production inject và quan sát request thực. Một class client không thể hiện hết đường đi.

## 5. Chuyển sang Spring HTTP Interface

HTTP Interface tách **khai báo contract** khỏi **transport implementation**. Interface mô tả method, path, query, headers và body; một proxy được tạo bởi `HttpServiceProxyFactory` sẽ ủy quyền request cho adapter đã cấu hình.

### 5.1. Khai báo contract cho một partner

```java
import java.util.List;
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
public interface PartnerOrdersHttpApi {

    @GetExchange("/orders/{id}")
    PartnerOrderDto getOrder(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Tenant-ID") String tenantId,
        @RequestParam(name = "include", required = false)
            List<String> include);

    @PostExchange(
        url = "/orders",
        contentType = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto createOrder(
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @RequestBody CreateOrderRequest request);
}
```

Các annotations:

- `@HttpExchange` có thể đặt base URL/path, headers mặc định, content type và accept cho contract.
- `@GetExchange`/`@PostExchange` mô tả HTTP method và path.
- `@PathVariable` thay giá trị path segment theo URI builder của framework.
- `@RequestParam` ánh xạ query parameters; với collection, kiểm tra cách serialize repeated values theo contract.
- `@RequestHeader` truyền headers theo từng call; hữu ích cho tenant/token/correlation có scope theo request.
- `@RequestBody` dùng message converters/codec của adapter để serialize payload.

Khai báo tên parameter tường minh (`@PathVariable("id")`, `@RequestParam(name="include")`) để tránh phụ thuộc compiler `-parameters` hoặc tên biến khi build khác nhau. Kiểm thử ID chứa reserved characters và repeated query values.

### 5.2. Tạo proxy bằng RestClientAdapter (Spring Framework 6.1+)

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration(proxyBeanMethods = false)
class PartnerOrdersHttpInterfaceConfig {

    @Bean
    PartnerOrdersHttpApi partnerOrdersHttpApi(
            RestClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl) {

        var jdk = java.net.http.HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(1))
            .followRedirects(
                java.net.http.HttpClient.Redirect.NEVER)
            .build();

        var requestFactory =
            new JdkClientHttpRequestFactory(jdk);
        requestFactory.setReadTimeout(Duration.ofSeconds(3));

        RestClient restClient = bootBuilder
            .baseUrl(baseUrl)
            .requestFactory(requestFactory)
            .build();

        var adapter = RestClientAdapter.create(restClient);
        var factory = HttpServiceProxyFactory
            .builderFor(adapter)
            .build();

        return factory.createClient(PartnerOrdersHttpApi.class);
    }
}
```

Đây là cấu hình minh họa cho Spring Framework 6.1+; `JdkClientHttpRequestFactory`/request factory timeout APIs phụ thuộc version và JDK transport. Connect timeout và read timeout **không tự thay thế total operation deadline**. Khi production dùng Apache HC5 hoặc custom factory, thay phần transport bằng đúng factory đó thay vì mặc định chuyển sang JDK. Nếu builder do Boot inject có customizers/observability, việc gọi `requestFactory(...)` có thể thay transport mặc định; xác minh metrics, TLS, proxy và interceptors sau khi thay.

### 5.3. Gọi client từ gateway domain

```java
import java.util.List;
import org.springframework.stereotype.Component;

@Component
public class PartnerOrdersGateway {
    private final PartnerOrdersHttpApi api;
    private final PartnerTokenProvider tokens;
    private final TenantContext tenantContext;

    public PartnerOrdersGateway(
            PartnerOrdersHttpApi api,
            PartnerTokenProvider tokens,
            TenantContext tenantContext) {
        this.api = api;
        this.tokens = tokens;
        this.tenantContext = tenantContext;
    }

    public PartnerOrder getOrder(String id) {
        var dto = api.getOrder(
            id,
            "Bearer " + tokens.currentAccessToken(),
            tenantContext.requiredTenantId(),
            List.of("items"));
        return PartnerOrderMapper.toDomain(dto);
    }
}
```

Gateway giữ DTO/partner schema ở adapter boundary, ánh xạ sang domain để phần còn lại của ứng dụng không phụ thuộc API đối tác. **Không lưu access token trong singleton field hoặc annotation mặc định** nếu token thay đổi theo tenant/expiry. Token provider phải cấp credential đúng audience/scope theo caller; không dùng một token cho mọi requests.

### 5.4. Map status thành domain exceptions ở transport boundary

HTTP Interface method trả DTO sẽ thường ném response exception theo adapter khi gặp status error, trừ khi cấu hình handler riêng. Có thể đặt status handler ở `RestClient`:

```java
import org.springframework.web.client.RestClient;

RestClient client = bootBuilder
    .defaultStatusHandler(
        status -> status.value() == 404,
        (request, response) -> {
            throw new PartnerOrderNotFoundException();
        })
    .defaultStatusHandler(
        status -> status.value() == 429 ||
                  status.value() == 503,
        (request, response) -> {
            throw new PartnerTemporarilyUnavailableException(
                response.getStatusCode());
        })
    .build();
```

Đây là mảnh cấu hình status mapping, cần kết hợp với base URL, request factory và proxy/TLS config của `RestClient` ở trên. Không biến mọi 4xx/5xx thành cùng một exception nếu caller cần phân biệt not found, rate limited, validation, authentication và transient failure. Error body có thể chứa PII; chỉ parse fields allowlisted và redact logs.

### 5.5. Khi cần response headers/status, không chỉ DTO

Một operation đôi khi cần `ETag`, `Location`, `Retry-After` hoặc response status:

```java
import org.springframework.http.ResponseEntity;

@GetExchange("/orders/{id}")
ResponseEntity<PartnerOrderDto> getOrderWithMetadata(
    @PathVariable("id") String id);
```

Dùng kiểu return phù hợp API và adapter/version hỗ trợ; xác minh behavior cho empty body/204. Nếu domain chỉ cần DTO, đừng để `ResponseEntity` lan khắp service layer. Map metadata thành một result/domain type rõ ràng ở gateway.

## 6. HTTP Interface với WebClient khi cần reactive

HTTP Interface cũng có thể được gắn với `WebClient` thông qua `WebClientAdapter`. Điều này giữ contract annotations nhưng thay transport/reactive lifecycle.

### 6.1. Khai báo reactive contract

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange("/v1")
public interface ReactivePartnerOrdersApi {
    @GetExchange("/orders/{id}")
    Mono<PartnerOrderDto> getOrder(
        @PathVariable("id") String id);
}
```

Không trộn `Mono`/`Flux` vào một interface mà proxy lại được tạo với blocking `RestClientAdapter`. Chọn adapter và return types nhất quán; `WebClientAdapter` là lựa chọn reactive. Nếu application đang blocking end-to-end, không chuyển toàn bộ flow sang reactive chỉ vì muốn dùng declarative annotations.

### 6.2. Tạo proxy từ WebClient

```java
import java.time.Duration;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.netty.http.client.HttpClient;

@Configuration(proxyBeanMethods = false)
class ReactivePartnerOrdersConfig {
    @Bean
    ReactivePartnerOrdersApi reactivePartnerOrdersApi(
            WebClient.Builder bootBuilder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        HttpClient transport = HttpClient.create()
            .responseTimeout(Duration.ofSeconds(3));
        WebClient webClient = bootBuilder
            .baseUrl(baseUrl)
            .clientConnector(
                new ReactorClientHttpConnector(transport))
            .build();
        var adapter = WebClientAdapter.create(webClient);
        return HttpServiceProxyFactory.builderFor(adapter)
            .build()
            .createClient(ReactivePartnerOrdersApi.class);
    }
}
```

`responseTimeout` là transport response timeout theo Reactor Netty semantics, không phải total logical deadline gồm queue/retry/backoff. Cấu hình production cần thêm proxy/TLS/connection provider/metrics tương ứng và verify đúng Boot customizers. Khi tạo `Mono`, request thường chỉ bắt đầu khi có subscription; test phải subscribe và chờ terminal signal.

### 6.3. Tránh gọi block trong event-loop

Gateway reactive nên trả `Mono<PartnerOrder>`/`Flux<...>` và compose xuyên suốt flow. Nếu caller servlet/blocking cần lấy kết quả, boundary có thể chủ động block trên thread phù hợp với timeout rõ; **không** gọi `.block()` bên trong Reactor event-loop hoặc callback đang chạy trên Netty event-loop. Migration từ blocking sang reactive cần một kế hoạch riêng về thread model, cancellation và context propagation.

## 7. Chuyển sang Spring Cloud OpenFeign

OpenFeign tạo client proxy từ interface được đánh dấu `@FeignClient`. Spring Cloud OpenFeign cung cấp integration với Spring Environment, Spring MVC annotations và các extension của Feign; transport thực tế phụ thuộc client implementation/auto-configuration và dependencies có trong ứng dụng.

### 7.1. Dependency và enable scanning

Trong Maven, dùng Spring Cloud BOM tương thích với Spring Boot version của dự án, sau đó thêm starter:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>org.springframework.cloud</groupId>
      <artifactId>spring-cloud-dependencies</artifactId>
      <version><!-- compatible release train --></version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-openfeign</artifactId>
  </dependency>
</dependencies>
```

Version trong BOM phải được chọn từ ma trận compatibility Spring Boot/Spring Cloud chính thức của dự án. Không chép một version số bất kỳ vào ví dụ hoặc nâng Feign core riêng lẻ.

```java
import org.springframework.cloud.openfeign.EnableFeignClients;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.SpringApplication;

@SpringBootApplication
@EnableFeignClients(basePackages = "com.example.integration.partner")
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            IntegrationApplication.class, args);
    }
}
```

Giới hạn `basePackages` hoặc chỉ định client classes rõ ràng để tránh scan nhầm interfaces ngoài module. Đừng enable Feign trên toàn bộ package gốc nếu application chứa test clients, internal interfaces hoặc cấu hình không liên quan.

### 7.2. Khai báo Feign contract

```java
import java.util.List;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.http.MediaType;

@FeignClient(
    name = "partner-orders",
    contextId = "partnerOrdersClient",
    url = "${partners.orders.base-url}",
    configuration = PartnerOrdersFeignConfiguration.class)
public interface PartnerOrdersFeignApi {

    @GetMapping(
        value = "/v1/orders/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto getOrder(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Tenant-ID") String tenantId,
        @RequestParam(name = "include", required = false)
            List<String> include);

    @PostMapping(
        value = "/v1/orders",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    PartnerOrderDto createOrder(
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("Idempotency-Key") String idempotencyKey,
        @RequestBody CreateOrderRequest request);
}
```

`name` là service/client identity trong Feign context; `contextId` giúp phân biệt các cấu hình khi có nhiều clients cùng service name. Khi có `url`, client thường gọi trực tiếp URL cấu hình; khi không có URL, Spring Cloud LoadBalancer có thể resolve theo service name nếu dependency/integration được bật. Không nghĩ chỉ vì `name="partner-orders"` là đã có service discovery trong mọi project.

### 7.3. Cấu hình riêng cho Feign client

```java
import feign.Request;
import feign.Retryer;
import feign.codec.ErrorDecoder;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;

// Cố ý không đánh dấu @Configuration nếu class này chỉ được
// dùng riêng trong @FeignClient(configuration = ...).
public class PartnerOrdersFeignConfiguration {

    @Bean
    Request.Options partnerRequestOptions() {
        return new Request.Options(
            1, TimeUnit.SECONDS,
            3, TimeUnit.SECONDS,
            false);
    }

    @Bean
    Retryer partnerRetryer() {
        return Retryer.NEVER_RETRY;
    }

    @Bean
    ErrorDecoder partnerErrorDecoder() {
        ErrorDecoder defaults = new ErrorDecoder.Default();
        return (methodKey, response) -> {
            if (response.status() == 404) {
                return new PartnerOrderNotFoundException();
            }
            if (response.status() == 429 ||
                    response.status() == 503) {
                return new PartnerTemporarilyUnavailableException(
                    response.status());
            }
            return defaults.decode(methodKey, response);
        };
    }

}
```

`Request.Options` constructor signatures thay đổi theo Feign versions; ví dụ dùng API nhận timeout và `TimeUnit` trong Feign version tương ứng. Kiểm tra compile/API của BOM đang dùng. Cấu hình `Retryer.NEVER_RETRY` là lựa chọn minh họa để **không vô tình nhân đôi retry**; nếu hệ thống cần retry, thiết kế policy và test số attempts ở một tầng ownership rõ.

**Phạm vi bean:** nếu class cấu hình Feign riêng bị component-scan như `@Configuration` toàn cục, các beans của nó có thể áp dụng rộng hơn dự định. Giữ class ngoài component scan hoặc cô lập package/bean configuration theo khuyến nghị của Spring Cloud OpenFeign. Không vô tình áp dụng partner error decoder/timeouts cho mọi Feign clients. Ví dụ interceptor auth là một lựa chọn thay thế ở phần 9.4; không bật đồng thời interceptor và truyền cùng header parameters nếu không có chủ đích.

### 7.4. Đường đi từ proxy tới domain

```java
import org.springframework.stereotype.Component;
import java.util.List;

@Component
public class PartnerOrdersFeignGateway {
    private final PartnerOrdersFeignApi api;
    private final PartnerOrderMapper mapper;
    private final PartnerTokenProvider tokens;
    private final TenantContext tenant;

    public PartnerOrdersFeignGateway(
            PartnerOrdersFeignApi api,
            PartnerOrderMapper mapper,
            PartnerTokenProvider tokens,
            TenantContext tenant) {
        this.api = api;
        this.mapper = mapper;
        this.tokens = tokens;
        this.tenant = tenant;
    }

    public PartnerOrder getOrder(String id) {
        PartnerOrderDto dto = api.getOrder(
            id,
            "Bearer " + tokens.currentAccessToken(),
            tenant.requiredTenantId(),
            List.of("items"));
        return mapper.toDomain(dto);
    }
}
```

Gateway minh họa ở đây truyền token/tenant rõ ràng qua method; nếu dùng `RequestInterceptor` thì không cần truyền hai headers lần nữa. **Chọn một cơ chế sở hữu auth** để tránh duplicate headers. Với token động, interceptor phải lấy token tại thời điểm request, không capture một token đã hết hạn khi bean được tạo.

### 7.5. OpenFeign ErrorDecoder không phải Retryer

`ErrorDecoder` phân loại **HTTP response non-2xx** thành exception. `Retryer` quyết định có thử lại các exception thuộc diện retryable theo Feign semantics hay không. Trả một domain exception thông thường từ decoder thường không tự tạo retry; để retry cần policy rõ (ví dụ `RetryableException`) và idempotency/budget. Không biến mọi 503 thành retryable một cách mặc định.

Spring Cloud OpenFeign có defaults riêng, bao gồm retry behavior của Spring Cloud so với Feign core. **Không dựa vào default ngầm:** cấu hình explicit `Retryer.NEVER_RETRY` nếu mong muốn không retry ở Feign layer, hoặc một Retryer có bounded policy nếu Feign là owner. Kiểm tra thêm retry ở SDK, application service và Resilience4j để không nhân số attempts giữa layers.

## 8. Mapping annotations: tên giống nhau không đảm bảo semantics giống nhau

| Mục đích | HTTP Interface | OpenFeign |
| --- | --- | --- |
| Base contract | `@HttpExchange("/v1")` | `@FeignClient(..., url=...)` + path trong mapping |
| GET | `@GetExchange("/orders/{id}")` | `@GetMapping("/v1/orders/{id}")` |
| POST | `@PostExchange(...)` | `@PostMapping(...)` |
| Path variable | `@PathVariable("id")` | `@PathVariable("id")` |
| Query parameter | `@RequestParam("include")` | `@RequestParam("include")` |
| Request header | `@RequestHeader("X-Tenant-ID")` | `@RequestHeader("X-Tenant-ID")` |
| Request body | `@RequestBody` | `@RequestBody` |
| Content negotiation | `accept`/`contentType` ở exchange | `produces`/`consumes` mapping |
| Client-specific config | Bean adapter/transport | `configuration` trong `@FeignClient` |
| Error mapping | RestClient/WebClient status handler | `ErrorDecoder` |
| Retry | Transport/application layer | Feign `Retryer` và/hoặc application layer |

### 8.1. Những khác biệt cần test cụ thể

- **Base path:** HTTP Interface có thể đặt base path ở type-level `@HttpExchange("/v1")`; Feign thường kết hợp URL/name với path trong mapping. Tránh lặp `/v1` hai lần.
- **Parameter names:** ghi tên rõ ràng trong annotations; build flags/reflection metadata có thể khác giữa modules.
- **Collections:** `List<String>` trong query có thể tạo repeated parameters; server có thể mong comma-delimited. Test actual URI.
- **Optional/null:** null query/header/body có thể bị bỏ, thành empty hoặc gây lỗi tùy annotation/encoder. Xác minh contract.
- **Media type:** `accept`, `produces`, `contentType`, `consumes` không hoán đổi tùy tiện; request body và response negotiation là hai hướng.
- **Response type:** DTO, `ResponseEntity<T>`, `void`, `Mono<T>`/`Flux<T>` phụ thuộc adapter. Đặc biệt test `204 No Content` và empty body.
- **Multipart/stream:** encoder và replayability khác nhau; test payload bytes/boundary và retry policy.
- **URI encoding:** URI builder/Feign encoder có thể encode reserved characters khác nhau; không dựa vào annotation names để suy ra wire parity.

### 8.2. Không dùng chung một interface để che khác biệt transport

Một contract có thể tái sử dụng cho adapter blocking/reactive nếu kiểu return và API support phù hợp; nhưng việc tạo nhiều proxy cho cùng interface không tự bảo đảm cùng timeout, pool, retry hay auth. Nên đặt configuration rõ và có integration tests riêng cho từng transport được sử dụng.

## 9. Giữ authentication và tenant context đúng phạm vi

Đây là một trong các lỗi migration nguy hiểm nhất: client cũ lấy token mới mỗi request, client declarative mới lại capture token tại lúc bean khởi tạo; hoặc `RequestInterceptor` dùng `ThreadLocal` nhưng request chạy trên thread khác.

### 9.1. Ba cách đưa credentials vào request

| Cách | Khi phù hợp | Rủi ro |
| --- | --- | --- |
| Method parameter `@RequestHeader` | Token/tenant tường minh theo operation | Chữ ký interface dài; caller phải truyền đúng |
| `RestClient` interceptor / `WebClient` filter | Auth provider tập trung, client scope rõ | Phải bảo đảm token lấy tại thời điểm request |
| Feign `RequestInterceptor` | Auth áp dụng cho mọi call của một Feign client | Interceptor có thể bị cấu hình global hoặc context propagation sai |

Không dùng `defaultHeader("Authorization", "...")` chứa một access token tĩnh trong singleton client nếu token có expiry/refresh hoặc request đến từ nhiều tenants. Header tĩnh chỉ hợp lý với credential thực sự cố định, được quản lý/rotate an toàn và chỉ thuộc một partner identity.

### 9.2. Token provider phải cấp token theo request context

Một abstraction đơn giản:

```java
public interface PartnerTokenProvider {
    String currentAccessToken();
}

public interface TenantContext {
    String requiredTenantId();
}
```

Production implementation có thể dùng Spring Security OAuth2 Client hoặc token service nội bộ; interface minh họa chỉ làm rõ dependency. Nếu token được cấp theo registration/tenant, method cần nhận đúng principal/tenant hoặc dùng context propagation có kiểm soát. Không giả định `ThreadLocal` tự truyền qua `CompletableFuture`, Reactor scheduler hoặc Feign async executor.

### 9.3. HTTP Interface: header theo từng call

Ví dụ `PartnerOrdersHttpApi` ở phần 5 truyền `Authorization` và `X-Tenant-ID` thành parameters. Đây là cách dễ audit vì caller nhìn thấy credential boundary. Nếu muốn bỏ header khỏi method signature, thêm `ClientHttpRequestInterceptor` vào `RestClient` hoặc `ExchangeFilterFunction` vào `WebClient` và inject token provider; test phải xác nhận token được lấy **mỗi request**, không phải một lần lúc startup.

### 9.4. OpenFeign: RequestInterceptor không phải nơi cache token

```java
import feign.RequestInterceptor;

RequestInterceptor authInterceptor(
        PartnerTokenProvider tokens,
        TenantContext tenant) {
    return template -> {
        String token = tokens.currentAccessToken();
        template.removeHeader("Authorization");
        template.header("Authorization", "Bearer " + token);
        template.removeHeader("X-Tenant-ID");
        template.header("X-Tenant-ID", tenant.requiredTenantId());
    };
}
```

Feign interceptor thường được gọi trong quá trình dựng từng request; provider phải thread-safe và trả token đúng context. Nếu `TenantContext` dựa vào servlet `ThreadLocal`, kiểm tra context propagation trong mọi execution path. Không giữ token trong field của interceptor, không log `RequestTemplate.headers()` và không gắn một admin token cho mọi callers.

### 9.5. Redirect và credential forwarding

Migration có thể thay redirect default. Giữ `Redirect.NEVER` trong triage đầu nếu client cũ dừng ở 3xx. Nếu client cũ follow redirect, ghi lại:

- Status 301/302/303/307/308 và method/body behavior.
- Same-origin hay cross-origin; scheme/host/port có đổi không.
- Authorization/Cookie có được forward hay loại bỏ.
- Body publisher có replayable không.
- Redirect loop/max hops và downgrade HTTPS → HTTP.

Không bật follow redirects tự động trên client mang Bearer token nếu không có allowlist và kiểm thử cross-origin. Không để credential của partner A được gửi tới origin B.

## 10. Timeout: giữ cả attempt timeout lẫn operation deadline

Một cấu hình cũ có thể có connect timeout 1 giây và request timeout 3 giây; migration sang Feign `Request.Options` hoặc Reactor Netty `responseTimeout` không chắc giữ cùng semantics.

### 10.1. Tách các loại timeout

| Budget | Bảo vệ điều gì? | Vị trí thường cấu hình |
| --- | --- | --- |
| DNS/route | Name resolution và route discovery | Resolver/runtime/network |
| Connect timeout | Thiết lập TCP/TLS connection mới | JDK/HC5/Netty request factory |
| Pool acquire timeout | Chờ connection/stream slot | Connection provider/pool |
| Response/read timeout | Chờ response hoặc bytes theo transport | Request factory/Netty/Feign options |
| Per-attempt timeout | Một HTTP exchange | Request/transport |
| Logical operation deadline | Toàn bộ use case gồm queue, attempts, backoff, decode | Application/gateway/resilience layer |

Không cộng các timeout rồi giả định tổng sẽ tự nhỏ hơn deadline. Ví dụ caller có 2 giây; nếu pool acquire 500 ms, attempt 1 timeout 1 giây, backoff 300 ms và attempt 2 lại được cấp 1 giây mới, tổng có thể vượt 2 giây. Mỗi lần chuẩn bị attempt mới phải tính remaining budget.

### 10.2. OpenFeign Request.Options

`Request.Options` cấu hình connect/read timeout cho Feign client theo version/transport. Nó **không tự đặt** một logical deadline xuyên qua nhiều retries hoặc application queue. Để giữ behavior cũ, đối chiếu connect/read timeout, redirect, pool acquire, TLS handshake và total operation budget riêng.

### 10.3. RestClient/JDK request factory

Với HTTP Interface dùng `RestClient`, request factory quyết định cách connect/read timeout được áp dụng. `JdkClientHttpRequestFactory` dùng JDK HttpClient; Apache HC5 factory có cấu hình connection pool và timeout khác. Không thay factory nếu chưa xác minh proxy, TLS, response body streaming, redirects, pool và metrics.

### 10.4. WebClient/Reactor Netty

`responseTimeout` là transport-specific response timeout; `.timeout(Duration)` trên `Mono`/`Flux` là reactive operator timeout. Pool acquire timeout lại là lớp khác. Cần outer deadline cho operation và cancellation cleanup. Đừng đặt tất cả bằng cùng một giá trị rồi giả định exception cho biết chính xác tầng đã hết hạn.

### 10.5. Test deadline trong migration

Tạo upstream stub chậm headers/body và kiểm tra:

1. Client timeout xảy ra theo policy dự kiến.
2. Harness có timeout chờ hữu hạn riêng.
3. Không còn request/retry orphaned sau deadline.
4. Connection/stream resources được release theo transport contract.
5. Error được map đúng category (timeout, not-found, rate-limited, decode).

Test bằng `MockWebServer` hoặc WireMock có response delay; không gọi IP Internet “không phản hồi” để kiểm tra connect timeout. Một delayed response headers test không chứng minh TCP connect timeout.

## 11. Retry, circuit breaker và load balancing phải có một owner

Chuyển từ client viết tay sang declarative proxy dễ tạo **retry chồng retry**. Ví dụ:

```text
Application service: retry 2 times
  -> OpenFeign Retryer: retry 2 times
      -> HTTP SDK/transport: retry once

Worst-case attempts may multiply across layers.
```

Không chỉ tính retry count trong một class. Xác định ownership:

| Policy | Owner khuyến nghị | Test cần có |
| --- | --- | --- |
| HTTP status → domain error | Client adapter/ErrorDecoder | 404/429/503 mapping |
| Retry business operation | Một application/resilience layer | Total attempts + deadline |
| Transport-level retry | Chỉ khi rõ semantics và idempotency | Wire attempts và body replay |
| Circuit breaker | Một layer bảo vệ upstream | State transitions, open rejection |
| Bulkhead/concurrency | Service/partner quota boundary | Active/pending/reject behavior |
| Load balancing | Spring Cloud LoadBalancer/transport | Instance selection, retry across instances |

### 11.1. Idempotency và body replayability

- GET thường safe/idempotent theo contract; vẫn có thể bị rate limit.
- PUT có thể idempotent theo resource semantics; body phải replayable.
- POST mutation không tự retry khi timeout nếu outcome chưa rõ; dùng idempotency key ổn định và reconciliation.
- Multipart/streaming body một lần không chắc replay được sau redirect/retry.
- TLS trust failure, 401/403 do scope, 400/415 do contract sai không nên retry mù.

### 11.2. OpenFeign retry behavior phải explicit

Spring Cloud OpenFeign có thể cung cấp default `Retryer.NEVER_RETRY`, khác với behavior của Feign core mặc định. Cấu hình explicit để người đọc không phải đoán; nếu retry ở application layer, giữ Feign retry disabled. Nếu Feign là owner, dùng bounded retryer, backoff/jitter, `Retry-After` và remaining deadline; test số request thực ở server stub.

### 11.3. Circuit breaker không thay retry policy

Circuit breaker ngăn tiếp tục gọi upstream khi health thresholds bị vượt; retry thử lại một operation lỗi tạm thời. Nếu breaker OPEN, không retry local rejection như thể remote 503. Nếu tích hợp Spring Cloud CircuitBreaker với Feign, xác minh starter/flag và fallback behavior đang dùng; fallback không được trả dữ liệu giả khiến caller tưởng giao dịch thành công.

### 11.4. Load balancing thay đổi semantics của destination

Khi Feign dùng service name thay URL tĩnh, Spring Cloud LoadBalancer có thể chọn instance khác nhau; retry/failover có thể chuyển request sang instance khác. Khi HTTP Interface dùng `RestClient`/`WebClient`, phải tích hợp load balancing theo transport/framework version nếu cần. Không so sánh một client gọi URL tĩnh với một client service-discovery rồi quy khác biệt latency cho annotation model.

## 12. Connection pooling và transport lifecycle

HTTP Interface là proxy abstraction, không phải connection pool. Pool được quyết định bởi transport adapter:

| HTTP Interface adapter | Transport thường gặp | Cấu hình cần kiểm tra |
| --- | --- | --- |
| `RestClient` + JDK factory | JDK `HttpClient` | Connection reuse, redirects, proxy, connect/request timeout, HTTP version |
| `RestClient` + Apache factory | Apache HttpClient 5 | Max total/per-route, pending lease, idle eviction, TLS, proxy |
| `WebClient` + Reactor Netty | Reactor Netty | `ConnectionProvider`, max connections, pending acquire, response timeout, event-loop |
| `RestTemplate` adapter | Request factory được chọn | Pool/timeout/SSL/proxy theo factory |
| OpenFeign | Feign `Client` implementation | Apache HC5/OkHttp/default client, pool, timeout, retry, lifecycle |

Không giả định thêm `spring-cloud-starter-openfeign` là tự động có Apache HC5/OkHttp theo mong muốn. Dependency classpath, Spring Cloud version và property settings ảnh hưởng Feign transport. Kiểm tra client implementation thực tế và pool metrics.

### 12.1. Một client instance cho một upstream/configuration scope

Thông thường tạo client/proxy bean dùng chung cho một upstream/configuration scope; không tạo client mới mỗi request vì có thể phá connection reuse và tăng TLS handshakes. Tuy nhiên không dùng chung mutable state như tenant token/cookie jar giữa callers. Tách:

- **Transport lifecycle:** shared, bounded, được đóng đúng lifecycle của application.
- **Request identity:** được xác định per request.
- **Operation context:** deadline, correlation, idempotency key theo use case.
- **Response body:** được consume/close theo contract để không giữ connection.

### 12.2. Pool config phải giữ được behavior cũ

Ghi lại max connections/per route, max pending acquire, acquire timeout, idle/lifetime, keep-alive, eviction và HTTP/2 stream concurrency. Sau migration đo:

- Active/idle/pending connections.
- Acquire wait p95/p99 và timeout.
- Connection churn/TLS handshake rate.
- Requests in-flight và response latency.
- Upstream 429/503 khi concurrency tăng.

Tăng pool không tự tăng upstream capacity; nếu partner quota thấp, pool lớn hơn có thể làm overload nhanh hơn.

### 12.3. Đóng resource đúng lifecycle

Spring-managed transport beans phải có lifecycle cleanup tương ứng (ví dụ Reactor Netty `ConnectionProvider.dispose()` khi provider do ứng dụng tạo). Không đóng shared client sau mỗi call. Không dùng API `close()` từ JDK mới trên code target Java 17 nếu version không hỗ trợ. Response streams phải được consume/close theo API; cancellation không tự bảo đảm remote mutation rollback.

## 13. Proxy, TLS, mTLS và redirects trong migration

Chuyển abstraction có thể vô tình đổi transport và bỏ proxy/truststore/client certificate settings:

| Yếu tố | Cần đối chiếu trước/sau |
| --- | --- |
| Forward proxy | Proxy host/port, scheme, credentials, no-proxy bypass |
| HTTPS CONNECT | CONNECT routing, 407 handling, tunnel timeout |
| TLS trust | CA roots/intermediates, corporate inspection CA |
| Hostname verification | SAN và URL hostname, không tắt endpoint identification |
| SNI | Server name theo URI host |
| mTLS | Client certificate/key, key rotation, peer trust |
| TLS versions/ciphers | Supported protocols và policy |
| ALPN | HTTP/1.1 vs HTTP/2 negotiation |
| Redirect | Same-origin/cross-origin, auth forwarding, downgrade |
| Egress IP | NAT/proxy/service mesh path, partner allowlist |

### 13.1. HTTP Interface không tự kế thừa cấu hình JDK client viết tay

Nếu client cũ dùng một `HttpClient` đã cấu hình explicit `ProxySelector`, custom `SSLContext`, client certificate, `connectTimeout` và `Redirect.NEVER`, việc tạo một `RestClient` mới bằng default builder **không** tự kế thừa các cài đặt đó. Đưa transport hiện có vào `JdkClientHttpRequestFactory` khi phù hợp, hoặc chuyển cấu hình sang factory/connector mới và test handshake/route thực.

### 13.2. OpenFeign transport cũng cần cấu hình riêng

Feign `Client` có thể là JDK/Apache HC5/OkHttp implementation tùy version/dependencies. Proxy/TLS/pooling config cần được gắn vào client implementation thực tế; `Request.Options` không cấu hình CA trust hoặc mTLS. Không nghĩ `@FeignClient` tự đọc mọi JVM/environment proxy settings giống curl.

### 13.3. Test TLS và proxy sau khi thay transport

Tối thiểu:

- HTTPS local stub với test CA để xác nhận trust chain và hostname verification.
- Negative case certificate không tin cậy/hostname mismatch.
- Proxy stub cho HTTP và CONNECT path nếu production dùng proxy.
- mTLS success/failure nếu upstream yêu cầu client certificate.
- Cross-origin redirect test để xác minh không rò Authorization/Cookie.
- Staging smoke test qua đúng egress/proxy path trước canary.

Không tắt TLS verification hoặc dùng trust-all để làm test pass. Không đưa private keys, truststore passwords hay production tokens vào repository.

## 14. Observability: giữ metric và trace continuity

Một migration có thể giữ response đúng nhưng làm metric biến mất hoặc tên/tag thay đổi, khiến on-call mất khả năng nhận biết upstream đang lỗi.

### 14.1. Theo dõi cả operation và HTTP attempt

| Signal | Mục đích |
| --- | --- |
| Logical operation count/outcome | Caller có nhận được kết quả nghiệp vụ không |
| HTTP client request count/status | Có bao nhiêu exchanges thực sự được gửi |
| Attempt count per operation | Retry amplification |
| Operation latency p95/p99 | Bao gồm acquire/retry/backoff theo định nghĩa |
| HTTP attempt latency | Thời gian mỗi exchange |
| Pool active/pending/acquire | Saturation trước khi gửi |
| Circuit/bulkhead state | Local rejection khác remote response |
| DNS/connect/TLS errors | Transport failures không có HTTP status |
| Decode/domain errors | Response có tới nhưng không dùng được |

HTTP Interface dùng RestClient/WebClient có thể tích hợp Spring/Micrometer observation tùy Boot version và builder/connector. OpenFeign có thể dùng Micrometer capabilities khi dependency/configuration phù hợp. **Không giả định đổi client sẽ giữ nguyên metric name, tag set hoặc span topology.** So sánh dashboard và alert queries trước/sau.

### 14.2. Không làm mất trace context

Kiểm tra `traceparent`, baggage/correlation propagation qua interceptors/filters/Feign capabilities và async context. Tránh đưa order IDs, tenant IDs, raw URLs, token hoặc exception messages vào metric labels. Bảo đảm secret headers được redact trong logs/traces.

### 14.3. Logging không được thay đổi payload semantics

Một interceptor log request body có thể buffer body hoặc consume stream; streaming body sau migration có thể không replay được. Dùng structured logging ở mức method/route/status/latency, redact secrets và sampling. Không bật wire logging toàn bộ production traffic để chứng minh parity.

## 15. Test strategy: contract trước, transport sau

Một bộ test migration nên chứng minh **cùng contract** và **cùng vận hành** qua từng tầng:

| Tầng | Mục tiêu | Công cụ/ví dụ |
| --- | --- | --- |
| Mapper/domain unit | DTO → domain, invariants | JUnit thuần |
| Annotation/contract | Method/path/query/header/body | HTTP Interface/Feign proxy + local server |
| JSON codec | Naming, decimal, dates, null | Jackson configured ObjectMapper |
| HTTP status mapping | 404/409/429/503 → domain exceptions | MockWebServer/WireMock |
| Transport | Proxy/TLS/redirect/connection reuse | Local proxy + HTTPS stub |
| Reliability | Timeout/retry/cancel/bulkhead | Delayed responses, reset, request count |
| Observability | Metrics/spans/redaction | Spring context integration tests |
| Contract/provider | Partner API compatibility | OpenAPI/Pact/provider verification |
| Sandbox E2E | Real credentials/route trong môi trường test | Approved partner sandbox |

### 15.1. Golden request comparison

Từ client cũ và client mới, gửi cùng synthetic input tới hai local stubs/recorders riêng và so:

- Method, request-target, query parameters và encoding.
- Header names/values không nhạy cảm, auth header presence/type.
- Content-Type/Accept, body JSON tree/bytes theo contract.
- Redirect hops và destination.
- Số attempts cho một logical operation.
- Status/error category và domain result.

Không so raw header order/case hoặc JSON whitespace/property order nếu contract không yêu cầu; so semantics. Không lưu Authorization/Cookie/PII vào fixture.

### 15.2. MockRestServiceServer không phải HTTP socket

`MockRestServiceServer` hữu ích để test Spring request construction/status handling nhưng chặn request ở request-factory boundary; nó không chứng minh DNS/TCP/TLS/proxy. Đối với wire behavior, dùng MockWebServer/WireMock trên ephemeral loopback port và assert recorded request. Đối với HTTPS, dùng test CA. Đối với corporate proxy, test proxy CONNECT riêng.

### 15.3. Kiểm tra cả positive và negative cases

- 200 JSON hợp lệ và body empty/204.
- 404, 409, 401/403, 429/503.
- JSON sai schema, Content-Type sai, oversized body.
- Path ID có reserved characters; query collection/repeated values.
- Missing/expired token, tenant isolation.
- Redirect cross-origin, TLS invalid cert, proxy 407.
- Connect/response/pool acquire timeout.
- Retry số lần đúng, idempotency key giữ nguyên.
- Cancellation/stream close và pool resource release.

### 15.4. HTTP Interface: test proxy qua local HTTP socket

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class PartnerOrdersHttpInterfaceTest {
    @Test
    void preservesMethodPathQueryAndHeaders() throws Exception {
        MockWebServer upstream = new MockWebServer();
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("""
                {"id":"ord-42","state":"PAID"}
                """));
        upstream.start();

        try {
            RestClient restClient = RestClient.builder()
                .baseUrl(upstream.url("/").toString())
                .build();
            var adapter = RestClientAdapter.create(restClient);
            var factory = HttpServiceProxyFactory
                .builderFor(adapter).build();
            PartnerOrdersHttpApi api =
                factory.createClient(PartnerOrdersHttpApi.class);

            PartnerOrderDto result = api.getOrder(
                "42",
                "Bearer synthetic-test-token",
                "tenant-test",
                List.of("items"));

            assertEquals("ord-42", result.id());
            RecordedRequest sent = upstream.takeRequest(
                2, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("GET", sent.getMethod());
            assertEquals(
                "/v1/orders/42?include=items", sent.getPath());
            assertEquals("application/json",
                sent.getHeader("Accept"));
            assertEquals("Bearer synthetic-test-token",
                sent.getHeader("Authorization"));
            assertEquals("tenant-test",
                sent.getHeader("X-Tenant-ID"));
        } finally {
            upstream.shutdown();
        }
    }
}
```

Đây là HTTP thật qua socket loopback, không gọi partner production. Test dùng `RestClient` thuần để cô lập contract; nếu cần chứng minh **Boot-managed production transport**, inject đúng bean/builder trong `@SpringBootTest`, override base URL bằng dynamic property và giữ proxy/TLS/observability customizers cần kiểm tra.

### 15.5. OpenFeign: integration test qua Spring context

Với Feign, kiểm thử proxy được tạo trong context để xác minh `@EnableFeignClients`, named client configuration, `RequestInterceptor`, `ErrorDecoder` và actual transport cùng hoạt động. Pattern:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;

@SpringBootTest(webEnvironment =
    SpringBootTest.WebEnvironment.NONE)
class PartnerOrdersFeignIntegrationTest {
    static final MockWebServer upstream = new MockWebServer();

    static {
        try {
            upstream.start();
        } catch (IOException error) {
            throw new ExceptionInInitializerError(error);
        }
    }

    @DynamicPropertySource
    static void partnerUrl(DynamicPropertyRegistry registry) {
        registry.add(
            "partners.orders.base-url",
            () -> upstream.url("/").toString());
    }

    @Autowired
    PartnerOrdersFeignApi api;

    @BeforeEach
    void enqueueResponse() {
        upstream.enqueue(new MockResponse()
            .setResponseCode(200)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"ord-42\",\"state\":\"PAID\"}"));
    }

    @Test
    void usesFeignProxyAndItsScopedConfiguration()
            throws Exception {
        PartnerOrderDto result = api.getOrder(
            "42", "Bearer synthetic-test-token",
            "tenant-test",
            java.util.List.of("items"));

        assertEquals("ord-42", result.id());
        var sent = upstream.takeRequest(2, TimeUnit.SECONDS);
        assertNotNull(sent);
        assertEquals("/v1/orders/42?include=items",
            sent.getPath());
        assertEquals("Bearer synthetic-test-token",
            sent.getHeader("Authorization"));
        assertEquals("tenant-test", sent.getHeader("X-Tenant-ID"));
    }

    @AfterAll
    static void stopServer() throws IOException {
        upstream.shutdown();
    }
}
```

Test trên truyền synthetic credentials qua method parameters; nó không cần token provider/interceptor. Nếu kiểm tra `RequestInterceptor` thay thế, tạo một test variant bỏ auth parameters khỏi interface và xác minh interceptor lấy token per request. Application test context vẫn cần enable Feign scanning cho đúng package.

`@DynamicPropertySource` cần URL server trước khi Spring context khởi tạo. Không start server ở `@BeforeEach` rồi mong property đã được đọc sau đó. Nếu context caching dùng URL khác nhau giữa test classes, quản lý context key/lifecycle rõ.

### 15.6. Test status mapping và số attempts

Enqueue 404/429/503 và assert domain exception theo contract; với retry, enqueue 503 rồi 200, gọi logical operation một lần và assert server nhận đúng số requests. Test cả trường hợp retry disabled để chứng minh migration không vô tình thêm attempts. Không chỉ assert domain result cuối cùng.

## 16. Migration theo strangler pattern: thay từng adapter

Không cần chuyển toàn bộ module trong một release. Chọn một partner/client nhỏ, tạo abstraction mới và thay từng consumer qua dependency injection. Client cũ vẫn là fallback trong giai đoạn canary.

### 16.1. Các giai đoạn

```mermaid
flowchart TD
    A["Inventory + contract tests"] --> B["Tạo adapter declarative mới"]
    B --> C["Wire tests + fault tests"]
    C --> D["Canary một consumer/traffic slice"]
    D --> E{"SLO và behavior parity đạt?"}
    E -->|Không| F["Rollback bean/feature flag"]
    F --> B
    E -->|Có| G["Mở rộng consumer/traffic"]
    G --> H["Theo dõi soak + partner errors"]
    H --> I["Gỡ client cũ sau thời gian ổn định"]
```

### 16.2. Giai đoạn 0 — Freeze contract

Trước khi viết interface:

- Lưu golden request/response fixtures đã redact.
- Định nghĩa method, URI, headers, body, status và domain mappings.
- Ghi timeout/retry/pool/proxy/TLS/auth behavior.
- Có test cho các lỗi hiện tại, bao gồm edge cases.
- Ghi metrics baseline và dashboard/alert queries.

Nếu client cũ đang có bug, tách **behavior parity** với **bug fix** thành thay đổi riêng hoặc nêu rõ trong migration ADR. Không âm thầm thay encoding, retry hoặc permission semantics.

### 16.3. Giai đoạn 1 — Tạo adapter mới, không đổi business service

Giữ một port/domain-facing interface:

```java
public interface OrdersPort {
    PartnerOrder getOrder(String id);
    PartnerOrder createOrder(CreateOrderCommand command);
}
```

Hai implementation có thể tồn tại:

```java
@Component("handwrittenOrdersAdapter")
class HandwrittenOrdersAdapter implements OrdersPort { /* old */ }

@Component("declarativeOrdersAdapter")
class DeclarativeOrdersAdapter implements OrdersPort { /* new */ }
```

Code trên là structural sketch; không để cả hai cùng được inject mơ hồ. Chọn bean bằng profile/property/qualifier/feature flag có ownership rõ. Business service phụ thuộc `OrdersPort`, không biết HTTP Interface hay Feign đang dùng.

### 16.4. Giai đoạn 2 — Canary với một nguồn traffic

Chọn consumer, tenant hoặc traffic slice được phép. Không chạy **shadow POST/PUT/DELETE** song song vì có thể tạo side effects hai lần. Với read-only GET, shadow traffic cũng có thể tăng quota/cost và phải được partner/staging cho phép; dữ liệu/token vẫn cần scope đúng.

Theo dõi:

- Success/error outcome và domain payload parity.
- p50/p95/p99 operation latency.
- HTTP attempts per operation/retry amplification.
- Proxy/TLS/connect/read/pool acquisition errors.
- Partner 429/503, rate limit và egress source.
- Metrics/traces continuity và secret redaction.

### 16.5. Giai đoạn 3 — Mở rộng và rollback

Mở rộng từng bước khi SLO đạt và đủ thời gian soak. Giữ rollback path tới client cũ trong release window. Rollback phải không làm mất idempotency keys hoặc thay đổi data consistency. Nếu schema/contract thay đổi đồng thời, cần backward compatibility strategy riêng.

### 16.6. Giai đoạn 4 — Gỡ client cũ

Chỉ xóa code viết tay khi:

- Không còn consumers/beans/configuration sử dụng.
- Không còn retries/interceptors/pool beans chỉ phục vụ client cũ.
- Tests/metrics/alerts đã chuyển và được quan sát.
- Runbook và ownership docs cập nhật.
- Không còn rollback requirement hoặc đã có cách rollback khác.

Không giữ hai client implementations vô thời hạn nếu làm tăng config drift; cũng không xóa quá sớm trước khi canary/soak đủ.

## 17. Di chuyển cấu hình theo transport, không theo annotation

Khi migration, cấu hình nên được nhóm theo **upstream client** và transport cụ thể. Ví dụ properties chung:

```yaml
partners:
  orders:
    base-url: https://api.partner.example
    connect-timeout: 1s
    response-timeout: 3s
    operation-deadline: 4s
    redirects: never
    retry:
      max-attempts: 1
    auth:
      registration-id: partner-orders
```

Đây là cấu trúc cấu hình ứng dụng minh họa; Spring Boot không tự bind tất cả keys này nếu chưa có `@ConfigurationProperties`/configuration tương ứng. Không giả định `response-timeout` và `operation-deadline` là một giá trị; chúng bảo vệ các ranh giới khác nhau.

### 17.1. Một owner cho mỗi setting

| Setting | Owner nên rõ |
| --- | --- |
| Base URL/service name | Environment/config service |
| Proxy route | Network/client transport config |
| Truststore/client cert | Security/SSL bundle config |
| Connect/read/pool timeout | Transport config |
| Operation deadline | Gateway/application layer |
| Auth token acquisition | OAuth2/token provider |
| Retry budget | Một resilience layer |
| Circuit breaker/bulkhead | Application resilience boundary |
| Metrics/tracing | Observation/telemetry configuration |
| Request contract | HTTP Interface/Feign interface |

Đừng copy toàn bộ properties cũ sang `spring.cloud.openfeign.*` hoặc `WebClient` rồi bỏ qua keys không có mapping. Mỗi setting cần biết nó được transport mới đọc hay chưa; nếu không, migration có thể âm thầm dùng default.

### 17.2. OpenFeign properties và bean configuration

Spring Cloud OpenFeign hỗ trợ cấu hình theo client name qua properties, ví dụ connect/read timeout và logger level. Cấu hình có thể đồng thời đến từ `@Configuration` class, properties, `Request.Options` bean hoặc default. Thứ tự precedence có thể thay đổi theo property như `spring.cloud.openfeign.client.default-to-properties`; kiểm tra đúng release train và tránh khai báo cùng một timeout ở nhiều nơi mà không rõ winner.

Không bật `FULL` Feign logging trong production nếu body/headers chứa credentials hoặc PII. Dùng logger level thấp hơn, redaction và sampling có kiểm soát.

### 17.3. HTTP Interface không tự có per-client property namespace

Với HTTP Interface, bạn thường tạo từng `RestClient`/`WebClient` bean, adapter và proxy. Đặt bean names/configuration properties rõ ràng theo partner. Không dùng một `RestClient.Builder` mutable rồi sửa base URL/interceptors liên tục giữa các beans hoặc requests; clone/cấu hình độc lập theo API version và ownership.

### 17.4. Tách config shared và client-specific

Có thể chia sẻ codec/SSL policy/observation convention giữa các clients, nhưng proxy host, token registration, rate limit, pool capacity, error mapping và redirect policy có thể khác theo partner. Tránh một "universal client" chứa nhiều `if (partnerName...)` ở interceptor. Mỗi client config phải dễ audit và có test.

## 18. So sánh cuối: HTTP Interface hay OpenFeign?

| Bối cảnh | Hướng phù hợp để đánh giá trước | Vì sao |
| --- | --- | --- |
| Spring Boot service nhỏ, chỉ cần vài HTTP contracts | HTTP Interface + RestClient | Ít dependency mới, dùng transport Spring hiện có |
| Service reactive end-to-end | HTTP Interface + WebClient | Giữ Mono/Flux và reactive connector |
| Hệ thống đã dùng Spring Cloud OpenFeign rộng rãi | Tiếp tục OpenFeign | Giữ convention, tooling và operational knowledge |
| Cần Spring Cloud LoadBalancer và Feign capabilities | OpenFeign | Tích hợp sẵn khi dependencies/config bật |
| Client cần nhiều transport choices | HTTP Interface | Interface tách transport adapter |
| Không dùng Spring hoặc cần library framework-neutral | Giữ adapter/client library | Tránh coupling không cần thiết |
| Streaming/backpressure rất đặc thù | Thử nghiệm trực tiếp trước | Declarative proxy có thể không biểu đạt đủ lifecycle |
| Cần reactive nhưng đang dùng OpenFeign | Đánh giá HTTP Interface/WebClient riêng | Spring Cloud OpenFeign chủ yếu blocking |

### 18.1. Câu hỏi quyết định

1. Spring Cloud OpenFeign đã là chuẩn vận hành trong service chưa?
2. Có cần reactive end-to-end không?
3. Client cần load balancing/service discovery hay URL tĩnh?
4. Có nhiều partner-specific auth/proxy/TLS policies không?
5. Team có hiểu transport implementation, retry/error semantics và metrics không?
6. Abstraction mới giảm code lặp nhưng có làm giảm khả năng kiểm soát hay không?
7. Có thể test wire contract và fault cases bằng local stub không?

Chọn giải pháp có **ít mô hình vận hành nhất mà vẫn giữ đủ khả năng**. Nếu cả hai đều đáp ứng, ưu tiên công nghệ đã được tổ chức chuẩn hóa, có người vận hành và có observability/support tốt.

## 19. Những lỗi migration thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ thay imperative call bằng interface proxy | Mất timeout/proxy/TLS/retry | Inventory mọi behavior trước |
| Dùng HTTP Interface với Spring Framework 6.0 nhưng copy `RestClientAdapter` | Không compile/API không tồn tại | Kiểm tra version; RestClient adapter từ 6.1 |
| Ghép Spring Cloud OpenFeign với Boot release train không tương thích | Dependency/classpath errors | Dùng compatible BOM |
| Enable Feign scanning quá rộng | Client/config beans ngoài ý muốn | Giới hạn package/client classes |
| Feign config class bị component-scan toàn cục | Partner settings áp dụng mọi Feign clients | Cô lập config package/registration |
| Dùng cả URL tĩnh và service discovery mà không rõ precedence | Route sai hoặc bypass LoadBalancer | Xác định URL vs name behavior |
| Capture token trong singleton field | Token stale/cross-tenant leak | Token provider per request |
| Vừa truyền auth header vừa thêm interceptor | Duplicate/overwritten header | Một owner cho auth |
| Dựa vào ThreadLocal trong async path | Tenant/trace context mất hoặc lẫn | Context propagation được kiểm thử |
| Quên base path `/v1` | 404 hoặc path lặp | Assert RecordedRequest path |
| Không test path/query encoding | ID có slash/plus/unicode bị đổi | Wire contract tests |
| Dùng `@RequestParam` list nhưng partner mong comma-delimited | Query semantics khác | Test repeated vs joined values |
| Quên Content-Type/Accept | 415/406 hoặc body khác | Khai báo consumes/produces/contentType |
| Chỉ test 200 response | Error mapping bị đổi | Test 404/409/429/503/204 |
| OpenFeign `ErrorDecoder` trả exception không retryable nhưng mong retry | Retry không xảy ra | Phân biệt ErrorDecoder và Retryer |
| Không explicit Retryer | Default khác giữa Feign/Spring Cloud | Cấu hình/test rõ |
| Retry ở Feign và Resilience4j cùng lúc | Attempts nhân lên | Một retry owner |
| Retry POST sau timeout không idempotency | Duplicate mutation | Idempotency key/reconciliation |
| Coi `Request.Options` là operation deadline | Tổng thời gian vượt caller budget | Outer deadline xuyên attempts |
| Dùng `responseTimeout` thay connect timeout | Kết nối vẫn có thể treo | Tách connect/pool/read/operation |
| Đổi request factory và mất corporate proxy | 407/connect timeout trong pod | Kiểm tra egress/ProxySelector/connector |
| Đổi transport và mất truststore/mTLS | TLS handshake failure | HTTPS/mTLS integration tests |
| Tắt hostname verification | MITM risk | Giữ TLS verification |
| Không giữ connection pool config | Pool starvation/churn | Đo active/pending/acquire |
| Tạo client mỗi request | Mất connection reuse | Singleton transport theo scope |
| Không đóng response stream | Pool/resource leak | Consume/close/cancel đúng |
| Chỉ test `MockRestServiceServer` rồi gọi là socket test | Không kiểm tra TCP/TLS/proxy | MockWebServer/WireMock local |
| Chỉ unit test interface proxy | Không kiểm tra Spring wiring/Feign scan | Spring context integration test |
| Không test metrics/spans | Alert/dashboard mất dữ liệu | Compare telemetry before/after |
| Shadow mọi POST/PUT trong migration | Side effects hai lần | Shadow chỉ read-only và được phép |
| Gỡ client cũ trước khi canary/soak | Không rollback nhanh | Strangler rollout từng consumer |
| Dùng fallback trả DTO giả | Che outage và sai business result | Fallback explicit, observable, safe |

## 20. Bài tập tình huống có đáp án

**Tình huống 1.** Một service Spring Boot 3.2 đang dùng RestClient và JDK HttpClient. Team muốn khai báo interface nhưng không muốn thêm Spring Cloud. Nên đánh giá gì trước?

**Đáp án:** Spring HTTP Interface với `RestClientAdapter` (Spring Framework 6.1+) là lựa chọn tự nhiên để đánh giá. Giữ đúng request factory/proxy/TLS/timeouts, không thêm OpenFeign nếu không cần hệ sinh thái Spring Cloud.

**Tình huống 2.** Một module dùng Spring Framework 6.0, không có RestClient. Có thể copy ví dụ `RestClientAdapter` không?

**Đáp án:** Không. RestClient được giới thiệu ở Spring Framework 6.1. Với 6.0, đánh giá `WebClientAdapter`/`RestTemplateAdapter` được hỗ trợ trong version đó hoặc nâng Boot/Framework theo compatibility matrix.

**Tình huống 3.** Spring Cloud OpenFeign client được khai báo `name="partner-orders"` và `url` trỏ tới partner. Team nghĩ LoadBalancer sẽ tự chọn instance. Đúng không?

**Đáp án:** Không nhất thiết. URL tĩnh thường gọi trực tiếp endpoint; service-name resolution/load balancing cần không cấu hình URL và có LoadBalancer integration/dependencies phù hợp.

**Tình huống 4.** Một Feign `ErrorDecoder` map 503 thành `PartnerUnavailableException`; team mong Feign tự retry. Có chắc không?

**Đáp án:** Không. Exception trả về phải thuộc diện retryable và Feign `Retryer` phải cho phép. ErrorDecoder và Retryer là hai trách nhiệm riêng; kiểm tra policy và số HTTP attempts thực.

**Tình huống 5.** Spring Cloud OpenFeign đang dùng `Retryer.NEVER_RETRY`, nhưng application service retry hai lần. Có retry không?

**Đáp án:** Có thể có retry ở application layer. `NEVER_RETRY` chỉ tắt Feign layer; phải inventory tất cả layers và đo total attempts.

**Tình huống 6.** HTTP Interface method có `@RequestParam List<String> include`. Partner yêu cầu `include=a,b` nhưng client gửi `include=a&include=b`. Cần sửa đâu?

**Đáp án:** Query serialization/URI builder contract. Viết test wire để so repeated parameters với comma-delimited và cấu hình encoder/parameter representation theo partner contract.

**Tình huống 7.** Client cũ theo redirect, client mới dùng JDK `Redirect.NEVER`, nên nhận 302. Đây có phải bug?

**Đáp án:** Là behavior change cần đánh giá. Xem status đầu/Location, auth scope và origin. Không tự bật redirect nếu có nguy cơ forward token sang origin khác; ghi policy có chủ đích.

**Tình huống 8.** Token được lấy khi tạo bean rồi giữ trong `RequestInterceptor`. Sau một giờ nhận 401. Nguyên nhân?

**Đáp án:** Interceptor có thể đang dùng token cũ. Lấy token per request từ token provider/authorized client manager và test refresh/expiry.

**Tình huống 9.** Sau khi thay RestClient request factory, app nhận PKIX failure trong pod nhưng laptop Postman vẫn 200. Cần kiểm tra gì?

**Đáp án:** Actual truststore/SSLContext, proxy/TLS interception CA, SNI/SAN và egress path của pod. Không tắt TLS verification.

**Tình huống 10.** OpenFeign request timeout 3 giây, nhưng caller vẫn chờ 8 giây vì retry. Giải thích?

**Đáp án:** Timeout 3 giây có thể áp dụng mỗi attempt; retry/backoff/queue cộng dồn. Cần logical operation deadline và remaining budget xuyên attempts.

**Tình huống 11.** HTTP Interface + WebClient trả `Mono<PartnerOrder>`, caller không subscribe nhưng kỳ vọng request đã gửi. Vì sao sai?

**Đáp án:** Reactive publisher thường lazy; request bắt đầu khi subscription. Test bằng StepVerifier hoặc subscriber có bounded timeout.

**Tình huống 12.** Team bật `@FeignClient(configuration=...)` nhưng class config nằm trong component scan và `Request.Options` áp dụng mọi clients. Cách xử lý?

**Đáp án:** Cô lập Feign configuration class khỏi component scan hoặc giới hạn scope theo Spring Cloud OpenFeign conventions; kiểm tra bean context của từng named client.

**Tình huống 13.** Unit test mapper và mock exchange đều pass sau migration; production bị proxy 407. Test nào còn thiếu?

**Đáp án:** Proxy integration test/CONNECT path hoặc staging smoke test trên đúng egress route. Mock exchange không mở socket và không kiểm tra proxy auth.

**Tình huống 14.** Team shadow POST qua client cũ và client mới để so response. Nguy cơ?

**Đáp án:** Side effects có thể được thực thi hai lần. Chỉ shadow read-only operations được phép; với writes cần synthetic sandbox/controlled replay và idempotency design.

**Tình huống 15.** Metrics `http.client.requests` biến mất sau khi đổi transport. Có thể do gì?

**Đáp án:** Boot-managed builder/customizers/ObservationRegistry bị bypass hoặc Feign Micrometer capability chưa được cấu hình. Kiểm tra đúng transport bean và telemetry integration; không chỉ sửa dashboard query.

## 21. Checklist nghiệm thu migration

### Contract HTTP

- [ ] Method, path, base path và query parameters khớp contract cũ.
- [ ] Path/query encoding được kiểm tra với slash, percent, plus, Unicode và repeated values.
- [ ] Accept, Content-Type, charset, request body và response codec khớp.
- [ ] Headers bắt buộc (tenant, correlation, idempotency) được gửi đúng một lần.
- [ ] Authentication token được lấy đúng principal/tenant/audience và refresh đúng thời điểm.
- [ ] Cookie/session behavior và redirect policy được ghi rõ.
- [ ] 200/201/204, 3xx, 400/401/403/404/409/415/429/5xx được map đúng.
- [ ] Domain DTO mapping và validation không bị trộn với transport error handling.

### Version và transport

- [ ] Spring Boot, Spring Framework và Spring Cloud release train tương thích theo BOM.
- [ ] Chọn rõ HTTP Interface adapter hoặc Feign Client implementation.
- [ ] Không có client/configuration scan ngoài scope.
- [ ] Proxy, CONNECT, no-proxy, DNS/egress route được giữ.
- [ ] TLS truststore, hostname verification, SNI, mTLS và ALPN được giữ.
- [ ] Connect/read/pool acquire timeout và logical operation deadline được phân biệt.
- [ ] Connection pool/concurrency/idle eviction/lifecycle được kiểm tra.
- [ ] HTTP/1.1/HTTP/2 negotiated behavior được xác minh nếu liên quan.

### Reliability và resilience

- [ ] Retry có một owner, max attempts rõ, backoff/jitter và remaining deadline.
- [ ] Không retry lỗi TLS/auth/validation hoặc local rejection như transient remote errors.
- [ ] POST mutation có idempotency key ổn định/reconciliation nếu cần retry.
- [ ] Redirect không forward credentials cross-origin.
- [ ] Circuit breaker, bulkhead, rate limiter và fallback semantics được kiểm tra.
- [ ] Fallback không trả dữ liệu giả làm caller tưởng thành công.
- [ ] Cancellation/stream body cleanup và connection release được xác minh.

### Observability và tests

- [ ] Logical operation metrics và HTTP attempt metrics vẫn có.
- [ ] Retry amplification, pool pending, timeout/error categories được quan sát.
- [ ] Trace context/correlation propagation không mất hoặc lẫn tenant.
- [ ] Secret headers, cookies, signed URLs và PII được redact.
- [ ] Có wire-contract tests cho cả HTTP Interface/Feign proxy.
- [ ] Có local socket tests; TLS/proxy fault tests nếu production cần.
- [ ] Có Spring context integration test lấy đúng production bean/config.
- [ ] Có provider/contract/sandbox tests phù hợp.
- [ ] Tests assert request count, headers, URI, status và domain result.
- [ ] CI không gọi partner production bằng credentials thật.

### Rollout

- [ ] Có baseline và dashboard/alert trước migration.
- [ ] Chuyển một partner/client nhỏ trước.
- [ ] Canary có feature flag/bean selection và rollback path.
- [ ] Không shadow write operations gây side effects kép.
- [ ] Theo dõi đủ soak window và error budget trước mở rộng.
- [ ] Gỡ client cũ chỉ sau khi không còn consumers/configs và rollback requirement đã xử lý.
- [ ] Runbook, owner và dependency/version documentation cập nhật.

## 22. Quy trình thực hành từ đầu đến cuối

Một migration an toàn có thể được thực hiện theo thứ tự:

1. **Chọn một client nhỏ:** ít endpoints, contract ổn định, có owner và sandbox/local fixtures.
2. **Đọc behavior hiện tại:** tìm đúng HTTP client bean, transport, proxy/TLS, auth, retries, pool, timeout, metrics.
3. **Viết contract tests:** method/path/query/header/body/status/error mapping bằng synthetic fixtures.
4. **Chọn abstraction:** HTTP Interface nếu muốn Spring Framework-level contract và tự chọn adapter; OpenFeign nếu cần Spring Cloud/Feign conventions.
5. **Tạo adapter mới:** giữ domain-facing port để business service không phụ thuộc công nghệ.
6. **Port config:** giữ transport, proxy, TLS, auth, pool, deadline, retry owner và observation.
7. **Chạy wire/fault tests:** local HTTP, HTTPS, proxy, redirects, timeout, retries, body replay.
8. **So sánh telemetry:** operation latency/outcome, attempts, pool pending, TLS/proxy errors và traces.
9. **Canary và rollback:** chỉ mở traffic khi behavior parity/SLO đạt; shadow writes chỉ khi có thiết kế idempotent/sandbox được phê duyệt.
10. **Gỡ legacy code:** xóa client cũ, interceptor, properties và dependencies không còn dùng sau soak.

### 22.1. Tiêu chí hoàn thành

Migration không hoàn tất chỉ vì proxy interface compile và trả DTO trong happy path. Nó hoàn tất khi:

- Wire contract đã được kiểm tra.
- Security/auth boundaries không đổi ngoài chủ đích.
- Timeout/retry/deadline và resource lifecycle có semantics rõ.
- Proxy/TLS/pool/observability đã được kiểm chứng trên transport mới.
- Error mapping và domain behavior tương đương.
- Canary/soak đạt SLO và có rollback đã được chứng minh.
- Client cũ được gỡ có kiểm soát, không để lại config drift.

**Ghi nhớ:** HTTP Interface và OpenFeign giúp mô tả HTTP contract bằng interface, nhưng **không tự thay thế transport policy**. HTTP Interface cho phép chọn RestClient/WebClient/RestTemplate adapter; OpenFeign mang theo Spring Cloud/Feign configuration và conventions. Migration phải bảo toàn URI/header/body, auth, status mapping, proxy/TLS, pool, timeout, retry, circuit breaker và observability. Chọn một retry owner, một auth owner và một nơi quản lý deadline; kiểm chứng wire request bằng local server, fault behavior bằng test có kiểm soát và rollout theo từng adapter với canary/rollback. Khi các behavior này đã được xác nhận, declarative client mới thật sự thay thế được client viết tay.

