# Ánh xạ path, query, header, cookie và request body

Một HTTP client Java cần gọi `GET /v1/orders/42?include=items&include=payment`, mang `Authorization` và một cookie phiên của đối tác. Khi tạo đơn mới, client lại gửi `POST /v1/orders` với JSON body và `Idempotency-Key`. Trong Spring, ta có thể mô tả những yêu cầu đó bằng **HTTP Interface**: khai báo các phương thức Java có annotation, sau đó để framework tạo đối tượng proxy thực hiện HTTP qua `RestClient` hoặc `WebClient`.

Nhưng khai báo ngắn **không đảm bảo request đúng**. Chọn sai annotation có thể biến query thành body, mất giá trị query lặp, gửi token sai origin hoặc tạo POST không kiểm soát được việc gửi lại. Chủ đề của bài là **ánh xạ chính xác từng thành phần request vào interface Java**, rồi kiểm chứng request thật thay vì chỉ nhìn chữ ký phương thức.

Bài thuộc chương **HTTP Interface** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Kiến thức này phục vụ việc thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, phương thức và phản hồi, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Ví dụ dùng Java 17, Spring Framework 6.1+ và các adapter `RestClient`/`WebClient`. **Khả năng hỗ trợ từng annotation, kiểu tham số và factory method cần được đối chiếu với phiên bản Spring trong dự án**.

## 1. HTTP Interface là hợp đồng client dạng khai báo

Thay vì viết trực tiếp:

```java
OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "42")
    .header("X-Request-Id", requestId)
    .retrieve()
    .body(OrderDto.class);
```

ta có thể khai báo:

```java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;

@HttpExchange(url = "/v1/orders")
public interface OrderHttpApi {

    @GetExchange("/{id}")
    ResponseEntity<OrderDto> getOrder(
        @PathVariable("id") String id,
        @RequestHeader("X-Request-Id") String requestId);
}
```

`OrderDto` là DTO do ứng dụng định nghĩa. Khi gọi `api.getOrder("42", "trace-123")`, HTTP service proxy ánh xạ tham số vào một GET request. Việc tạo proxy, chọn transport, TLS và timeout diễn ra **bên ngoài interface**.

Điểm cần phân biệt:

| Thành phần | Vai trò |
| --- | --- |
| `@HttpExchange` | Cấu hình chung cho interface hoặc method: URL tương đối, HTTP method, media type nếu có |
| `@GetExchange` / `@PostExchange` / `@PutExchange` / `@PatchExchange` / `@DeleteExchange` | Khai báo HTTP method cho từng thao tác |
| `@PathVariable` | Thay biến trong path template |
| `@RequestParam` | Truyền request parameters, thường là query parameters; cách biểu diễn có thể phụ thuộc method/media type |
| `@RequestHeader` | Truyền HTTP request headers |
| `@CookieValue` | Truyền giá trị cookie của request khi phiên bản/framework adapter hỗ trợ |
| `@RequestBody` | Truyền một request body, thường là DTO/JSON hoặc publisher phù hợp adapter |
| `@RequestPart` | Truyền từng phần của multipart request |
| `HttpServiceProxyFactory` | Sinh proxy Java của interface dựa trên adapter HTTP cụ thể |

**HTTP Interface là phía client**, không phải một controller nhận request trên server. `@GetExchange` trong bài này không tạo endpoint công khai; nó mô tả request **được client gửi ra**. Các annotation `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@CookieValue` và `@RequestBody` dùng các kiểu trong `org.springframework.web.bind.annotation`, nhưng được xử lý theo ngữ cảnh client.

```mermaid
flowchart TD
    I["Gọi OrderHttpApi.getOrder(...)"] --> P["HTTP service proxy"]
    P --> R["Tạo request values từ annotations"]
    R --> U["URI: path + query"]
    R --> H["Headers + cookies"]
    R --> B["Request body / multipart"]
    U --> A["RestClientAdapter hoặc WebClientAdapter"]
    H --> A
    B --> A
    A --> N["HTTP transport + TLS + timeout"]
    N --> S["API đối tác"]
    S --> N
    N --> X["Response / exception cho caller"]
```

## 2. Một ví dụ đầy đủ ánh xạ năm loại dữ liệu

Giả sử hợp đồng đối tác:

- `GET /v1/orders/{orderId}` hỗ trợ query `expand` và yêu cầu `X-Request-Id`; một route đặc biệt có thể dùng cookie phiên.
- `GET /v1/orders` hỗ trợ bộ lọc `status`.
- `POST /v1/orders` nhận JSON với idempotency key và trả `201 Created` cùng thông tin đơn.
- `PUT /v1/orders/{orderId}` thay biểu diễn, có thể dùng `If-Match`.

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.annotation.PutExchange;

@HttpExchange(
    url = "/v1/orders",
    accept = MediaType.APPLICATION_JSON_VALUE)
public interface PartnerOrderApi {

    @GetExchange("/{orderId}")
    ResponseEntity<OrderDto> getOrder(
        @PathVariable("orderId") String orderId,
        @RequestParam(name = "expand", required = false) String expand,
        @RequestHeader("X-Request-Id") String requestId);

    @GetExchange("/{orderId}/session-view")
    OrderDto getWithSession(
        @PathVariable("orderId") String orderId,
        @CookieValue("partner_session") String sessionValue);

    @GetExchange
    OrderDto[] findByStatus(
        @RequestParam("status") String status);

    @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> create(
        @RequestHeader("Idempotency-Key") String businessKey,
        @RequestBody CreateOrderRequest request);

    @PutExchange(
        url = "/{orderId}",
        contentType = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<Void> replace(
        @PathVariable("orderId") String orderId,
        @RequestHeader("If-Match") String etag,
        @RequestBody UpdateOrderRequest request);
}
```

`OrderDto`, `CreateOrderRequest` và `UpdateOrderRequest` là các kiểu dữ liệu của ứng dụng. Các kiểu trả về thể hiện **khả năng đọc dữ liệu**, không bảo đảm đối tác thực tế luôn trả body. Cần kiểm tra status và nội dung theo contract sau khi proxy trả về.

### Cách đọc lời gọi sang HTTP

```java
ResponseEntity<OrderDto> response = api.getOrder(
    "order-42", "items", "trace-123");
```

Về mặt hợp đồng, request tương đương:

```http
GET /v1/orders/order-42?expand=items HTTP/1.1
Host: api.partner.example
Accept: application/json
X-Request-Id: trace-123
```

Lời gọi:

```java
ResponseEntity<OrderDto> created = api.create(
    "intent-order-42", new CreateOrderRequest("c-7", 2));
```

tương đương một POST có `Content-Type: application/json`, header `Idempotency-Key` và body được serializer tạo ra. **Header Idempotency-Key không mặc nhiên làm POST idempotent**; đối tác phải hỗ trợ cơ chế đó.

## 3. Tạo proxy từ RestClient hoặc WebClient

Interface là hợp đồng, **chưa phải HTTP client có thể gọi mạng**. Cần tạo proxy bằng `HttpServiceProxyFactory` và adapter.

### 3.1. Proxy đồng bộ với RestClient

```java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

HttpServiceProxyFactory proxyFactory =
    HttpServiceProxyFactory.builderFor(
        RestClientAdapter.create(restClient))
        .build();

PartnerOrderApi api =
    proxyFactory.createClient(PartnerOrderApi.class);
```

Đây là ví dụ Spring Framework 6.1+. Với Spring Boot, nên nhận `RestClient.Builder` được Boot quản lý qua dependency injection để kế thừa cấu hình phù hợp (converter, observation/customizer khi được bật), sau đó thêm base URL, transport và cấu hình đối tác:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

@Configuration(proxyBeanMethods = false)
public class PartnerClientConfiguration {
    @Bean
    PartnerOrderApi partnerOrderApi(RestClient.Builder builder) {
        RestClient rest = builder
            .baseUrl("https://api.partner.example")
            .build();

        HttpServiceProxyFactory factory =
            HttpServiceProxyFactory.builderFor(
                RestClientAdapter.create(rest))
                .build();
        return factory.createClient(PartnerOrderApi.class);
    }
}
```

Trong production, base URL phải đến từ cấu hình có kiểm tra và không chứa thông tin xác thực trong URL. `RestClient` là **blocking**: khi gọi `api.getOrder(...)` trên proxy đồng bộ, luồng caller đợi kết quả theo cơ chế của transport.

### 3.2. Proxy reactive với WebClient

```java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.support.WebClientAdapter;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

HttpServiceProxyFactory factory =
    HttpServiceProxyFactory.builderFor(
        WebClientAdapter.create(webClient))
        .build();

ReactiveOrderApi reactiveApi =
    factory.createClient(ReactiveOrderApi.class);
```

Interface phản ánh ngữ nghĩa reactive:

```java
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import reactor.core.publisher.Mono;

@HttpExchange("/v1/orders")
public interface ReactiveOrderApi {
    @GetExchange("/{id}")
    Mono<OrderDto> getOrder(@PathVariable("id") String id);
}
```

`Mono<OrderDto>` là publisher: quá trình I/O thường bắt đầu khi có subscription. Không gọi `block()` trên event-loop thread. **Đừng đem nguyên một interface trả `Mono` đi dùng với adapter đồng bộ mà không xác nhận hỗ trợ kiểu trả về**; hợp đồng chữ ký và adapter phải khớp nhau.

### 3.3. Phân biệt điều do annotation quyết định và điều do client quyết định

| Cấu hình | Nơi đặt |
| --- | --- |
| HTTP method, path, tên query/header/body | Interface và annotation |
| Base URL, proxy, TLS/mTLS, truststore | RestClient/WebClient và transport |
| Connection pool, connect/read timeout | Request factory hoặc HTTP connector |
| JSON codec, serializer, observability | Client/Boot configuration |
| Retry, idempotency, deadline nghiệp vụ | Adapter/tầng nghiệp vụ có đủ ngữ cảnh |
| Cách map `404`, `409`, `412`, body không hợp lệ | Client/status handler hoặc lớp chuyển đổi kết quả |

Đừng kỳ vọng thêm `@GetExchange` sẽ tự tạo timeout hay cơ chế retry. Hai cấu hình đó không thuộc ý nghĩa của annotation.

## 4. `@PathVariable`: dữ liệu nằm trong URI path

Path variable thay thế một placeholder, ví dụ `{orderId}`:

```java
@GetExchange("/{orderId}/items/{itemId}")
ItemDto getItem(
    @PathVariable("orderId") String orderId,
    @PathVariable("itemId") String itemId);
```

Lời gọi `getItem("order-42", "item-7")` tương ứng `/v1/orders/order-42/items/item-7` khi interface có prefix `/v1/orders`.

### 4.1. Tên annotation phải khớp tên placeholder

```java
// Có tên tường minh: dễ kiểm tra hơn.
@GetExchange("/{id}")
OrderDto get(@PathVariable("id") String orderId);
```

Ở đây Java parameter tên `orderId` nhưng placeholder tên `id` vẫn hoạt động vì annotation chỉ rõ tên. Nếu không ghi tên trong annotation, việc suy ra tên tham số từ bytecode/compiler settings có thể gây khác biệt giữa môi trường build. Trong hợp đồng public/SDK, **nên ghi rõ tên**.

### 4.2. Encoding và ID có ký tự đặc biệt

| ID thực | Nguy cơ nếu nối URL thô | Nguyên tắc |
| --- | --- | --- |
| `order 42` | Space không hợp lệ trong URI thô | Dùng template/URI builder và kiểm tra percent-encoding |
| `C++` | Ký tự reserved/plus có thể bị diễn giải sai trong các tầng | Xác nhận bytes trên request thật |
| `a/b` | Slash có thể biến một ID thành hai path segments | Contract phải định nghĩa encoding/đường dẫn cho ID |
| `a?b` | Dấu `?` có thể bắt đầu query | Không nối raw vào path |
| `../admin` | Path normalization có thể thay đổi tuyến | Giới hạn giá trị hợp đồng và chống path traversal |

**Không** tự nối `"/orders/" + userId`, không encode trước rồi lại để Spring encode lần nữa, và không giả định ký tự slash trong một biến sẽ được giữ nguyên ý nghĩa ở mọi proxy/gateway. Với ID cho phép slash, phải xác định quy tắc URI của đối tác và kiểm thử qua transport, gateway thật.

### 4.3. URI tuyệt đối cần kiểm soát origin

Một số HTTP interface cho phép tham số đặc biệt `URI` để chọn URI động, tùy phiên bản adapter:

```java
// Chỉ dùng khi địa chỉ đã được ứng dụng kiểm tra:
@GetExchange
OrderDto fetchAt(java.net.URI approvedUri);
```

Đây là tính năng nâng cao: URI tuyệt đối có thể làm request đi ra ngoài `baseUrl` ban đầu. Không nhận địa chỉ tùy ý từ user/server rồi gửi kèm Authorization hoặc cookie phiên: có nguy cơ **SSRF** và lộ credential. Đặt allowlist scheme/host/port và kiểm soát redirect.

## 5. `@RequestParam`: query, giá trị lặp và giá trị vắng mặt

GET filter là ví dụ quen thuộc:

```java
@GetExchange
OrderDto[] find(
    @RequestParam("status") String status,
    @RequestParam(name = "limit", required = false) Integer limit);
```

Với `find("PAID", 50)`, request dự kiến là:

```http
GET /v1/orders?status=PAID&limit=50 HTTP/1.1
Host: api.partner.example
```

Khi tham số optional là `null`, cần **xác minh** adapter sẽ bỏ tham số hay serialize khác theo phiên bản và cách khai báo. Một số API phân biệt `?status`, `?status=` và không có `status`; không được tự áp dụng một quy tắc “giống nhau” cho cả ba.

### 5.1. Dữ liệu lặp không đồng nghĩa CSV

Hai request này có thể được API hiểu khác nhau:

```text
/v1/orders?status=PAID&status=SHIPPED
/v1/orders?status=PAID,SHIPPED
```

Một số phương thức HTTP interface có thể nhận `List<String>`, array hoặc `MultiValueMap` làm tham số:

```java
@GetExchange
OrderDto[] findMany(
    @RequestParam("status") java.util.List<String> statuses);
```

**Chưa đủ để khẳng định wire format.** Hãy kiểm tra phiên bản `RequestParamArgumentResolver`, conversion service và HTTP adapter: kiểu collection có thể ảnh hưởng cách serialize. Nếu API đòi repeated query params, test trực tiếp URL server nhận để bảo đảm **hai key `status` thực sự xuất hiện** và giữ thứ tự nếu cần.

Với query động phức tạp, có thể sử dụng `MultiValueMap<String,String>` hoặc tạo `URI` đã encode đúng theo hợp đồng, miễn bảo toàn kiểm soát origin và khả năng tương thích của argument resolver.

### 5.2. Encoding ký tự đặc biệt

Giá trị tìm kiếm `C++ & Java` không được truyền bằng nối chuỗi:

```text
SAI: ?q=C++ & Java
ĐÚNG về ý nghĩa: query q có giá trị chính xác "C++ & Java"
```

Tùy URI builder và encoding mode, bytes trên dây thường cần dùng percent-encoding phù hợp như `C%2B%2B%20%26%20Java`. Nếu gửi dấu `+` thô, một form-style query parser có thể hiểu là khoảng trắng. Không gọi `URLEncoder` bừa bãi rồi truyền tiếp vào cơ chế template vốn sẽ encode lại, vì dễ tạo `%252B` thay vì `%2B`.

### 5.3. `@RequestParam` và form body không phải lúc nào cũng giống nhau

`@RequestParam` biểu diễn “request parameters”. Trong nhiều trường hợp GET, chúng là **query parameters**. Với các phương thức và media type nhất định, framework/adapter có thể áp dụng quy tắc tạo **form URL-encoded body**. Vì thế:

- Nếu contract yêu cầu `POST /search?sort=desc` đồng thời có JSON body, **kiểm thử** để biết tham số được đặt vào query đúng chỗ.
- Nếu contract yêu cầu `application/x-www-form-urlencoded`, chọn một mô hình form được HTTP adapter hỗ trợ, thay vì giả định cứ `@RequestBody Map` là form.
- Nếu không rõ quy tắc của phiên bản/adapter, dùng API `RestClient`/`WebClient` trực tiếp hoặc cấu hình riêng để kiểm soát request chính xác.

Trong cùng một hợp đồng, phải phân biệt **query** với **JSON body** và **form body**, dù cả ba có thể chứa các cặp tên/giá trị.

## 6. `@RequestHeader`: header tường minh, header động và bảo mật

`@RequestHeader` đưa tham số method vào HTTP header:

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> load(
    @PathVariable("id") String id,
    @RequestHeader("X-Request-Id") String requestId,
    @RequestHeader("Authorization") String authorization);
```

Ví dụ:

```java
api.load("order-42", "trace-123", "Bearer " + accessToken);
```

gửi các header tương ứng. `accessToken` đến từ bộ phận quản lý xác thực của ứng dụng; **không** được hardcode vào tài liệu cấu hình nguồn, metrics hoặc log.

### 6.1. Header cần thiết cho từng request

| Header | Công dụng | Lưu ý |
| --- | --- | --- |
| `Accept` | Định dạng response mong muốn | Có thể đặt trên `@HttpExchange(accept=...)`; không bảo đảm server luôn trả đúng |
| `Content-Type` | Định dạng **request body** | Có thể đặt trên `@PostExchange(contentType=...)`; không thay thế serializer |
| `Authorization` | Token/credential cấp ứng dụng | Dữ liệu nhạy cảm, chỉ gửi tới đúng origin |
| `X-Request-Id` hoặc `traceparent` | Correlation/tracing | Giá trị phải an toàn, không chứa thông tin khách hàng |
| `Idempotency-Key` | Nhận diện một ý định thao tác khi server hỗ trợ | Giữ nguyên qua retry cùng ý định, khác giữa các ý định |
| `If-Match` | Điều kiện cập nhật theo ETag | ETag có dấu nháy/strong-vs-weak theo hợp đồng |
| `If-None-Match` | Đọc có điều kiện hoặc quy tắc tạo có điều kiện | `304` hoặc `412` có ý nghĩa riêng |

Với một API cần nhiều header hoặc header động, có thể truyền `HttpHeaders`/map theo những signature được HTTP interface argument resolver hỗ trợ. Tránh tạo một `Map` chung rồi cho người dùng sửa trực tiếp `Host`, `Content-Length` hoặc `Authorization`.

### 6.2. Header mặc định, interceptor và annotation khác nhau

| Nguồn header | Phạm vi |
| --- | --- |
| `@RequestHeader` trên method | Giá trị của **lần gọi** hiện tại |
| `@HttpExchange(accept=..., contentType=...)` | Mặc định biểu diễn theo hợp đồng interface/method |
| `RestClient.Builder.defaultHeader(...)` hoặc `WebClient.Builder.defaultHeader(...)` | Mặc định của **một client** |
| Request interceptor/filter | Giá trị được gắn động hoặc xử lý tập trung |

Đừng gắn header `Authorization` của đối tác A vào builder dùng chung cho A và B. Cũng không dùng một `Idempotency-Key` mặc định cho mọi POST. Nếu dùng interceptor lấy token đang còn hạn, phải tránh làm mới token vô hạn khi nhận `401` và không gửi token sang host khác sau redirect không được phép.

### 6.3. ETag phải giữ nguyên cú pháp trên dây

```java
@PutExchange(
    url = "/{id}",
    contentType = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<Void> replace(
    @PathVariable("id") String id,
    @RequestHeader("If-Match") String etag,
    @RequestBody UpdateOrderRequest replacement);
```

Gọi với `etag = "\"order-v3\""` nếu server trả ETag có dấu nháy tương ứng. Nếu lần đầu PUT đã thành công nhưng response mất, lần retry với `If-Match` cũ có thể nhận `412 Precondition Failed`; không suy ra lần đầu thất bại và không tự loại bỏ điều kiện để ghi đè.

## 7. `@CookieValue`: cookie request khác header Set-Cookie

Một số API dùng cookie phiên để đọc tài nguyên hoặc nối một phiên giao tiếp:

```java
@GetExchange("/{id}/session-view")
OrderDto getWithSession(
    @PathVariable("id") String id,
    @CookieValue("partner_session") String sessionValue);
```

Lời gọi:

```java
OrderDto result = api.getWithSession(
    "order-42", sessionFromApprovedStore);
```

có ý nghĩa như request mang:

```http
GET /v1/orders/order-42/session-view HTTP/1.1
Host: api.partner.example
Cookie: partner_session=opaque-session-value
```

`sessionFromApprovedStore` là giá trị phiên **do ứng dụng lấy từ nguồn được bảo vệ**, không phải một mã cố định. Cần xác minh phiên bản Spring HTTP Interface đang dùng hỗ trợ `@CookieValue` và cách adapter serialize các ký tự đặc biệt; nếu không, cấu hình header `Cookie` tại client/adapter tương ứng và **kiểm thử wire request**. Không tự nối chuỗi cookie tùy ý khi giá trị có ký tự đặc biệt.

### 7.1. `Cookie` và `Set-Cookie` là hai chiều khác nhau

| Header | Ai gửi | Ý nghĩa |
| --- | --- | --- |
| `Cookie: partner_session=...` | Client → server | Client gửi cookie đã có trong phiên |
| `Set-Cookie: partner_session=...; Secure; HttpOnly` | Server → client | Server đề xuất đặt/cập nhật cookie cùng thuộc tính |

`Set-Cookie` **không** được gửi như một request header thay cho `Cookie`. `Secure` và `HttpOnly` là thuộc tính thường gắn với cookie do server phát, không phải cách client “bật mã hóa” bằng cách thêm vào request `Cookie`.

Không giả định mọi `RestClient`/`WebClient` tự lưu `Set-Cookie` và gửi lại ở lần gọi sau. Nếu workflow cần cookie jar/session management, phải cấu hình cơ chế quản lý cookie rõ ràng cho HTTP transport và kiểm tra chính sách domain, path, expiry, SameSite, Secure cũng như cách làm mới phiên.

### 7.2. Nguyên tắc bảo mật cookie trong adapter

- Chỉ gửi cookie phiên cho **đúng host/origin** mà hợp đồng cho phép; kiểm soát URI động và redirect.
- Không log hoặc đưa raw cookie vào trace/span attributes; dùng correlation ID không chứa secret.
- Không giữ cookie chung cho nhiều người dùng/tenant trong một singleton client khi dữ liệu phiên khác nhau.
- Không dùng input người dùng làm raw `Cookie` header nếu chưa kiểm tra/encode.
- Không nhầm authentication cookie với `Authorization: Bearer ...`: server có thể yêu cầu một hoặc cả hai cơ chế theo hợp đồng.
- Khi API dùng CSRF protection, cookie có thể phải phối hợp với CSRF token/header theo thiết kế server; chỉ gửi cookie không đủ chứng minh yêu cầu hợp lệ.

## 8. `@RequestBody`: JSON, text, binary và tính có thể gửi lại

`@RequestBody` nói với proxy rằng một argument là **payload của HTTP request**. Ví dụ tạo đơn:

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange(
    url = "/v1/orders",
    contentType = MediaType.APPLICATION_JSON_VALUE,
    accept = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderDto> createOrder(
    @RequestHeader("Idempotency-Key") String key,
    @RequestBody CreateOrderRequest body);
```

Giả sử:

```java
public record CreateOrderRequest(String customerId, int quantity) {}
public record OrderDto(String id, String status) {}
```

và gọi:

```java
ResponseEntity<OrderDto> result = api.createOrder(
    "order-create-intent-42",
    new CreateOrderRequest("c-7", 2));
```

thì request dự kiến mang:

```http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-create-intent-42

{"customerId":"c-7","quantity":2}
```

Thứ tự các field JSON có thể khác theo serializer; điều cần kiểm tra là **giá trị và schema**. `@RequestBody` không tự kiểm tra DTO đầu vào hoặc bảo đảm Jackson đang được cấu hình. Nếu không có converter phù hợp, gửi request có thể lỗi trước khi nhận được HTTP response.

### 8.1. Body cần đi cùng method và media type đúng

| Method | Body thường gặp | Điều phải cẩn thận |
| --- | --- | --- |
| GET/HEAD | Thường không có request body | Tránh body vì nhiều server/proxy không định nghĩa xử lý nhất quán |
| POST | JSON, form, multipart hoặc binary theo hợp đồng | Không mặc định idempotent; cần chống tạo trùng |
| PUT | Biểu diễn thay thế đầy đủ tài nguyên | Idempotent theo HTTP về tác dụng dự kiến, nhưng cần precondition để tránh lost update |
| PATCH | JSON Patch/Merge Patch hoặc định dạng khác | Không mặc định idempotent; đúng `Content-Type` đặc thù |
| DELETE | Thường không có body | Nếu API yêu cầu body, phải có hợp đồng rõ và test khả năng transport hỗ trợ |

Không dùng `@RequestParam` để thay JSON body chỉ vì cả hai cùng có các field `customerId` và `quantity`. Query, form và JSON là các loại biểu diễn khác nhau.

### 8.2. Body rỗng không đồng nghĩa JSON null

Response `204` không content sau PUT/PATCH là hợp lệ nếu contract quy định; khi đó interface có thể trả `ResponseEntity<Void>`. Ngược lại, `GET 200` yêu cầu `OrderDto` nhưng trả body rỗng là **invalid remote response**, không tự trả một `new OrderDto()` mặc định.

Với request body cũng vậy:

- Không gửi body (0 bytes) khác với body chứa JSON literal `null`.
- JSON `{}` khác với một object có đủ field nhưng giá trị rỗng.
- Gửi body với `Content-Type: application/json` không chứng minh bytes đã là JSON hợp lệ.

### 8.3. Publisher và streaming thuộc adapter reactive

Với `WebClientAdapter` và interface trả `Mono`, có thể khai báo body là `Mono<CreateOrderRequest>` trong các trường hợp phiên bản hỗ trợ:

```java
@PostExchange(
    url = "/v1/orders",
    contentType = MediaType.APPLICATION_JSON_VALUE)
Mono<OrderDto> createReactive(
    @RequestHeader("Idempotency-Key") String key,
    @RequestBody Mono<CreateOrderRequest> body);
```

`Mono`/`Flux` chỉ có ý nghĩa đúng khi adapter và codec xử lý reactive publisher. **Không** suy diễn rằng `RestClientAdapter` blocking có thể truyền mọi publisher mà không cần chuyển đổi. Với nguồn streaming một lần (socket/file đang đọc dở), retry có thể thất bại hoặc gửi body khác; cần thiết kế nguồn replayable nếu nghiệp vụ cho phép retry.

### 8.4. Replayable body và idempotency là hai điều khác nhau

Một body JSON ở dạng record có thể được serialize lại, nhưng `POST /payments` vẫn có thể **tạo hai giao dịch** khi response lần đầu bị mất. Nếu API hỗ trợ `Idempotency-Key`:

1. Dùng **cùng key** cho các lần thử của một ý định thanh toán.
2. Giữ payload tương thích với key đó theo điều khoản nhà cung cấp.
3. Không dùng lại key cho một giao dịch mới.
4. Tôn trọng TTL, phạm vi chống trùng, rate limit và cách server trả kết quả lặp lại.
5. Nếu không có bảo đảm, dùng API tra cứu/đối soát trước khi gửi lại.

**Việc proxy tự tạo request mới từ một method call không quyết định thao tác có retry an toàn hay không.**

## 9. `@RequestPart` và multipart khi body có nhiều thành phần

`@RequestBody` biểu diễn **một body**; khi API cần upload file cùng metadata bằng `multipart/form-data`, dùng `@RequestPart` cho từng phần:

```java
import org.springframework.core.io.Resource;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.service.annotation.PostExchange;

@PostExchange(
    url = "/v1/orders/{id}/attachments",
    contentType = MediaType.MULTIPART_FORM_DATA_VALUE)
ResponseEntity<Void> uploadAttachment(
    @PathVariable("id") String id,
    @RequestPart("description") String description,
    @RequestPart("file") Resource file);
```

Phía ứng dụng:

```java
import org.springframework.core.io.FileSystemResource;

ResponseEntity<Void> uploaded = api.uploadAttachment(
    "order-42",
    "Hóa đơn",
    new FileSystemResource("/data/uploads/invoice.pdf"));
```

Thông thường multipart writer tạo boundary và metadata part. **Không tự đặt một boundary cố định** không khớp body thực tế. Cần kiểm tra:

- Tên part đúng với contract (`description`, `file`).
- `filename` và media type của file phù hợp.
- Tệp tồn tại, không bị thay đổi giữa các lần gửi lại, chỉ đọc được từ đường dẫn đã cho phép.
- Kích thước file, timeout, quota và vòng đời stream được kiểm soát.
- Codec/transport thực tế hỗ trợ multipart cho đúng loại `Resource` hoặc publisher.

Với metadata JSON riêng bên trong multipart, có thể dùng các kiểu part mang header `Content-Type: application/json` nếu adapter/version hỗ trợ, hoặc dùng `RestClient`/`WebClient` trực tiếp với `MultipartBodyBuilder` khi cần kiểm soát chi tiết.

Không nhầm multipart với URL-encoded form hay JSON:

| Kiểu body | Content-Type | Cách mô hình hóa |
| --- | --- | --- |
| JSON object | `application/json` | `@RequestBody CreateOrderRequest` |
| JSON Merge Patch | `application/merge-patch+json` | `@RequestBody` với DTO/JSON và media type chính xác |
| URL-encoded form | `application/x-www-form-urlencoded` | Request parameters/form writer theo adapter, kiểm thử wire format |
| Multipart file + metadata | `multipart/form-data` | `@RequestPart` hoặc multipart builder |
| Binary file stream | `application/octet-stream` | Resource/body streaming theo hợp đồng |

## 10. Mapping response không phụ thuộc việc annotation request có đúng

Nếu method:

```java
@GetExchange("/{id}")
OrderDto get(@PathVariable("id") String id);
```

trả `OrderDto`, proxy có thể deserialize response thành object. Nhưng các câu hỏi vận hành vẫn còn:

- GET `200` có body JSON sai schema hoặc rỗng thì xử lý thế nào?
- GET `404` có được map thành not-found hay là lỗi route/authorization?
- GET `503` trả HTML gateway thì có giữ được status không?
- POST `201` cần đọc `Location` hay chỉ body?
- PUT `204` không body có phải thành công không?

Nếu cần status và headers, dùng `ResponseEntity<T>`; nếu dùng `RestClientAdapter`, HTTP status lỗi theo mặc định thường dẫn tới exception. Với `WebClientAdapter` và return type reactive, lỗi có thể được phát bằng reactive error signal. Sự khác biệt **không làm thay đổi ý nghĩa của annotation parameter**.

Ví dụ giữ ETag:

```java
@GetExchange("/{id}")
ResponseEntity<OrderDto> getWithMetadata(
    @PathVariable("id") String id);
```

```java
ResponseEntity<OrderDto> response = api.getWithMetadata("order-42");
String etag = response.getHeaders().getETag();
OrderDto order = response.getBody();
```

Nếu hợp đồng bắt buộc JSON object khi `200`, phải kiểm tra `order != null` và validate DTO. `ResponseEntity` không biến JSON sai thành dữ liệu đúng.

## 11. Xử lý lỗi HTTP và timeout khi dùng HTTP Interface

HTTP Interface giảm mã dựng request, nhưng **không che giấu lỗi**:

| Sự cố | Ngữ nghĩa | Chính sách gợi ý |
| --- | --- | --- |
| HTTP `401`/`403` | Server đã trả status về credential/quyền | Kiểm tra token/quyền, không retry vô hạn |
| HTTP `404` | Endpoint/tài nguyên không tìm thấy theo response | Map not-found chỉ nếu contract nói rõ |
| HTTP `409`/`412` | Xung đột nghiệp vụ hoặc precondition | Đọc lại/giải quyết, không bỏ ETag rồi ghi đè |
| HTTP `429` | Quota/rate limit | Áp dụng `Retry-After`, budget/deadline khi phù hợp |
| HTTP `502`/`503`/`504` | Lỗi gateway/upstream | Giữ status, cân nhắc retry theo method/idempotency |
| DNS/TLS/connect/read timeout | Lỗi I/O, có thể chưa nhận HTTP response | Không tự gán status `500`/`503` |
| JSON lỗi cú pháp hoặc Content-Type sai | Response vi phạm hợp đồng | Báo invalid remote response, không retry vô hạn mặc định |
| POST timeout sau khi gửi body | Không rõ server đã commit hay chưa | Tra cứu kết quả/idempotency trước khi retry |

Một client dùng `RestClient` có thể bắt:

```java
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

try {
    ResponseEntity<OrderDto> order =
        api.getOrder("order-42", "items", "trace-123");
} catch (HttpStatusCodeException ex) {
    int status = ex.getStatusCode().value();
    // Phân loại lỗi HTTP, không log raw error body.
} catch (ResourceAccessException ex) {
    // Lỗi kết nối / TLS / timeout, không tự chế HTTP status.
} catch (RestClientException ex) {
    // Lỗi converter, cấu hình hoặc HTTP client khác.
}
```

Với `WebClient`, trả `Mono<T>` hoặc `Flux<T>`, dùng `onErrorResume`/`onErrorMap` có chọn lọc; không biến mọi lỗi thành `Mono.empty()` vì như vậy sẽ che giấu outage thành “không có dữ liệu”.

**Timeout, pool và TLS không được đặt bằng `@GetExchange` hay `@RequestBody`.** Chúng nằm ở HTTP transport được proxy sử dụng. Mỗi đối tác có thể cần connect/read timeout, tổng deadline và giới hạn concurrency riêng.

## 12. Kiểm thử annotation bằng request thật, không chỉ mock interface

Nếu chỉ Mockito `PartnerOrderApi` để trả `OrderDto` mong muốn, ta **chưa kiểm tra** path variable, encoding, header, cookie hoặc body trên dây. Để phát hiện mapping sai, hãy tạo proxy thật với HTTP test client/stub.

### 12.1. Test với RestClient.Builder và MockRestServiceServer

Ví dụ JUnit 5 + Spring Test. Test dùng một interface tối giản và kiểm chứng GET truyền đúng path, header và query; code sử dụng `HttpServiceProxyFactory` và `RestClientAdapter` thật.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.header;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.method;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.requestTo;
import static org.springframework.test.web.client.response.MockRestResponseCreators.withSuccess;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.annotation.GetExchange;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpInterfaceTest {
    record OrderDto(String id, String status) {}

    @HttpExchange("/v1/orders")
    interface TestApi {
        @GetExchange("/{id}")
        ResponseEntity<OrderDto> get(
            @PathVariable("id") String id,
            @RequestParam("expand") String expand,
            @RequestHeader("X-Request-Id") String requestId);
    }

    @Test
    void mapsPathQueryAndHeader() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();

        RestClient restClient = builder
            .baseUrl("https://api.partner.example")
            .build();
        TestApi api = HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(restClient))
            .build()
            .createClient(TestApi.class);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/order-42?expand=items"))
            .andExpect(method(HttpMethod.GET))
            .andExpect(header("X-Request-Id", "trace-123"))
            .andRespond(withSuccess(
                "{\"id\":\"order-42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON));

        ResponseEntity<OrderDto> result =
            api.get("order-42", "items", "trace-123");

        assertEquals(200, result.getStatusCode().value());
        assertNotNull(result.getBody());
        assertEquals("order-42", result.getBody().id());
        server.verify();
    }
}
```

Ví dụ cần `spring-web`, `spring-test`, JSON converter (thường Jackson) và JUnit 5. `MockRestServiceServer` giúp test annotation và converter **không dùng network thật**; nó không chứng minh cách transport xử lý TLS, proxy, DNS hoặc connection reset.

### 12.2. Test cookie, JSON request body và idempotency header

Test thứ hai bảo đảm **cookie là request header `Cookie`**, không phải `Set-Cookie`; đồng thời JSON body được serialize và idempotency key chỉ áp dụng cho request tạo đơn. Ví dụ sử dụng cùng nhóm dependency với test trước:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.client.match.MockRestRequestMatchers.*;
import static org.springframework.test.web.client.response.MockRestResponseCreators.*;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.test.web.client.MockRestServiceServer;
import org.springframework.web.bind.annotation.CookieValue;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.support.RestClientAdapter;
import org.springframework.web.service.annotation.HttpExchange;
import org.springframework.web.service.annotation.PostExchange;
import org.springframework.web.service.invoker.HttpServiceProxyFactory;

class OrderHttpCookieBodyTest {
    record CreateOrderRequest(String customerId, int quantity) {}
    record OrderDto(String id, String status) {}

    @HttpExchange("/v1/orders")
    interface CreateApi {
        @PostExchange(contentType = MediaType.APPLICATION_JSON_VALUE)
        ResponseEntity<OrderDto> create(
            @CookieValue("partner_session") String session,
            @RequestHeader("Idempotency-Key") String key,
            @RequestBody CreateOrderRequest request);
    }

    @Test
    void sendsCookieHeadersAndJsonBody() {
        RestClient.Builder builder = RestClient.builder();
        MockRestServiceServer server =
            MockRestServiceServer.bindTo(builder).build();
        RestClient client = builder
            .baseUrl("https://api.partner.example")
            .build();

        CreateApi api = HttpServiceProxyFactory
            .builderFor(RestClientAdapter.create(client))
            .build()
            .createClient(CreateApi.class);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders"))
            .andExpect(method(HttpMethod.POST))
            .andExpect(header(HttpHeaders.COOKIE,
                "partner_session=test-session"))
            .andExpect(header("Idempotency-Key", "intent-42"))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.customerId").value("c-7"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andRespond(withStatus(HttpStatus.CREATED)
                .contentType(MediaType.APPLICATION_JSON)
                .header(HttpHeaders.LOCATION, "/v1/orders/order-42")
                .body("{\"id\":\"order-42\",\"status\":\"NEW\"}"));

        ResponseEntity<OrderDto> response = api.create(
            "test-session", "intent-42",
            new CreateOrderRequest("c-7", 2));

        assertEquals(201, response.getStatusCode().value());
        assertNotNull(response.getHeaders().getLocation());
        assertEquals("order-42", response.getBody().id());
        server.verify();
    }
}
```

Giá trị `test-session` chỉ là fixture giả. Nếu phiên bản Spring HTTP Interface của dự án không hỗ trợ `@CookieValue` như trên, phải thay bằng cách tạo `Cookie` request header có kiểm soát (ví dụ `@RequestHeader(HttpHeaders.COOKIE)`) và kiểm tra lại toàn bộ fixture theo phiên bản; không bỏ qua ca kiểm thử cookie.

Với `MockRestServiceServer`, `jsonPath(...)` và `content().contentTypeCompatibleWith(...)` kiểm tra dữ liệu theo wire contract mà không phụ thuộc thứ tự property JSON. Nếu dùng HTTP stub thật như MockWebServer/WireMock, còn có thể xác minh raw bytes, path và response trên transport.

### 12.3. Ma trận kiểm thử bắt buộc

| Input / response | Kết quả cần khẳng định |
| --- | --- |
| Path variable `order-42` | Path chứa đúng `/v1/orders/order-42` |
| Path variable có `?`, khoảng trắng, Unicode | Không biến dữ liệu thành query/path mới |
| Path variable có `/` | Contract và percent-encoding xử lý chính xác |
| Query `status=PAID` | Có đúng một parameter |
| Query `status` lặp hai giá trị | Giữ cả hai giá trị, không tự chuyển thành CSV |
| Query `q=C++ & Java` | Server parse được `C++ & Java`, không double-encode |
| Optional query `null` | Vắng mặt hoặc biểu diễn đúng quy tắc API |
| `@RequestHeader("X-Request-Id")` | Header được gửi đúng mỗi lần gọi |
| Authorization và redirect ngoài origin | Credential không bị gửi sang origin lạ |
| `@CookieValue("partner_session")` | `Cookie` đúng tên/giá trị; không nhầm `Set-Cookie` |
| Cookie chứa ký tự đặc biệt | Giá trị được xử lý theo quy tắc cookie được hỗ trợ, không header injection |
| POST `@RequestBody` JSON | Body field/schema và Content-Type chính xác |
| POST body thiếu/JSON null | Mapping thể hiện đúng hợp đồng |
| POST có Idempotency-Key | Key giữ nguyên qua retry cùng ý định, server chống trùng |
| PATCH JSON Merge Patch + If-Match | Media type và header đúng, `412` được phân loại |
| Multipart `@RequestPart` | Đúng part name, filename, content type và bytes |
| `GET 200` body rỗng | Adapter báo lỗi contract nếu phải có DTO |
| `PUT 204` không body | Được coi là thành công nếu hợp đồng cho phép |
| HTTP `404`/`409`/`429`/`503` | Giữ status, không parse lỗi như DTO thành công |
| TLS, timeout, reset giữa response body | Lỗi transport tách biệt với HTTP status |
| Load đồng thời, body streaming | Timeout/pool/buffer/cleanup ổn định |

**Đừng tự tin vào wire format chỉ vì annotation trông đúng.** Việc có proxy factory không đảm bảo cách encode query, cookie hoặc multipart của mọi Spring version và transport giống nhau. Test phải assert request mà HTTP endpoint thật nhận được.

## 13. Các lỗi thiết kế dễ gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `@PathVariable` nhưng placeholder khác tên | URI không mở rộng như mong đợi | Ghi rõ `@PathVariable("id")` |
| Nối raw ID/query vào URL template | Query injection, path sai hoặc double-encoding | Dùng variable và test raw URI |
| Tự coi `List<String>` luôn thành repeated query | API nhận CSV hoặc thiếu một giá trị | Test wire serialization/adapter |
| Nhầm `@RequestParam` với JSON body | Đặt field sai vị trí | Dùng `@RequestBody` và Content-Type đúng |
| Dùng `@RequestHeader` với token từ input chưa kiểm tra | Lộ secret/header injection | Nguồn token được bảo vệ, kiểm tra origin |
| Gửi `Set-Cookie` làm request header | Server không nhận cookie phiên | Dùng `Cookie`/`@CookieValue` đúng |
| Dùng singleton cookie chung cho nhiều user | Rò dữ liệu phiên giữa người dùng | Cookie per-user/per-call, không global |
| Gửi multipart bằng `@RequestBody` JSON | Server thiếu file part | `@RequestPart` hoặc multipart writer |
| Dùng cùng idempotency key cho mọi POST | Server từ chối hoặc gộp nhầm thao tác | Key riêng cho từng ý định |
| Retry sau timeout POST chỉ vì body có thể phát lại | Đơn hàng/thanh toán tạo trùng | Chống trùng và đối soát |
| Tạo interface proxy nhưng không cấu hình timeout | Caller có thể bị chặn lâu | Cấu hình request factory/connector |
| Dùng return `OrderDto` nhưng cần ETag | Mất status/metadata | `ResponseEntity<OrderDto>` |
| Thay toàn bộ lỗi bằng `null`/`Mono.empty()` | Che giấu outage và sai hợp đồng | Phân loại HTTP, transport, decode, nghiệp vụ |
| Chỉ mock interface trong test | Không phát hiện sai annotation hoặc encoding | MockRestServiceServer/HTTP stub với proxy thật |

## 14. Bài tập tự kiểm tra

**Câu 1.** URI hợp đồng là `GET /v1/accounts/a-7/orders/order-42?expand=items`. Annotation nào biểu diễn path và query?

**Gợi ý:** Dùng `@GetExchange("/{accountId}/orders/{orderId}")` trên interface có prefix `/v1/accounts`; `@PathVariable("accountId")`, `@PathVariable("orderId")` và `@RequestParam("expand")`.

**Câu 2.** Với `?status=READY&status=SHIPPED`, có thể truyền `"READY,SHIPPED"` vào một `@RequestParam("status") String` và cho rằng tương đương không?

**Đáp án:** Không. Hai dạng query có thể mang ý nghĩa khác nhau. Phải chọn kiểu serializer mà hợp đồng yêu cầu và kiểm thử số lần xuất hiện của key.

**Câu 3.** Một API tạo hóa đơn yêu cầu JSON body và `Idempotency-Key`. Đặt chúng vào đâu?

**Đáp án:** `@RequestBody InvoiceRequest` cho JSON; `@RequestHeader("Idempotency-Key") String key` cho key, và `@PostExchange(contentType="application/json")`. Cần server hỗ trợ chống trùng trước khi retry.

**Câu 4.** Cookie phiên lấy từ response là `Set-Cookie: session=abc; Secure; HttpOnly`. Request kế tiếp có cần gửi nguyên dòng `Set-Cookie` không?

**Đáp án:** Không. Client gửi `Cookie: session=abc` theo quy tắc phạm vi cookie. `Secure`, `HttpOnly` là thuộc tính do server đặt và cơ chế cookie store quản lý.

**Câu 5.** Vì sao không dùng `@RequestBody byte[]` chứa toàn bộ tệp 4 GB trong ứng dụng nhiều request đồng thời?

**Đáp án:** Có nguy cơ sử dụng heap quá lớn. Nên cân nhắc nguồn stream/resource, transport và bộ đệm phù hợp, với timeout/concurrency limit và kiểm thử hủy/đóng tài nguyên.

**Câu 6.** Proxy `RestClient` gọi POST xong nhận timeout. Có thể gọi lại method để thử lần hai ngay không?

**Đáp án:** Không mặc định. Proxy mới có thể gửi lại được JSON, nhưng server có thể đã commit giao dịch. Cần idempotency contract hoặc tra cứu/đối soát.

**Câu 7.** Chỉ mock `PartnerOrderApi` để trả DTO có đủ kiểm chứng annotation mapping không?

**Đáp án:** Không. Mock interface bỏ qua proxy và request serialization. Cần test proxy với Spring test server và, khi cần, test qua transport HTTP thật.

## 15. Checklist cho HTTP Interface production

- [ ] Mỗi method khai báo HTTP method và path đúng API contract; `@HttpExchange` giữ prefix rõ ràng.
- [ ] `@PathVariable` có tên tường minh, encode đúng path variable, không nối input thành URL.
- [ ] `@RequestParam` xử lý đúng query lặp, giá trị rỗng/vắng mặt, `+`, `&` và percent-encoding.
- [ ] Phân biệt request query, form body và JSON body; kiểm thử vị trí thực của tham số.
- [ ] `@RequestHeader` chỉ đưa metadata/credential vào đúng request và đúng origin.
- [ ] `@CookieValue`/`Cookie` đúng chiều request, cookie phiên không lẫn giữa user/tenant.
- [ ] `@RequestBody` có `Content-Type` đúng, serializer/DTO validation phù hợp hợp đồng.
- [ ] `@RequestPart` dùng cho multipart; kiểm tra tên, media type, kích thước và nguồn file.
- [ ] Chọn `ResponseEntity<T>` khi cần status/ETag/Location; phân biệt 204 không body và 200 thiếu body.
- [ ] Proxy dùng `RestClientAdapter` hoặc `WebClientAdapter` phù hợp kiểu trả về sync/reactive.
- [ ] Transport có TLS/hostname validation, timeout, pooling, concurrency limit và deadline vận hành.
- [ ] Retry theo idempotency và khả năng replay body; không retry POST có tác dụng phụ chỉ vì gặp timeout.
- [ ] Lỗi HTTP, transport và JSON/schema được phân loại riêng; không bịa HTTP status cho lỗi I/O.
- [ ] Trace/log/metric không chứa token, cookie, raw query nhạy cảm hoặc body giao dịch.
- [ ] Kiểm thử proxy thật: path/query/header/cookie/body, status lỗi, TLS, reset và tình huống tải cao.

**Ghi nhớ:** **`@PathVariable`** đặt dữ liệu vào *URI path*; **`@RequestParam`** biểu diễn *request parameters* (thường là query nhưng phải kiểm tra form/media type); **`@RequestHeader`** và **`@CookieValue`** đặt *metadata và cookie*; **`@RequestBody`** hoặc **`@RequestPart`** cung cấp *payload*. HTTP Interface giúp định nghĩa hợp đồng Java ngắn gọn, nhưng độ tin cậy đến từ cách tạo proxy, kiểm tra wire format, bảo vệ credential, xử lý lỗi/status và quyết định retry đúng ngữ nghĩa nghiệp vụ.
