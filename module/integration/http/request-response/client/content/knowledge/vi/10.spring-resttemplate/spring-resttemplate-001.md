# RestTemplate, RestTemplateBuilder và cấu hình từ Spring Boot

## 1. Mục tiêu và bối cảnh

Bài thuộc chương **Spring RestTemplate** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong ứng dụng tích hợp dịch vụ, HTTP client cần làm nhiều việc hơn gửi một yêu cầu GET: tạo URI đúng, truyền header và thông tin xác thực, chọn phương thức HTTP, đọc phản hồi, kiểm soát timeout, retry, kết nối, ghi nhận lỗi và kiểm thử khi mạng bất thường.

`RestTemplate` là API HTTP **đồng bộ (blocking)** thuộc Spring Framework; `RestTemplateBuilder` là công cụ của **Spring Boot** để xây dựng và tùy chỉnh `RestTemplate` một cách nhất quán. Hai thành phần này thường xuất hiện cùng nhau nhưng **không có cùng vai trò**.

Sau bài học, bạn có thể:

- Phân biệt `RestTemplate`, `RestOperations`, `RestTemplateBuilder` và các thành phần cấu hình do Spring Boot cung cấp.
- Tạo và inject `RestTemplate` như Spring bean, thay vì tạo client mới cho mỗi lần gọi.
- Đưa URI gốc, connect/read timeout, header, interceptor và các thiết lập theo từng đối tác vào cấu hình.
- Hiểu các giới hạn của timeout tại request factory và cách chuyển transport sang Apache HttpClient 5 khi cần connection pool.
- Phân biệt lỗi HTTP 4xx/5xx với lỗi I/O, đặt retry đúng tầng, quan sát và kiểm thử các tình huống mạng bất thường.
- Xác định khi nào nên tiếp tục dùng `RestTemplate`, khi nào nên cân nhắc `RestClient` hoặc `WebClient`.

**Phạm vi phiên bản:** Các ví dụ về `org.springframework.boot.web.client.RestTemplateBuilder` và phương thức `setConnectTimeout`/`setReadTimeout` viết cho **Spring Boot 3.x + Spring Framework 6.x + Java 17+**. Ở các phiên bản Spring Boot khác, package hoặc phương thức builder có thể thay đổi; cần đối chiếu API của đúng phiên bản mà dự án sử dụng. Các nguyên tắc về pool, deadline, lỗi và vòng đời không phụ thuộc vào ví dụ phiên bản này.

## 2. Phân biệt các thành phần

| Thành phần | Thuộc về | Công dụng |
|---|---|---|
| `RestTemplate` | Spring Framework (`spring-web`) | Thực hiện GET, POST, PUT, DELETE, exchange... qua API blocking. |
| `RestOperations` | Spring Framework | Interface mô tả các thao tác REST, hữu ích khi lập trình qua abstraction. |
| `RestTemplateBuilder` | Spring Boot | Cấu hình rồi tạo `RestTemplate` với timeout, request factory, converter, interceptor, customizer... |
| `RestTemplateCustomizer` | Spring Boot | Tùy chỉnh các `RestTemplate` được xây dựng từ builder do Boot cấu hình, ví dụ thêm interceptor/observation chung. |
| `ClientHttpRequestFactory` | Spring Framework | Adapter vận chuyển HTTP: kết nối, ghi request và nhận response qua implementation cụ thể. |
| `HttpMessageConverter` | Spring Framework | Chuyển Java object ↔ request/response body (JSON, text, byte array...). |
| `ResponseErrorHandler` | Spring Framework | Quy định thế nào là HTTP error và cách phản ứng với status. |
| `ClientHttpRequestInterceptor` | Spring Framework | Can thiệp vào outgoing request và incoming response để thêm header, trace hoặc logic vận hành. |

Luồng gọi thường gặp:

```mermaid
flowchart TD
    A[OrderService] --> B[PartnerGateway]
    B --> C[RestTemplate bean]
    C --> D[ClientHttpRequestFactory]
    D --> E[HTTP transport / pool]
    E --> F[API đối tác]
    F --> E
    E --> D
    D --> G[HttpMessageConverter / ErrorHandler]
    G --> C
    C --> B
```

**Hai việc cần phân biệt:**

1. `RestTemplateBuilder` tạo ra cấu hình và instance `RestTemplate`; **nó không gửi request thay cho RestTemplate**.
2. `RestTemplate` là facade HTTP ở mức Spring; việc có connection pool, hỗ trợ proxy, TLS hoặc timeout chi tiết phụ thuộc vào **`ClientHttpRequestFactory` và client vận chuyển thực tế**.

## 3. Spring Boot tự cấu hình điều gì?

Trong Spring Boot 3.x, khi ứng dụng có các dependency HTTP client Spring phù hợp và auto-configuration được bật, Boot thường cung cấp **`RestTemplateBuilder` đã áp dụng các tùy chỉnh của Boot**. Boot **không mặc định tạo một `RestTemplate` bean cho từng ứng dụng**: mỗi dịch vụ có upstream, credentials, timeout và chính sách riêng nên ứng dụng phải chủ động tạo những bean mình cần.

Ví dụ tối thiểu:

```java
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class HttpClientConfiguration {

    @Bean
    public RestTemplate partnerRestTemplate(RestTemplateBuilder builder) {
        return builder.build();
    }
}
```

Dùng qua dependency injection:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class PartnerHealthClient {
    private final RestTemplate restTemplate;

    public PartnerHealthClient(
            @Qualifier("partnerRestTemplate") RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public String ping() {
        return restTemplate.getForObject(
                "https://partner.example.com/health", String.class);
    }
}
```

Lúc này `RestTemplate` là bean được dùng lại, còn builder được dùng **ở giai đoạn cấu hình**. Tạo bean không có nghĩa nó đã sẵn connect timeout/read timeout phù hợp cho production; điều đó phải được thiết kế và kiểm tra.

### 3.1. Vì sao nên inject builder từ Spring Boot?

Hãy phân biệt:

```java
// Nên dùng bên trong Spring Boot application:
RestTemplate restTemplate = injectedBuilder.build();

// Bỏ qua các tùy chỉnh builder do Boot cung cấp:
RestTemplate unconfigured = new RestTemplate();
RestTemplate another = new RestTemplateBuilder().build();
```

`new RestTemplate()` vẫn là một API Spring hợp lệ. Tuy nhiên, hai cách tạo thủ công ở cuối **không đi qua builder đã được Boot cấu hình trong application context**, nên có thể bỏ qua các `RestTemplateCustomizer`, message converter hoặc observation được cấu hình qua Boot.

Các tùy chỉnh có phụ thuộc vào starter, actuator, Micrometer và phiên bản Spring Boot, vì vậy **đừng giả định chỉ cần thêm dependency là mọi template đều có tracing/metrics**. Hãy kiểm tra bean được inject và metric/span thực tế.

### 3.2. Builder và RestTemplate nên dùng như thế nào?

`RestTemplateBuilder` được thiết kế theo phong cách builder: mỗi lần áp dụng cấu hình tạo ra builder tương ứng để tiếp tục xây dựng template. Có thể tạo nhiều template cho các đối tác khác nhau từ một builder nền:

```java
@Bean
RestTemplate inventoryTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://inventory.example.com")
            .build();
}

@Bean
RestTemplate billingTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://billing.example.com")
            .build();
}
```

Hãy **hoàn tất cấu hình RestTemplate trước khi cho nhiều thread sử dụng**. Các method gọi HTTP có thể được sử dụng đồng thời trong một template dùng chung khi request factory và các thành phần phụ trợ được cấu hình phù hợp; không nên thêm/xóa message converter hay interceptor của bean trong lúc ứng dụng đang phục vụ request.

Nếu có nhiều bean cùng kiểu, sử dụng `@Qualifier` hoặc tên bean để tránh inject nhầm endpoint và vô tình gửi token của đối tác A tới B.

## 4. Cấu hình URI gốc và timeout bằng RestTemplateBuilder

Một dịch vụ gọi nhiều endpoint trên cùng một host có thể dùng `rootUri`, timeout và header chấp nhận JSON.

```java
import java.time.Duration;

import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class OrderClientConfiguration {

    @Bean
    public RestTemplate orderRestTemplate(RestTemplateBuilder builder) {
        return builder
                .rootUri("https://orders.example.com")
                .setConnectTimeout(Duration.ofSeconds(2))
                .setReadTimeout(Duration.ofSeconds(5))
                .defaultHeader("Accept", MediaType.APPLICATION_JSON_VALUE)
                .build();
    }
}
```

**Giải thích chính xác phạm vi:**

- `rootUri("https://orders.example.com")` áp dụng cho **mẫu URL dạng `String` bắt đầu bằng `/`**, chẳng hạn `"/orders/{id}"`. URI tuyệt đối hoặc overload nhận `URI` không tự được gắn root này.
- `setConnectTimeout(2s)` nhằm giới hạn giai đoạn thiết lập kết nối mới của request factory phù hợp. Kết nối keep-alive đã có có thể không cần giai đoạn connect nữa.
- `setReadTimeout(5s)` là giới hạn đọc/chờ dữ liệu theo semantics của transport cụ thể; **không nên hiểu là toàn bộ thao tác nghiệp vụ chắc chắn kết thúc trong 5 giây**.
- `defaultHeader("Accept", ...)` là yêu cầu biểu diễn response; `Content-Type` của body request và header Authorization cần được đặt theo chính sách request thực tế.

Với HTTP client đồng bộ, mỗi request thường chiếm một thread đang chờ I/O. Không thể “sửa” lỗi nghẽn hàng loạt chỉ bằng cách tăng thread pool; phải có concurrency limit, timeout hợp lý và connection pooling theo upstream.

### 4.1. Mức timeout phải được kiểm chứng

| Giới hạn | Mô tả | Điều không bảo đảm |
|---|---|---|
| Connect timeout | Thiết lập kết nối mạng mới | DNS, TLS, chờ connection từ pool, phản hồi, retry. |
| Read/response timeout | Chờ dữ liệu trên kết nối theo semantics transport | Deadline end-to-end, nhất là với stream đọc nhiều chunk hoặc nhiều attempt. |
| Connection lease timeout | Chờ lấy kết nối từ pool, nếu transport cung cấp | Không phải thời gian chờ server trả response. |
| Deadline nghiệp vụ | Tổng thời gian gọi, parse body và các lần retry | Không tự có khi chỉ gọi `setReadTimeout`. |

Ví dụ nghiệp vụ phải trả kết quả trong **3 giây**: nếu một attempt chờ pool 1 giây, kết nối 1 giây, nhận dữ liệu 2 giây, rồi retry, tổng thời gian có thể vượt 3 giây dù từng timeout riêng lẻ chưa bị vi phạm. Nên thiết kế deadline tổng ở tầng gateway/ứng dụng, giảm ngân sách từng attempt và ngừng retry khi hết thời gian.

## 5. Đưa cấu hình vào application.yml bằng @ConfigurationProperties

Ghi URL/timeout cứng trong Java khiến khó điều chỉnh theo dev/test/prod. Spring Boot có **externalized configuration** để đọc giá trị từ `application.yml`, environment và cấu hình triển khai khác.

```yaml
integration:
  partner-orders:
    base-url: https://orders.example.com
    connect-timeout: 2s
    read-timeout: 5s
```

Khai báo object cấu hình:

```java
import java.net.URI;
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.partner-orders")
public record PartnerOrdersProperties(
        URI baseUrl,
        Duration connectTimeout,
        Duration readTimeout
) {}
```

Đưa vào Spring bean:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PartnerOrdersProperties.class)
public class PartnerOrdersConfiguration {

    @Bean
    RestTemplate partnerOrdersRestTemplate(
            RestTemplateBuilder builder,
            PartnerOrdersProperties config) {

        if (!"https".equalsIgnoreCase(config.baseUrl().getScheme())) {
            throw new IllegalArgumentException(
                    "partner-orders base-url must use HTTPS");
        }

        return builder
                .rootUri(config.baseUrl().toString())
                .setConnectTimeout(config.connectTimeout())
                .setReadTimeout(config.readTimeout())
                .build();
    }
}
```

Trong một project thực tế, nên có thêm **validation**: base URL không rỗng, host nằm trong allowlist, Duration dương, timeout trong khoảng được phép, và tên tham số cần thiết đều tồn tại. Các giá trị `2s` và `5s` là ví dụ học tập, không phải mức khuyến nghị cố định cho mọi upstream.

**Lưu ý:** Đặt một property tùy ý trong `application.yml` **không tự tác động đến RestTemplate**. Chỉ khi property được bind vào config và sử dụng khi tạo bean (hoặc được hỗ trợ qua cơ chế auto-configuration cụ thể của phiên bản đang chạy) thì giá trị đó mới được áp dụng.

### 5.1. Phân biệt cấu hình dùng chung và riêng cho từng đối tác

Cấu hình dùng chung nên dành cho những chính sách hệ thống thực sự giống nhau, ví dụ chuẩn trace header hoặc sanitizer. URL, authentication, timeout, bulkhead và chính sách proxy thường nên tách theo upstream.

Nếu partner A chậm trong khi partner B là hệ thống thanh toán nhạy thời gian, việc dùng một pool/timeout chung không được cân nhắc có thể gây starvation và làm hỏng SLO của partner B. Tách bean và pool khi đặc tính kết nối hoặc bảo mật khác nhau; tránh dùng một `RestTemplate` với base URL hay token mutable đổi qua lại giữa các request.

## 6. Gửi yêu cầu bằng RestTemplate và xử lý response

`RestTemplate` cung cấp nhiều cách gọi khác nhau. Chọn theo lượng thông tin response cần giữ.

| Phương thức | Dùng khi |
|---|---|
| `getForObject(...)` | Chỉ cần body được convert sang Java object. |
| `getForEntity(...)` | Cần body cùng HTTP status và headers. |
| `postForObject(...)` / `postForEntity(...)` | POST với body và kiểu kết quả tương ứng. |
| `exchange(...)` | Cần tự kiểm soát method, header, request entity và `ResponseEntity<T>`. |
| `execute(...)` | Cần `RequestCallback` và `ResponseExtractor` để xử lý response ở mức thấp/streaming. |
| `delete(...)`, `put(...)` | Gọi nhanh method tương ứng khi không cần tùy biến nhiều. |

### 6.1. GET với header Authorization theo từng lần gọi

Ví dụ dùng bean đã cấu hình `rootUri`:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestTemplate;

import java.util.List;

@Component
public class PartnerOrderGateway {

    public record OrderDto(String id, String state) {}

    private final RestTemplate restTemplate;

    public PartnerOrderGateway(
            @Qualifier("partnerOrdersRestTemplate") RestTemplate template) {
        this.restTemplate = template;
    }

    public OrderDto findOrder(String id, String accessToken) {
        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(accessToken);

        HttpEntity<Void> entity = new HttpEntity<>(headers);

        ResponseEntity<OrderDto> response = restTemplate.exchange(
                "/orders/{id}",
                HttpMethod.GET,
                entity,
                OrderDto.class,
                id
        );

        return response.getBody();
    }
}
```

Ở đây `"/orders/{id}"` là template URI tương đối có dấu `/` đầu tiên, được nối với `rootUri` theo cơ chế template của Spring. Không tự nối chuỗi `"/orders/" + id` từ input chưa encode; nếu ID là dữ liệu người dùng, kiểm tra/encode URI template và quy tắc path segment phù hợp.

Không nên đặt một Bearer token toàn cục cho `RestTemplate` dùng chung nếu token thay đổi theo tenant/người dùng, vì có thể truyền nhầm credential giữa các luồng. Tạo header trong phạm vi request hoặc sử dụng provider rõ ràng theo đối tác.

### 6.2. POST có body JSON

`HttpMessageConverter` do Spring cấu hình có thể serialize record/object thành JSON khi môi trường có converter tương ứng (thường Jackson trong Spring Boot web starter).

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

public record CreateOrder(String sku, int quantity) {}
public record CreatedOrder(String id, String status) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setBearerAuth(accessToken);
headers.set("Idempotency-Key", idempotencyKey);

HttpEntity<CreateOrder> entity = new HttpEntity<>(
        new CreateOrder("SKU-123", 2), headers);

ResponseEntity<CreatedOrder> response = restTemplate.exchange(
        "/orders",
        HttpMethod.POST,
        entity,
        CreatedOrder.class
);

CreatedOrder created = response.getBody();
```

Đối với POST có tác dụng phụ, nếu mạng ngắt sau khi server đã xử lý, **không biết chắc request có thành công hay chưa**. Một `Idempotency-Key` chỉ giúp tránh trùng lặp khi **server có hợp đồng hỗ trợ và thực thi khóa đó**. Không retry POST mù quáng chỉ vì `ResourceAccessException`.

## 7. HTTP status, lỗi transport và ngoại lệ của RestTemplate

Theo cấu hình mặc định, `RestTemplate` sử dụng error handler để phát hiện các HTTP status lỗi. Điều này khác với gọi `JDK HttpClient.send()` hoặc Apache transport trực tiếp, nơi một HTTP 404/503 vẫn là response để caller tự kiểm tra.

| Tình huống | Biểu hiện thường gặp với RestTemplate mặc định |
|---|---|
| HTTP 200/201 | Nhận `ResponseEntity<T>` hoặc body theo API đã gọi. |
| HTTP 204 No Content | Body có thể là `null`; không ép parse JSON khi không có dữ liệu. |
| HTTP 400–499 | Nhóm `HttpClientErrorException`; là response HTTP, không phải lỗi socket. |
| HTTP 500–599 | Nhóm `HttpServerErrorException`; có status/headers/body lỗi. |
| Connect refused, DNS failure, read timeout, TLS failure | Thường được wrap thành `ResourceAccessException` với nguyên nhân I/O ở chuỗi cause. |
| Lỗi convert body JSON | Có thể là `RestClientException` hoặc exception converter liên quan, khác lỗi status/transport. |

Cách bắt và ánh xạ hai nhóm lỗi:

```java
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.RestTemplate;

public final class SafePartnerClient {

    private final RestTemplate template;

    public SafePartnerClient(RestTemplate template) {
        this.template = template;
    }

    public String fetchStatus() {
        try {
            return template.getForObject("/status", String.class);
        } catch (RestClientResponseException e) {
            int httpStatus = e.getStatusCode().value();
            throw new PartnerHttpException(httpStatus, e);
        } catch (ResourceAccessException e) {
            throw new PartnerTransportException(e);
        }
    }

    public static final class PartnerHttpException
            extends RuntimeException {
        private final int status;
        PartnerHttpException(int status, Throwable cause) {
            super("Partner returned HTTP " + status, cause);
            this.status = status;
        }
        public int status() { return status; }
    }

    public static final class PartnerTransportException
            extends RuntimeException {
        PartnerTransportException(Throwable cause) {
            super("Cannot complete partner HTTP call", cause);
        }
    }
}
```

Hai ngoại lệ của ứng dụng ở ví dụ chỉ là minh họa. Trong code production, có thể thêm `upstream`, endpoint template, loại timeout và request ID vào metadata an toàn để phục vụ metric/trace.

**Không log nguyên văn `getResponseBodyAsString()`** hoặc Authorization header. Response lỗi có thể chứa thông tin cá nhân và secret. Giữ `cause` để phân loại lỗi DNS, TLS và timeout nhưng lọc dữ liệu nhạy cảm trước khi log.

### 7.1. Nếu HTTP 404 là một kết quả nghiệp vụ hợp lệ?

Có thể bắt `HttpClientErrorException.NotFound` tại gateway rồi trả `Optional.empty()`. Hoặc cấu hình `ResponseErrorHandler` tùy biến nếu một API có status semantics đặc biệt. Không nên tắt error handling cho tất cả các template chỉ để giải quyết một endpoint; làm vậy có thể khiến các call khác âm thầm coi HTTP 500 là thành công.

`RestTemplateBuilder.errorHandler(...)` cho phép cung cấp handler khi tạo template. Phải định nghĩa rõ status nào được coi là lỗi, và đảm bảo body/response vẫn được tiêu thụ, đóng phù hợp.

## 8. Tùy chỉnh RestTemplateBuilder và interceptor

Có hai cấp tùy biến: **từng bean** hoặc **chung cho các template do builder Boot tạo ra**.

### 8.1. Tùy chỉnh riêng đối tác bằng builder

```java
import org.springframework.http.HttpHeaders;

@Bean
RestTemplate auditPartnerTemplate(RestTemplateBuilder builder) {
    return builder
            .rootUri("https://audit.example.com")
            .defaultHeader(HttpHeaders.ACCEPT, "application/json")
            .additionalInterceptors((request, body, execution) -> {
                request.getHeaders().set("X-Client-Service",
                        "integration-http-client");
                return execution.execute(request, body);
            })
            .build();
}
```

`additionalInterceptors` bổ sung interceptor vào cấu hình. Interceptor có thể thêm trace/correlation ID, kiểm soát header hoặc ghi metric; tránh sửa URI sang host khác mà không kiểm soát bảo mật.

**Một interceptor không phải logger toàn bộ body.** Nếu đọc `ClientHttpResponse.getBody()` để log, downstream converter có thể không đọc lại được stream, hoặc tài nguyên bị giữ thêm. `BufferingClientHttpRequestFactory` có thể cho phép đọc lại trong một số trường hợp nhưng phải tránh buffer payload lớn/nhạy cảm.

### 8.2. Tùy chỉnh dùng chung bằng `RestTemplateCustomizer`

```java
import org.springframework.boot.web.client.RestTemplateCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;

@Configuration(proxyBeanMethods = false)
public class ClientIdentityCustomizerConfiguration {

    @Bean
    RestTemplateCustomizer addClientIdentity() {
        return template -> template.getInterceptors().add(
                (request, body, execution) -> {
                    request.getHeaders().set(
                            HttpHeaders.USER_AGENT, "integration-client/1.0");
                    return execution.execute(request, body);
                }
        );
    }
}
```

Khi Boot tự cấu hình `RestTemplateBuilder`, nó có thể áp dụng các bean `RestTemplateCustomizer` lên template được tạo qua builder đó. Trong ví dụ, User-Agent là giá trị hệ thống, không phải secret. Với access token, mTLS hay proxy riêng, dùng bean/config của đúng upstream thay vì một customizer chung không phân biệt đích.

**Thứ tự customizer có ý nghĩa.** Một customizer đặt request factory hoặc thay danh sách interceptor có thể làm thay đổi cấu hình đã tạo trước đó. Nếu nhiều customizer, cấu hình thứ tự rõ ràng và viết integration test xác minh bean cuối cùng.

### 8.3. Message converter và content negotiation

Spring dùng `HttpMessageConverter` để chuyển body thành Java object theo kiểu dữ liệu và media type. Cấu hình thường gặp:

- `StringHttpMessageConverter` cho text.
- `ByteArrayHttpMessageConverter` cho binary `byte[]`.
- `MappingJackson2HttpMessageConverter` cho JSON khi dependency phù hợp.
- Converter cho form/multipart theo cấu hình framework.

Không thay toàn bộ converters chỉ để thêm một converter và vô tình làm mất hỗ trợ JSON/form. Trên `RestTemplateBuilder`, tìm đúng API **bổ sung** converter cho phiên bản đang dùng, hoặc cấu hình có chủ đích trước khi build. Với response rất lớn, converter đọc body vào `String`/`byte[]` có thể tăng heap; cần stream qua `execute(...)`/`ResponseExtractor` và giới hạn bytes.

## 9. Chọn HTTP request factory: mặc định hay Apache HttpClient 5?

`RestTemplate` dựa vào `ClientHttpRequestFactory`. Một số lựa chọn:

| Request factory | Khi cần |
|---|---|
| `SimpleClientHttpRequestFactory` | Transport cơ bản dựa trên cơ chế networking truyền thống của JDK; ít khả năng quản lý pool chi tiết. |
| `JdkClientHttpRequestFactory` | Adapter tới `java.net.http.HttpClient` trên Spring Framework hỗ trợ. |
| `HttpComponentsClientHttpRequestFactory` | Adapter đồng bộ tới Apache HttpClient 5 Classic, tiện điều chỉnh connection pool, timeout chờ lease, proxy/TLS. |

**Không đoán factory đang dùng chỉ từ classpath.** Spring Boot có cơ chế phát hiện/chọn factory phụ thuộc dependency và phiên bản, đồng thời cấu hình ứng dụng có thể ghi đè. Với yêu cầu vận hành nghiêm ngặt, chọn tường minh và kiểm chứng qua integration test.

### 9.1. Ví dụ dùng Apache HttpClient 5 với Spring Boot

Dependency Maven cho Apache transport có tọa độ `org.apache.httpcomponents.client5:httpclient5`, nên dùng phiên bản do Spring Boot BOM quản lý. Ví dụ cấu hình:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class ApachePartnerConfiguration {

    @Bean(destroyMethod = "close")
    CloseableHttpClient partnerApacheClient() {
        var manager = PoolingHttpClientConnectionManagerBuilder.create()
                .setMaxConnTotal(100)
                .setMaxConnPerRoute(20)
                .setDefaultConnectionConfig(ConnectionConfig.custom()
                        .setConnectTimeout(Timeout.ofSeconds(2))
                        .build())
                .build();

        var requestConfig = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofSeconds(1))
                .setResponseTimeout(Timeout.ofSeconds(5))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(requestConfig)
                .disableAutomaticRetries()
                .disableRedirectHandling()
                .build();
    }

    @Bean
    RestTemplate pooledPartnerTemplate(
            RestTemplateBuilder builder,
            CloseableHttpClient partnerApacheClient) {
        return builder
                .rootUri("https://partner.example.com")
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                partnerApacheClient))
                .build();
    }
}
```

**Vòng đời và giới hạn:**

1. Apache `CloseableHttpClient` và pool được tạo **một lần** và đóng khi Spring application context dừng, không tạo mới theo từng request.
2. `setMaxConnTotal` và `setMaxConnPerRoute` giúp tránh việc một upstream chiếm không giới hạn connection; cần đo thực tế để chọn con số.
3. `connectionRequestTimeout` là giới hạn **chờ lấy connection từ pool**, khác connect và response timeout.
4. `disableAutomaticRetries()` minh họa cách dành chính sách retry cho một tầng duy nhất. Nếu muốn dùng Apache retry strategy, phải tính tổng số attempt thực sự và bảo đảm không bị retry kép từ Spring/Resilience4j.
5. `disableRedirectHandling()` giúp tránh chuyển token sang host khác ngoài chính sách cho phép.
6. Ví dụ giữ timeout ở **Apache `ConnectionConfig`/`RequestConfig`**. Nếu đồng thời đặt timeout trên `RestTemplateBuilder` hoặc factory, cần hiểu cách Spring hợp nhất/ghi đè cấu hình và kiểm chứng bằng test.

Nếu Spring Boot dùng các customizer quản lý observation, hãy **inject builder của Boot** như trong ví dụ. Chỉ truyền `new HttpComponentsClientHttpRequestFactory(...)` vào một `new RestTemplate()` thủ công có thể bỏ qua các tùy biến chung.

### 9.2. Khi nào không cần Apache?

Nếu tải thấp, gọi một vài API đơn giản, JDK/Spring factory được cấu hình đúng đã đáp ứng SLO thì không nhất thiết thêm một dependency transport. Tiêu chí đánh giá nên là khả năng kiểm soát pool/timeout/proxy, cách debug, mức tài nguyên và kiểm thử lỗi mạng; **không chọn chỉ dựa trên benchmark GET localhost đơn lẻ**.

## 10. Timeout, retry, hủy và giới hạn đồng thời

`RestTemplate` là blocking. Nếu đối tác chậm 10 giây và có 100 request đồng thời, ứng dụng có thể giữ nhiều thread đang chờ. Đặt một read timeout chỉ xử lý được một phần; hệ thống cần phân tầng các giới hạn:

```mermaid
flowchart LR
    A[Deadline nghiệp vụ] --> B[Giới hạn concurrency]
    B --> C[Retry budget / backoff]
    C --> D[RestTemplate]
    D --> E[Connection pool / lease timeout]
    E --> F[Connect / response timeout]
    F --> G[Upstream]
```

Một retry policy phù hợp có các thành phần:

- Retry **GET/HEAD** hoặc thao tác idempotent theo hợp đồng thực tế; với POST chỉ retry khi có cơ chế chống lặp phía server và body có thể phát lại an toàn.
- Chỉ retry lỗi tạm thời thuộc danh sách cho phép: chẳng hạn HTTP 429, 502, 503, 504 hoặc một số lỗi kết nối; lỗi chứng chỉ TLS, xác thực 403, dữ liệu yêu cầu sai thường không retry.
- Tổng `maxAttempts` **bao gồm lần đầu**; backoff có jitter và `Retry-After` nếu server gửi; dừng khi deadline không còn đủ.
- Không retry khi công việc đã bị hủy/interrupt. Với call blocking, khả năng hủy I/O phụ thuộc transport; không được cam kết rằng `Future.cancel(true)` luôn dừng socket ngay.
- Giới hạn số call đồng thời theo upstream/bulkhead; tăng pool không thay thế bảo vệ tài nguyên server.

**Ví dụ:** Deadline tổng 3 giây, server trả 503 kèm `Retry-After: 5`. Không nên chờ 5 giây rồi retry vì đã vượt deadline. HTTP 503 có status và headers; lỗi connect reset là nhánh `ResourceAccessException` với nguyên nhân I/O, nên chúng có điều kiện retry và metric khác nhau.

`RestTemplate` không cung cấp chính sách retry nghiệp vụ tự động cho mọi response theo một hợp đồng thống nhất. Nếu dùng Spring Retry hoặc Resilience4j, phải đặt ở ranh giới gateway, kiểm tra retry nội bộ transport và đếm tổng số attempt thực tế.

## 11. Streaming response và quản lý body lớn

`getForObject(..., byte[].class)` hoặc `getForObject(..., String.class)` có thể giữ cả body trong heap. Với file lớn, nên dùng `RestTemplate.execute` và `ResponseExtractor` để đọc theo chunk trong vòng đời response.

Ví dụ minh họa lưu tệp tạm:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import org.springframework.http.HttpMethod;

Path tmp = Files.createTempFile("partner-report-", ".part");
try {
    restTemplate.execute(
            "/reports/{id}",
            HttpMethod.GET,
            null,
            response -> {
                // DefaultResponseErrorHandler đã xử lý 4xx/5xx
                // trước khi gọi ResponseExtractor.
                long maxBytes = 20L * 1024 * 1024;
                long total = 0;
                byte[] buffer = new byte[8192];

                try (InputStream in = response.getBody();
                     OutputStream out = Files.newOutputStream(
                             tmp, StandardOpenOption.TRUNCATE_EXISTING)) {

                    int n;
                    while ((n = in.read(buffer)) != -1) {
                        if (n > maxBytes - total) {
                            throw new IOException("Report too large");
                        }
                        out.write(buffer, 0, n);
                        total += n;
                    }
                }
                return null;
            },
            reportId
    );

    Path published = Path.of("downloads", "report.bin");
    Files.createDirectories(published.getParent());
    Files.move(tmp, published); // Áp dụng policy xử lý file trùng tên.
} finally {
    Files.deleteIfExists(tmp);
}
```

Biến `restTemplate` và `reportId` được giả định đã có trong ứng dụng. Ví dụ dùng file tạm để tránh công bố tệp tải lỗi thành báo cáo hoàn chỉnh; với hệ thống thực, cần đường dẫn/filename an toàn, quota dung lượng đĩa, quyền truy cập, xử lý ghi đè và atomic move nếu yêu cầu.

**Điểm mấu chốt:** Đọc stream **bên trong `ResponseExtractor`**. Không lấy `response.getBody()` rồi trả stream ra ngoài để đọc sau khi `RestTemplate.execute` kết thúc, bởi response có thể đã được đóng. Nếu timeout xảy ra khi tải phần body lớn, phải dọn file tạm và ghi nhận việc tải chưa hoàn thành.

## 12. Bảo mật và quan sát trong Spring Boot

### 12.1. Xác thực và TLS

- Với token thay đổi theo người dùng/tenant, tạo header **theo request**; không để static token mutable trên `RestTemplate` dùng chung.
- URL/base URL do cấu hình đáng tin cậy kiểm soát; validate scheme/host allowlist để giảm SSRF và ngăn rò Authorization sang endpoint lạ.
- Bật xác thực chứng chỉ và hostname TLS theo chuẩn. Nếu cần mTLS hoặc truststore riêng, cấu hình transport tương ứng; **không dùng trust-all certificates** cho production.
- Cẩn thận redirect, proxy và cookie. Mọi chuyển hướng sang host mới có thể làm thay đổi chính sách gửi credentials.
- Khi log, che Authorization, Cookie, query string chứa bí mật, PII và body nhạy cảm.

### 12.2. Observability với Boot

Spring Boot có cơ chế tích hợp Micrometer/Observation khi dependency và cấu hình phù hợp. Builder do Boot cung cấp thường là điểm tích hợp các customizer cho RestTemplate. Tuy nhiên khả năng phát sinh metrics/traces **phải được kiểm chứng** theo phiên bản và starter đã cài.

Theo dõi tối thiểu:

| Chỉ số | Giá trị vận hành |
|---|---|
| `upstream`, method, route template, status | Tách lỗi theo đối tác; không dùng ID thực làm metric label có cardinality cao. |
| Latency p50/p95/p99 | Phát hiện đầu đuôi độ trễ chậm, phân biệt số liệu theo upstream. |
| `http_error` vs `transport_error` vs `timeout` | Không gộp 503 và lỗi kết nối thành một loại. |
| Pool leased/available/pending | Với Apache client, phát hiện chờ connection và thiếu tài nguyên. |
| Retry attempt / reason / deadline remaining | Phát hiện retry storm và request kéo dài vượt ngân sách. |
| Trace ID / correlation ID | Ghép outbound call với inbound request, log và span. |

Đừng bật wire log toàn bộ payload/headers nhạy cảm để điều tra lỗi production. Chỉ thu thập metadata cần thiết và giới hạn kích thước log.

## 13. Kiểm thử đúng tầng

Có hai dạng test bổ sung cho nhau:

1. **Mock ở tầng Spring:** `MockRestServiceServer` kiểm tra URI, header, method, JSON converter và error mapping của `RestTemplate`. Nó có thể thay request factory thực trong test, vì vậy **không chứng minh transport/connection pool/timeout Apache hoạt động**.
2. **HTTP local thật:** Dùng WireMock, MockWebServer hoặc `com.sun.net.httpserver.HttpServer`, gọi qua request factory thật để kiểm tra TCP, timeout, response chậm/ngắt, pool bão hòa và TLS/proxy khi cần.

Ví dụ dùng `MockRestServiceServer`:

```java
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class PartnerClientTest {

    @Test
    void getOrder_shouldDeserializeJson() {
        RestTemplate template = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(template).build();

        server.expect(requestTo("https://partner.example.com/orders/42"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withSuccess(
                        "{\"id\":\"42\",\"state\":\"PAID\"}",
                        MediaType.APPLICATION_JSON));

        String body = template.getForObject(
                "https://partner.example.com/orders/42", String.class);

        org.junit.jupiter.api.Assertions.assertTrue(body.contains("PAID"));
        server.verify();
    }
}
```

Đoạn test minh họa việc kỳ vọng URL/method và nhận body. Trong code thật, nên test trực tiếp bean đã được Boot build cùng converter, interceptor và error handler; không chỉ kiểm thử một `new RestTemplate()` không cùng cấu hình với production.

Một ma trận kiểm thử mạng hữu ích:

| Kịch bản | Cần xác minh |
|---|---|
| HTTP 200 JSON / 204 rỗng | Parse đúng, xử lý body null. |
| HTTP 400/404/429/503 có `Retry-After` | Map status đúng, retry có giới hạn và deadline. |
| Server chậm phản hồi headers hoặc đọc chunk rất chậm | Connect/read/response timeout thực tế và deadline tổng. |
| Server ngắt kết nối giữa body | Có lỗi transport, không công bố kết quả/file dở. |
| 50–200 request đồng thời tới cùng route | Pool pending/leased, queue, thread occupancy, p95/p99. |
| Một upstream chậm trong lúc upstream khác khỏe | Cô lập pool/bulkhead và không starvation. |
| TLS certificate không hợp lệ / proxy lỗi | Không tắt kiểm tra TLS, không retry vô hạn. |
| POST đã xử lý nhưng phản hồi mất | Không gửi giao dịch trùng nếu thiếu idempotency. |
| Shutdown khi đang gọi | Đóng client/pool có kiểm soát và giải phóng tài nguyên. |

## 14. Khi nào nên dùng RestTemplate, RestClient hoặc WebClient?

| Lựa chọn | Mô hình | Trường hợp nên cân nhắc |
|---|---|---|
| **`RestTemplate`** | Đồng bộ/blocking | Hệ thống đang dùng ổn định, adapter đồng bộ đơn giản, muốn tận dụng cấu hình/test sẵn có. |
| **`RestClient`** (Spring Framework 6.1+) | Đồng bộ/blocking, API fluent | Dự án mới hoặc module mới muốn API đọc dễ hơn, vẫn dùng request factory và mô hình blocking. |
| **`WebClient`** (Spring WebFlux) | Reactive/non-blocking tùy connector | Pipeline reactive, streaming và nhu cầu phối hợp backpressure/cancellation xuyên suốt. |

`RestTemplate` và `RestClient` đều có thể dùng `ClientHttpRequestFactory` như Apache HttpClient 5 Classic. `WebClient` dùng **`ClientHttpConnector`**, không gắn trực tiếp `HttpComponentsClientHttpRequestFactory`. Không coi việc chuyển từ `RestTemplate` sang `WebClient` là một thay đổi cú pháp đơn thuần: mô hình concurrency, lỗi, backpressure và kiểm thử cũng khác.

Với hệ thống có sẵn `RestTemplate`, không nhất thiết chuyển toàn bộ chỉ vì có API mới; trước hết cần đảm bảo timeout, auth, retry, pool, observability và lỗi được kiểm soát. Với code mới, `RestClient` thường đáng đánh giá khi vẫn muốn API đồng bộ.

## 15. Bài thực hành: cấu hình hai HTTP client từ Spring Boot

**Đề bài:** Ứng dụng Spring Boot gọi hai đối tác:

- **Inventory API:** GET JSON, timeout nghiệp vụ 2 giây, 50 request đồng thời.
- **Reporting API:** tải file tối đa 100 MiB, một request có thể kéo dài 30 giây, tối đa 5 download đồng thời.

Hãy thực hiện:

1. Khai báo `@ConfigurationProperties` riêng cho từng đối tác (base URL, timeout, giới hạn concurrency), bind từ `application.yml` và validate tham số.
2. Dùng `RestTemplateBuilder` được inject từ Boot tạo hai bean `RestTemplate`, đặt tên rõ ràng và inject bằng `@Qualifier`.
3. Dùng `exchange(...)` cho GET JSON với Bearer token theo từng request, kiểm tra `ResponseEntity` và xử lý body null.
4. Cho Inventory dùng Apache HttpClient 5 với pool per-route phù hợp; đo connection lease timeout bằng HTTP local server.
5. Cho Reporting đọc file bằng `execute(...)`/`ResponseExtractor`, đếm bytes, ghi file tạm rồi mới publish; dọn file tạm khi 503, timeout hoặc mất kết nối.
6. Thêm customizer chung để truyền correlation ID nhưng không ghi token; quan sát HTTP status, lỗi I/O, deadline và pool saturation.
7. Thử 100 GET cùng 5 download chậm; đo p95, số request chờ và đề xuất bulkhead/pool phù hợp. Tránh retry POST tạo side effect trong các test nếu chưa có idempotency.

**Tiêu chí hoàn thành:** Có bean đúng upstream, timeout được đo qua network test, không mất token/PII, lỗi status và lỗi mạng được phân biệt, body/stream được quản lý an toàn và download chậm không chiếm hết tài nguyên phục vụ Inventory.

## 16. Những sai lầm dễ mắc và tổng kết

- **Cho rằng Spring Boot tự tạo sẵn RestTemplate bean:** Boot thường tạo `RestTemplateBuilder`, ứng dụng vẫn chủ động định nghĩa các template cần dùng.
- **Tự `new RestTemplate()` rồi mong Boot customizer/observation tự áp dụng:** Có thể bỏ qua cấu hình trong application context.
- **Cho rằng `setReadTimeout(5s)` là deadline nghiệp vụ 5 giây:** Bỏ sót chờ pool, nhiều lần đọc và retry.
- **Một RestTemplate dùng chung token mutable giữa tenant/đối tác:** Có nguy cơ lộ credential; cần header theo request.
- **Nghĩ mọi lỗi HTTP đều là IOException:** 4xx/5xx thường được Spring error handler phân loại riêng; transport error cần giữ nguyên cause.
- **Retry mọi POST sau timeout:** Có thể tạo tác dụng phụ trùng lặp khi server đã xử lý request.
- **Đọc file lớn thành `byte[]` không giới hạn:** Gây áp lực heap; chọn `execute` streaming và hạn mức bytes.
- **Chỉ test bằng mock server của Spring:** Không xác minh pool/timeout/TLS thật.
- **Dùng request factory Classic cho WebClient:** Sai loại connector và mô hình xử lý.

`RestTemplateBuilder` giúp ứng dụng Spring Boot **tạo `RestTemplate` nhất quán, có cấu hình và được quản lý vòng đời**. Độ tin cậy của một HTTP client vẫn phụ thuộc vào cách tổ chức bean theo upstream, request factory, deadline, retry, xác thực, quản lý response và kiểm thử mạng thực tế.

**Câu hỏi tự kiểm tra:** Khi thêm một `RestTemplateCustomizer`, template nào thực sự nhận được tùy chỉnh? Vì sao `rootUri` không áp dụng cho mọi đối số kiểu `URI`? Vì sao một request bị timeout không chứng minh POST chưa được server xử lý? Làm thế nào kiểm chứng rằng pool Apache và connection lease timeout đang được dùng thật?
