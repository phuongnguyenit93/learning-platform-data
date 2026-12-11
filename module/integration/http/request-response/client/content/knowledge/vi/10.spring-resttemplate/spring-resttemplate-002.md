# getForObject, getForEntity, postForEntity và các phương thức tiện ích

Trong một ứng dụng Java tích hợp dịch vụ, lập trình viên thường chỉ cần “lấy đơn hàng”, “tạo đơn hàng” hoặc “kiểm tra metadata của tài nguyên”. `RestTemplate` cung cấp nhiều phương thức tiện ích để diễn đạt những thao tác đó mà không phải tự mở kết nối, dựng request và giải mã phản hồi. Tuy nhiên, lựa chọn sai phương thức có thể khiến client **mất status/header cần thiết**, **xử lý sai body rỗng**, **bỏ qua lỗi HTTP**, hoặc **không phát hiện request tạo dữ liệu trùng sau timeout**.

Bài thuộc chương **Spring RestTemplate** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, với mục tiêu thiết kế HTTP client tin cậy cho tích hợp dịch vụ: URI, header, method, response, xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Nội dung tập trung vào **`getForObject`, `getForEntity`, `postForEntity` và các phương thức tiện ích** của Spring `RestTemplate`, đồng thời chỉ ra lúc nào cần dùng `exchange`, `execute` hoặc cân nhắc `RestClient`/`WebClient`.

## 1. Vị trí của RestTemplate trong HTTP client Java

`RestTemplate` thuộc Spring Web (`org.springframework.web.client.RestTemplate`), cung cấp **API đồng bộ, blocking**: luồng gọi thường chờ quá trình gửi request, nhận phản hồi và đọc/chuyển đổi body hoàn tất. Nó sử dụng một `ClientHttpRequestFactory` để thực thi I/O và các `HttpMessageConverter` để chuyển giữa byte stream và Java object.

```mermaid
flowchart LR
    A["Ứng dụng / adapter"] --> B["RestTemplate"]
    B --> U["Xử lý URI template"]
    B --> M["HttpMessageConverter"]
    B --> E["ResponseErrorHandler"]
    B --> F["ClientHttpRequestFactory"]
    F --> N["HTTP transport<br/>TLS, proxy, connection"]
    N --> S["API đối tác"]
```

- **URI template:** thay biến như `{id}`, encode và dựng URI theo quy tắc API.
- **Message converter:** chọn encoder/decoder phù hợp `Content-Type` và Java class. JSON thường được xử lý bởi Jackson khi dependency và converter tương ứng có mặt.
- **Response error handler:** theo mặc định, phản hồi `4xx`/`5xx` được xem là lỗi và ném exception; ứng dụng không mặc nhiên nhận `ResponseEntity` khi status lỗi.
- **Request factory:** quyết định transport, timeout, hỗ trợ các method như PATCH và cách quản lý kết nối.

`RestTemplate` vẫn được sử dụng rộng rãi trong ứng dụng Spring hiện có. Với mã đồng bộ mới trên Spring Framework 6.1+, `RestClient` là API fluent hiện đại cần cân nhắc; `WebClient` phù hợp khi cần mô hình reactive/non-blocking. Không cần thay toàn bộ `RestTemplate` chỉ để dùng một method tiện ích, nhưng nên có hướng vận hành và nâng cấp rõ ràng.

## 2. Bản đồ chọn API tiện ích

| Phương thức | HTTP method | Giá trị trả về | Khi nên dùng |
| --- | --- | --- | --- |
| `getForObject(url, Type.class, ...)` | GET | `T` hoặc có thể `null` khi không có body | Chỉ cần nội dung phản hồi |
| `getForEntity(url, Type.class, ...)` | GET | `ResponseEntity<T>` | Cần **status, headers và body** |
| `postForObject(url, request, Type.class, ...)` | POST | `T` | POST trả kết quả cần đọc body, không cần metadata |
| `postForEntity(url, request, Type.class, ...)` | POST | `ResponseEntity<T>` | POST cần status `201`/`202`, `Location` hoặc headers |
| `postForLocation(url, request, ...)` | POST | `URI`, có thể `null` | Chỉ quan tâm `Location` của tài nguyên được tạo |
| `put(url, request, ...)` | PUT | `void` | PUT và không cần body/header phản hồi |
| `patchForObject(url, request, Type.class, ...)` | PATCH | `T` | Patch có body kết quả; **transport phải hỗ trợ PATCH** |
| `delete(url, ...)` | DELETE | `void` | Chỉ cần biết lệnh DELETE kết thúc không lỗi |
| `headForHeaders(url, ...)` | HEAD | `HttpHeaders` | Chỉ cần metadata, không nhận response body |
| `optionsForAllow(url, ...)` | OPTIONS | `Set<HttpMethod>` | Cần đọc các method từ header `Allow` |
| `exchange(...)` | Phương thức được chỉ định | `ResponseEntity<T>` | Cần request headers/body, HTTP method, kiểu response linh hoạt |
| `execute(...)` | Phương thức được chỉ định | Do `ResponseExtractor<T>` quyết định | Cần đọc stream/điều khiển I/O ở mức thấp |

**Lưu ý:** “method trả `void`” không có nghĩa server không được trả body, mà nghĩa là API tiện ích này **không trao body/headers cho caller**. Nếu cần ETag sau PUT hoặc thông tin sau DELETE, hãy dùng `exchange` thay vì `put`/`delete`.

### Quy tắc ngắn gọn

```mermaid
flowchart TD
    A["Cần gọi API với RestTemplate"] --> B{"Method và nhu cầu?"}
    B -->|GET chỉ cần DTO| C["getForObject"]
    B -->|GET cần status/header| D["getForEntity"]
    B -->|POST cần kết quả + status/header| E["postForEntity"]
    B -->|POST chỉ cần body| F["postForObject"]
    B -->|POST chỉ lấy Location| G["postForLocation"]
    B -->|PUT/DELETE không cần response metadata| H["put / delete"]
    B -->|HEAD / OPTIONS| I["headForHeaders / optionsForAllow"]
    B -->|Custom header, PATCH, generic type,<br/>conditional request, response metadata| J["exchange"]
    B -->|Streaming / control cấp thấp| K["execute"]
```

Sơ đồ là lựa chọn **API Java** sau khi đã biết method từ **hợp đồng HTTP của endpoint**. Không tự đổi POST thành PUT hoặc PATCH chỉ vì `RestTemplate` có một method tiện ích dễ gọi hơn.

## 3. `getForObject`: lấy body ngắn gọn

Giả sử đối tác cung cấp:

```http
GET /v1/orders/42 HTTP/1.1
Host: api.partner.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-v3"

{"id":"42","status":"PAID"}
```

Java có thể gọi:

```java
import org.springframework.web.client.RestTemplate;

RestTemplate restTemplate = new RestTemplate();
// Chỉ minh họa API; khi triển khai thật phải cấu hình timeout,
// request factory và quản lý RestTemplate theo vòng đời ứng dụng.

OrderDto order = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");
```

`RestTemplate` đưa `{id}` vào đường dẫn, thực thi GET và nhờ message converter tạo `OrderDto`. Trong ví dụ, `OrderDto` là DTO do ứng dụng tự định nghĩa. Cách viết này phù hợp khi:

- Endpoint chỉ có kết quả thành công cần map sang object.
- Không cần `ETag`, `Location`, `Retry-After`, `Cache-Control` hay status thành công cụ thể.
- Đã có quy tắc riêng cho **response không có body** hoặc DTO không hợp lệ.

### `getForObject` có thể trả `null`

`getForObject` không đảm bảo luôn trả một instance của `OrderDto`. Ví dụ status thành công nhưng body vắng mặt có thể khiến kết quả là `null`. Nếu hợp đồng `GET /orders/{id}` yêu cầu `200` + JSON object, **không được tự xem `null` là đơn hàng không tồn tại**. Một API có thể dùng `404` cho not-found; mặc định `RestTemplate` sẽ ném exception trước khi trả `null`.

```java
OrderDto order = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

if (order == null) {
    throw new IllegalStateException(
        "Partner returned no order body on successful GET");
}
```

Kể cả khi object không null, ứng dụng vẫn cần validate field bắt buộc, kiểu giá trị, enum và ràng buộc nghiệp vụ. JSON `{}` có thể được deserialize thành object với field null; việc parse thành công **không chứng minh hợp đồng response đúng**.

### `getForObject` không trả headers/status

Khi cần ETag để cập nhật có điều kiện hoặc cần `Cache-Control`, dùng `getForEntity` thay vì cố suy ra thông tin từ DTO.

## 4. `getForEntity`: lấy cả status, header và body

`getForEntity` trả `ResponseEntity<T>`, có ba thành phần:

```text
ResponseEntity<OrderDto>
  ├── getStatusCode()   → HttpStatusCode
  ├── getHeaders()      → HttpHeaders
  └── getBody()         → OrderDto hoặc null
```

Ví dụ:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;
import org.springframework.web.client.RestTemplate;

ResponseEntity<OrderDto> response = restTemplate.getForEntity(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

int status = response.getStatusCode().value();
HttpHeaders headers = response.getHeaders();
String etag = headers.getETag();  // Ví dụ: "\"order-v3\""
OrderDto order = response.getBody();

if (status == 200 && order == null) {
    throw new IllegalStateException("200 OK without required OrderDto");
}
```

**Khi nào cần metadata?**

- `ETag` hoặc `Last-Modified` để đọc có điều kiện và chống ghi đè cập nhật.
- `Cache-Control`, `Expires` để tham gia chiến lược cache.
- `Content-Type` khi hợp đồng có nhiều media type.
- Một số status `2xx` có ý nghĩa khác nhau, ví dụ `200` (đã có nội dung), `202` (đã tiếp nhận), `204` (không content).

**Lưu ý về status lỗi:** với `ResponseErrorHandler` mặc định, `getForEntity` thường **ném exception cho `4xx`/`5xx`**, chứ không trả `ResponseEntity<OrderDto>` chứa `404` hay `503`. Muốn xử lý lỗi có status, hãy bắt exception, hoặc dùng một chiến lược error handler có chủ đích.

### Không phải mọi GET thành công đều phải có body

Ví dụ GET có thể được server trả `204 No Content` theo hợp đồng riêng. Khi đó `ResponseEntity` chứa status và headers nhưng `getBody()` là `null`. Đây không phải lỗi JSON nếu endpoint chấp nhận `204`; ngược lại, `200` không body có thể là vi phạm nếu API yêu cầu JSON.

Với conditional GET `If-None-Match`, server có thể trả `304 Not Modified`; `304` không có body. Đây là vấn đề sử dụng cache và status riêng, không nên cố deserialize như một DTO mới. Để gửi header điều kiện và quyết định cách xử lý status, `exchange` thường phù hợp hơn các method GET tiện ích.

## 5. `postForEntity`: tạo tài nguyên hoặc gửi lệnh và giữ metadata

Một POST có thể tạo đơn hàng, gửi nghiệp vụ hoặc khởi chạy tác vụ. Giả sử API quy định:

```http
POST /v1/orders HTTP/1.1
Host: api.partner.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-create-intent-42

{"customerId":"c-7","items":[{"sku":"SKU-1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":"42","status":"NEW"}
```

### 5.1. Gửi body trực tiếp

```java
import org.springframework.http.ResponseEntity;

CreateOrderRequest payload = new CreateOrderRequest(
    "c-7", /* items từ nghiệp vụ */ items);

ResponseEntity<OrderDto> created = restTemplate.postForEntity(
    "https://api.partner.example/v1/orders",
    payload,
    OrderDto.class);

int status = created.getStatusCode().value();
OrderDto result = created.getBody();
java.net.URI location = created.getHeaders().getLocation();
```

`CreateOrderRequest` và `OrderDto` là DTO của ứng dụng. `RestTemplate` dùng message converter để serialize `payload` sang request body dựa trên cấu hình/converter. Với ứng dụng cần chắc chắn JSON, nên chủ động đặt `Content-Type` và `Accept` thay vì dựa vào lựa chọn ngầm.

### 5.2. Dùng `HttpEntity` để gắn headers và request body

`HttpEntity<T>` giữ **request headers + request body**:

```java
import java.util.UUID;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders requestHeaders = new HttpHeaders();
requestHeaders.setContentType(MediaType.APPLICATION_JSON);
requestHeaders.setAccept(
    java.util.List.of(MediaType.APPLICATION_JSON));
requestHeaders.setBearerAuth(accessToken);
requestHeaders.set("Idempotency-Key", businessIntentKey);

HttpEntity<CreateOrderRequest> requestEntity =
    new HttpEntity<>(payload, requestHeaders);

ResponseEntity<OrderDto> response = restTemplate.postForEntity(
    "https://api.partner.example/v1/orders",
    requestEntity,
    OrderDto.class);

if (response.getStatusCode().value() == 201) {
    java.net.URI location = response.getHeaders().getLocation();
    // Lưu order ID và Location theo hợp đồng.
}
```

`accessToken` và `businessIntentKey` phải được cấp bởi hệ thống quản lý thông tin xác thực/ý định nghiệp vụ, **không hardcode**. `Idempotency-Key` là ví dụ header của một hợp đồng đối tác; nó **không phải cơ chế idempotency mặc định của HTTP hay RestTemplate**. Server phải triển khai và tài liệu hóa cách chống xử lý trùng.

### 5.3. Ba biến thể POST tiện ích

| API | Kết quả | Khi nào chọn |
| --- | --- | --- |
| `postForObject(..., ResponseType.class)` | Object body | POST chỉ cần kết quả dữ liệu; chấp nhận không có metadata |
| `postForEntity(..., ResponseType.class)` | `ResponseEntity<ResponseType>` | Cần status, headers, `Location` và body |
| `postForLocation(..., request)` | `URI` hoặc `null` | Chỉ cần giá trị `Location`, không cần body/status chi tiết |

Ví dụ:

```java
OrderDto bodyOnly = restTemplate.postForObject(
    "https://api.partner.example/v1/orders",
    requestEntity,
    OrderDto.class);

java.net.URI locationOnly = restTemplate.postForLocation(
    "https://api.partner.example/v1/orders",
    requestEntity);
```

**Không** dùng `postForLocation` nếu endpoint không đảm bảo `Location` hoặc nghiệp vụ cần phân biệt `201` và `202`. `postForEntity` là lựa chọn rõ ràng hơn khi kết quả tạo tài nguyên có nhiều trạng thái.

### 5.4. POST với timeout: body có thể gửi lại không đồng nghĩa retry an toàn

Nếu `POST /orders` được xử lý ở server nhưng response bị mất, `RestTemplate` có thể báo lỗi I/O. Client **không biết chắc đơn đã tạo hay chưa**. Retry chỉ khi API hỗ trợ idempotency key, đối soát theo mã ý định hoặc một bảo đảm nghiệp vụ tương đương; body replayable không tự chống trùng.

```mermaid
sequenceDiagram
    participant C as RestTemplate client
    participant S as Order API
    C->>S: POST /orders + Idempotency-Key K
    S->>S: Tạo đơn hàng 42
    S--xC: Response 201 bị mất
    Note over C: Có lỗi I/O,<br/>nhưng đơn hàng có thể đã tồn tại
    C->>S: Tra cứu theo key hoặc ID nghiệp vụ
    S-->>C: Đơn hàng 42 đã được tạo
```

Nếu nhà cung cấp cho phép gửi lại cùng key và payload, client có thể retry **trong giới hạn** theo đặc tả; nếu không, phải xử lý trạng thái chưa xác định thay vì tạo yêu cầu mới với key khác.

## 6. `put`, `delete` và `patchForObject`

### 6.1. `put`: request PUT, bỏ metadata phản hồi

```java
// replacement là DTO biểu diễn đầy đủ do tầng nghiệp vụ chuẩn bị.
UpdateProfileRequest replacement = profileStateFromBusiness;

restTemplate.put(
    "https://api.partner.example/v1/profiles/{id}",
    replacement,
    "42");
```

`put` trả `void`. Điều này hữu ích nếu chỉ cần biết request đã hoàn tất mà không cần response. Nhưng nếu phải gửi `If-Match` hoặc lấy ETag mới, dùng `exchange`.

**Ngữ nghĩa:** PUT biểu thị yêu cầu tạo/thay thế trạng thái tại URI, thường không phải “sửa một field”. Field bị bỏ qua có thể bị xóa/đưa về mặc định theo API contract. PUT idempotent theo HTTP về **tác dụng dự kiến**, nhưng vẫn có rủi ro lost update khi các client gửi những phiên bản khác nhau.

### 6.2. `delete`: không trả body hay status cho caller

```java
restTemplate.delete(
    "https://api.partner.example/v1/draft-orders/{id}",
    "42");
```

DELETE theo ngữ nghĩa HTTP là idempotent, nhưng một lần xóa thành công có thể trả `204`, lần xóa sau trả `404`. `RestTemplate` mặc định sẽ ném exception cho `404`; việc ứng dụng có chấp nhận “đã vắng mặt” như trạng thái hoàn tất hay không phải do **hợp đồng nghiệp vụ**, không phải giả định từ việc `delete` trả `void`.

### 6.3. `patchForObject` và vấn đề request factory

`patchForObject` giúp gửi PATCH và đọc body phản hồi:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpEntity;
import org.springframework.http.MediaType;

HttpHeaders patchHeaders = new HttpHeaders();
patchHeaders.setContentType(
    MediaType.parseMediaType("application/merge-patch+json"));

HttpEntity<String> patch = new HttpEntity<>(
    "{\"note\":\"urgent\"}", patchHeaders);

OrderDto patched = restTemplate.patchForObject(
    "https://api.partner.example/v1/orders/{id}",
    patch,
    OrderDto.class,
    "42");
```

**Quan trọng:** `SimpleClientHttpRequestFactory` dựa trên `HttpURLConnection` ở những môi trường JDK phổ biến và có thể **không hỗ trợ PATCH**, dẫn tới lỗi như `ProtocolException: Invalid HTTP method: PATCH`. Nếu cần PATCH với `RestTemplate`, dùng `ClientHttpRequestFactory` hỗ trợ method đó, ví dụ `HttpComponentsClientHttpRequestFactory` với phiên bản Apache HttpClient tương thích, và xác nhận dependency/transport trong runtime.

PATCH không mặc định idempotent; kiểu patch document (JSON Patch hay JSON Merge Patch) và cách retry phải theo hợp đồng. Với endpoint trả `204 No Content`, `patchForObject` có thể cho `null`; khi cần status/headers hoặc `If-Match`, dùng `exchange`.

## 7. `headForHeaders` và `optionsForAllow`

### HEAD: đọc metadata mà không tải response body

```java
import org.springframework.http.HttpHeaders;

HttpHeaders headers = restTemplate.headForHeaders(
    "https://api.partner.example/v1/files/{name}",
    "report.pdf");

long length = headers.getContentLength();
String etag = headers.getETag();
org.springframework.http.MediaType type = headers.getContentType();
```

`HEAD` không có response body. `Content-Length` của HEAD, nếu được trả, có thể mô tả body của GET tương ứng; không phải bytes đã tải. `getContentLength()` có thể trả `-1` khi header thiếu, nên đừng hiểu số âm này là kích thước tài nguyên.

Không phải API nào cũng hỗ trợ HEAD. Nếu gặp `405 Method Not Allowed`, đọc hợp đồng endpoint; không tự giả định HEAD sẽ hoạt động trên mọi route có GET.

### OPTIONS: đọc các phương thức được công bố

```java
import java.util.Set;
import org.springframework.http.HttpMethod;

Set<HttpMethod> allowed = restTemplate.optionsForAllow(
    "https://api.partner.example/v1/orders/{id}",
    "42");

boolean mayPatch = allowed.contains(HttpMethod.PATCH);
```

Kết quả dựa trên header `Allow` do server trả. Nó có thể hữu ích trong công cụ khám phá API, nhưng không thay thế kiểm tra quyền, phiên bản API và hợp đồng nghiệp vụ. Việc method được nêu trong `Allow` **không chứng minh** người dùng hiện tại được phép thực hiện nó hoặc request body nào sẽ được chấp nhận.

## 8. `exchange`: khi method tiện ích chưa đủ

`exchange` là công cụ quan trọng khi cần đồng thời:

- Gửi `Authorization`, `If-Match`, `If-None-Match`, header correlation và custom media type.
- Dùng PUT/PATCH/DELETE và vẫn nhận `ResponseEntity`.
- Lấy response kiểu generic như `List<OrderDto>`.
- Chọn method/URI/request body rõ ràng, thay vì phụ thuộc API tiện ích.

### 8.1. Conditional PUT với ETag

```java
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setIfMatch("\"profile-v3\"");
headers.setBearerAuth(accessToken);

HttpEntity<UpdateProfileRequest> entity =
    new HttpEntity<>(replacement, headers);

ResponseEntity<Void> updated = restTemplate.exchange(
    "https://api.partner.example/v1/profiles/{id}",
    HttpMethod.PUT,
    entity,
    Void.class,
    "42");

int status = updated.getStatusCode().value(); // Ví dụ 204.
String nextEtag = updated.getHeaders().getETag();
```

Nếu server đã có phiên bản mới, `If-Match` với ETag cũ có thể dẫn tới `412 Precondition Failed`. Mặc định `RestTemplate` ném `HttpClientErrorException`, không trả bình thường một `ResponseEntity<Void>` chứa `412`. Client phải đọc lại trạng thái, giải quyết xung đột thay vì tắt điều kiện và retry để “thành công”.

### 8.2. Response generic dùng `ParameterizedTypeReference`

Không thể dùng `List<OrderDto>.class` vì Java type erasure. Với API trả JSON array:

```java
import java.util.List;
import org.springframework.core.ParameterizedTypeReference;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpMethod;
import org.springframework.http.ResponseEntity;

ParameterizedTypeReference<List<OrderDto>> listType =
    new ParameterizedTypeReference<List<OrderDto>>() {};

ResponseEntity<List<OrderDto>> response = restTemplate.exchange(
    "https://api.partner.example/v1/orders?status=PAID",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    listType);

List<OrderDto> orders = response.getBody();
```

Khác với `OrderDto[].class`, `ParameterizedTypeReference` giữ đủ thông tin kiểu generic cho message converter. Cả hai có thể dùng tùy hợp đồng; không assume response body luôn non-null hoặc luôn là array hợp lệ.

### 8.3. Conditional GET

```java
HttpHeaders conditionalHeaders = new HttpHeaders();
conditionalHeaders.setIfNoneMatch("\"order-v3\"");

ResponseEntity<OrderDto> response = restTemplate.exchange(
    "https://api.partner.example/v1/orders/{id}",
    HttpMethod.GET,
    new HttpEntity<Void>(conditionalHeaders),
    OrderDto.class,
    "42");
```

Nếu server trả `304 Not Modified`, response không có body. Phải có bản cache phù hợp để tái sử dụng; không thể biến `304` thành một `OrderDto` mới từ body rỗng. Việc `304` được trả qua error handler hoặc xử lý nội bộ phải kiểm chứng theo cấu hình Spring/transport của ứng dụng.

## 9. URI template, path variable và query parameter

RestTemplate hỗ trợ các biến URI:

```java
// Varargs: thế biến theo vị trí.
OrderDto first = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    "42");

// Map: thế biến theo tên.
OrderDto second = restTemplate.getForObject(
    "https://api.partner.example/v1/orders/{id}",
    OrderDto.class,
    java.util.Map.of("id", "42"));
```

**Đừng nối** dữ liệu người dùng trực tiếp vào URL hoặc tự encode trước rồi lại đưa qua template, vì có nguy cơ query injection, sai escaping hoặc double encoding. Nếu API có tham số lặp, hãy bảo toàn tất cả giá trị cùng tên thay vì ép về `Map<String, String>`.

Ví dụ dùng `UriComponentsBuilder` để có một `URI` đã encode:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.web.util.UriComponentsBuilder;

URI uri = UriComponentsBuilder
    .fromUriString("https://api.partner.example")
    .path("/v1/orders")
    .queryParam("status", "PAID", "SHIPPED")
    .queryParam("q", "{term}")
    .encode()
    .buildAndExpand(Map.of("term", "C++ & Java"))
    .toUri();

ResponseEntity<OrderDto[]> result =
    restTemplate.getForEntity(uri, OrderDto[].class);
```

Ở đây, `encode()` trên builder và mở rộng URI variable giúp mã hóa giá trị `term` theo cấu hình Spring; dấu `+` thật cần được encode phù hợp để server không nhầm thành khoảng trắng khi dùng form-style query parser. Việc truyền **đối tượng `URI`** giúp RestTemplate dùng URI đã được dựng, thay vì xử lý lại một URL String theo URI template.

Hai dạng query:

```text
?status=PAID&status=SHIPPED
?status=PAID,SHIPPED
```

**Không mặc nhiên tương đương**. Serialization của danh sách (tên lặp hay dấu phẩy), tham số rỗng, `null`, sort order và giá trị vắng mặt phải theo API contract; kiểm thử raw URI được gửi tới HTTP stub.

## 10. Exception và `ResponseErrorHandler` mặc định

`RestTemplate` xử lý response status qua `ResponseErrorHandler`. Thông thường `DefaultResponseErrorHandler` xem `4xx` và `5xx` là lỗi, ném exception trước khi phương thức tiện ích trả kết quả bình thường.

| Quan sát | Exception thường gặp | Cách xử lý |
| --- | --- | --- |
| `404 Not Found` | `HttpClientErrorException.NotFound` hoặc superclass `HttpClientErrorException` | Map thành not-found nếu hợp đồng quy định |
| `400`, `401`, `403`, `409`, `412`, `429` | `HttpClientErrorException` và các subtype khi phù hợp | Dùng status/headers, phân biệt đầu vào, quyền, xung đột, quota |
| `500`, `502`, `503`, `504` | `HttpServerErrorException` | Phân loại downstream lỗi tạm thời, retry có điều kiện |
| DNS, connect reset, TLS, read timeout | `ResourceAccessException` (thường bọc `IOException`) | Không có HTTP status đáng tin cậy nếu không nhận response hoàn chỉnh |
| Không có converter phù hợp, JSON/body không đọc được | `RestClientException` và các subtype | Phân biệt sai content type, parse hoặc schema với lỗi HTTP |
| Response thành công nhưng body rỗng | Có thể **không ném** và trả `null` | Validate theo hợp đồng endpoint |

### Ví dụ giữ status của lỗi HTTP

```java
import org.springframework.http.HttpHeaders;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;

try {
    ResponseEntity<OrderDto> response = restTemplate.getForEntity(
        "https://api.partner.example/v1/orders/{id}",
        OrderDto.class,
        "42");
    // Validate success status và body.
} catch (HttpStatusCodeException ex) {
    int httpStatus = ex.getStatusCode().value();
    HttpHeaders responseHeaders = ex.getResponseHeaders();
    String responseBody = ex.getResponseBodyAsString();
    // Giữ status/header để phân loại. Không log nguyên body lỗi.
} catch (ResourceAccessException ex) {
    // Transport/TLS/timeout. Không tự gán HTTP 503 cho I/O exception.
} catch (RestClientException ex) {
    // Conversion, request preparation hoặc lỗi RestTemplate khác.
}
```

`HttpStatusCodeException` chứa status, response headers và có thể chứa body lỗi; nhưng error body có thể rỗng, HTML hoặc JSON không hợp lệ. Với ứng dụng lớn, chuẩn hóa một mô hình lỗi gồm **HTTP error**, **transport failure**, **invalid remote response** và **business error**, giữ nguyên nguyên nhân gốc.

### Có nên thay `ResponseErrorHandler` để nhận mọi status?

Có thể, nhưng phải làm có chủ đích. Một error handler **không xem `404`/`503` là lỗi** sẽ làm `getForObject`/`getForEntity` cố parse response lỗi bằng kiểu DTO thành công; có thể dẫn tới null hoặc lỗi converter rất khó hiểu. Nếu cần xử lý mọi status thủ công, thiết kế một adapter dùng `exchange`/`execute` hoặc error handler riêng với DTO lỗi được định nghĩa rõ, kèm test cụ thể.

**Không thay đổi error handler toàn cục trên một RestTemplate dùng chung chỉ để phục vụ một endpoint** nếu các adapter khác đang dựa vào exception mặc định.

## 11. Cấu hình RestTemplate cho HTTP client tin cậy

### 11.1. Timeout và request factory

`RestTemplate` được tạo bằng constructor mặc định có request factory theo cấu hình/framework. Không nên dựa vào timeout mặc định của môi trường; hãy đặt chúng theo SLO và xác minh request factory đang dùng.

Ví dụ với `SimpleClientHttpRequestFactory`:

```java
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

SimpleClientHttpRequestFactory requestFactory =
    new SimpleClientHttpRequestFactory();
requestFactory.setConnectTimeout(2_000); // milliseconds
requestFactory.setReadTimeout(5_000);    // milliseconds

RestTemplate restTemplate = new RestTemplate(requestFactory);
```

Đoạn mã có ý nghĩa **connect timeout** và **read timeout** của transport. Đây không phải một deadline tổng cho toàn bộ công việc tích hợp, gồm retry/backoff và xử lý nghiệp vụ. Nếu cần connection pooling, kiểm soát tài nguyên, PATCH, proxy hoặc TLS nâng cao, dùng request factory phù hợp, ví dụ `HttpComponentsClientHttpRequestFactory` với dependency tương thích; cần cấu hình connection pool và timeout ở transport thực sự được dùng.

**Cẩn thận với version:** API cấu hình timeout của request factory có thể thay đổi giữa các phiên bản Spring và Apache HttpClient. Đừng sao chép cấu hình pool từ thư viện khác mà không kiểm tra version và cách request factory áp dụng.

### 11.2. Tái sử dụng bean và cấu hình converter

Một `RestTemplate` đã cấu hình thường được tạo **một lần**, đưa vào adapter qua dependency injection và tái sử dụng. Cấu hình interceptor, message converter, error handler và request factory **trước khi** có các request chạy đồng thời; tránh sửa cấu hình của instance dùng chung trong lúc đang hoạt động.

Một số converter quan trọng:

- JSON: `MappingJackson2HttpMessageConverter` khi Jackson được cấu hình.
- String/text: `StringHttpMessageConverter`.
- Binary/byte array: `ByteArrayHttpMessageConverter`.
- Form data: `FormHttpMessageConverter` hoặc converter tương ứng tùy cấu hình.

Converter chọn cách xử lý dựa vào class và media type. Việc có Jackson không thay thế validation schema; `200` JSON `{}` vẫn có thể thiếu field bắt buộc. `Content-Type: text/html` từ gateway không nên được cưỡng ép parse thành `OrderDto`.

### 11.3. Interceptor, xác thực và quan sát

`ClientHttpRequestInterceptor` có thể bổ sung header, trace ID và đo latency. Không log nguyên `Authorization`, cookie, query nhạy cảm hay body giao dịch. Nếu interceptor đọc hết response body để log, nó có thể làm tiêu thụ stream trước message converter; việc buffering và quản lý memory cần được thiết kế cẩn thận.

HTTPS/TLS do request factory và HTTP transport thực thi; bảo đảm truststore/certificate server, hostname validation và mTLS nếu đối tác yêu cầu. Đừng tắt xác thực chứng chỉ chỉ để tránh lỗi `SSLHandshakeException`; đó là lỗi cấu hình hoặc môi trường cần điều tra.

## 12. Quy tắc xử lý response rỗng, Content-Type sai và JSON hỏng

Vì các method tiện ích tự decode body, adapter cần chủ động phân biệt:

| Response | Với RestTemplate | Quy tắc nghiệp vụ |
| --- | --- | --- |
| `GET 200` + object JSON hợp lệ | `getForObject` trả DTO | Validate các field nghiệp vụ |
| `GET 200` + body rỗng | Có thể trả `null` | Nếu contract yêu cầu DTO: **invalid remote response** |
| `GET 200` + JSON `null` | Có thể ra `null` hoặc kết quả converter tương ứng | Phân biệt với no-content theo hợp đồng |
| `GET 200` + `Content-Type: text/html` | Có thể không có converter phù hợp | Điều tra route, proxy, auth, không parse HTML như DTO |
| `GET 200` + JSON sai cú pháp | Exception decode/conversion | Phân loại **response không hợp lệ**, không retry vô hạn |
| `GET 404` + JSON lỗi hoặc body rỗng | Default handler ném HTTP exception | Giữ status; map not-found nếu có hợp đồng |
| `POST 201` + `Location`, body tùy chọn | `postForEntity` cung cấp status/header | Không tự bắt buộc có DTO khi API chỉ hứa Location |
| `PUT/PATCH/DELETE 204` | Thành công không content | Không parse body, lưu ETag/metadata bằng `exchange` nếu cần |
| `GET 503` + HTML gateway | HTTP server error exception | Giữ `503`, cân nhắc retry theo contract và deadline |
| Lỗi DNS/TLS/timeout | `ResourceAccessException` | Không có status HTTP đáng tin cậy; xử lý transport riêng |

Khi muốn phân biệt byte thật nhận được thay vì để converter quyết định, có thể gọi `getForEntity(..., byte[].class)` rồi kiểm tra status, `Content-Type`, dung lượng và parser thủ công. Tuy nhiên, `byte[]` sẽ **buffer toàn bộ body**; giới hạn kích thước và dùng streaming nếu endpoint có khả năng trả file lớn.

## 13. Tối ưu kiểu DTO và kiểm soát response

### 13.1. DTO rõ ràng, xử lý field bắt buộc

```java
public class OrderDto {
    public String id;
    public String status;
    // Có thể bổ sung constructor/getter/validation theo ứng dụng.
}
```

Nếu server trả `{"id":null,"status":"PAID"}`, Jackson có thể map thành `OrderDto` không null. Vì thế nên có validation rõ: `id` không rỗng, `status` thuộc enum hợp lệ, các giá trị số hoặc ngày giờ đúng ràng buộc. Dùng Bean Validation/Jakarta Validation khi phù hợp, nhưng việc RestTemplate deserialize response **không tự bảo đảm đã chạy validation nghiệp vụ**.

### 13.2. Khi response quá lớn

`getForObject(..., String.class)`, `getForObject(..., byte[].class)` hoặc DTO list lớn có thể khiến toàn bộ response nằm trong bộ nhớ. Với download/stream lớn, `RestTemplate.execute(...)` và một `ResponseExtractor` có thể đọc response stream **bên trong callback** để ghi vào đích được quản lý.

Không trả nguyên `InputStream` từ `ResponseExtractor` rồi đọc sau khi `execute` đã kết thúc: response có thể đã bị đóng. Đọc/ghi trong phạm vi extractor, đóng stream/tài nguyên theo contract và kiểm soát giới hạn kích thước.

Ví dụ sơ đồ:

```text
RestTemplate.execute(...)
  -> ResponseExtractor
       -> kiểm tra status + headers
       -> đọc stream theo khối
       -> ghi vào file tạm an toàn
       -> xác nhận checksum/size nếu API hỗ trợ
  -> đóng response và hoàn tất extractor
```

## 14. Kiểm thử bằng `MockRestServiceServer`

Spring `MockRestServiceServer` kiểm tra request và mô phỏng response của một `RestTemplate`. Nó phù hợp để xác nhận method, path, header, body, chuyển đổi JSON, và hành vi mặc định với HTTP status lỗi **không cần gọi mạng thật**.

### 14.1. JUnit 5: `getForEntity` nhận status, headers và body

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
import org.springframework.web.client.RestTemplate;

class RestTemplateConvenienceMethodsTest {
    public static class OrderDto {
        public String id;
        public String status;
    }

    @Test
    void getForEntityPreservesHeadersStatusAndBody() {
        RestTemplate client = new RestTemplate();
        MockRestServiceServer server =
            MockRestServiceServer.createServer(client);

        server.expect(requestTo(
                "https://api.partner.example/v1/orders/42"))
            .andExpect(method(HttpMethod.GET))
            .andRespond(withSuccess(
                "{\"id\":\"42\",\"status\":\"PAID\"}",
                MediaType.APPLICATION_JSON)
                .header("ETag", "\"order-v3\""));

        ResponseEntity<OrderDto> response = client.getForEntity(
            "https://api.partner.example/v1/orders/{id}",
            OrderDto.class,
            "42");

        assertEquals(200, response.getStatusCode().value());
        assertEquals("\"order-v3\"", response.getHeaders().getETag());
        assertNotNull(response.getBody());
        assertEquals("42", response.getBody().id);
        assertEquals("PAID", response.getBody().status);
        server.verify();
    }
}
```

Ví dụ cần `spring-test`, JUnit 5 và JSON message converter (thường Jackson) tương ứng trên test classpath. `MockRestServiceServer` xác minh **hợp đồng ở phía RestTemplate** nhưng không kiểm tra DNS/TLS, proxy, connection pooling hoặc timeout trên mạng thật. Với các trường hợp đó, dùng HTTP stub chạy loopback hoặc môi trường staging có transport thực.

### 14.2. Ma trận test nên có

| Case | API tiện ích | Kỳ vọng |
| --- | --- | --- |
| GET `200` + JSON object | `getForObject` | DTO được parse, validation đạt |
| GET `200` + `ETag` | `getForEntity` | Đọc được status, header và body |
| GET `200` + body rỗng | `getForObject`/`getForEntity` | Adapter không chấp nhận `null` nếu contract yêu cầu object |
| GET `404` | `getForEntity` | Default handler ném `HttpClientErrorException` có status `404` |
| GET `503` + HTML | `getForEntity` | Giữ `503`, không cố parse HTML thành DTO thành công |
| POST `201` + `Location` | `postForEntity` | Đọc status/Location/DTO; nhận đúng JSON request |
| POST `202` không body | `postForEntity` | Phân biệt đã tiếp nhận với đã hoàn tất nghiệp vụ |
| PUT `204` + ETag | `exchange` | Đọc ETag mới dù body rỗng |
| DELETE `404` khi đã xóa | `delete` | Phân loại theo hợp đồng; không giả định `void` đồng nghĩa luôn thành công |
| HEAD trả metadata | `headForHeaders` | Không mong đợi response body |
| OPTIONS trả `Allow` | `optionsForAllow` | Parse đúng tập method được công bố |
| PATCH qua request factory hỗ trợ | `patchForObject` | Method PATCH thực sự được gửi, media type chính xác |
| PATCH qua factory không hỗ trợ | `patchForObject` | Lỗi transport rõ ràng; không tự đổi sang POST |
| GET có query lặp + ký tự `+` | `getForEntity(URI, ...)` | Raw URI giữ đủ parameter và encode đúng |
| JSON sai cú pháp/schema | GET/POST | Phân loại invalid remote response, không nuốt lỗi thành null |
| DNS/TLS/connection reset/timeout | Bất kỳ method | Phân biệt I/O với HTTP status; retry theo idempotency |
| Gọi đồng thời/response lớn | GET/POST | Không rò kết nối, timeout và bộ nhớ có giới hạn |

### 14.3. Phân biệt kiểm thử method Java với kiểm thử kết nối thật

`MockRestServiceServer` thay thế phần xử lý request/response ở phía test, rất tốt để xác minh converter và error handler. Để kiểm chứng thực tế `SimpleClientHttpRequestFactory` so với `HttpComponentsClientHttpRequestFactory`, hoặc kiểm tra timeout, keep-alive, PATCH, TLS, proxy và reset giữa body, cần một stub HTTP/HTTPS **thật** cùng request factory triển khai. Test chạy thành công với mock server không đủ chứng minh request factory trong production hỗ trợ tất cả hành vi transport.

## 15. Lỗi phổ biến khi dùng các phương thức tiện ích

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng `getForObject` rồi cần ETag | Không còn response metadata | Chuyển sang `getForEntity` hoặc `exchange` |
| Xem `getForObject == null` là `404` | Che giấu `200` body rỗng trái hợp đồng | Kiểm tra contract và phân loại response |
| Cho rằng `getForEntity` trả object chứa `404` | Bỏ qua error handler mặc định | Bắt `HttpStatusCodeException` hoặc xử lý có chủ đích |
| Gửi POST body mà không kiểm tra `Content-Type` | Server hiểu sai định dạng | Gắn `HttpEntity` và media type |
| Retry POST sau timeout vì có JSON để gửi lại | Tạo đơn/thanh toán trùng | Idempotency key/đối soát |
| Dùng `put` nhưng cần header ETag | Mất metadata cần thiết | Dùng `exchange` |
| Dùng `patchForObject` trên transport không hỗ trợ | `ProtocolException` hoặc lỗi request | Dùng factory hỗ trợ PATCH |
| Xử lý `204` bằng JSON parser bắt buộc | Báo lỗi sai trên response đúng | Dùng `Void.class` hoặc xử lý không body |
| Nối URL bằng input thô, encode nhiều lần | Sai query, có thể biến dữ liệu thành tham số khác | URI builder + template variables |
| Parse response `List<OrderDto>` bằng `List.class` | Mất generic element type | `ParameterizedTypeReference` |
| Cấu hình timeout mà không xác nhận factory | Timeout không đúng kỳ vọng | Kiểm thử với transport thật |
| Log response body/token khi bắt exception | Rò dữ liệu đối tác/người dùng | Chỉ log metadata + correlation ID |

## 16. Bài tập áp dụng

Một ứng dụng giao vận tích hợp với ba endpoint:

1. `GET /shipments/42` trả `200` cùng `ShipmentDto`, `ETag` và `Last-Modified`.
2. `POST /shipments` tạo vận đơn, có thể trả `201 Created` + `Location` hoặc `202 Accepted` khi xử lý nền.
3. `DELETE /draft-shipments/42` thường trả `204`; đôi lúc `404` vì vận đơn nháp đã bị xóa trước.

**Câu hỏi 1:** Chọn `getForObject` hay `getForEntity` cho endpoint (1)?

**Trả lời:** `getForEntity` vì cần lưu ETag/Last-Modified cùng DTO để cập nhật có điều kiện hoặc quản lý cache.

**Câu hỏi 2:** Vì sao endpoint (2) nên dùng `postForEntity` hơn `postForLocation`?

**Trả lời:** Cần phân biệt `201` với `202` và có thể cần body kết quả, không chỉ Location.

**Câu hỏi 3:** Nếu POST timeout sau khi server có thể đã tạo vận đơn, gọi lại ngay được không?

**Trả lời:** Chỉ khi hợp đồng hỗ trợ cơ chế idempotency/deduplication hoặc đã có cách xác định kết quả lần đầu. Nếu không, trạng thái nghiệp vụ chưa xác định và cần đối soát.

**Câu hỏi 4:** Có nên biến mọi `HttpClientErrorException.NotFound` của DELETE thành thành công?

**Trả lời:** Chỉ khi hợp đồng endpoint quy định trạng thái “không còn tài nguyên” là kết quả chấp nhận được. Một số `404` là do sai URI, token/quyền hoặc định danh không hợp lệ và cần xử lý khác.

**Câu hỏi 5:** Nếu GET `200` nhưng body rỗng, `getForObject` trả `null`, có thể tạo `new ShipmentDto()` không?

**Trả lời:** Không, nếu hợp đồng yêu cầu JSON object. Đó là phản hồi vi phạm hợp đồng và cần phân loại lỗi rõ.

**Câu hỏi 6:** Nếu cần gửi `PATCH` kèm `If-Match`, trả `204` nhưng vẫn lấy ETag mới, dùng gì?

**Trả lời:** `exchange(HttpMethod.PATCH, HttpEntity, Void.class)` với request factory thực sự hỗ trợ PATCH; nhận status/headers qua `ResponseEntity<Void>`.

## 17. Checklist khi dùng RestTemplate trong tích hợp dịch vụ

- [ ] Chọn method HTTP theo hợp đồng, sau đó chọn `getForObject`/`getForEntity`/`postForEntity`/`exchange` phù hợp nhu cầu metadata.
- [ ] Hiểu rằng `getForObject` và `postForObject` có thể trả `null`; validate body theo status và contract.
- [ ] Dùng `getForEntity`/`postForEntity` khi cần status, headers, ETag, Location hoặc các thành công khác nhau.
- [ ] Dùng `HttpEntity`/`HttpHeaders` cho Authorization, Accept, Content-Type và Idempotency-Key.
- [ ] Với PUT/PATCH/DELETE cần conditional header hoặc response metadata, dùng `exchange`.
- [ ] Xác nhận request factory hỗ trợ PATCH và các timeout/connection pooling mong muốn.
- [ ] Phân biệt `HttpStatusCodeException`, `ResourceAccessException` và lỗi decode/schema; không bịa HTTP status cho lỗi mạng.
- [ ] Không retry thao tác POST có side effect khi không có idempotency/đối soát; không retry vô hạn vì `503`.
- [ ] Dùng URI template/URI builder, encode dữ liệu đúng một lần và kiểm thử repeated query parameters.
- [ ] Với JSON array/generic, dùng `ParameterizedTypeReference` hoặc array DTO hợp lệ.
- [ ] Dùng một `RestTemplate` cấu hình ổn định và được tái sử dụng; kiểm soát timeout/deadline, giới hạn body và dữ liệu ghi log.
- [ ] Test status `200`/`201`/`202`/`204`/`404`/`409`/`412`/`429`/`503`, JSON hỏng, body rỗng và lỗi mạng với transport phù hợp.

**Ghi nhớ:** **`getForObject`** tối giản khi chỉ cần body; **`getForEntity`** giữ status/header/body; **`postForEntity`** đặc biệt hữu ích với kết quả tạo tài nguyên và `Location`; các tiện ích `put`, `delete`, `headForHeaders`, `optionsForAllow` giúp viết code ngắn khi không cần thêm metadata. Khi phải kiểm soát header, conditional request, response generic hoặc streaming, hãy chọn **`exchange`/`execute`**. Một adapter RestTemplate tin cậy luôn bảo toàn hợp đồng HTTP, phân loại lỗi chính xác và kiểm soát timeout, retry, kết nối cùng dữ liệu nhạy cảm.
