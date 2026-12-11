# Khai báo hợp đồng gọi bằng @HttpExchange và annotation theo phương thức HTTP

> **Chương:** HTTP Interface  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` — Thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, từ URI, header, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử những tình huống mạng bất thường.  
> **Phạm vi:** Spring HTTP Interface (declarative HTTP client) với `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@PutExchange`, `@PatchExchange`, `@DeleteExchange`, được thực thi bởi proxy thông qua `RestClient` hoặc `WebClient`. Ví dụ chủ yếu dùng Spring Framework 6.1+ và Java 17+.

## 1. Vì sao cần khai báo một HTTP interface?

Giả sử service đặt hàng gọi API kho. Một đoạn mã thông thường với client fluent:

```java
ResponseEntity<StockDto> response = restClient.get()
        .uri("/v1/stock/{sku}", sku)
        .header("X-Correlation-ID", correlationId)
        .retrieve()
        .toEntity(StockDto.class);
```

Khi số endpoint tăng, lặp lại `get()`, `post()`, `uri()`, `contentType()`, `retrieve()` và các quy tắc header tại nhiều chỗ có thể làm hợp đồng tích hợp khó đọc. Spring HTTP Interface cho phép mô tả **phương thức HTTP, đường dẫn, header, tham số và kiểu trả về** dưới dạng một interface Java:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1/stock", accept = "application/json")
public interface StockHttpApi {
    @GetExchange("/{sku}")
    ResponseEntity<StockDto> find(
            @PathVariable("sku") String sku,
            @RequestHeader("X-Correlation-ID") String correlationId);
}
```

Sau khi tạo proxy, caller chỉ gọi:

```java
ResponseEntity<StockDto> response =
        stockApi.find("P-42", "request-729");
```

**Đó vẫn là một HTTP request tới dịch vụ bên ngoài**, không phải lời gọi Java trực tiếp sang một đối tượng lưu trong bộ nhớ. Spring tạo proxy để biến lời gọi phương thức Java thành HTTP exchange thông qua HTTP client adapter.

Điểm quan trọng: **annotation mô tả hợp đồng gửi request, không bảo đảm tích hợp tự động tin cậy**. Timeout, connection pooling, proxy, TLS, authentication, retry, idempotency, logging và xử lý lỗi phụ thuộc cách cấu hình client bên dưới.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP Interface phía client với Spring MVC controller mapping phía server.
2. Hiểu vai trò của `@HttpExchange` và các annotation theo HTTP method.
3. Gắn `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody`, `@RequestPart` theo hợp đồng API.
4. Tạo proxy bằng `HttpServiceProxyFactory` kết hợp `RestClientAdapter` hoặc `WebClientAdapter`.
5. Chọn kiểu trả về phù hợp: DTO, `ResponseEntity<T>`, `Mono<T>`, `Flux<T>`.
6. Phân biệt lỗi HTTP, lỗi transport và tình huống chưa biết kết quả sau timeout.
7. Kiểm thử request trên wire và đánh giá trade-off khi chuyển từ code thủ công sang interface khai báo.

## 2. Mô hình hoạt động của HTTP Interface

HTTP Interface không thay thế HTTP client thực. Nó là **lớp hợp đồng và proxy** đặt trên một adapter.

```mermaid
flowchart LR
    A["OrderService"] --> B["InventoryHttpApi<br/>interface + annotations"]
    B --> C["HTTP service proxy<br/>HttpServiceProxyFactory"]
    C --> D["HttpExchangeAdapter"]
    D --> E["RestClientAdapter<br/>blocking"]
    D --> F["WebClientAdapter<br/>reactive"]
    E --> G["HTTP transport<br/>JDK / Apache / ..."]
    F --> H["Reactive connector<br/>Reactor Netty / ..."]
    G --> I["API kho / gateway"]
    H --> I
```

Một phương thức Java như `inventory.find("P-42", correlationId)` được chuyển thành:

```http
GET /v1/stock/P-42 HTTP/1.1
Host: stock.example.test
Accept: application/json
X-Correlation-ID: request-729
```

Các bước về mặt khái niệm:

1. Java gọi method trên **proxy** (không có implementation thủ công cho mỗi endpoint).
2. Proxy tìm metadata `@HttpExchange` và annotation liên quan.
3. Adapter chọn method, resolve URI template, tạo headers/body và truyền vào HTTP client đã cấu hình.
4. Client thực hiện request theo transport thực: DNS, kết nối, TLS, proxy, timeout.
5. Response được giải mã theo kiểu trả về, error handler và message converters/codecs.
6. Caller nhận dữ liệu, status/headers nếu kiểu trả về chứa chúng, hoặc nhận exception/error signal.

**Đừng nhầm `HttpServiceProxyFactory` với HTTP server hoặc reverse proxy.** Đây là factory tạo Java object proxy **ở phía ứng dụng gọi dịch vụ**. Nó không định tuyến request trên mạng như Nginx hay API gateway.

## 3. Phiên bản Spring và thư viện liên quan

Spring HTTP Interface và các annotation thuộc hệ sinh thái **Spring Framework 6.0 trở lên**, còn `RestClient` được giới thiệu từ **Spring Framework 6.1**.

| Nền tảng | Sự hỗ trợ cần lưu ý | Hướng thực hành |
| --- | --- | --- |
| Spring Framework 5.x / Boot 2.x | Không có HTTP Interface kiểu Spring 6 | Không chỉ import annotation rồi mong code chạy; cân nhắc kế hoạch nâng nền tảng |
| Spring Framework 6.0 | Có HTTP Interface; chưa có RestClient | Có thể dùng `WebClient` và adapter tương thích phiên bản |
| Spring Framework 6.1+ | Có `RestClient`, HTTP Interface và adapter tương ứng | Ví dụ `RestClientAdapter` + `HttpServiceProxyFactory.builderFor(...)` |
| Các dòng Spring Framework mới hơn | API tiếp tục phát triển, có thể thay đổi builder/adapter/phương thức tiện ích | Kiểm tra Javadoc và dependency/BOM của phiên bản chính xác |

Với dự án Spring Boot, nên sử dụng **dependency management/BOM** do Boot hỗ trợ; không trộn tùy tiện `spring-web`, `spring-webflux` và `spring-core` của các dòng khác nhau. Những phiên bản Boot cũ không có Framework 6.x cũng có thể đòi nâng JDK và chuyển các API `javax.*` sang `jakarta.*` khi nâng nền tảng.

**Các thành phần cần biết:**

| Thành phần | Vị trí điển hình | Vai trò |
| --- | --- | --- |
| `@HttpExchange` và `@GetExchange`... | `org.springframework.web.service.annotation` | Mô tả hợp đồng HTTP |
| `HttpServiceProxyFactory` | `org.springframework.web.service.invoker` | Tạo implementation proxy |
| `RestClient` | `org.springframework.web.client` | HTTP client đồng bộ |
| `RestClientAdapter` | `org.springframework.web.client.support` | Adapter cho RestClient |
| `WebClient` | `org.springframework.web.reactive.function.client` | HTTP client với API reactive |
| `WebClientAdapter` | `org.springframework.web.reactive.function.client.support` | Adapter cho WebClient |
| `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` | `org.springframework.web.bind.annotation` | Gắn method arguments vào HTTP request |
| `ResponseEntity<T>` | `org.springframework.http` | Đưa status, headers và body về caller |

Nếu dự án chỉ cần HTTP Interface đồng bộ với `RestClient`, `spring-web`/starter tương ứng thường đủ cho API này. Nếu dùng `WebClient` và `Mono`/`Flux`, cần các dependency reactive tương ứng (`spring-webflux`, Reactor và connector hỗ trợ). Đừng thêm toàn bộ WebFlux vào một ứng dụng đồng bộ chỉ vì tên “HTTP Interface”; hãy chọn theo nhu cầu thực tế.

## 4. @HttpExchange: hợp đồng chung cho một service

`@HttpExchange` là annotation tổng quát có thể gắn ở **interface** hoặc **method**, tùy cách dùng. Trên interface, nó thường chứa phần URI chung, `Accept` và các thuộc tính chung khác.

```java
import org.springframework.http.MediaType;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(
        url = "/v1/orders",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface OrderHttpApi {
    // Các phương thức được khai báo bên dưới.
}
```

Khi phương thức có:

```java
@GetExchange("/{id}")
OrderDto getById(@PathVariable("id") String id);
```

...và HTTP client có base URL `https://orders.example.test`, request đích mong muốn là:

```http
GET /v1/orders/order-42 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

### 4.1. Những thuộc tính cần phân biệt

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `url` | URI template, thường có thể ghép với đường dẫn cấp interface | `"/v1/orders"`, `"/{id}"` |
| `method` | Chuỗi tên HTTP method khi dùng `@HttpExchange` tổng quát | `"HEAD"`, `"OPTIONS"` |
| `contentType` | Giá trị `Content-Type` cho **request body** | `"application/json"` |
| `accept` | Media type mong muốn cho **response** | `"application/json"` |

Không có nghĩa mọi method đều cần ghi `Content-Type`: một GET không body thường chỉ cần `Accept`. Ngược lại, POST có JSON body nên nêu `Content-Type: application/json` nếu đó là hợp đồng API.

### 4.2. Method-level annotations ghi đè hoặc bổ sung phạm vi

Các annotation như `@GetExchange` và `@PostExchange` là biến thể chuyên biệt theo HTTP method. Chúng có thuộc tính URL và một số thuộc tính trao đổi tương ứng với `@HttpExchange`. Metadata cấp method được kết hợp với metadata cấp interface theo quy tắc của Spring. **Đừng phỏng đoán cách ghép slash hoặc thứ tự ghi đè** khi hợp đồng phụ thuộc URI chính xác; kiểm thử request thật và tránh cấu hình trùng lặp không cần thiết.

Ví dụ:

```java
@HttpExchange(url = "/v1/orders", accept = "application/json")
interface OrderApi {
    @GetExchange("/{id}")
    OrderDto get(@PathVariable("id") String id);

    @PostExchange(contentType = "application/json")
    ResponseEntity<OrderDto> create(@RequestBody NewOrder request);
}
```

Trong trường hợp trên, GET và POST cùng dùng đường dẫn chung `/v1/orders` nhưng có phương thức, body và response semantics khác nhau.

## 5. Annotation theo từng phương thức HTTP

### 5.1. Bảng mapping

| Annotation | HTTP method | Trường hợp điển hình | Ghi nhớ về retry/idempotency |
| --- | --- | --- | --- |
| `@GetExchange` | GET | Đọc tài nguyên, tìm kiếm | Về ngữ nghĩa là safe, thường có thể retry theo policy |
| `@PostExchange` | POST | Tạo resource, gửi command, bắt đầu job | Có thể có side effect; cần idempotency hoặc đối soát trước retry |
| `@PutExchange` | PUT | Thay thế representation tại một URI | Ngữ nghĩa idempotent khi server tuân thủ; vẫn cần xem precondition và lỗi mạng |
| `@PatchExchange` | PATCH | Cập nhật một phần tài nguyên | Không mặc định idempotent; phụ thuộc loại patch và hợp đồng |
| `@DeleteExchange` | DELETE | Xóa tài nguyên | Ngữ nghĩa idempotent về intended effect, nhưng response sau lần đầu có thể khác |
| `@HttpExchange(method = "HEAD", ...)` | HEAD | Đọc metadata không tải response body | Không cố parse DTO từ response body không tồn tại |
| `@HttpExchange(method = "OPTIONS", ...)` | OPTIONS | Hỏi capabilities theo API | Kiểm tra headers và contract, không lẫn với preflight browser |

Nhóm annotation chuyên biệt giúp người đọc nhận ra ý định mà không cần nhìn chuỗi `method`. Khi cần một method không có annotation chuyên biệt, có thể dùng `@HttpExchange(method = "...")` theo hợp đồng adapter.

### 5.2. GET: lấy tài nguyên theo path variable

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> getById(
        @PathVariable("id") String orderId,
        @RequestHeader("X-Correlation-ID") String correlationId);
```

Tại method này:

- `@PathVariable("id")` ràng buộc `orderId` vào `{id}` trong path template.
- `@RequestHeader("X-Correlation-ID")` thêm header theo từng request.
- `ResponseEntity<OrderDto>` giữ status, headers và body để caller xử lý đúng `200`, `304` hoặc các status mà contract cho phép.
- Lỗi 4xx/5xx thường do adapter bên dưới phát sinh exception theo status handler hiện hành; interface không tự quyết định 404 = `Optional.empty()`.

### 5.3. POST: JSON body và khóa idempotency

```java
@PostExchange(contentType = "application/json")
ResponseEntity<OrderDto> create(
        @RequestBody NewOrder request,
        @RequestHeader("Idempotency-Key") String idempotencyKey);
```

Request minh họa:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.test
Accept: application/json
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"P-42","quantity":2}
```

**Thêm `Idempotency-Key` không tự làm POST idempotent.** Nó chỉ có giá trị khi đối tác công bố và triển khai cơ chế nhận diện thao tác trùng, thời gian lưu khóa, xử lý payload khác nhau cùng khóa và kết quả retry. Với POST mất response, client có thể không biết server đã tạo đơn hay chưa.

### 5.4. PUT: thay thế và precondition

```java
@PutExchange(url = "/{id}", contentType = "application/json")
ResponseEntity<OrderDto> replace(
        @PathVariable("id") String id,
        @RequestBody NewOrder representation,
        @RequestHeader("If-Match") String etag);
```

`If-Match` cho phép precondition dựa trên ETag theo hợp đồng HTTP. Nếu tài nguyên đã thay đổi, server có thể trả `412 Precondition Failed`; đó thường là xung đột cần giải quyết, **không phải lý do để client tự retry cùng payload và cùng ETag vô hạn**.

### 5.5. PATCH: cập nhật một phần

```java
@PatchExchange(
        url = "/{id}",
        contentType = "application/merge-patch+json")
ResponseEntity<OrderDto> updateFields(
        @PathVariable("id") String id,
        @RequestBody java.util.Map<String, Object> changes);
```

Ví dụ giả định API hỗ trợ JSON Merge Patch. Không tự cho rằng mọi server PATCH đều dùng `application/merge-patch+json`, hoặc một `Map` bất kỳ có nghĩa là cập nhật một phần đúng chuẩn.

**Lưu ý transport:** Một số request factory dựa trên API cũ như `HttpURLConnection` có thể không hỗ trợ PATCH giống Apache HttpClient 5 hoặc transport hiện đại. Annotation đúng không bảo đảm phương thức có thể phát đi qua mọi transport; cần kiểm thử cấu hình request factory thực.

### 5.6. DELETE: thành công không nhất thiết có body

```java
@DeleteExchange("/{id}")
ResponseEntity<Void> delete(
        @PathVariable("id") String id);
```

Một DELETE thành công có thể trả `200`, `202` hoặc `204` theo hợp đồng. Dùng `ResponseEntity<Void>` khi cần biết status/headers nhưng không yêu cầu representation body. Nếu trả `202 Accepted`, request xóa có thể chưa hoàn tất tại thời điểm nhận response.

### 5.7. HEAD và OPTIONS bằng @HttpExchange

```java
@HttpExchange(method = "HEAD", url = "/{id}")
ResponseEntity<Void> head(
        @PathVariable("id") String id);

@HttpExchange(method = "OPTIONS", url = "")
ResponseEntity<Void> options();
```

HEAD không chứa response message body; metadata như `ETag`, `Last-Modified` có thể được lấy từ headers. Không tạo DTO parser kỳ vọng JSON body ở HEAD. OPTIONS chỉ hữu ích nếu API/gateway định nghĩa kết quả tương ứng; không nên nhầm mọi OPTIONS với browser CORS preflight.

## 6. Một interface hoàn chỉnh cho API đơn hàng

Ví dụ dưới gồm GET tìm kiếm, GET theo ID, POST, PUT, PATCH và DELETE. Nó là **hợp đồng phía client**; các record DTO và factory được minh họa riêng.

```java
import java.util.List;
import java.util.Map;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.DeleteExchange;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PatchExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.annotation.PutExchange;

@HttpExchange(
        url = "/v1/orders",
        accept = MediaType.APPLICATION_JSON_VALUE)
public interface OrderHttpApi {

    @GetExchange("/{id}")
    ResponseEntity<OrderDto> get(
            @PathVariable("id") String id,
            @RequestHeader("X-Correlation-ID") String correlationId);

    @GetExchange
    List<OrderDto> search(
            @RequestParam("state") String state,
            @RequestParam("limit") int limit);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
            @RequestBody NewOrder request,
            @RequestHeader("Idempotency-Key") String operationKey);

    @PutExchange(
            url = "/{id}",
            contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> replace(
            @PathVariable("id") String id,
            @RequestBody NewOrder order,
            @RequestHeader("If-Match") String etag);

    @PatchExchange(
            url = "/{id}",
            contentType = "application/merge-patch+json")
    ResponseEntity<OrderDto> patch(
            @PathVariable("id") String id,
            @RequestBody Map<String, Object> changes);

    @DeleteExchange("/{id}")
    ResponseEntity<Void> delete(@PathVariable("id") String id);
}
```

DTO minh họa, đặt trong file riêng hoặc phạm vi package phù hợp:

```java
public record NewOrder(String productId, int quantity) {}

// Minh họa; nếu tách thành nhiều top-level public records,
// mỗi record cần đặt ở file Java tương ứng.
public record OrderDto(String id, String state, int quantity) {}
```

### 6.1. Đọc hợp đồng từ một method

```java
List<OrderDto> orders = api.search("OPEN", 20);
```

Dự kiến sẽ tạo request tương tự:

```http
GET /v1/orders?state=OPEN&limit=20 HTTP/1.1
Host: orders.example.test
Accept: application/json
```

Nhưng **không suy ra một raw query duy nhất từ chữ ký Java** khi dữ liệu có khoảng trắng, dấu `+`, Unicode hoặc tham số lặp. Cách mã hóa phụ thuộc URI builder và adapter. Luôn kiểm thử raw path/query nếu API dùng ký HMAC hoặc có quy tắc canonicalization.

### 6.2. Hợp đồng method và hợp đồng nghiệp vụ khác nhau

Interface ở trên mô tả cách **gửi một HTTP request**. Nó chưa xác định đầy đủ:

- `404` có nghĩa đơn hàng không tồn tại hay route sai?
- `201` phải trả `Location`, `ETag` và body ra sao?
- `202` có operation ID nào để theo dõi?
- `409` và `412` cần mapping sang domain errors gì?
- `429` có `Retry-After`, và chính sách backoff là gì?
- POST timeout sau khi gửi body có được phát lại không?
- Dữ liệu validation trong Problem Details hoặc JSON lỗi vendor được đọc thế nào?

Những quy tắc này thuộc **adapter/contract và chính sách nghiệp vụ**, không tự sinh từ annotation.

## 7. Annotation bind tham số, headers và body

### 7.1. @PathVariable: path segment khác query parameter

```java
@GetExchange("/{orderId}/lines/{lineId}")
OrderLineDto line(
        @PathVariable("orderId") String orderId,
        @PathVariable("lineId") String lineId);
```

`@PathVariable` được giải từ URI template. Nếu giá trị chứa `/`, `?`, `#`, `%` hoặc Unicode, cần biết cách Spring encode URI template trong cấu hình đang dùng. **Không nối giá trị đầu vào vào URL bằng phép cộng chuỗi** trước khi gọi interface, vì có thể làm thay đổi cấu trúc path hoặc tạo URL sai.

Nếu một định danh có dấu `/` theo đúng hợp đồng, cần kiểm thử behavior chính xác của URI builder/gateway, bao gồm encoded slash `%2F` và các proxy có thể decode/normalize trước khi định tuyến. Không mặc định mọi server xử lý slash encoded giống nhau.

### 7.2. @RequestParam: query và nhiều giá trị

```java
@GetExchange
List<OrderDto> search(
        @RequestParam("state") String state,
        @RequestParam("limit") int limit);
```

Khi dùng cho một GET thông thường, các tham số đi vào query string theo URI encoding được cấu hình. Ví dụ `state=AWAITING%20PAYMENT` hoặc cách encode khác theo quy tắc builder. Nếu backend đòi key lặp `tag=a&tag=b`, danh sách values và thứ tự cần được test theo hợp đồng.

Đừng đánh đồng `@RequestParam` với `@RequestBody`. Query parameters nằm trong URI, thường dễ xuất hiện ở access log, proxy và hệ thống quan sát. **Không truyền mật khẩu, access token hay refresh token qua query string** khi API không bắt buộc và không có biện pháp bảo vệ đặc biệt.

### 7.3. @RequestHeader: static vs dynamic

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> get(
        @PathVariable("id") String id,
        @RequestHeader("Authorization") String authorization,
        @RequestHeader("X-Correlation-ID") String correlationId);
```

Về mặt kỹ thuật, có thể truyền header như trên, nhưng trong thiết kế ứng dụng thường nên:

- Để service nhận **token provider** theo security principal và truyền đúng Bearer token.
- Dùng **interceptor/filter** cho headers chung được áp chính sách bảo mật ở một chỗ.
- Tránh đặt access token của nhiều tenant trong `defaultHeader` trên một client dùng chung.
- Không log nguyên `Authorization`, `Cookie`, `Proxy-Authorization`, client secret hoặc các custom secret headers.

Nếu dùng `@RequestHeader("Authorization")`, caller phải truyền chuỗi đầy đủ như `"Bearer " + accessToken` theo contract. Annotation không tự refresh OAuth token và không xác minh token audience.

### 7.4. @RequestBody: JSON, form và streaming

```java
@PostExchange(
        url = "/v1/invoices",
        contentType = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<InvoiceDto> createInvoice(
        @RequestBody NewInvoice invoice);
```

`@RequestBody` chỉ ra nguồn body từ một tham số Java, nhưng **encoding thực tế** do HTTP message converter/codec của client quyết định. Để JSON hoạt động, cần converter/codec tương thích với DTO và media type. Với streaming hoặc body rất lớn, không mặc định mọi giá trị `@RequestBody` đều được ghi theo cơ chế không buffer.

### 7.5. @RequestPart: multipart/form-data

```java
@PostExchange(
        url = "/v1/documents",
        contentType = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<UploadReceipt> upload(
        @RequestPart("metadata") DocumentMetadata metadata,
        @RequestPart("file") org.springframework.core.io.Resource file);
```

Đây là mô hình multipart minh họa. Để chạy, message converter/codec và `Resource` phải phù hợp; cần xác minh **filename, part Content-Type, Content-Disposition, boundary, size limit** với API đối tác và transport cụ thể. Không đặt `Content-Type: multipart/form-data` kèm boundary tự chế vào request một cách tùy tiện; để multipart encoder tạo boundary đúng.

Khi upload file có side effect, retry sau timeout không tự an toàn. Cần idempotency hoặc cơ chế xác minh upload hiện hữu.

### 7.6. Những metadata chưa đủ để kiểm tra hợp lệ

Một interface khai báo:

```java
@PostExchange(contentType = "application/json")
OrderDto create(@RequestBody NewOrder request);
```

**Không mặc định `quantity > 0` được kiểm tra tự động trước HTTP call**, cũng không mặc định server sẽ trả Problem Details. Input validation (Jakarta Validation hoặc code nghiệp vụ), error mapping, schema checking và contract testing vẫn cần được thiết kế riêng.

## 8. Tạo proxy đồng bộ với RestClientAdapter

Với Spring Framework 6.1+, `RestClient` là lựa chọn phù hợp cho Java application đồng bộ. Proxy dùng `RestClientAdapter` để chuyển method trên interface thành request.

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultHeader("User-Agent", "order-integrator/1.0")
        .build();

HttpServiceProxyFactory factory = HttpServiceProxyFactory
        .builderFor(RestClientAdapter.create(restClient))
        .build();

OrderHttpApi api = factory.createClient(OrderHttpApi.class);

ResponseEntity<OrderDto> response =
        api.get("order-42", "request-729");
```

Ở đây `api` là Java proxy. Lời gọi `api.get(...)` **thực hiện request đồng bộ** và chờ đến khi call hoàn tất hoặc thất bại theo timeout/transport. Không cần gọi `subscribe()`.

**Điều phải nhớ:** `RestClientAdapter` không tự:

- Chọn proxy doanh nghiệp đúng hạ tầng.
- Cấu hình pool, TLS hoặc mTLS.
- Cấp hoặc refresh Bearer token.
- Thiết lập retry/circuit breaker/time budget.
- Chuyển mọi 4xx/5xx thành exception miền có ý nghĩa.

Những việc này thuộc `RestClient`, request factory, các interceptor/status handlers và lớp adapter ứng dụng.

### 8.1. Bean Spring Boot minh họa

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration
public class OrderHttpClientConfiguration {

    @Bean
    OrderHttpApi orderHttpApi(RestClient.Builder builder) {
        RestClient restClient = builder
                .baseUrl("https://orders.example.test")
                .build();

        return HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(restClient))
                .build()
                .createClient(OrderHttpApi.class);
    }
}
```

Ví dụ giả định dự án có auto-configuration `RestClient.Builder` của Spring Boot tương thích. Ứng dụng không dùng Boot có thể tự khai báo builder. Khi nhiều downstream dùng cùng kiểu builder, không để base URL/header/credential của một nhà cung cấp **rò sang nhà cung cấp khác**; quản lý customization và vòng đời bean rõ ràng.

### 8.2. Có thể giữ transport Apache HttpClient 5

Một ứng dụng trước đây đã cấu hình Apache HttpClient 5 với connection pool cho `RestTemplate` hoặc `RestClient` có thể tiếp tục dùng transport thích hợp bên dưới `RestClientAdapter`:

```text
OrderHttpApi
  -> HttpServiceProxyFactory
  -> RestClientAdapter
  -> RestClient
  -> HttpComponentsClientHttpRequestFactory
  -> Apache HttpClient 5 + PoolingHttpClientConnectionManager
```

Lợi ích là thay đổi **cách khai báo hợp đồng Java** mà không bắt buộc thay TLS/proxy/pooling. Tuy nhiên, Spring bean nào sở hữu `CloseableHttpClient` và connection manager phải được quy định rõ, tránh tạo một pool mỗi method hoặc quên đóng tài nguyên lúc shutdown.

## 9. Tạo proxy reactive với WebClientAdapter

Nếu service đã dùng Spring WebFlux/Reactor và cần xử lý bất đồng bộ, có thể dùng `WebClientAdapter`. Interface thường khai báo `Mono<T>` hoặc `Flux<T>` làm kết quả.

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@HttpExchange(url = "/v1/orders", accept = "application/json")
public interface ReactiveOrderHttpApi {

    @GetExchange("/{id}")
    Mono<OrderDto> get(@PathVariable("id") String id);

    @GetExchange
    Flux<OrderDto> list();
}
```

Tạo proxy:

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

WebClient webClient = WebClient.builder()
        .baseUrl("https://orders.example.test")
        .build();

ReactiveOrderHttpApi api = HttpServiceProxyFactory
        .builderFor(WebClientAdapter.create(webClient))
        .build()
        .createClient(ReactiveOrderHttpApi.class);

Mono<OrderDto> pending = api.get("order-42");
// Với WebClient thông thường, request được thực thi khi
// pending được subscribe (controller WebFlux, StepVerifier, v.v.).
```

### 9.1. Không dùng RestClientAdapter rồi mặc định nhận được Mono bất đồng bộ

`RestClient` vốn là API đồng bộ. Nếu yêu cầu return type `Mono<OrderDto>` hoặc `Flux<OrderDto>` theo Reactive Streams, nên dùng **WebClientAdapter và transport reactive** phù hợp; đừng kỳ vọng việc đổi kiểu trả về trên interface tự biến I/O blocking thành non-blocking.

### 9.2. Subscription và tác dụng phụ

Một lời gọi `api.get("order-42")` với WebClientAdapter thường trả một publisher lạnh. Hãy cẩn thận:

```java
Mono<OrderDto> once = api.get("order-42");

// Mỗi block() tạo một subscription mới:
OrderDto first = once.block();
OrderDto second = once.block();
// Có thể là HAI HTTP GET.
```

Với một POST tạo đơn trả `Mono<OrderDto>`, việc subscribe hai lần có thể gây hai POST. `retry` và `repeat` cũng có thể làm resubscribe và phát lại HTTP request. **HTTP Interface không tự biến reactive calls thành exactly-once**.

### 9.3. Kết hợp reactive thay vì subscribe thủ công trong service

```java
public Mono<OrderDto> findOrder(String id) {
    return api.get(id)
            .doOnNext(order -> metrics.recordRead(order.state()));
}
```

`metrics` trong ví dụ là thành phần do ứng dụng định nghĩa. Ở Spring WebFlux controller, hãy trả `Mono` để framework subscribe; không tự `api.get(id).subscribe()` rồi lại trả cùng publisher. Nếu cần token/correlation ID theo subscription, lấy chúng bằng mô hình context/deferred composition đúng cách, thay vì đọc một `ThreadLocal` cũ lúc assembly.

## 10. Chọn kiểu trả về để không mất status và headers

HTTP Interface có thể trả dữ liệu body hoặc một cấu trúc chứa metadata HTTP, tùy adapter.

| Kiểu trả về điển hình | Thông tin caller giữ lại | Phù hợp khi |
| --- | --- | --- |
| `OrderDto` | DTO đã decode | Endpoint chắc chắn có body, caller không cần status/headers |
| `List<OrderDto>` | Collection đã decode | Endpoint trả một JSON collection vừa phải |
| `ResponseEntity<OrderDto>` | Status, headers và body | Cần `Location`, `ETag`, status 200/201/202 |
| `ResponseEntity<Void>` | Status và headers, không đòi body | HEAD, DELETE 204, một số command |
| `Mono<OrderDto>` | Publisher 0–1 giá trị | WebClientAdapter/reactive |
| `Flux<OrderDto>` | Publisher 0–N giá trị | Reactive streams hoặc nhiều phần tử qua codec phù hợp |
| `Mono<ResponseEntity<OrderDto>>` | Response metadata bất đồng bộ | Reactive use case cần status/headers |

**Không mặc định 2xx luôn có body.** Ví dụ:

- `200 OK` thường có representation body, nhưng cần xem hợp đồng endpoint.
- `201 Created` có thể có `Location` và representation tạo mới.
- `202 Accepted` chỉ có nghĩa đã tiếp nhận yêu cầu; job có thể chưa hoàn tất.
- `204 No Content` không có message body, nên DTO return có thể rỗng hoặc không phù hợp.

Nếu interface chỉ trả `OrderDto`, caller thường **không quan sát trực tiếp** status/`Location`/`ETag` trong kết quả. Với API tạo resource hoặc xử lý bất đồng bộ, `ResponseEntity<T>` hoặc wrapper domain có thể cần thiết hơn.

### 10.1. Ví dụ ResponseEntity và 202

```java
ResponseEntity<OrderDto> response =
        api.create(new NewOrder("P-42", 2), "op-42");

switch (response.getStatusCode().value()) {
    case 201 -> {
        java.net.URI created = response.getHeaders().getLocation();
        // Kiểm tra URI thuộc vùng tin cậy trước khi sử dụng.
    }
    case 202 -> {
        // Theo dõi operation theo contract; không báo job hoàn tất.
    }
    case 200 -> {
        // Validate body và ngữ nghĩa endpoint.
    }
    case 204 -> {
        // Không parse body; xử lý kết quả không nội dung.
    }
    default -> throw new IllegalStateException(
            "Unexpected success status: " + response.getStatusCode());
}
```

Đoạn `switch` chỉ để minh họa các status thành công; trong code thực nên xác định **đúng các status được contract cho phép**, không coi mọi 2xx là kết quả tương đương.

## 11. URI encoding và trường hợp tham số đặc biệt

Trong một HTTP Interface, `@PathVariable` và `@RequestParam` làm code dễ đọc nhưng không giải quyết tự động mọi bài toán canonical URI.

Giả sử caller truyền:

```text
query = "c++ & java"
orderId = "team/a"
customerName = "Nguyễn Văn A"
```

Những ký tự `+`, `&`, `/`, dấu cách và Unicode có ý nghĩa khác nhau theo **path**, **query** và **form encoding**.

| Vị trí | Rủi ro | Cách kiểm thử |
| --- | --- | --- |
| Path variable chứa dấu `/` | Có thể bị giải mã thành separator hoặc bị gateway normalize | So raw path tại server và route thực tế |
| Query chứa dấu `+` | Một số framework/form-style decoder có thể diễn giải là space | So raw query và giá trị decode theo contract |
| Query chứa `&`/`=` | Dữ liệu bị tách thành nhiều params nếu nối chuỗi | Dùng template/binder và kiểm tra |
| Unicode tiếng Việt | Percent encoding UTF-8 không giống biểu diễn hiển thị | Kiểm tra byte/percent sequence |
| Giá trị đã percent-encode | Double encoding `%` thành `%25` | Không encode hai lần; test URI raw |
| Query lặp | Thứ tự và số lần xuất hiện thay đổi | Kiểm tra `tag=a&tag=b` theo hợp đồng |
| URI có chữ ký HMAC | Sai một byte canonical path/query làm chữ ký lỗi | Test canonicalization trước/sau migration |

**Không đặt URL đầu vào từ khách hàng vào phần host/base URL một cách tự do** rồi mong `@PathVariable` bảo vệ SSRF. Host, scheme, port và proxy route phải được kiểm soát bởi adapter/configuration. Với redirect sang host khác, cần quy tắc không rò Bearer token và custom secret headers.

## 12. Annotation khác nhau không thay thế status/error policy

Với RestClientAdapter, nếu origin trả:

```http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://orders.example.test/problems/invalid-order",
  "title": "Đơn hàng không hợp lệ",
  "status": 422,
  "detail": "quantity phải lớn hơn 0",
  "instance": "/requests/req-729"
}
```

...interface method `create(...)` không tự biến response này thành `InvalidOrderException` phù hợp domain. Việc map HTTP status, media type và body thuộc HTTP client/status handler hoặc adapter.

### 12.1. HTTP lỗi, transport lỗi, outcome unknown

| Tình huống | Client biết gì? | Hành động điển hình |
| --- | --- | --- |
| HTTP `400`/`422` có Problem Details | Đã nhận HTTP response lỗi | Đọc type/code ổn định, sửa request; thường không retry nguyên trạng |
| HTTP `401` | Lỗi auth challenge | Refresh/token đúng policy, không lặp vô hạn |
| HTTP `403` | Không đủ quyền | Kiểm tra scope/tenant, không retry mù |
| HTTP `409`/`412` | Xung đột hoặc precondition failed | Xử lý conflict/ETag theo nghiệp vụ |
| HTTP `429` + `Retry-After` | Rate limit | Giảm tải/backoff có giới hạn, xét idempotency |
| HTTP `503` | Có response HTTP | Retry có điều kiện nếu an toàn và còn deadline |
| Connect timeout/TLS/DNS | Không nhận response HTTP của origin | Điều tra transport/proxy/TLS, không giả lập 500 |
| Reset sau POST đã gửi body | Không biết side effect đã xảy ra chưa | **Outcome unknown**; idempotency/đối soát |

### 12.2. Cấu hình RestClient status handler tại adapter

Ví dụ đơn giản chuyển HTTP `404` thành ngoại lệ ứng dụng:

```java
import org.springframework.web.client.RestClient;

RestClient client = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultStatusHandler(
                status -> status.value() == 404,
                (request, response) -> {
                    throw new OrderNotFoundException();
                })
        .build();
```

`OrderNotFoundException` là exception ứng dụng phải định nghĩa. `defaultStatusHandler` chỉ là một trong các điểm ánh xạ lỗi; không cố parse error body rất lớn hoặc chưa biết media type ngay trong handler mà thiếu giới hạn.

**Cẩn thận với bảo mật:** Problem Details `detail` hoặc vendor `message` là đầu vào không đáng tin; có thể chứa PII, token, stack trace. Nên mapping từ HTTP status + stable problem `type` / vendor error code, không rẽ nhánh bằng việc so chuỗi thông điệp tự nhiên.

### 12.3. WebClientAdapter phát lỗi dưới dạng tín hiệu

Với method trả `Mono<OrderDto>`, HTTP 4xx/5xx từ WebClient mặc định thường trở thành **error signal** khi subscriber đăng ký:

```java
Mono<OrderDto> fetched = reactiveApi.get("order-42")
        .onErrorResume(
                org.springframework.web.reactive.function.client
                        .WebClientResponseException.NotFound.class,
                ex -> Mono.empty());
```

Chỉ dùng logic 404 → empty khi hợp đồng thực sự định nghĩa “không có đơn hàng”. Không đổi mọi lỗi thành empty: sẽ che auth failure, rate limiting, upstream outage và timeout.

## 13. Auth, proxy, timeout và retry nằm ở đâu?

Annotation mô tả method/path/headers/body, còn transport và resilience thường cấu hình tại **client/adapter**:

```text
HTTP Interface
  |
  +-- Phần khai báo: method, path, params, headers, body, return type
  |
  +-- HTTP client bên dưới:
        - Base URL, TLS trust/mTLS, proxy, DNS
        - Connect/read/response timeout và request/workflow deadline
        - Connection pool, keep-alive, resource lifecycle
        - Bearer token, client credentials, refresh/challenge
        - Redirect policy, header redaction, tracing
        - Retry/backoff/bulkhead/circuit breaker (nếu được thiết kế)
        - Error handler, JSON codec và streaming
```

### 13.1. Không đặt token của nhiều người dùng ở defaultHeader

```java
// RỦI RO khi dùng chung client cho nhiều users/tenants:
RestClient client = RestClient.builder()
        .baseUrl("https://orders.example.test")
        .defaultHeader("Authorization", "Bearer token-of-user-A")
        .build();
```

Nếu proxy có nhiều caller, token của A có thể được dùng sai cho B. Thay vào đó, cung cấp Bearer token **theo principal/request** thông qua interceptor/filter bảo mật hoặc một method argument có kiểm soát.

### 13.2. Connection pooling và vòng đời proxy

HTTP service proxy thường có vòng đời lâu tương tự bean. Không tạo `RestClient`, `WebClient`, connection manager hoặc proxy **mỗi lần gọi method** nếu không có nhu cầu cách ly đặc biệt. Tái sử dụng có kiểm soát cho phép tận dụng connection pool và các cấu hình chung.

Với Apache HttpClient 5 dưới RestClient, cần giải phóng response entity/stream đúng cách và đóng connection manager theo owner khi shutdown. Với Reactor Netty dưới WebClient, cần quản lý connection pool/event-loop resources và cancellation theo connector. **Proxy interface không đứng ra bảo đảm mọi resource được đóng khi custom code đọc stream sai cách.**

### 13.3. Retry không phải tính năng tự có của annotation

Một phương thức:

```java
@PostExchange(contentType = "application/json")
OrderDto create(@RequestBody NewOrder request);
```

...không được phép phát lại vô hạn chỉ vì khai báo HTTP Interface. Khi gặp timeout sau khi POST được gửi, server có thể đã tạo đơn. Chỉ thiết kế retry nếu:

1. Endpoint hỗ trợ idempotency hoặc có cơ chế đối soát.
2. Có giới hạn số lần và deadline tổng.
3. Có backoff/jitter phù hợp, tôn trọng `Retry-After` khi cần.
4. Request body replayable và credential không bị rò qua redirect.
5. Theo dõi tổng attempts qua HTTP client, gateway và service mesh.

### 13.4. PUT và DELETE idempotent không có nghĩa response giống nhau

Hai DELETE cùng đích có thể lần đầu trả `204`, lần sau trả `404` tùy API; ý định “tài nguyên không còn” có thể đã đạt, nhưng caller vẫn phải xử lý contract cụ thể. PUT cùng representation có ngữ nghĩa idempotent, song `If-Match` có thể trở nên không thỏa sau lần đầu; retry cần xét precondition.

## 14. Chọn HTTP Interface hay viết client thủ công?

HTTP Interface phù hợp khi **hợp đồng endpoint rõ, phương thức nhiều, mapping request lặp lại** và nhóm muốn kiểm thử contract tập trung. Nhưng không phải mọi use case đều cần annotation proxy.

| Tiêu chí | HTTP Interface | RestClient/WebClient trực tiếp |
| --- | --- | --- |
| Mô tả endpoint | Tập trung trong interface, dễ tra cứu | Phân tán trong code adapter hoặc được bọc bằng gateway |
| Tính rõ ràng của method/path | Cao khi annotation đặt tên hợp lý | Cao khi fluent call gần nghiệp vụ |
| Runtime dependency | Có proxy factory và adapter | Có HTTP client và transport |
| Dynamic URI/headers cực phức tạp | Có thể khó diễn đạt chỉ bằng annotation | Dễ tùy biến request spec tại call site |
| Streaming/download kiểm soát resource | Cần thiết kế return type và adapter đặc thù | Có thể dễ xử lý response thủ công hơn |
| Retry/idempotency/timeout | Vẫn cần chính sách bên dưới | Vẫn cần chính sách |
| Domain error mapping | Vẫn cần adapter/wrapper | Vẫn cần adapter/wrapper |
| Mock/test | Mock Java interface tiện lợi nhưng chưa đủ; phải test wire contract | Có thể mock adapter hoặc test HTTP thật |
| Hợp đồng với provider bên ngoài | Không tự đồng bộ OpenAPI hoặc phiên bản API | Không tự đồng bộ OpenAPI hoặc phiên bản API |
| Đa dạng downstream/tenant | Cần cấu hình proxy/client có scope đúng | Cần cấu hình client có scope đúng |

### 14.1. Không đồng nhất HTTP Interface với domain gateway

Ví dụ `OrderHttpApi` chứa `ResponseEntity<OrderDto>` và `@RequestHeader` là **hợp đồng kỹ thuật tới upstream**. Service nghiệp vụ thường cần abstraction khác:

```java
public interface OrderGateway {
    OrderStatus findStatus(String orderId);
    OrderReceipt placeOrder(CreateOrderCommand command);
}
```

Một adapter implement `OrderGateway` có thể dùng `OrderHttpApi`, chuyển status/error sang domain types và giữ auth, retry, idempotency trong phạm vi thích hợp. Không nhất thiết truyền `ResponseEntity` hoặc `WebClientResponseException` đi xuyên toàn bộ lớp nghiệp vụ.

### 14.2. Interface khai báo không tự sinh từ OpenAPI

Spring HTTP Interface và OpenAPI có mục tiêu khác:

- HTTP Interface: khai báo **cách Java client thực hiện HTTP exchange**.
- OpenAPI: mô tả **contract API ở dạng máy đọc**, bao gồm schemas, responses, security và nhiều chi tiết khác.

Việc viết `@GetExchange("/{id}")` không tạo ra cam kết rằng provider thực sự trả `200` với JSON có đủ field. Nếu có OpenAPI của nhà cung cấp, dùng nó làm nguồn hợp đồng tham chiếu và viết **contract tests** xác minh interface phù hợp.

## 15. Kiểm thử: xác nhận annotation tạo đúng HTTP request

Test ở mức Java:

```java
OrderHttpApi api = mock(OrderHttpApi.class);
when(api.get("order-42", "request-729")).thenReturn(response);
```

...chỉ kiểm tra nghiệp vụ gọi interface, **không chứng minh proxy tạo GET đúng URI/header**. Cần một bài test thực thi proxy qua adapter và xác minh request.

### 15.1. Test RestClientAdapter bằng MockRestServiceServer

Ví dụ JUnit Jupiter + `spring-test` với Spring Framework 6.1+:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpInterfaceContractTest {

    @Test
    void getExchangeBindsPathAndCorrelationHeader() {
        RestClient.Builder builder = RestClient.builder()
                .baseUrl("https://orders.example.test");
        MockRestServiceServer mock =
                MockRestServiceServer.bindTo(builder).build();
        RestClient rest = builder.build();

        OrderHttpApi api = HttpServiceProxyFactory
                .builderFor(RestClientAdapter.create(rest))
                .build()
                .createClient(OrderHttpApi.class);

        mock.expect(requestTo(
                    "https://orders.example.test/v1/orders/order-42"))
                .andExpect(method(HttpMethod.GET))
                .andExpect(header("X-Correlation-ID", "request-729"))
                .andRespond(withSuccess(
                    "{\"id\":\"order-42\",\"state\":\"OPEN\","
                            + "\"quantity\":2}",
                    MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> result =
                api.get("order-42", "request-729");

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("order-42", result.getBody().id());
        assertEquals("OPEN", result.getBody().state());
        mock.verify();
    }
}
```

**Test kiểm tra được:** method GET, path đã bind, header correlation và DTO được giải mã qua converter. **Test chưa kiểm tra được:** DNS, TLS/mTLS, forward proxy, connection pooling, redirect thật hoặc lỗi TCP reset. Những điều này cần integration test với server/proxy hoặc môi trường thử nghiệm tương đương production.

### 15.2. Test POST với body và Idempotency-Key

Ví dụ một contract test khác nên cấu hình:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: op-42

{"productId":"P-42","quantity":2}
```

Sau đó xác minh:

1. Annotation `@PostExchange` đã gửi đúng method/path.
2. `@RequestBody` được serialize thành JSON phù hợp.
3. Header `Idempotency-Key` có đúng giá trị từng operation.
4. `201 Created` có `Location` đúng trong `ResponseEntity`.
5. `422 application/problem+json` được map thành lỗi hợp đồng, không biến thành OrderDto rỗng.
6. Một POST bị reset sau khi upstream nhận body **không được tự retry** khi chưa có hỗ trợ idempotency.

### 15.3. Test WebClientAdapter bằng HTTP server cục bộ

Để chứng minh **subscription mới tạo request**, dùng JDK `HttpServer` và `StepVerifier`. Ví dụ này sử dụng Reactor Netty/connector mặc định được cấu hình tương thích trong dự án:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ReactiveHttpInterfaceContractTest {
    record ItemDto(String id) {}

    @org.springframework.web.service.annotation.HttpExchange(
            url = "/v1/items")
    interface ItemApi {
        @org.springframework.web.service.annotation.GetExchange("/{id}")
        Mono<ItemDto> get(
                @org.springframework.web.bind.annotation.PathVariable("id")
                String id);
    }

    @Test
    void requestIsSentOnSubscription() throws Exception {
        AtomicInteger calls = new AtomicInteger();
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 0), 0);

        server.createContext("/v1/items/42", exchange -> {
            calls.incrementAndGet();
            byte[] bytes = "{\"id\":\"42\"}"
                    .getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "application/json");
            exchange.sendResponseHeaders(200, bytes.length);
            try (var output = exchange.getResponseBody()) {
                output.write(bytes);
            }
        });

        server.start();
        try {
            String baseUrl = "http://127.0.0.1:"
                    + server.getAddress().getPort();
            WebClient web = WebClient.builder()
                    .baseUrl(baseUrl)
                    .build();

            ItemApi api = HttpServiceProxyFactory
                    .builderFor(WebClientAdapter.create(web))
                    .build()
                    .createClient(ItemApi.class);

            Mono<ItemDto> publisher = api.get("42");
            assertEquals(0, calls.get()); // Assembly, chưa subscribe.

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();
            assertEquals(1, calls.get());

            StepVerifier.create(publisher)
                    .assertNext(item -> assertEquals("42", item.id()))
                    .verifyComplete();
            assertEquals(2, calls.get()); // Cold publisher.
        } finally {
            server.stop(0);
        }
    }
}
```

Test dùng HTTP plaintext **chỉ trên loopback**. Không suy từ nó rằng TLS, proxy hoặc authentication production đã được kiểm chứng. Khi test request lớn, non-2xx hoặc stream, thêm timeout bảo vệ test để tránh treo CI.

### 15.4. Kiểm thử JSON có trường lạ, body rỗng và type mismatch

Một interface khai báo `OrderDto` có thể gặp:

- JSON có field mới: converter có bỏ qua hay báo lỗi?
- JSON thiếu `id` hoặc `state`: record constructor/validation có cho phép?
- HTTP `204` không body: caller nhận null/empty hay lỗi do kỳ vọng DTO?
- JSON array trong khi method trả một DTO: lỗi decode ra sao?
- `Content-Type: text/html` từ gateway khi HTTP 502: fallback nào?
- Problem Details có `status` khác HTTP status thật: giữ status nào?

Các tình huống này phải được đưa vào test matrix, vì annotation không xác minh đủ schema ở runtime.

## 16. Ma trận kiểm thử thực tế cho HTTP Interface

| Chủ đề | Fixture đầu vào | Kỳ vọng |
| --- | --- | --- |
| GET path | `/orders/{id}`, ID bình thường | Đúng GET và URI |
| Query encoding | `q=c++ & java`, Unicode | Raw query đúng contract; không double encode |
| Repeated query | `tag=a&tag=b` | Giữ đủ values |
| Header theo request | correlation ID và Bearer | Không mất header, không lẫn tenant |
| Header chung | `Accept`, `User-Agent` | Không sai `Content-Type` của GET |
| POST JSON | Body DTO | Đúng Content-Type, schema và charset |
| Multipart | Metadata + file | Đúng boundary/part headers/filename và giới hạn size |
| PUT + ETag | `If-Match` | Xử lý 200/204 và 412 |
| PATCH | HTTP PATCH qua transport thật | Không lỗi do request factory không hỗ trợ |
| DELETE | `204 No Content` | Không parse JSON body |
| HEAD | Có `ETag` nhưng không body | Lấy metadata đúng |
| POST 201 | Có `Location` | Giữ URI/status và validate |
| POST 202 | Operation ID/status endpoint | Không đánh dấu job đã hoàn tất |
| Validation | `422` + Problem Details | Map mã lỗi ổn định, không parse detail bằng chuỗi |
| Auth | 401 rồi refresh | Không lặp vô hạn, đúng audience/token |
| Authorization | 403 | Không retry mù hoặc cấp lại token vô ích |
| Conflict | 409/412 | Domain conflict phù hợp |
| Rate limit | 429 + `Retry-After` | Backoff/deadline, không retry vô hạn |
| Gateway outage | 502/503/504 | Phân loại status và fallback body |
| Transport lỗi | DNS/TLS/connect timeout | Phân biệt với HTTP response 500 |
| Reset sau POST | Server xử lý rồi cắt response | Outcome unknown/idempotency |
| Redirect cross-origin | 302/307 sang host khác | Không rò credential hoặc gửi lại body sai |
| Reactive no subscribe | Tạo `Mono`, không terminal operation | Chưa gửi request |
| Reactive subscribe hai lần | Một cold `Mono`, hai subscribers | Có thể có hai HTTP requests |
| Streaming | SSE/NDJSON hoặc file lớn | Không OOM, xử lý cancellation/resource |
| Pool saturation | Nhiều request đồng thời | Timeout chờ connection có giới hạn, không leak |
| Logs/tracing | Token/cookie/PII giả | Redaction đầy đủ, correlation đúng |

## 17. Những lỗi thiết kế thường gặp

### 17.1. Dùng @GetExchange nhưng gọi API không phát sinh

**Nguyên nhân khả dĩ:** interface dùng `WebClientAdapter` và method trả `Mono`, nhưng không có subscriber. Cách xử lý là **trả/compose publisher** đến controller hoặc một ranh giới thực thi có chủ sở hữu; không gọi `subscribe()` rải rác chỉ để “ép gửi”.

### 17.2. Gọi interface thành công nhưng mất status 202

**Nguyên nhân:** method trả DTO, không còn headers/status để biết response chỉ `202 Accepted`. Sửa contract trả `ResponseEntity<T>` hoặc mô hình domain `Accepted(operationId)`. Không dùng `Mono` completion hoặc method return như bằng chứng job hoàn tất.

### 17.3. API trả 404 bị biến thành lỗi 500 của service mình

**Nguyên nhân:** exception từ RestClient/WebClient chảy qua tầng API nội bộ mà chưa map. Định nghĩa domain mapping: “không tìm thấy” có ý nghĩa gì, chỉ nhận diện theo status/body ổn định. Đừng bắt chung `Exception` rồi trả null.

### 17.4. Proxy không biết đâu là base URL của đối tác

**Nguyên nhân:** cấu hình `RestClient`/`WebClient` thiếu hoặc sai `baseUrl`, hoặc các proxy có scope lẫn nhau. Gắn base URL rõ tại bean config theo downstream. Không cho phép caller tùy ý thay hostname từ dữ liệu không tin cậy.

### 17.5. Tưởng @PostExchange làm retry an toàn

**Nguyên nhân:** nhầm declarative mapping với idempotency. Cần hợp đồng server, khóa idempotency hoặc đối soát và giới hạn retry theo operation. Một lỗi mạng không có response sau POST có thể mang **kết quả chưa xác định**.

### 17.6. Thay RestClient trực tiếp bằng interface nhưng mất pool

**Nguyên nhân:** tạo client mới với request factory mặc định khác ở proxy configuration. Giữ hoặc cấu hình lại transport một cách tường minh; đo leased/available/pending connection và latency p95/p99. HTTP Interface không tự tăng hiệu năng.

### 17.7. Mất Authorization khi chuyển sang @RequestHeader

**Nguyên nhân:** code cũ có interceptor gắn token theo principal; code mới quên truyền token hoặc đặt default token của một user lên client dùng chung. Tái sử dụng policy auth đúng scope và test cross-tenant/cross-origin.

### 17.8. PATCH chạy trên máy phát triển nhưng lỗi môi trường khác

**Nguyên nhân:** request factory/transport khác nhau, proxy không cho phép PATCH hoặc gateway định tuyến sai. Annotation biểu diễn phương thức, không bảo đảm mọi hop hỗ trợ. Test từ môi trường có network path tương đương production.

## 18. Bài tập thiết kế: chuyển API kho sang HTTP Interface

### Đề bài

Hệ thống `InventorySync` gọi:

- `GET /v1/items/{sku}?warehouse=HCM` trả `200 JSON` hoặc `404 Problem Details`.
- `POST /v1/reservations` nhận JSON, có `Idempotency-Key`, trả `201 Created` hoặc `202 Accepted`.
- `PUT /v1/items/{sku}` yêu cầu `If-Match`, có thể trả `412 Precondition Failed`.
- `DELETE /v1/reservations/{id}` có thể trả `204 No Content`.

Mạng production yêu cầu outbound HTTP proxy và mTLS, giới hạn 60 connections, có trường hợp gateway trả `503` và socket reset sau POST.

**Yêu cầu thực hành:**

1. Khai báo một interface có `@HttpExchange`, `@GetExchange`, `@PostExchange`, `@PutExchange`, `@DeleteExchange` và các annotation argument phù hợp.
2. Chọn loại trả về nào cần `ResponseEntity<T>`, loại nào có thể trả DTO trực tiếp. Giải thích vì sao POST 201/202 không nên trả chỉ một DTO.
3. Tạo proxy RestClientAdapter đồng bộ. Chỉ ra nơi cấu hình proxy, TLS/mTLS, timeout và pool.
4. Viết hợp đồng domain phân loại 404, 412, 429, 503 và timeout không có response.
5. Đề xuất 8–10 HTTP contract tests, trong đó có query encoding, 204 rỗng, 202 Accepted, 412 và reset sau POST.

### Hướng giải

Khai báo gợi ý:

```java
@HttpExchange(url = "/v1", accept = "application/json")
interface InventoryHttpApi {

    @GetExchange("/items/{sku}")
    ResponseEntity<ItemDto> getItem(
            @PathVariable("sku") String sku,
            @RequestParam("warehouse") String warehouse);

    @PostExchange(
            url = "/reservations",
            contentType = "application/json")
    ResponseEntity<ReservationDto> reserve(
            @RequestBody ReserveRequest input,
            @RequestHeader("Idempotency-Key") String key);

    @PutExchange(
            url = "/items/{sku}",
            contentType = "application/json")
    ResponseEntity<ItemDto> replaceItem(
            @PathVariable("sku") String sku,
            @RequestBody ItemDto item,
            @RequestHeader("If-Match") String etag);

    @DeleteExchange("/reservations/{id}")
    ResponseEntity<Void> cancel(
            @PathVariable("id") String reservationId);
}
```

Các kiểu `ItemDto`, `ReservationDto` và `ReserveRequest` là DTO phải định nghĩa theo contract thật. `RestClientAdapter` chỉ cần biết HTTP client đã được cấu hình; proxy/mTLS/pool đặt ở **request factory/connector** và các bean cấu hình, không nhét thông số mạng vào annotation từng endpoint.

Khi `reserve(...)` bị reset sau khi server đã nhận body, **không xác định được đơn giữ kho đã tạo hay chưa**. Hãy giữ nguyên idempotency key để đối soát hoặc retry theo hợp đồng server; không tự tạo khóa mới mỗi attempt.

## 19. Checklist trước khi đưa HTTP Interface vào production

- [ ] Xác minh Spring Framework/Boot, JDK, BOM và phiên bản `HttpServiceProxyFactory`, adapter tương thích.
- [ ] Dùng `@HttpExchange` cho URL/Accept chung, annotation method để thể hiện HTTP method/path rõ ràng.
- [ ] Dùng đúng `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody`, `@RequestPart` theo contract.
- [ ] Test raw URI, path slash, Unicode, dấu `+`, `&`, query lặp và tránh double encoding.
- [ ] Phân biệt GET safe, PUT/DELETE idempotent về intended effect, PATCH/POST có rủi ro side effect.
- [ ] Không mặc định mọi POST có `Idempotency-Key` sẽ an toàn khi server không hỗ trợ.
- [ ] Return type giữ status/headers khi cần `Location`, `ETag`, `Retry-After` hoặc phân biệt 201/202/204.
- [ ] Có policy mapping HTTP 4xx/5xx/Problem Details/vendor errors sang domain errors.
- [ ] Phân biệt HTTP status lỗi với transport errors không có response và outcome unknown sau POST.
- [ ] Dùng `RestClientAdapter` cho call đồng bộ; `WebClientAdapter` cho return types reactive và subscription-aware.
- [ ] Với `Mono`/`Flux`, biết mỗi subscription/retry có thể tạo request mới; không subscribe hai lần vào side-effecting POST.
- [ ] Không gọi `block()` trên Reactor event-loop hoặc trả publisher rồi subscribe thêm không kiểm soát.
- [ ] Cấu hình base URL, TLS/mTLS, proxy, connection pooling, timeout và deadline ở đúng client/transport.
- [ ] Gắn bearer token theo security principal/request; không dùng default token chung cho đa tenant.
- [ ] Không forward credential qua redirect sang host ngoài allowlist; kiểm soát SSRF và dynamic URI.
- [ ] Không log Authorization, Cookie, refresh token, PII hoặc response error body không kiểm soát.
- [ ] Không tạo proxy/client/pool mới cho mỗi HTTP request; xác định lifecycle và đóng resource khi shutdown.
- [ ] Có contract tests trên wire cho GET/POST/PUT/PATCH/DELETE, 204, 202, errors, redirect và lỗi mạng.
- [ ] Theo dõi latency p95/p99, status/error rate, pool pending/leased, retries, trace/correlation ID và kết quả nghiệp vụ.
- [ ] Interface không thay thế OpenAPI/schema validation, auth policy, resilience hay quy trình nâng version upstream.

**Kết luận:** Spring HTTP Interface cho phép mô tả **“gọi endpoint nào, bằng phương thức HTTP nào, với path/query/header/body gì, và muốn nhận kiểu kết quả nào”** qua `@HttpExchange` cùng các annotation theo method. `HttpServiceProxyFactory` biến hợp đồng đó thành Java proxy, còn `RestClient` hoặc `WebClient` mới thực hiện HTTP exchange qua transport thực. Độ tin cậy không đến từ việc bớt viết fluent code; nó đến từ việc **kiểm chứng hợp đồng trên wire, chọn kiểu trả về đúng, cấu hình auth/timeout/pool an toàn, xử lý lỗi và giới hạn retry/idempotency** trên mọi tình huống mạng.
