# Tạo URI, headers, bodyValue và BodyInserter

Giả sử ứng dụng gọi API đối tác để tìm đơn hàng theo nhiều trạng thái, sau đó tạo phiếu giao hàng có JSON metadata và tệp đính kèm. Chỉ một khác biệt nhỏ trong cách dựng request cũng có thể gây lỗi khó nhận biết: dấu `+` trong query bị giải mã thành khoảng trắng, hai giá trị `status` chỉ còn một, `Authorization` bị gửi nhầm sang một origin khác, hoặc `Flux` chứa body được truyền vào `bodyValue(...)` như một object thông thường.

Trong **Spring WebClient**, phần quan trọng không chỉ là gọi `get()` hay `post()` mà là dựng **đúng request theo hợp đồng**: URI đã encode phù hợp, header đúng phạm vi, media type chính xác, và nguồn body tương thích cách WebClient phát dữ liệu. Bài thuộc chương **Spring WebClient** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, phục vụ việc thiết kế HTTP client tin cậy từ URI, headers, phương thức và phản hồi đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử các tình huống mạng bất thường.

Ví dụ sử dụng **Java 17+, Spring Framework 6.x / Spring Boot 3.x, Reactor và WebClient** làm bối cảnh. Những API chính như `WebClient`, `BodyInserters` và `Mono` cũng tồn tại ở các phiên bản Spring tương ứng khác; khi đưa vào dự án, cần đối chiếu phiên bản Spring, Reactor, HTTP connector và các codec đang sử dụng.

## 1. Hiểu đường đi của một WebClient request

`WebClient` thuộc `org.springframework.web.reactive.function.client`, là HTTP client có API reactive. Dựng request và tạo một `Mono`/`Flux` **chưa đồng nghĩa đã gửi request ngay**: thông thường I/O bắt đầu khi có subscription (ví dụ tầng WebFlux subscribe kết quả hoặc chương trình gọi `block()`).

```mermaid
flowchart TD
    A["WebClient đã cấu hình"] --> B["get/post/put/patch/delete"]
    B --> C["uri(...)"]
    C --> D["headers(...), accept(...), contentType(...)"]
    D --> E{"Có request body?"}
    E -->|Không| F["retrieve / exchangeToMono"]
    E -->|Giá trị thông thường| G["bodyValue(value)"]
    E -->|Publisher, form, multipart, resource| H["body(...) / BodyInserter"]
    G --> F
    H --> F
    F --> I["Mono/Flux kết quả"]
    I --> J["Subscribe: encode, network I/O, decode"]
```

| Thành phần | Nhiệm vụ | Câu hỏi phải trả lời |
| --- | --- | --- |
| `WebClient.Builder` | Cấu hình base URL, default headers, filters, codecs, connector, observation | Cấu hình nào dùng chung, cấu hình nào riêng cho đối tác? |
| `uri(...)` | Tạo request URI và mở rộng template | Path/query có được encode đúng và giữ đủ giá trị không? |
| `header(...)` / `headers(...)` | Thiết lập header cho **một request** | Có vô tình thêm header trùng hoặc lộ token không? |
| `accept(...)` | Khai báo media type response mong muốn | API hứa trả JSON, NDJSON hay binary? |
| `contentType(...)` | Khai báo định dạng **request body** | Body là JSON, form URL-encoded, multipart hay binary? |
| `bodyValue(...)` | Chuyển một giá trị thông thường thành request body | Đầu vào có phải DTO/String/`byte[]` thay vì Publisher? |
| `body(...)` / `BodyInserter` | Ghi body từ nguồn reactive hoặc cấu trúc đặc thù | Publisher cold/hot, có thể tái subscribe, bộ nhớ và cleanup ra sao? |
| `retrieve()` / `exchangeToMono(...)` | Lấy response và xử lý status | `4xx`/`5xx`, body rỗng, JSON lỗi cần được phân loại thế nào? |

**Ghi nhớ ngay từ đầu:** `bodyValue` và `BodyInserter` là cách **cung cấp request body**, không phải cách đọc response body. Đọc response dùng `bodyToMono`, `bodyToFlux`, `toEntity` hoặc API tương ứng.

## 2. Khởi tạo WebClient tái sử dụng

Ví dụ đơn giản:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

WebClient client = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

`baseUrl` cung cấp origin và phần path cơ sở cho những lời gọi URI tương đối. `defaultHeader` chỉ áp dụng làm mặc định khi request chưa tự cấu hình header cùng tên. `WebClient` sau khi `build()` được thiết kế để **tái sử dụng**, không cần tạo client mới cho từng GET/POST.

Trong Spring Boot, nên ưu tiên nhận `WebClient.Builder` qua dependency injection để kế thừa các customizer/codec/observability mà Boot đã thiết lập, thay vì tự tạo `WebClient.builder()` ở mọi adapter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration(proxyBeanMethods = false)
public class PartnerWebClientConfiguration {
    @Bean("partnerWebClient")
    WebClient partnerWebClient(WebClient.Builder builder) {
        return builder
            .baseUrl("https://api.partner.example")
            .build();
    }
}
```

Ở production, base URL nên được externalize bằng `@ConfigurationProperties` hoặc cấu hình triển khai, với kiểm tra scheme/host. Builder mutable chỉ nên được cấu hình lúc khởi tạo; nếu dùng chung một builder cho các đối tác, tạo bản sao bằng `clone()` hoặc inject builder riêng để tránh rò base URL và default headers.

Không đặt Bearer token riêng của một đối tác vào một builder/global filter phục vụ **mọi origin**. Nếu API dùng mTLS, proxy hoặc SSL trust riêng, transport/connector tương ứng cũng phải được cấu hình và quản lý ở đúng phạm vi.

## 3. Tạo URI bằng chuỗi template và biến path

Một trong những cách dễ đọc nhất là truyền path template và biến:

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`OrderDto` là lớp/record của ứng dụng phản ánh hợp đồng JSON của đối tác. `id` là dữ liệu để mở rộng biến `{id}`; không nên nối thẳng input người dùng bằng `"/v1/orders/" + id`. Template có thể encode các ký tự phải escape và làm rõ phần nào là đường dẫn cố định, phần nào là dữ liệu.

### 3.1. Dùng Map khi có nhiều biến

```java
import java.util.Map;

Mono<OrderDto> result = client.get()
    .uri("/v1/accounts/{accountId}/orders/{orderId}",
        Map.of("accountId", "a-7", "orderId", "order-42"))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Đây là hai path variables; không phải query parameters. Nếu đường dẫn cần các phân đoạn riêng biệt, dùng `pathSegment(...)` giúp tránh việc dấu `/` trong một ID bị hiểu thành separator không chủ ý.

### 3.2. Khi nào dùng `URI` hoàn chỉnh?

```java
import java.net.URI;

URI approvedUri = URI.create(
    "https://api.partner.example/v1/orders/order-42");

Mono<OrderDto> result = client.get()
    .uri(approvedUri)
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Đối tượng `URI` đã hoàn chỉnh giúp kiểm soát URI được truyền nguyên trạng thay vì coi nó là chuỗi template cần mở rộng lại. Nhưng **URI tuyệt đối có thể thay thế origin trong `baseUrl`**. Vì vậy, không được nhận URI tùy ý từ người dùng rồi gọi `client.get().uri(userSuppliedUri)` với client đã có Bearer token: điều đó có thể tạo lỗ hổng **SSRF** hoặc gửi thông tin xác thực sang host lạ. Chỉ dùng URI đã được tạo/kiểm tra theo allowlist scheme, host và port.

## 4. `uri(uriBuilder -> ...)` để tạo path và query parameter

Khi query có nhiều trường hoặc trường tùy chọn, sử dụng `UriBuilder` là cách rõ ràng hơn nối chuỗi:

```java
Mono<OrderDto[]> orders = client.get()
    .uri(uriBuilder -> uriBuilder
        .path("/v1/orders")
        .queryParam("status", "PAID", "SHIPPED")
        .queryParam("limit", 50)
        .build())
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

Với contract hỗ trợ **tên query lặp**, URI mong muốn về mặt ý nghĩa là:

```text
/v1/orders?status=PAID&status=SHIPPED&limit=50
```

Không được tự đổi thành `status=PAID,SHIPPED` nếu server không hỗ trợ kiểu serialization đó. Thứ tự phần tử, giá trị rỗng, giá trị không có mặt và query param nhiều giá trị đều thuộc hợp đồng API.

### 4.1. Encode đúng ký tự đặc biệt

```java
String queryFromUser = "C++ & Java";

Mono<OrderDto[]> result = client.get()
    .uri(builder -> builder
        .path("/v1/orders")
        .queryParam("q", "{searchText}")
        .build(Map.of("searchText", queryFromUser)))
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

Biến URI `{searchText}` được xử lý qua `UriBuilderFactory` của WebClient. Với chế độ encoding mặc định thích hợp của Spring, các ký tự dành riêng như `+`, `&` và khoảng trắng trong **giá trị dữ liệu** được percent-encode để không bị hiểu thành separator hoặc khoảng trắng trong form-style query parser.

**Tránh ba lỗi:**

1. Nối thô `"?q=" + userInput`: `&` trong input có thể trở thành một tham số mới.
2. Encode trước bằng `URLEncoder` (vốn áp dụng quy tắc form-style) rồi lại truyền qua template: dễ bị double-encoding như `%252B` thay cho `%2B`.
3. Đưa cả URI đã encode vào overload `uri(String)` mà không hiểu `UriBuilderFactory` sẽ xử lý lại theo chế độ nào.

Chế độ encoding có thể được tùy chỉnh bằng `DefaultUriBuilderFactory`; nếu dùng cấu hình khác mặc định, hãy test **raw path/query** và giá trị mà server thực sự parse, không chỉ so sánh String được log.

### 4.2. Tham số tùy chọn: vắng mặt không phải chuỗi rỗng

```java
String status = null; // Có thể do người dùng không chọn bộ lọc.

Mono<OrderDto[]> result = client.get()
    .uri(builder -> {
        builder.path("/v1/orders");
        if (status != null && !status.isBlank()) {
            builder.queryParam("status", status);
        }
        return builder.build();
    })
    .retrieve()
    .bodyToMono(OrderDto[].class);
```

Trong ví dụ này, `null`/blank có chủ ý là **không gửi** `status`. Nếu hợp đồng phân biệt `?status`, `?status=` và không có `status`, code phải thể hiện chính xác từng trường hợp; không tự động trim hoặc loại bỏ giá trị rỗng khi business contract coi chúng có ý nghĩa.

### 4.3. `pathSegment`, base path và dấu slash

```java
Mono<OrderDto> order = client.get()
    .uri(builder -> builder
        .pathSegment("v1", "orders", "{orderId}")
        .build(Map.of("orderId", "order-42")))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`pathSegment` diễn tả rõ từng segment, trong khi `path(...)` nối một đoạn path có thể chứa `/`. Đừng đặt ID không được phép chứa `/` vào cấu trúc path mà không kiểm tra encoding. Nếu `baseUrl` đã bao gồm tiền tố `/api`, phải thử cả URI relative/absolute theo cách builder của dự án kết hợp path, để không vô tình tạo `/api/api/v1` hoặc làm mất prefix.

## 5. Header request: `header`, `headers`, `accept` và `contentType`

Các lời gọi sau làm những việc khác nhau:

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Client-Name", "integration-service")
    .headers(headers -> {
        headers.setBearerAuth(accessToken);
        headers.set("X-Correlation-Id", correlationId);
    })
    .retrieve()
    .bodyToMono(OrderDto.class);
```

`accessToken` và `correlationId` là giá trị từ ứng dụng, không hardcode trong mã thật. Khi tạo header:

| API | Hành vi chính | Khi dùng |
| --- | --- | --- |
| `header(name, values...)` | Thêm giá trị vào header của request | Header cho phép nhiều giá trị hoặc muốn thêm có chủ đích |
| `headers(consumer)` | Cho phép thao tác `HttpHeaders`, gồm `set`, `add`, `setBearerAuth` | Cần **thay thế** giá trị, tránh header trùng hoặc gắn nhiều trường |
| `accept(mediaTypes...)` | Gắn `Accept` cho response mong muốn | Server hỗ trợ JSON, NDJSON, file hoặc media type riêng |
| `contentType(mediaType)` | Gắn `Content-Type` của **request body** | POST/PUT/PATCH có body; không suy ra response type |
| `ifNoneMatch(...)` / `ifModifiedSince(...)` (khi có hỗ trợ trên request spec) | Điều kiện đọc theo cache/ETag | GET có conditional headers |
| `defaultHeader(...)` trên builder | Giá trị mặc định theo client, khi request chưa set header tương ứng | `Accept`, User-Agent hoặc metadata chung không nhạy cảm |

**`header` và `headers` không phải cùng một cách “set”.** Nếu đã có `Authorization` và gọi `header("Authorization", "...")` thêm lần nữa, request có thể có nhiều giá trị, tạo lỗi hoặc hành vi không mong muốn. Dùng `headers(h -> h.setBearerAuth(token))` để đặt giá trị một cách rõ ràng.

### 5.1. `Accept` khác `Content-Type`

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Accept: application/json
Content-Type: application/json

{"customerId":"c-7"}
```

- `Content-Type`: dữ liệu **client gửi** có định dạng gì.
- `Accept`: những định dạng response **client muốn nhận**.

Gửi `Accept: application/json` không bảo đảm mọi response luôn là JSON; `502/503` từ proxy hoặc lỗi đăng nhập có thể mang HTML. Adapter vẫn phải kiểm tra status, media type và body theo hợp đồng.

### 5.2. Header điều kiện khi cập nhật

```java
Mono<Void> update = client.put()
    .uri("/v1/orders/{id}", "order-42")
    .contentType(MediaType.APPLICATION_JSON)
    .headers(h -> {
        h.setIfMatch("\"order-v3\"");
        h.setBearerAuth(accessToken);
    })
    .bodyValue(updatedOrder)
    .retrieve()
    .bodyToMono(Void.class);
```

`If-Match` giúp tránh ghi đè dữ liệu mới hơn khi server tuân thủ điều kiện ETag. Nếu nhận `412 Precondition Failed`, không bỏ `If-Match` rồi retry mù quáng: phải đọc lại và giải quyết xung đột.

### 5.3. Bảo vệ header nhạy cảm

Không ghi `Authorization`, cookie, API key hay idempotency key nhạy cảm vào access log dạng raw. Không đặt token của một đối tác vào `defaultHeader` trên WebClient đa origin. Với redirect, proxy, OAuth hoặc mTLS, phải kiểm tra ranh giới tin cậy: token không được chuyển sang origin khác nếu hợp đồng không cho phép.

Header `Idempotency-Key` phải sinh **cho từng ý định nghiệp vụ**, ổn định qua retry cùng ý định và khác khi tạo thao tác mới. Không dùng một giá trị mặc định toàn client cho mọi POST.

## 6. `bodyValue(value)`: body từ giá trị sẵn có

`bodyValue` là lựa chọn ngắn gọn khi dữ liệu đã có dưới dạng một giá trị Java bình thường: DTO, Map, String hoặc mảng byte. Spring chọn cách ghi body dựa vào media type và các message writers/codec phù hợp.

### 6.1. POST JSON từ record/DTO

```java
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import reactor.core.publisher.Mono;

record CreateOrderRequest(String customerId, int quantity) {}
record CreatedOrder(String id, String status) {}

CreateOrderRequest payload =
    new CreateOrderRequest("c-7", 2);

Mono<ResponseEntity<CreatedOrder>> created = client.post()
    .uri("/v1/orders")
    .accept(MediaType.APPLICATION_JSON)
    .contentType(MediaType.APPLICATION_JSON)
    .header("Idempotency-Key", businessIntentKey)
    .bodyValue(payload)
    .retrieve()
    .toEntity(CreatedOrder.class);
```

Với Jackson encoder, payload thường được chuyển thành:

```json
{"customerId":"c-7","quantity":2}
```

Đây là **minh họa nội dung JSON**, không cam kết thứ tự byte/property trong mọi codec. `toEntity(...)` cho phép đọc status và `Location`/ETag nếu server có trả; `Mono` chỉ thực sự thực hiện I/O khi được subscribe.

**`bodyValue` không chứng minh một POST an toàn để retry.** Nếu server đã tạo đơn nhưng response mất, gửi lại body giống hệt có thể tạo đơn thứ hai khi server không có chống trùng. Phải biết idempotency contract, trạng thái xử lý và khả năng tạo lại payload.

### 6.2. Body là chuỗi hoặc mảng byte

```java
Mono<Void> uploadJsonString = client.post()
    .uri("/v1/events/raw")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue("{\"type\":\"ORDER_CREATED\",\"id\":\"42\"}")
    .retrieve()
    .bodyToMono(Void.class);

byte[] binaryPayload = loadSmallBinarySnapshot();

Mono<Void> uploadBytes = client.put()
    .uri("/v1/files/{id}", "file-42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .bodyValue(binaryPayload)
    .retrieve()
    .bodyToMono(Void.class);
```

`loadSmallBinarySnapshot()` là hàm giả định của ứng dụng. Không tự nối JSON từ đầu vào không tin cậy: hãy dùng serializer để bảo đảm escape đúng. Mảng byte phải không bị sửa giữa các lần gửi; với tệp lớn, **không nên nạp toàn bộ dữ liệu vào heap** chỉ để gọi `bodyValue(byte[])`.

### 6.3. Không truyền Publisher vào `bodyValue`

Đây là khác biệt dễ nhầm:

```java
Mono<CreateOrderRequest> bodyMono = Mono.just(payload);

// SAI mục đích: bodyValue không dành cho Publisher.
// client.post().uri("/v1/orders").bodyValue(bodyMono);

// ĐÚNG: cung cấp publisher và class của phần tử được encode.
Mono<CreatedOrder> response = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(bodyMono, CreateOrderRequest.class)
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

Trong Spring WebClient, `bodyValue(...)` được thiết kế cho một giá trị thường, và có thể từ chối các đối tượng thuộc kiểu `Publisher`/reactive producer bằng exception. Khi dữ liệu **được sinh bất đồng bộ**, dùng `body(Publisher, Class)` hoặc một `BodyInserter` phù hợp.

## 7. `body(...)` và `BodyInserter`: cung cấp dữ liệu linh hoạt

`BodyInserter` là abstraction diễn tả cách đưa dữ liệu vào `ReactiveHttpOutputMessage`. Các factory helpers nằm ở `org.springframework.web.reactive.function.BodyInserters`.

| Nguồn request body | Cách truyền phù hợp | Điểm cần kiểm soát |
| --- | --- | --- |
| DTO/Map/String/`byte[]` đã có | `bodyValue(value)` hoặc `BodyInserters.fromValue(value)` | Media type, codec, kích thước, dữ liệu không đổi |
| `Mono<T>` hoặc `Flux<T>` | `body(publisher, T.class)` hoặc `fromPublisher(...)` | Cold/hot publisher, retry và serialization |
| URL-encoded form | `BodyInserters.fromFormData(...)` | `application/x-www-form-urlencoded`, giá trị đặc biệt |
| Multipart form/files | `MultipartBodyBuilder` + `fromMultipartData(...)` | Boundary, metadata từng part, stream và file |
| Tệp/resource | `BodyInserters.fromResource(resource)` | Kích thước, nguồn đọc lại, vòng đời tệp |
| `Flux<DataBuffer>` | `BodyInserters.fromDataBuffers(...)` | Release buffer, hủy, backpressure, nội dung một lần |
| Không có body | Không gọi `body`, hoặc `BodyInserters.empty()` nếu thực sự cần | Method/status/hợp đồng không có content |

### 7.1. `fromValue` tương ứng `bodyValue`

Hai cách sau biểu thị cùng kiểu body từ một DTO có sẵn:

```java
client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(CreatedOrder.class);

client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromValue(payload))
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

`BodyInserters.fromValue(...)` hữu ích khi hàm helper trả về một `BodyInserter` cho nhiều request builders. Nếu chỉ truyền DTO thông thường, `bodyValue(...)` thường dễ đọc hơn.

### 7.2. `fromPublisher` cho dữ liệu reactive

```java
import org.springframework.web.reactive.function.BodyInserters;
import reactor.core.publisher.Mono;

Mono<CreateOrderRequest> requestPublisher =
    Mono.defer(() -> Mono.just(payload));

Mono<CreatedOrder> result = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .body(BodyInserters.fromPublisher(
        requestPublisher, CreateOrderRequest.class))
    .retrieve()
    .bodyToMono(CreatedOrder.class);
```

`Mono.defer` tạo publisher khi có subscriber. Nó **không tự bảo đảm** mọi lần subscribe đều trả cùng dữ liệu nếu supplier phụ thuộc thời gian hoặc trạng thái thay đổi. Với POST tạo tài nguyên, việc có thể subscribe lại body không đồng nghĩa retry an toàn.

Với `Flux<T>`, phải chọn media type và kiểu framing phù hợp. Ví dụ nếu đối tác hỗ trợ **NDJSON (mỗi dòng một JSON document)**:

```java
record OrderEvent(String id, String type) {}

Flux<OrderEvent> events = Flux.just(
    new OrderEvent("42", "CREATED"),
    new OrderEvent("42", "CONFIRMED"));

Mono<Void> sent = client.post()
    .uri("/v1/events/stream")
    .contentType(MediaType.APPLICATION_NDJSON)
    .body(BodyInserters.fromPublisher(events, OrderEvent.class))
    .retrieve()
    .bodyToMono(Void.class);
```

Chỉ dùng `application/x-ndjson` khi server **cam kết hỗ trợ** và codec có thể encode dạng stream. Một `Flux<T>` với `application/json` có thể được encode theo định dạng khác (ví dụ JSON array) tùy writer; không tự giả định nó tạo một chuỗi NDJSON.

## 8. `BodyInserters.fromFormData` cho form URL-encoded

Form URL-encoded khác JSON; server thường mong `Content-Type: application/x-www-form-urlencoded` và các cặp key/value đã encode.

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=read%3Aorders
```

Ví dụ:

```java
Mono<TokenResponse> token = tokenClient.post()
    .uri("/oauth/token")
    .accept(MediaType.APPLICATION_JSON)
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
        "grant_type", "client_credentials")
        .with("scope", "read:orders"))
    .retrieve()
    .bodyToMono(TokenResponse.class);
```

`tokenClient` là WebClient riêng cho dịch vụ cấp token; `TokenResponse` là DTO tự định nghĩa. Với OAuth client credentials thực, endpoint còn có thể yêu cầu **client authentication** bằng Basic hoặc cơ chế khác; không suy ra chỉ form data là đủ.

**Không** tự nối các cặp query/form khi giá trị chứa `+`, `&`, `=` hoặc ký tự Unicode. `BodyInserters.fromFormData` giúp encoder thực hiện escaping phù hợp. Dùng `bodyValue(Map.of("grant_type", ...))` với `Content-Type: application/json` sẽ tạo **JSON**, không phải form mà server token endpoint yêu cầu.

### FormData có nhiều giá trị cùng tên

Nếu form contract cho phép giá trị lặp, dùng `MultiValueMap<String, String>` để giữ danh sách:

```java
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;

MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("scope", "read");
form.add("scope", "write");

Mono<Void> submitted = client.post()
    .uri("/v1/form")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(form))
    .retrieve()
    .bodyToMono(Void.class);
```

Hợp đồng có thể yêu cầu `scope=read+write` trong **một field** thay vì hai field `scope` lặp. Đừng nhầm lẫn các kiểu serialization; test raw form body thực sự gửi.

## 9. Multipart: metadata và tệp trong một request

Khi upload tệp kèm các field, `multipart/form-data` có nhiều phần (parts), mỗi phần có header riêng. Dùng `MultipartBodyBuilder` thay vì tự ghép chuỗi boundary:

```java
import java.nio.file.Path;
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.MultipartBodyBuilder;
import org.springframework.web.reactive.function.BodyInserters;

Path path = Path.of("/data/uploads/invoice.pdf");
MultipartBodyBuilder parts = new MultipartBodyBuilder();
parts.part("orderId", "order-42");
parts.part("description", "Invoice for order 42");
parts.part("file", new FileSystemResource(path))
    .contentType(MediaType.APPLICATION_PDF);

Mono<Void> upload = client.post()
    .uri("/v1/orders/{id}/attachments", "order-42")
    .contentType(MediaType.MULTIPART_FORM_DATA)
    .body(BodyInserters.fromMultipartData(parts.build()))
    .retrieve()
    .bodyToMono(Void.class);
```

`FileSystemResource` cho phép bộ ghi mở tệp thay vì bắt buộc nạp hết vào `byte[]` trước khi tạo request. Tuy nhiên, cách connector/codec xử lý buffering, kích thước và replay phải được kiểm tra; việc truyền resource **không tự biến upload thành retryable nghiệp vụ**.

**Những điều phải kiểm soát với multipart:**

1. Tên part, `filename`, media type của từng part và tên field phải khớp API contract.
2. Đừng tự đặt một `boundary` cố định không tương ứng với bytes encoder tạo ra; để multipart writer xử lý boundary.
3. Nếu upload một tệp vừa được ghi bởi tiến trình khác, chốt snapshot trước khi retry; không gửi payload thay đổi với cùng idempotency key.
4. Giới hạn kích thước file, loại MIME được chấp nhận, đường dẫn có thể đọc và thời gian upload; không dùng filename không tin cậy để ghi file không kiểm tra.
5. Chuyển request mới sang origin khác chỉ sau khi xác minh URL và chính sách truyền credential; URL được trả từ bên ngoài không mặc nhiên đáng tin.

### Multipart khác bodyValue một DTO JSON

`bodyValue(new AttachmentDto(...))` với `application/json` gửi một JSON representation; nó **không** tạo multipart file part. Ngược lại, `MultipartBodyBuilder` tạo các part có metadata riêng. Quyết định dựa vào contract endpoint, không dựa vào việc DTO Java có trường tên `file`.

## 10. Streaming body và tính có thể phát lại

Một ưu điểm của WebClient là nhận request body từ nguồn reactive. Nhưng không phải nguồn nào cũng **replayable**:

| Nguồn | Subscribe lại có cùng bytes? | Ý nghĩa khi retry |
| --- | --- | --- |
| `Mono.just(payload)` với object bất biến | Thường có, nếu serialization ổn định | Có thể phát lại body, chưa chắc POST an toàn |
| `Flux.just(event1, event2)` | Thường có | Cần bảo đảm số sự kiện, thứ tự, payload không đổi |
| `Flux.defer(() -> readFile(...))` | Có thể, nếu mở lại nguồn từ đầu và tệp không đổi | Tái tạo đúng bytes, không đụng tệp bị sửa |
| Hot publisher của message stream | Không bảo đảm | Dữ liệu đã phát có thể không tới lần subscribe sau |
| Stream từ socket/camera | Thường không | Không retry tự động khi body không thể tái tạo |
| `DataBuffer` đã được tiêu thụ/release | Không | Không tái sử dụng buffer cũ cho lần phát tiếp theo |

Ví dụ gửi một tệp lớn theo luồng thông qua resource:

```java
import org.springframework.core.io.FileSystemResource;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

FileSystemResource file =
    new FileSystemResource("/data/uploads/archive.bin");

Mono<Void> result = client.put()
    .uri("/v1/files/{id}", "file-42")
    .contentType(MediaType.APPLICATION_OCTET_STREAM)
    .body(BodyInserters.fromResource(file))
    .retrieve()
    .bodyToMono(Void.class);
```

Ví dụ này tránh việc tự tạo `byte[]` lớn. Cơ chế chuyển stream và giải phóng tài nguyên vẫn phụ thuộc connector/codec; cần benchmark khi tệp lớn hoặc nhiều upload song song.

Với `Flux<DataBuffer>` tự xây, người lập trình phải hiểu ownership, pooling, cancellation và `DataBufferUtils.release(...)` khi giữ/loại bỏ buffer ngoài chuỗi ghi thông thường. Đừng giữ `DataBuffer` của lần subscribe trước để dùng lại cho retry. **Backpressure** giúp điều phối tốc độ giữa publisher và downstream, nhưng không bảo đảm server đã xử lý hay body tự phát lại được.

### 10.1. Không tự gọi `subscribe()` trong adapter chỉ để “gửi sớm”

```java
// Không nên làm trong adapter muốn để tầng gọi kiểm soát kết quả:
// client.post().uri("/v1/orders").bodyValue(payload)
//     .retrieve().bodyToMono(Void.class).subscribe();

// Nên trả Mono để caller tự compose, timeout và quan sát:
Mono<Void> operation = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(Void.class);
```

Tự `subscribe()` trong phương thức dịch vụ mà không giữ subscription dễ làm mất khả năng xử lý lỗi, cancel và deadline; lời gọi trả về trước khi có kết quả thật. Trong một ứng dụng WebFlux, controller/service có thể trả `Mono` để framework subscribe. Trong chương trình imperative, chỉ dùng `block()` ở ranh giới đồng bộ được thiết kế, **không block trên event-loop thread**.

## 11. Request body, media type và response là ba việc riêng

Ví dụ một yêu cầu POST có JSON:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Accept: application/json
Content-Type: application/json
Idempotency-Key: create-order-42

{"customerId":"c-7","quantity":2}
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

Ở đây `Content-Type` của request xác định cách serialize body; `Accept` cho biết biểu diễn response muốn nhận; `response.statusCode` và `Content-Type` thực tế vẫn cần được kiểm tra. Nếu POST trả `202 Accepted` không có body theo contract, `bodyToMono(CreatedOrder.class)` có thể hoàn thành rỗng; không được tự xem đó là đơn đã tạo thành công `201`.

### `bodyValue` không phải `bodyToMono`

```text
Gửi request:
    .bodyValue(CreateOrderRequest)
    .body(Mono<CreateOrderRequest>, CreateOrderRequest.class)
    .body(BodyInserter)

Đọc response:
    .retrieve().bodyToMono(CreatedOrder.class)
    .retrieve().bodyToFlux(OrderEvent.class)
    .retrieve().toEntity(CreatedOrder.class)
    .retrieve().toBodilessEntity()
```

Các lựa chọn đọc response dựa vào **hợp đồng**: `204` không content, `200` yêu cầu JSON nhưng rỗng, hoặc `206` partial content phải được xử lý khác nhau. Một `Mono` hoàn thành không phát giá trị không đủ để kết luận tài nguyên không tồn tại.

## 12. `retrieve()`, status lỗi và `exchangeToMono(...)`

### 12.1. `retrieve()` và exception

`retrieve()` thường ánh xạ status `4xx`/`5xx` thành `WebClientResponseException` nếu không có handler tùy chỉnh. Lỗi DNS, TLS, connect/reset có thể được bọc thành `WebClientRequestException`; lỗi decode JSON hoặc body quá lớn có những exception riêng ở tầng codec.

```java
Mono<CreatedOrder> created = client.post()
    .uri("/v1/orders")
    .contentType(MediaType.APPLICATION_JSON)
    .bodyValue(payload)
    .retrieve()
    .bodyToMono(CreatedOrder.class)
    .doOnError(error -> {
        // Ghi loại lỗi/trace ID an toàn; không log token hoặc raw body.
        recordPartnerError(error);
    });
```

`recordPartnerError` là hàm quan sát của ứng dụng. Không bắt mọi exception rồi chuyển thành `Mono.empty()`, vì cách đó che khuất HTTP `503` và JSON response hỏng thành một trường hợp “không có dữ liệu”.

### 12.2. `onStatus` cho một HTTP status cụ thể

```java
Mono<OrderDto> order = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .retrieve()
    .onStatus(status -> status.value() == 404, response ->
        response.bodyToMono(String.class)
            .defaultIfEmpty("")
            .map(ignored ->
                new OrderNotFoundException("Order not found")))
    .bodyToMono(OrderDto.class);
```

`OrderNotFoundException` là exception do ứng dụng định nghĩa. Đọc body lỗi ở đây chỉ để **tiêu thụ/giải phóng**; không log nguyên text. Trong thực tế có thể dùng `response.createException()` để giữ status/header và đọc error body có giới hạn, rồi chuyển sang lỗi nghiệp vụ đã chuẩn hóa.

Đừng map mọi `404` toàn hệ thống thành “không có dữ liệu”: có endpoint dùng `404` cho route sai hoặc ẩn thông tin quyền truy cập; mapping phải theo contract.

### 12.3. `exchangeToMono` để kiểm tra status trước khi đọc body

```java
Mono<OrderDto> result = client.get()
    .uri("/v1/orders/{id}", "order-42")
    .exchangeToMono(response -> {
        int status = response.statusCode().value();
        if (status == 200) {
            return response.bodyToMono(OrderDto.class)
                .switchIfEmpty(Mono.error(
                    new IllegalStateException(
                        "HTTP 200 missing required JSON body")));
        }
        if (status == 404) {
            return response.releaseBody()
                .then(Mono.error(
                    new OrderNotFoundException("Order not found")));
        }
        return response.createException()
            .flatMap(Mono::error);
    });
```

`exchangeToMono(...)` không tự áp dụng các status handler của `retrieve()`; code trong callback **phải phân loại response**. Đồng thời phải tiêu thụ hoặc giải phóng body đúng quy ước WebClient khi không dùng nó. Ví dụ trên sử dụng `releaseBody()` cho nhánh 404 không cần đọc error document.

## 13. Timeout, retry và body replayability

WebClient là reactive nhưng không mặc định tránh được timeout hoặc lỗi downstream. Tùy connector (thường Reactor Netty trong Spring Boot WebFlux), ứng dụng cần cấu hình:

- **Connect timeout:** kết nối mới mất quá lâu.
- **Response/read timeout:** downstream chậm phát phản hồi hoặc ngắt quãng.
- **Overall deadline:** toàn bộ nghiệp vụ, gồm nhiều lần thử, chờ đợi và xử lý.
- **Connection pool và concurrency:** giới hạn kết nối/request tới đối tác.
- **Giới hạn bộ nhớ codec:** bảo vệ khi body response/request bị buffer lớn bất thường.

Ví dụ giới hạn bộ nhớ dành cho codec trên client:

```java
WebClient boundedClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .codecs(configurer -> configurer.defaultCodecs()
        .maxInMemorySize(256 * 1024))
    .build();
```

`256 KiB` chỉ là ví dụ để minh họa. Mức hợp lý phải theo kích thước body dự kiến, loại media và chính sách vận hành; không phải kích thước tối đa của toàn bộ request hay toàn bộ tệp streaming. Nếu nhận `DataBufferLimitException`, cần kiểm tra cách đọc/buffer và giới hạn hợp đồng, không tăng lên vô hạn để che giấu response sai.

### 13.1. Retry một Publisher không chỉ gửi lại signal

Trong Reactor, `retryWhen(...)` có thể subscribe lại upstream khiến một **HTTP request mới** được gửi. Điều kiện an toàn gồm:

1. Method và hợp đồng cho phép thao tác lặp lại (GET/HEAD thường safe; PUT/DELETE idempotent theo HTTP nhưng còn precondition).
2. Body của request (nếu có) thực sự **có thể tái tạo đúng** sau subscribe lại.
3. Phía server hỗ trợ chống trùng với POST/PATCH tạo tác dụng phụ, hoặc có quy trình tra cứu/đối soát.
4. Lỗi có thể phục hồi (ví dụ một số reset/`503`), còn retry budget và tổng deadline.
5. Không có retry chồng tầng giữa WebClient, SDK, gateway và tầng nghiệp vụ khiến request nhân lên ngoài kiểm soát.

Ví dụ một POST gửi `Mono.just(payload)` có thể tái subscribe, **nhưng không được tự retry** nếu thanh toán đã hoàn thành trước khi kết nối mất. Tương tự, `Flux` từ socket/live stream không thể giả định sẽ phát lại bytes y hệt.

### 13.2. Cancellation và nguồn body

Nếu tầng caller hủy subscription khi đang upload, WebClient/connector có thể hủy phần I/O. Tuy nhiên, **cancel không thu hồi tác dụng phía server** đã xảy ra. Publisher tự viết phải có cơ chế cleanup cho tệp/luồng và không giữ buffer sau cancellation. Trong multipart/streaming, đóng tài nguyên và snapshot nguồn dữ liệu cần được test dưới tải.

## 14. Bảo mật URI, header và body

Những rủi ro quan trọng:

| Rủi ro | Hậu quả | Cách giảm thiểu |
| --- | --- | --- |
| Dùng URL tuyệt đối từ user/đối tác không kiểm tra | SSRF, truy cập mạng nội bộ hoặc rò token | Allowlist scheme/host/port, giới hạn redirect, cô lập WebClient |
| Nối query thô hoặc double-encode | Ký tự `&`/`+` làm sai tham số, signature mismatch | URI template và test raw request |
| Header `Authorization` bị thêm trùng | Request lỗi hoặc credential không nhất quán | `headers(h -> h.setBearerAuth(...))` |
| Header mặc định chứa idempotency key | Mọi thao tác dùng chung key | Sinh key theo ý định nghiệp vụ |
| Log raw body/upload hoặc token | Lộ dữ liệu cá nhân, tài chính, API key | Redaction, chỉ log status/route/trace và metadata cần thiết |
| Multipart dùng filename do người dùng chọn không kiểm tra | Ghi/đọc tệp sai đường dẫn, lộ tệp nội bộ | Kiểm soát nguồn file, tên part và whitelist |
| JSON từ nguồn không tin cậy | Input sai schema hoặc payload quá lớn | Validate trước khi gửi, kiểm soát size và media type |
| Tự thiết lập header `Host` hoặc `Content-Length` không đúng | Mismatch framing, lỗi proxy/server | Để connector/codec quản lý các header vận chuyển khi có thể |

Một WebClient có `baseUrl` cố định **không phải sandbox** nếu ứng dụng vẫn cho phép `uri(URI)` tuyệt đối hoặc redirect ra origin không được phép. Bảo vệ credential và SSRF phải gắn với kiểm soát URI thực sự và chính sách transport.

## 15. Kiểm thử request thật bằng HTTP stub

Để xác minh URI encoding, query lặp, headers và JSON body, chỉ kiểm thử object DTO hoặc mock `WebClient` API là chưa đủ. Nên dùng một HTTP server stub như **OkHttp MockWebServer** hoặc WireMock, gửi request bằng WebClient thật và assert bytes/headers mà server nhận.

### 15.1. JUnit 5 + MockWebServer: path, query, headers và bodyValue

Ví dụ minh họa Java 17+, Spring WebFlux/WebClient, Jackson, Reactor Netty (hoặc một connector đã cấu hình) và phiên bản MockWebServer có API `okhttp3.mockwebserver`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;

class PartnerWebClientRequestTest {
    record CreateOrder(String customerId, int quantity) {}
    record CreatedOrder(String id, String status) {}

    @Test
    void sendsEncodedQueryHeadersAndJsonBody() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
            .setResponseCode(201)
            .addHeader("Content-Type", "application/json")
            .setBody("{\"id\":\"42\",\"status\":\"NEW\"}"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                .baseUrl(server.url("/").toString())
                .build();

            CreatedOrder created = client.post()
                .uri(builder -> builder
                    .path("/v1/orders")
                    .queryParam("status", "PAID", "SHIPPED")
                    .queryParam("q", "{query}")
                    .build(Map.of("query", "C++ & Java")))
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .headers(h -> h.setBearerAuth("test-token"))
                .bodyValue(new CreateOrder("c-7", 2))
                .retrieve()
                .bodyToMono(CreatedOrder.class)
                .block(Duration.ofSeconds(3));

            assertNotNull(created);
            assertEquals("42", created.id());

            RecordedRequest sent = server.takeRequest(
                3, TimeUnit.SECONDS);
            assertNotNull(sent);
            assertEquals("POST", sent.getMethod());
            assertEquals("/v1/orders", sent.getRequestUrl()
                .encodedPath());
            assertEquals(
                List.of("PAID", "SHIPPED"),
                sent.getRequestUrl().queryParameterValues("status"));
            assertEquals(
                "C++ & Java",
                sent.getRequestUrl().queryParameter("q"));
            assertEquals(
                "Bearer test-token",
                sent.getHeader("Authorization"));
            assertTrue(sent.getHeader("Content-Type")
                .startsWith("application/json"));

            JsonNode payload = new ObjectMapper()
                .readTree(sent.getBody().readUtf8());
            assertEquals("c-7", payload.get("customerId").asText());
            assertEquals(2, payload.get("quantity").asInt());
            assertEquals(1, server.getRequestCount());
        } finally {
            server.shutdown();
        }
    }
}
```

`block(Duration.ofSeconds(3))` chỉ xuất hiện ở **ranh giới test imperative**; không gọi `block()` trên event-loop thread trong WebFlux production. Dữ liệu `test-token` là giá trị giả trong môi trường test, không phải credential thật.

Nếu một connector/URI encoding mode khác khiến test thất bại, hãy điều tra actual request thay vì tùy tiện encode query thủ công hai lần. Test cần chạy trên **WebClient và cấu hình connector mà dự án dùng thực tế** để kiểm tra mức tương thích.

### 15.2. Ma trận test cần có

| Tình huống | Điều phải assert |
| --- | --- |
| Path variable chứa khoảng trắng, Unicode, `/`, `?` | URI builder xử lý đúng; không injection hoặc double-encode |
| Query lặp `status=PAID&status=SHIPPED` | Server nhận cả hai giá trị đúng thứ tự nếu contract yêu cầu |
| Query `q=C++ & Java` | Server parse lại chính xác dấu `+`, `&`, khoảng trắng |
| Tham số `null`/blank/tùy chọn | Gửi/vắng mặt đúng contract; không đổi null thành chuỗi `"null"` |
| `header` thêm vào header đã tồn tại | Có/không có duplicate theo API mong muốn |
| `headers(h -> h.setBearerAuth(...))` | Chỉ một Authorization đúng origin |
| POST `bodyValue(DTO)` + JSON | Content-Type, JSON body và field đúng |
| `body(Mono<T>, T.class)` | Publisher được subscribe, encoder tạo payload đúng |
| `bodyValue(Mono<T>)` | Bị từ chối/không được dùng theo thiết kế |
| `fromFormData` có ký tự đặc biệt | Form body URL-encode đúng, không phải JSON |
| Multipart tệp + metadata | Đúng số part, tên field, Content-Type và filename |
| Upload file lớn | Memory ổn định, không nạp toàn bộ file tùy tiện |
| Nguồn streaming bị cancel giữa chừng | Resource/buffer được giải phóng |
| `POST 201` + `Location` | Phân biệt status/body/header theo hợp đồng |
| `204 No Content` | Không cố parse JSON; kết quả không có body hợp lệ |
| `200` + body rỗng trái contract | Adapter báo invalid response |
| `404`/`409`/`412`/`429`/`503` | Status được giữ và phân loại đúng, không nuốt lỗi |
| Gateway trả HTML thay JSON | Báo sai media type/response, không parse thành DTO thành công |
| Timeout, TLS error hoặc connection reset | Phân loại lỗi I/O; không bịa HTTP status |
| Timeout sau server xử lý POST | Không gửi lại nếu thiếu idempotency/đối soát |
| URI tuyệt đối trỏ host không được phép | Client/adapter từ chối trước khi gửi credential |
| Retry trên body nguồn một lần | Không âm thầm gửi body rỗng/khác giữa các lần thử |

**MockWebServer** giúp kiểm tra request thật trên HTTP stack, nhưng không tự chứng minh mọi cấu hình mTLS, proxy và timeout đã phù hợp production. Với trường hợp TLS, connection pooling hoặc gián đoạn mạng tinh vi, bổ sung HTTPS stub và test trên connector thực tế.

## 16. Lỗi thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Nối chuỗi query từ input thay vì dùng template | Query bị injection/encode sai | `uri(builder -> ...)` và URI variable |
| Dùng `queryParam` nhưng tự thay mọi list bằng CSV | Mất repeated query semantics | Chọn serialization theo contract |
| Gửi header bằng `header` liên tiếp mà không kiểm tra trùng | Duplicate Authorization/Content-Type | `headers(h -> h.set(...))` |
| Gắn token vào WebClient đa origin | Rò credential khi URI tuyệt đối/redirect | WebClient theo đối tác và origin allowlist |
| Nhầm `Accept` là định dạng request body | Server nhận body sai media type | `accept` và `contentType` theo hai chiều |
| Dùng `bodyValue(Mono/Flux)` | Publisher không được xử lý như mong đợi | `body(Publisher, Class)` |
| Dùng `bodyValue(Map)` để gửi form token | Server mong URL-encoded form nhưng nhận JSON | `BodyInserters.fromFormData` |
| Tự viết multipart boundary | Request malformed hoặc part sai | `MultipartBodyBuilder` + `fromMultipartData` |
| Dùng `byte[]` cho tệp vài GB | Tăng heap/OOM | Resource/streaming có giới hạn |
| Cho rằng cold publisher bảo đảm retry POST | Có thể tạo thanh toán trùng | Idempotency contract/đối soát |
| Gọi `subscribe()` rồi bỏ qua Disposable | Mất lỗi/cancellation và quản lý vòng đời | Trả `Mono`/`Flux` cho caller |
| `retrieve().bodyToMono` mà bỏ qua 204/404 | Không phân biệt thiếu dữ liệu với lỗi | Status và body contract rõ |
| Dùng `exchangeToMono` nhưng quên xử lý HTTP status | Trả thành công sai khi downstream lỗi | Phân loại status trong callback |
| Log query/token/body để debug | Rò dữ liệu nhạy cảm | Route template, redaction, trace metadata |

## 17. Bài tập tự kiểm tra

**Bài 1.** API tìm kiếm yêu cầu `?status=READY&status=SENT&q=C%2B%2B%20%26%20Java`. Nên làm gì?

**Đáp án gợi ý:** Dùng `uri(builder -> builder.path(...).queryParam("status", "READY", "SENT").queryParam("q", "{term}").build(Map.of("term", "C++ & Java")))`, rồi xác minh raw URI và các giá trị được server parse lại. Không tự nối `&` và `+`.

**Bài 2.** Một phương thức nhận `Mono<CreateOrderRequest>`; nên dùng `bodyValue(mono)` hay `body(mono, CreateOrderRequest.class)`?

**Đáp án gợi ý:** Dùng `body(mono, CreateOrderRequest.class)` hoặc `BodyInserters.fromPublisher(...)`. `bodyValue` dành cho giá trị thông thường, không phải reactive publisher.

**Bài 3.** POST OAuth token endpoint yêu cầu `application/x-www-form-urlencoded`. Có thể gửi `bodyValue(Map.of(...))` với JSON không?

**Đáp án gợi ý:** Không nếu hợp đồng yêu cầu form. Dùng `BodyInserters.fromFormData` và Content-Type phù hợp, đồng thời thực hiện client authentication theo hợp đồng.

**Bài 4.** Upload file qua multipart, có cần tự viết `Content-Type: multipart/form-data; boundary=XYZ` không?

**Đáp án gợi ý:** Không. Để multipart writer sinh boundary và metadata nhất quán; test số part, tên part, filename và Content-Type của từng phần.

**Bài 5.** `Mono.just(payload)` có thể subscribe lại và POST bị timeout. Có nên `retryWhen` ngay?

**Đáp án gợi ý:** Chưa đủ. Body phát lại được không đồng nghĩa server chưa xử lý POST. Cần idempotency key được server hỗ trợ hoặc cơ chế tra cứu/đối soát, giới hạn lần thử và deadline.

**Bài 6.** Ứng dụng dùng WebClient có base URL nội bộ và set Bearer token mặc định; một URL từ đối tác được truyền trực tiếp vào `uri(URI)`. Rủi ro gì?

**Đáp án gợi ý:** URI tuyệt đối có thể đưa request sang một origin không được phép, gây SSRF và có thể lộ token. Cần xác minh scheme/host/port, ranh giới redirect và phạm vi credential trước khi gửi.

## 18. Checklist trước khi đưa WebClient request vào production

- [ ] WebClient/Builder được cấu hình và tái sử dụng theo đối tác; base URL/host được kiểm soát.
- [ ] Dùng URI template hoặc `uriBuilder`, kiểm tra percent-encoding, dấu `+`, repeated query và giá trị tùy chọn.
- [ ] Phân biệt `header` thêm giá trị và `headers(h -> h.set(...))` thay giá trị.
- [ ] `Accept` mô tả response mong muốn; `Content-Type` mô tả request body thực tế.
- [ ] Bearer token, API key và client certificate không bị sử dụng sai origin/redirect.
- [ ] DTO/String/`byte[]` dùng `bodyValue`; Publisher dùng `body(publisher, Type.class)` hoặc BodyInserter.
- [ ] Form URL-encoded dùng `fromFormData`, multipart dùng `MultipartBodyBuilder`/`fromMultipartData`.
- [ ] Upload file/streaming có giới hạn kích thước, timeout, cleanup và khả năng replay được kiểm chứng.
- [ ] Không gọi `subscribe()` hoặc `block()` bừa bãi; lỗi, cancellation và deadline được đưa về caller.
- [ ] Phân biệt `retrieve` với `exchangeToMono`, kiểm tra HTTP status và body rỗng đúng contract.
- [ ] Retry chỉ với thao tác/idempotency phù hợp, body có thể tái tạo và lỗi tạm thời trong retry budget.
- [ ] Có HTTP stub test kiểm tra **request thật**: URI, headers, body, status, media type và tình huống mạng bất thường.
- [ ] Log/metrics/trace không chứa raw credential, query nhạy cảm hoặc body giao dịch.

**Ghi nhớ:** `uri(...)` quyết định **đúng tài nguyên và tham số**, `headers(...)` quyết định **metadata/xác thực theo phạm vi**, `bodyValue(...)` phù hợp với **giá trị request body có sẵn**, còn `body(...)` và `BodyInserter` phù hợp với **Publisher, form, multipart, resource hoặc luồng dữ liệu đặc thù**. Một WebClient request đáng tin cậy không chỉ gửi được dữ liệu: nó phải bảo toàn hợp đồng HTTP, giới hạn tài nguyên, tránh rò credential, xử lý lỗi/status chính xác và chỉ retry khi ngữ nghĩa nghiệp vụ cho phép.
