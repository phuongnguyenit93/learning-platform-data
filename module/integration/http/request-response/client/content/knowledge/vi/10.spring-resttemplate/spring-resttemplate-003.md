# RestTemplate.exchange với HttpEntity, ResponseEntity và phương thức HTTP tùy chọn

Trong một ứng dụng tích hợp dịch vụ, không phải mọi lời gọi HTTP chỉ là **GET** và lấy ra một DTO. Có những endpoint cần **PUT** để thay thế tài nguyên, **PATCH** để cập nhật một phần, **DELETE** để xóa, **HEAD** để đọc metadata hoặc **POST** để gửi dữ liệu rồi nhận cả status và header. Nhiều API còn yêu cầu **Authorization**, **If-Match**, **Idempotency-Key**, **Accept**, **Content-Type** và xử lý phản hồi như **201 Created**, **204 No Content**, **409 Conflict**, **429 Too Many Requests**.

Trong Spring **RestTemplate**, phương thức **exchange(...)** là một API tổng quát giải quyết các trường hợp này. Thay vì chỉ yêu cầu body, **exchange** cho phép chỉ định phương thức HTTP, biểu diễn request bằng **HttpEntity**, và nhận toàn bộ **ResponseEntity** gồm **status, headers, body**.

Bài học thuộc chương **Spring RestTemplate** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Phạm vi module là xây HTTP client tin cậy cho tích hợp dịch vụ: URI, header, phương thức và phản hồi, xác thực, timeout, retry, kết nối, quan sát và kiểm thử mạng bất thường. Nội dung ở đây tập trung vào cách dùng **exchange** đúng hợp đồng HTTP và nêu rõ phần nào là trách nhiệm của RestTemplate, phần nào thuộc code nghiệp vụ hoặc HTTP transport.

Sau bài học, bạn có thể:

- Hiểu quan hệ giữa **HttpMethod**, **HttpEntity&lt;?&gt;**, **RequestEntity&lt;?&gt;** và **ResponseEntity&lt;T&gt;**.
- Gửi GET/POST/PUT/PATCH/DELETE/HEAD có header/body tùy chỉnh và đọc **status**, **response headers**, **body**.
- Dùng **Class&lt;T&gt;** hoặc **ParameterizedTypeReference&lt;T&gt;** để giải mã phản hồi, bao gồm **List&lt;DTO&gt;**.
- Nắm rõ **DefaultResponseErrorHandler** khiến 4xx/5xx ném exception, khác với ResponseEntity bình thường.
- Chọn **String template** hay **URI đã tạo**, tránh lỗi path variable encoding và các URI không tin cậy.
- Phân biệt khả năng hỗ trợ PATCH, redirect, timeout, pooling, streaming của **ClientHttpRequestFactory**.
- Kiểm thử request/response ở mức Spring bằng **MockRestServiceServer** và kiểm thử transport thật bằng HTTP server giả lập.

> **Môi trường ví dụ:** Java 17+ với Spring Framework 6.x, có JSON message converter phù hợp như Jackson. Các lớp DTO viết dạng **record**. API và thiết lập cụ thể có thể khác theo phiên bản Spring và request factory. **RestTemplate** là HTTP client đồng bộ, vẫn thường gặp trong ứng dụng hiện hữu; với mã Spring mới, **RestClient** có API fluent hiện đại, còn **WebClient** phù hợp với nhu cầu reactive. Những lựa chọn đó không làm thay đổi ngữ nghĩa HTTP của **exchange**.

## 1. Mô hình tinh gọn của exchange

Gọi **exchange** có thể xem là chuyển bốn loại thông tin tới HTTP transport:

~~~text
ĐÍCH             PHƯƠNG THỨC     REQUEST                  RESPONSE TYPE
URI / template   HttpMethod      HttpEntity<Req>         Class<Res>
                                 headers + body          hoặc ParameterizedTypeReference<Res>
     |                |               |                           |
     +----------------+---------------+---------------------------+
                                      |
                         RestTemplate.exchange(...)
                                      |
                       ClientHttpRequestFactory
                                      |
                              HTTP request/response
                                      |
                            ResponseEntity<Res>
                           status + headers + body
~~~

Về mặt triển khai, **RestTemplate** sử dụng **HttpMessageConverter** để serialize request body và deserialize response body, còn **ClientHttpRequestFactory** tạo request ở tầng transport. Vì vậy, đoạn code chỉ thấy **exchange** nhưng hành vi kết nối, redirect, PATCH và timeout phụ thuộc factory đang được cấu hình.

Chữ ký thường dùng:

~~~java
ResponseEntity<T> exchange(
    String url,
    HttpMethod method,
    HttpEntity<?> requestEntity,
    Class<T> responseType,
    Object... uriVariables);
~~~

Trong đó:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **url** | URI template; nếu chứa biến thì RestTemplate mở rộng qua UriTemplateHandler. | **https://api.example.com/v1/items/{id}** |
| **method** | Phương thức HTTP do ứng dụng chọn. | **HttpMethod.GET**, **POST**, **PUT**, **PATCH**, **DELETE**, **HEAD**, **OPTIONS** |
| **requestEntity** | Header và body; có thể không có body. | **HttpEntity&lt;CreateItem&gt;** |
| **responseType** | Kiểu dữ liệu mà converter phải tạo từ response body. | **ItemDto.class**, **String.class**, **Void.class** |
| **uriVariables** | Giá trị mở rộng URI template. | **Map.of("id", "SKU-42")** |
| **ResponseEntity&lt;T&gt;** | Kết quả gồm status, headers, body dạng **T** nếu không bị error handler chặn. | **getStatusCode()**, **getHeaders()**, **getBody()** |

### 1.1. Các overload cần biết

| Dạng gọi | Khi dùng |
| --- | --- |
| **exchange(String, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;, Object...)** | URL template, biến theo vị trí, DTO đơn. |
| **exchange(String, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;, Map&lt;String, ?&gt;)** | URL template, biến đặt tên rõ ràng. |
| **exchange(URI, HttpMethod, HttpEntity&lt;?&gt;, Class&lt;T&gt;)** | URI được xây dựng và mã hóa sẵn một cách có kiểm soát. |
| **exchange(..., ParameterizedTypeReference&lt;T&gt;, ...)** | Phản hồi generic như **List&lt;ItemDto&gt;** hoặc **Page&lt;ItemDto&gt;**. |
| **exchange(RequestEntity&lt;?&gt;, Class&lt;T&gt;)** | RequestEntity đã bao gồm URL, method, header/body. |

Không cần chuyển mọi GET sang exchange. Các hàm **getForObject** hoặc **getForEntity** vẫn hữu ích khi đủ yêu cầu. **exchange** phù hợp khi cần kiểm soát method, header, body hoặc toàn bộ response một cách thống nhất.

## 2. HttpEntity là gì, ResponseEntity là gì?

**HttpEntity&lt;T&gt;** biểu diễn **body và headers** của một HTTP message. Khi dùng làm **requestEntity**, kiểu **T** là kiểu body gửi đi (hoặc **Void** nếu request không có body).

~~~java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;

HttpHeaders headers = new HttpHeaders();
headers.setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth("example-access-token");

HttpEntity<Void> requestEntity = new HttpEntity<>(null, headers);
~~~

Trong ví dụ, token chỉ để minh họa API; không hard-code credential production. **setBearerAuth(...)** đặt header **Authorization: Bearer ...**, **không tự lấy token**, gia hạn token hay xác minh quyền của đích nhận.

**ResponseEntity&lt;T&gt;** kế thừa ý tưởng body/headers từ HttpEntity và bổ sung **status code**. Nó là đối tượng tiện lợi để đọc phản hồi:

~~~java
ResponseEntity<String> response = /* kết quả exchange */;

int code = response.getStatusCode().value();
HttpHeaders responseHeaders = response.getHeaders();
String contentType = responseHeaders.getFirst(HttpHeaders.CONTENT_TYPE);
String body = response.getBody();
~~~

Nếu ứng dụng dùng Spring 6+, **getStatusCode()** trả **HttpStatusCode**, không nhất thiết là một enum **HttpStatus** quen thuộc. **getBody()** có thể trả **null** khi response không có body, ví dụ **204 No Content**.

### 2.1. Ba kiểu thường bị nhầm

| Kiểu | Có URL? | Có method? | Có headers/body? | Có status? |
| --- | --- | --- | --- | --- |
| **HttpEntity&lt;T&gt;** | Không | Không | Có | Không |
| **RequestEntity&lt;T&gt;** | Có | Có | Có | Không |
| **ResponseEntity&lt;T&gt;** | Không phải đại diện request URL | Không phải đại diện request method | Có | Có |

Lưu ý: **ResponseEntity** được thiết kế để chứa thông tin phản hồi, còn **RequestEntity** mô tả request hoàn chỉnh. Khi dùng **exchange(RequestEntity, ...)** thì **URL và HttpMethod không phải truyền lại** như những đối số riêng.

### 2.2. Headers-only, body-only, headers và body

~~~java
HttpEntity<Void> headersOnly =
        new HttpEntity<>(null, headers);

HttpEntity<String> bodyOnly =
        new HttpEntity<>("{\"active\":true}");

HttpEntity<String> both =
        new HttpEntity<>("{\"active\":true}", headers);
~~~

**HttpEntity** không quyết định endpoint, method hoặc số lần retry. Nó chỉ là nội dung request mà RestTemplate kết hợp với URL/method và converter. Để tránh bất thường khi có nhiều luồng, thường tạo headers/entity riêng cho một lần gọi và **không sửa chúng sau khi bắt đầu gửi request**.

## 3. GET với Authorization, Accept và path variable

Giả sử API đối tác cung cấp:

~~~http
GET /v1/products/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <token>
X-Request-Id: req-42
~~~

Đầu tiên định nghĩa DTO:

~~~java
record ProductDto(String id, String name, long stock) {}
~~~

Sau đó gọi **exchange**:

~~~java
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate(); // Demo; production inject bean.

HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(token); // token đến từ credential provider.
headers.set("X-Request-Id", requestId);

HttpEntity<Void> request = new HttpEntity<>(null, headers);

ResponseEntity<ProductDto> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.GET,
        request,
        ProductDto.class,
        Map.of("id", productId));

if (!response.getStatusCode().is2xxSuccessful()) {
    throw new IllegalStateException("Unexpected status");
}

ProductDto product = response.getBody();
if (product == null) {
    throw new IllegalStateException("Missing product response body");
}
~~~

Trong ví dụ, **token**, **requestId** và **productId** do ứng dụng cung cấp, không phải biến Java toàn cục có sẵn. Đối tượng RestTemplate thông thường nên được inject và cấu hình request factory/timeout tập trung, thay vì tạo **new RestTemplate()** trên mỗi lần gọi.

**GET có thể dùng HttpEntity với body null nhưng có headers**. Không nên chuyển một GET không có body thành POST chỉ để thêm token. Với **String template**, biến được xử lý bởi URI template handler; tuy nhiên, phải hiểu chính sách mã hóa path variable của phiên bản/cấu hình đang dùng (phần 8).

### 3.1. Đọc ETag, Last-Modified và Content-Type

~~~java
HttpHeaders incoming = response.getHeaders();

String etag = incoming.getETag();
long lastModifiedMillis = incoming.getLastModified();
MediaType responseType = incoming.getContentType();
long contentLength = incoming.getContentLength();
~~~

Các giá trị trên là **metadata** để ứng dụng xử lý cache, conditional request hoặc quan sát. **getContentLength()** có thể là **-1** khi không có thông tin kích thước; không dùng nó làm giới hạn dữ liệu tuyệt đối. Đối với JSON nhỏ, converter có thể gom body vào bộ nhớ; cần chính sách giới hạn response từ upstream không đáng tin.

### 3.2. Conditional GET với If-None-Match

~~~java
HttpHeaders conditional = new HttpHeaders();
conditional.setIfNoneMatch("\"product-v3\"");
conditional.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<Void> conditionalRequest =
        new HttpEntity<>(null, conditional);
~~~

Server có thể trả **304 Not Modified** khi điều kiện phù hợp. **304 không mang body mới**, nên không parse **ProductDto** từ body null; dùng dữ liệu đã cache trước đó theo hợp đồng HTTP. Cách RestTemplate đưa 304 về caller còn phụ thuộc request factory và error handler, vì vậy phải kiểm thử response thực tế của endpoint.

## 4. POST: HttpEntity có JSON body, ResponseEntity có status và Location

Tạo dữ liệu:

~~~java
record CreateOrderRequest(String customerId, long amount) {}
record OrderDto(String id, String customerId, String status) {}
~~~

Gửi POST:

~~~java
HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.setBearerAuth(token);
headers.set("Idempotency-Key", idempotencyKey);

CreateOrderRequest payload = new CreateOrderRequest("CUS-7", 100);
HttpEntity<CreateOrderRequest> request =
        new HttpEntity<>(payload, headers);

ResponseEntity<OrderDto> response = restTemplate.exchange(
        "https://api.example.com/v1/orders",
        HttpMethod.POST,
        request,
        OrderDto.class);

if (response.getStatusCode().value() == 201) {
    java.net.URI createdAt = response.getHeaders().getLocation();
    OrderDto createdOrder = response.getBody();
    // Kiểm tra createdAt/createdOrder theo hợp đồng API.
}
~~~

Với POST, converter (chẳng hạn Jackson) chuyển **CreateOrderRequest** thành JSON khi **Content-Type** phù hợp. **ResponseEntity** cho phép đọc đồng thời **201 Created**, **Location** và body; các hàm chỉ trả DTO sẽ làm mất phần thông tin header nếu không lấy từ nơi khác.

**Idempotency-Key** chỉ có tác dụng khi upstream hỗ trợ. Nếu POST tạo đơn hàng trả **504** hoặc client mất kết nối, không được tự suy rằng server chưa tạo đơn. Retry bằng **cùng logical key** hoặc đối soát trạng thái phải theo hợp đồng upstream.

### 4.1. Gửi body đã serialize sẵn

~~~java
String json = "{\"customerId\":\"CUS-7\",\"amount\":100}";

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

HttpEntity<String> request = new HttpEntity<>(json, headers);

ResponseEntity<String> response = restTemplate.exchange(
        "https://api.example.com/v1/orders",
        HttpMethod.POST,
        request,
        String.class);
~~~

Đây là phương án khi cần gửi chính xác một chuỗi JSON đã được chuẩn bị. Nếu body là **String**, ứng dụng cần đảm bảo nội dung JSON hợp lệ, charset và Content-Type đúng; RestTemplate không tự validate schema của JSON chỉ vì header mang tên JSON.

## 5. Chọn HttpMethod: PUT, PATCH, DELETE, HEAD, OPTIONS

**exchange** cho phép chọn HTTP method bằng **HttpMethod**, miễn là request factory/transport phía dưới hỗ trợ. Việc HTTP method có body, idempotent hay cần concurrency control phải theo semantics và hợp đồng API.

| Method | Mục đích phổ biến | Body | Idempotency và điểm cần chú ý |
| --- | --- | --- | --- |
| **GET** | Đọc tài nguyên | Thường không | Safe và idempotent theo HTTP; bảo vệ cache/URI/credentials. |
| **POST** | Tạo/xử lý tác vụ | Thường có | Không mặc nhiên idempotent; kiểm tra xử lý trùng. |
| **PUT** | Tạo/thay thế trạng thái tại URI cụ thể | Thường có | Idempotent về ngữ nghĩa; có thể cần If-Match để tránh ghi đè. |
| **PATCH** | Cập nhật một phần | Thường có | Không mặc nhiên idempotent; cú pháp patch và request factory rất quan trọng. |
| **DELETE** | Xóa tài nguyên | Thường không, tùy API | Idempotent theo semantics; status lần hai có thể khác lần đầu. |
| **HEAD** | Lấy metadata mà không nhận body | Không | Hữu ích kiểm tra ETag/Content-Length. |
| **OPTIONS** | Khám phá khả năng hoặc các tùy chọn giao tiếp | Tùy API | Đọc Allow và metadata nếu server hỗ trợ. |

### 5.1. PUT: cập nhật toàn bộ và kiểm tra phiên bản

~~~java
record ReplaceProductRequest(String name, long stock) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setIfMatch("\"product-v3\"");

HttpEntity<ReplaceProductRequest> request =
        new HttpEntity<>(
                new ReplaceProductRequest("New name", 12),
                headers);

ResponseEntity<Void> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.PUT,
        request,
        Void.class,
        Map.of("id", "SKU-42"));

if (response.getStatusCode().value() != 204
        && !response.getStatusCode().is2xxSuccessful()) {
    throw new IllegalStateException("Unexpected update response");
}
~~~

**If-Match** yêu cầu điều kiện so khớp phiên bản/ETag nếu upstream hỗ trợ. Khi điều kiện không thỏa, server có thể trả **412 Precondition Failed**; đó là **xung đột phiên bản**, không phải lỗi tự động retry với cùng payload.

Với **Void.class**, RestTemplate không cố tạo DTO từ body. Điều này phù hợp khi chỉ quan tâm status/header (như 204 No Content); không làm giả định rằng response luôn có body.

### 5.2. PATCH: phải chọn request factory hỗ trợ

~~~java
record PatchProductRequest(Long stock) {}

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.valueOf(
        "application/merge-patch+json"));

HttpEntity<PatchProductRequest> request =
        new HttpEntity<>(new PatchProductRequest(20L), headers);

ResponseEntity<Void> response = patchRestTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.PATCH,
        request,
        Void.class,
        Map.of("id", "SKU-42"));
~~~

Trong ví dụ, **patchRestTemplate** là RestTemplate đã cấu hình transport hỗ trợ PATCH. **application/merge-patch+json** chỉ đúng nếu endpoint dùng **JSON Merge Patch**; có API dùng **application/json-patch+json** với danh sách thao tác JSON Patch. Hai định dạng này không tương đương. Cách server áp dụng PATCH phụ thuộc contract; không giả định PATCH idempotent hoặc retry được.

Một điểm thực tiễn: request factory dùng **java.net.HttpURLConnection** truyền thống không hỗ trợ PATCH như các phương thức phổ biến. Có thể dùng Apache HttpClient-backed factory:

~~~java
import org.springframework.http.client.HttpComponentsClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

RestTemplate patchRestTemplate =
        new RestTemplate(new HttpComponentsClientHttpRequestFactory());
~~~

Ví dụ yêu cầu **Apache HttpClient tương thích với phiên bản Spring** có trên classpath (ở Spring 6 dùng nhánh HttpClient 5). **Transport đã hỗ trợ PATCH** không có nghĩa API đích đã hỗ trợ method/patch format; vẫn phải kiểm tra status 405, 415 và 4xx khác.

### 5.3. DELETE: đọc status ngay cả khi body rỗng

~~~java
ResponseEntity<Void> deleted = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.DELETE,
        new HttpEntity<Void>(null, authHeaders),
        Void.class,
        Map.of("id", "SKU-42"));

int status = deleted.getStatusCode().value();
// Ví dụ endpoint cho phép 204, hoặc 202 nếu xử lý bất đồng bộ.
~~~

Trong ví dụ, **authHeaders** là HttpHeaders được cấu hình từ nguồn credential tin cậy. **202 Accepted** có thể nghĩa là server mới chấp nhận tác vụ, chưa hoàn tất xóa. Không xem 202 là cam kết dữ liệu đã bị xóa ngay. Một DELETE được lặp lại có thể nhận 404 ở lần sau mà vẫn phù hợp tính idempotent về trạng thái.

### 5.4. HEAD và OPTIONS

~~~java
ResponseEntity<Void> head = restTemplate.exchange(
        "https://api.example.com/v1/files/{id}",
        HttpMethod.HEAD,
        new HttpEntity<Void>(null, authHeaders),
        Void.class,
        Map.of("id", "file-42"));

long fileSize = head.getHeaders().getContentLength();
String etag = head.getHeaders().getETag();
~~~

HEAD không có response body, nhưng server có thể trả Content-Length mô tả representation mà GET sẽ gửi. Nếu giá trị là **-1** thì chưa biết kích thước. Tương tự, **OPTIONS** có thể trả header **Allow**, nhưng không phải server nào cũng triển khai theo cùng một contract; không dùng OPTIONS làm bằng chứng bảo mật để cấp quyền truy cập.

## 6. RequestEntity: khi URL và HttpMethod nằm trong cùng object

**RequestEntity** mở rộng HttpEntity với **URL** và **HTTP method**. Nó hữu ích khi ứng dụng muốn tạo một đối tượng request hoàn chỉnh rồi chuyển tới RestTemplate.

~~~java
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.RequestEntity;
import org.springframework.http.ResponseEntity;

URI uri = URI.create("https://api.example.com/v1/orders");

RequestEntity<CreateOrderRequest> request =
        RequestEntity.post(uri)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .header("Idempotency-Key", idempotencyKey)
                .body(new CreateOrderRequest("CUS-7", 100));

ResponseEntity<OrderDto> response =
        restTemplate.exchange(request, OrderDto.class);
~~~

So với overload bốn tham số, **RequestEntity** nhóm URL, method, headers và body thành một object. Nó cũng cho phép method tùy chọn:

~~~java
RequestEntity<PatchProductRequest> patch =
        RequestEntity.method(HttpMethod.PATCH, patchUri)
                .contentType(MediaType.valueOf(
                        "application/merge-patch+json"))
                .body(new PatchProductRequest(15L));

ResponseEntity<Void> result =
        patchRestTemplate.exchange(patch, Void.class);
~~~

**RequestEntity không phải ResponseEntity**. Nó chưa có status, response headers hay response body; các thông tin đó chỉ xuất hiện khi HTTP exchange thực sự trả kết quả.

Nếu URI được xây từ dữ liệu đầu vào, hãy tạo **URI an toàn trước** rồi mới chuyển cho **RequestEntity**; việc RequestEntity giữ URL không tự xác nhận host, scheme, port hoặc mã hóa path.

## 7. ResponseEntity: status, headers và body có thể không đồng nhất

Một API có thể trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ORD-42
ETag: "order-v1"

{"id":"ORD-42","customerId":"CUS-7","status":"NEW"}
~~~

Nếu response đi qua converter phù hợp:

~~~java
ResponseEntity<OrderDto> response = /* exchange(...) */;

int status = response.getStatusCode().value();
URI location = response.getHeaders().getLocation();
String etag = response.getHeaders().getETag();
OrderDto order = response.getBody();
~~~

Ứng dụng phải kiểm tra **status trước khi diễn giải body**. Không phải mọi **2xx** có cùng ý nghĩa:

| Status | Ý nghĩa thường gặp | Xử lý ResponseEntity |
| --- | --- | --- |
| **200 OK** | Có representation trả về. | Có thể đọc DTO nếu Content-Type/body phù hợp. |
| **201 Created** | Tài nguyên mới được tạo. | Đọc Location, body/ETag nếu hợp đồng cung cấp. |
| **202 Accepted** | Đã chấp nhận xử lý, có thể chưa hoàn thành. | Theo dõi trạng thái qua job/status endpoint theo hợp đồng. |
| **204 No Content** | Thành công nhưng không có body. | Dùng **Void.class** hoặc chấp nhận **getBody() == null**. |
| **206 Partial Content** | Trả một phần tài nguyên theo Range. | Kiểm tra Content-Range, không coi là tệp hoàn chỉnh. |
| **304 Not Modified** | Không có body mới, dùng validator/cache. | Xem đây là phản hồi điều kiện, không parse DTO rỗng. |
| **3xx redirect** | Đề xuất URI tiếp theo tùy status/Location. | Chính sách thực tế phụ thuộc request factory; bảo vệ đích và credential. |

**ResponseEntity không phải đảm bảo body luôn được giải mã thành công**. Nếu upstream trả JSON malformed, type khác mong đợi hoặc body bị cắt, RestTemplate có thể ném lỗi đọc/converter trước khi trả được ResponseEntity cuối cho caller.

### 7.1. Vì sao response type phải khớp định dạng?

~~~java
ResponseEntity<ProductDto> typed =
        restTemplate.exchange(uri, HttpMethod.GET, request, ProductDto.class);

ResponseEntity<String> raw =
        restTemplate.exchange(uri, HttpMethod.GET, request, String.class);
~~~

Hai lệnh này **thực hiện hai HTTP calls khác nhau** nếu gọi lần lượt. Dùng **String.class** khi muốn tự xử lý raw text theo contract; dùng **ProductDto.class** khi JSON converter có thể giải mã trực tiếp. Nếu body trả về là XML, CSV, PDF hoặc binary, cần response type và message converter phù hợp; không thể chọn DTO Java rồi kỳ vọng RestTemplate tự chuyển mọi định dạng.

## 8. Generics: ParameterizedTypeReference thay vì List.class

Giả sử upstream trả một danh sách JSON:

~~~json
[
  {"id":"SKU-1","name":"Bút","stock":20},
  {"id":"SKU-2","name":"Sổ","stock":10}
]
~~~

Nếu viết **List.class**, type information của từng phần tử đã bị xóa bởi type erasure. Với generic DTO, hãy dùng **ParameterizedTypeReference**:

~~~java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<List<ProductDto>> type =
        new ParameterizedTypeReference<List<ProductDto>>() {};

ResponseEntity<List<ProductDto>> response = restTemplate.exchange(
        "https://api.example.com/v1/products",
        HttpMethod.GET,
        new HttpEntity<Void>(null, headers),
        type);

List<ProductDto> products = response.getBody();
if (products == null) {
    products = List.of();
}
~~~

**Anonymous subclass** giữ thông tin **List&lt;ProductDto&gt;** cho converter phù hợp, tránh kết quả kiểu **List&lt;Map&gt;** ngoài ý muốn. Cũng có thể dùng với:

~~~java
record Page<T>(List<T> items, int page, int totalPages) {}

ParameterizedTypeReference<Page<ProductDto>> pageType =
        new ParameterizedTypeReference<Page<ProductDto>>() {};

ResponseEntity<Page<ProductDto>> page = restTemplate.exchange(
        "https://api.example.com/v1/products?page={page}",
        HttpMethod.GET,
        new HttpEntity<Void>(null, headers),
        pageType,
        Map.of("page", 0));
~~~

**Quan trọng:** generic type chỉ giúp converter biết cấu trúc mong đợi; nó không bảo đảm validation đầy đủ dữ liệu do upstream trả. Ứng dụng vẫn cần kiểm tra field bắt buộc, enum, số lượng phần tử, giới hạn kích thước và các quy tắc nghiệp vụ.

## 9. URI template, path variable và ranh giới tin cậy

RestTemplate hỗ trợ URL dạng **String template**:

~~~java
ResponseEntity<ProductDto> response = restTemplate.exchange(
        "https://api.example.com/v1/products/{id}",
        HttpMethod.GET,
        entity,
        ProductDto.class,
        Map.of("id", productId));
~~~

Nhưng việc mã hóa dấu **/**, **%**, **?**, **#**, Unicode hoặc dữ liệu đã percent-encode phụ thuộc **UriTemplateHandler** và encoding mode. Một ID thô **SKU/42** không được vô tình thành hai path segment; cũng không được mã hóa hai lần nếu dữ liệu đã được coi là encoded. Nếu API có hợp đồng ID nghiêm ngặt, nên **validate** trước khi build URI.

Để quản lý nhất quán, có thể dùng **DefaultUriBuilderFactory** với encoding mode rõ ràng:

~~~java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.DefaultUriBuilderFactory;

DefaultUriBuilderFactory factory =
        new DefaultUriBuilderFactory("https://api.example.com");
factory.setEncodingMode(
        DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);

URI productUri = factory
        .uriString("/v1/products/{id}")
        .build(Map.of("id", productId));

ResponseEntity<ProductDto> response = restTemplate.exchange(
        productUri,
        HttpMethod.GET,
        entity,
        ProductDto.class);
~~~

Chế độ **TEMPLATE_AND_VALUES** tách URI template khỏi dữ liệu mở rộng; với path variable được cung cấp ở dạng thô, các ký tự reserved có thể bị mã hóa để giữ giá trị như dữ liệu. Khi dùng overload nhận **URI**, RestTemplate coi URI đã được xây; không áp lại quá trình mở rộng template như overload String.

Những nguyên tắc an toàn:

1. **Base URL** là cấu hình đáng tin cậy theo từng upstream; user chỉ cung cấp dữ liệu như ID, filter, pagination.
2. **Không chấp nhận full URL tùy ý** vào RestTemplate khi nghiệp vụ chỉ cần một ID. Nếu phải làm vậy, cần chính sách phòng SSRF và kiểm soát địa chỉ IP/redirect ở tầng kết nối.
3. **Không ghép ID trực tiếp vào URL** nếu chứa dấu phân cách URI; dùng template/builder và chỉ encode ở đúng tầng.
4. **Kiểm thử encoded slash** với upstream/proxy thực; không phải mọi router cho phép **%2F** trong một segment.
5. **Xác minh host đích ở từng redirect** nếu có khả năng đổi authority, đặc biệt trước khi gửi Authorization/Cookie.

Ví dụ kiểm tra URI đã build:

~~~java
if (!"https".equalsIgnoreCase(productUri.getScheme())
        || !"api.example.com".equalsIgnoreCase(productUri.getHost())) {
    throw new IllegalArgumentException("Unexpected upstream destination");
}
~~~

Kiểm tra này chỉ minh họa allowlist URI, **chưa đủ** để bảo vệ một hệ thống nhận URL động trước DNS rebinding/SSRF. Địa chỉ IP thực tế và egress network policy phải được kiểm soát riêng khi đích không cố định.

## 10. Lỗi HTTP và lỗi transport: tại sao exchange có thể không trả ResponseEntity?

**RestTemplate** thường dùng **DefaultResponseErrorHandler**. Theo mặc định, response **4xx** và **5xx** được coi là lỗi, nên **exchange** thường ném exception trước khi trả một **ResponseEntity&lt;T&gt;** bình thường.

| Kết quả upstream | Hành vi thường gặp |
| --- | --- |
| **200/201/204** | Trả ResponseEntity với status, headers và body nếu có. |
| **304/3xx** | Phụ thuộc vào transport/redirect policy; không tự coi là DTO thành công. |
| **400/401/404/409/412/429** | **HttpClientErrorException** hoặc lớp con của **RestClientResponseException**. |
| **500/502/503/504** | **HttpServerErrorException** hoặc lớp con. |
| Lỗi DNS/TCP/TLS/connect/read timeout | Thường **ResourceAccessException** và nguyên nhân transport bên dưới; **không có HTTP status**. |
| Lỗi converter/JSON parse | Exception đọc/chuyển đổi; không nên tự retry như lỗi 503. |

Ví dụ xử lý rõ ràng:

~~~java
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.client.ResourceAccessException;

try {
    ResponseEntity<ProductDto> result = restTemplate.exchange(
            productUri,
            HttpMethod.GET,
            entity,
            ProductDto.class);

    ProductDto product = result.getBody();
    // Kiểm tra status/body và trả kết quả nghiệp vụ.

} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    HttpHeaders responseHeaders = ex.getResponseHeaders();
    String retryAfter = responseHeaders == null
            ? null
            : responseHeaders.getFirst("Retry-After");

    // Ánh xạ 401/404/409/429/503... theo contract.
    // Không log body nhạy cảm hoặc retry tất cả 4xx/5xx.
    throw new UpstreamHttpException(status, retryAfter, ex);

} catch (ResourceAccessException ex) {
    // Lỗi khi gửi/nhận I/O: DNS, connect, TLS, timeout...
    throw new UpstreamTransportException(ex);
}
~~~

Ở đây **UpstreamHttpException**, **UpstreamTransportException** là các lớp exception nghiệp vụ do ứng dụng tự định nghĩa. Không nên dùng một catch **Exception** chung rồi biến mọi lỗi thành HTTP 503 hoặc retry không giới hạn.

**RestClientResponseException** lưu thông tin response lỗi (status, headers và có thể cả body). Hãy giới hạn kích thước error body và không ghi credential/PII vào log. Response 429 có thể có **Retry-After**; nhưng gợi ý này không cho phép tự retry POST không idempotent.

### 10.1. Muốn nhận status 4xx/5xx trong ResponseEntity thì sao?

Có thể cấu hình một **ResponseErrorHandler** tùy chỉnh để không tự ném exception cho những status mà ứng dụng muốn xử lý. Tuy nhiên, đây là **thay đổi chính sách trên RestTemplate**, có thể ảnh hưởng tất cả endpoint dùng chung client, nên phải được thiết kế rõ và kiểm thử. Không nên tắt toàn bộ error handling chỉ để tránh viết catch.

Trong những tích hợp hiện hữu, thường dễ duy trì hơn nếu dùng mặc định, bắt **RestClientResponseException** và chuẩn hóa error model của gateway. Trường hợp cần giữ mọi status dưới dạng giá trị phải được quy định cụ thể và kiểm tra cả converter có thể đọc body lỗi hay không.

### 10.2. Retry đúng status và method

| Lỗi | Hướng xử lý |
| --- | --- |
| **408** | Server chờ request không hoàn tất; cân nhắc retry GET hoặc method an toàn theo hợp đồng. |
| **429** | Phân tích Retry-After; áp rate limit, backoff/jitter, không retry tức thì. |
| **502/503/504** | Retry có giới hạn khi lỗi tạm thời và thao tác idempotent; kiểm soát deadline. |
| **500** | Không mặc định retry mọi trường hợp; lỗi có thể lặp lại do dữ liệu hoặc bug. |
| **401/403/400/404** | Thường giải quyết xác thực/quyền/đầu vào/tài nguyên, không retry y hệt. |
| **409/412** | Xung đột trạng thái/phiên bản; cần đọc dữ liệu mới hoặc điều chỉnh nghiệp vụ. |
| **Client timeout không có response** | Không biết chắc server đã commit chưa; đặc biệt nguy hiểm với POST. |

Với các thao tác ghi, **idempotency key** hoặc cơ chế đối soát trạng thái là quan trọng hơn riêng status. Nếu RestTemplate tự được gọi lại qua interceptor hoặc thư viện retry, cần đảm bảo request body có thể phát lại giống nhau và **tổng thời gian retry không vượt deadline**.

## 11. ClientHttpRequestFactory quyết định PATCH, timeout, pooling và redirect

**RestTemplate** là API đồng bộ ở tầng cao. Nó không tự quyết định mọi chi tiết HTTP wire protocol; các hành vi phụ thuộc **ClientHttpRequestFactory**.

| Factory/transport | Khả năng và lưu ý |
| --- | --- |
| **SimpleClientHttpRequestFactory** | Dựa trên API HTTP truyền thống của JDK; dễ cấu hình cơ bản nhưng có hạn chế về method như PATCH. |
| **HttpComponentsClientHttpRequestFactory** | Dùng Apache HttpClient; phù hợp khi cần PATCH, pooling và tùy chỉnh transport sâu hơn. |
| **Các request factory khác** | Hành vi timeout, redirect, streaming, TLS, proxy khác nhau; phải xác nhận theo phiên bản Spring và implementation thực tế. |

Ví dụ giới hạn timeout đơn giản:

~~~java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory factory =
        new SimpleClientHttpRequestFactory();
factory.setConnectTimeout(2_000);
factory.setReadTimeout(5_000);

RestTemplate restTemplate = new RestTemplate(factory);
~~~

Đoạn này dùng request factory đơn giản cho GET/POST/PUT và không nên dùng cho PATCH nếu transport không hỗ trợ. **Connect timeout** và **read timeout** không nhất thiết bao phủ mọi giai đoạn DNS, chờ pool, streaming body và retry ở tầng ứng dụng. Khi dùng Apache HttpClient, cần cấu hình **connection request timeout**, connect timeout, response timeout và pool giới hạn phù hợp với version.

### 11.1. RestTemplate đồng bộ, nhưng không có nghĩa một request bằng một connection

Một RestTemplate có thể được tái sử dụng và chia sẻ request factory/pool. **exchange** chặn thread gọi cho đến khi xử lý xong theo cách thức của RestTemplate, nhưng transport có thể tái sử dụng connection qua nhiều exchange.

Không tạo một RestTemplate với factory/pool hoàn toàn mới cho mọi request. Ngược lại, nếu cùng một RestTemplate dùng nhiều upstream với credential và TLS policy khác nhau, cấu hình chung có thể trở nên khó kiểm soát. Nên tổ chức **gateway riêng theo upstream**, giữ RestTemplate và transport được cấu hình nhất quán.

**RestTemplate** thường được chia sẻ sau khi cấu hình xong; tránh thay đổi mutable config như interceptors, errorHandler, messageConverters khi các thread đã sử dụng nó.

### 11.2. Redirect và authentication phải theo chính sách

Server có thể trả **301, 302, 303, 307, 308** với header **Location**. Việc client tự theo redirect hay không phụ thuộc request factory/transport và phương thức. Nếu URI mới khác origin, không được tự chuyển Authorization, Cookie hoặc body chỉ vì Location có giá trị.

Để **kiểm tra máy chủ đích từng hop**, thường cần tắt auto-follow ở transport và tự validate URI mới (scheme, host, port, path, egress) trước khi gửi request kế tiếp. Chỉ nhìn response cuối từ exchange là không đủ để ngăn một request đã bị gửi sang host ngoài ý muốn.

### 11.3. Streaming và kích thước body

Một DTO JSON nhỏ thuận tiện cho message converter; với body request/response rất lớn, có thể phát sinh buffering ở converter, interceptor hoặc factory. **ResponseEntity&lt;byte[]&gt;** gom toàn bộ dữ liệu và có nguy cơ tăng heap. Với tệp lớn và streaming có kiểm soát, cần chọn API/transport phù hợp; một số trường hợp dùng **RestTemplate.execute(...)** với response extractor và streaming response body, hoặc chuyển sang client phù hợp hơn như WebClient.

Không tự đặt **Content-Length** bằng số ký tự của String. HTTP transport/serializer cần dựa trên byte thực sau khi encode; server/proxy có thể từ chối body chunked nếu chỉ hỗ trợ content length biết trước.

## 12. Interceptor, log và quan sát một exchange

**ClientHttpRequestInterceptor** có thể thêm header/tracing và quan sát request ở tầng RestTemplate:

~~~java
import org.springframework.http.client.ClientHttpRequestInterceptor;

ClientHttpRequestInterceptor correlation = (request, body, execution) -> {
    request.getHeaders().set("X-Client-Id", "integration-catalog");
    return execution.execute(request, body);
};

restTemplate.getInterceptors().add(correlation);
~~~

Tạo/cấu hình interceptor **trước khi** RestTemplate được dùng đồng thời. Nếu interceptor đọc hoặc lưu toàn bộ request/response body để log, nó có thể làm mất streaming, tăng bộ nhớ hoặc rò thông tin. Không ghi **Authorization**, Cookie, API key, full signed URL hoặc payload nhạy cảm vào logs.

Các tín hiệu hữu ích:

| Tín hiệu | Ý nghĩa |
| --- | --- |
| **Upstream name + route template + HTTP method** | Nhóm các endpoint mà không tạo metric label theo từng ID. |
| **Status cuối và loại exception** | Phân biệt 429/503 với connect timeout hoặc JSON parse error. |
| **Elapsed time** | Bao gồm chi phí transport, serialize/deserialize, và có thể cả retry ở tầng gateway. |
| **Connection/pool wait** | Phát hiện cạn kết nối hoặc request bị xếp hàng. |
| **Retry count và Retry-After applied** | Phát hiện retry storm và việc tôn trọng quota. |
| **Upstream correlation/request ID** | Đối chiếu log ở các hệ thống. |
| **Response size, codec failure** | Phát hiện payload lớn, thiếu/truncated body, format sai. |

Khi instrument ở mức **logical request**, cần phân biệt thời gian của một exchange riêng với toàn bộ chuỗi retry/redirect. Không dùng số lần exchange thành công ở transport như số nghiệp vụ hoàn tất nếu còn bước validate hoặc xử lý status.

## 13. Kiểm thử exchange bằng MockRestServiceServer

**MockRestServiceServer** từ **spring-test** có thể gắn vào RestTemplate để kỳ vọng URI, method, header, body và trả response được mô phỏng. Nó kiểm thử được **RestTemplate + HttpMessageConverter + code gateway** mà không cần gọi network thật.

Ví dụ JUnit 5 theo Spring 6:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestTemplate;

class ProductGatewayTest {
    record ProductDto(String id, String name) {}

    @Test
    void getWithHeadersAndDecodeResponse() {
        RestTemplate client = new RestTemplate();
        MockRestServiceServer server =
                MockRestServiceServer.bindTo(client).build();

        server.expect(requestTo(
                    "https://api.example.com/v1/products/SKU-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("Accept", "application/json"))
                .andRespond(withSuccess(
                        "{\"id\":\"SKU-42\",\"name\":\"Sổ\"}",
                        MediaType.APPLICATION_JSON));

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        HttpEntity<Void> entity = new HttpEntity<>(null, headers);

        ResponseEntity<ProductDto> result = client.exchange(
                "https://api.example.com/v1/products/{id}",
                HttpMethod.GET,
                entity,
                ProductDto.class,
                Map.of("id", "SKU-42"));

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("SKU-42", result.getBody().id());
        server.verify();
    }
}
~~~

Nếu môi trường test không có JSON converter phù hợp, test có thể thất bại khi deserialize DTO; cần cung cấp Jackson/message converter theo dependency của ứng dụng. **MockRestServiceServer không chạy qua socket/TLS/network thật** và thường thay request factory bằng mock. Do đó nó **không chứng minh connect/read timeout, pooling, PATCH support hoặc redirect của request factory production**.

### 13.1. Test những nhánh nào?

| Kịch bản | Điều cần xác minh |
| --- | --- |
| GET 200 JSON | URL, method, Accept, Authorization (không log token), DTO và status. |
| POST 201 + Location | Request body/Content-Type, Location, DTO, Idempotency-Key. |
| PUT 204 | Không parse body rỗng; status và If-Match đúng. |
| PATCH | Đúng HTTP method, Content-Type patch; test thêm với transport hỗ trợ PATCH. |
| DELETE 202/204 | Phân biệt accepted và completed; không yêu cầu body khi không có. |
| HEAD | Header Content-Length/ETag, không cố đọc body. |
| List&lt;ProductDto&gt; | ParameterizedTypeReference giúp giải mã đúng kiểu phần tử. |
| HTTP 400/401/404/409 | Error handler ném đúng exception, gateway map lỗi nghiệp vụ. |
| HTTP 429 + Retry-After | Không retry tức thì; parse hint và giới hạn số lần. |
| HTTP 502/503/504 | Chỉ retry nếu policy/method hợp lệ; tổng deadline không vượt mức. |
| JSON malformed hoặc Content-Type lạ | Decode error riêng, không nhầm thành HTTP 503. |
| URL chứa slash, dấu %, Unicode trong ID | URI sau encoding đúng template và host, không mất path prefix. |
| Header trùng hoặc token đổi origin | Không sao chép credential tới host khác. |
| Response body lớn/gián đoạn | Tầng transport/streaming nhận lỗi, không coi HTTP 200 là tải hoàn tất. |

### 13.2. Test lỗi 429 trong Spring

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withStatus;

import org.springframework.http.HttpStatus;
import org.springframework.web.client.HttpClientErrorException;

server.expect(requestTo("https://api.example.com/v1/products"))
        .andExpect(method(HttpMethod.GET))
        .andRespond(withStatus(HttpStatus.TOO_MANY_REQUESTS)
                .header("Retry-After", "30"));

HttpClientErrorException ex = assertThrows(
        HttpClientErrorException.class,
        () -> client.exchange(
                "https://api.example.com/v1/products",
                HttpMethod.GET,
                new HttpEntity<Void>(null, new HttpHeaders()),
                String.class));

assertEquals(429, ex.getStatusCode().value());
assertEquals("30", ex.getResponseHeaders().getFirst("Retry-After"));
server.verify();
~~~

Đây là **đoạn kiểm thử bổ sung** dùng biến **server** và **client** đã được khởi tạo trong test. Không chạy nó nối tiếp test GET 200 nếu server đã **verify**/còn kỳ vọng khác mà chưa thiết lập mới. Ý nghĩa của test: **exchange không trả ResponseEntity&lt;String&gt; bình thường khi error handler mặc định thấy 429**, nhưng exception vẫn có status/headers để policy xử lý.

### 13.3. Test transport thật khi có yêu cầu vận hành

Khi cần xác minh thời gian chờ, connection reset, redirect qua nhiều host, PATCH hoặc TLS, dùng HTTP server giả lập chạy qua socket thật như **MockWebServer/WireMock** và cấu hình **ClientHttpRequestFactory giống production**. Cần thử cả server gửi 200 rồi cắt body, 503 trả chậm, 429 Retry-After dài, response 204 không body và redirect sang host bị cấm.

Chỉ kiểm tra ResponseEntity cuối không thể chứng minh request không từng gửi tới một host ngoài allowlist. Với redirect/SSRF test, đếm request ở host không cho phép và xác minh **bằng 0**.

## 14. Ví dụ thiết kế một gateway tích hợp thực tế

Một gateway có thể cung cấp API nghiệp vụ rõ ràng, giấu RestTemplate khỏi service gọi nó:

~~~java
import java.net.URI;
import java.util.List;
import java.util.Map;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.DefaultUriBuilderFactory;

public final class ProductGateway {
    public record ProductDto(String id, String name, long stock) {}

    private final RestTemplate client;
    private final DefaultUriBuilderFactory uriFactory;

    public ProductGateway(RestTemplate client) {
        this.client = client;
        this.uriFactory =
                new DefaultUriBuilderFactory("https://api.example.com");
        this.uriFactory.setEncodingMode(
                DefaultUriBuilderFactory.EncodingMode.TEMPLATE_AND_VALUES);
    }

    public ProductDto findOne(String rawId, String bearerToken) {
        if (rawId == null || !rawId.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        URI uri = uriFactory.uriString("/v1/products/{id}")
                .build(Map.of("id", rawId));

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(bearerToken);

        ResponseEntity<ProductDto> result = client.exchange(
                uri, HttpMethod.GET,
                new HttpEntity<Void>(null, headers),
                ProductDto.class);

        if (!result.getStatusCode().is2xxSuccessful()
                || result.getBody() == null) {
            throw new IllegalStateException("Unexpected product response");
        }
        return result.getBody();
    }

    public List<ProductDto> findAll(String bearerToken) {
        URI uri = uriFactory.uriString("/v1/products").build();

        HttpHeaders headers = new HttpHeaders();
        headers.setAccept(List.of(MediaType.APPLICATION_JSON));
        headers.setBearerAuth(bearerToken);

        ParameterizedTypeReference<List<ProductDto>> type =
                new ParameterizedTypeReference<List<ProductDto>>() {};

        ResponseEntity<List<ProductDto>> result = client.exchange(
                uri, HttpMethod.GET,
                new HttpEntity<Void>(null, headers),
                type);

        List<ProductDto> body = result.getBody();
        if (body == null) {
            throw new IllegalStateException("Missing product list");
        }
        return body;
    }
}
~~~

Đây là ví dụ minh họa **cách tách gateway khỏi nghiệp vụ**, chưa triển khai token provider, error mapping, metrics, logging, retry, deadline hay config URL theo môi trường. Đối với production, truyền base URL từ cấu hình đáng tin cậy thay vì hard-code, truyền credential qua một provider được quản lý, dùng request factory có timeout/pool phù hợp và xác định hợp đồng exception cho caller.

## 15. Checklist trước khi dùng exchange trong production

1. **Xác định URL và method** từ API contract; không đưa full URL không tin cậy trực tiếp vào transport.
2. **Tạo HttpEntity đúng mục đích:** headers-only cho GET/DELETE, body+headers cho POST/PUT/PATCH.
3. **Đặt Accept và Content-Type hợp lý:** Accept nói về response, Content-Type mô tả request body.
4. **Sử dụng RequestEntity khi cần gói URL + method + headers + body**, không nhầm với ResponseEntity.
5. **Chọn responseType đúng:** **Void.class** khi không cần body, **Class&lt;T&gt;** cho DTO, **ParameterizedTypeReference** cho generic.
6. **Đọc status/headers/body theo semantics**; 201/202/204/206/304 không phải những dạng 200 JSON giống nhau.
7. **Xử lý error handler mặc định:** 4xx/5xx thường ném **RestClientResponseException**; transport timeout là loại khác.
8. **Không tự retry mọi lỗi:** xét 408/429/5xx, Retry-After, idempotency, khả năng replay body, deadline và rate limit.
9. **Chọn ClientHttpRequestFactory phù hợp:** PATCH, timeout, pool, TLS, proxy và redirect phải được kiểm thử.
10. **Đảm bảo RestTemplate cấu hình xong trước khi chia sẻ**; tránh thay đổi converter/interceptor giữa các request đồng thời.
11. **Không buffer/log vô hạn body**; giới hạn request/response, bảo vệ credential và dữ liệu cá nhân.
12. **Kiểm thử ở hai lớp:** MockRestServiceServer cho semantics Spring và server qua socket cho transport/network.

**Ghi nhớ:** **exchange** là phương thức linh hoạt của RestTemplate vì nó kết hợp **URL + HttpMethod + HttpEntity + kiểu response** và trả **ResponseEntity**. Dùng đúng các lớp này giúp quản lý header/body/status chặt chẽ; nhưng sự tin cậy khi tích hợp còn đến từ **URI an toàn, error mapping, idempotency, timeout, request factory, pooling, quan sát và kiểm thử lỗi mạng**.

### Tài liệu tham khảo

- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestTemplate, RestClient, converter, error handling.
- [Spring Framework — RestTemplate API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html) — các overload exchange và phương thức HTTP.
- [Spring Framework — HttpEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/HttpEntity.html) — headers/body của request hoặc response.
- [Spring Framework — RequestEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/RequestEntity.html) — method, URL, headers, body.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html) — status, headers và body.
- [Spring Framework — ParameterizedTypeReference](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html) — lưu generic type ở runtime.
- [Spring Framework — MockRestServiceServer](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/test/web/client/MockRestServiceServer.html) — kiểm thử REST client mà không cần network thật.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — method, status, conditional request, retry và idempotency.
