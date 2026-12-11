# onStatus và defaultStatusHandler để xử lý lỗi trong Spring RestClient

Một ứng dụng tích hợp dịch vụ có thể nhận **404 Not Found** khi tài nguyên không tồn tại, **409 Conflict** khi có xung đột trạng thái, **429 Too Many Requests** khi vượt quota hoặc **503 Service Unavailable** khi upstream quá tải. Những trường hợp này đều đã có **HTTP response**, nhưng không nên được xử lý bằng một quy tắc chung như “cứ khác 200 là retry”. Ngược lại, lỗi DNS, TLS, connect timeout hay JSON không hợp lệ có thể không phải lỗi HTTP status.

**Spring RestClient** cho phép xây request bằng API fluent và xử lý status ở hai cấp:

- **onStatus(...)**: quy tắc cho **một lần gọi qua retrieve()**.
- **defaultStatusHandler(...)**: quy tắc **mặc định trên RestClient.Builder**, dùng chung cho những lần gọi của client.

Bài thuộc chương **Spring RestClient** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, nhằm thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, phương thức, phản hồi, xác thực, timeout, retry và quản lý kết nối. Trọng tâm của bài là **giữ nguyên ý nghĩa lỗi từ upstream**, ánh xạ về lỗi nghiệp vụ phù hợp và không để status handler vô tình gây retry hoặc rò rỉ dữ liệu.

Sau khi học, bạn có thể:

1. Phân biệt **HTTP status error**, **transport exception**, lỗi **deserialize** và lỗi nghiệp vụ.
2. Nắm cách **retrieve()** xử lý 4xx/5xx mặc định và cách tùy chỉnh bằng **onStatus**.
3. Cấu hình **defaultStatusHandler** cho upstream, hiểu thứ tự ưu tiên handler.
4. Thiết kế exception có **status, Retry-After, request ID** mà không lộ token/body nhạy cảm.
5. Dùng **exchange()** khi cần kiểm soát mọi response, đặc biệt khi **404 là một giá trị**; hiểu rằng status handlers của retrieve không áp dụng cho exchange.
6. Phối hợp retry với idempotency, giới hạn thời gian, backoff, jitter và tài nguyên.
7. Kiểm thử handler precedence và error mapping bằng **MockRestServiceServer**, rồi xác nhận timeout/redirect bằng transport thật.

> **Phiên bản:** RestClient có từ **Spring Framework 6.1**. Ví dụ dùng Java 17+, Spring Framework 6.1/6.2 và JSON converter tương thích. Các API có thể thay đổi theo phiên bản; hãy đối chiếu JavaDoc của dependency đang chạy. Tên **api.example.com** chỉ dùng để minh họa.

## 1. Những loại lỗi cần phân biệt trước khi viết handler

Một logical HTTP call gồm nhiều bước:

~~~mermaid
flowchart TD
    A["Xây request: URI, header, body"] --> B["DNS, pool, TCP, TLS"]
    B -->|"Không kết nối được"| T["Transport exception, thường không có status"]
    B -->|"Kết nối thành công"| C["Gửi request và chờ response"]
    C -->|"Timeout hoặc reset"| T
    C -->|"Có HTTP response"| D{"HTTP status"}
    D -->|"2xx"| E["Đọc và giải mã response body"]
    D -->|"4xx / 5xx"| F["Status handler"]
    D -->|"Status khác"| G["Xử lý theo HTTP và contract"]
    E -->|"Codec/JSON lỗi"| H["Decode exception"]
    E -->|"Đúng format"| I["DTO / ResponseEntity"]
    F --> J["Lỗi nghiệp vụ / upstream HTTP"]
~~~

| Trường hợp | Có response? | Nên xử lý ở đâu? |
| --- | --- | --- |
| **400, 401, 403, 404** | Có | Status handler hoặc chính sách lỗi của gateway. |
| **409, 412, 422** | Có | Domain error, validation/concurrency control. |
| **429, 502, 503, 504** | Có | Status handler phân loại, tầng retry/rate limit quyết định tiếp. |
| **Connect timeout, DNS/TLS lỗi** | Thường không | Bắt transport exception riêng. |
| **200 nhưng JSON sai** | Có status thành công | Xử lý codec/contract error, không gán 503 giả. |
| **200 rồi response body bị cắt** | Có headers, body không hoàn tất | Xử lý lỗi khi đọc body, không coi là thành công. |

**onStatus và defaultStatusHandler chỉ làm việc khi HTTP response đã có status để đối chiếu**. Chúng không thay thế request factory, timeout, TLS, validation hay error handling của serializer.

## 2. Hành vi mặc định của retrieve()

Một lời gọi đơn giản:

~~~java
import org.springframework.web.client.RestClient;

record ProductDto(String id, String name, long stock) {}

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

ProductDto product = client.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .body(ProductDto.class);
~~~

**get().uri(...)** tạo request. **retrieve()** tạo **ResponseSpec** để chọn cách đọc response và khai báo status handlers. Lệnh **body(ProductDto.class)** thực thi lấy và giải mã body theo message converter.

Mặc định, với response **4xx/5xx**, **retrieve()** thường ném một **RestClientResponseException** hoặc lớp con tương ứng. Do đó, **body(ProductDto.class)** không mặc nhiên trả một DTO lỗi cho response 404/503. Ví dụ:

~~~java
import org.springframework.web.client.RestClientResponseException;

try {
    ProductDto value = client.get()
            .uri("/v1/products/{id}", "SKU-42")
            .retrieve()
            .body(ProductDto.class);
    // Xử lý value nếu request thành công.
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");
    // Phân loại lỗi HTTP, không tự retry mọi status.
}
~~~

**4xx/5xx không giống lỗi mạng**. Khi không kết nối được, Spring thường phát sinh lỗi request/transport, ví dụ **ResourceAccessException**. Khi body có JSON sai, exception có thể xuất hiện từ converter dù status ban đầu là 200.

### 2.1. toEntity không bỏ qua status handlers

~~~java
import org.springframework.http.ResponseEntity;

ResponseEntity<ProductDto> result = client.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .toEntity(ProductDto.class);
~~~

**toEntity** cho biết status, headers và body **nếu đường retrieve hoàn thành bình thường**. Nhưng với 404/503, handler có thể ném exception trước khi trả ResponseEntity. Vì vậy, không dùng toEntity làm cách để nhận mọi response lỗi dưới dạng một giá trị.

### 2.2. Bảng exception cần biết

| Kiểu | Nguồn | Thông tin thường có |
| --- | --- | --- |
| **HttpClientErrorException** | HTTP 4xx với default error handling | Status, response headers và error body nếu được đọc. |
| **HttpServerErrorException** | HTTP 5xx | Status, headers và error body nếu được đọc. |
| **RestClientResponseException** | Lớp cơ sở cho nhiều HTTP status exceptions | Có status và có thể có headers/body. |
| **ResourceAccessException** | Lỗi I/O khi gửi/nhận | Cause transport, thường không có status. |
| **RestClientException** khác | Codec, contract hoặc client API | Cần xem cause; không coi mọi instance là retryable. |
| **Custom domain exception** | onStatus/defaultStatusHandler do ứng dụng khai báo | Status/metadata do chính code ứng dụng giữ lại. |

Không bắt **Exception** chung để chuyển tất cả thành 503, vì hành vi này làm mất thông tin lỗi và có thể khiến tầng trên retry cả request sai.

## 3. onStatus: chính sách riêng cho một lời gọi

**ResponseSpec.onStatus** có overload nhận:

- **Predicate&lt;HttpStatusCode&gt;** để chọn status.
- **ResponseSpec.ErrorHandler** để phản ứng khi status phù hợp; handler nhận **request** và **ClientHttpResponse**.

Ví dụ ánh xạ 404:

~~~java
final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String id) {
        super("Product not found: " + id);
    }
}

String id = "SKU-42";

ProductDto product = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new ProductNotFoundException(id);
                })
        .body(ProductDto.class);
~~~

**onStatus** ở đây chỉ xử lý 404 cho request đang thực hiện. Với 200, handler không chạy; với 429 hay 503, handler này cũng không khớp, nên cơ chế tiếp theo hoặc mặc định xử lý chúng.

### 3.1. Phân nhóm status bằng predicate

~~~java
import org.springframework.http.HttpStatusCode;

String report = client.get()
        .uri("/v1/reports/{id}", reportId)
        .retrieve()
        .onStatus(
                HttpStatusCode::is5xxServerError,
                (request, response) -> {
                    throw new IllegalStateException(
                            "Report upstream HTTP "
                            + response.getStatusCode().value());
                })
        .body(String.class);
~~~

**is5xxServerError** khớp **mọi 5xx**. Nếu code dự định retry 502/503/504 nhưng không retry 501, hãy dùng predicate cụ thể; **nhóm status dùng để ánh xạ lỗi** không nhất thiết là nhóm status được phép retry.

### 3.2. 409 và 412 là xung đột trạng thái, không phải transient error

~~~java
final class UpstreamConflictException extends RuntimeException {
    private final int status;

    UpstreamConflictException(int status) {
        super("Upstream conflict: HTTP " + status);
        this.status = status;
    }

    int status() {
        return status;
    }
}

OrderDto order = client.put()
        .uri("/v1/orders/{id}", orderId)
        .header("If-Match", etag)
        .body(updateRequest)
        .retrieve()
        .onStatus(
                code -> code.value() == 409 || code.value() == 412,
                (request, response) -> {
                    throw new UpstreamConflictException(
                            response.getStatusCode().value());
                })
        .body(OrderDto.class);
~~~

Ở ví dụ này, **OrderDto**, **orderId**, **etag** và **updateRequest** thuộc ứng dụng. **If-Match** có thể giúp phát hiện concurrent update, nhưng khi 412 xảy ra, caller cần làm mới dữ liệu hoặc giải quyết xung đột, không retry cùng yêu cầu vô điều kiện.

### 3.3. Handler có thể đọc status và headers

Để lấy tín hiệu phục vụ retry/rate limit:

~~~java
.onStatus(
        code -> code.value() == 429,
        (request, response) -> {
            int status = response.getStatusCode().value();
            String retryAfter =
                    response.getHeaders().getFirst("Retry-After");
            String requestId =
                    response.getHeaders().getFirst("X-Request-Id");

            throw new UpstreamHttpException(
                    status, retryAfter, requestId);
        })
~~~

Đây là một đoạn fluent rút gọn dùng sau **retrieve()** và trước **body()/toEntity()**. **UpstreamHttpException** được định nghĩa ở phần 5. Handler nên giữ metadata quan trọng, không nhất thiết phải đọc hoặc log toàn bộ error body.

## 4. defaultStatusHandler: policy cho toàn bộ RestClient

Một gateway có hàng chục endpoint tới cùng upstream. Nếu mọi nơi đều cần phân loại 429 và 503, copy **onStatus** vào từng method khiến policy không nhất quán. Dùng **RestClient.Builder.defaultStatusHandler**:

~~~java
import org.springframework.web.client.RestClient;

RestClient partnerClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(
                status -> status.value() == 429,
                (request, response) -> {
                    throw new UpstreamHttpException(
                            429,
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .defaultStatusHandler(
                status -> status.value() == 502
                        || status.value() == 503
                        || status.value() == 504,
                (request, response) -> {
                    throw new UpstreamHttpException(
                            response.getStatusCode().value(),
                            response.getHeaders().getFirst("Retry-After"),
                            response.getHeaders().getFirst("X-Request-Id"));
                })
        .build();
~~~

Các request thực hiện qua **partnerClient.get()/post()/put()...retrieve()** có thể tận dụng cùng quy tắc. Mã số gốc được giữ lại, giúp tầng ứng dụng phân biệt 502, 503 và 504.

**defaultStatusHandler không phải retry engine**: handler chỉ phân loại status và có thể ném exception. Quyết định retry thuộc tầng biết method, idempotency, body có thể replay và deadline.

### 4.1. Thứ tự ưu tiên giữa các handler

Với đường **retrieve()**, thứ tự áp dụng như sau:

1. **onStatus** gắn trên request hiện tại.
2. Các **defaultStatusHandler** trên builder, **theo thứ tự đăng ký**.
3. Xử lý lỗi mặc định của RestClient cho những 4xx/5xx chưa được handler trước đó xử lý.

**Handler đầu tiên có predicate khớp được dùng**, không phải mọi handler cùng khớp đều chạy lần lượt.

Ví dụ cấu hình **sai thứ tự** nếu muốn 429 có exception chuyên biệt:

~~~java
RestClient client = RestClient.builder()
        .defaultStatusHandler(
                code -> code.is4xxClientError(),
                (req, res) -> {
                    throw new IllegalStateException("Generic 4xx");
                })
        .defaultStatusHandler(
                code -> code.value() == 429,
                (req, res) -> {
                    throw new IllegalStateException("Rate limited");
                })
        .build();
~~~

Với 429, handler **4xx tổng quát** ở trước đã khớp nên handler 429 ở sau **không có cơ hội chạy**. Đặt **429 trước 4xx tổng quát**.

Ngược lại, **onStatus 404 riêng** của một request có thể được ưu tiên trước default 4xx tổng quát:

~~~java
ProductDto product = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                code -> code.value() == 404,
                (req, res) -> {
                    throw new ProductNotFoundException(id);
                })
        .body(ProductDto.class);
~~~

Đây là cách kết hợp chính sách **chung theo upstream** và ngoại lệ **riêng theo endpoint**, không cần tạo client hoàn toàn mới cho mỗi lần gọi.

### 4.2. Overload dùng ResponseErrorHandler

RestClient.Builder còn hỗ trợ **defaultStatusHandler(ResponseErrorHandler)**, hữu ích khi có logic xử lý lỗi kiểu RestTemplate đã được định nghĩa:

~~~java
import org.springframework.web.client.DefaultResponseErrorHandler;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .defaultStatusHandler(new DefaultResponseErrorHandler())
        .build();
~~~

Với overload này, Spring dùng **hasError** của ResponseErrorHandler để quyết định response có khớp và dùng **handleError** để xử lý. Khi logic mới chỉ cần vài status đặc thù, **Predicate + ErrorHandler** thường dễ đọc và dễ kiểm thử hơn.

### 4.3. Cấu hình client theo từng upstream

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
class PartnerConfiguration {
    @Bean
    RestClient partnerRestClient(RestClient.Builder builder) {
        return builder
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        code -> code.value() == 429,
                        (req, res) -> {
                            throw new UpstreamHttpException(
                                    429,
                                    res.getHeaders().getFirst("Retry-After"),
                                    res.getHeaders().getFirst("X-Request-Id"));
                        })
                .build();
    }
}
~~~

**RestClient.Builder** là đối tượng cấu hình mutable; hãy hoàn thành cấu hình trước khi chia sẻ client. Trong production, **baseUrl** phải đến từ cấu hình tin cậy, credential từ provider được quản lý, không hard-code. Nếu nhiều upstream có chính sách TLS, proxy, token, timeout hoặc lỗi khác nhau, hãy dùng **gateway/client riêng theo ranh giới tin cậy**.

## 5. Định nghĩa exception có cấu trúc

Thay vì ném **IllegalStateException("HTTP failed")** cho mọi lỗi, exception gateway nên giữ:

- **Mã HTTP chính xác**, không thay mọi status bằng 500.
- **Retry-After** nếu upstream cung cấp.
- **Request ID/correlation ID** từ upstream khi có.
- Tên upstream hoặc route template ở tầng gateway/metrics.
- Phân loại lỗi transport/HTTP/decode khác nhau, và attempt count ở tầng retry.

~~~java
public final class UpstreamHttpException extends RuntimeException {
    private final int status;
    private final String retryAfter;
    private final String upstreamRequestId;

    public UpstreamHttpException(
            int status, String retryAfter, String upstreamRequestId) {
        super("Upstream returned HTTP " + status);
        this.status = status;
        this.retryAfter = retryAfter;
        this.upstreamRequestId = upstreamRequestId;
    }

    public int status() {
        return status;
    }

    public String retryAfter() {
        return retryAfter;
    }

    public String upstreamRequestId() {
        return upstreamRequestId;
    }
}
~~~

Exception trên **không chứa Authorization, Cookie, query token hay error body** trong message. Exception thường đi vào log hoặc telemetry; nếu nhúng payload nhạy cảm, nó có thể bị lộ.

### 5.1. Status và body lỗi không phải một thứ

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: partner-42

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

Status/headers thường đủ để phân loại lỗi. Error body có thể là JSON, HTML từ gateway, plain text, rỗng hoặc chứa dữ liệu nhạy cảm. Nếu cần đọc:

1. Giới hạn số byte tiêu thụ (ví dụ 4 KiB/16 KiB cho một summary).
2. Kiểm tra Content-Type và charset, xử lý JSON lỗi.
3. Sanitize PII, token, địa chỉ nội bộ trước khi ghi log.
4. Không chặn quá lâu khi upstream gửi body chậm hoặc không kết thúc.
5. Không sử dụng body lỗi làm bằng chứng duy nhất để quyết định retry.

### 5.2. Handler tự đọc body có thể làm mất dữ liệu cho decoder

**ClientHttpResponse.getBody()** là stream, thông thường chỉ có thể đọc tuần tự. Nếu **onStatus** đọc hết body rồi **kết thúc bình thường**, bước **body(...)** sau đó có thể gặp nội dung đã bị tiêu thụ. Không dùng **readAllBytes()** vô giới hạn trong status handler.

Thiết kế đơn giản hơn:

~~~java
.onStatus(
        HttpStatusCode::isError,
        (request, response) -> {
            throw new UpstreamHttpException(
                    response.getStatusCode().value(),
                    response.getHeaders().getFirst("Retry-After"),
                    response.getHeaders().getFirst("X-Request-Id"));
        })
~~~

Đây là một đoạn cấu hình fluent, cần nằm giữa **retrieve()** và **body()/toEntity()**. Nếu muốn parse lỗi có cấu trúc, dùng helper bounded-read với contract rõ ràng, tránh giữ toàn bộ nội dung không tin cậy.

## 6. Handler không ném exception có nghĩa gì?

Một **ErrorHandler** có thể không ném exception:

~~~java
String raw = client.get()
        .uri("/v1/products/{id}", id)
        .retrieve()
        .onStatus(
                code -> code.value() == 404,
                (req, res) -> {
                    // Chủ động không ném.
                })
        .body(String.class);
~~~

Khi 404 khớp handler rỗng, mặc định 404 đã được xem như được xử lý tại tầng status. **retrieve() vẫn có thể tiếp tục chuyển đổi body sang String**. Nó **không tự động trả Optional.empty()** và không tự tạo DTO fallback.

Nếu 404 trả body lỗi JSON khác với DTO thành công, dùng handler rỗng có thể gây nhầm lẫn hoặc lỗi decode. Bạn cần trả lời:

- Caller có cần biết **404 khác 200** không?
- Response 404 có body hay không, định dạng gì?
- Có muốn trả Optional.empty() thực sự?
- Có đang áp dụng chính sách rỗng này quá rộng cho nhiều endpoint?

Khi 404 là một giá trị nghiệp vụ bình thường, **exchange(...)** thường rõ ràng hơn.

## 7. exchange(): khác retrieve() ở chỗ quan trọng

**RestClient.exchange(...)** cho phép callback truy cập request/response và tự quyết định cách xử lý. **Các status handler khai báo cho retrieve, bao gồm onStatus và defaultStatusHandler, không được áp dụng cho exchange.**

Ví dụ dùng 404 làm kết quả **Optional.empty()**:

~~~java
import java.util.Optional;
import com.fasterxml.jackson.databind.ObjectMapper;

record ProductDto(String id, String name, long stock) {}
ObjectMapper mapper = new ObjectMapper();

Optional<ProductDto> product = client.get()
        .uri("/v1/products/{id}", id)
        .exchange((request, response) -> {
            int code = response.getStatusCode().value();

            if (code == 404) {
                return Optional.empty();
            }
            if (code < 200 || code >= 300) {
                throw new UpstreamHttpException(
                        code,
                        response.getHeaders().getFirst("Retry-After"),
                        response.getHeaders().getFirst("X-Request-Id"));
            }

            // Chỉ dùng cho JSON nhỏ và response có body theo contract.
            ProductDto value = mapper.readValue(
                    response.getBody(), ProductDto.class);
            return Optional.of(value);
        });
~~~

Code trên minh họa **quyết định dựa trên status trước khi đọc body**. Với response **204 No Content**, không nên cố parse ProductDto; cần thêm nhánh theo contract. Với body lớn, nên đọc có giới hạn hoặc dùng cơ chế streaming phù hợp.

### 7.1. So sánh hai cách xử lý response

| Tiêu chí | **retrieve()** | **exchange()** |
| --- | --- | --- |
| API | Cấp cao: body, toEntity | Cấp thấp hơn: callback trực tiếp |
| **onStatus** | Có tác dụng | Không áp dụng |
| **defaultStatusHandler** | Có tác dụng | Không áp dụng |
| 4xx/5xx mặc định | Thường gây RestClientResponseException | Caller tự kiểm tra |
| Convert DTO | Spring message converter qua body/toEntity | Callback tự chọn cách đọc/parse |
| 404 như Optional.empty | Không tự động; cần handling riêng | Tự xử lý trực tiếp |
| Rủi ro chính | Handler đọc body sai hoặc quá rộng | Quên kiểm tra status, đọc body vô hạn, bỏ qua luật chung |

Trong **exchange()**, đừng trả thẳng InputStream ra ngoài callback rồi giả định response vẫn còn mở; vòng đời response được quản lý theo callback. Đọc/stream trong phạm vi hợp lệ và giải phóng tài nguyên.

**Một defaultStatusHandler bắt buộc về chính sách không tự bảo vệ các endpoint dùng exchange**. Nếu tổ chức cần một luật xử lý status chung, phải kiểm thử và áp dụng nó ở gateway cho cả hai đường.

## 8. Mapping status theo hợp đồng API

| Status | Ý nghĩa thường gặp | Cách ứng dụng phản ứng | Retry nguyên request? |
| --- | --- | --- | --- |
| **400 Bad Request** | Request sai | Validation/contract error | Thường không |
| **401 Unauthorized** | Thiếu/sai xác thực | Kiểm tra token, không lộ credential | Không tự retry y nguyên |
| **403 Forbidden** | Thiếu quyền | Permission/config error | Không |
| **404 Not Found** | Không thấy tài nguyên | Exception hoặc Optional.empty tùy endpoint | Thường không |
| **409 Conflict** | Xung đột trạng thái | Conflict error, lấy trạng thái mới | Không retry y nguyên |
| **412 Precondition Failed** | ETag/If-Match không khớp | Xử lý optimistic locking | Không retry y nguyên |
| **422 Unprocessable Content** | Dữ liệu sai ngữ nghĩa | Domain validation | Thường không |
| **429 Too Many Requests** | Quota/rate limit | Retry-After, giảm tải | Có điều kiện |
| **500 Internal Server Error** | Lỗi server không rõ | Điều tra; có thể lặp lại do bug | Không mặc định |
| **502 Bad Gateway** | Gateway nhận upstream response bất thường | Thử lại có giới hạn nếu an toàn | Có điều kiện |
| **503 Service Unavailable** | Quá tải/bảo trì | Backoff, Retry-After, breaker | Có điều kiện |
| **504 Gateway Timeout** | Gateway không nhận đáp ứng kịp | Upstream có thể đã commit thao tác | Cẩn thận thao tác ghi |

**404 không luôn mang cùng ý nghĩa**:

- GET product trong trang tìm kiếm: có thể trả Optional.empty().
- GET required configuration: có thể là lỗi cấu hình quan trọng.
- DELETE lặp lại: 404 có thể được coi là trạng thái tài nguyên đã không tồn tại theo contract.
- GET payment status: 404 có thể cần đối soát thêm trước khi kết luận.

Chính sách default chung không nên tự chuyển **mọi 404 thành null**, vì sẽ đánh mất khác biệt nghiệp vụ.

### 8.1. 3xx, 204 và 304 không tương đương 4xx/5xx

- **204 No Content** là thành công không có body; không parse DTO.
- **304 Not Modified** gắn với conditional request và cache, không mang body mới.
- **301/302/303/307/308** có thể được transport tự theo redirect. Nếu redirect dẫn tới trang đăng nhập trả 200 HTML, code JSON có thể hỏng dù status cuối là 200.
- Không dùng status handler sau cùng để xác nhận các host trung gian được phép, vì request đã có thể được gửi đi.

## 9. Retry-After và giới hạn của retry tự động

Header **Retry-After** có hai dạng:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**30** là số giây chờ; HTTP-date chỉ thời điểm. Khi đã quyết định retry, delay có thể lấy **max(backoff có jitter, Retry-After hợp lệ)**.

Không đưa **Thread.sleep** trực tiếp vào onStatus để “giải quyết 429”. Handler không biết đầy đủ tổng deadline, idempotency, body có thể replay hay không, và có thể giữ thread/connection lâu không cần thiết.

### 9.1. Parser đơn giản, tránh overflow

~~~java
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterSupport {
    private static final Duration LARGE_HINT = Duration.ofDays(1);

    private RetryAfterSupport() {}

    public static Optional<Duration> parse(String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();
        if (value.matches("[0-9]+")) {
            BigInteger seconds = new BigInteger(value);
            BigInteger max = BigInteger.valueOf(LARGE_HINT.getSeconds());
            if (seconds.compareTo(max) > 0) {
                return Optional.of(LARGE_HINT);
            }
            return Optional.of(Duration.ofSeconds(seconds.longValueExact()));
        }

        try {
            Instant target = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME)
                    .toInstant();
            if (!target.isAfter(now)) {
                return Optional.of(Duration.ZERO);
            }
            Duration wait = Duration.between(now, target);
            return Optional.of(wait.compareTo(LARGE_HINT) > 0
                    ? LARGE_HINT : wait);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

Đây là parser minh họa **số giây và IMF-fixdate phổ biến**; nó không hỗ trợ đầy đủ mọi biến thể HTTP-date lịch sử. **LARGE_HINT** chỉ đánh dấu khoảng chờ quá lớn, không phải gợi ý giữ thread đợi cả ngày. Khi delay vượt deadline caller, dừng retry trong logical call và, nếu nghiệp vụ cho phép, dùng job trì hoãn.

| Giá trị | Điều cần xử lý |
| --- | --- |
| **30** | Chờ ít nhất 30 giây nếu còn deadline. |
| **0** | Không có yêu cầu chờ thêm; vẫn có thể dùng backoff. |
| **-1, 1.5, never** | Không phải delay-seconds hợp lệ; dùng policy fallback hoặc dừng. |
| **Số rất lớn** | Không overflow thành 0 rồi retry ngay. |
| **HTTP-date trong quá khứ** | Không tạo delay âm; cân nhắc local backoff. |
| **HTTP-date rất xa** | Không vượt overall deadline. |
| **Nhiều Retry-After không nhất quán** | Không chọn ngẫu nhiên thời gian ngắn nhất. |

### 9.2. Các điều kiện bắt buộc trước khi retry

1. **Status/lỗi có khả năng phục hồi**: 429, 502, 503, 504 là ứng viên; 501 thường không.
2. **Thao tác idempotent hoặc chống trùng**: GET/HEAD thường dễ retry; POST tạo đơn cần idempotency key được upstream hỗ trợ.
3. **Body có thể phát lại đúng nội dung**: một InputStream chỉ đọc một lần có thể không replay được.
4. **Còn max attempts và overall deadline**; per-attempt timeout không thay thế deadline tổng.
5. **Không vi phạm Retry-After và rate limit**, dùng backoff+jitter để tránh các client retry đồng loạt.
6. **Không đổi đích nhận credential** khi tạo request mới hoặc theo redirect.

HTTP **504** hoặc client timeout với POST không chứng minh upstream chưa commit tác vụ. Nếu response bị mất sau khi tạo đơn hàng, gửi lại thiếu idempotency key có thể tạo đơn trùng. Với payment/order, ưu tiên tra cứu/đối soát trạng thái khi kết quả không chắc chắn.

## 10. Request factory, timeout, redirect và connection pool

RestClient là synchronous HTTP client, nhưng DNS/TCP/TLS/connection pooling/redirect dựa vào **ClientHttpRequestFactory**. Ví dụ:

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .requestFactory(new HttpComponentsClientHttpRequestFactory())
        .defaultStatusHandler(
                code -> code.value() == 503,
                (req, res) -> {
                    throw new UpstreamHttpException(
                            503,
                            res.getHeaders().getFirst("Retry-After"),
                            res.getHeaders().getFirst("X-Request-Id"));
                })
        .build();
~~~

Ở Spring 6, **HttpComponentsClientHttpRequestFactory** cần Apache HttpClient tương thích trên classpath. Với production, cần cấu hình thêm TLS, connection pool, connect timeout, thời gian chờ lấy connection và response timeout theo implementation/phiên bản.

| Loại giới hạn | Vai trò | Khác status handler ở đâu? |
| --- | --- | --- |
| **Connect timeout** | Giới hạn thiết lập connection. | Có thể chưa có HTTP response. |
| **Pool timeout** | Giới hạn chờ connection rảnh. | Không phải HTTP 503. |
| **Read/response timeout** | Giới hạn chờ response/data. | Có thể xảy ra giữa body 200. |
| **Overall deadline** | Bao phủ nhiều attempts và backoff. | Do tầng nghiệp vụ/retry quản lý. |
| **HTTP 408/504** | Status thực từ server/gateway. | Có thể được status handler nhìn thấy. |

### 10.1. Auto-follow redirect có thể che status trung gian

Nếu transport tự theo 302, ứng dụng có thể chỉ nhìn thấy **response cuối** qua retrieve/onStatus. Vì thế:

- Không tự động tin một **Location** sang host khác.
- Không chuyển Authorization/Cookie/body sang origin mới nếu chưa được phép.
- Khi cần kiểm tra từng hop, tắt auto-follow ở transport và tự resolve/validate Location trước lần kết nối tiếp.
- Kiểm tra final URL sau khi request đã hoàn tất **không thể ngăn request đã gửi tới host ngoài allowlist**.

**onStatus là cơ chế xử lý status, không phải firewall SSRF**. Nếu ứng dụng chấp nhận URL động, cần chính sách đích và egress ở network layer.

### 10.2. Tài nguyên khi xử lý error body

Một handler đọc error body vô hạn có thể tăng heap, giữ connection và tạo thêm timeout. Đừng dùng một RestClient cho mọi upstream khác nhau về credential/TLS policy nếu dễ gây rò rỉ header. Cấu hình pool/concurrency phù hợp, đóng response theo vòng đời của transport, và giới hạn dữ liệu dùng cho diagnostics.

## 11. Thiết kế gateway với luật chung và luật riêng

Ví dụ dịch vụ catalog có các endpoint:

~~~text
GET   /v1/products/{id}       404 -> không tìm thấy
POST  /v1/orders              409 -> order conflict
GET   /v1/inventory/{sku}     429 -> rate limit
GET   /v1/reports/{id}        503 -> temporary unavailable
~~~

**Luật chung**: builder defaultStatusHandler cho 429 và 502/503/504; request factory cấu hình timeout/TLS/pool; gateway giữ route template và correlation ID.

**Luật riêng**: GET product 404 thành ProductNotFoundException hoặc Optional.empty qua exchange; POST order 409 thành domain conflict; GET inventory có retry có giới hạn; payment POST không tự retry khi kết quả chưa rõ.

~~~mermaid
flowchart TD
    A["Service nghiệp vụ"] --> B["Gateway theo upstream"]
    B --> C["RestClient với defaultStatusHandler"]
    C --> D["ClientHttpRequestFactory"]
    D --> E["Upstream API"]
    C --> F["Custom HTTP exception"]
    F --> G["Error mapping + RetryPolicy"]
    B --> H["onStatus riêng cho từng endpoint"]
~~~

Ví dụ gateway:

~~~java
import org.springframework.web.client.RestClient;

public final class CatalogGateway {
    private final RestClient client;

    public CatalogGateway(RestClient client) {
        this.client = client;
    }

    public ProductDto requireProduct(String rawId) {
        if (rawId == null
                || !rawId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }

        ProductDto product = client.get()
                .uri("/v1/products/{id}", rawId)
                .retrieve()
                .onStatus(
                        code -> code.value() == 404,
                        (req, res) -> {
                            throw new ProductNotFoundException(rawId);
                        })
                .body(ProductDto.class);

        if (product == null) {
            throw new IllegalStateException("Missing product response");
        }
        return product;
    }
}
~~~

**ProductDto** và **ProductNotFoundException** đã minh họa ở phần trước. Gateway chỉ chấp nhận **ID** được kiểm tra định dạng, rồi dùng URI variable, không nhận full URL tùy ý. RestClient được inject và cấu hình ở lớp riêng.

### 11.1. Xử lý các nhánh lỗi tại caller

~~~java
try {
    ProductDto product = gateway.requireProduct("SKU-42");
    // Tiếp tục nghiệp vụ.
} catch (ProductNotFoundException notFound) {
    // Ánh xạ theo hợp đồng domain.
} catch (UpstreamHttpException upstreamError) {
    // Đọc status/Retry-After, xét idempotency và deadline.
} catch (org.springframework.web.client.ResourceAccessException ioError) {
    // Transport/network timeout, không có status chắc chắn.
}
~~~

Không giả định **mọi 404** trong toàn hệ thống đều đi qua ProductNotFoundException. onStatus 404 này chỉ dành cho một lời gọi, còn các endpoint khác có thể dùng policy khác.

## 12. Kiểm thử với MockRestServiceServer

**MockRestServiceServer** từ **spring-test** cho phép tạo response giả cho RestClient.Builder mà không cần socket mạng thật. Ví dụ JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;

class RestClientStatusHandlerTest {
    @Test
    void defaultHandlerMaps503AndKeepsRetryAfter() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://api.example.com")
                .defaultStatusHandler(
                        code -> code.value() == 503,
                        (request, response) -> {
                            throw new UpstreamHttpException(
                                    503,
                                    response.getHeaders().getFirst(
                                            "Retry-After"),
                                    response.getHeaders().getFirst(
                                            "X-Request-Id"));
                        });

        MockRestServiceServer server =
                MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder.build();

        server.expect(requestTo(
                    "https://api.example.com/v1/inventory/SKU-7"))
                .andExpect(method(HttpMethod.GET))
                .andRespond(withStatus(HttpStatus.SERVICE_UNAVAILABLE)
                        .header("Retry-After", "3")
                        .header("X-Request-Id", "partner-42"));

        UpstreamHttpException error = assertThrows(
                UpstreamHttpException.class,
                () -> client.get()
                        .uri("/v1/inventory/{sku}", "SKU-7")
                        .retrieve()
                        .body(String.class));

        assertEquals(503, error.status());
        assertEquals("3", error.retryAfter());
        assertEquals("partner-42", error.upstreamRequestId());
        server.verify();
    }
}
~~~

Test này xác minh **status mapping**, không phải connect timeout hoặc TLS. Để kiểm thử transport, sử dụng một HTTP server qua socket như **WireMock** hoặc **MockWebServer** với đúng request factory của production.

### 12.1. Kiểm thử thứ tự handler

Một ca test nên tạo default handler tổng quát cho 4xx và **onStatus 404** riêng cho request. Khi mock server trả 404, assert nhận **ProductNotFoundException** thay vì generic 4xx. Ca test tiếp theo đặt hai default handlers cùng khớp và xác nhận **handler đăng ký trước** có hiệu lực.

Test khác: gọi **exchange(...)** với response 404 và kiểm tra trả int 404 thay vì ném exception từ defaultStatusHandler. Ví dụ callback:

~~~java
int status = client.get()
        .uri("/v1/products/{id}", "MISSING")
        .exchange((request, response) ->
                response.getStatusCode().value());

assertEquals(404, status);
~~~

Đoạn trên giả định test đã đăng ký một response 404 cho request; nó minh họa quy tắc **exchange không áp dụng các status handlers**.

### 12.2. Ma trận test bắt buộc

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| **200 JSON hợp lệ** | Không gọi error handler; trả DTO. |
| **204 No Content** | Không cố parse body rỗng. |
| **404 có onStatus** | Exception domain-specific được ném. |
| **404 không có onStatus** | Default 4xx hoặc fallback xử lý. |
| **409/412** | Domain conflict, không retry nguyên request. |
| **429 + Retry-After: 30** | Giữ header; tầng retry không thử lại sớm. |
| **429 header không hợp lệ** | Không overflow thành 0 hoặc sleep vô hạn. |
| **502/503/504** | Handler giữ mã status gốc. |
| **501** | Không tự retry chỉ vì là 5xx. |
| **onStatus và default cùng khớp** | onStatus có ưu tiên. |
| **Hai default cùng khớp** | Handler đăng ký trước được dùng. |
| **Handler không ném exception** | Body conversion tiếp theo phải theo contract. |
| **exchange 404** | Bypass defaultStatusHandler. |
| **HTTP 200 nhưng JSON sai** | Decode error, không ánh xạ thành 503. |
| **Transport timeout** | Lỗi I/O riêng, onStatus không chạy. |
| **302 đổi host** | Không gửi token/request tới host cấm. |
| **Error body rất lớn** | Không buffer vô hạn trong status handler. |
| **Nhiều GET gặp 503** | Retry rate/concurrency/deadline không gây bão tải. |

### 12.3. Kiểm thử transport thật

Với server qua socket, hãy thử: gửi header 200 rồi cắt body; 503 trả chậm; 429 Retry-After dài hơn deadline; 302 đổi host; nhiều request đồng thời khi pool bị giới hạn; POST trả 504 sau khi upstream đã ghi dữ liệu. **Đếm số request server thực sự nhận** quan trọng hơn chỉ khẳng định status cuối.

## 13. Quan sát và xử lý sự cố

| Tín hiệu | Giá trị |
| --- | --- |
| **Tên upstream, route template, HTTP method** | Giám sát theo contract, tránh metric label theo ID động. |
| **Status gốc** | Phân biệt 401/404/409/429/503. |
| **Handler nào khớp** | Chẩn đoán handler tổng quát che handler đặc thù. |
| **Retry-After và applied delay** | Kiểm tra quota và tình trạng retry sớm. |
| **Upstream request ID / trace ID** | Đối soát với log server. |
| **Per-attempt/overall latency** | Tách chậm mạng và thời gian backoff. |
| **Lỗi transport và decode** | Không trộn với HTTP status. |
| **Retry count, deadline exhausted** | Phát hiện retry storm. |

Không ghi Authorization, Cookie, full signed URL hoặc body lỗi nhạy cảm. Exception message nên chứa mã status và tên thao tác đã làm sạch, không nhúng dữ liệu do upstream kiểm soát trực tiếp.

### 13.1. Khi lỗi bị ánh xạ sai

Nếu ứng dụng luôn thấy **UpstreamHttpException: 500**, hãy kiểm tra:

1. Handler có ghi đè status thực bằng hằng số không?
2. Predicate có quá rộng không, ví dụ isError trên mọi endpoint?
3. defaultStatusHandler tổng quát có đặt trước luật 429 không?
4. Có đang dùng **exchange()** rồi quên status policy chung?
5. Lỗi thật sự có HTTP response hay là DNS/TLS/timeout/JSON decode?
6. HTTP transport có tự redirect tới một endpoint trả HTML không?

Tách từng lớp như vậy giúp tránh sửa sai bằng cách thêm retry bừa bãi.

## 14. Những lỗi triển khai thường gặp

| Sai lầm | Hệ quả | Hướng sửa |
| --- | --- | --- |
| **onStatus(isError)** quá rộng | Che defaultStatusHandler cụ thể. | Giữ predicate theo đúng nghiệp vụ. |
| Đăng ký default 4xx trước default 429 | Handler 429 không chạy. | Đặt cụ thể trước tổng quát. |
| Handler 404 rỗng rồi kỳ vọng Optional.empty | retrieve vẫn có thể parse body. | Dùng exchange hoặc explicit domain error. |
| Đọc mọi error body bằng **readAllBytes()** | Tăng heap, giữ kết nối, rò payload. | Bounded read hoặc chỉ đọc status/header. |
| Retry trực tiếp trong status handler | Mất kiểm soát attempts, deadline, body replay. | Tách tầng RetryPolicy. |
| Tin toEntity luôn trả 503 ResponseEntity | retrieve có thể ném exception. | Catch đúng loại hoặc dùng exchange. |
| Tin exchange áp defaultStatusHandler | Bypass policy chung. | Tự kiểm tra status trong callback. |
| Retry mọi RestClientException | Lặp cả lỗi parse và validation. | Phân loại HTTP/transport/codec. |
| Retry POST sau timeout không key | Có thể tạo bản ghi trùng. | Idempotency/reconciliation. |
| Bật auto redirect và chỉ kiểm tra URL cuối | Request đã có thể tới host không hợp lệ. | Validate trước từng hop. |
| Không có timeout/pool limit | Treo request hoặc quá tải. | Factory có cấu hình phù hợp. |
| Dùng một client chia sẻ token giữa nhiều origin | Rò credential ngoài ý muốn. | Client riêng theo upstream. |

## 15. Checklist áp dụng

1. **Phân biệt** HTTP response errors, transport exceptions và decode/contract errors.
2. **Hiểu retrieve mặc định**: 4xx/5xx thường ném RestClientResponseException; toEntity không tự bỏ qua handler.
3. **Dùng onStatus cho từng endpoint** như 404, 409, 412 mang ý nghĩa domain-specific.
4. **Dùng defaultStatusHandler trên builder** cho luật chung của upstream như 429, 503.
5. **Xếp đúng ưu tiên**: onStatus request trước default; trong default, cụ thể trước tổng quát.
6. **Giữ mã HTTP và headers quan trọng** trong exception, nhất là Retry-After và request ID.
7. **Không đọc/log error body không giới hạn**, tránh lộ token, PII và URI nhạy cảm.
8. **Dùng exchange khi muốn kiểm soát mọi status** và nhớ status handlers của retrieve không chạy.
9. **Retry phải xét** method, idempotency, body replay, Retry-After, jitter, max attempts và deadline tổng.
10. **Cấu hình transport**: TLS, timeout, pool, proxy và redirect policy phù hợp.
11. **Kiểm thử precedence** với MockRestServiceServer và **mạng thật** bằng server qua socket.
12. **Quan sát logical operation và attempts**, không trộn 429/503 với client timeout hay lỗi JSON.

**Ghi nhớ:** **onStatus** xử lý đặc thù của một request; **defaultStatusHandler** xử lý mặc định theo upstream. Chúng áp dụng cho **retrieve()**, không tự động áp dụng cho **exchange()**, và **không thay thế cơ chế retry, bảo vệ URI, timeout hay network policy**. HTTP client tin cậy phải giữ nguyên status thực, phân biệt nguồn lỗi và chỉ retry khi an toàn.

### Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, retrieve, exchange, status handlers.
- [Spring Framework — RestClient API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html) — API fluent.
- [Spring Framework — RestClient.ResponseSpec](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html) — onStatus, body, toEntity.
- [Spring Framework — RestClient.Builder](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.Builder.html) — defaultStatusHandler và cấu hình client.
- [Spring Framework — ResponseErrorHandler](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/ResponseErrorHandler.html) — cơ chế xử lý lỗi HTTP.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — kiểm thử client không cần socket thật.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 4xx/5xx, Retry-After, idempotency.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
