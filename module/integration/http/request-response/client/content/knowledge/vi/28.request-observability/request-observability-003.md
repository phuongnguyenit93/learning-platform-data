# Micrometer Observation và client builder được Spring Boot cấu hình

Ứng dụng tích hợp gọi `GET https://orders.partner.example/v1/orders/42`. Khi phía đối tác trả `503`, request timeout hoặc tăng độ trễ, đội vận hành cần trả lời: lỗi xảy ra tại HTTP client hay trong adapter, bao nhiêu requests đã thất bại, p95 latency tăng từ khi nào, request thuộc trace nào và downstream nào đang bị ảnh hưởng? Một `System.out.println` hoặc stopwatch tự viết không thể trả lời tất cả mà vẫn giữ được context nhất quán.

**Micrometer Observation** cung cấp một vòng đời quan sát có ngữ cảnh: bắt đầu, ghi key-values, ghi lỗi và kết thúc. Các `ObservationHandler` có thể chuyển lifecycle này thành **metrics** (Micrometer MeterRegistry) và **tracing spans** (Micrometer Tracing), tùy dependencies/cấu hình. Với Spring Boot, cách thông dụng để nhận instrumentation HTTP client đồng nhất là **inject builder do Boot auto-configure**, thay vì tùy tiện gọi builder tĩnh hoặc tự tạo transport mà quên `ObservationRegistry`.

Bài thuộc chương **Quan sát lời gọi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module là thiết kế HTTP client tin cậy: URI, header, method, response, authentication, timeout, retry, connection management, xử lý lỗi, quan sát và kiểm thử bất thường mạng. Nội dung tập trung Spring Boot 3.x, Spring Framework 6.x, Micrometer Observation, `RestClient`, `WebClient`, `RestTemplate`, cùng những khác biệt với JDK `HttpClient`; nơi API phụ thuộc phiên bản sẽ nói rõ. Yêu cầu không có `SPECIAL_NOTE` bổ sung.

## 1. Bài toán: một outbound request được quan sát ở tầng nào?

Hình dung service `order-api` thực hiện logic:

```text
incoming HTTP request
    -> authentication / authorization
    -> OrderService.getOrder(42)
        -> PartnerOrdersGateway
            -> RestClient / WebClient
                -> request factory / connector
                    -> TCP + TLS + HTTP
                        -> orders.partner.example
```

Có ít nhất ba loại quan sát độc lập:

1. **Inbound server observation:** server nhận request `GET /orders/42` từ caller; đo tổng thời gian xử lý inbound.
2. **Outbound client observation:** client gửi `GET /v1/orders/{id}` tới partner; đo HTTP client exchange và ghi status/error.
3. **Business/adapter observation:** logic gọi partner, giải mã response, retry, fallback, ghép nhiều calls hoặc áp domain rules; thời lượng có thể lớn hơn một outbound attempt.

Nếu một logical operation retry ba lần, có thể có **ba outbound HTTP observations** nhưng chỉ **một operation-level observation**. Không trộn hai loại này; nếu có instrumentation ở cả hai tầng, dùng tên observation rõ ràng để tránh đếm trùng.

### 1.1. Quan sát khác với ghi log

| Thành phần | Cung cấp | Không tự giải quyết |
| --- | --- | --- |
| `ObservationRegistry` | Điều phối context và handlers | Không tự bảo đảm xuất metrics/traces khi thiếu handler/exporter |
| `MeterRegistry` | Counters/timers/gauges/histograms | Không cung cấp distributed trace chỉ nhờ có metrics |
| Micrometer Tracing | Span/trace ID, propagation, sampling | Không bảo đảm exporter/back-end hoạt động nếu chưa cấu hình |
| Application logs | Nội dung sự kiện được ghi có kiểm soát | Không tự động correlate nếu thiếu trace/span context |
| HTTP wire logs | Dữ liệu HTTP mức thấp | Dễ lộ token/body; không thay thế metrics/tracing |

**Một observation không đồng nghĩa một span chắc chắn được xuất đi.** Handler, tracer bridge, sampling, exporter, network và backend đều ảnh hưởng dữ liệu cuối cùng xuất hiện.

### 1.2. Luồng Observation → Metrics/Tracing

```mermaid
flowchart LR
    A["Boot-configured RestClient.Builder<br/>hoặc WebClient.Builder"] --> B["HTTP client instrumentation"]
    B --> C["ObservationRegistry"]
    C --> D["Meter ObservationHandler"]
    C --> E["Tracing ObservationHandler"]
    D --> F["MeterRegistry<br/>Prometheus / OTLP / backend"]
    E --> G["Tracer bridge<br/>OpenTelemetry hoặc Brave"]
    G --> H["Trace exporter<br/>collector / backend"]
    B --> I["RequestFactory / Connector"]
    I --> J["Remote service"]
```

Sơ đồ là mô hình khái niệm, không khẳng định hai handler luôn được cài trong mọi ứng dụng. Không có tracing bridge/exporter thì có thể có HTTP metrics nhưng không có distributed traces; không có meter handler hoặc meter registry hữu hiệu thì cũng không có số đo được xuất.

## 2. Vòng đời một Micrometer Observation

Một observation thường đi qua các trạng thái:

```text
start
  -> add low-cardinality / high-cardinality key-values
  -> open scope (nếu cần current observation)
  -> execute operation
  -> record error (nếu có exception)
  -> close scope
  -> stop
```

`ObservationRegistry` chuyển các sự kiện này tới handler đã đăng ký. Đối với HTTP client, Spring Framework instrumentation chịu trách nhiệm tạo và kết thúc observation tương ứng với HTTP exchange.

### 2.1. Low-cardinality và high-cardinality khác nhau ra sao?

| Loại key-value | Ví dụ phù hợp | Nơi sử dụng |
| --- | --- | --- |
| Low cardinality | `method=GET`, `status=200`, `uri=/v1/orders/{id}`, `partner=orders` | Metrics tags, có thể được dùng trong tracing |
| High cardinality | `order.id=42`, request ID có giới hạn hiển thị và đã xét privacy | Thường chỉ nên gắn vào tracing khi thực sự cần |
| Cấm đưa vào telemetry | Raw `Authorization`, `Cookie`, API key, query chứa signed URL, PII, raw payload | Không dùng làm metrics tags hoặc span attributes/logs |

Metrics backends tạo time series cho tổ hợp label values. Nếu gắn ID đơn hàng hoặc full URL vào low-cardinality tag, số time series có thể tăng theo mỗi request, làm tăng chi phí và gây mất dữ liệu. **Route template thay vì path thực** là mặc định an toàn.

### 2.2. Tên observation không phải tên dashboard cố định

Với Spring HTTP client instrumentation, tên observation mặc định thường là `http.client.requests`, và meter timer được phát sinh từ observation đó nếu có meter handler. Tùy Boot, Framework, Micrometer và exporter, tên hiển thị có thể được chuẩn hóa hoặc đổi đơn vị, ví dụ Prometheus thường hiển thị họ `http_client_requests_seconds_*`. Luôn xác minh tên đã được exporter phát thực tế trước khi viết alert cố định.

Một HTTP observation có thể có low-cardinality tags như method, URI template, client name/host, status, outcome và error. **Không assume mọi tag luôn có mặt và giống nhau ở mọi version/transport**; status có thể không xác định khi chưa có HTTP response.

## 3. Spring Boot-managed client builder làm gì?

Spring Boot cung cấp các builder beans và customizers để thống nhất cấu hình HTTP client. Khi ứng dụng dùng builder được inject từ Spring context, Boot có cơ hội áp dụng các cấu hình quan sát và các thiết lập của hệ sinh thái phù hợp:

- Gắn `ObservationRegistry` và các convention cần thiết cho supported HTTP clients.
- Áp dụng các `RestClientCustomizer`, `WebClientCustomizer` hoặc `RestTemplateCustomizer` có trong context.
- Phối hợp cấu hình message converters/codecs, SSL bundles, HTTP transport/request factory theo Boot version và customizers.
- Giúp client dùng chung các quy tắc tracing/metrics được Boot quản lý.

Không có nghĩa **mọi builder bean đều tự động instrumented** trong mọi phiên bản hoặc mọi cách khởi tạo. Điều quyết định là **instance thực tế được sử dụng** có nhận `ObservationRegistry` và instrumentation không.

### 3.1. Đường tạo client: cách ưu tiên và cách dễ bỏ sót

| Cách khởi tạo | Mức độ nhận Boot config | Rủi ro |
| --- | --- | --- |
| Inject `RestClient.Builder`, gọi `build()` | Cách ưu tiên cho Spring Boot có hỗ trợ RestClient auto-config | Vẫn cần dependencies/registry/handlers |
| Inject `WebClient.Builder`, gọi `build()` | Cách ưu tiên cho reactive client trong Boot | Connector hoặc filters tự thay có thể làm khác behavior |
| Inject `RestTemplateBuilder`, gọi `build()` | Cách ưu tiên cho RestTemplate legacy | Dùng `new RestTemplate()` bên ngoài không nhận customizers |
| `RestClient.create()` | Bỏ qua các customizers từ Boot-managed builder | Có thể thiếu observation, timeout, interceptor, SSL config |
| `RestClient.builder()` trực tiếp | Builder tĩnh thuần Framework | Không tự có Boot-managed observation registry |
| `WebClient.create()` / `WebClient.builder()` trực tiếp | Builder thuần Framework | Không tự nhận Boot customizers |
| `new RestTemplate()` | Tự tạo instance | Không tự nhận Boot instrumentation/customizers |
| `HttpClient.newHttpClient()` của JDK | JDK transport không phải Spring builder | Không tự động có Micrometer HTTP client observations |

Đây là so sánh về **khả năng tự nhận Boot configuration**, không phải kết luận rằng các cách bên phải không thể instrument: chúng có thể được cấu hình thủ công bằng registry/convention và custom instrumentation thích hợp.

### 3.2. Phạm vi phiên bản

| Thành phần | Phạm vi bài học |
| --- | --- |
| Spring Boot 3.x | Dựa trên Micrometer Observation; kiểm tra version cụ thể trong dự án |
| Spring Framework 6.x | `WebClient`, `RestTemplate`, HTTP observation APIs |
| Spring Framework 6.1+ / Boot 3.2+ | `RestClient` và Boot auto-configured RestClient builder |
| Reactor Netty | Một transport phổ biến của WebClient, có metrics riêng nếu cấu hình |
| Spring Boot 4.x | Package names/auto-config details có thể đổi; không copy cấu hình Boot 3 một cách máy móc |

Khi dùng Spring Boot BOM/dependency management, tránh khóa lẻ versions Micrometer/Tracing/Framework không tương thích. Phần code dưới đây minh họa hệ Boot 3.2+; nơi có khác biệt version, hãy kiểm tra API thực tế trong dự án trước khi áp dụng.

## 4. Dependencies và cấu hình quan sát tối thiểu

Với Spring Boot 3.x, thường thêm starter HTTP tương ứng, Actuator và metrics registry/exporter tùy mục tiêu.

### 4.1. Maven: RestClient hoặc RestTemplate blocking

```xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
    <scope>runtime</scope>
  </dependency>
</dependencies>
```

Với reactive `WebClient`, sử dụng `spring-boot-starter-webflux` tương ứng. Nếu app dùng cả blocking và reactive stack, chọn đúng threading model tại nơi gọi, không thêm `.block()` trong Reactor event-loop chỉ để thống nhất ví dụ.

### 4.2. Nếu cần distributed tracing

```xml
<dependencies>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
```

Đây là một lựa chọn **Micrometer Tracing + OpenTelemetry** theo hệ Boot 3.x. Có thể dùng tracing bridge khác hoặc exporter khác theo chuẩn của tổ chức; không cài chồng nhiều tracer/exporter/agent mà không xét double instrumentation. Có Actuator không có nghĩa tracing backend sẽ tự nhận dữ liệu: phải thiết lập sampling, endpoint exporter và kiểm tra kết nối.

### 4.3. application.yml minh họa

```yaml
partners:
  orders:
    base-url: https://orders.partner.example

management:
  tracing:
    sampling:
      probability: 0.1
  endpoints:
    web:
      exposure:
        include: health, info, prometheus
```

`management.tracing.sampling.probability` là xác suất sampling ví dụ (10%); trong test tích hợp có thể tăng lên 1.0 để dễ kiểm chứng nếu phù hợp môi trường. Đừng xuất `/actuator/prometheus` ra Internet không xác thực; chỉ cho collector/scraper được phép truy cập.

Các property cho trace exporter/OTLP khác nhau theo Boot version và backend. Không suy luận rằng ví dụ trên tự cấu hình được endpoint ngoài cluster. Kiểm tra log exporter, sampling và trace tại hệ thống quan sát thực.

## 5. RestClient: dùng RestClient.Builder do Boot inject

### 5.1. Bean theo partner, base URL và URI template

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
class OrdersRestClientConfiguration {

    @Bean("ordersRestClient")
    RestClient ordersRestClient(
            RestClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder
            .baseUrl(baseUrl)
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

Đây là builder **do Spring Boot inject**. Không cần tự tạo `ObservationRegistry` trong bean này khi Boot instrumentation đã được cấu hình đúng. Với nhiều partner clients, tạo bean riêng và cấu hình rõ base URL, auth context, timeout và SSL. Nếu một builder instance được tái sử dụng để dựng nhiều clients, dùng `builder.clone()` (khi API hỗ trợ) hoặc lấy builder độc lập để tránh state partner A chảy sang partner B.

Không gắn `Authorization` mặc định dùng chung cho mọi user/tenant. Nếu token phụ thuộc caller, cấp theo request sau khi xác minh URI/credential scope; không log secret bằng interceptors.

### 5.2. Service nhận client đã cấu hình

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrdersGateway {
    private final RestClient client;

    public OrdersGateway(
            @Qualifier("ordersRestClient") RestClient client) {
        this.client = client;
    }

    public String fetchOrder(String id) {
        return client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .body(String.class);
    }
}
```

**Điểm quan trọng:** `.uri("/v1/orders/{id}", id)` giữ được **URI template** để instrumentation có cơ hội sử dụng route pattern `/v1/orders/{id}` làm low-cardinality tag, thay vì full ID `/v1/orders/42`. Convention thực tế phụ thuộc Spring version và cách xây URI; nếu tag `uri` biến thành path thực, phải sửa cách tạo request hoặc convention, không chỉ “giảm sampling”.

### 5.3. Bẫy builder trực tiếp

```java
// Có thể bỏ qua Boot customizers và ObservationRegistry:
RestClient unconfigured = RestClient.create(
    "https://orders.partner.example");

// Khuyến nghị trong Spring Boot:
@Bean
RestClient configured(RestClient.Builder bootBuilder) {
    return bootBuilder
        .baseUrl("https://orders.partner.example")
        .build();
}
```

Việc gọi `RestClient.create()` không sai cho mọi use case, nhưng không nên nghĩ nó tự nhận toàn bộ Boot-managed observability, timeout, SSL bundle và customizers. Nếu thực sự phải dựng builder thủ công, phải apply `ObservationRegistry` và các thiết lập tương ứng một cách tường minh.

## 6. WebClient: Observation trong reactive pipeline

### 6.1. Bean WebClient với Boot-managed builder

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
class OrdersWebClientConfiguration {

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder.baseUrl(baseUrl).build();
    }
}
```

Trong Boot 3.x, `WebClient.Builder` do Boot cung cấp thường được tạo theo prototype semantics để các injection points không vô tình chia sẻ mutable state builder; tuy nhiên hãy kiểm tra behavior thực của version đang chạy nếu tự định nghĩa bean builder. `WebClient` sau `build()` có thể được dùng lại an toàn cho nhiều calls theo mô hình immutable client, còn headers/URI/body được cấu hình trên từng request.

### 6.2. Trả về Mono và giữ trace context

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
public class ReactiveOrdersGateway {
    private final WebClient client;

    public ReactiveOrdersGateway(
            @Qualifier("ordersWebClient") WebClient client) {
        this.client = client;
    }

    public Mono<String> fetchOrder(String id) {
        return client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .bodyToMono(String.class);
    }
}
```

`Mono` mô tả một request có thể chạy khi subscriber đăng ký, không đồng nghĩa I/O đã xảy ra khi `fetchOrder()` vừa trả về. Instrumentation/observation phải được đánh giá trên đường subscribe/terminate thực tế. Nếu gọi `subscribe()` thủ công rồi bỏ publisher, cancel hoặc chạy ngoài Reactor context, trace propagation có thể khác mong đợi.

**Không block event loop.** Khi ứng dụng reactive cần gọi WebClient, trả `Mono`/`Flux` lên trên để compose; chỉ `block()` ở một biên blocking đã được thiết kế có chủ đích.

### 6.3. Không mất Boot config khi custom connector

Nếu thay connector:

```java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create()
    .responseTimeout(java.time.Duration.ofSeconds(5));

WebClient custom = bootBuilder
    .clientConnector(new ReactorClientHttpConnector(netty))
    .baseUrl("https://orders.partner.example")
    .build();
```

Ví dụ chỉ thay network connector trên **builder do Boot inject**, nên các customizers đã áp vào builder vẫn có cơ hội giữ nguyên. Tuy nhiên thay connector có thể làm thay đổi proxy, TLS, pool, wire metrics và tracing behavior ở tầng Netty; kiểm tra thực tế. Đừng tạo `WebClient.builder()` mới bên trong bean rồi tự nghĩ nó đã kế thừa Boot configuration.

## 7. RestTemplate: ứng dụng legacy vẫn có thể dùng Observation

`RestTemplate` là blocking HTTP client phổ biến trong hệ Spring cũ. Với Spring Boot 3.x, nên inject `RestTemplateBuilder` thay vì tạo `new RestTemplate()` để nhận customizers/observation configuration.

```java
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
class OrdersLegacyClientConfig {

    @Bean("ordersRestTemplate")
    RestTemplate ordersRestTemplate(
            RestTemplateBuilder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder
            .rootUri(baseUrl)
            .build();
    }
}
```

Callsite:

```java
String body = ordersRestTemplate.getForObject(
    "/v1/orders/{id}", String.class, orderId);
```

`rootUri` là tiện ích cho relative calls của `RestTemplateBuilder`; nếu đưa một URL tuyệt đối vào call, nó có thể không còn đi theo root URI như dự kiến. Luôn áp origin allowlist và credential scope, nhất là khi cùng RestTemplate được dùng cho nhiều upstream. Với Spring Framework 6, `RestTemplate` có thể được cấu hình `ObservationRegistry` ở tầng Framework; nhưng cách ưu tiên trong Boot là thông qua builder đã cấu hình.

### 7.1. So sánh các client ở phạm vi observation

| Client | Synchronous/reactive | Điểm cấu hình | Khi observation bắt đầu/kết thúc |
| --- | --- | --- | --- |
| `RestClient` | Blocking | Boot-managed `RestClient.Builder` | Theo HTTP exchange của Framework instrumentation |
| `RestTemplate` | Blocking | Boot-managed `RestTemplateBuilder` | Theo HTTP exchange của Framework instrumentation |
| `WebClient` | Reactive | Boot-managed `WebClient.Builder` | Theo subscription/client exchange lifecycle |
| JDK `HttpClient` | Blocking/async | JDK builder không phải Spring Boot builder | Không tự tạo Spring HTTP client observation |
| OkHttp/Apache HC5 trực tiếp | Tùy API | Own builder/interceptor/handler | Chỉ có nếu tích hợp instrumentation phù hợp |

**Điểm học:** metrics/tracing thuộc **instrumented API/transport thực tế**, không chỉ thuộc tên library trong dependency tree. Một app có thể dùng `RestClient` cho 80% requests và một SDK JDK `HttpClient` cho 20%; dashboard Spring client metrics có thể thiếu 20% nếu SDK không được instrument.

## 8. Manual ObservationRegistry: biết cách cấu hình khi không dùng Boot builder

Nếu có lý do phải tạo client từ Framework APIs, có thể đăng ký `ObservationRegistry` rõ ràng:

```java
import io.micrometer.observation.ObservationRegistry;
import org.springframework.web.client.RestClient;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.client.RestTemplate;

RestClient manualBlocking(
        ObservationRegistry registry, String baseUrl) {
    return RestClient.builder()
        .observationRegistry(registry)
        .baseUrl(baseUrl)
        .build();
}

WebClient manualReactive(
        ObservationRegistry registry, String baseUrl) {
    return WebClient.builder()
        .observationRegistry(registry)
        .baseUrl(baseUrl)
        .build();
}

RestTemplate manualLegacy(ObservationRegistry registry) {
    RestTemplate template = new RestTemplate();
    template.setObservationRegistry(registry);
    return template;
}
```

Đây là **manual registry wiring**, không tương đương hoàn toàn với Boot-managed builders: request factory, codecs, SSL/trust, proxy, timeout, custom conventions, tracing integration và customizers khác có thể chưa được áp dụng. Đừng nhầm `ObservationRegistry.create()` trong một service bean với registry được Boot cấp cho toàn ứng dụng; nếu tạo một registry mới không có handlers, request có thể được đánh dấu observation ở code nhưng không sinh timer/span mong đợi.

### 8.1. Vì sao không nên tự khai báo builder bean tùy tiện?

```java
// Phản mẫu nếu đội ngũ tưởng bean này tự nhận Boot customization:
@Bean
RestClient.Builder rawBuilder() {
    return RestClient.builder();
}
```

Một bean tự định nghĩa có thể khiến auto-configuration back off hoặc tạo builder khác với builder đã được Boot cấu hình. Cần xác minh hành vi của version cụ thể. Nếu phải custom toàn bộ builder, dùng cơ chế Boot-supported customizer hoặc builder configurer tương ứng của phiên bản, rồi test observability thực tế.

### 8.2. Customizer đúng tầng thay vì thay builder

Ví dụ Spring Boot 3.2+:

```java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.util.concurrent.atomic.AtomicLong;

@Configuration(proxyBeanMethods = false)
class ClientCustomization {
    @Bean
    RestClientCustomizer partnerUserAgentCustomizer() {
        return builder -> builder
            .defaultHeader("User-Agent", "integration-client/1");
    }
}
```

Customizer được Boot áp dụng cho RestClient builders do Boot quản lý. Không thêm interceptor để tự tạo HTTP timing song song nếu Boot đã instrumented; đó là nguồn đo trùng. Đối với tracing auth headers, không thêm filter log toàn bộ request headers; hãy dùng redaction/allowlist.

## 9. URI template và cardinality: yếu tố sống còn của HTTP metrics

Giả sử service gọi:

```java
// Nên: giữ template:
client.get().uri("/v1/orders/{id}", orderId).retrieve()
    .body(String.class);

// Rủi ro về cardinality và route tracking:
client.get().uri("/v1/orders/" + orderId).retrieve()
    .body(String.class);
```

Trong trường hợp đầu, Framework có cơ hội ghi route template; trong trường hợp thứ hai nó có thể chỉ thấy URI đã expand và không biết placeholder. Tùy observation convention/transport, `uri` có thể là `UNKNOWN` hoặc path thực. Không khẳng định concatenation chắc chắn tạo tag ID; **đo thực tế** rồi sửa tại URI builder/convention.

### 9.1. Ví dụ low-cardinality tag chuẩn hóa

| Tag name minh họa | Giá trị nên dùng | Không nên dùng |
| --- | --- | --- |
| `method` | `GET`, `POST`, `PUT`, `DELETE` | Body/ID hoặc arbitrary custom method |
| `uri` | `/v1/orders/{id}` | `/v1/orders/836421` |
| `status` | `200`, `404`, `503` hoặc category cố định | Entire error message |
| `outcome` | `SUCCESS`, `CLIENT_ERROR`, `SERVER_ERROR`, `UNKNOWN` | JSON body |
| `client.name` / `partner` | Tên partner đã đăng ký, ví dụ `orders` | Hostname do user nhập, arbitrary URLs |
| `error` | Error class/category hữu hạn | Exception message chứa URI/token |
| `retry.attempt` | Số nhỏ có bound, chỉ khi cần trong tracing | High-cardinality ID theo attempt |

Tag names ở bảng mang tính **minh họa**; một số là conventions của Spring HTTP client, một số do app định nghĩa. Không giả định `retry.attempt` là tag có sẵn trên metrics. Tên partner ổn định thường hữu ích hơn tag theo host động.

### 9.2. Công thức cardinality

Nếu một meter có:

- 5 methods,
- 30 URI templates,
- 8 status buckets/codes,
- 12 partners,

thì số tổ hợp tối đa về mặt mô hình có thể là:

\[
5\times 30\times 8\times 12 = 14\,400
\]

Nếu thêm `user.id` với 100.000 users, số series lý thuyết có thể tăng thành `1.440.000.000` — không nhất thiết mọi tổ hợp thực sự xuất hiện, nhưng đủ cho thấy **một tag không bounded có thể phá metrics backend**. Đặc biệt thận trọng với `Host` do user truyền và full path/query.

### 9.3. Nếu URI template không sẵn có

Có thể:

1. Dùng URI template APIs thay vì nối chuỗi.
2. Giữ metadata route template tại adapter, nhưng không tự tin gắn tag từ raw path.
3. Tùy chỉnh `ClientRequestObservationConvention` theo API của Framework version được sử dụng để map route theo allowlist.
4. Dùng một alias hữu hạn như `uri=unknown` hoặc `uri=partner-orders` nếu không nhận diện được route.

Không map bằng regex phức tạp chứa dữ liệu nhạy cảm rồi coi đó là cơ chế phân quyền; convention chỉ xử lý telemetry và không thay URL validation.

## 10. HTTP response, exception và lỗi nghiệp vụ

Một HTTP client exchange có thể kết thúc bằng:

| Tình huống | HTTP status? | HTTP client observation có thể thấy gì? | Adapter nên bổ sung |
| --- | --- | --- | --- |
| `200`, body hợp lệ | Có | Method, route, status, duration | Domain result nếu cần |
| `404` | Có | 404, outcome/client error | Mapped business not-found |
| `429` + `Retry-After` | Có | 429, duration | Retry budget, rate-limit events |
| `500/503` | Có | Status, server error category | Retry decision, circuit breaker |
| DNS failure | Không | Exception, thường không có HTTP status thật | Stage `dns/connect` nếu đo được |
| TCP connect timeout/refused | Không | Transport exception, unknown status | Network failure reason |
| TLS handshake/certificate failure | Không | Exception, không có HTTP status origin | TLS configuration/peer category |
| Read timeout/reset | Có thể chưa có status hoặc đã có headers | Error + duration theo lifecycle | Outcome uncertain, replay safety |
| JSON deserialization failure sau body | HTTP status có thể là 200 | Tùy điểm hoàn tất observation, không chắc phản ánh deserialize error | Domain decode observation |
| Caller cancel trong reactive chain | Có thể không | Cancellation, lifecycle phụ thuộc Framework version | Cancellation counter và caller budget |

**Không có response ≠ HTTP 500.** Khi DNS/connect/TLS thất bại, đừng tự gán `status=500` như server đã trả response; dùng category network/unknown status phù hợp convention. Nếu một framework phát giá trị như `IO_ERROR`, `UNKNOWN` hay `CLIENT_ERROR`, dashboard phải dựa trên labels thực của version đang triển khai.

### 10.1. HTTP status và exception không hoàn toàn giống nhau

Với `RestClient.retrieve()`, HTTP `4xx`/`5xx` thường được ánh xạ thành response exceptions theo default status handling, nhưng HTTP response đã tới client. Việc một status được tính vào `error` tag hay chỉ ảnh hưởng `status/outcome` tùy instrumentation và call path. Cũng có thể custom `onStatus` map response thành exception nghiệp vụ khác.

Không dựa vào một label `error` duy nhất để đếm tỷ lệ HTTP 5xx. Dashboard nên tách:

- HTTP status-based error rate.
- Transport exception rate.
- Application decode/domain error rate.
- Retry/fallback outcomes.

### 10.2. Time measurement có giới hạn

`http.client.requests` timer đo vòng đời theo instrumentation của client. Nó không mặc định phân rã:

- DNS lookup.
- Pool acquisition/wait.
- TCP connect.
- TLS handshake.
- Time to first byte.
- Đọc toàn bộ streaming body.

Một số transport/Framework có events/metrics bổ sung cho các pha này. Đặc biệt khi sử dụng streaming `Flux` hoặc response body được tiêu thụ sau, thời điểm HTTP observation dừng có thể khác `time to fully consume body`. Hãy xác minh lifecycle trong phiên bản thực và tạo operation-level observation nếu cần đo end-to-end.

## 11. Retry, fallback và trace: một operation không phải một attempt

Ví dụ `GET /orders/{id}` gặp `503` rồi retry thành công:

```mermaid
sequenceDiagram
    participant S as OrderService
    participant A as Adapter + retry policy
    participant P as Partner HTTP
    S->>A: getOrder(42)
    Note over S,A: logical operation observation
    A->>P: GET /v1/orders/42 attempt 1
    P-->>A: 503 Service Unavailable
    Note over A: backoff + retry budget
    A->>P: GET /v1/orders/42 attempt 2
    P-->>A: 200 OK
    A-->>S: OrderDto
    Note over S,A: operation success, 2 HTTP attempts
```

Nếu HTTP client được instrument, thường có **hai outbound exchanges**; business operation có thể thành công dù attempt đầu tiên là server error. Nếu chỉ đo operation success, dashboard có thể bỏ sót 503 và retry amplification. Nếu chỉ đếm HTTP 503, dashboard có thể đánh giá business availability thấp hơn thực tế. Cần cả hai:

| Signal | Ý nghĩa |
| --- | --- |
| `http.client.requests` | Số/timing/status mỗi HTTP attempt qua client |
| `partner.operation.duration` | Tổng thời gian logic gồm backoff/retry/decode |
| `partner.retry.total` | Số retry attempts theo partner/reason |
| `partner.operation.outcome` | Success/fail/cancel sau toàn bộ retries |
| `partner.circuit.state` | Trạng thái circuit breaker nếu dùng |

Các tên `partner.*` là **custom metrics đề xuất**, không mặc định từ Boot. Không đếm trùng một HTTP exchange nếu retry nằm cả ở Feign, HTTP transport, Spring Retry và Resilience4j. Xác định đúng tầng thực thi retry và xem attempt nào tạo HTTP request thật.

### 11.1. Retry và idempotency liên quan quan sát

POST thanh toán timeout có thể đã được upstream commit. Tracing có thể cho thấy timeout/cancel nhưng không chứng minh operation bị rollback. Không retry POST chỉ vì metric `timeout` tăng; cần idempotency key ổn định, replayable body, business reconciliation và total deadline.

### 11.2. Tách timeout của logical operation và HTTP attempt

Nếu operation budget 2 giây nhưng mỗi HTTP attempt timeout 5 giây, retry có thể vượt budget. Nên quan sát:

- `operation.deadline_exceeded`.
- `attempt.timeout`.
- `retry.backoff.duration`.
- `cancel.reason`.

Không dùng trace ID làm low-cardinality metric label; trace ID phục vụ correlation trong tracing/logs, không phải chiều của timer.

## 12. Distributed tracing và propagation qua HTTP client

Một inbound request có thể tạo trace:

```text
Trace X
  Span A: SERVER GET /orders/{id}
    Span B: CLIENT GET orders.partner.example/v1/orders/{id}
      Span C: remote server (nếu phía partner propagate và instrument)
```

Trong hệ có Micrometer Tracing + bridge phù hợp, client instrumentation có thể inject context propagation headers như `traceparent` và `tracestate` (W3C Trace Context) vào outbound request; cấu hình có thể chọn format propagation khác tùy tracer/Boot version. Phía partner chỉ nối được span vào cùng trace nếu họ chấp nhận và propagate context tương thích.

### 12.1. Điều kiện để có trace xuyên dịch vụ

1. HTTP client thực sự dùng Boot-configured builder hoặc manual instrumentation tương đương.
2. Ứng dụng có `ObservationRegistry` và tracer/handler hợp lệ.
3. Sampling policy cho phép ghi/xuất span tương ứng; sampled-out traces có thể không xuất hiện.
4. HTTP headers được gửi tới host đích; proxy/security policy không strip bất thường.
5. Reactive/thread async context được propagate qua đúng API/integration.
6. Collector/exporter/backend nhận spans và hiển thị đúng service names.

Nếu server-side trace có nhưng client span không có, kiểm tra builder trước. Nếu client span có nhưng không có remote server span, kiểm tra remote instrumentation/propagation/sampling; **không kết luận request không hề gửi**.

### 12.2. Async boundaries làm mất context như thế nào?

Ví dụ:

```java
CompletableFuture.supplyAsync(() -> gateway.fetchOrder("42"));
```

Nếu dùng một executor tự tạo không có context propagation integration, thread pool có thể không nhận current observation/trace context của request ban đầu. HTTP client vẫn gọi được upstream nhưng span có thể trở thành root mới hoặc thiếu parent. Với Reactor, context được giữ trong Reactor Context, không thể mặc định dựa vào `ThreadLocal` xuyên mọi `publishOn`/`subscribeOn`.

Trong ứng dụng production, cấu hình Micrometer Context Propagation và dùng executor/task decorator hoặc Reactor integration phù hợp với Spring Boot/Reactor version; kiểm thử end-to-end theo async paths thật. Không copy trace ID bằng tay vào `ThreadLocal` rồi bỏ qua cleanup.

### 12.3. Baggage và thông tin nhạy cảm

Trace propagation header không phải nơi an toàn để gửi secrets. Không đặt `Authorization`, token, cookie, email, địa chỉ, user ID nhận dạng hoặc raw request body vào `baggage`. Baggage có thể đi qua nhiều services và trở thành span attribute/log trong hệ thống đối tác.

Khi gọi qua trust boundary ra bên ngoài, cân nhắc:

- Có cho phép propagate `traceparent`/`tracestate` hay không?
- Có cần drop hoặc allowlist một số baggage fields?
- Có policies riêng cho các partners/tenants không?
- Không để custom interceptor ghi đè security headers hoặc tạo trace spoofing.

## 13. Đừng nhầm HTTP observations với connection-pool metrics

Một HTTP request chậm có thể do đợi pool slot, DNS, TLS hoặc server xử lý. `http.client.requests` chỉ là điểm nhìn tổng; nhiều transport có metrics riêng:

| Lớp | Signal cần xem | Ý nghĩa |
| --- | --- | --- |
| HTTP request observation | attempts, duration, status/error | Kết quả end-to-end ở client |
| Connection pool | active/idle/pending/acquire wait | Có nghẽn tài nguyên client không? |
| TCP connect | latency/errors | Route/connectivity |
| TLS handshake | latency/failures | Truststore/cert/SNI/mTLS |
| DNS | resolution latency/failure | DNS/proxy behavior |
| Reactor Netty event loop | pending tasks, event loop saturation | Reactive client bị nghẽn thread? |
| Retry/bulkhead | in-flight, rejected, retry attempts | Có khuếch đại tải? |

Spring Boot HTTP observations **không tự bảo đảm** mọi metrics pool/Netty/Apache/JDK đều có. Bật các metrics của underlying transport theo cách riêng và giới hạn tags. Nếu đồng thời dùng native Netty instrumentation, Micrometer Tracing và OpenTelemetry Java agent, kiểm tra việc tạo hai spans cho một HTTP request.

### 13.1. Dashboard phân tầng

Một dashboard outbound tin cậy nên có ít nhất:

1. Request rate theo partner, method, route template.
2. Error rate theo HTTP status classes và transport exceptions.
3. p50/p95/p99 latency theo route/partner, so với SLO.
4. Retry attempts và logical operation success/failure.
5. Pool acquisition wait/pending connections và saturation.
6. Tracing exemplars hoặc links tới traces cho latency/error spikes.

Không lấy riêng p95 `http.client.requests` để kết luận downstream xử lý chậm nếu không nhìn client pool và network signals.

## 14. Tạo observation ở tầng nghiệp vụ mà không đo trùng HTTP

Spring đã quan sát HTTP exchange; đôi khi cần thêm observation cho **logical operation** gồm authentication token lookup, retries, backoff và decoding. Đừng tạo một observation khác cùng tên `http.client.requests` quanh `RestClient` — như vậy timer có thể đếm hai lần hoặc khiến tracing thể hiện hai client spans cho cùng một attempt.

### 14.1. Ví dụ manual Observation ở tầng adapter

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import org.springframework.stereotype.Component;

@Component
public class ObservedOrdersAdapter {
    private final ObservationRegistry observations;
    private final OrdersGateway gateway;

    public ObservedOrdersAdapter(
            ObservationRegistry observations,
            OrdersGateway gateway) {
        this.observations = observations;
        this.gateway = gateway;
    }

    public String getOrder(String id) {
        Observation operation = Observation
            .createNotStarted("partner.orders.operation", observations)
            .lowCardinalityKeyValue("partner", "orders")
            .lowCardinalityKeyValue("operation", "get-order")
            .start();

        try (Observation.Scope ignored = operation.openScope()) {
            return gateway.fetchOrder(id);
        } catch (RuntimeException | Error failure) {
            operation.error(failure);
            throw failure;
        } finally {
            operation.stop();
        }
    }
}
```

`Observation.Scope` giữ operation làm current observation trong phạm vi thread hiện tại, nếu handler/context-propagation phù hợp. Lệnh `stop()` nằm ở `finally` để không bỏ sót timer khi HTTP call ném exception. `Error` được rethrow, không nuốt lỗi. Không đưa `id` vào `lowCardinalityKeyValue`; nếu cần truy vết ID, dùng tracing attribute với policy riêng hoặc log field đã được kiểm soát, không dùng metrics tags.

Ví dụ là synchronous adapter. **Không áp cùng mẫu try/finally trực tiếp quanh việc *tạo* `Mono`**: `Mono` thường chạy sau khi method return, nên observation có thể `stop()` trước khi I/O bắt đầu. Với reactive operation cần lifecycle scoped theo subscription/completion/cancellation và Reactor context propagation đúng version, hoặc dùng built-in instrumentation/Observation-aware Reactor integration được hỗ trợ.

### 14.2. Khi nào tự tạo observation?

| Use case | Nên tạo? | Tên nên khác HTTP observation? |
| --- | --- | --- |
| Một outbound `RestClient.get()` đơn lẻ đã instrumented | Thường không | Không tạo thêm HTTP observation trùng |
| Gọi partner + retry + decode + fallback | Có thể | Có, dùng `partner.orders.operation` |
| Gọi hai partners rồi merge responses | Có thể | Có, một observation cho composite operation |
| Tự tạo `HttpClient` JDK không có HTTP instrumentation | Có, nếu cần | Dùng tên own-client hoặc custom HTTP observation có convention rõ |
| Per-response status logging | Không nhất thiết | Dùng structured log trong policy, không tạo meter mới mỗi status |

Nếu cần manual instrumentation cho JDK `HttpClient`, phải xác định start/stop ở tương ứng với HTTP call thật, ghi status/exception và không để double count khi có Java agent hoặc instrumented wrapper khác.

## 15. Test metrics: MockWebServer + Micrometer ObservationRegistry

Một test đáng tin cậy cần **gửi request qua HTTP client thật**, không chỉ mock `OrdersGateway`. Ví dụ sử dụng `MockWebServer`, `RestClient` Spring Framework 6.1+ và Micrometer `SimpleMeterRegistry`. Test dưới đây nối registry với một meter observation handler riêng để không phụ thuộc Actuator auto-configuration trong unit/integration test.

### 15.1. HTTP GET tạo timer `http.client.requests`

```java
import static org.junit.jupiter.api.Assertions.*;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import io.micrometer.core.instrument.observation.DefaultMeterObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;

class RestClientObservationTest {
    @Test
    void restClientRegistersHttpTimerWhenRegistryHasMeterHandler()
            throws Exception {
        try (SimpleMeterRegistry meters = new SimpleMeterRegistry()) {
            ObservationRegistry observations =
                ObservationRegistry.create();
            observations.observationConfig().observationHandler(
                new DefaultMeterObservationHandler(meters));

            MockWebServer upstream = new MockWebServer();
            upstream.enqueue(
                new MockResponse().setResponseCode(200)
                    .setBody("{\"orderId\":\"42\"}"));
            upstream.start();

            try {
                RestClient client = RestClient.builder()
                    .baseUrl(upstream.url("/").toString())
                    .observationRegistry(observations)
                    .build();

                String body = client.get()
                    .uri("/v1/orders/{id}", "42")
                    .retrieve()
                    .body(String.class);

                assertNotNull(body);
                assertTrue(body.contains("42"));
                assertEquals(1, upstream.getRequestCount());

                Timer timer = meters.find("http.client.requests")
                    .tag("method", "GET")
                    .timer();
                assertNotNull(timer,
                    "Expected HTTP client timer from observation");
                assertEquals(1L, timer.count());
            } finally {
                upstream.shutdown();
            }
        }
    }
}
```

**Test này chứng minh** khi registry có meter handler và RestClient được gắn registry, HTTP request sinh timer. Nó **chưa chứng minh** Boot đã auto-configure builder trong ứng dụng thật. Trong Boot integration test, phải lấy `RestClient.Builder` từ Spring context rồi thực hiện cùng một HTTP call tới MockWebServer, kiểm tra timer trên `MeterRegistry` do Boot quản lý.

Metric name `http.client.requests` và `method=GET` là kỳ vọng với mặc định trong hệ Spring 6/Micrometer tương ứng; nếu convention/version tùy chỉnh, hãy assert theo convention thực tế thay vì sửa code production cho khớp test.

### 15.2. Test bean builder do Boot inject

Ví dụ integration-test *skeleton* với Spring Boot 3.2+:

```java
import static org.junit.jupiter.api.Assertions.*;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.observation.ObservationRegistry;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.web.client.RestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
class BootManagedRestClientObservationIT {
    @Autowired RestClient.Builder bootBuilder;
    @Autowired MeterRegistry meters;
    @Autowired ObservationRegistry observations;

    @Test
    void injectedBuilderProducesObservedRequest() throws Exception {
        assertNotNull(observations);
        MockWebServer partner = new MockWebServer();
        partner.enqueue(
            new MockResponse().setBody("{\"ok\":true}"));
        partner.start();

        try {
            RestClient client = bootBuilder
                .baseUrl(partner.url("/").toString())
                .build();

            String response = client.get()
                .uri("/v1/orders/{id}", "42")
                .retrieve()
                .body(String.class);

            assertTrue(response.contains("true"));
            assertEquals(1, partner.getRequestCount());
            assertNotNull(
                meters.find("http.client.requests")
                    .tag("method", "GET")
                    .timer());
        } finally {
            partner.shutdown();
        }
    }
}
```

Để test này có ý nghĩa, **test context phải chứa starter Actuator và một MeterRegistry thật** (ví dụ `SimpleMeterRegistry`/Prometheus) và không tắt client observations bằng cấu hình. Nếu dùng `@SpringBootTest` của một project không có auto-configured RestClient builder, test có thể fail khi inject; đó là dấu hiệu cần kiểm tra dependencies/Boot version. `MockWebServer` mở socket local, không gọi partner thật. Không coi code skeleton trên là một test đã được chạy bởi bài học.

### 15.3. Test response error và transport error tách biệt

```java
import static org.junit.jupiter.api.Assertions.*;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

class RestClientErrorPathTest {
    @Test
    void recordsHttp503AsResponseNotAsMissingHttpStatus()
            throws Exception {
        MockWebServer partner = new MockWebServer();
        partner.enqueue(
            new MockResponse().setResponseCode(503)
                .setBody("temporary outage"));
        partner.start();
        try {
            RestClient client = RestClient.builder()
                .baseUrl(partner.url("/").toString())
                .build();

            RestClientResponseException error = assertThrows(
                RestClientResponseException.class,
                () -> client.get().uri("/v1/orders/{id}", "42")
                    .retrieve().body(String.class));

            assertEquals(503, error.getStatusCode().value());
            assertEquals(1, partner.getRequestCount());
        } finally {
            partner.shutdown();
        }
    }
}
```

Test trên xác nhận **HTTP status mapping**, chưa xác nhận metrics vì chưa gắn registry/handler. Để kiểm tra observation, dùng registry/handler ở phần 15.1 rồi xác minh metric `status` hoặc `outcome` phù hợp version. Thêm separate test cho connection refused, stalled body, TLS failure và caller cancellation: những lỗi này có thể **không** có HTTP status.

## 16. Test tracing và propagation

Trong tracing integration test, chỉ nhìn thấy span trong một in-memory tracer không đủ nếu yêu cầu là kiểm chứng headers tới partner. Cần MockWebServer ghi nhận request thực tế:

1. Tạo inbound/root observation hoặc gửi request tới embedded server để có parent span.
2. Gọi partner thông qua **Boot-managed** `RestClient.Builder` hoặc `WebClient.Builder`.
3. `RecordedRequest` của upstream xác minh presence của `traceparent` (hoặc format propagation được cấu hình), không khẳng định mọi hệ dùng W3C.
4. Kiểm tra client span có đúng parent trace khi tracer/sampling cho phép.
5. Gửi outbound request qua một async boundary/`publishOn` để kiểm tra context không bị đứt.
6. Đảm bảo không có `Authorization`, `Cookie` hoặc PII trong baggage/span attributes.
7. Nếu trace exporter được dùng, kiểm tra trace xuất hiện ở collector/backend nhưng không bắt test bắt buộc gọi external SaaS.

### 16.1. Sampling làm test flaky như thế nào?

Nếu sampling probability bằng `0.1`, 90% traces có thể không được xuất theo policy (đây là kỳ vọng thống kê, không phải mỗi 10 requests có đúng một trace). Test không nên assert “luôn có span ở backend” dưới cấu hình sampling này. Sử dụng test tracer/collector và sampling 100% trong test context, hoặc assert propagation/instrumentation trước exporter.

### 16.2. Outbound header có thể bị filter hoặc proxy thay đổi

Một outbound client instrumentation đúng trong code chưa đảm bảo upstream nhận context: custom interceptors, API gateway, proxy hoặc security rules có thể xóa headers. Cần phân biệt:

- **Span creation** trong process.
- **Header injection** trên outbound request.
- **Transport delivery** tới upstream.
- **Upstream extraction** và sampling.
- **Exporter delivery** tới tracing backend.

Đừng dùng việc thiếu một span downstream để tự động kết luận `RestClient` không instrumented; khoanh vùng từng bước.

## 17. Test matrix theo tầng và loại client

| Kịch bản | Assertion quan trọng |
| --- | --- |
| RestClient qua Boot-managed builder | Một HTTP request sinh timer/span khi handler được cấu hình |
| RestClient qua builder thuần Framework | Thiếu Boot config trừ khi register registry thủ công |
| WebClient qua Boot-managed builder | Subscription chạy → HTTP client observation |
| WebClient Mono được tạo nhưng chưa subscribe | Không có outbound HTTP request |
| RestTemplate qua Boot-managed builder | Có instrumentation trong supported Boot version |
| JDK HttpClient trực tiếp | Không tự được tính vào Spring HTTP client metrics |
| GET với URI template | Metric URI tag bounded, không chứa order ID |
| GET nối chuỗi path | Phát hiện tag cardinality issue/missing route pattern |
| 200 success | HTTP status/timer và business outcome phù hợp |
| 404/503 response | Có HTTP response status, khác network failure |
| DNS/connect/TLS error | Không gán giả 500; ghi exception category |
| Deserialization fail sau 200 | Adapter-level error được ghi riêng nếu cần |
| Retry GET 503 → 200 | Số HTTP attempts và một logical operation được phân biệt |
| Circuit breaker từ chối trước HTTP | Không giả tạo HTTP attempt; operation bị reject |
| Cancellation trong Reactor | Dừng I/O theo transport và ghi cancellation đúng policy |
| Async executor không propagate context | Test phát hiện parent trace bị đứt |
| Redaction | Không có Bearer token/cookie/body trong logs/tags/baggage |
| Dynamic host/URL user-supplied | Metrics không sinh unbounded host labels |
| Connection pool exhaustion | HTTP timer tăng; pool pending/acquire metrics cho biết gốc |
| HTTP/2 multiplexing | Không suy số requests bằng socket count |
| Tracing sampling thấp | Không coi missing exported span là mất HTTP request |
| Hai instrumentation layers/Java agent | Không sinh duplicate HTTP client spans |

## 18. Playbook: HTTP client chậm nhưng trace không đầy đủ

Giả sử sau triển khai, p95 latency `orders.partner.example` tăng từ khoảng 250 ms lên 4 giây, `503` tăng và một số requests không xuất hiện trong tracing backend.

### Bước 1. Kiểm kê HTTP client thực tế

- `OrdersGateway` được inject bean `ordersRestClient` hay tự gọi `RestClient.create()`?
- Có một SDK khác dùng JDK `HttpClient` trực tiếp không?
- Có nhiều `WebClient.Builder` tự định nghĩa dẫn tới customizer không được áp dụng?
- Có thay `ClientHttpRequestFactory` hoặc connector khiến transport behavior khác trước không?

**Mục tiêu:** xác nhận biểu đồ đang đo đủ outbound requests; nếu 20% requests đi qua một SDK chưa instrumented, metrics hiện tại không phải toàn bộ traffic.

### Bước 2. Phân biệt thiếu metric, thiếu span và thiếu log correlation

- Nếu không có timer `http.client.requests`, kiểm tra builder instance, registry/handler, meter filter và exporter.
- Nếu timer có mà không có tracing spans, kiểm tra tracing bridge, sampler, exporter, propagation và backend.
- Nếu spans có nhưng logs không chứa trace ID, kiểm tra logging correlation và async context; không tự nhúng token/baggage.
- Nếu upstream không thấy `traceparent` nhưng local spans có, kiểm tra propagation format và interceptor/proxy.

### Bước 3. Đối chiếu attempt count với operation count

Nếu logical operations là 100 req/s nhưng outbound HTTP attempts là 270 req/s, có thể có retry amplification. Kiểm tra `503`, `429`, backoff, retry budgets và circuit breaker. Nếu chỉ xem success của operation, bạn có thể bỏ qua các HTTP attempts thất bại.

### Bước 4. Nhìn connection pool và transport phase

Nếu timer tăng mà upstream latency vẫn bình thường, kiểm tra:

1. Pool pending/acquire wait và max connections.
2. TLS handshake và connection churn.
3. DNS/connect timeout.
4. Event-loop saturation hoặc blocked threads.
5. Retry/backoff đo ở operation-level.

Không tăng pool size chỉ vì p95 HTTP tăng; nếu nguyên nhân là proxy bị quá tải, tăng số connections có thể làm tình hình xấu hơn.

### Bước 5. Kiểm tra URI tags và chi phí metrics

Mở danh sách labels thực của timer:

```text
http.client.requests{
    client.name="orders.partner.example",
    method="GET",
    uri="/v1/orders/{id}",
    status="503"
}
```

Đây là **mẫu minh họa**, không phải output mặc định bảo đảm của mọi Spring version. Nếu thấy `uri="/v1/orders/42"`, `uri="/v1/orders/43"` tăng theo mỗi resource, sửa tại URI template hoặc observation convention. Tránh tạo metric labels theo `traceId`, `requestId`, user ID hoặc error message.

### Bước 6. Kiểm tra exporter và sampling

Gửi một request test đã xác minh đi qua Boot-configured builder, ghi trace ID an toàn, kiểm tra:

- Local observation/span creation.
- W3C trace context hoặc propagation format đã cấu hình.
- Exporter kết nối được collector với credentials/network đúng.
- Sampler có cho phép export.
- Backend được chọn đúng service/time window.

Nếu sampling 10%, request đơn lẻ không có span exported **không phải** bằng chứng instrumentation hỏng. Dùng test collector/sampling 100% trong môi trường thử nghiệm.

### Bước 7. Xác nhận sau sửa

Sau khi dùng builder đúng, sửa context propagation hoặc pool:

- HTTP client timers/attempt counts có tương quan với gateway traffic không?
- Traces cho requests được sample có parent-child relationship đúng không?
- p95/p99 và network error rate giảm không?
- Metric tag cardinality có bounded và không có PII không?
- Không xuất hiện hai client spans cho cùng attempt không?

## 19. Thiết kế alert và SLO không nhầm metrics

### 19.1. Phân biệt availability và latency

Với partner orders:

- **Attempt availability:** tỷ lệ HTTP attempts có response thành công theo policy; có thể thấp do một số attempts gặp `503` rồi retry.
- **Operation availability:** tỷ lệ logical operations trả được kết quả đúng trong tổng deadline; phù hợp business SLO hơn trong nhiều hệ thống.
- **Outbound latency:** HTTP exchange time; có thể không bao gồm toàn bộ decode/retry.
- **Operation latency:** từ khi adapter bắt đầu đến khi trả domain result hoặc lỗi cuối.

Hãy đặt hai nhóm measurements riêng. Không dùng một timer duy nhất để suy toàn bộ quality. Error rate có thể tính theo status classes cho HTTP attempts; network errors cần được cộng riêng chứ không rơi vào 5xx.

### 19.2. Chỉ số có ích để cảnh báo

| Alert/SLO | Mục tiêu | Điều kiện cần xét |
| --- | --- | --- |
| Partner HTTP 5xx rate | Phát hiện upstream lỗi | HTTP attempts; loại network failures thành nhóm riêng |
| Connection/TLS failure rate | Phát hiện egress/trust sự cố | Không gộp thành status 500 giả |
| p95 HTTP attempt duration | Phát hiện chậm ở HTTP layer | Cần pool metrics để phân tích |
| p95 logical operation duration | Đảm bảo caller deadline | Bao gồm retry/backoff nếu có |
| Retry amplification ratio | Phát hiện storm | Attempts per operation, giới hạn theo policy |
| Pool pending wait | Phát hiện saturation | Tránh tăng concurrency mù quáng |
| Missing spans/propagation | Phát hiện tracing drift | Xét sampling, exporter và remote support |
| Unbounded tag cardinality | Bảo vệ telemetry backend | Route/partner aliases thay vì raw URI |

Đối với alert production, áp dụng baseline, sampling/traffic volume thresholds và độ dài cửa sổ phù hợp. Không alert “không có span cho mỗi request” khi chủ đích sampling ít hơn 100%.

## 20. Những lỗi thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `RestClient.create()` nhưng nghĩ đã nhận Boot observation | Không có metrics/traces như mong đợi | Inject Boot-managed builder |
| Gọi `WebClient.builder()` trong mỗi class | Bypass customizers và registry | Inject `WebClient.Builder` |
| Dùng `new RestTemplate()` cho một số calls | Một phần traffic không instrumented | Inject `RestTemplateBuilder` |
| Dùng JDK `HttpClient` trực tiếp và nhìn mỗi Spring metrics | Thiếu attempts của SDK/JDK | Instrument riêng hoặc bổ sung observation tại adapter |
| Tự tạo `ObservationRegistry.create()` mới trong từng service | Registry không có handlers, spans không nối nhau | Dùng registry của context |
| Cài meter registry nhưng không có tracing bridge | Có metrics, không có distributed spans | Cấu hình tracer/bridge/exporter |
| Có tracing bridge nhưng exporter/sampler sai | Span không thấy ở backend | Kiểm tra pipeline và sampling |
| Gắn `orderId`/raw URI vào low-cardinality `uri` | Bùng nổ time series | Dùng URI template và bounded route aliases |
| Gắn raw exception message làm tag `error` | Cardinality lớn, có thể lộ URL/PII | Dùng error class/category |
| Ghi `Authorization`, cookies, baggage tùy ý | Credential leakage | Redaction/allowlist telemetry |
| Tự tạo HTTP observation cùng tên với built-in | Đếm trùng, duplicate spans | Tách operation-level name |
| Đo synchronous scope quanh `Mono` chưa subscribe | Timer dừng trước khi HTTP chạy | Reactive-aware instrumentation |
| `CompletableFuture.supplyAsync` không propagate context | Trace parent bị đứt | Context-propagating executor |
| Coi 404/503 exception là không có HTTP status | Dashboard phân loại sai | Phân biệt response status với transport failure |
| Gán DNS/TLS failure thành HTTP 500 | Báo cáo sai lỗi server | Dùng network/error category |
| Chỉ đếm operations thành công, quên retry attempts | Che khuất retry storm | Đo attempts và logical operations |
| Chỉ đếm attempts lỗi, bỏ qua recoveries | Đánh giá business availability sai | Theo dõi terminal operation outcome |
| Coi client timer bao gồm pool/TLS/decode chi tiết | Root-cause sai | Thêm transport/operation signals |
| Dùng exporter metrics làm bằng chứng tracing hoạt động | Không đủ | Kiểm tra tracer/propagation/exporter |
| Đặt `management.tracing.sampling.probability=0.1` rồi assert 100% traces | Flaky tests | Test sampler/collector kiểm soát |
| Dùng custom builder bean làm Boot auto-config back off | Instrumentation/config drift | Áp Boot customizers hoặc configurer đúng |
| Bật OTel Java agent và Micrometer client instrumentation không kiểm tra | Duplicate spans | Xác định một nguồn authoritative cho mỗi layer |
| Gửi trace baggage tới mọi partner | Rò thông tin qua trust boundaries | Baggage allowlist và propagation policy |
| So sánh metric names của Prometheus với Micrometer name nội bộ nguyên xi | Query dashboard sai | Kiểm tra tên sau exporter normalization |
| Coi mọi timeout đều là server 5xx | Điều tra sai nguyên nhân | Phân loại connect/read/deadline/cancel |

## 21. Bài tập thực hành và đáp án

**Tình huống 1.** Bạn khai báo `RestClient client = RestClient.create(baseUrl)` trong một service Spring Boot 3.2, Actuator/Prometheus đã có nhưng không thấy timer cho client. Vì sao?

**Đáp án:** `RestClient.create` không tự động đi qua Boot-managed builder/customizers. Inject `RestClient.Builder`, build bean client; xác minh `ObservationRegistry`, meter handler và request thực tế.

**Tình huống 2.** HTTP client timer có label `uri=/v1/orders/1234`, mỗi order khác tạo một label mới. Rủi ro?

**Đáp án:** High cardinality/time series explosion. Dùng URI template `/v1/orders/{id}` khi dựng request, hoặc custom observation convention map sang bounded route.

**Tình huống 3.** Một request `503` được retry thành `200`. Dashboard có hai HTTP client attempts nhưng một logical operation success. Mâu thuẫn?

**Đáp án:** Không. HTTP attempts và business operation là hai đơn vị quan sát khác nhau. Cần tách metric names/SLO.

**Tình huống 4.** Có `http.client.requests` timer nhưng không có traces. Có thể do Micrometer Observation lỗi không?

**Đáp án:** Không nhất thiết. Meter handler có thể hoạt động trong khi tracing bridge/exporter/sampling chưa được cấu hình đúng. Kiểm tra từng stage.

**Tình huống 5.** Bạn thêm `Observation.createNotStarted("http.client.requests")` quanh một `RestClient` đã instrumented. Rủi ro gì?

**Đáp án:** Đo trùng HTTP timer, tạo thêm span và gây sai số attempts. Đối với logic tổng thể, dùng tên khác như `partner.orders.operation`.

**Tình huống 6.** `WebClient` trả `Mono` nhưng không có subscriber. Có HTTP call hoặc observation request không?

**Đáp án:** Thông thường không có HTTP exchange cho đến khi subscription kích hoạt. Không đo bằng cách đặt try/finally quanh thời điểm tạo Mono.

**Tình huống 7.** `CompletableFuture.supplyAsync` tạo outbound client span không có parent của inbound request. Cách xử lý?

**Đáp án:** Kiểm tra context propagation qua executor; dùng integration của Micrometer Context Propagation/Spring cho asynchronous boundaries, kiểm thử trace parent-child end-to-end.

**Tình huống 8.** Client có exception `SSLHandshakeException` mà không có status code. Có nên ghi `status=500` không?

**Đáp án:** Không. Chưa có HTTP response từ origin. Ghi exception/network error category và status placeholder theo convention, không bịa server status.

**Tình huống 9.** Team gắn raw Bearer token vào `highCardinalityKeyValue`, vì “tracing cho phép high cardinality”. Có an toàn?

**Đáp án:** Không. High-cardinality không có nghĩa được gửi secrets. Token có thể xuất sang span exporter, backend và logs. Loại bỏ token và dùng opaque correlation metadata đã được duyệt.

**Tình huống 10.** Một backend đang chạy sampling probability 10%. Bạn gửi một request và không thấy span. Đây có phải bằng chứng mất instrument?

**Đáp án:** Không. Trace có thể bị sample out hoặc exporter chưa nhận. Dùng sampling xác định trong test và kiểm tra local context, headers và backend từng bước.

**Tình huống 11.** Service dùng `WebClient.Builder` do Boot inject nhưng thay Reactor Netty connector. Tại sao vẫn cần test instrumentation?

**Đáp án:** Builder có thể giữ observation config nhưng connector mới có thể làm thay đổi wire-level metrics, proxy/TLS/pool behavior hoặc tạo double instrumentation nếu bật native metrics/tracing. Test request thực tới stub và đo timer/span.

**Tình huống 12.** p95 `http.client.requests` tăng nhưng upstream server telemetry vẫn ~100 ms. Nên kiểm tra gì?

**Đáp án:** Pool pending/acquire wait, DNS/connect/TLS, proxy, client thread/event-loop saturation, retry/backoff và streaming lifecycle. Một HTTP timer không phân rã sẵn tất cả stages.

## 22. Checklist triển khai và nghiệm thu

### Builder và cấu hình

- [ ] Xác định Boot/Framework/Micrometer versions; với `RestClient` dùng Boot 3.2+/Framework 6.1+ hoặc version tương thích.
- [ ] `RestClient` được build từ `RestClient.Builder` do Boot inject.
- [ ] `WebClient` được build từ `WebClient.Builder` do Boot inject.
- [ ] `RestTemplate` legacy được tạo từ `RestTemplateBuilder` do Boot inject.
- [ ] Không có các code paths `RestClient.create()`, `WebClient.create()`, `new RestTemplate()` vô tình bỏ qua configuration.
- [ ] Custom builder/connector/request factory giữ được observation registry, transport config và customizers tương ứng.
- [ ] Tách client beans theo partner/credential/SSL scope, tái sử dụng client/pool thay vì tạo mỗi request.
- [ ] Không giả định JDK `HttpClient` hoặc SDK được tính vào Spring HTTP metrics nếu chưa instrument riêng.

### Observation, metrics và tracing

- [ ] Có `ObservationRegistry` Boot-managed và ít nhất một handler/export pipeline phù hợp mục tiêu.
- [ ] `http.client.requests` (hoặc observation name đã tùy chỉnh) xuất hiện sau **request thực**.
- [ ] Dùng URI template để tránh ID/path/query high-cardinality tags.
- [ ] Low-cardinality labels bounded; không tag theo token, cookie, email, trace ID hoặc error message.
- [ ] 4xx/5xx response được phân biệt với DNS/connect/TLS/timeouts không có HTTP status.
- [ ] Có tracer bridge, sampling, exporter nếu cần distributed tracing; kiểm tra outbound propagation format.
- [ ] Async/reactive thread boundaries propagate context phù hợp.
- [ ] Baggage và span attributes không chứa credentials/PII; trust-boundary policy được áp dụng.
- [ ] Không đo trùng HTTP client observations với manual operation spans/Java agent.

### Vận hành và kiểm thử

- [ ] Có metrics cho attempt rate, latency, status/error, operation outcome và retry amplification.
- [ ] Connection pool/pending/acquire/TLS/DNS metrics được bổ sung nếu cần root-cause.
- [ ] Test RestClient với ObservationRegistry + MeterRegistry + MockWebServer.
- [ ] Integration test lấy Boot-injected builder thay vì builder tự tạo.
- [ ] Test WebClient subscription, cancellation và context propagation qua async boundary.
- [ ] Test `503`, connect refused, timeout, TLS failure, decode failure và retry attempts.
- [ ] Test traceparent/tracestate (hoặc propagation format đã cấu hình) qua request thật.
- [ ] Test exporter/sampling riêng; không yêu cầu 100% span ở backend khi sampler thấp hơn 1.
- [ ] Kiểm tra metric name/tag conventions sau exporter normalization và phiên bản deployment.
- [ ] Dashboard/alerts tách HTTP attempt SLO khỏi business operation SLO.
- [ ] Logs, traces, metrics và Actuator endpoint đều được bảo vệ, redact, giới hạn retention/cost.

**Ghi nhớ:** Trong Spring Boot, hãy ưu tiên **inject `RestClient.Builder`, `WebClient.Builder` hoặc `RestTemplateBuilder` đã được Boot cấu hình**, rồi tạo client theo partner. Micrometer `ObservationRegistry` là điểm nối cho metrics và tracing nhưng **không tự bảo đảm cả hai tín hiệu xuất hiện** nếu thiếu handlers, tracing bridge/exporter hoặc sampling phù hợp. Quan sát đúng **HTTP attempt**, **logical operation** và **transport pool** như ba tầng riêng; giữ `uri` tag bằng template, không gắn secrets/IDs vào metrics, và kiểm chứng bằng HTTP calls thực tới stub cùng builder được inject từ Spring context. Khi không nhìn thấy span hoặc timer, chẩn đoán instrumentation → registry/handler → propagation → exporter trước khi kết luận downstream không được gọi.



