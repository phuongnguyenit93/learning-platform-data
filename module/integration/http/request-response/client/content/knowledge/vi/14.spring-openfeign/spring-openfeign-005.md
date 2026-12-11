# RequestInterceptor và cấu hình riêng cho từng client

Trong một hệ thống tích hợp HTTP, ứng dụng có thể gọi đồng thời nhiều đối tác: Inventory API dùng service token, Pricing API dùng API key, Payment API đòi hỏi idempotency key và chính sách timeout nghiêm ngặt. Nếu cấu hình một `RequestInterceptor` ghi đè header `Authorization` cho **mọi** Feign client, token dành cho Inventory có thể bị gửi sang Payment. Ngược lại, nếu mỗi chỗ gọi đều tự chắp vá header, code sẽ lặp, khó kiểm soát tracing và dễ sai hợp đồng.

Bài này thuộc chương **Spring Cloud OpenFeign** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`, tập trung vào hai nội dung: **`RequestInterceptor` sửa request trước khi gửi** và **cô lập cấu hình theo từng `@FeignClient`**. Bối cảnh thực hành là Java 21, Spring Boot 3.3 và nhánh Spring Cloud OpenFeign 4.x tương thích. Đây cũng là nền tảng để thiết kế URI, header, xác thực, timeout, retry, connection pool, quan sát và kiểm thử lỗi mạng bất thường.

**Kết luận chính:** tạo các Feign client có tên và chính sách rõ ràng; đặt interceptor đặc thù ở **child context của đúng client**, giữ interceptor stateless/thread-safe; đặt dữ liệu theo từng lời gọi ở method arguments hoặc nguồn token an toàn; không coi interceptor là nơi giải quyết response, retry, timeout hay giao dịch nghiệp vụ.

## 1. RequestInterceptor nằm ở đâu trong đường đi HTTP?

OpenFeign cho phép mô tả API ngoài bằng Java interface có `@FeignClient` và Spring MVC annotations. Khi gọi method trên interface, OpenFeign tạo `RequestTemplate` dựa trên method, argument và contract. Trước khi request được chuyển cho HTTP client bên dưới để gửi, những `RequestInterceptor` được áp dụng vào request template.

```mermaid
flowchart TD
    A["OrderService"] --> B{"Chọn Feign client"}
    B --> C["InventoryFeignClient"]
    B --> D["PaymentFeignClient"]
    C --> E["Inventory request template"]
    D --> F["Payment request template"]
    E --> G["Inventory RequestInterceptor"]
    F --> H["Payment RequestInterceptor"]
    G --> I["Feign Client / HTTP transport"]
    H --> I
    I --> J["DNS, proxy, TLS, pool, HTTP"]
    J --> K["API đối tác"]
    K --> L["Response, Decoder / ErrorDecoder"]
    L --> A
```

`RequestInterceptor` có phương thức chủ yếu:

```java
package feign;

public interface RequestInterceptor {
    void apply(RequestTemplate template);
}
```

Trong code thật, import interface từ thư viện Feign; đoạn này chỉ minh họa chữ ký. `RequestTemplate` là cấu trúc có thể thay đổi cho **request đang chuẩn bị gửi**. Tại đó interceptor có thể thêm hoặc điều chỉnh headers và metadata request.

**Giới hạn trách nhiệm:**

| Tình huống | RequestInterceptor có phù hợp? | Lý do |
|---|---|---|
| Thêm service bearer token trước mỗi request | Có, với token provider an toàn | Đây là thao tác trên outbound request |
| Thêm header `X-Client-Name` cố định | Có; hoặc dùng cấu hình default headers | Metadata request |
| Thêm correlation ID đã được truyền theo cơ chế rõ ràng | Có, nếu context propagation đúng | Dữ liệu riêng cho từng request |
| Biến HTTP `404` thành domain exception | **Không** | Đây là xử lý **response** qua `ErrorDecoder` hoặc tầng adapter |
| Retry HTTP `503` | Không phải nhiệm vụ chính | Cần `Retryer`, policy resilience, idempotency |
| Cấu hình timeout TCP/connect/read | **Không** | Thuộc Feign `Request.Options` / transport |
| Chọn TLS/mTLS, proxy hoặc pool | **Không** | Thuộc HTTP client và connection manager |
| Đối soát kết quả `POST /payments` khi timeout | **Không** | Thuộc logic nghiệp vụ và hợp đồng đối tác |
| Tự ký request theo byte body thực gửi | Chỉ khi đã thiết kế đúng canonicalization/bytes | Không được suy rằng RequestTemplate luôn tương đương bytes trên mạng |

Interceptor được gọi cho nhiều request; một instance có thể được sử dụng đồng thời. Do đó các biến mutable như `currentToken` hoặc `currentTenant` đặt trên interceptor là nguồn race condition.

## 2. Tạo Feign client với @FeignClient

Spring Cloud OpenFeign cung cấp declarative client dựa trên các Spring MVC annotations. Giả sử API tồn kho có endpoint:

```http
GET /v1/stock?sku=ABC-123 HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <service-token>
```

Interface:

```java
package example.integration.inventory;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;

@FeignClient(
        name = "inventoryClient",
        url = "${integration.inventory.base-url}",
        configuration = InventoryFeignConfiguration.class
)
public interface InventoryFeignClient {

    @GetMapping(
            value = "/v1/stock",
            produces = MediaType.APPLICATION_JSON_VALUE)
    StockResponse getStock(@RequestParam("sku") String rawSku);
}
```

DTO:

```java
package example.integration.inventory;

public record StockResponse(String sku, Integer available) {}
```

Khởi động client scanning rõ ràng:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.openfeign.EnableFeignClients;

@SpringBootApplication
@EnableFeignClients(clients = {
        InventoryFeignClient.class,
        PaymentFeignClient.class
})
public class OrderApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderApplication.class, args);
    }
}
```

Ở ví dụ này `PaymentFeignClient` là interface sẽ được định nghĩa ở phần sau. Với dự án nhỏ, cũng có thể dùng `@EnableFeignClients(basePackages=...)`, nhưng khai danh sách hoặc package đúng tránh scan nhầm client.

**Lưu ý:**

- `name` định danh Feign client; với một URL đã chỉ rõ, Feign thường gửi trực tiếp tới URL đó chứ không cần resolve tên qua load balancer.
- `url` là base URL từ cấu hình **được kiểm soát**, không lấy trực tiếp từ người dùng để tránh SSRF.
- `configuration` liên kết những component dành cho client; không nhất thiết là cấu hình global.
- `@RequestParam` dùng giá trị gốc, để Feign/Spring MVC contract mã hóa URI theo cơ chế tương ứng. Test URI với `+`, `&`, `/` và `%` để tránh encode hai lần.
- `produces = application/json` mô tả response mong nhận, không khai request body JSON. Với `POST` có body, cần `consumes` tương ứng.
- Interface proxy không tự đảm bảo schema của response: sau deserialize, vẫn phải validate trường `sku` và `available`.

### Dependency và phiên bản

Trong Spring Boot 3.3, Spring Cloud OpenFeign được dùng qua Spring Cloud release train **tương thích** (nhánh OpenFeign 4.x trong hệ Spring Cloud 2023.0.x), do Spring Cloud BOM quản lý. Không tự đặt một bản OpenFeign bất kỳ hoặc lấy mã cấu hình 5.x chưa xác minh với Boot 3.3.

Ví dụ dependency:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-openfeign'
}
```

Ví dụ giả định dự án đã import **Spring Cloud BOM tương thích** trong build/dependency management. Việc thêm starter không thay cho việc bật `@EnableFeignClients` trong cấu hình ứng dụng phù hợp.

## 3. Tách configuration class của Inventory và Payment

Cách thông thường là tạo **một lớp cấu hình riêng** cho client:

```java
package example.feignconfig.inventory;

import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpHeaders;

public class InventoryFeignConfiguration {

    @Bean
    RequestInterceptor inventoryAuthenticationInterceptor(
            ServiceTokenProvider tokenProvider) {

        return template -> {
            String token = tokenProvider.currentAccessToken();

            if (token == null || token.isBlank()) {
                throw new IllegalStateException(
                        "Inventory service token is unavailable");
            }

            template.removeHeader(HttpHeaders.AUTHORIZATION);
            template.header(
                    HttpHeaders.AUTHORIZATION, "Bearer " + token);
        };
    }
}
```

Ở đây `ServiceTokenProvider` là abstraction do ứng dụng cung cấp, ví dụ:

```java
public interface ServiceTokenProvider {
    String currentAccessToken();
}
```

Một implementation production cần xử lý OAuth2 client credentials hoặc credential từ secret manager theo chính sách tổ chức; cache/refresh token phải thread-safe và không log bí mật. Ví dụ trên không bao gồm code gọi OAuth2 token endpoint, để tập trung vào cấu trúc Feign.

`InventoryFeignConfiguration` được đặt trong package **ngoài vùng quét component chung** của ứng dụng. Không nhất thiết phải ghi `@Configuration` lên class này để Feign dùng như cấu hình client. Nếu có `@Configuration` và bị `@ComponentScan` của application context gốc bắt gặp, những bean của nó có thể bị công bố ở **parent context**, làm interceptor ảnh hưởng các client khác.

### Vì sao nên để configuration class ngoài component scan?

Spring Cloud OpenFeign tạo **named client context** (một context cấu hình theo tên/client) để áp dụng decoder, encoder, contract, interceptor và những option tương ứng. Mặc định các child context có thể kế thừa bean từ parent context.

Nếu một bean `RequestInterceptor` đặc thù được tạo trong **parent context**, những Feign client khác có thể cùng nhìn thấy và áp dụng nó. Lỗi thường xảy ra khi viết:

```java
// ANTI-PATTERN: nếu class này nằm trong @ComponentScan của ứng dụng.
@Configuration
public class InventoryFeignConfiguration {
    @Bean
    RequestInterceptor inventoryAuth() {
        return template ->
                template.header("Authorization", "Bearer inventory-token");
    }
}
```

Khi Payment client gửi request, nó có thể bị thêm header token Inventory. Ngay cả khi code chỉ khai `configuration = InventoryFeignConfiguration.class` trên Inventory client, bean ở parent vẫn có khả năng được dùng như cấu hình chung nếu bị scan.

**Cách khắc phục:**

1. Để class cấu hình đặc thù trong package không thuộc `@ComponentScan` chung, hoặc loại trừ nó khỏi scan.
2. Chỉ tham chiếu qua `@FeignClient(configuration = InventoryFeignConfiguration.class)`.
3. Đặt bean chung thực sự ở parent context **chỉ khi muốn mọi client đều nhận**.
4. Kiểm thử request thật của Inventory **và** Payment để chứng minh token/header không rò rỉ.
5. Nếu phải kiểm soát mạnh hơn, Spring Cloud OpenFeign có cơ chế `FeignClientConfigurer` để điều chỉnh việc thừa kế parent configuration; cần thiết kế theo client và xác minh hệ quả lên các bean/framework capability cần dùng.

**Tách package là hàng rào cấu hình, không phải hàng rào an ninh duy nhất.** Cần kiểm thử bảo đảm parent context không chứa interceptor đặc thù, và cấu hình property cũng không vô tình áp dụng nó cho các client khác.

## 4. RequestInterceptor stateless và thread-safe

### 4.1. Cách đúng: lấy token theo request, không lưu vào field thay đổi

Một interceptor an toàn hơn có thể giữ **tham chiếu đến provider** (đã được thiết kế dùng đồng thời), nhưng không ghi `currentToken` trong bean:

```java
import feign.RequestInterceptor;
import feign.RequestTemplate;
import org.springframework.http.HttpHeaders;

public final class ServiceBearerInterceptor
        implements RequestInterceptor {

    private final ServiceTokenProvider tokenProvider;

    public ServiceBearerInterceptor(ServiceTokenProvider tokenProvider) {
        this.tokenProvider = tokenProvider;
    }

    @Override
    public void apply(RequestTemplate template) {
        String token = tokenProvider.currentAccessToken();
        if (token == null || token.isBlank()) {
            throw new IllegalStateException("Missing service credential");
        }

        template.removeHeader(HttpHeaders.AUTHORIZATION);
        template.header(HttpHeaders.AUTHORIZATION, "Bearer " + token);
    }
}
```

`RequestTemplate` là đối tượng cho lần gọi cụ thể, nên việc sửa headers của template **khác** với việc sửa một header map toàn cục. `tokenProvider` phải bảo đảm tính nhất quán khi nhiều thread cùng lấy hoặc refresh token; nếu dùng network call để refresh, nên hạn chế các refresh song song gây stampede.

Lưu ý `removeHeader` rồi thêm giá trị chỉ đúng nếu **client này luôn dùng service token** theo hợp đồng. Nếu có request cần dùng Authorization do caller truyền, interceptor trên sẽ **ghi đè** nó. Khi đó hãy thiết kế một client riêng cho token theo user hoặc chọn chính sách rõ ràng.

### 4.2. Cách sai: interceptor có mutable field cho mỗi request

```java
// KHÔNG DÙNG: bean interceptor được chia sẻ giữa các request.
public final class UnsafeAuthInterceptor
        implements RequestInterceptor {

    private String currentToken;

    public void setToken(String token) {
        this.currentToken = token;
    }

    @Override
    public void apply(RequestTemplate template) {
        template.header("Authorization", "Bearer " + currentToken);
    }
}
```

Hai thread có thể xảy ra:

```text
Thread A: interceptor.setToken(token-A)
Thread B: interceptor.setToken(token-B)
Thread A: gọi Feign method → interceptor.apply()
                                 ↓
                         có thể gửi token-B
                                 ↓
                    lộ credential của caller B
```

Thêm `volatile` không giải quyết vấn đề, vì yêu cầu là **gắn một token chính xác với một request**, không chỉ đảm bảo các thread nhìn thấy token mới nhất.

### 4.3. Credential user/tenant nên là method argument

Khi caller đã có token riêng:

```java
@FeignClient(
        name = "userInventoryClient",
        url = "${integration.inventory.base-url}"
)
public interface UserInventoryFeignClient {

    @GetMapping("/v1/account/stock")
    StockResponse getForCurrentUser(
            @RequestParam("sku") String sku,
            @RequestHeader("Authorization") String authorization);
}
```

Lời gọi:

```java
StockResponse stock = userInventoryClient.getForCurrentUser(
        rawSku, "Bearer " + userAccessToken);
```

Với kiểu này, **không cài thêm service-token interceptor có khả năng ghi đè header trên cùng client**. Tham số method là nguồn context minh bạch, dễ kiểm thử và không phụ thuộc thread-local state.

Nếu bắt buộc lấy token qua Spring Security context trong interceptor, cần bảo đảm request thực hiện trên thread có security context hợp lệ và context propagation được cấu hình đúng khi qua thread pool, async task hoặc virtual threads. Không giả định `ThreadLocal` luôn sẵn ở mọi đường thực thi.

## 5. Thêm correlation ID và metadata request

Một interceptor chung có thể thêm metadata an toàn:

```java
import feign.RequestInterceptor;
import org.springframework.http.HttpHeaders;

public final class ClientIdentityInterceptor
        implements RequestInterceptor {

    @Override
    public void apply(feign.RequestTemplate template) {
        template.header("X-Client-Name", "order-service");
    }
}
```

Với correlation ID, phải xác định ID được cấp ở ingress và truyền qua các request. Nếu không có ID, có thể tạo ID mới theo request, nhưng cách đó không thay cho W3C Trace Context hoặc hệ thống tracing dùng chung.

Ví dụ một interceptor lấy ID từ abstraction:

```java
public interface CorrelationContext {
    String currentCorrelationId();
}

public final class CorrelationInterceptor
        implements RequestInterceptor {

    private final CorrelationContext context;

    public CorrelationInterceptor(CorrelationContext context) {
        this.context = context;
    }

    @Override
    public void apply(feign.RequestTemplate template) {
        String correlationId = context.currentCorrelationId();
        if (correlationId != null && !correlationId.isBlank()) {
            template.header("X-Correlation-Id", correlationId);
        }
    }
}
```

`CorrelationContext` phải có cách truyền context đúng mô hình thực thi; một bean singleton chứa field mutable `currentId` không an toàn. Nếu hệ thống đã dùng Micrometer Tracing/OpenTelemetry, ưu tiên propagation chuẩn tương ứng thay vì tự thêm header cạnh tranh với interceptor tracing.

### Không sửa những header transport không thuộc interceptor

Tránh tự đặt `Host`, `Content-Length`, `Transfer-Encoding` hoặc các hop-by-hop headers trong interceptor trừ khi có lý do rất đặc biệt và transport hỗ trợ. Những header đó thường do Feign/encoder/HTTP client tính theo bytes thực gửi, đặc biệt với body nén hoặc streaming.

Không sao chép `Authorization` và `Cookie` của request inbound sang mọi service outbound; phải có quy tắc ủy quyền, audience, scope và data classification rõ ràng.

## 6. Nhiều Feign client: tách named configuration theo đối tác

Đây là cấu trúc gợi ý:

```text
example.order
  OrderApplication.java
  service/
    OrderService.java
  integration/
    inventory/
      InventoryFeignClient.java
      InventoryGateway.java
    payment/
      PaymentFeignClient.java
      PaymentGateway.java

example.feignconfig
  inventory/
    InventoryFeignConfiguration.java
  payment/
    PaymentFeignConfiguration.java
```

Nếu `OrderApplication` nằm trong `example.order` và dùng component scan mặc định, các package `example.feignconfig.*` không nằm dưới scan gốc, nên có thể được tham chiếu riêng bởi `@FeignClient(configuration=...)` mà không bị tự động tạo như bean global.

Một interface Payment:

```java
package example.order.integration.payment;

import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;

@FeignClient(
        name = "paymentClient",
        url = "${integration.payment.base-url}",
        configuration = PaymentFeignConfiguration.class
)
public interface PaymentFeignClient {

    @PostMapping(
            value = "/v1/payments",
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE)
    PaymentResponse create(
            @RequestBody PaymentRequest request,
            @RequestHeader("Idempotency-Key") String idempotencyKey);
}
```

DTO:

```java
public record PaymentRequest(String orderId, long amountMinor) {}

public record PaymentResponse(String paymentId, String state) {}
```

Cấu hình Payment có thể **không chứa** Inventory interceptor, mà chỉ có request metadata dành cho Payment:

```java
package example.feignconfig.payment;

import feign.RequestInterceptor;
import org.springframework.context.annotation.Bean;

public class PaymentFeignConfiguration {

    @Bean
    RequestInterceptor paymentSourceHeader() {
        return template -> template.header(
                "X-Payment-Caller", "order-service");
    }
}
```

Nếu Payment cần mTLS và token service riêng, cấu hình phải đặt ở Payment HTTP client/transport và token provider đúng audience. Không lấy token Inventory để tái sử dụng chỉ vì cả hai đều gửi header `Authorization`.

### name và contextId khác nhau thế nào?

Thông thường `@FeignClient(name="inventoryClient")` đủ để phân biệt named client. Khi có **nhiều interface tới cùng một service name** nhưng cần cấu hình khác nhau, sử dụng `contextId` để tránh xung đột tên cấu hình/bean:

```java
@FeignClient(
        name = "inventory-service",
        contextId = "inventoryReadClient",
        configuration = InventoryReadFeignConfiguration.class)
public interface InventoryReadClient {
    // ...
}

@FeignClient(
        name = "inventory-service",
        contextId = "inventoryAdminClient",
        configuration = InventoryAdminFeignConfiguration.class)
public interface InventoryAdminClient {
    // ...
}
```

Ở ví dụ này, nếu không khai `url`, hai client có thể dùng service name cho việc resolve/load balancing **chỉ khi Spring Cloud LoadBalancer/discovery được cấu hình phù hợp**. Không mặc định có service discovery chỉ vì có `@FeignClient`.

Việc ánh xạ key cấu hình properties theo client name/contextId phải được kiểm tra trong phiên bản Spring Cloud đang dùng, đặc biệt khi nhiều client cùng một `name`. Với client đơn giản có `name` duy nhất, dùng cùng tên trong property là rõ ràng nhất.

## 7. Khai báo timeout, logger và RequestInterceptor qua properties

Spring Cloud OpenFeign 4.x có hệ cấu hình `spring.cloud.openfeign.client.config` để đặt các chính sách theo tên client.

Ví dụ `application.yml`:

```yaml
integration:
  inventory:
    base-url: https://inventory.example.com
  payment:
    base-url: https://payments.example.com

spring:
  cloud:
    openfeign:
      client:
        config:
          default:
            connectTimeout: 1000
            readTimeout: 2500
            loggerLevel: none
          inventoryClient:
            connectTimeout: 500
            readTimeout: 1200
            loggerLevel: basic
          paymentClient:
            connectTimeout: 800
            readTimeout: 2000
            loggerLevel: none
```

Ở đây:

- `default` áp dụng policy mặc định cho các Feign client phù hợp.
- `inventoryClient` và `paymentClient` gắn với `name` của hai interface đã khai.
- `connectTimeout` và `readTimeout` ở ví dụ là **mili giây** trong cấu hình OpenFeign client (không phải `Duration` dạng chuỗi của Spring Boot properties khác).
- `loggerLevel` điều khiển mức dữ liệu Feign có thể ghi log, nhưng **log thực tế còn phụ thuộc logging configuration** cho interface/client.
- Các giá trị là minh họa, phải được chọn từ SLA, downstream latency, network path và deadline toàn nghiệp vụ.
- `readTimeout` không đồng nghĩa với deadline cho toàn bộ luồng nghiệp vụ gồm nhiều request và retry; connect timeout chỉ áp dụng khi thiết lập kết nối theo transport thực tế.

Ngoài hai timeout, properties per client còn có thể cấu hình những thành phần như `decoder`, `encoder`, `contract`, `retryer`, `errorDecoder`, `requestInterceptors`, `defaultRequestHeaders`, `defaultQueryParameters`, `queryMapEncoder` và `capabilities` theo phiên bản tương ứng.

Ví dụ chỉ dùng header mặc định, không cần interceptor tự viết:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            defaultRequestHeaders:
              X-Client-Name: order-service
              Accept: application/json
```

**Khi nào chọn properties, khi nào chọn interceptor?**

| Nhu cầu | Cách phù hợp |
|---|---|
| Header cố định, không bí mật | `defaultRequestHeaders` hoặc interceptor đơn giản |
| Bearer token có refresh | `RequestInterceptor` + thread-safe token provider |
| Token theo user từng method | `@RequestHeader` argument, tránh shared mutable state |
| Timeout per client | `spring.cloud.openfeign.client.config.<name>.*` hoặc cấu hình `Request.Options` |
| Codec/decoder đặc thù | Feign configuration riêng và test response |
| HTTP status → domain error | `ErrorDecoder`/adapter riêng |
| Mở TCP, TLS, proxy, pooling | HTTP client transport/connection manager |
| Retry có idempotency | Policy riêng ở một tầng sở hữu rõ |

### Properties và @FeignClient(configuration=...) ai ưu tiên?

Spring Cloud OpenFeign hỗ trợ cả Java configuration beans và properties. Trong cấu hình mặc định của OpenFeign 4.x, **properties thường có quyền ưu tiên hơn configuration beans** cho các tùy chọn tương ứng. Có cờ để thay đổi quy tắc này:

```yaml
spring:
  cloud:
    openfeign:
      client:
        default-to-properties: true
```

Khi chọn `false`, Java configuration có thể được ưu tiên theo cơ chế của framework. Trước khi đổi cờ, xác định các client đang phụ thuộc vào precedence nào, bởi thay đổi toàn cục có thể gây biến động retry, codec hoặc timeout không mong muốn.

Điều quan trọng hơn thứ tự là **không khai một policy mâu thuẫn ở hai nơi** mà không có test. Ví dụ đặt `readTimeout=1200` trong properties nhưng lại khai `Request.Options` ở client configuration với giá trị khác, rồi mặc định một trong hai chắc chắn được chọn.

### requestInterceptors qua YAML

Spring Cloud OpenFeign hỗ trợ danh sách tên class interceptor trong cấu hình, tùy phiên bản và cơ chế khởi tạo bean:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            requestInterceptors:
              - example.integration.feign.ClientIdentityInterceptor
```

Chỉ nên dùng cách này khi class có thể được khởi tạo và dependency được cung cấp đúng cơ chế. Với interceptor có token provider được inject, **cấu hình qua @Bean trong per-client configuration** thường rõ ràng và dễ test hơn việc cung cấp tên class không có constructor phù hợp.

Không khai cùng interceptor ở parent context, client configuration và YAML nếu không cần: có thể dẫn tới áp dụng nhiều lần, ghi đè header hoặc thứ tự khó dự đoán.

## 8. Bean scope và thứ tự interceptor: những điều dễ gây lỗi

### 8.1. RequestInterceptor trong parent context có thể ảnh hưởng mọi Feign client

Ví dụ một `@Component`:

```java
@Component
public class GlobalAuthInterceptor implements RequestInterceptor {
    @Override
    public void apply(RequestTemplate template) {
        template.header("Authorization", "Bearer shared-token");
    }
}
```

Nếu bean này được đặt ở parent application context, OpenFeign có thể thu thập nó cho nhiều named clients. Điều đó chỉ đúng nếu **toàn bộ các client thật sự dùng cùng credential và audience**, điều hiếm khi an toàn trong hệ tích hợp nhiều đối tác.

Khi cần interceptor chung, chỉ đặt các metadata vô hại như client identity hoặc correlation theo chính sách chung; các header nhạy cảm thường phải per-client/per-request.

### 8.2. Không phụ thuộc thứ tự khi interceptor xung đột

Giả sử có hai interceptor:

```text
Interceptor A: Authorization = Bearer inventory-token
Interceptor B: Authorization = Bearer payment-token
```

Nếu chúng cùng áp dụng cho một client, kết quả có thể là header bị ghi đè, trùng nhiều giá trị hoặc thay đổi theo cách Feign xử lý template. Đừng coi đây là bài toán chỉ cần thêm `@Order` cho một bean.

**Thiết kế đúng:** một client có **một chính sách sở hữu Authorization** rõ ràng. Chỉ dùng order khi có dependency có chủ đích giữa các interceptor và đã xác nhận framework thực sự áp dụng thứ tự mong muốn.

### 8.3. Không tạo RequestInterceptor có state theo request

Một RequestInterceptor là thành phần cấu hình, thường dùng lại giữa nhiều HTTP calls. Nếu cần một header khác nhau theo mỗi người dùng, method argument hoặc context propagation an toàn là lựa chọn đúng hơn field mutable trên interceptor.

Bất cứ cấu hình bean nào phụ thuộc vào `ThreadLocal`, security context hoặc RequestContextHolder cần kiểm thử với:

- Servlet request thread.
- Async executor và task scheduler.
- Virtual threads (Java 21), nếu ứng dụng bật.
- Retry và callback ở luồng khác.
- Lời gọi trong background job không có inbound HTTP request.

Nếu context không tồn tại, phải xử lý có kiểm soát, không tự dùng token của request trước.

## 9. Cấu hình retry, timeout và HTTP client không thuộc RequestInterceptor

Một Feign client tin cậy cần giới hạn tài nguyên nhưng phải đặt cấu hình ở đúng tầng.

### 9.1. Retry mặc định Spring Cloud OpenFeign khác Feign thuần

Feign core có chiến lược retry nhất định cho một số lỗi I/O/transient, nhưng Spring Cloud OpenFeign thường cấu hình **`Retryer.NEVER_RETRY`** mặc định, nghĩa là **không tự retry** chỉ vì Feign core từng có hành vi retry. Không coi một `RequestInterceptor` là dấu hiệu đã bật resilience.

Khi muốn retry:

- Xác định method và nghiệp vụ có được phép retry hay không.
- Chỉ retry loại lỗi cụ thể như `503`/`429` hoặc network failure tạm thời mà contract cho phép.
- Giới hạn attempts, backoff với jitter và tổng deadline.
- Tôn trọng `Retry-After` khi phù hợp.
- Không chồng nhiều tầng retry (Feign Retryer, resilience decorator, gateway, SDK) làm khuếch đại lưu lượng.

Với `POST /payments` bị timeout sau upload, upstream có thể đã thu tiền. Không retry với idempotency key mới hoặc tự động “thử lại cho chắc”; cần đối soát và hợp đồng idempotency.

### 9.2. connectTimeout và readTimeout theo client

Ví dụ Inventory được phép đọc response nhanh, Payment có yêu cầu khác:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            connectTimeout: 500
            readTimeout: 1200
          paymentClient:
            connectTimeout: 800
            readTimeout: 2000
```

Giới hạn này do Feign/transport áp dụng khi thực thi, không có nghĩa deadline toàn bộ use case được bảo vệ. Nếu Inventory gọi 3 lần với retry và backoff, tổng thời gian có thể vượt SLA ngay cả khi mỗi request tuân theo `readTimeout`.

Các timeout giai đoạn cần phân biệt:

| Giai đoạn | Cấu hình liên quan | Không được hiểu thành |
|---|---|---|
| Chờ connection từ pool | Pool acquisition/lease timeout của transport | Connect timeout TCP |
| Thiết lập connection mới | Feign connect timeout/transport option | Server processing timeout |
| Chờ dữ liệu response | Feign read timeout/transport option | Deadline toàn nghiệp vụ |
| Nhiều call/retry/backoff | Deadline của use case | Tự có nhờ Feign client proxy |

### 9.3. Pool, TLS, proxy và HTTP compression

OpenFeign là declarative facade. Kết nối và tài nguyên thực tế do HTTP client bên dưới quản lý; trong hệ Spring Cloud OpenFeign 4.x có thể sử dụng Apache HttpClient 5, OkHttp hoặc transport tương thích theo dependency/configuration.

Một số hệ dùng Apache HttpClient 5:

- Pool có giới hạn total/per-route, TTL, idle eviction và thời gian chờ lease.
- TLS trust store/mTLS phải đúng đối tác.
- Proxy và redirect policy cần được giới hạn.
- Compression request chỉ bật nếu upstream hỗ trợ `Content-Encoding` tương ứng.
- Không tự đặt `Content-Length` dựa vào body chưa nén; transport phải tính theo bytes thực.

**Không mặc định dùng Apache HC5 chỉ vì thêm starter OpenFeign.** Cần kiểm tra dependency thực tế và cấu hình kích hoạt client/connection manager của bản Spring Cloud đang dùng. Nếu thay transport, chạy lại test timeout, TLS, header và pooling.

## 10. RequestInterceptor khác ErrorDecoder, Logger và Capability

Một lỗi thiết kế hay gặp là cố làm mọi việc trong `RequestInterceptor`. Mỗi extension point có mục đích riêng:

| Extension point | Thời điểm chính | Nhiệm vụ |
|---|---|---|
| `RequestInterceptor` | Trước khi gửi request | Headers, query, metadata request |
| `Encoder` | Chuyển method body thành HTTP representation | JSON/form/multipart serialization |
| `Decoder` | Khi đọc response phù hợp | Bytes/body thành DTO |
| `ErrorDecoder` | Khi nhận non-success HTTP response theo Feign semantics | HTTP status thành exception |
| `Retryer` | Khi gặp lỗi retryable do Feign/policy báo | Quy tắc thử lại, cần giới hạn |
| `Logger.Level` | Khi Feign có bật logging thích hợp | Mức thông tin request/response được log |
| `Capability`/observation | Trang bị client với khả năng bổ sung | Metrics/tracing theo integration |

### Ví dụ ErrorDecoder chỉ cho Inventory

```java
import feign.Response;
import feign.codec.ErrorDecoder;

public final class InventoryErrorDecoder implements ErrorDecoder {
    private final ErrorDecoder defaultDecoder = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        if (response.status() == 404) {
            return new InventoryNotFoundException(
                    "Inventory resource not found");
        }
        return defaultDecoder.decode(methodKey, response);
    }
}
```

Đăng ký chỉ trong Inventory configuration:

```java
@Bean
ErrorDecoder inventoryErrorDecoder() {
    return new InventoryErrorDecoder();
}
```

`InventoryNotFoundException` là exception ứng dụng định nghĩa. **Không áp dụng chung quy tắc 404 này cho Payment client**: ở Inventory, 404 có thể là SKU không tồn tại; ở Payment, 404 có thể là sai route hoặc không có giao dịch cần đối soát.

`ErrorDecoder` chỉ xử lý response HTTP lỗi theo cơ chế Feign; nó không sửa DNS/TLS, không biến timeout thành HTTP 504, và không bảo đảm response 2xx là đúng schema. Body lỗi có thể là HTML từ gateway, JSON Problem Details hoặc rỗng; nếu cần parse, giới hạn số bytes và không để parser error che mất HTTP status gốc.

### Logging level và dữ liệu nhạy cảm

Feign logging có các mức như `NONE`, `BASIC`, `HEADERS`, `FULL`. Ví dụ:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          inventoryClient:
            loggerLevel: basic

logging:
  level:
    example.integration.inventory.InventoryFeignClient: DEBUG
```

`BASIC` tập trung request method/URL/status/thời lượng; `HEADERS` và `FULL` có thể ghi thông tin nhạy cảm. Không bật logging header/body trong production nếu không có cơ chế che token, cookie, số thẻ, dữ liệu cá nhân và hạn chế truy cập log. Cấu hình Feign level và logger framework phải được xem xét đồng thời.

## 11. RequestInterceptor không thay thế xác thực server và idempotency

Giả sử Payment API yêu cầu:

```http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Authorization: Bearer <payment-service-token>
Idempotency-Key: order-901

{"orderId":"901","amountMinor":125000}
```

Một thiết kế phù hợp:

- Authentication: interceptor Payment riêng lấy token audience **payments** từ provider an toàn, hoặc dùng method header khi token do caller sở hữu.
- Idempotency key: method argument gắn với **ý định thanh toán**, không phải random UUID mỗi lần gọi.
- DTO: encoder JSON theo contract.
- TLS/mTLS: cấu hình trong HTTP transport của Payment client.
- Timeout: chính sách connect/read và deadline nghiệp vụ.
- Error decoder: ánh xạ status/Problem Details phù hợp.
- Retry: chỉ khi hợp đồng Payment bảo đảm cùng idempotency key không tạo giao dịch trùng.

Một ví dụ sai là interceptor:

```java
// SAI cho idempotency nếu retry tạo key mới.
template.header(
        "Idempotency-Key", java.util.UUID.randomUUID().toString());
```

Với `POST` timeout, retry tạo key khác có thể khiến upstream hiểu là **giao dịch mới**. Đúng hơn là `@RequestHeader("Idempotency-Key")` trên method, để service gọi truyền cùng khóa đã lưu cùng order.

Nếu upstream có `401` khi token hết hạn, không tự dùng interceptor gọi lại vô hạn từ trong `apply()`. Token provider có thể refresh theo policy với giới hạn/lock phù hợp, nhưng xử lý response và retry phải ở tầng hỗ trợ để tránh loop hoặc chết kết nối.

## 12. Quan sát và kiểm soát log theo từng client

Một hệ tích hợp tốt phải phân biệt lỗi của Inventory và Payment, không chỉ đếm số Feign calls chung.

| Dữ liệu quan sát | Ví dụ | Mục đích |
|---|---|---|
| Feign client name | `inventoryClient` | Cô lập upstream |
| Operation / method key | `InventoryFeignClient#getStock` | So sánh endpoint |
| URI template | `/v1/stock?sku={sku}` | Tránh cardinality cao |
| HTTP status | `429`/`503` nếu có | Phân biệt HTTP error |
| Failure kind | `DNS`, `CONNECT`, `READ_TIMEOUT`, `DECODE` | Chẩn đoán chính xác |
| Retry attempt count | `1`, `2` | Phát hiện retry amplification |
| Duration p95/p99 | Theo client/operation | Điều chỉnh timeout |
| Pool lease/pending | Theo transport | Phát hiện pool saturation |
| Downstream request ID | ID an toàn do đối tác cấp | Đối soát sự cố |

Trong các cấu hình Spring Cloud OpenFeign phù hợp, Micrometer/Observation capability có thể tự tích hợp khi dependency và observation registry sẵn có; việc tắt/bật có thể cấu hình theo client. Cần kiểm tra thực tế dependency và property version trước khi khẳng định metric nào được phát.

Tránh đưa raw URL chứa SKU/khách hàng hoặc token vào metric label. Token và payload nhạy cảm không được in từ RequestInterceptor.

**HTTP status 504 khác lỗi read timeout phía client.** Nếu gateway trả HTTP 504, hãy ghi status=504. Nếu client không nhận response mà timeout, ghi failure kind=TIMEOUT với status không có; không tự bịa status HTTP.

## 13. Kiểm thử RequestInterceptor độc lập

### 13.1. Unit test interceptor trên RequestTemplate

Có thể test riêng lớp `ServiceBearerInterceptor` bằng Feign `RequestTemplate`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import feign.RequestTemplate;
import java.util.Collection;
import org.junit.jupiter.api.Test;

class ServiceBearerInterceptorTest {

    @Test
    void addsCurrentServiceToken() {
        ServiceTokenProvider provider = () -> "test-abc";
        ServiceBearerInterceptor interceptor =
                new ServiceBearerInterceptor(provider);

        RequestTemplate template = new RequestTemplate();
        interceptor.apply(template);

        Collection<String> values =
                template.headers().get("Authorization");

        assertFalse(values == null || values.isEmpty());
        assertEquals("Bearer test-abc", values.iterator().next());
    }
}
```

Test này chứng minh interceptor thêm header theo provider. Nó **không chứng minh** interceptor được Spring gắn cho đúng named client, không chứng minh các client khác không nhận nó và không xác minh TLS/pool/timeout. Cần integration test cho những điều đó.

### 13.2. Test token refresh và concurrent requests

Tạo một token provider test thread-safe trả token A ở một pha và token B sau khi được cập nhật có kiểm soát. Cho nhiều thread gọi client và kiểm tra mỗi request mang token do provider cho ở lần gọi đó, không xuất hiện token của request khác.

Không dùng một bean mutable `currentToken` rồi đặt từ nhiều thread để test “thành công ngẫu nhiên”. Đó chính là anti-pattern cần loại bỏ. Để phát hiện race, tạo test lặp với barrier/latch và ghi nhận headers ở mock HTTP server.

## 14. Integration test cô lập cấu hình giữa nhiều Feign client

Để chứng minh per-client configuration thực sự hoạt động, hãy dùng **hai HTTP mock server** ở hai địa chỉ khác nhau (hoặc một server có hai route nhưng kiểm tra rõ identity). Tạo Spring Boot test context với:

- `inventoryClient` có `InventoryFeignConfiguration`, base URL của mock Inventory.
- `paymentClient` có `PaymentFeignConfiguration`, base URL của mock Payment.
- Cấu hình timeout/status decoder riêng, không tạo bean interceptor đặc thù ở parent context.
- Bean token provider test cho service token khi cần.

Ma trận test quan trọng:

| Kịch bản | Request/response giả lập | Kết quả cần kiểm chứng |
|---|---|---|
| Inventory GET | GET /v1/stock | Có header Inventory token, không có Payment token |
| Payment POST | POST /v1/payments | Có Payment metadata, không có Inventory token |
| Hai request chạy song song | Caller A và B dùng token khác nhau | Không lẫn headers/token giữa request |
| Credential bị thiếu | Provider trả null/blank | Fail trước khi gửi; không dùng token cũ |
| Token refresh | Provider đổi token an toàn | Request sau lấy token mới, không mutate interceptor |
| Headers mặc định | `X-Client-Name` | Chỉ có các header được hợp đồng cho phép |
| Inventory HTTP 404 | Mock trả 404 | Chỉ Inventory map thành NotFound |
| Payment HTTP 404 | Mock trả 404 | Không bị map nhầm theo Inventory |
| 429 + Retry-After | Mock trả 429 | Retry policy giới hạn, không overload |
| HTTP 503 | Mock trả 503 | Feign error là HTTP status, không tự gán network failure |
| Connect failure | Host/port không nhận kết nối | Không có HTTP status, lỗi transport |
| Read timeout | Server accept request rồi trì hoãn response | Phân loại timeout, không gán HTTP 504 |
| POST timeout sau server xử lý | Mock lưu payment rồi giữ response | Không tạo giao dịch trùng khi retry |
| Logging DEBUG/BASIC | Gọi qua Feign | Không in Authorization/payload nhạy cảm |
| Pool saturation | Nhiều request giữ connection | Quan sát pending lease, giới hạn concurrency |
| URI special chars | SKU chứa `&`/`+`/`%` | Không double encode, không tạo query param sai |

### Test cấu hình bị leak từ parent context

Tạo một test Spring application context chỉ có hai client, sau đó:

1. Mock Inventory nhận request và kiểm tra `Authorization: Bearer inventory-test`.
2. Mock Payment nhận request và xác minh **không có** `Authorization: Bearer inventory-test`.
3. Thêm một request đồng thời qua cả hai.
4. Kiểm tra các header do interceptor chung tạo ra có thực sự được mong đợi trên cả hai client không.
5. Nếu Payment nhận Inventory token, xem lại component scanning, client configuration, property requestInterceptors và parent inheritance.

Đây là test bắt lỗi nguy hiểm mà unit test `RequestTemplate` của từng interceptor **không thể phát hiện**.

### Test giai đoạn timeout đúng nghĩa

Một server handler `Thread.sleep(...)` sau khi chấp nhận TCP **không kiểm tra connect timeout**. Nó kiểm tra server response chậm/read timeout. Với connect stall cần network proxy/fault injection có kiểm soát; với pool acquisition timeout cần giới hạn pool và giữ connection; với TLS mismatch cần test HTTPS/trust store. Không nên chỉ chạy một mock HTTP response rồi khẳng định cả hệ thống hoạt động đúng qua mạng bất thường.

## 15. Các tình huống dễ nhầm: global vs per-client configuration

### Trường hợp A: cùng một header không nhạy cảm cho mọi client

Nếu toàn bộ dịch vụ bên ngoài đều chấp nhận `X-Client-Name: order-service`, một interceptor chung hoặc default header policy chung có thể hợp lý. Cần đảm bảo không trùng lặp hoặc tạo header không được phép ở một số đối tác.

### Trường hợp B: Inventory token chỉ thuộc Inventory

Đặt `RequestInterceptor` trong `InventoryFeignConfiguration`, class ngoài component scan gốc, và gắn trực tiếp bằng `configuration=...`. Unit test hành vi interceptor, integration test chứng minh Payment không nhận token.

### Trường hợp C: hai client cùng name nhưng khác chính sách

Dùng `contextId` khác nhau và cấu hình tương ứng cho hai interface. Tránh trùng bean/configuration name, kiểm tra properties mapping và inheritance trong phiên bản đang dùng.

### Trường hợp D: Spring property vô tình ghi đè bean

Một developer chỉnh timeout `Request.Options` trong Java configuration nhưng `spring.cloud.openfeign.client.config.inventoryClient.readTimeout` vẫn có giá trị cũ. Với precedence mặc định ưu tiên properties, số đặt trong Java có thể không được dùng. Cần thống nhất source of truth hoặc cấu hình rõ `default-to-properties` và kiểm thử runtime.

### Trường hợp E: interceptor luôn có token, nhưng API vẫn trả 401

Token có thể sai audience, scope, chữ ký hoặc hết hạn. Sửa bằng kiểm tra OAuth2/token provider, clock skew, mTLS và header thực gửi đã được che dữ liệu. Đừng tự động gửi lại cùng credential nhiều lần chỉ vì interceptor có chạy.

## 16. So sánh OpenFeign với HTTP Interface, RestClient và WebClient

Trong Spring Framework 6.1, người học có thể gặp cả **Spring HTTP Interface** (`@HttpExchange`/`HttpServiceProxyFactory`) lẫn **Spring Cloud OpenFeign**. Hai cơ chế đều cho phép gọi HTTP qua Java interface, nhưng cấu hình khác nhau.

| Tiêu chí | Spring Cloud OpenFeign | Spring HTTP Interface |
|---|---|---|
| Khai báo client | `@FeignClient` + Spring MVC mapping annotations | `@HttpExchange`, `@GetExchange`, `@PostExchange` |
| Tạo proxy | Spring Cloud OpenFeign infrastructure khi bật `@EnableFeignClients` | `HttpServiceProxyFactory.createClient(...)` |
| Adapter/transport | Feign client, encoder/decoder, HTTP transport | `RestClientAdapter`, `WebClientAdapter` hoặc adapter khác |
| Thêm request metadata | `RequestInterceptor` | Request headers, `RestClient` interceptor hoặc `WebClient` filter |
| Per-client configuration | Named Feign client context, `configuration=...`, OpenFeign properties | Tạo/configure `RestClient`/`WebClient` riêng rồi build proxy |
| HTTP error mapping | `ErrorDecoder` | Underlying RestClient/WebClient status handling |
| Reactive model | Chủ yếu synchronous Feign client trong tích hợp Spring Cloud OpenFeign thông dụng | Có thể dùng `WebClientAdapter` trả `Mono`/`Flux` |
| Lifecycle/pooling | Transport bên dưới Feign | Transport bên dưới RestClient/WebClient |

Cả hai không tự bảo đảm timeout/retry/idempotency. Chọn công cụ phù hợp với hệ thống hiện tại, mức độ phụ thuộc Spring Cloud và mô hình đồng bộ/reactive cần có. Đừng cố đưa `RequestInterceptor` của Feign vào WebClient như thể đó là một `ExchangeFilterFunction`: API và lifecycle khác nhau.

## 17. Bài tập thiết kế: OrderService tích hợp ba đối tác

Một hệ thống đặt hàng có:

- **Inventory API:** GET kiểm tra số lượng, service token riêng, timeout ngắn.
- **Pricing API:** GET tính giá, API key riêng, cần giới hạn response size và validate schema.
- **Payment API:** POST thanh toán, mTLS/credential riêng, idempotency key, đối soát khi outcome chưa rõ.

Yêu cầu:

1. Mỗi đối tác có Feign client riêng với `name`, base URL và cấu hình rõ.
2. Inventory có RequestInterceptor lấy service token thread-safe; Payment không nhận token Inventory.
3. Pricing sử dụng header API key từ provider tương ứng, không nằm trong parent global interceptor nếu chỉ Pricing cần.
4. Payment nhận idempotency key từ service method argument, giữ nguyên qua mọi lần thử của cùng một giao dịch.
5. Timeout, pool và TLS được đặt ở HTTP transport theo SLA; deadline nghiệp vụ phải tính cả retry/backoff.
6. HTTP 4xx/5xx được phân loại bằng ErrorDecoder/adapter; lỗi decode DTO không bị biến thành “không có hàng”.
7. RequestInterceptor không lưu state mutable theo caller; token không xuất hiện trong log.
8. Test mỗi client qua HTTP mock server độc lập, cả các request đồng thời và mạng bất thường.

Sơ đồ cấu trúc:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PricingGateway"]
    A --> D["PaymentGateway"]
    B --> E["InventoryFeignClient"]
    C --> F["PricingFeignClient"]
    D --> G["PaymentFeignClient"]
    E --> H["Inventory config + token provider"]
    F --> I["Pricing config + API key"]
    G --> J["Payment config + idempotency"]
    H --> K["HTTP transport / timeout / pool"]
    I --> K
    J --> L["Payment transport / mTLS / pool"]
    K --> M["Inventory + Pricing APIs"]
    L --> N["Payment API"]
```

Trong code thật có thể dùng các pool riêng theo policy hoặc một transport pool được quản lý chung khi thích hợp; sơ đồ chỉ thể hiện ranh giới trách nhiệm, không bắt buộc một pool cho mỗi client. Cần cân bằng cách ly tài nguyên với chi phí quản lý connection.

## 18. Câu hỏi tự kiểm tra

1. `RequestInterceptor.apply(RequestTemplate)` chạy ở thời điểm nào so với gửi HTTP request?
2. Vì sao RequestInterceptor không phù hợp để giải mã response `404` hoặc xử lý HTTP `503`?
3. `@FeignClient(configuration=...)` giúp cô lập cấu hình theo client ra sao?
4. Vì sao đặt một configuration class đặc thù trong package bị `@ComponentScan` có thể làm interceptor áp dụng cả cho client khác?
5. `name` và `contextId` có vai trò gì khi có nhiều Feign client tới cùng một service?
6. Nếu token cần refresh, interceptor nên giữ token trong field mutable hay hỏi provider thread-safe theo request?
7. Với token theo user/tenant, khi nào `@RequestHeader("Authorization")` an toàn hơn một interceptor dùng ThreadLocal?
8. Vì sao dùng `volatile currentToken` vẫn có thể gây lẫn credential giữa hai thread?
9. `defaultRequestHeaders` khác `requestInterceptors` ở điểm nào?
10. Khi cấu hình trùng trong Java bean và YAML, property `default-to-properties` có vai trò gì?
11. Spring Cloud OpenFeign có retry mọi network error mặc định giống Feign core không?
12. Vì sao `readTimeout` không tương đương deadline của toàn bộ workflow đặt hàng?
13. Khi HTTP `504` xuất hiện, vì sao không được phân loại như local connect timeout?
14. Nếu Payment API trả `404`, tại sao không mặc định dùng cùng InventoryErrorDecoder?
15. Vì sao idempotency key không được tạo ngẫu nhiên trong interceptor cho mỗi attempt?
16. Những header nào thường không nên do interceptor tự đặt vì transport quản lý?
17. Khi bật logging `HEADERS` hoặc `FULL`, cần kiểm soát những loại dữ liệu nào?
18. Unit test `RequestTemplate` chứng minh điều gì và không chứng minh điều gì?
19. Làm sao kiểm thử xác nhận Inventory token không bị leak sang Payment Feign client?
20. Vì sao handler mock ngủ sau khi nhận request không phải test connect timeout?
21. `RequestInterceptor` của OpenFeign khác `ExchangeFilterFunction` của WebClient như thế nào?
22. Khi nào nên tách Feign client/transport theo đối tác thay vì dùng một global HTTP config?

## 19. Tài liệu tham khảo

- Spring Cloud OpenFeign Reference: [Spring Cloud OpenFeign](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html). Khi dùng Spring Boot 3.3, hãy đối chiếu tài liệu của nhánh Spring Cloud tương thích, thay vì mặc định mọi chi tiết ở bản mới nhất giống hệt.
- Spring Cloud project documentation: [Spring Cloud](https://spring.io/projects/spring-cloud), bao gồm release train và tương thích phiên bản Spring Boot.
- OpenFeign core: [OpenFeign project](https://github.com/OpenFeign/feign), giải thích `RequestInterceptor`, `RequestTemplate`, `ErrorDecoder`, `Retryer` và HTTP client transports.
- Spring Framework 6.1 Reference: [Spring HTTP Interface](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html#rest-http-interface), giúp so sánh `@HttpExchange` và OpenFeign.

Các liên kết được dùng làm điểm tra cứu API/khái niệm; cần kiểm tra version tương ứng trước khi áp dụng vào repository thực tế.

**Ghi nhớ:** `RequestInterceptor` của Spring Cloud OpenFeign sửa **request template trước khi gửi**, phù hợp để thêm header hoặc request metadata, **không** để xử lý response, retry, timeout hay connection pool. Với nhiều upstream, phải cô lập interceptor theo `@FeignClient(configuration=...)` và named client context, tránh để bean đặc thù lọt vào parent context qua component scan. Giữ interceptor stateless, token provider thread-safe, dùng method header cho dữ liệu theo từng user, và kiểm thử bằng nhiều client đồng thời. Timeout, TLS, error decoding, retry, idempotency và observability vẫn cần được cấu hình ở đúng tầng để HTTP client hoạt động tin cậy.
