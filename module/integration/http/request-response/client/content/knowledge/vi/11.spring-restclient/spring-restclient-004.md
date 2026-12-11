# retrieve, body, toEntity và toBodilessEntity trong Spring RestClient

## 1. Bối cảnh và mục tiêu

Khi tích hợp một REST API, phần code nghiệp vụ thường cần một trong ba kết quả:

- **Dữ liệu** từ body: tải một sản phẩm, đọc chi tiết đơn hàng hoặc nhận danh sách.
- **Dữ liệu kèm metadata HTTP**: lấy cả status, ETag, Location, rate-limit headers hoặc thông tin cache.
- **Chỉ kết quả HTTP**: gọi DELETE, cập nhật tài nguyên không trả representation hoặc kiểm tra HEAD.

Spring `RestClient` có giao diện fluent để diễn đạt các yêu cầu này. Ba thao tác kết thúc `retrieve().body(...)`, `retrieve().toEntity(...)` và `retrieve().toBodilessEntity()` liên quan chặt chẽ nhưng **khác kiểu dữ liệu trả về và mục đích sử dụng**. Nếu chọn sai, client có thể bỏ lỡ status/headers, diễn giải body rỗng thành lỗi hoặc viết logic dư thừa.

Bài này thuộc chương **Spring RestClient** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, phục vụ mục tiêu thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ: từ URI, HTTP method, header và response đến xác thực, timeout, retry, quản lý kết nối, xử lý lỗi, quan sát và kiểm thử mạng bất thường. Các ví dụ dùng Java 17, Spring Framework 6.1+ và những API phổ biến trong Spring Boot 3.2+. Với dự án sử dụng phiên bản Spring khác, đối chiếu Javadoc đúng phiên bản trước khi sao chép code.

**Sau bài học**, bạn có thể:

1. Giải thích ý nghĩa `retrieve()` và lý do bắt buộc chọn một terminal operation.
2. Chọn đúng giữa `body`, `toEntity` và `toBodilessEntity` theo hợp đồng API.
3. Xử lý DTO, generic collection, response 201/202/204, HTTP headers và body rỗng.
4. Phân biệt lỗi HTTP status với lỗi deserialize/body và lỗi transport.
5. Thiết kế status handler, timeout, telemetry và test phù hợp cho từng kiểu kết quả.

## 2. RestClient là HTTP client đồng bộ với fluent API

`RestClient` là abstraction HTTP **đồng bộ** trong Spring Framework; request được thực hiện qua một `ClientHttpRequestFactory` và HTTP transport tương ứng. Giao diện fluent giúp code thể hiện rõ HTTP method, URI, header, body và cách đọc response.

Ví dụ khởi tạo một client dùng lại:

```java
RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();
```

Một GET cơ bản:

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);
```

Một số khái niệm:

| Thành phần | Vai trò |
|---|---|
| `get()`, `post()`, `put()`, `delete()`... | Chọn HTTP method |
| `uri(...)` | Xác định resource, dùng URI template và encode tham số |
| `header(...)`, `headers(...)`, `accept(...)` | Cấu hình request headers |
| `contentType(...)` | Định dạng **request body** đang gửi |
| `body(object)` trên request spec | Đặt **request body** (thường serialize DTO thành JSON) |
| `retrieve()` | Tạo `ResponseSpec` để xác định cách xử lý response |
| `body(Class)` trên `ResponseSpec` | Đọc **response body** thành Java object |
| `toEntity(Class)` | Lấy `ResponseEntity<T>` chứa status, headers và body |
| `toBodilessEntity()` | Lấy `ResponseEntity<Void>` chứa status và headers, không cần body dưới dạng object |

**Lưu ý hai phương thức cùng tên `body`:** `.body(createRequest)` ở phía **trước `retrieve()`** là đặt payload gửi đi; `.retrieve().body(BookDto.class)` là đọc payload nhận về. Hai thao tác không thể thay thế lẫn nhau.

## 3. retrieve() và terminal operation thực hiện điều gì?

`retrieve()` tạo một đối tượng `ResponseSpec` mô tả cách lấy response. **Gọi riêng `retrieve()` chưa gửi request**: để có hiệu ứng thực tế, cần gọi một terminal operation như `body(...)`, `toEntity(...)` hoặc `toBodilessEntity()`.

```java
RestClient.ResponseSpec spec = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve();

// Đến đây chưa phải lời gọi đã nhận được BookDto.
// Chọn MỘT thao tác kết thúc để thực thi request:
BookDto book = spec.body(BookDto.class);
```

Không nên dùng cùng `ResponseSpec` để gọi cả `body(...)` rồi `toEntity(...)` với kỳ vọng “đọc tiếp” cùng một HTTP response. Mỗi terminal operation thể hiện một quá trình thực thi/nhận response; nếu cần đồng thời DTO và headers, chọn ngay `toEntity(...)` thay vì đọc body rồi gọi lại.

Vòng đời tổng quát:

```mermaid
flowchart TD
    A["Xây RestClient request: method, URI, headers"] --> B{"Có request body?"}
    B -->|Có| C["Serialize request body qua HttpMessageConverter"]
    B -->|Không| D["Request không có body"]
    C --> E["retrieve() tạo ResponseSpec"]
    D --> E
    E --> F{"Terminal operation"}
    F -->|"body(T)"| G["HTTP call + status handling + deserialize body"]
    F -->|"toEntity(T)"| H["HTTP call + status handling + status/headers/body"]
    F -->|"toBodilessEntity()"| I["HTTP call + status handling + status/headers"]
    G --> J["T hoặc null nếu response body không có"]
    H --> K["ResponseEntity<T>"]
    I --> L["ResponseEntity<Void>"]
```

Các terminal operation sử dụng các message converter, status handler và transport đã cấu hình. Việc chọn terminal operation **không thay thế** connect/read timeout, retry policy hoặc authentication.

## 4. So sánh ba cách đọc response

| Yêu cầu | `body(Class<T>)` | `toEntity(Class<T>)` | `toBodilessEntity()` |
|---|---|---|---|
| Kiểu trả về | `T`, có thể `null` nếu không có body | `ResponseEntity<T>` | `ResponseEntity<Void>` |
| Đọc body thành Java object | Có | Có | Không |
| Lấy HTTP status | Không qua giá trị trả về | Có: `getStatusCode()` | Có: `getStatusCode()` |
| Lấy response headers | Không qua giá trị trả về | Có: `getHeaders()` | Có: `getHeaders()` |
| Generic response | Có overload nhận `ParameterizedTypeReference<T>` | Có overload nhận `ParameterizedTypeReference<T>` | Không cần type |
| Ví dụ phổ biến | GET JSON thành DTO | POST 201 + Location; GET + ETag | DELETE 204; HEAD; PUT không cần body |
| 4xx/5xx mặc định | Báo lỗi qua status handler | Báo lỗi qua status handler | Báo lỗi qua status handler |

Không thể suy ra `body(...)` luôn trả object khác `null` chỉ vì status là 2xx: `204 No Content` và một số kết quả hợp lệ có body rỗng. Ngược lại, `toEntity(...)` và `toBodilessEntity()` giữ lại metadata HTTP mà caller cần để phân biệt trạng thái.

## 5. retrieve().body(...) — lấy trực tiếp dữ liệu

### 5.1. Đọc DTO

Giả sử catalog trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP","price":125000}
```

Định nghĩa DTO:

```java
record BookDto(String id, String title, BigDecimal price) {}
```

Gọi GET:

```java
BookDto result = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(BookDto.class);
```

`HttpMessageConverter` phù hợp (ví dụ Jackson JSON converter nếu có dependency và cấu hình) được dùng để đọc `application/json` thành `BookDto`. Request này vẫn là synchronous/blocking: thread gọi sẽ đợi terminal operation kết thúc hoặc xảy ra lỗi.

**Khi nào dùng:** endpoint cam kết trả representation và tầng nghiệp vụ không quan tâm trực tiếp đến status/headers; adapter HTTP sẽ xác minh hợp đồng dữ liệu, trả DTO có kiểu cho caller.

### 5.2. body(String.class) và body(byte[].class)

`body` không có nghĩa “luôn parse JSON”. Kiểu Java đích quyết định converter:

```java
String rawText = catalogClient.get()
    .uri("/api/health-text")
    .retrieve()
    .body(String.class);

byte[] payload = catalogClient.get()
    .uri("/api/small-file")
    .retrieve()
    .body(byte[].class);
```

Với `String.class`, kết quả là chuỗi; JSON trong chuỗi không tự biến thành DTO. Với `byte[].class`, response thường được nạp vào bộ nhớ. Khi download file lớn, phải chọn chiến lược streaming phù hợp, tránh đọc toàn bộ payload vào RAM chỉ để lưu ra file.

### 5.3. Generic type với ParameterizedTypeReference

Response JSON dạng mảng:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":125000},
  {"id":"b-43","title":"Networking","price":99000}
]
```

Để bảo toàn kiểu phần tử:

```java
List<BookDto> books = catalogClient.get()
    .uri("/api/books")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .body(new ParameterizedTypeReference<List<BookDto>>() {});
```

Không dùng `List.class` rồi ép các phần tử thành `BookDto`: generic type erasure thường khiến converter tạo `List<Map>`/`LinkedHashMap`. Tương tự, với `PageResponse<BookDto>` hoặc `Map<String, List<BookDto>>`, hãy dùng `ParameterizedTypeReference` thay vì type thô.

### 5.4. Body có thể null

Khi server trả `204 No Content` hoặc response không có body, `body(BookDto.class)` có thể trả `null`:

```java
BookDto body = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

if (body == null) {
    throw new UpstreamContractException(
        "Catalog API promised a book representation");
}
```

`UpstreamContractException` là exception miền do ứng dụng tự định nghĩa. Cách này chỉ đúng nếu contract **cam kết có body**. Nếu API cho phép 204, `null` có thể là kết quả hợp lệ; lúc đó `toEntity(...)` giúp kiểm tra status trước khi quyết định.

## 6. retrieve().toEntity(...) — lấy status, headers và body

`toEntity(Class<T>)` trả `ResponseEntity<T>`. Nó giữ metadata response cùng nội dung đã giải mã.

### 6.1. Đọc ETag cùng DTO

```java
ResponseEntity<BookDto> response = catalogClient.get()
    .uri("/api/books/{id}", "b-42")
    .accept(MediaType.APPLICATION_JSON)
    .retrieve()
    .toEntity(BookDto.class);

HttpStatusCode status = response.getStatusCode();
HttpHeaders headers = response.getHeaders();
String etag = headers.getETag();
BookDto book = response.getBody();
```

Khi dùng optimistic concurrency, ứng dụng có thể giữ ETag từ response GET và gửi lại trong header `If-Match` của thao tác cập nhật. ETag là giá trị do server cấp; không tự ghép hoặc sửa giá trị khi gửi lại.

`ResponseEntity` đặc biệt hữu ích khi:

- Cần ETag/Last-Modified cho cache và conditional requests.
- Cần `Location` sau khi tạo tài nguyên.
- Cần status 200/201/202/204 để chọn nhánh nghiệp vụ.
- Cần lấy custom headers theo hợp đồng tích hợp.
- Cần giữ thông tin HTTP tại một lớp adapter trước khi chuyển thành kết quả miền.

### 6.2. POST trả 201 Created và Location

```java
record CreateBookRequest(String title, BigDecimal price) {}

CreateBookRequest command = new CreateBookRequest(
    "HTTP Client",
    new BigDecimal("125000")
);

ResponseEntity<BookDto> response = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .body(command)                // Gửi request body
    .retrieve()
    .toEntity(BookDto.class);     // Đọc response metadata và body

if (response.getStatusCode().value() == 201) {
    URI createdResource = response.getHeaders().getLocation();
    BookDto created = response.getBody();
    // Lưu createdResource và created theo contract.
}
```

`Location` có thể được dùng để truy cập tài nguyên mới theo contract. Nhưng một status 201 không bảo đảm mọi API đều trả body có cấu trúc giống nhau; nếu API trả 201 + Location nhưng body rỗng, `ResponseEntity<BookDto>.getBody()` có thể `null`.

**Sai lầm:** gọi `body(BookDto.class)` rồi cố lấy `Location` từ DTO. `Location` là **response header**; nếu cần, phải lấy trực tiếp từ `ResponseEntity` hoặc dùng cách truy cập response khác.

### 6.3. toEntity với generic body

```java
ResponseEntity<List<BookDto>> response = catalogClient.get()
    .uri("/api/books")
    .retrieve()
    .toEntity(new ParameterizedTypeReference<List<BookDto>>() {});

List<BookDto> books = response.getBody();
String etag = response.getHeaders().getETag();
```

Nếu một endpoint cho phép body rỗng, hãy diễn giải theo status và hợp đồng. Không tự động thay `null` bằng danh sách rỗng khi hai trạng thái có ý nghĩa nghiệp vụ khác nhau.

### 6.4. Xử lý 202 Accepted

`202 Accepted` cho biết request đã được chấp nhận để xử lý nhưng chưa bảo đảm đã hoàn thành. API có thể trả một job ID hoặc một `Location` để truy vấn trạng thái.

Ví dụ:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/jobs/job-8

{"jobId":"job-8","state":"QUEUED"}
```

Client có thể dùng `toEntity(JobAcceptedDto.class)` nếu cần cả job info và Location:

```java
ResponseEntity<JobAcceptedDto> accepted = catalogClient.post()
    .uri("/api/reports")
    .body(new ReportRequest("monthly"))
    .retrieve()
    .toEntity(JobAcceptedDto.class);

if (accepted.getStatusCode().value() == 202) {
    URI statusUri = accepted.getHeaders().getLocation();
    JobAcceptedDto job = accepted.getBody();
    // Chỉ poll theo workflow, backoff và deadline do API định nghĩa.
}
```

`JobAcceptedDto` và `ReportRequest` ở đây là DTO minh họa. Không dùng 202 như bằng chứng tác vụ đã thành công cuối cùng.

## 7. retrieve().toBodilessEntity() — chỉ lấy status và headers

Khi response body không cần thiết, dùng `toBodilessEntity()`:

```java
ResponseEntity<Void> response = catalogClient.delete()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .toBodilessEntity();

HttpStatusCode status = response.getStatusCode();
HttpHeaders headers = response.getHeaders();
```

Không có bước ánh xạ response body thành DTO ở kết quả này. Spring/transport vẫn phải hoàn tất việc xử lý response và tài nguyên đúng cách khi thao tác kết thúc. Client không nên tự giả định body bị bỏ qua đồng nghĩa socket luôn tái sử dụng được: điều đó còn phụ thuộc transport và trạng thái dữ liệu đang chờ.

### 7.1. DELETE 204 No Content

```http
HTTP/1.1 204 No Content
ETag: "books-list-v9"
```

Nếu API chỉ cần xác nhận xóa thành công, `ResponseEntity<Void>` là lựa chọn tự nhiên:

```java
ResponseEntity<Void> result = catalogClient.delete()
    .uri("/api/books/{id}", id)
    .retrieve()
    .toBodilessEntity();

if (result.getStatusCode().value() != 204) {
    // Phân biệt status thành công khác theo hợp đồng.
}
```

Một số API có thể trả `200` thay vì `204` cho DELETE; đây là quyết định contract. `toBodilessEntity()` **không** tự ép status thành 204 và **không** bỏ qua 4xx/5xx mặc định.

### 7.2. HEAD để lấy headers

HTTP HEAD yêu cầu server gửi metadata giống GET tương ứng theo ngữ nghĩa giao thức nhưng **không gửi response body**.

```java
ResponseEntity<Void> head = catalogClient.head()
    .uri("/api/files/{id}", "file-22")
    .retrieve()
    .toBodilessEntity();

MediaType contentType = head.getHeaders().getContentType();
long contentLength = head.getHeaders().getContentLength();
String etag = head.getHeaders().getETag();
```

`getContentLength()` có thể trả giá trị biểu thị không có header; không nên giả định file có kích thước 0 chỉ vì `Content-Length` vắng mặt. Khi dùng HEAD, status vẫn có thể 404, 401, 403... và lỗi vẫn được xử lý qua status handler mặc định.

### 7.3. PUT không trả representation

```java
ResponseEntity<Void> updated = catalogClient.put()
    .uri("/api/books/{id}", "b-42")
    .contentType(MediaType.APPLICATION_JSON)
    .body(new UpdateBookRequest("Reliable HTTP, 2nd edition"))
    .retrieve()
    .toBodilessEntity();
```

DTO `UpdateBookRequest` là loại do ứng dụng định nghĩa. `PUT` có thể trả body theo hợp đồng; nếu server trả body quan trọng (ví dụ version mới) thì `toEntity(UpdateBookResponse.class)` phù hợp hơn.

### 7.4. Vì sao không dùng body(Void.class) ở mọi nơi?

`body(Void.class)` biểu diễn mong muốn không nhận Java body, nhưng chỉ cho kết quả kiểu `Void` và không cung cấp trực tiếp status/headers. `toBodilessEntity()` giúp biết trạng thái và metadata. Khi caller quan tâm status, `ResponseEntity<Void>` rõ ý nghĩa hơn.

## 8. Cách chọn terminal operation theo tình huống

| Tình huống | Lựa chọn | Giải thích |
|---|---|---|
| GET 200 JSON DTO; metadata không quan trọng | `body(BookDto.class)` | Lấy trực tiếp DTO |
| GET danh sách JSON | `body(new ParameterizedTypeReference<List<BookDto>>() {})` | Giữ generic type |
| GET JSON + ETag | `toEntity(BookDto.class)` | Có DTO, status và headers |
| POST tạo resource, trả 201 + Location + JSON | `toEntity(BookDto.class)` | Giữ Location và representation |
| POST chỉ trả 201 + Location | `toBodilessEntity()` | Lấy status và Location mà không cần DTO |
| POST xử lý nền trả 202 + job descriptor | `toEntity(JobAcceptedDto.class)` | Đọc job descriptor và headers |
| DELETE trả 204 | `toBodilessEntity()` | Không giả định có response body |
| HEAD kiểm tra metadata | `toBodilessEntity()` | Chỉ cần headers |
| 204 hợp lệ và 200 có body là hai nhánh | `toEntity(BookDto.class)` | Phân biệt status và body |
| Streaming hoặc đọc body từng chunk | Xem xét `exchange(...)`/cơ chế streaming phù hợp | Terminal đọc DTO toàn bộ có thể không phù hợp |

Câu hỏi quyết định: **Logic phía sau có cần status hoặc response headers không?** Nếu có, ưu tiên `toEntity`. Nếu không cần body, dùng `toBodilessEntity`. Chỉ dùng `body` khi thật sự chỉ cần giá trị đã giải mã.

## 9. Request headers, content type và response conversion

### 9.1. Accept và Content-Type

Hai header thường bị nhầm:

- `Content-Type` của **request** mô tả body mà client đang gửi, ví dụ `application/json`.
- `Accept` của **request** mô tả các response media type caller mong nhận, ví dụ `application/json`.

```java
ResponseEntity<BookDto> result = catalogClient.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .accept(MediaType.APPLICATION_JSON)
    .header("X-Correlation-Id", correlationId)
    .body(new CreateBookRequest(
        "HTTP Client", new BigDecimal("125000")))
    .retrieve()
    .toEntity(BookDto.class);
```

`HttpMessageConverter` ghi request body theo Java type và content type, rồi đọc response theo type mong đợi và `Content-Type` thực tế do server gửi. `Accept` không bảo đảm server luôn trả đúng loại: client phải xử lý content type sai hoặc JSON lỗi như một vi phạm hợp đồng khi thích hợp.

### 9.2. URI template và encoding

```java
BookDto book = catalogClient.get()
    .uri(uriBuilder -> uriBuilder
        .path("/api/books/{id}")
        .queryParam("lang", "vi")
        .build(bookId))
    .retrieve()
    .body(BookDto.class);
```

URI template và builder giúp xử lý encoding đúng ngữ cảnh. Tránh ghép chuỗi trực tiếp với input người dùng. Nếu base URL hoặc host bị điều khiển bởi dữ liệu ngoài, cần allowlist để giảm nguy cơ server-side request forgery (SSRF).

### 9.3. Authentication và correlation

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .headers(h -> {
        h.setBearerAuth(accessToken);
        h.set("X-Correlation-Id", correlationId);
    })
    .retrieve()
    .toEntity(BookDto.class);
```

Trong code production, token nên được cấp và làm mới qua thành phần auth chung hoặc interceptor, thay vì truyền tuỳ tiện từ mỗi call site. Không ghi `Authorization`, refresh token, cookie hoặc body chứa dữ liệu nhạy cảm vào log. Correlation ID phục vụ tra cứu; nếu hệ thống dùng distributed tracing, cần propagation theo chuẩn đã thống nhất.

## 10. Xử lý HTTP status: body hay entity đều có thể ném lỗi

### 10.1. Hành vi mặc định

Đối với `retrieve()`, Spring `RestClient` mặc định xử lý 4xx/5xx như lỗi, thường ném một subtype của `RestClientException`, điển hình là `RestClientResponseException` chứa status, headers và phần lỗi có thể đọc được. Điều này áp dụng cho **cả ba terminal operation**.

Ví dụ sau không tự động trả `ResponseEntity<BookDto>` với status 404 khi dùng handler mặc định:

```java
ResponseEntity<BookDto> result = catalogClient.get()
    .uri("/api/books/{id}", "missing")
    .retrieve()
    .toEntity(BookDto.class);
```

Nó thường ném exception. Vì vậy **`toEntity` không có nghĩa tự bỏ qua HTTP errors**. Nếu cần coi 404 là trạng thái nghiệp vụ bình thường, phải quyết định rõ cách ánh xạ.

### 10.2. Ánh xạ 404 thành exception miền

```java
BookDto book = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .onStatus(
        status -> status.value() == 404,
        (request, response) -> {
            throw new BookNotFoundException(bookId);
        })
    .body(BookDto.class);
```

`BookNotFoundException` là exception do ứng dụng tự định nghĩa. Handler này thay đổi hành vi cho 404, còn các status lỗi khác vẫn có thể dùng handler mặc định.

Lưu ý không xem 404 luôn là “server lỗi”. Nó có thể là tài nguyên thật sự không tồn tại, bị che giấu do policy bảo mật, ID sai hoặc route không còn hợp lệ; diễn giải theo contract.

### 10.3. Handler dùng chung trên builder

Khi nhiều endpoint có cùng chính sách lỗi, tập trung cấu hình ở `RestClient.Builder`:

```java
RestClient client = RestClient.builder()
    .baseUrl("https://catalog.example")
    .defaultStatusHandler(
        HttpStatusCode::is5xxServerError,
        (request, response) -> {
            throw new UpstreamUnavailableException(
                response.getStatusCode().value());
        })
    .build();
```

`UpstreamUnavailableException` là exception tự định nghĩa. Handler mặc định ở builder có thể áp dụng rộng cho mọi call của client; hãy thiết kế thứ tự/độ ưu tiên nếu có cả handler theo request và handler dùng chung. Không được biến mọi status 5xx thành retry vô điều kiện: retry cần idempotency, attempt budget, backoff và deadline.

### 10.4. Đọc và chuẩn hóa Problem Details

Khi API trả `application/problem+json` theo RFC 9457, body lỗi có thể mang `type`, `title`, `status`, `detail` và các extension như `code`. Status HTTP thực tế vẫn là nguồn phân loại chính.

Ví dụ xử lý lỗi:

```java
try {
    return catalogClient.get()
        .uri("/api/books/{id}", bookId)
        .retrieve()
        .body(BookDto.class);
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String requestId = ex.getResponseHeaders() == null
        ? null
        : ex.getResponseHeaders().getFirst("X-Request-Id");

    // Dùng mã lỗi ổn định từ body nếu parse được.
    // Nếu body không hợp lệ, giữ status HTTP và requestId.
    throw mapToCatalogException(
        status, requestId, ex.getResponseBodyAsString(), ex);
}
```

`mapToCatalogException` là helper của ứng dụng và phải tránh log/hiển thị raw error body nhạy cảm. Không so sánh chuỗi `detail` được bản địa hóa để quyết định nghiệp vụ; ưu tiên mã lỗi ổn định đã công bố trong API contract.

### 10.5. exchange(...) khác retrieve(...)

`RestClient` còn có `exchange((request, response) -> ...)` để xử lý response ở mức thấp hơn. **Status handlers gắn với `retrieve()` không tự động chạy khi dùng `exchange()`**; callback phải tự xử lý lỗi và đọc/giải phóng response đúng cách.

```java
int status = catalogClient.get()
    .uri("/api/books/{id}", bookId)
    .exchange((request, response) -> {
        HttpStatusCode code = response.getStatusCode();
        // Ở đây ứng dụng tự quyết định cách xử lý status.
        return code.value();
    });
```

Ví dụ chỉ đọc status, không phải mẫu chung để bỏ qua tất cả response body. Dùng `exchange` khi cần xử lý streaming, response đặc biệt hoặc logic status mà `retrieve` không diễn đạt tốt; nếu chỉ cần status/headers, `toBodilessEntity` thường rõ ràng hơn.

## 11. Những status thành công nhưng body không như GET 200

| Status | Ý nghĩa điển hình | Terminal operation phù hợp |
|---|---|---|
| 200 OK | Thao tác hoàn tất; có thể có representation | `body` hoặc `toEntity` tùy cần metadata |
| 201 Created | Resource đã được tạo, có thể có `Location` và representation | `toEntity` nếu cần body; `toBodilessEntity` nếu chỉ cần metadata |
| 202 Accepted | Đã nhận xử lý, chưa cam kết hoàn tất | `toEntity(JobDto.class)` hoặc `toBodilessEntity` theo contract |
| 204 No Content | Không có response body | `toBodilessEntity()` nếu cần status; `body(T)` có thể null |
| 205 Reset Content | Theo giao thức không chứa content; client có thể cần reset UI | `toBodilessEntity()` |
| 206 Partial Content | Một phần representation, thường cùng range headers | `toEntity` nếu cần `Content-Range`/`ETag` |
| 304 Not Modified | Dùng khi conditional request; response không mang representation body như 200 | `toBodilessEntity()` hoặc logic cache được thiết kế rõ |

Với 304 hoặc một số 3xx, hành vi có thể bị ảnh hưởng bởi **redirect/caching policy của HTTP transport** và `RestClient` configuration. Không coi mọi 3xx là lỗi 4xx/5xx; cũng không tự xem 304 là JSON rỗng sai hợp đồng. Hãy thiết kế conditional GET và cache đúng với status, validator, transport và quy tắc HTTP.

### 11.1. 204 trong một endpoint có hai kết quả thành công

Giả sử API cho phép 200 kèm DTO khi có thay đổi và 204 khi không có dữ liệu mới. Sử dụng:

```java
ResponseEntity<SyncResultDto> result = catalogClient.post()
    .uri("/api/sync")
    .retrieve()
    .toEntity(SyncResultDto.class);

if (result.getStatusCode().value() == 204) {
    return SyncOutcome.noChanges();
}

SyncResultDto dto = result.getBody();
if (dto == null) {
    throw new UpstreamContractException(
        "Expected SyncResultDto on non-empty success");
}
return SyncOutcome.updated(dto);
```

`SyncResultDto`, `SyncOutcome` và exception là các kiểu do ứng dụng tự định nghĩa. Điều quan trọng là **status và body cùng tham gia diễn giải nghiệp vụ**, thay vì luôn giả định response 2xx phải có DTO.

### 11.2. Request dùng HEAD

Với HEAD, body response không xuất hiện theo định nghĩa giao thức:

```java
ResponseEntity<Void> result = catalogClient.head()
    .uri("/api/books/{id}", bookId)
    .retrieve()
    .toBodilessEntity();

String etag = result.getHeaders().getETag();
```

`ResponseEntity<Void>` diễn đạt đúng ý định; yêu cầu `BookDto.class` rồi nhận `null` chỉ làm logic khó hiểu.

## 12. Độ tin cậy còn phụ thuộc timeout, retry và vòng đời kết nối

Chọn `body` hay `toEntity` không bảo đảm request hoàn thành đúng hạn. Cần thiết kế các giới hạn ở tầng HTTP transport và nghiệp vụ:

| Giới hạn | Bảo vệ điều gì? | Lưu ý |
|---|---|---|
| Connect timeout | Thiết lập kết nối mới | Không giới hạn toàn bộ request |
| Pool-acquire timeout | Chờ có kết nối rảnh | Cấu hình phụ thuộc request factory/transport |
| Response/read timeout | Chờ dữ liệu phản hồi theo semantics transport | Khác tổng deadline và phụ thuộc HTTP client |
| Business deadline | Toàn bộ thao tác nghiệp vụ | Có thể bao gồm decode, retry và các lời gọi khác |
| Retry budget | Số attempt và tổng thời gian thử lại | Tránh nhân tải; POST cần idempotency |
| Response size limit | Bộ nhớ khi đọc body | `body(byte[].class)` hoặc JSON khổng lồ có thể làm cạn heap |

`RestClient` sử dụng `ClientHttpRequestFactory` để chọn transport. Ví dụ với JDK HttpClient:

```java
HttpClient jdkClient = HttpClient.newBuilder()
    .connectTimeout(Duration.ofMillis(500))
    .build();

JdkClientHttpRequestFactory factory =
    new JdkClientHttpRequestFactory(jdkClient);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient catalogClient = RestClient.builder()
    .baseUrl("https://catalog.example")
    .requestFactory(factory)
    .build();
```

API và semantics của `setReadTimeout` phụ thuộc phiên bản Spring/JDK; xác nhận bằng tài liệu và kiểm thử delay cụ thể. Nếu chọn Apache HttpComponents hoặc transport khác, cấu hình pool acquisition, connection, TLS và response timeout ở tầng tương ứng.

**Không tạo RestClient/connection pool mới cho mỗi request.** Quản lý một hoặc vài client dùng chung theo upstream tại startup; tránh sửa cấu hình message converters/interceptor khi có concurrent calls.

### 12.1. Retry không dựa vào kiểu terminal operation

- `body(...)` gặp 503 không có nghĩa luôn nên retry.
- `toEntity(...)` gặp 409/412 thường cần giải quyết trạng thái/ETag, không retry nguyên request.
- `toBodilessEntity()` gửi POST có thể tạo tác vụ ở server dù không đọc response body; nếu timeout, trạng thái server có thể không rõ.
- 401 có thể cho phép refresh token có giới hạn; 403 thường là vấn đề quyền.
- 400/422 thường cần sửa request hoặc dữ liệu.

Retry phải xét HTTP method, hợp đồng idempotency, khả năng gửi lại request body, timeout còn lại và backoff. Nếu lệnh ghi đã được server thực hiện nhưng phản hồi bị mất, retry không kiểm soát có thể gây trùng giao dịch.

## 13. Quan sát outcome và hợp đồng dữ liệu

Một adapter HTTP nên ghi nhận:

- Tên upstream, HTTP method và route template.
- Status code/nhóm lỗi nếu có response.
- Loại lỗi transport nếu **không có** HTTP response (DNS/TLS/timeout/reset).
- Tổng call duration, số attempt/retry và timeout budget.
- Request ID/trace ID để đối chiếu log và distributed trace.
- Content-Type thực tế và mã lỗi hợp đồng nếu cần chẩn đoán deserialize.

Không dùng URL đầy đủ chứa ID, token hoặc query string làm metric label. Tránh log Authorization, cookie và body nhạy cảm. Có thể sử dụng Micrometer Observation/OpenTelemetry instrumentation của Spring và bổ sung observation ở adapter khi cần phân biệt hợp đồng body rỗng, status 202 hoặc response sai schema.

### 13.1. Phân biệt ba loại thất bại

| Tình huống | Ví dụ | Loại vấn đề |
|---|---|---|
| Có HTTP response nhưng status là lỗi | 404, 409, 422, 503 | HTTP/application contract |
| Có HTTP response 2xx nhưng content không đúng | 200 + HTML thay JSON, JSON malformed | Deserialize/contract violation |
| Không hoàn tất HTTP exchange | DNS, connect timeout, TLS failure, connection reset | Transport/network |

Một catch-all `catch (Exception) { return null; }` sẽ phá hủy những khác biệt này. Client nên ánh xạ thành lỗi miền có thể chẩn đoán và có quyết định retry rõ ràng.

## 14. Kiểm thử từng terminal operation

`MockRestServiceServer` có thể kiểm tra outbound request/response của `RestClient.Builder`. Khi cần mô phỏng lỗi socket, delay thật hoặc kết nối bị ngắt, dùng HTTP stub server như WireMock/MockWebServer hoặc fault injection.

### 14.1. Test body(Class): GET JSON thành DTO

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

RestClient client = builder.build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"Reliable HTTP\",\"price\":125000}",
        MediaType.APPLICATION_JSON
    ));

BookDto result = client.get()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .body(BookDto.class);

assertNotNull(result);
assertEquals("b-42", result.id());
server.verify();
```

Đoạn test lược bỏ imports và cấu hình JUnit; `BookDto` là DTO đã khai báo ở phần trước. Test này kiểm tra mapping và request path, chưa kiểm tra TLS/connect timeout thật.

### 14.2. Test toEntity: 201 và Location

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books"))
    .andExpect(method(HttpMethod.POST))
    .andRespond(
        withStatus(HttpStatus.CREATED)
            .location(URI.create("https://catalog.example/api/books/b-42"))
            .contentType(MediaType.APPLICATION_JSON)
            .body("""
                {"id":"b-42","title":"Reliable HTTP","price":125000}
                """)
    );

RestClient client = builder.build();

ResponseEntity<BookDto> response = client.post()
    .uri("/api/books")
    .contentType(MediaType.APPLICATION_JSON)
    .body(new CreateBookRequest(
        "Reliable HTTP", new BigDecimal("125000")))
    .retrieve()
    .toEntity(BookDto.class);

assertEquals(HttpStatus.CREATED, response.getStatusCode());
assertEquals(
    URI.create("https://catalog.example/api/books/b-42"),
    response.getHeaders().getLocation()
);
assertEquals("b-42", response.getBody().id());
server.verify();
```

Để đảm bảo cả request JSON đúng, bổ sung `content().json(...)` và Content-Type assertion theo contract. Khi response 201 không có body, assertion `response.getBody().id()` không phù hợp; test phải phản ánh contract đó.

### 14.3. Test toBodilessEntity: DELETE 204

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.DELETE))
    .andRespond(withStatus(HttpStatus.NO_CONTENT));

RestClient client = builder.build();

ResponseEntity<Void> response = client.delete()
    .uri("/api/books/{id}", "b-42")
    .retrieve()
    .toBodilessEntity();

assertEquals(HttpStatus.NO_CONTENT, response.getStatusCode());
assertNull(response.getBody());
server.verify();
```

### 14.4. Test 404 phải phát lỗi với mặc định

```java
RestClient.Builder builder = RestClient.builder()
    .baseUrl("https://catalog.example");

MockRestServiceServer server = MockRestServiceServer
    .bindTo(builder)
    .build();

server.expect(requestTo("https://catalog.example/api/books/missing"))
    .andRespond(withStatus(HttpStatus.NOT_FOUND));

RestClient client = builder.build();

assertThrows(RestClientResponseException.class, () ->
    client.get()
        .uri("/api/books/{id}", "missing")
        .retrieve()
        .toEntity(BookDto.class)
);

server.verify();
```

Bài test này kiểm chứng `toEntity` **không** tự coi 404 là một `ResponseEntity<BookDto>` bình thường khi dùng default status handling. Với custom status handler, cập nhật assertion theo contract mới.

### 14.5. Ma trận test cần bao phủ

| Trường hợp | Response giả lập | Điều phải assert |
|---|---|---|
| GET JSON đúng schema | 200, application/json | `body(BookDto.class)` trả DTO đúng |
| Generic JSON array | 200, application/json | `body(ParameterizedTypeReference)` giữ kiểu phần tử |
| GET có ETag | 200, ETag + JSON | `toEntity` giữ header và DTO |
| POST tạo tài nguyên | 201, Location + JSON | `toEntity` giữ status, Location, body |
| POST accepted | 202, Location + job descriptor | Không hiểu nhầm 202 là hoàn tất |
| DELETE | 204 không body | `toBodilessEntity` trả status, body null |
| HEAD | 200 với headers, không body | `toBodilessEntity` lấy metadata |
| Body rỗng bất ngờ | 200 nhưng thiếu JSON đã cam kết | Adapter phát lỗi contract, không trả DTO giả |
| 404, 409, 422 | 4xx + Problem Details | Status handler/exception miền đúng |
| 503 | 503 hoặc gateway HTML | Nhóm lỗi upstream, retry có giới hạn |
| JSON malformed | 200 + JSON sai | Decode error rõ, không nuốt lỗi |
| Content-Type sai | 200 + text/html | Converter/contract error đúng |
| Headers chậm/body chậm | Server có delay có kiểm soát | Transport timeout/deadline hoạt động |
| Kết nối reset | Server cắt socket | Phân biệt transport failure với HTTP error |

Không chỉ assert rằng “có exception”: cần xem **status, loại exception, body có/không, header, số attempt và thời gian**. `MockRestServiceServer` không mô phỏng trọn vẹn DNS, TCP, TLS hoặc connection pooling thực, nên phải chọn công cụ kiểm thử mạng phù hợp khi cần.

## 15. Các lỗi sử dụng RestClient hay gặp

1. **Chỉ gọi `retrieve()` rồi bỏ qua `ResponseSpec`.** Không có terminal operation thì request không được thực hiện.
2. **Nhầm `body(requestDto)` với `retrieve().body(ResponseDto.class)`.** Một bên ghi request, một bên đọc response.
3. **Gọi `body(...)` rồi tiếp tục `toEntity(...)` trên cùng spec.** Không phải cách đọc lại metadata của cùng response.
4. **Dùng `body` khi cần ETag hoặc Location.** Phải dùng `toEntity` hoặc `toBodilessEntity`.
5. **Dùng `toBodilessEntity` khi response body chứa thông tin quan trọng.** Sẽ không có DTO để xử lý.
6. **Cho rằng `toEntity` luôn trả ResponseEntity dù HTTP 4xx/5xx.** Default status handling vẫn báo lỗi.
7. **Dùng `List.class` cho JSON array DTO.** Mất generic element type; dùng `ParameterizedTypeReference`.
8. **Cho rằng mọi 2xx đều có body.** 204/205/HEAD và các contract khác cho phép vắng body.
9. **Bỏ qua response Content-Type.** JSON converter không thể tự hợp thức hóa mọi response HTML/text sai contract.
10. **Không đặt timeout và giới hạn retry.** Một terminal operation blocking có thể giữ thread chờ lâu hơn SLO.
11. **Tạo RestClient mới theo từng request.** Khó dùng lại kết nối, chuẩn hóa auth, instrumentation và timeout.
12. **Ghi raw body/Authorization vào log.** Nguy cơ rò dữ liệu và tăng chi phí observability.

## 16. Checklist áp dụng trong dự án

- [ ] Xác nhận endpoint cần body, metadata HTTP hay chỉ kết quả status.
- [ ] Dùng `body(Class)` khi chỉ cần DTO; `ParameterizedTypeReference` khi cần generic type.
- [ ] Dùng `toEntity` nếu cần status, headers và body.
- [ ] Dùng `toBodilessEntity` cho HEAD, DELETE, PUT/POST không cần response representation.
- [ ] Hiểu rằng `retrieve()` riêng lẻ chưa thực hiện request.
- [ ] Không dùng cùng `ResponseSpec` như một response có thể đọc nhiều lần.
- [ ] Có hợp đồng rõ cho 200/201/202/204/205/304, body rỗng và Location/ETag.
- [ ] Đặt `Accept`, `Content-Type` và URI template theo API contract.
- [ ] Phân loại 4xx/5xx, decode error và lỗi transport riêng.
- [ ] Dùng `onStatus` hoặc defaultStatusHandler để ánh xạ lỗi ổn định.
- [ ] Không retry bừa với POST hoặc khi đã hết business deadline.
- [ ] Quản lý RestClient/request factory, connection pooling và timeout theo vòng đời ứng dụng.
- [ ] Ghi metric/trace không chứa token, URL nhạy cảm và body thô.
- [ ] Test đủ ba terminal operation và các response có status/body khác nhau.
- [ ] Dùng stub network để kiểm tra slow headers, slow body, reset, TLS và timeout thực.

## 17. Bài tập tự kiểm tra

1. `retrieve()` trả về kiểu gì? Nếu chỉ viết `client.get().uri("/books").retrieve();`, request có được gửi không?
2. Với GET trả 200 JSON và ETag, vì sao `toEntity(BookDto.class)` tốt hơn `body(BookDto.class)`?
3. Một POST trả 201 và `Location` nhưng không có body. Nên chọn terminal operation nào?
4. `toBodilessEntity()` có bỏ qua lỗi HTTP 404 và tự trả status 404 mà không exception không? Giải thích hành vi mặc định.
5. Nếu response của `body(BookDto.class)` là `null`, những trường hợp nào có thể xảy ra và cần xác minh gì?
6. Nếu GET trả JSON array và muốn có `List<BookDto>`, dùng `List.class` hay `ParameterizedTypeReference`?
7. Một API trả 202 Accepted với job ID. Vì sao không nên hiển thị “công việc đã hoàn tất” ngay?
8. `Content-Type` và `Accept` khác nhau ra sao khi client POST JSON?
9. Khi nào nên dùng `exchange()` thay vì `retrieve()`? Vì sao custom status handler của `retrieve()` không tự áp dụng trong `exchange()`?
10. Thiết kế test thể hiện rõ rằng `toBodilessEntity` giữ status/headers, còn `body` chỉ trả Java object.
11. Nếu request POST bị timeout sau khi server đã tạo tài nguyên, điều gì phải có trước khi retry?
12. Với `RestClient` dùng trong ứng dụng Spring MVC, việc chuyển từ `body` sang `toEntity` có tự làm request non-blocking không?

## 18. Tài liệu tham khảo

- **Spring Framework — REST Clients:** `RestClient`, `retrieve`, `body`, `toEntity`, `toBodilessEntity`, default status handling và `exchange`. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — RestClient Java API:** mô tả request spec, response spec và status handler theo phiên bản. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.html
- **Spring Framework — RestClient.ResponseSpec:** tham khảo chữ ký `body`, `toEntity`, `toBodilessEntity`. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestClient.ResponseSpec.html
- **Spring Framework — ResponseEntity:** status, headers, typed body. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html
- **Spring Framework — HTTP Message Conversion:** quy tắc chọn converter đọc/ghi JSON, String, binary và các media type. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **Spring Framework — Testing Client Applications:** `MockRestServiceServer` cho các HTTP client của Spring. https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-client.html
- **RFC 9110 — HTTP Semantics:** 200/201/202/204/205/304, HEAD, Location, ETag và content negotiation. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** định dạng body lỗi phù hợp cho ánh xạ error contract. https://www.rfc-editor.org/rfc/rfc9457

**Điểm cần nhớ:** `retrieve()` chọn cách xử lý response, còn thao tác kết thúc quyết định kết quả mà ứng dụng nhận: **`body` = dữ liệu; `toEntity` = status + headers + dữ liệu; `toBodilessEntity` = status + headers**. Cả ba đều sử dụng HTTP transport đồng bộ và status handlers, nên độ tin cậy còn phụ thuộc hợp đồng API, timeout, retry an toàn, quản lý kết nối và kiểm thử.
