# RestClient.Builder và cấu hình được Spring Boot quản lý

Khi tích hợp API của đối tác, ứng dụng thường có nhiều HTTP client: một client đọc danh mục sản phẩm, một client tạo đơn hàng, một client gọi dịch vụ thanh toán. Mỗi đối tác có base URL, cách xác thực, timeout, giới hạn tải và chính sách quan sát khác nhau. Nếu mỗi lớp tự gọi `RestClient.create()` rồi cấu hình tùy ý, ứng dụng dễ xuất hiện những lỗi khó tìm: client thiếu timeout, mất tracing, cấu hình TLS không đồng nhất hoặc vô tình gửi Bearer token của đối tác này sang đối tác khác.

**`RestClient.Builder` kết hợp với cấu hình do Spring Boot quản lý** giúp giải quyết vấn đề đó: Spring Boot cung cấp builder đã áp dụng các cấu hình phù hợp của ứng dụng; từng adapter nhận builder qua dependency injection, bổ sung thông tin riêng của đối tác và tạo `RestClient` dùng lâu dài. Cần hiểu ranh giới giữa phần Boot quản lý và phần ứng dụng phải tự quyết định để không ngộ nhận rằng builder sẽ tự động xử lý mọi lỗi mạng hoặc retry.

Bài thuộc chương **Spring RestClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Mục tiêu là thiết kế HTTP client tin cậy, từ URI, header, method và response đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử tình huống mạng bất thường. Ví dụ dùng Java và **Spring Framework 6.1+ / Spring Boot 3.2+** làm mốc API; các chi tiết auto-configuration, transport, SSL và property có thể thay đổi theo phiên bản Boot/JDK thực tế của dự án.

## 1. RestClient là gì, và Builder đứng ở đâu?

`RestClient` thuộc package `org.springframework.web.client`. Đây là HTTP client **đồng bộ (blocking)**, có API fluent:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .body(OrderDto.class);
```

Các bước được diễn đạt gần với một HTTP request: chọn method, URI, header, body, thực hiện và đọc response. Không nên nhầm `RestClient` với `WebClient` reactive: lời gọi lấy response qua `retrieve().body(...)` thông thường vẫn chặn luồng caller trong lúc I/O.

`RestClient.Builder` là **đối tượng cấu hình để tạo client**. Sau `build()`, đối tượng `RestClient` thành phẩm được dùng để thực hiện request. Các thành phần chính:

| Thành phần | Trách nhiệm |
| --- | --- |
| `RestClient.Builder` | Thiết lập base URL, default headers, request factory, interceptor, converters, status handlers, observation |
| `RestClient` | API fluent cho request thực tế; thường được tái sử dụng trong một adapter |
| `ClientHttpRequestFactory` | Transport thực thi HTTP: kết nối, TLS, proxy, timeout, pooling tùy implementation |
| `HttpMessageConverter` | Serialize request body và deserialize response body như JSON/text/bytes |
| `ClientHttpRequestInterceptor` | Tùy biến request, ví dụ thêm header động, correlation và quan sát có kiểm soát |
| `ResponseSpec` / `ResponseEntity<T>` | Truy xuất body, status, headers và xử lý lỗi |
| `RestClientCustomizer` của Spring Boot | Cơ chế áp dụng cấu hình chung cho builder do Boot cung cấp |

```mermaid
flowchart TD
    BOOT["Spring Boot auto-configuration"] --> BUILDER["RestClient.Builder được Boot cấu hình"]
    GLOBAL["RestClientCustomizer chung"] --> BUILDER
    BUILDER --> A["Builder + cấu hình Partner A"]
    BUILDER --> B["Builder + cấu hình Partner B"]
    A --> CA["RestClient A"]
    B --> CB["RestClient B"]
    CA --> TA["HTTP transport / pool / TLS"]
    CB --> TB["HTTP transport / pool / TLS"]
    TA --> PA["API A"]
    TB --> PB["API B"]
```

Sơ đồ biểu diễn các **builder độc lập hoặc được clone** khi cần, không phải hai client sửa chung một builder đồng thời. Cấu hình quan sát hoặc converter chung đến từ Boot/customizer; base URL, credential và chính sách riêng được áp dụng ở adapter phù hợp.

## 2. So sánh `RestClient.create`, `RestClient.builder` và builder được inject

Ba cách khởi tạo thường gặp:

```java
// 1. Tạo nhanh, dùng mặc định của Spring Framework:
RestClient client1 = RestClient.create();

// 2. Lấy builder thuần của Spring Framework:
RestClient client2 = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

// 3. Cách ưu tiên trong Spring Boot khi dùng DI:
@Bean
RestClient partnerRestClient(RestClient.Builder builder) {
    return builder
        .baseUrl("https://api.partner.example")
        .build();
}
```

Khai báo `@Bean` là đoạn trong lớp `@Configuration` có imports phù hợp. Khác biệt quan trọng:

- `RestClient.create()` thích hợp cho ví dụ nhỏ, nhưng không mặc nhiên nhận toàn bộ các customizer do Spring Boot cung cấp cho **builder được inject**.
- `RestClient.builder()` do Spring Framework tạo trực tiếp; nếu chạy trong ứng dụng Boot, nó có thể **bỏ qua cấu hình tự động** dành cho bean `RestClient.Builder` (chẳng hạn observation/customizer).
- `RestClient.Builder` do **Spring Boot inject** là điểm khởi đầu thuận tiện để dùng nhất quán các thiết lập được Boot quản lý, rồi bổ sung cấu hình theo đối tác.

Spring Boot thường tạo `RestClient.Builder` dạng **prototype** cho từng injection point, vì builder **mutable** và không nên bị nhiều thành phần cùng sửa cấu hình. Nếu cùng một instance builder được dùng để tạo nhiều client, nên dùng `clone()` hoặc tách điểm cấu hình, tránh hiện tượng base URL/default header của client A rò sang client B.

**Không suy diễn:** Boot cung cấp builder **không có nghĩa** mọi `RestClient` tạo ở bất kỳ đâu đều tự động có timeout, retry, mTLS hoặc quota. Chính sách transport và nghiệp vụ phải được cấu hình hoặc xác nhận trên phiên bản thực tế.

## 3. Spring Boot quản lý gì, ứng dụng phải quản lý gì?

| Chủ đề | Boot có thể hỗ trợ qua auto-config/customizer | Adapter vẫn phải quyết định |
| --- | --- | --- |
| Tạo builder | Cung cấp `RestClient.Builder` qua DI | Tên bean, số client và nơi sử dụng |
| HTTP transport | Chọn/tạo `ClientHttpRequestFactory` theo classpath/cấu hình phiên bản | Timeout, connection pool, proxy, giới hạn kết nối phù hợp SLA |
| Message converter | Đăng ký converter theo dependency/cấu hình Spring | Schema DTO, media type của endpoint, validation |
| Observability | Tích hợp observation/tracing khi dependency và cấu hình thích hợp | Route/tag an toàn, correlation, phân loại lỗi nghiệp vụ |
| SSL | Hỗ trợ cấu hình TLS và SSL bundles ở các phiên bản Boot phù hợp | CA tin cậy, mTLS, certificate rotation, ranh giới trust |
| Header mặc định | Customizer có thể áp dụng cấu hình chung | Authorization, per-partner API key, idempotency key, dữ liệu nhạy cảm |
| Retry | Có thể tích hợp thư viện/chính sách do ứng dụng khai báo | Idempotency của POST/PATCH, retry budget, đối soát sau timeout |
| Status/error | Spring cung cấp API `retrieve`, `onStatus`, `exchange` | Mapping `404`/`409`/`412`/`429`, body lỗi và quy tắc nghiệp vụ |

Việc Boot chọn request factory có thể phụ thuộc **Spring Boot version**, những HTTP client library đang có trong classpath và cấu hình của ứng dụng. Không nên ghi cứng giả định “Boot luôn dùng transport X”. Hãy xác nhận dependency tree, cấu hình có hiệu lực và kiểm thử bằng HTTP stub chạy trên transport thật.

## 4. Tạo client cho một đối tác bằng cấu hình externalized

Thực tế, base URL không nên được viết lặp trong nhiều lớp. Có thể dùng `@ConfigurationProperties` để bind cấu hình từ môi trường.

### 4.1. Ví dụ cấu hình ứng dụng

```yaml
integration:
  partner:
    base-url: https://api.partner.example
```

Trong deployment, giá trị `integration.partner.base-url` có thể được ghi đè bằng cấu hình của môi trường theo quy tắc Spring Boot. Không đưa Bearer token hoặc private key thẳng vào file cấu hình nguồn được commit lên repository.

### 4.2. Properties record và cấu hình bean

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "integration.partner")
public record PartnerApiProperties(URI baseUrl) {}
```

Spring Boot 3.x dùng Java 17 trở lên, vì vậy `record` là lựa chọn phù hợp. Để bắt lỗi cấu hình sớm, ứng dụng thực có thể dùng Jakarta Bean Validation cho trường `baseUrl` và kiểm tra scheme phải là `https`, host trong danh sách được phép.

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PartnerApiProperties.class)
public class PartnerHttpConfiguration {

    @Bean("partnerRestClient")
    RestClient partnerRestClient(
            RestClient.Builder builder,
            PartnerApiProperties properties) {

        return builder
            .baseUrl(properties.baseUrl().toString())
            .defaultHeader(
                HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
            .build();
    }
}
```

Ở đây:

1. Spring Boot inject **builder đã được quản lý** vào factory method của bean.
2. Bean `PartnerApiProperties` lấy base URL từ cấu hình, không phụ thuộc vào lệnh gọi đơn lẻ.
3. `defaultHeader(Accept, application/json)` là mặc định **riêng client này**; request cụ thể vẫn có thể chỉ định media type khác theo hợp đồng.
4. `build()` tạo `RestClient` tái sử dụng cho đối tác. Không cần tạo `RestClient` mới cho từng GET/POST.
5. Cấu hình chưa hứa timeout cụ thể: phải xác nhận/cấu hình request factory của runtime trước khi đưa vào production.

### 4.3. Inject client vào adapter

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public final class PartnerOrderGateway {
    private final RestClient client;

    public PartnerOrderGateway(
            @Qualifier("partnerRestClient") RestClient client) {
        this.client = client;
    }

    public OrderDto findById(String id) {
        OrderDto order = client.get()
            .uri("/v1/orders/{id}", id)
            .retrieve()
            .body(OrderDto.class);

        if (order == null) {
            throw new IllegalStateException(
                "Partner returned success without required body");
        }
        return order;
    }
}
```

`OrderDto` là DTO do ứng dụng định nghĩa theo hợp đồng API; một định nghĩa tối giản có thể là `record OrderDto(String id, String status) {}` khi JSON mapper hỗ trợ record. Việc map thành object thành công chưa đủ; cần kiểm tra giá trị field và bất biến nghiệp vụ.

**Ranh giới quan trọng:** builder được Spring Boot quản lý, còn `OrderDto`, xử lý `404`, timeout/retry, Authorization và kiểm tra dữ liệu từ đối tác vẫn thuộc thiết kế adapter.

## 5. Nhiều đối tác: cô lập base URL, header, credential

Trong cùng ứng dụng, có thể khai báo nhiều `RestClient`:

```java
@Bean("catalogRestClient")
RestClient catalogRestClient(RestClient.Builder builder) {
    return builder.baseUrl("https://catalog.partner.example")
        .defaultHeader("X-Client-App", "integration-catalog")
        .build();
}

@Bean("billingRestClient")
RestClient billingRestClient(RestClient.Builder builder) {
    return builder.baseUrl("https://billing.partner.example")
        .defaultHeader("X-Client-App", "integration-billing")
        .build();
}
```

Đây là đoạn đặt trong lớp `@Configuration` với các imports cần thiết. Khi builder được Boot cung cấp theo scope thông thường, hai injection point nhận các builder phù hợp. Nếu bạn lấy **cùng một instance builder** từ một helper và cấu hình cho cả hai, có thể tách bằng:

```java
RestClient catalog = baseBuilder.clone()
    .baseUrl("https://catalog.partner.example")
    .build();

RestClient billing = baseBuilder.clone()
    .baseUrl("https://billing.partner.example")
    .build();
```

`baseBuilder` là builder đã được ứng dụng tạo/nhận trước đó. `clone()` sao chép cấu hình tại thời điểm gọi để tiếp tục xây client khác, tránh thay đổi một builder dùng chung theo thứ tự khó đoán.

**Tuyệt đối không** đặt `Authorization: Bearer <token-của-billing>` trong một customizer toàn cục áp dụng cho cả hai client. API key, Bearer token, SSL client certificate và proxy của từng đối tác phải được giới hạn vào đúng origin/phạm vi được phép.

## 6. `RestClientCustomizer`: cấu hình dùng chung dưới sự quản lý của Boot

Spring Boot cung cấp giao diện `org.springframework.boot.web.client.RestClientCustomizer` trong các phiên bản Boot 3.x phù hợp. Customizer được dùng để bổ sung một chính sách chung cho **builder do Boot quản lý**, ví dụ một `User-Agent` nhận diện ứng dụng hoặc một interceptor quan sát đã được phê duyệt.

```java
import org.springframework.boot.web.client.RestClientCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;

@Configuration(proxyBeanMethods = false)
public class CommonRestClientConfiguration {

    @Bean
    RestClientCustomizer appUserAgent() {
        return builder -> builder.defaultHeader(
            HttpHeaders.USER_AGENT, "integration-service/1.0");
    }
}
```

**Chọn nội dung customizer theo phạm vi áp dụng:**

| Nên cấu hình chung | Không nên cấu hình chung |
| --- | --- |
| User-Agent của ứng dụng nếu đối tác chấp nhận | Bearer token của một đối tác |
| Header correlation không nhạy cảm, nếu đã kiểm chứng | API key, cookie hoặc private credential |
| Observation/tracing nhất quán | Base URL của một endpoint đặc thù |
| Các converter/codec cần trên nhiều adapter | `Content-Type` cố định cho mọi loại body |
| Chính sách giới hạn hoặc an toàn được áp dụng rộng rãi | SSL truststore/client keystore dùng riêng cho một đối tác |

**Cẩn thận thứ tự áp dụng:** Boot có thể có customizer riêng từ auto-configuration và customizer do ứng dụng khai báo. Khi nhiều customizer cùng chỉnh một cấu hình, thứ tự có thể quan trọng; cần cấu hình ordering khi cần và kiểm thử hành vi cuối cùng. Đừng dựa vào thứ tự ngẫu nhiên của bean registration.

Nếu code tự `new RestClient.Builder` hoặc gọi trực tiếp `RestClient.builder()`, các `RestClientCustomizer` của Spring Boot **không tự động được áp dụng**. Đó là một nguyên nhân phổ biến của việc mất observation hay default interceptor khi chuyển từ constructor injection sang khởi tạo thủ công.

## 7. Default header, header động và authentication

Header mặc định chỉ nên dành cho giá trị ổn định và không nhạy cảm. Một API có thể có nhiều cơ chế xác thực; không phải cứ có TLS là đã được phép truy cập tài nguyên.

### 7.1. Token trên từng request

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(OrderDto.class);
```

`accessToken` được cung cấp bởi tầng quản lý token và có thể được làm mới. Cách gắn theo request giúp tránh lưu một token có thể hết hạn vĩnh viễn trong header mặc định của bean tạo lúc ứng dụng khởi động.

### 7.2. Interceptor lấy token hiện thời

Khi mọi request tới **một đối tác riêng** đều cần token, có thể cấu hình interceptor cho client đó:

```java
RestClient secureClient = builder
    .baseUrl("https://secure.partner.example")
    .requestInterceptor((request, body, execution) -> {
        String currentToken = tokenProvider.currentToken();
        request.getHeaders().setBearerAuth(currentToken);
        return execution.execute(request, body);
    })
    .build();
```

`tokenProvider` là abstraction do ứng dụng quản lý, không phải API có sẵn của Spring. Nếu phải refresh token, cần cơ chế tránh nhiều thread cùng làm mới gây bão request; interceptor không nên block bất chấp deadline.

**Lưu ý bảo mật:** interceptor này gắn Authorization lên request do client thực hiện; cần kiểm soát redirect, proxy và ranh giới origin để token không chuyển tới hệ thống không được tin cậy. Không đưa raw token vào log, exception message hoặc metric label. Nếu luồng gọi có nhiều danh tính người dùng, per-request headers có thể rõ phạm vi hơn một token chung.

### 7.3. Idempotency key không phải header global

```java
ResponseEntity<OrderDto> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);
```

Key cần ổn định qua retry của **cùng một ý định tạo đơn** và khác nhau giữa các ý định độc lập. Không đặt một `Idempotency-Key` cố định trong `defaultHeader` cho mọi POST. Việc header được gửi không đảm bảo server triển khai cơ chế chống xử lý trùng; luôn kiểm tra hợp đồng API.

## 8. `ClientHttpRequestFactory`: transport thực sự

`RestClient.Builder.requestFactory(...)` cho phép chọn transport. Các implementation có thể dùng JDK HTTP APIs hoặc thư viện HTTP bên ngoài tùy dependency và phiên bản. Điều này ảnh hưởng đến:

- Connection timeout và read/response timeout.
- Connection pool, keep-alive, TLS/mTLS và proxy.
- Khả năng dùng method PATCH hoặc gửi body kiểu streaming.
- HTTP version, hỗ trợ proxy authentication và hành vi redirect.
- Quản lý tài nguyên khi ứng dụng shutdown.

Spring Boot có thể tự chọn/cấu hình request factory theo classpath. **Gọi `builder.requestFactory(customFactory)` có thể thay thế lựa chọn mặc định đó** và làm mất pooling/timeout/SSL/observation ở tầng transport nếu custom factory không tương đương.

### 8.1. Ví dụ minh họa request factory tối giản

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

SimpleClientHttpRequestFactory factory =
    new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000); // milliseconds
factory.setReadTimeout(5_000);    // milliseconds

RestClient simpleClient = managedBuilder.clone()
    .requestFactory(factory)
    .baseUrl("https://api.partner.example")
    .build();
```

Trong ví dụ, `managedBuilder` là một `RestClient.Builder` đã được inject trước đó. Đây là **minh họa cấu hình timeout**, không phải cấu hình production được khuyến nghị cho mọi hệ thống. `SimpleClientHttpRequestFactory` dựa trên transport JDK đơn giản, có giới hạn về connection pooling và hỗ trợ một số method như PATCH tùy JDK; nếu API cần PATCH, HTTP/2 hoặc tải lớn, phải chọn request factory phù hợp.

Trong dự án Spring Boot, ưu tiên xác minh cách Boot và transport hiện dùng hỗ trợ timeout, thay vì thay request factory chỉ để đặt hai giá trị. Một số phiên bản Boot cung cấp API builder và tính năng cấu hình HTTP client tập trung; cách áp dụng chi tiết phụ thuộc phiên bản, nên cần kiểm tra contract của runtime khi triển khai.

### 8.2. Kết nối và timeout không phải cùng một việc

| Thành phần | Cần trả lời |
| --- | --- |
| **Connect timeout** | Bao lâu để thiết lập kết nối mới trước khi báo lỗi? |
| **Read/response timeout** | Bao lâu được chờ phản hồi hoặc dữ liệu trên socket? |
| **Connection pool** | Bao nhiêu kết nối nhàn rỗi/đang sử dụng; có tái sử dụng TLS hay không? |
| **Overall deadline** | Tổng thời gian cho nghiệp vụ, gồm nhiều request và backoff, là bao lâu? |
| **Concurrency limit** | Bao nhiêu request được phép đồng thời tới mỗi đối tác? |
| **Retry budget** | Bao nhiêu lần thử thêm và khi nào phải dừng? |

Đặt connect timeout hai giây **không đảm bảo toàn bộ request kết thúc trong hai giây**. Đặt read timeout cũng không bảo đảm tổng thời gian tích hợp không vượt một deadline nghiệp vụ. Với RestClient đồng bộ, mỗi request đang chờ vẫn chiếm một luồng caller; cần giới hạn concurrency để tránh cạn thread khi downstream chậm.

### 8.3. TLS và SSL bundles

HTTPS thông thường nên xác thực CA chain và hostname theo mặc định. Khi đối tác yêu cầu mTLS hoặc CA riêng, ứng dụng phải cấu hình đúng truststore/keystore theo transport. Spring Boot có khả năng cung cấp **SSL bundles** ở các phiên bản phù hợp để gom certificate và private key theo tên, nhưng cách gắn bundle vào RestClient phụ thuộc Boot version.

Một số phiên bản Boot hỗ trợ `RestClientSsl` để áp dụng SSL bundle lên builder, ví dụ:

```java
// Chỉ minh họa khi phiên bản Spring Boot hỗ trợ RestClientSsl
// và đã định nghĩa một SSL bundle tên "partner".
RestClient secure = builder
    .baseUrl("https://secure.partner.example")
    .apply(ssl.fromBundle("partner"))
    .build();
```

`ssl` là bean `RestClientSsl` được Boot cung cấp ở các phiên bản hỗ trợ; không phải method mặc định của `RestClient.Builder` thuần. Luôn xác minh class/package và cú pháp của phiên bản đang dùng trước khi chép vào ứng dụng. Không tự viết trust manager chấp nhận mọi certificate, không tắt hostname verification và không dùng cùng client certificate cho mọi đối tác nếu hợp đồng không cho phép.

**Certificate rotation:** SSL context/client đã tạo có thể giữ vật liệu TLS cũ; thay tệp trên đĩa không bảo đảm mọi kết nối lập tức dùng certificate mới. Cần quy trình làm mới cấu hình/client và điều phối kết nối còn hoạt động.

## 9. Request và response trong một adapter được cấu hình đúng

### 9.1. GET cần body

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(OrderDto.class);

if (order == null) {
    throw new InvalidPartnerResponseException(
        "GET 200 without required OrderDto");
}
```

`InvalidPartnerResponseException` là loại exception **do ứng dụng tự định nghĩa**. Ví dụ muốn cho thấy `body(...)` có thể là `null` nếu response không có body; nếu endpoint yêu cầu JSON object, phải phân loại đó là lỗi hợp đồng. Cũng cần validate field/enum nghiệp vụ.

### 9.2. GET cần status và ETag

```java
ResponseEntity<OrderDto> response = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .toEntity(OrderDto.class);

int status = response.getStatusCode().value();
String etag = response.getHeaders().getETag();
OrderDto body = response.getBody();
```

Khi dùng `retrieve()`, `4xx`/`5xx` mặc định dẫn đến exception; `toEntity(...)` không có nghĩa bạn luôn nhận được `ResponseEntity` bất kể status. Với `204 No Content`, body được phép vắng mặt; đừng ép JSON parser chạy khi contract quy định thành công không content.

### 9.3. POST và Location

```java
ResponseEntity<OrderDto> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .body(createOrderRequest)
    .retrieve()
    .toEntity(OrderDto.class);

int status = created.getStatusCode().value();
java.net.URI location = created.getHeaders().getLocation();
```

`201 Created` và `202 Accepted` có ý nghĩa khác nhau; `202` thường chỉ nói request đã được tiếp nhận, chưa bảo đảm nghiệp vụ hoàn tất. Với POST mà response bị mất sau khi server xử lý, phải dùng idempotency contract hoặc tra cứu/đối soát trước khi retry.

### 9.4. PATCH có điều kiện và phản hồi rỗng

```java
ResponseEntity<Void> patched = client.patch()
    .uri("/v1/orders/{id}", "42")
    .contentType(
        MediaType.parseMediaType("application/merge-patch+json"))
    .header(HttpHeaders.IF_MATCH, etag)
    .body(java.util.Map.of("note", "urgent"))
    .retrieve()
    .toBodilessEntity();

int status = patched.getStatusCode().value();
String newEtag = patched.getHeaders().getETag();
```

PATCH chỉ hoạt động khi transport thực tế hỗ trợ method này và server chấp nhận media type. Với `If-Match` không còn hợp lệ, server có thể trả `412 Precondition Failed`; không tự gỡ precondition rồi retry vì có thể ghi đè thay đổi của client khác.

### 9.5. URI và query parameters

```java
OrderDto[] orders = client.get()
    .uri(uriBuilder -> uriBuilder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("q", "java")
        .build())
    .retrieve()
    .body(OrderDto[].class);
```

Ví dụ sử dụng tên `status` lặp để mô tả danh sách; API có thể yêu cầu `status=PAID,SHIPPED` thay vì lặp tên, nên phải đọc hợp đồng. Không nối query thô từ dữ liệu người dùng; kiểm tra percent-encoding, giá trị trống/vắng mặt, URL dài và nguy cơ đưa dữ liệu nhạy cảm vào URI.

## 10. `retrieve()`, `onStatus(...)` và `exchange(...)`

### 10.1. Mặc định `retrieve()` xử lý 4xx/5xx

```java
try {
    ResponseEntity<OrderDto> response = client.get()
        .uri("/v1/orders/{id}", "42")
        .retrieve()
        .toEntity(OrderDto.class);
} catch (HttpStatusCodeException ex) {
    int status = ex.getStatusCode().value();
    String rawErrorBody = ex.getResponseBodyAsString();
    // Dùng status để phân loại; không log nguyên error body.
} catch (ResourceAccessException ex) {
    // DNS, TLS, timeout, reset connection hoặc lỗi I/O khác.
} catch (RestClientException ex) {
    // Các lỗi chuyển đổi/request khác của Spring.
}
```

`HttpStatusCodeException` chứa status response cho nhóm 4xx/5xx tương ứng; `ResourceAccessException` thường biểu thị lỗi I/O khi gọi đối tác. Trạng thái HTTP `503` là **HTTP response**, còn timeout chưa có response không nên bị gán “HTTP 503” để đơn giản hóa metric.

### 10.2. `onStatus` cho lỗi nghiệp vụ cụ thể

```java
OrderDto order = client.get()
    .uri("/v1/orders/{id}", "42")
    .retrieve()
    .onStatus(status -> status.value() == 404, (request, response) -> {
        throw new OrderNotFoundException("Order 42 does not exist");
    })
    .body(OrderDto.class);
```

`OrderNotFoundException` là exception giả định của ứng dụng. Status handler chỉ là cách ánh xạ `404` theo hợp đồng của endpoint; không nên biến mọi `404` trong hệ thống thành “không có dữ liệu” khi URI có thể bị định tuyến sai hoặc quyền truy cập bị che giấu.

Để giữ logic nhất quán cho tất cả lời gọi đến **một** đối tác, builder có thể dùng `defaultStatusHandler(...)`. Tuy nhiên, customizer áp dụng toàn cục cho mọi đối tác có thể che mất ngữ nghĩa riêng của từng API. Các handler được cấu hình ở mức request và builder có thứ tự ưu tiên/áp dụng theo Spring; phải kiểm tra cách handler tương tác với default handler trong runtime.

### 10.3. `exchange(...)` khi cần đọc status trước

`exchange` cung cấp callback truy cập request/response ở mức thấp hơn:

```java
Integer status = client.get()
    .uri("/v1/orders/{id}", "42")
    .exchange((request, response) -> {
        int actualStatus = response.getStatusCode().value();
        // Tự phân loại status và quản lý body trong callback nếu cần.
        return actualStatus;
    });
```

**Đặc biệt:** đường `exchange(...)` **không tự áp dụng các status handler của `retrieve()`** theo cách tương tự; callback tự chịu trách nhiệm kiểm tra `404`/`503`, đọc response và xử lý lỗi. Chọn `exchange` khi cần cơ chế xử lý đặc biệt hoặc streaming, không phải để né tất cả lỗi mặc định rồi bỏ qua status.

## 11. Cấu hình quan sát và trace do Boot quản lý

Khi có dependency Micrometer/Actuator và cấu hình phù hợp, Spring Boot có thể gắn `ObservationRegistry` và các thành phần instrumentation vào builder/client. Điều này giúp đo HTTP client calls và liên kết trace giữa ứng dụng và đối tác.

Một số trường vận hành có ích:

```text
client=partner-order-api
method=GET
uri_template=/v1/orders/{id}
http_status=200
elapsed_ms=128
retry_attempt=1
error_kind=none
trace_id=<trace-id>
```

Trường trên chỉ là **ví dụ cấu trúc telemetry**, không phải tên metric tự động chính xác của mọi phiên bản Spring Boot. Không dùng raw URL có ID khách hàng, query nhạy cảm, token hoặc nguyên JSON body làm metric label. Với lỗi kết nối chưa có response, để HTTP status vắng mặt và lưu loại lỗi I/O riêng.

### Vì sao dùng builder Boot-managed giúp quan sát ổn định?

Nếu một số adapter dùng builder inject từ Boot, còn adapter khác gọi trực tiếp `RestClient.create()`, các client có thể không cùng observation registry, interceptor hay convention. Khi có sự cố, trace của request “biến mất” ở một số tích hợp; đó thường là lỗi khởi tạo client không thống nhất chứ không phải server không trả dữ liệu.

Tuy nhiên, observation **không tự động** có chỉ vì dùng Spring Boot. Cần dependency, configuration và kiểm thử thật: xem metric/trace có được ghi khi nhận `200`, `503` hoặc khi handshake TLS thất bại.

## 12. Retry và circuit breaker không tự xuất hiện khi inject Builder

Một bean `RestClient.Builder` được Boot quản lý **không mặc nhiên cung cấp** cơ chế retry an toàn cho mọi request. Nếu thêm Spring Retry, Resilience4j hoặc retry trong interceptor/adapter, phải có một chính sách rõ:

| Trường hợp | Có nên retry? |
| --- | --- |
| GET thật sự chỉ đọc và nhận lỗi mạng tạm thời | Có thể, hữu hạn, nếu còn deadline |
| GET nhận `429` cùng `Retry-After` | Chờ theo policy, chỉ thử lại khi quota và deadline cho phép |
| PUT cùng biểu diễn, có `If-Match` | Cân nhắc; `412` sau lần đầu thành công có thể cần đối soát |
| POST tạo thanh toán timeout sau khi gửi | **Không tự retry** nếu thiếu idempotency key/đối soát |
| PATCH thêm phần tử mảng | Không tự retry nếu phép biến đổi không idempotent |
| `401` do token hết hạn | Làm mới token theo hợp đồng; tránh vòng retry vô hạn |
| TLS certificate/hostname sai | Thường là lỗi cấu hình cố định; không retry liên tục |
| JSON `200` sai schema | Không phải lỗi hạ tầng tạm thời được phép retry mặc định |

Sử dụng backoff có jitter, giới hạn **tổng số lần thử**, tính cả SDK/proxy, và deadline đầu-cuối. Nếu wrapper ứng dụng thử ba lần và transport/SDK cũng thử ba lần cho mỗi lượt, server có thể nhận đến chín request cho một ý định. Với POST có side effect, vấn đề này đặc biệt nghiêm trọng.

### Tại sao không viết retry trong interceptor chung?

Interceptor chạy ở mức HTTP và có thể **không biết** payload có thể gửi lại, hợp đồng POST có idempotency key hay tác dụng phía server đã xảy ra chưa. Một chính sách retry đơn giản dựa vào status `503` ở interceptor toàn cục rất dễ làm nhân đôi thanh toán. Retry nên đặt ở tầng có đủ ngữ cảnh nghiệp vụ, hoặc có metadata/phương án đối soát được định nghĩa chặt chẽ.

## 13. Kiểm thử RestClient được Boot cấu hình

Nên có hai lớp kiểm thử: kiểm thử **request/response contract** và kiểm thử **transport thực tế**.

### 13.1. `MockRestServiceServer` với `RestClient.Builder`

Spring Test hỗ trợ bind mock server vào builder để test method, URI, body và status mà không gọi đối tác thật:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class PartnerRestClientTest {
    public record OrderDto(String id, String status) {}

    @Test
    void getForEntityKeepsStatusAndBody() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        RestClient client = builder
            .baseUrl("https://api.partner.example")
            .build();

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/42"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"id\":\"42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> response = client.get()
            .uri("/v1/orders/{id}", "42")
            .retrieve()
            .toEntity(OrderDto.class);

        assertEquals(200, response.getStatusCode().value());
        assertNotNull(response.getBody());
        assertEquals("42", response.getBody().id());
        server.verify();
    }
}
```

Ví dụ test dùng builder thuần **có chủ ý** để cô lập kiểm thử API Java. Để xác nhận các customizer của Spring Boot đã được áp dụng, cần test trong **Spring context**, inject builder hoặc bean client được cấu hình từ Boot thay vì dựng `RestClient.builder()` trong method test.

### 13.2. `@RestClientTest` và test slice

Spring Boot có hỗ trợ kiểm thử client qua test slice như `@RestClientTest` ở các phiên bản phù hợp. Cách này hữu ích khi cần:

- Kiểm chứng bean adapter được tạo từ `RestClient.Builder` do Spring Boot cung cấp.
- Gắn `MockRestServiceServer` để assert request method, path, header và response.
- Chỉ load những cấu hình cần thiết cho client, giảm chi phí so với toàn bộ ứng dụng.

Nếu adapter dùng `@ConfigurationProperties`, token provider hoặc custom bean, phải đưa những thành phần cần thiết vào test slice bằng `@Import`/`@EnableConfigurationProperties` hoặc test configuration phù hợp. Đừng bỏ qua lỗi “missing bean” bằng cách thay hẳn builder Boot-managed bằng builder thuần rồi tuyên bố auto-configuration đã được kiểm thử.

### 13.3. Ma trận kiểm thử

| Ca kiểm thử | Điều cần xác minh |
| --- | --- |
| Builder do Boot inject | Customizer chung được áp dụng; client không tự tạo từ `RestClient.create()` |
| Hai đối tác khác nhau | Base URL và Authorization không bị dùng nhầm |
| GET `200` + JSON | DTO đúng schema và validate |
| GET `200` + body rỗng | Không biến thành DTO rỗng nếu hợp đồng yêu cầu object |
| GET `404` | `retrieve()` đi vào nhánh lỗi mặc định hoặc `onStatus` đã cấu hình |
| POST `201` + `Location` | Đọc được response status/header và không dùng key trùng giữa các ý định |
| POST timeout sau server commit | Không tự gửi lại khi chưa có chống trùng/đối soát |
| PATCH `204` + ETag | Hỗ trợ PATCH tại transport, xử lý body rỗng và lấy header |
| `412 Precondition Failed` | Giữ ETag/conflict, không bỏ `If-Match` |
| `429` có `Retry-After` | Retry có giới hạn, không vượt deadline |
| `503` trả HTML hoặc body rỗng | Giữ status, không parse như DTO thành công |
| DNS/TLS/connect/read timeout | Phân biệt lỗi I/O với HTTP status |
| Certificate CA hoặc hostname sai | Không chấp nhận TLS chỉ để request thành công |
| Kết nối đồng thời tải cao | Xác nhận giới hạn concurrency/pooling và timeout |
| Observation/trace | Có metric/tracing khi đã bật, không lộ token và dữ liệu nhạy cảm |
| Quay vòng credential/SSL | Client dùng cấu hình mới theo quy trình, không rò connection cũ |

**Phân biệt mock và real transport:** `MockRestServiceServer` kiểm tra serialization, header và status nhưng **không chứng minh** timeout, TLS, pooling hay PATCH thực tế của request factory. Những trường hợp đó cần HTTP/HTTPS stub chạy loopback hoặc staging được phép, với transport mà deployment thật sử dụng.

## 14. Lỗi thiết kế thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Luôn gọi `RestClient.create()` trong từng adapter | Bỏ qua builder/customizer Boot-managed, khó đồng bộ quan sát | Inject `RestClient.Builder` qua DI |
| Dùng một builder mutable để cấu hình song song nhiều đối tác | Rò base URL/header, cấu hình khó đoán | Dùng injection point riêng hoặc `clone()` |
| Đặt Bearer token đối tác vào customizer toàn cục | Rò credential sang endpoint khác | Header theo request hoặc interceptor theo client |
| Coi builder có sẵn nghĩa là timeout an toàn | Request treo lâu, cạn thread | Xác minh request factory và timeout thực tế |
| Ghi đè request factory mà không đánh giá | Mất pooling, PATCH/TLS/HTTP version mong muốn | Dựa trên transport được kiểm chứng, có test |
| Dùng `retrieve().body(...)` và coi `null` là không tìm thấy | Che giấu `200` thiếu dữ liệu | Validate status/body theo hợp đồng |
| Dùng `exchange(...)` rồi quên phân loại 4xx/5xx | Trả thành công giả với status lỗi | Tự xử lý status trong callback |
| Retry mọi `503` qua interceptor | Nhân đôi POST thanh toán hoặc cập nhật | Retry có ngữ cảnh idempotency và budget |
| Ghi raw URL/body/token vào trace | Rò thông tin và tăng metric cardinality | Route template, redaction và metadata an toàn |
| Test chỉ với mock HTTP | Không phát hiện lỗi TLS, timeout và connection pool | Test bổ sung trên transport thật |

## 15. Bài tập ứng dụng

Một hệ thống tích hợp ba đối tác: **Catalog**, **Order** và **Payment**. Catalog dùng GET, Order dùng POST tạo đơn với idempotency key, Payment dùng mTLS và trả `202 Accepted` khi xử lý bất đồng bộ.

**Câu 1.** Nên tạo ba client như thế nào để giữ các cấu hình quan sát của Boot?

**Trả lời:** Định nghĩa bean `RestClient` riêng cho từng đối tác bằng `RestClient.Builder` được inject từ Spring Boot, bổ sung base URL/transport/credential phù hợp và inject bean đó vào adapter qua `@Qualifier` hoặc tên bean.

**Câu 2.** Có nên cấu hình `defaultHeader("Authorization", "...")` trong một `RestClientCustomizer` chung cho cả ba client?

**Trả lời:** Không. Mỗi đối tác có bí mật và phạm vi trust khác nhau; nên giới hạn credential vào đúng client/request. Có thể dùng customizer chung cho user-agent, observation hoặc quy tắc thật sự dùng toàn ứng dụng.

**Câu 3.** API Order timeout sau POST, nhưng request body đã nằm trong bộ nhớ. Có đủ điều kiện để retry?

**Trả lời:** Chưa. Cần biết phía server có hỗ trợ idempotency key/đối soát hay không; tính replayable của body không chứng minh nghiệp vụ an toàn.

**Câu 4.** Chỉ cần nhận status `204` từ PATCH, không cần DTO, nên dùng method nào của RestClient?

**Trả lời:** `patch().uri(...).retrieve().toBodilessEntity()`, có thể đọc status và ETag từ `ResponseEntity<Void>`. Phải dùng transport hỗ trợ PATCH.

**Câu 5.** `GET` nhận `503` nhưng body là HTML gateway. Có nên xem là lỗi JSON rồi retry?

**Trả lời:** Giữ `503` như lỗi HTTP của downstream, ghi nhận body không thuộc media type kỳ vọng, rồi áp dụng retry theo method, idempotency và deadline; không đánh mất status chỉ vì error body không parse được.

**Câu 6.** Test với `MockRestServiceServer` chạy tốt nhưng production thất bại khi PATCH. Nguyên nhân có thể là gì?

**Trả lời:** Mock không dùng transport thật; request factory trong production có thể không hỗ trợ PATCH hoặc cấu hình proxy/gateway chặn method. Phải test qua HTTP server thực dùng đúng request factory.

## 16. Checklist trước khi triển khai

- [ ] Dùng `RestClient.Builder` do Spring Boot inject thay vì tạo builder thuần tại mọi adapter khi cần auto-configuration.
- [ ] Cấu hình base URL theo `@ConfigurationProperties`/môi trường và giới hạn client theo từng đối tác.
- [ ] Không sửa cùng một builder mutable từ nhiều thread hoặc làm rò header/base URL giữa các client.
- [ ] Xác nhận customizer chung chỉ chứa chính sách có thể dùng cho tất cả client.
- [ ] Giữ Bearer token/API key/client certificate đúng origin và vòng đời; không log secret.
- [ ] Kiểm tra request factory thực tế, hỗ trợ PATCH, proxy, TLS, connection reuse và timeout.
- [ ] Có tổng deadline và giới hạn concurrency phù hợp luồng blocking của RestClient.
- [ ] Phân biệt `retrieve()` với `exchange()`, bảo toàn status, headers, body và lỗi HTTP.
- [ ] Xử lý riêng `200` rỗng, `204`, `404`, `409`, `412`, `429`, `503` và lỗi I/O.
- [ ] Retry dựa trên ngữ nghĩa thao tác, idempotency key, khả năng replay body và retry budget; không retry POST mù quáng.
- [ ] Xác minh observation/tracing được bật và áp dụng cho client Boot-managed; metric không chứa dữ liệu nhạy cảm.
- [ ] Có unit/slice test cho builder, header, codec, status và HTTP stub test cho TLS, transport, timeout, PATCH và mạng bất thường.
- [ ] Có kế hoạch thay đổi config, refresh token, certificate rotation và shutdown tài nguyên transport.

**Ghi nhớ:** `RestClient.Builder` do Spring Boot quản lý là **điểm khởi đầu cấu hình đồng nhất**, không phải một HTTP client đã tự biết hợp đồng của mọi đối tác. Dùng builder được inject để giữ customizer/observation, xây `RestClient` riêng cho từng đích, cấu hình request factory/timeout/TLS theo môi trường thật và xử lý status, body, retry bằng quy tắc nghiệp vụ. Khi làm đúng, API fluent của Spring RestClient giúp code tích hợp gọn hơn mà vẫn giữ được tính tin cậy và khả năng vận hành.
