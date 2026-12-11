# Phạm vi tái sử dụng đối tượng và tránh sửa cấu hình trong lúc chạy

Trong hệ thống tích hợp dịch vụ, `RestTemplate` thường được dùng để gọi API tồn kho, giá, thanh toán hoặc đối tác vận chuyển. Một service có thể thực hiện hàng trăm lời gọi HTTP đồng thời. Nếu mỗi request lại tạo một `RestTemplate` mới, việc quản lý cấu hình trở nên phân tán; nếu chia sẻ một `RestTemplate` nhưng liên tục thay đổi interceptor, error handler hoặc request factory, những request chạy đồng thời có thể quan sát **cấu hình khác nhau, không dự đoán được**.

Bài học thuộc chương **Spring RestTemplate** của module `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`. Mục tiêu là trả lời ba câu hỏi: **khi nào một đối tượng RestTemplate có thể tái sử dụng**, **những phần nào phải cấu hình trước khi công bố cho các thread**, và **làm thế nào thay đổi dữ liệu từng request mà không sửa cấu hình toàn cục**. Bài sử dụng bối cảnh Spring Framework 6.1 / Spring Boot 3.3 trên Java 21; liên hệ JDK `HttpClient`, Spring `RestClient`/`WebClient` ở những ranh giới hữu ích.

## 1. Kết luận kỹ thuật quan trọng: chia sẻ sau khi cấu hình, không cấu hình lại trong khi chạy

Theo mô hình sử dụng của Spring Framework, `RestTemplate` thường được cấu hình như **một thành phần dùng chung**. Tuy nhiên, cấu hình của `RestTemplate` **không được thiết kế để hỗ trợ thay đổi đồng thời**. Cách dùng hợp lý là:

1. Tạo `RestTemplate` và HTTP transport/request factory.
2. Cấu hình URI handler, converter, interceptor, error handler, timeout, quan sát và những chính sách phù hợp.
3. **Hoàn tất cấu hình trước khi cho phép các request đồng thời sử dụng.**
4. Tái sử dụng đối tượng đã cấu hình để thực hiện nhiều lời gọi HTTP.
5. Đưa biến động theo từng request (URI, header, token, payload) vào **đối tượng request riêng**, không ghi đè thuộc tính của `RestTemplate`.

Không nên diễn giải điều này thành “mọi `RestTemplate` luôn thread-safe trong mọi cấu hình”. Hành vi khi dùng chung còn phụ thuộc các thành phần bên dưới như `ClientHttpRequestFactory`, connection manager, converter, interceptor và bộ giữ trạng thái do ứng dụng tự viết. Một interceptor dùng biến instance để lưu token của request trước sẽ có race condition dù `RestTemplate` không bị gọi setter.

### Phân biệt ba loại trạng thái

| Loại trạng thái | Ví dụ | Vòng đời thích hợp | Có được thay đổi theo từng request không? |
|---|---|---|---|
| **Cấu hình RestTemplate** | request factory, URI template handler, message converters, interceptors, error handler | Khởi tạo một lần trước khi chia sẻ | **Không** mutate trên đối tượng dùng chung khi đang có request |
| **Dữ liệu của request** | method, URI, query, `HttpHeaders`, bearer token, body, correlation ID | Tạo riêng cho từng lời gọi | **Có**, nhưng dùng đối tượng mới theo request |
| **Tài nguyên transport** | connection pool, SSL/TLS, proxy, timeout cấu hình, idle connections | Theo vòng đời của bean/client hoặc application context | Quản lý tập trung và thread-safe theo transport; không tự thay nóng thiếu kiểm soát |

Các mục tiêu có liên quan nhưng không đồng nhất:

- **Tái sử dụng `RestTemplate`**: chia sẻ facade/client API và cấu hình đã chuẩn bị.
- **Tái sử dụng TCP/TLS connections**: do request factory và HTTP transport bên dưới quản lý.
- **Tái sử dụng `HttpHeaders` hoặc request body**: thường **không nên**, vì dữ liệu có thể riêng theo caller/tenant và có thể thay đổi.

Một `RestTemplate` singleton **không tự bảo đảm có connection pool**. Ngược lại, nhiều `RestTemplate` khác nhau có thể được cấu hình sử dụng **cùng một HTTP client/connection manager** nếu transport và yêu cầu bảo mật cho phép.

## 2. Vì sao RestTemplate dùng chung lại hữu ích?

Giả sử `OrderService` gọi hai API:

```text
GET  https://inventory.example.com/v1/stock?sku=ABC-123
POST https://payments.example.com/v1/payments
```

Trong một ứng dụng Spring Boot, có thể có một HTTP adapter cho mỗi đối tác. Thay vì tự tạo RestTemplate ở mọi phương thức, ứng dụng giữ **một instance đã cấu hình cho mỗi nhóm chính sách rõ ràng**:

```mermaid
flowchart TB
    A["OrderService"] --> B["InventoryGateway"]
    A --> C["PaymentGateway"]
    B --> D["Inventory RestTemplate<br/>config cố định"]
    C --> E["Payment RestTemplate<br/>config cố định"]
    D --> F["ClientHttpRequestFactory"]
    E --> G["ClientHttpRequestFactory"]
    F --> H["HTTP transport / pool"]
    G --> I["HTTP transport / pool"]
    H --> J["Inventory API"]
    I --> K["Payment API"]
```

Những lợi ích có thể đạt được:

- Có **một điểm cấu hình và kiểm thử** cho URI handler, header chung, xác thực, converter và chính sách lỗi.
- Dễ thống nhất timeout và quản lý connection pool theo từng đối tác.
- Không phải tạo lại cấu hình interceptor/message converter trong mỗi call.
- Có thể gắn observation/logging theo chuẩn và áp dụng nhất quán.
- Dễ tách cấu hình khác nhau: Inventory có deadline ngắn, Payment có yêu cầu idempotency, xác thực và đối soát riêng.

Nhưng không vì tối ưu hóa mà dùng **một RestTemplate toàn hệ thống với cấu hình bị thay đổi liên tục theo host**. Các đối tác có chính sách TLS, proxy, timeout, thông tin xác thực và hạn mức khác nhau có thể cần các instance riêng được cấu hình từ lúc khởi động. Điều quan trọng là **ranh giới cấu hình có chủ đích**, không phải cố giảm số object bằng mọi giá.

## 3. Những thao tác không nên thực hiện khi RestTemplate đã được chia sẻ

Những API cấu hình sau phù hợp để gọi trong giai đoạn khởi tạo, nhưng **không nên gọi khi đối tượng đang phục vụ các request từ nhiều thread**:

| Thành phần | Ví dụ API | Nguy cơ khi thay đổi runtime |
|---|---|---|
| HTTP transport | `setRequestFactory(...)` | Request trước/sau có thể dùng transport, pool, TLS hoặc timeout khác nhau |
| Interceptors | `setInterceptors(...)`, sửa danh sách từ `getInterceptors()` | Race condition, ghi log sai, thêm header trùng, thay xác thực không nhất quán |
| Message converters | `setMessageConverters(...)`, sửa danh sách từ `getMessageConverters()` | Converter cho JSON/XML thay đổi giữa các lời gọi; lỗi serialize/deserialize khó lặp lại |
| Error handler | `setErrorHandler(...)` | Cùng HTTP `404`/`503` có thể bị ánh xạ thành các exception khác nhau |
| URI handling | `setUriTemplateHandler(...)` hoặc default URI variables | URI encoding/base URL có thể đổi khi request đang dựng |
| Quan sát | `setObservationRegistry(...)` và convention liên quan | Trace/metric có thể thiếu hoặc khác cấu hình giữa các call |
| Các thành phần custom | Field mutable bên trong interceptor, converter hoặc error handler | Rò rỉ trạng thái giữa request/tenant; mất tính tái nhập |

**Cảnh báo:** không chỉ setter mới gây nguy cơ. Nếu `getMessageConverters()` trả về danh sách có thể sửa và code gọi `add()` hoặc `clear()` sau khi client đã được chia sẻ, đó vẫn là **sửa cấu hình trong lúc chạy**.

### Ví dụ anti-pattern: thay interceptor để gửi token theo từng người dùng

```java
// KHÔNG LÀM: ví dụ có race condition.
public String callWithToken(String token) {
    restTemplate.setInterceptors(
            java.util.List.of((request, body, execution) -> {
                request.getHeaders().setBearerAuth(token);
                return execution.execute(request, body);
            }));

    return restTemplate.getForObject(
            "https://inventory.example.com/v1/stock?sku=ABC-123",
            String.class);
}
```

Hai request A và B có thể diễn ra như sau:

```text
Thread A: setInterceptors(tokenA)
Thread B: setInterceptors(tokenB)
Thread A: bắt đầu gọi HTTP
                  ↓
          có thể dùng interceptor/tokenB
                  ↓
          dữ liệu A đi kèm token B — lỗi cách ly tenant/người dùng
```

Ngoài race condition, việc sửa interceptor liên tục còn có thể làm mất logging, tracing hoặc các interceptor khác đã được cấu hình ở khởi động. **Không dùng cấu hình RestTemplate làm nơi lưu request context.**

### Ví dụ anti-pattern: thay request factory vì cần timeout khác

```java
// KHÔNG LÀM trên một shared RestTemplate.
restTemplate.setRequestFactory(factoryWithShortTimeout);
Stock stock = restTemplate.getForObject(uri, Stock.class);

// Ở thread khác:
restTemplate.setRequestFactory(factoryWithLongTimeout);
```

Tùy lịch thực thi, một request có thể chạy với factory không đúng chính sách. Nếu factory cũ sở hữu tài nguyên kết nối, việc thay nóng mà không có quy trình quản lý vòng đời còn có thể gây leak hoặc đóng nhầm connection đang dùng.

Nên chọn **client/bean riêng theo chính sách**, hoặc đặt timeout per request tại transport khi API hỗ trợ và đã xác định rõ tương tác với connection pool.

## 4. Spring Boot 3.3: tạo bean RestTemplate một lần ở startup

Trong Spring Boot 3.3, `RestTemplateBuilder` được hỗ trợ để xây dựng RestTemplate có các customizer từ Boot. Boot thường **cung cấp builder, không tự khai báo sẵn một bean `RestTemplate` duy nhất cho mọi ứng dụng**. Vì vậy, ứng dụng có thể tạo bean riêng:

```java
import java.time.Duration;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration
public class InventoryHttpConfiguration {

    @Bean
    RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
        return builder
                .setConnectTimeout(Duration.ofMillis(700))
                .setReadTimeout(Duration.ofSeconds(2))
                .build();
    }
}
```

Giải thích:

- Spring gọi phương thức `@Bean` trong quá trình tạo application context, rồi quản lý bean theo scope. **Singleton** là scope mặc định của Spring bean.
- Các giá trị timeout trong ví dụ chỉ để minh họa; cách request factory/transport thực thi `connectTimeout` và `readTimeout` phụ thuộc thư viện thực tế trên classpath. Đừng suy luận `readTimeout` luôn là deadline cho toàn bộ body hay luồng nghiệp vụ.
- Sau khi bean được khởi tạo và đưa vào sử dụng, **không thay đổi setter cấu hình của `RestTemplate`**.
- Nếu cần thêm interceptor, converter hoặc error handler, cấu hình chúng trong factory method/builder hoặc các bean phụ thuộc trước khi trả bean ra ngoài.
- Tránh để nhiều nơi tạo RestTemplate bằng `new RestTemplate()` rồi tự cấu hình khác nhau nếu cần quản lý chung timeout, quan sát và policy.

### Inject đúng client cho đúng đối tác

Khi có nhiều RestTemplate bean, dùng `@Qualifier` để làm rõ ranh giới:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class InventoryGateway {
    private final RestTemplate template;

    public InventoryGateway(
            @Qualifier("inventoryRestTemplate") RestTemplate template) {
        this.template = template;
    }

    // Các phương thức gọi API dùng cùng template đã cấu hình.
}
```

Một bean `paymentRestTemplate` khác có thể dùng TLS, proxy, pool hoặc chính sách timeout khác. Không nên thay các thuộc tính của cùng một bean theo tên đối tác ở mỗi lần gọi.

### Có nên dùng prototype scope để tránh race?

Thường **không cần** tạo một RestTemplate mới cho mỗi request. Vấn đề chính không phải “nhiều thread dùng cùng object”, mà là **đang sửa cấu hình trong khi nhiều thread dùng object đó**. Nếu từng instance đều giữ một transport riêng, tạo prototype theo request có thể khiến số connection/client tăng mạnh và khó quản lý vòng đời. Ưu tiên singleton đã cấu hình xong và request data độc lập.

## 5. Thay đổi dữ liệu theo từng request bằng HttpEntity và HttpHeaders

Cách an toàn là tạo **URI, HttpHeaders và HttpEntity mới cho từng lời gọi**, giữ RestTemplate bất biến về cấu hình trong suốt thời gian phục vụ request.

Ví dụ Inventory API yêu cầu bearer token tùy caller, và mỗi caller có SKU khác nhau:

```java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.UriComponentsBuilder;
import org.springframework.beans.factory.annotation.Qualifier;

@Service
public class InventoryGateway {
    private final RestTemplate template;

    public InventoryGateway(
            @Qualifier("inventoryRestTemplate") RestTemplate template) {
        this.template = template;
    }

    public Stock getStock(String rawSku, String accessToken) {
        URI uri = UriComponentsBuilder
                .fromUriString("https://inventory.example.com")
                .path("/v1/stock")
                .queryParam("sku", "{sku}")
                .encode()
                .buildAndExpand(Map.of("sku", rawSku))
                .toUri();

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(accessToken);

        HttpEntity<Void> request = new HttpEntity<>(headers);
        ResponseEntity<Stock> response = template.exchange(
                uri, HttpMethod.GET, request, Stock.class);

        Stock body = response.getBody();
        if (body == null || body.sku() == null
                || body.available() == null
                || body.available() < 0) {
            throw new IllegalStateException(
                    "Inventory response violates contract");
        }
        return body;
    }

    public record Stock(String sku, Integer available) {}
}
```

Trong đoạn mã:

1. `template` là field **dùng chung nhưng không thay đổi cấu hình**.
2. `uri` là URI mới cho từng SKU, dùng URI builder để giữ đúng mã hóa query.
3. `headers` là đối tượng mới, chứa `Authorization` và `Accept` của lời gọi đó.
4. `HttpEntity<Void>` đại diện cho request không có body; `GET` không cần `Content-Type`.
5. `exchange(...)` thực thi request đồng bộ và trả `ResponseEntity<Stock>`.
6. `response.getBody()` có thể là `null`; code kiểm tra kết quả trước khi dùng.

**Không giữ một `HttpHeaders` static rồi gọi `setBearerAuth` trước từng request.** Tương tự, không dùng một request entity mutable để thay đổi token/SKU giữa các thread. Trạng thái xác thực thuộc request đang gọi, không thuộc cấu hình toàn cục của RestTemplate.

Trong ví dụ, URL cơ sở là cố định để tập trung vào concurrency. Trong triển khai thật, đưa base URL vào cấu hình đã được kiểm soát và validate đích gọi nhằm phòng SSRF.

### Dữ liệu body cũng thuộc từng request

Với `POST /payments`, mỗi request nên có DTO riêng và header riêng:

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.set("Idempotency-Key", idempotencyKey);
headers.setBearerAuth(accessToken);

HttpEntity<PaymentRequest> request =
        new HttpEntity<>(new PaymentRequest(orderId, amount), headers);

ResponseEntity<PaymentResponse> response = paymentTemplate.exchange(
        "https://payments.example.com/v1/payments",
        HttpMethod.POST,
        request,
        PaymentResponse.class);
```

Trong đó `PaymentRequest`/`PaymentResponse` là DTO do ứng dụng định nghĩa. Ví dụ cho thấy header/body per request; nó không tự triển khai retry hoặc idempotency ở phía server. Với `POST` bị timeout, việc gửi lại với cùng khóa chỉ an toàn khi **API đối tác bảo đảm tính idempotent theo hợp đồng** hoặc có cơ chế đối soát.

## 6. Interceptor được chia sẻ: stateless hoặc thread-safe

Một `ClientHttpRequestInterceptor` có thể được gọi đồng thời khi nhiều request dùng cùng RestTemplate. Do đó interceptor **không được lưu request context vào field mutable dùng chung**.

### Interceptor dùng để thêm header cố định và request ID

Ví dụ interceptor không giữ trạng thái của request trước:

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.http.HttpRequest;
import org.springframework.http.client.ClientHttpRequestExecution;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.ClientHttpResponse;

public final class RequestIdInterceptor
        implements ClientHttpRequestInterceptor {

    @Override
    public ClientHttpResponse intercept(
            HttpRequest request,
            byte[] body,
            ClientHttpRequestExecution execution) throws IOException {

        if (!request.getHeaders().containsKey("X-Correlation-Id")) {
            request.getHeaders().set(
                    "X-Correlation-Id", UUID.randomUUID().toString());
        }
        return execution.execute(request, body);
    }
}
```

Không cần dùng `synchronized` trên toàn bộ lời gọi HTTP chỉ để sử dụng interceptor này. Nó tạo dữ liệu mới trên mỗi call và không ghi một giá trị chung vào field.

Đăng ký interceptor **khi tạo bean**:

```java
@Bean
RestTemplate inventoryRestTemplate(RestTemplateBuilder builder) {
    return builder
            .additionalInterceptors(new RequestIdInterceptor())
            .build();
}
```

Mỗi request có thể đã mang correlation ID do upstream truyền; interceptor chỉ tạo khi thiếu. Trong hệ thống có tracing, nên dùng propagation theo quy ước của tổ chức thay vì tùy tiện tạo ID mới cho mọi đoạn con.

### Interceptor xác thực cần được thiết kế theo phạm vi token

Nếu toàn bộ client dùng **một service credential** được quản lý bởi token provider thread-safe, interceptor có thể lấy token hiện tại từ provider cho từng request. Nhưng nếu token thuộc **người dùng/tenant đang gọi**, cách rõ ràng thường là thêm header trong `HttpEntity` như phần 5.

Không ghi token vào field của interceptor:

```java
// KHÔNG LÀM: biến được ghi bởi nhiều request.
private String currentBearerToken;

public void changeToken(String token) {
    currentBearerToken = token;
}
```

Dù field là `volatile`, mô hình “thread A set token, thread B set token, rồi thread A gửi” vẫn có thể dùng sai token. `volatile` chỉ hỗ trợ tính nhìn thấy của giá trị, **không gắn giá trị token với một request cụ thể**.

### Logging interceptor cũng phải an toàn

Nếu ghi log request/response, hãy dùng metadata có kiểm soát như HTTP method, endpoint template, status và thời gian. Không ghi toàn bộ `Authorization`, cookie, body thanh toán, dữ liệu cá nhân hay token vào log. Một interceptor đọc body response để log có thể làm tiêu thụ stream, gây lỗi deserialize nếu không xử lý buffering/vòng đời đúng cách; hãy xác định rõ chi phí memory và giới hạn body nếu cần quan sát nội dung.

## 7. Message converters và ErrorHandler: hoàn tất ở khởi tạo

`RestTemplate` dùng danh sách `HttpMessageConverter` để chuyển đổi giữa body HTTP và object Java. Nó cũng có `ResponseErrorHandler` quyết định xử lý các HTTP status được coi là lỗi. Hai thành phần này ảnh hưởng tới **ý nghĩa của toàn bộ lời gọi**, vì vậy cần cố định trước khi client được chia sẻ.

### 7.1. Message converter có thể quyết định JSON/XML và charset

Ví dụ cấu hình một converter tùy chỉnh bằng builder trong startup:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import org.springframework.web.client.RestTemplate;

public static void configureJsonBeforeUse(
        RestTemplate template,
        ObjectMapper mapper) {

    MappingJackson2HttpMessageConverter jsonConverter =
            new MappingJackson2HttpMessageConverter(mapper);

    // Minh họa: lựa chọn converter phải dựa trên hợp đồng thực tế.
    template.getMessageConverters().add(0, jsonConverter);

    // Chỉ gọi trong pha khởi tạo, TRƯỚC khi công bố template
    // cho các thread thực hiện HTTP request.
}
```

Thêm converter như trên có thể tạo converter JSON thứ hai nếu default configuration đã có Jackson. Trong production nên quản lý danh sách converter một cách có chủ đích (giữ hoặc thay converter tương ứng), tránh thêm bản sao không cần thiết. Những tùy chỉnh của `ObjectMapper` cũng cần được hoàn tất ở startup hoặc quản lý qua cấu hình bất biến/thread-safe, không sửa serializer/deserializer global theo request.

Nếu converter đang được nhiều thread sử dụng, code không nên gọi:

```java
// KHÔNG LÀM khi shared template đang hoạt động:
template.getMessageConverters().clear();
template.setMessageConverters(newConverters);
```

Việc này có thể khiến cùng một loại response JSON lúc được decode thành công, lúc ném lỗi do thiếu converter hoặc thứ tự converter thay đổi.

### 7.2. Error handler là chính sách chung, không phải biến theo request

Theo mặc định, `RestTemplate` có cơ chế báo lỗi khi gặp những HTTP status thích hợp như `4xx` và `5xx`. Với nhiều API, có thể cần ánh xạ `404` thành “không có SKU”, còn `409` ở thanh toán lại cần xử lý theo hợp đồng.

**Không đổi `setErrorHandler(...)` trước từng lời gọi** để giả lập một chính sách riêng cho method. Cách tốt hơn:

- Dùng **error handler thống nhất**, trả về exception có status và thông tin an toàn; các adapter riêng ánh xạ theo từng endpoint.
- Với endpoint cần toàn quyền xử lý status/body, dùng `RestTemplate.execute(...)` với response extractor thích hợp; cần quản lý response stream và decode đúng cách.
- Tạo các RestTemplate **được cấu hình khác nhau từ startup** nếu chính sách xử lý status thực sự khác nhau và khó thống nhất.

Ví dụ response lỗi `503` có thể đến với `Content-Type: text/html` từ gateway. Đừng ép mọi error body thành DTO JSON rồi ném lỗi deserialize khiến mất status HTTP. Ở mức adapter, nên giữ nguyên status/header và chỉ parse error body khi media type, kích thước và schema phù hợp.

## 8. RestTemplate và HTTP connection pool có vòng đời riêng

`RestTemplate` là API đồng bộ cấp cao. Việc tạo/giữ connection, TLS, proxy, connect timeout, response timeout và pool phụ thuộc **`ClientHttpRequestFactory`**. Nếu dùng `HttpComponentsClientHttpRequestFactory` với Apache HttpClient 5 classic, có thể quản lý pool qua Apache.

### 8.1. Một RestTemplate singleton không đồng nghĩa một TCP connection

Một instance RestTemplate có thể thực hiện nhiều request đồng thời. Transport bên dưới có thể:

- Tái sử dụng connection HTTP/1.1 keep-alive khi phù hợp.
- Tạo nhiều connection theo route và giới hạn pool.
- Đóng connection lỗi, hết TTL hoặc không còn tái sử dụng được.
- Chờ connection rảnh khi pool đã cạn.

Do đó **không nên coi singleton RestTemplate là “chỉ có một kết nối”**. Pool là tài nguyên riêng, có concurrency và lifecycle riêng. Ngược lại, một RestTemplate mới cho mỗi call không bảo đảm “an toàn hơn” nếu mọi instance đều sử dụng chung một transport mutable sai cách.

### 8.2. Ví dụ Apache HttpClient 5 được chia sẻ trong Spring Boot 3.3

Mẫu sau tạo pool và Apache client một lần, sau đó dùng một request factory tham chiếu client đó:

```java
import org.apache.hc.client5.http.config.ConnectionConfig;
import org.apache.hc.client5.http.config.RequestConfig;
import org.apache.hc.client5.http.impl.classic.CloseableHttpClient;
import org.apache.hc.client5.http.impl.classic.HttpClients;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManager;
import org.apache.hc.client5.http.impl.io.PoolingHttpClientConnectionManagerBuilder;
import org.apache.hc.core5.util.Timeout;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration
public class PooledInventoryClientConfig {

    @Bean(destroyMethod = "close")
    CloseableHttpClient inventoryApacheHttpClient() {
        ConnectionConfig connection = ConnectionConfig.custom()
                .setConnectTimeout(Timeout.ofMilliseconds(700))
                .build();

        PoolingHttpClientConnectionManager manager =
                PoolingHttpClientConnectionManagerBuilder.create()
                        .setDefaultConnectionConfig(connection)
                        .setMaxConnTotal(80)
                        .setMaxConnPerRoute(20)
                        .build();

        RequestConfig request = RequestConfig.custom()
                .setConnectionRequestTimeout(Timeout.ofMilliseconds(300))
                .setResponseTimeout(Timeout.ofSeconds(2))
                .build();

        return HttpClients.custom()
                .setConnectionManager(manager)
                .setDefaultRequestConfig(request)
                .build();
    }

    @Bean
    RestTemplate inventoryRestTemplate(
            RestTemplateBuilder builder,
            CloseableHttpClient inventoryApacheHttpClient) {

        return builder
                .requestFactory(() ->
                        new HttpComponentsClientHttpRequestFactory(
                                inventoryApacheHttpClient))
                .build();
    }
}
```

Mã giả định ứng dụng đã có dependency Apache HttpClient 5 và Spring Web phù hợp. Các timeout và pool size chỉ là ví dụ; cần đo tải thật trước khi áp dụng.

**Trách nhiệm vòng đời:** bean `CloseableHttpClient` được đóng khi Spring application context dừng. Không đóng transport trong phương thức gọi HTTP, vì request khác có thể đang dùng chung nó. Nếu có nhiều RestTemplate tham chiếu cùng client, cần bảo đảm chúng được sử dụng trong một scope/lifecycle phù hợp; không tắt client khi một RestTemplate không còn cần nữa nhưng các đối tượng khác vẫn dùng.

Tính năng quản lý lifecycle còn phụ thuộc người sở hữu connection manager. Không khởi tạo nhiều pool ngầm, để quên không đóng, hoặc tạo một pool cho từng tenant/request nếu không có lý do vận hành.

### 8.3. Hai tầng timeout không được nhầm lẫn

| Tầng | Ví dụ | Vai trò |
|---|---|---|
| RestTemplate + request factory | `HttpComponentsClientHttpRequestFactory` | Cầu nối API Spring Web sang Apache HTTP transport |
| Apache connection manager | `ConnectionConfig.setConnectTimeout` | Giới hạn thiết lập connection mới |
| Apache request policy | `RequestConfig.setConnectionRequestTimeout` | Giới hạn chờ lease pool |
| Apache request policy | `RequestConfig.setResponseTimeout` | Giới hạn chờ response |
| Ứng dụng | Deadline tổng nghiệp vụ | Tính cả số lần gọi, retry, backoff, parse và lưu DB |

Cấu hình timeout một lần ở startup là **đúng phạm vi thiết kế của bài**. Nếu endpoint cần timeout khác nhau, có thể tách client config, tạo per-request Apache `RequestConfig` ở đường transport thích hợp hoặc quản lý SLA ở adapter; không sửa request factory của singleton RestTemplate trong lúc chạy.

## 9. Thay đổi yêu cầu khi ứng dụng đang chạy: cấu hình lại thế nào cho đúng?

Có những nhu cầu hợp lệ phải thay đổi theo thời gian:

- Bearer token của service account hết hạn và cần refresh.
- API endpoint chuyển sang hostname mới.
- Timeout hoặc giới hạn pool phải điều chỉnh sau khi đo tải.
- Interceptor quan sát được thêm khi thay đổi tiêu chuẩn tracing.
- Chứng chỉ TLS/mTLS được xoay vòng.
- Một đối tác cần bật/tắt retry hoặc circuit breaker.

**Không phải nhu cầu nào cũng có cách xử lý giống nhau.** Phân biệt giữa *dữ liệu động* và *cấu hình transport*:

| Nhu cầu | Cách xử lý ưu tiên | Vì sao |
|---|---|---|
| Token thay đổi theo request/user | Header trên `HttpEntity` mới mỗi call | Không rò rỉ token giữa thread |
| Service token refresh định kỳ | Token provider thread-safe, interceptor chỉ đọc token hiện thời | Không thay danh sách interceptor runtime |
| Correlation ID theo request | Header mới hoặc interceptor stateless | Không dùng field chung ghi request ID |
| Endpoint host/version thay đổi | Cấu hình đã kiểm soát, tạo client config mới theo lifecycle khi cần | Tránh thay URI handler trong lúc request đang dựng |
| Pool/TLS/proxy/timeout thay đổi | Tạo transport/client mới, chuyển traffic có kiểm soát, đóng cũ sau khi hết request | Tránh race và đóng kết nối đang dùng |
| Thay converter/error policy | Chuẩn bị RestTemplate mới trước khi công bố hoặc restart/redeploy | Bảo toàn hành vi đồng nhất cho request đang chạy |

### Nếu phải thay nóng một cấu hình

Một chiến lược hợp lý ở mức kiến trúc là **tạo client mới đã cấu hình hoàn chỉnh**, sau đó chuyển những request mới sang instance mới theo một cơ chế publication/thread-safe được thiết kế riêng. Các request đang chạy tiếp tục sử dụng instance/transport cũ cho đến khi hoàn tất; chỉ đóng pool cũ sau khi hết tham chiếu đang dùng. Việc chuyển đổi không nên thực hiện bằng chuỗi `setInterceptors`, `setRequestFactory`, `setErrorHandler` trên cùng đối tượng.

Đây là bài toán quản lý lifecycle lớn hơn RestTemplate: phải xử lý in-flight requests, rollback cấu hình, metrics, TLS/secret rotation và cancellation. Với nhiều ứng dụng, **redeploy cấu hình mới trong một vòng rollout có kiểm soát** đơn giản và ít rủi ro hơn tự viết cơ chế hot swap.

### ThreadLocal không phải giải pháp mặc định

Một interceptor đọc token từ `ThreadLocal` chỉ phù hợp nếu hệ thống đã kiểm soát rõ context propagation, cleanup và thread model. Với async boundaries, thread pools hoặc virtual threads, việc giả định mọi phần của request luôn chạy trên một thread có thể sai. Ưu tiên **truyền token/request context tường minh** trong dữ liệu request hoặc dùng cơ chế security context propagation được framework hỗ trợ và kiểm thử.

## 10. Phân biệt RestTemplate, RestClient, WebClient và JDK HttpClient

Với Spring Framework 6.1 và Spring Boot 3.3, dự án có thể chọn nhiều loại HTTP client:

| Client | Mô hình | Quy tắc chia sẻ/cấu hình cốt lõi |
|---|---|---|
| **RestTemplate** | Đồng bộ, API truyền thống của Spring | Chuẩn bị cấu hình trước khi chia sẻ; tránh đồng thời mutate setters/lists; transport phải dùng an toàn |
| **RestClient** | Đồng bộ, fluent API từ Spring Framework 6.1 | Xây một instance từ builder đã cấu hình và tái sử dụng; đặt dữ liệu động theo request |
| **WebClient** | Reactive, trả `Mono`/`Flux` | Tạo từ builder và tái sử dụng; cấu hình connector/codec/filter trước khi chia sẻ |
| **JDK HttpClient** | Đồng bộ `send` hoặc bất đồng bộ `sendAsync` | Xây client rồi dùng lại; request riêng là `HttpRequest`; connect timeout nằm ở builder client |

`RestTemplate` vẫn có thể dùng trong Spring Framework 6.1 và là lựa chọn hợp lý để **duy trì hệ thống đang vận hành ổn định**. `RestClient` cung cấp cú pháp fluent cho code đồng bộ mới; không cần di trú ồ ạt chỉ vì ứng dụng dùng Spring 6.1. Khi cần xử lý luồng reactive, `WebClient` phù hợp hơn, nhưng không nên đổi sang reactive chỉ để né lỗi do mutate cấu hình của một singleton RestTemplate.

Nguyên tắc chung của cả bốn: **client được cấu hình rõ một lần; từng request có dữ liệu riêng; transport/pool có lifecycle có chủ đích**.

## 11. RestTemplate đồng bộ và Java 21 virtual threads

Java 21 cung cấp virtual threads, cho phép nhiều tác vụ đồng bộ chờ I/O tồn tại với chi phí thread nhỏ hơn trong điều kiện thích hợp. Điều này **không làm việc sửa cấu hình RestTemplate đồng thời trở nên an toàn**.

Ví dụ với nhiều virtual threads cùng gọi một bean RestTemplate:

```text
Virtual thread A -> RestTemplate dùng chung -> Request A
Virtual thread B -> RestTemplate dùng chung -> Request B
Virtual thread C -> RestTemplate dùng chung -> Request C
                        │
                        ▼
               HTTP transport / pool
                        │
                        ▼
              API đối tác có quota
```

Nếu các thread đều chỉ gọi `exchange(...)` với URI/headers riêng và các thành phần dùng chung được thiết kế an toàn, mô hình chia sẻ có thể hoạt động tốt. Nhưng nếu một thread sửa `setInterceptors(...)` hoặc pool bị cạn, virtual threads không giải quyết race condition hoặc giới hạn upstream.

Cần duy trì:

- Giới hạn đồng thời theo dịch vụ/route.
- Connection request timeout, connect timeout và response timeout ở transport phù hợp.
- Deadline toàn nghiệp vụ, xử lý timeout/HTTP status riêng.
- Retry có giới hạn và idempotency theo operation.
- Quan sát pool, latency p95/p99, lỗi JSON/HTTP và request concurrency.

Virtual threads là lựa chọn về **thực thi tác vụ đồng bộ**, không phải cơ chế thay thế kiểm soát trạng thái dùng chung.

## 12. Lỗi và retry: không che giấu bởi cấu hình dùng chung

Một RestTemplate dùng chung có thể phục vụ nhiều endpoint, nhưng cách ánh xạ lỗi phải rõ ở ranh giới adapter.

| Tình huống | Loại lỗi ban đầu | Hành động |
|---|---|---|
| `404` ở Inventory API | HTTP error hoặc kết quả không tìm thấy theo contract | Không tự coi là network failure |
| `429` | HTTP rate limiting | Điều tiết, tôn trọng `Retry-After` nếu phù hợp |
| `503` | HTTP server unavailable | Retry có giới hạn với GET nếu còn deadline |
| TCP/TLS failure | Transport error (thường qua `ResourceAccessException`) | Xem nguyên nhân; không tự sửa TLS để “chạy được” |
| Connect/read timeout | Transport timeout theo request factory | Không kết luận request có tác dụng phụ đã thất bại |
| `200` với HTML thay JSON | Media type/deserialize error | Báo vi phạm hợp đồng |
| JSON có `available=-1` | Business/schema validation error | Không dùng dữ liệu sai |
| `POST /payments` timeout | Kết quả tác dụng phụ chưa xác định | Giữ idempotency key, đối soát; tránh thanh toán trùng |

Không nên thay `setErrorHandler(...)` để “tạm cho qua” một `404` ở một endpoint, vì nó ảnh hưởng mọi request dùng chung client. Hãy chuẩn hóa error model ở adapter và ánh xạ theo method/endpoint một cách có chủ đích.

Spring Boot có thể cấu hình metrics/tracing, tùy dependency và builder được dùng. Một interceptor quan sát nên là thread-safe, không log dữ liệu nhạy cảm và không làm hỏng response body. **Không cho rằng chia sẻ RestTemplate tự cung cấp retry, circuit breaker hoặc connection pool tốt**; mỗi thành phần cần thiết kế và kiểm thử riêng.

## 13. Kiểm thử tái sử dụng và phát hiện lỗi cấu hình động

Không thể kết luận “thread-safe” chỉ vì một unit test tuần tự thành công. Cần kiểm thử **nhiều request đồng thời trên cùng instance**, đồng thời xác minh chính sách cấu hình không bị sửa khi chạy.

### 13.1. Ma trận kiểm thử

| Kịch bản | Điều cần xác nhận |
|---|---|
| Một RestTemplate, 100 GET đồng thời | Kết quả đúng theo SKU; không lẫn headers/body giữa request |
| Hai caller mang token khác nhau | Server nhận đúng token gắn với request tương ứng |
| Correlation ID khác nhau | Không bị ghi đè bởi request khác |
| Một request timeout, request khác thành công | Không có thay đổi timeout/error handler toàn cục giữa hai call |
| Pool 5 connections, 30 request đồng thời | Có chờ lease/giới hạn đồng thời đúng; không leak connection |
| Response `4xx`/`5xx` | Error mapping thống nhất qua nhiều thread |
| Response JSON sai schema | Không trả dữ liệu mặc định sai nghiệp vụ |
| Gọi API qua hai đối tác có cấu hình khác | Mỗi adapter dùng đúng RestTemplate/transport được định danh |
| Token service refresh đồng thời | Token provider thread-safe; không viết token vào field chia sẻ không bảo vệ |
| Xoay pool/endpoint khi có request đang chạy | Request cũ không bị đóng tài nguyên sớm; client mới nhận config mới |
| Logging/trace dưới tải | Không lộ bearer token; không lẫn request ID |
| Thay converter/error handler bằng code runtime | Test kiến trúc bắt được thao tác mutate ngoài startup |

### 13.2. Kịch bản bắt lỗi token leakage

Chuẩn bị một mock HTTP server có endpoint `/v1/whoami` trả lại một mã caller sau khi xác thực (chỉ dùng test token, không dùng token thật). Chạy nhiều request xen kẽ:

```text
Thread A: token-A, request-01
Thread B: token-B, request-02
Thread A: token-A, request-03
Thread B: token-B, request-04
...
```

Với thiết kế đúng, mỗi request có `HttpHeaders` riêng và upstream luôn nhận token đi kèm đúng request. Với anti-pattern `setInterceptors(...)` theo token, test có thể phát hiện token A/B bị tráo khi thread scheduling thay đổi.

Test nên dùng barrier/latch để tạo concurrency có kiểm soát, không phụ thuộc hoàn toàn vào `Thread.sleep()`. Khi chạy CI, có thể lặp lại nhiều vòng hoặc dùng công cụ stress test thích hợp; một lần chạy không gặp race **không chứng minh thiết kế là an toàn**.

### 13.3. MockRestServiceServer chỉ nên bind trên instance test riêng

Spring Test cung cấp `MockRestServiceServer` để mô phỏng request/response của RestTemplate. Khi bind server mock vào RestTemplate, cơ chế test có thể **thay đổi request factory** của instance đó. Vì vậy:

1. Tạo RestTemplate riêng trong test.
2. Bind `MockRestServiceServer` **trước khi** cho các thread test dùng client.
3. Không bind mock vào singleton đang phục vụ request thật hoặc đang được test khác sử dụng đồng thời.
4. Dùng HTTP mock server thật ở tầng mạng khi cần xác minh connection pool, TLS, timeout hoặc concurrency của transport.

Đặc biệt, mock chỉ trả body JSON trong bộ nhớ không chứng minh việc tái sử dụng TCP connections hoặc pool hoạt động đúng.

### 13.4. Test kiến trúc: cấm mutation sau startup

Có thể định nghĩa một quy ước dự án: chỉ một package cấu hình được gọi `setRequestFactory`, `setInterceptors`, `setErrorHandler`, `setMessageConverters`, `setUriTemplateHandler`. Mọi adapter nghiệp vụ chỉ được gọi các HTTP operation như `exchange`, `getForEntity`, `postForEntity` hoặc `execute`.

Các kiểm tra có thể gồm code review, static analysis/architecture tests và kiểm thử concurrency. Không cần khóa `synchronized` toàn bộ RestTemplate để “chữa” việc thay cấu hình sai chỗ: điều đó làm giảm khả năng đồng thời và không giải quyết nhu cầu giữ request context riêng.

## 14. Tình huống tổng hợp: một hệ thống có nhiều tenant và hai upstream

Một ứng dụng Spring Boot 3.3 tích hợp:

- Inventory API: `GET /stock`; token theo người dùng/tenant; request nhanh.
- Payment API: `POST /payments`; token của service account; yêu cầu idempotency và đối soát.
- Cả hai phải tuân theo deadline, retry policy và quan sát độc lập.

**Thiết kế không tốt:**

```text
globalRestTemplate (singleton)
    ├── setRequestFactory(shortTimeout) khi gọi Inventory
    ├── setRequestFactory(longTimeout) khi gọi Payment
    ├── setInterceptors(tokenTenantA) khi tenant A gọi
    ├── setInterceptors(tokenTenantB) khi tenant B gọi
    └── setErrorHandler(...) khác nhau theo mỗi endpoint
```

Kết quả có thể là token lẫn tenant, một payment call nhận timeout không đúng chính sách, interceptor quan sát biến mất hoặc HTTP status được ánh xạ không nhất quán.

**Thiết kế hợp lý:**

```mermaid
flowchart TB
    A["InventoryGateway"] --> B["Inventory RestTemplate<br/>config cố định"]
    C["PaymentGateway"] --> D["Payment RestTemplate<br/>config cố định"]
    E["Request context A"] --> F["HttpEntity A<br/>token A, headers A"]
    G["Request context B"] --> H["HttpEntity B<br/>token B, headers B"]
    F --> A
    H --> A
    B --> I["Pool / transport Inventory"]
    D --> J["Pool / transport Payment"]
    K["Payment request DTO<br/>idempotency key"] --> C
```

Các bước thực hiện:

1. Tạo hai bean có tên rõ ràng khi ứng dụng startup; mỗi bean dùng request factory/transport phù hợp.
2. Cấu hình converter, interceptor, error handler, timeout, TLS, pool và quan sát trước khi đưa bean vào hoạt động.
3. InventoryGateway nhận token và SKU từ request context, tạo `URI`, `HttpHeaders`, `HttpEntity` riêng cho mỗi call.
4. PaymentGateway dùng credential provider phù hợp, tạo idempotency key theo **ý định giao dịch**, không sinh khóa mới mỗi lần retry.
5. Không gọi setter cấu hình RestTemplate trong các phương thức `getStock` hoặc `createPayment`.
6. Giới hạn concurrency và deadline toàn luồng; phân biệt HTTP status với lỗi mạng/timeout và lỗi giải mã.
7. Khi cần đổi transport, tạo phiên bản client mới và rollout có kiểm soát để request đang chạy không bị ảnh hưởng.
8. Viết concurrency/integration tests, đo pool lease, timeout, số connection, token isolation và trace correlation.

**Điểm cần nhớ:** cấu hình singleton và request data độc lập cho phép tái sử dụng mà không phải đánh đổi an toàn giữa caller. Tách client theo đối tác cũng giúp cô lập rủi ro bảo mật và vận hành.

## 15. Câu hỏi tự kiểm tra

1. Vì sao RestTemplate có thể dùng chung khi cấu hình cố định nhưng không được coi là an toàn khi sửa interceptor/converter đồng thời?
2. Khác biệt giữa tái sử dụng RestTemplate và tái sử dụng TCP connection nằm ở tầng nào?
3. Vì sao không nên gọi `setInterceptors(...)` theo bearer token của từng user?
4. Cách truyền token động bằng `HttpEntity`/`HttpHeaders` giải quyết race condition như thế nào?
5. Nếu Inventory và Payment cần timeout/TLS khác nhau, nên thay một RestTemplate liên tục hay tạo client cấu hình riêng?
6. Trong Spring Boot 3.3, `RestTemplateBuilder` và `RestTemplate` bean có vai trò khác nhau thế nào?
7. Vì sao một interceptor stateless có thể được nhiều thread gọi mà không phải giữ field `currentToken`?
8. Tại sao việc sửa danh sách trả về từ `getMessageConverters()` lúc runtime vẫn nguy hiểm dù không gọi setter?
9. Một RestTemplate singleton có tự bảo đảm pool tối ưu không? Ai quản lý pool và lifecycle?
10. Khi thay nóng TLS/timeout, tại sao cần giữ client/connection manager cũ cho request đang chạy?
11. Vì sao `MockRestServiceServer` không nên bind vào shared RestTemplate đang được dùng bởi thread khác?
12. Khi GET Inventory trả `404` và POST Payment timeout, vì sao không thể xử lý hai lỗi bằng một retry policy?
13. Virtual threads trong Java 21 có làm việc sửa cấu hình RestTemplate giữa nhiều request trở nên an toàn không?
14. Một test tuần tự có phát hiện được lẫn token giữa hai tenant không? Cần test concurrency như thế nào?
15. Nên quan sát những metric nào để chứng minh việc tái sử dụng client/pool không gây nghẽn tài nguyên?

**Ghi nhớ:** `RestTemplate` được dùng hiệu quả như **một client đã hoàn tất cấu hình và được chia sẻ**. Điều không an toàn là **thay đổi cấu hình của chính instance đang phục vụ request** hoặc lưu dữ liệu theo request vào thành phần dùng chung. Hãy tạo bean và transport ở startup, quản lý vòng đời connection pool riêng, truyền URI/header/token/body bằng đối tượng per request, giữ interceptor/converter/error handler thread-safe, và dùng concurrency tests để phát hiện rò rỉ trạng thái. Cách này giúp hệ thống tích hợp HTTP trên Java 21 và Spring Boot 3.3 duy trì đúng xác thực, timeout, xử lý lỗi, quan sát và an toàn nghiệp vụ dưới tải.
