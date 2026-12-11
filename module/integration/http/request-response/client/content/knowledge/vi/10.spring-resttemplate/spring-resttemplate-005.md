# HttpMessageConverter và chuyển đổi nội dung trong Spring RestTemplate

## 1. Vì sao chuyển đổi nội dung quyết định một HTTP client có đáng tin cậy?

Khi gọi dịch vụ từ xa, ứng dụng Java thường làm việc với các DTO như `BookDto`, `OrderRequest` hoặc `ProblemDetail`, còn HTTP truyền header và chuỗi byte. Ở giữa hai thế giới đó, **`HttpMessageConverter`** chịu trách nhiệm chuyển đối tượng Java thành HTTP request body và đọc HTTP response body thành kiểu dữ liệu Java mà caller yêu cầu.

Một lời gọi có thể dùng đúng URL, HTTP method, timeout và token nhưng vẫn thất bại vì:

- Request đặt `Content-Type: application/json` mà body thực tế không phải JSON.
- Server trả `Content-Type: text/plain` dù body là JSON, làm converter không phù hợp với DTO.
- Client yêu cầu `List<BookDto>` nhưng chỉ cung cấp `List.class`, khiến phần tử trở thành `Map` thay vì DTO.
- Jackson không biết đọc một kiểu ngày giờ hoặc property trong payload.
- Form URL-encoded bị nhầm với multipart upload.
- Client cần response lỗi chi tiết nhưng error handler đã ném exception trước khi chạy converter dành cho response thành công.

Bài học thuộc chương **Spring RestTemplate** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Trong bối cảnh thiết kế HTTP client tin cậy cho ứng dụng tích hợp dịch vụ, chúng ta tập trung vào việc chọn, cấu hình và kiểm thử các converter khi làm việc với URI, header, HTTP method và response. Các phần về xử lý lỗi, xác thực, timeout, retry và quản lý kết nối được liên hệ đúng nơi ảnh hưởng đến body và hợp đồng API.

**Kết quả học tập:** sau bài này, bạn có thể giải thích luồng chuyển đổi request/response, phân biệt `Accept` và `Content-Type`, chọn converter cho JSON, text, byte, form và multipart, dùng generic type an toàn, tùy biến Jackson mà không làm hỏng cấu hình chung và kiểm thử phản hồi có content type bất thường.

> Phạm vi kỹ thuật: ví dụ sử dụng Java 17, Spring Framework 6.x và Spring Boot 3.x khi có nhắc đến Boot. Một số tên class, giá trị mặc định hoặc package có thể thay đổi giữa các phiên bản; đối chiếu API đang được dự án sử dụng. `RestTemplate` hoạt động đồng bộ; lớp converter không tự làm nó non-blocking.

## 2. Vị trí của HttpMessageConverter trong vòng đời lời gọi

```mermaid
flowchart TD
    A["Service gọi RestTemplate"] --> B["Tạo URI, headers, HttpEntity"]
    B --> C["Chọn converter có thể ghi kiểu Java / media type"]
    C --> D["Serialize request body thành bytes"]
    D --> E["ClientHttpRequestFactory gửi HTTP"]
    E --> F["Nhận status, headers, response body"]
    F --> G{"ResponseErrorHandler đánh giá status"}
    G -->|"4xx/5xx được coi là lỗi"| H["Ném exception và lưu thông tin lỗi"]
    G -->|"Được xử lý tiếp"| I{"Có body và kiểu nhận phù hợp?"}
    I -->|"Có"| J["Chọn converter đọc body"]
    J --> K["Deserialize thành DTO, String, byte[]..."]
    I -->|"Không có body"| L["Kết quả body có thể là null"]
    H --> M["Adapter ánh xạ lỗi miền"]
    K --> N["Service xử lý dữ liệu"]
    L --> N
```

Các thành phần có vai trò riêng:

| Thành phần | Công việc |
|---|---|
| `RestTemplate` | Điều phối HTTP method, URI, request/response extraction, error handling |
| `HttpMessageConverter<T>` | Đọc/ghi **body** giữa Java object và dữ liệu HTTP |
| `ClientHttpRequestFactory` | Cung cấp HTTP transport; quản lý kết nối và timeout tùy implementation |
| `ClientHttpRequestInterceptor` | Can thiệp request/response, thường cho auth, tracing, logging |
| `ResponseErrorHandler` | Quyết định status có là lỗi và cách báo lỗi |
| Jackson/codec bên dưới | Parse/serialize JSON, XML... theo cấu hình converter |

**HttpMessageConverter không tự** đặt timeout, retry, connection pool hay chính sách HTTP status. Nó cũng không quyết định URI cuối cùng. Một hệ thống cần phối hợp đúng tất cả các tầng này.

Đối với response, nhiều thao tác `RestTemplate` kiểm tra status qua error handler trước khi giải mã thành DTO thành công. Với error handler mặc định, 4xx/5xx thường khiến caller nhận exception chứa status/header/body thô.

## 3. Hợp đồng của HttpMessageConverter

Giao diện `org.springframework.http.converter.HttpMessageConverter<T>` cung cấp các thao tác cốt lõi sau:

- `canRead(Class<?> clazz, MediaType mediaType)`: converter có thể đọc response body thành kiểu Java đó với media type này không?
- `canWrite(Class<?> clazz, MediaType mediaType)`: converter có thể ghi đối tượng Java thành body với media type này không?
- `getSupportedMediaTypes()`: các media type được converter quảng bá hỗ trợ.
- `read(...)`: đọc body HTTP thành đối tượng Java.
- `write(...)`: ghi đối tượng ra HTTP body.

Một số implementation còn hỗ trợ kiểu generic qua `GenericHttpMessageConverter` hoặc các khả năng mở rộng khác. Điều đó quan trọng với `List<BookDto>`, `Map<String, BookDto>` và các kiểu lồng nhau.

### 3.1. Bộ chọn converter hoạt động theo hai chiều

Khi **gửi request có body**, Spring dựa trên kiểu đối tượng, media type được cấu hình và converter đã đăng ký để tìm một bộ có thể ghi; thông thường nó thử các converter theo thứ tự trong danh sách. Converter được chọn tạo byte và thiết lập header liên quan nếu chưa có.

Khi **đọc response**, Spring xem kiểu kết quả caller yêu cầu và media type trong `Content-Type` của response để tìm converter đọc phù hợp. Với kết quả generic, thông tin kiểu đầy đủ được dùng khi phương thức gọi hỗ trợ `ParameterizedTypeReference`.

```mermaid
flowchart LR
    A["Java object + request Content-Type"] --> B{"converter.canWrite(...)"}
    B -->|Phù hợp| C["HTTP request body bytes"]
    D["HTTP response Content-Type + Java target type"] --> E{"converter.canRead(...)"}
    E -->|Phù hợp| F["Java DTO / collection / String"]
    B -->|Không bộ nào phù hợp| G["Lỗi chuyển đổi request"]
    E -->|Không bộ nào phù hợp| H["Lỗi chuyển đổi response"]
```

Không phải converter nào cũng hỗ trợ cả request lẫn response cho mọi media type. **Thứ tự converter có ý nghĩa** khi nhiều converter cùng nhận xử lý một loại Java/media type. Việc thêm một converter quá rộng ở đầu danh sách có thể chặn converter chuẩn được chọn.

### 3.2. Accept khác Content-Type

| Header | Mô tả | Ví dụ |
|---|---|---|
| `Content-Type` trong **request** | Media type của body mà client **đang gửi** | `application/json`, `application/x-www-form-urlencoded` |
| `Accept` trong **request** | Các media type của response mà client **muốn nhận** | `application/json`, `application/problem+json` |
| `Content-Type` trong **response** | Media type của body mà server **đã trả** | `application/json; charset=UTF-8` |
| `Content-Encoding` | Cách mã hóa nội dung như nén HTTP, khác với JSON/XML converter | `gzip` |

**Ví dụ:** POST JSON nhưng muốn nhận văn bản thuần thì request có thể đặt `Content-Type: application/json` và `Accept: text/plain`. Không có quy tắc rằng hai header phải bằng nhau.

Nếu server bỏ qua `Accept` và trả media type khác, kết quả phụ thuộc vào kiểu Java đích và các converter đã đăng ký; client cần xử lý bất tương thích theo hợp đồng. Mã HTTP `406 Not Acceptable` và `415 Unsupported Media Type` liên quan trực tiếp đến thương lượng định dạng, nhưng không thể suy ra chính xác nguyên nhân chỉ từ phía client nếu chưa xem response/hợp đồng.

## 4. Các converter thường gặp trong RestTemplate

`RestTemplate` mặc định đăng ký một tập converter cơ bản; những converter phụ thuộc JSON/XML/JAXB có thể được thêm **khi dependency tương ứng có trên classpath**. Spring Boot có thể tự cấu hình thêm qua builder và customizer. Vì vậy, đừng giả định mọi ứng dụng có danh sách giống hệt nhau.

| Converter | Kiểu dữ liệu thường dùng | Media type thường dùng | Ghi chú |
|---|---|---|---|
| `ByteArrayHttpMessageConverter` | `byte[]` | `application/octet-stream` và loại byte phù hợp | Đọc/ghi byte trực tiếp, cần giới hạn kích thước ở tầng caller |
| `StringHttpMessageConverter` | `String` | `text/plain`; có thể nhận nhiều media type | Đọc/ghi nội dung text, không tự parse JSON thành DTO |
| `ResourceHttpMessageConverter` | `Resource` | File/resource theo hợp đồng | Hữu ích khi làm việc với dữ liệu dạng resource |
| `FormHttpMessageConverter` | `MultiValueMap` | `application/x-www-form-urlencoded`, `multipart/form-data` khi ghi phù hợp | Đóng gói form field và các part |
| `AllEncompassingFormHttpMessageConverter` | Form và multipart | Form và multipart | Có thể tận dụng converter JSON/XML cho từng part nếu dependency có mặt |
| `MappingJackson2HttpMessageConverter` | DTO, collection, map | `application/json`, `application/*+json` | Dùng Jackson, có điều kiện về classpath/cấu hình |
| XML/JAXB converter | POJO/XML hoặc đối tượng JAXB | `application/xml`, `text/xml` tùy converter | Cần dependency và contract XML thích hợp |

Ví dụ xem danh sách **thực tế** trong ứng dụng:

```java
RestTemplate template = new RestTemplate();

for (HttpMessageConverter<?> converter : template.getMessageConverters()) {
    System.out.println(
        converter.getClass().getSimpleName() + " -> "
            + converter.getSupportedMediaTypes()
    );
}
```

Danh sách này hữu ích khi chẩn đoán vì sao JSON parse thất bại hoặc converter bất ngờ được chọn. Khi có nhiều `RestTemplate` được cấu hình khác nhau trong ứng dụng, phải kiểm tra đúng instance đang thực hiện request.

### 4.1. Converter được chọn theo **kiểu đích**, không chỉ nhìn JSON

Giả sử server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP"}
```

Hai lời gọi sau có ý nghĩa khác nhau:

```java
BookDto book = template.getForObject(
    "https://catalog.example/books/{id}",
    BookDto.class, "b-42"
);

String raw = template.getForObject(
    "https://catalog.example/books/{id}",
    String.class, "b-42"
);
```

Với `BookDto.class`, JSON converter thích hợp giải mã object. Với `String.class`, text converter có thể đọc nội dung JSON thành **chuỗi thô**, không tự chuyển thành `BookDto`. Kết quả hợp lệ về transport vẫn có thể sai kỳ vọng của code nghiệp vụ.

## 5. Đọc JSON từ response thành DTO

### 5.1. Định nghĩa DTO và GET đơn giản

Ví dụ dùng Java record:

```java
public record BookDto(String id, String title, BigDecimal price) {}
```

Lời gọi:

```java
RestTemplate template = new RestTemplate();

BookDto book = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);

if (book == null) {
    throw new IllegalStateException("Upstream response has no body");
}
```

`getForObject` phù hợp trường hợp response nhỏ, đơn giản và không cần xem status/headers. `null` có thể xuất hiện khi body trống hoặc response không có nội dung; cách xử lý phải dựa trên hợp đồng của endpoint. Không phải mọi response thành công đều chứa JSON.

### 5.2. GET với Accept và kiểm tra metadata

Khi cần header, status và nội dung cụ thể:

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_JSON));
headers.set("X-Correlation-Id", correlationId);

HttpEntity<Void> entity = new HttpEntity<>(headers);

ResponseEntity<BookDto> response = template.exchange(
    "https://catalog.example/api/books/{id}",
    HttpMethod.GET,
    entity,
    BookDto.class,
    "b-42"
);

HttpStatusCode status = response.getStatusCode();
String etag = response.getHeaders().getETag();
BookDto body = response.getBody();
```

`HttpEntity` chứa header và body gửi đi (ở đây body rỗng); `ResponseEntity` thêm status và response headers. Không sử dụng `Content-Type` của request GET để thay thế `Accept`.

### 5.3. JSON array và ParameterizedTypeReference

Với JSON array:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":12.5},
  {"id":"b-43","title":"Networking","price":18.0}
]
```

Nếu gọi bằng `List.class`, Java generic type bị xóa ở runtime và phần tử thường thành `LinkedHashMap` (tùy converter). Tránh ép kiểu từng phần tử sang `BookDto`.

Đúng hơn, dùng `ParameterizedTypeReference`:

```java
ParameterizedTypeReference<List<BookDto>> bookListType =
    new ParameterizedTypeReference<>() {};

ResponseEntity<List<BookDto>> response = template.exchange(
    "https://catalog.example/api/books",
    HttpMethod.GET,
    HttpEntity.EMPTY,
    bookListType
);

List<BookDto> books = response.getBody();
if (books == null) {
    books = List.of();
}
```

Ở đây `List.of()` chỉ là chính sách ví dụ khi response không có body; với API cam kết luôn có JSON array, thiếu body nên được báo lỗi hợp đồng thay vì lặng lẽ đổi thành danh sách rỗng. `ParameterizedTypeReference` cũng hữu ích cho `ApiPage<BookDto>` hoặc `Map<String, List<BookDto>>`.

### 5.4. JSON deserialization và dữ liệu ngoài hợp đồng

Các vấn đề hay gặp:

- JSON field đặt tên khác Java field, cần `@JsonProperty` hoặc naming strategy.
- Ngày giờ dạng ISO-8601 cần module/configuration Jackson phù hợp, đặc biệt với `java.time`.
- JSON `null` khác với field không xuất hiện; hai trạng thái này có thể cần phân biệt theo nghiệp vụ.
- Số tiền cần kiểu `BigDecimal` thay vì tự động qua `double` nếu yêu cầu chính xác thập phân.
- Unknown property: policy bỏ qua hay từ chối phải được thống nhất để tránh ẩn lỗi thay đổi schema.
- Object đa hình, enum mới hoặc field bắt buộc có thể gây lỗi parse/validation.

Bản chất những lỗi này là **không khớp hợp đồng dữ liệu**, không có nghĩa TCP/HTTP failed. Retry nguyên request hiếm khi sửa được chúng.

## 6. Gửi JSON từ đối tượng Java

### 6.1. POST DTO thành JSON

```java
public record CreateBookRequest(String title, BigDecimal price) {}

CreateBookRequest payload =
    new CreateBookRequest("HTTP Client", new BigDecimal("25.90"));

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<CreateBookRequest> entity =
    new HttpEntity<>(payload, headers);

ResponseEntity<BookDto> response = template.exchange(
    "https://catalog.example/api/books",
    HttpMethod.POST,
    entity,
    BookDto.class
);

BookDto created = response.getBody();
URI location = response.getHeaders().getLocation();
```

Ở bước ghi request, Jackson converter phù hợp chuyển `CreateBookRequest` thành JSON. Ở bước đọc response, JSON converter phù hợp chuyển response body thành `BookDto`. Hai chiều chuyển đổi có thể dùng cùng converter nhưng có các quyết định độc lập về type và media type.

Server có thể trả 201 Created cùng `Location`, 200, 202 hoặc 204 tùy hợp đồng. Nếu 204 không có body, `created` có thể `null`; không được giả định server luôn trả JSON chỉ vì client đã gửi JSON.

### 6.2. Cẩn thận khi gửi String kèm application/json

Ví dụ dễ nhầm:

```java
String payload = "{\"title\":\"HTTP Client\"}";

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

HttpEntity<String> entity = new HttpEntity<>(payload, headers);
template.postForEntity(url, entity, Void.class);
```

`StringHttpMessageConverter` có thể chọn kiểu `String` và ghi chuỗi có sẵn trực tiếp ra body. Nó **không** nhất thiết serialize chuỗi thành giá trị chuỗi JSON có dấu ngoặc kép và escape theo cách bạn kỳ vọng. Nếu truyền chuỗi không phải JSON hợp lệ nhưng gắn `application/json`, header sẽ mô tả sai body.

**Quy tắc:** truyền DTO khi muốn serializer tạo JSON; chỉ gửi JSON String thô khi chủ động quản lý format/encoding và đã kiểm tra payload hợp lệ.

## 7. Đọc và ghi các định dạng không phải JSON

### 7.1. Text đơn giản

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.TEXT_PLAIN));

ResponseEntity<String> response = template.exchange(
    "https://catalog.example/api/status",
    HttpMethod.GET,
    new HttpEntity<>(headers),
    String.class
);

String statusText = response.getBody();
```

`StringHttpMessageConverter` chuyển body thành Java String. Encoding của text phụ thuộc charset trong response và cấu hình converter; không nên mặc định mọi dịch vụ đều trả UTF-8 nếu thiếu charset. Với payload giao tiếp quan trọng, chuẩn hóa charset tại contract và test ký tự tiếng Việt/Unicode.

### 7.2. Dữ liệu nhị phân

```java
HttpHeaders headers = new HttpHeaders();
headers.setAccept(List.of(MediaType.APPLICATION_OCTET_STREAM));

ResponseEntity<byte[]> response = template.exchange(
    "https://files.example/api/export/{id}",
    HttpMethod.GET,
    new HttpEntity<>(headers),
    byte[].class,
    exportId
);

byte[] bytes = response.getBody();
```

`ByteArrayHttpMessageConverter` đọc toàn bộ body vào bộ nhớ. Chỉ dùng khi biết kích thước nhỏ hoặc đã có giới hạn response. Với file lớn, cân nhắc `RestTemplate.execute(...)` và xử lý `ClientHttpResponse.getBody()` như stream ngay trong callback, hoặc client hỗ trợ streaming phù hợp.

Mẫu ý tưởng **đọc stream khi response còn mở**:

```java
template.execute(
    "https://files.example/api/export/{id}",
    HttpMethod.GET,
    request -> request.getHeaders()
        .setAccept(List.of(MediaType.APPLICATION_OCTET_STREAM)),
    response -> {
        try (InputStream in = response.getBody();
             OutputStream out = Files.newOutputStream(destination)) {
            in.transferTo(out);
        }
        return null;
    },
    exportId
);
```

Mã minh họa lược bỏ xử lý status, kiểm soát kích thước và rollback file khi tải lỗi. Với RestTemplate, response/connection có thể được đóng sau khi callback trả về, nên **không** trả một `InputStream` chưa đọc hết ra ngoài callback. Khi tạo file tải xuống, xác minh độ dài/checksum theo hợp đồng nếu cần và luôn đóng stream.

### 7.3. Form URL-encoded

Khi endpoint nhận `application/x-www-form-urlencoded`, gửi `MultiValueMap<String, String>`:

```java
MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
form.add("grant_type", "client_credentials");
form.add("scope", "catalog.read");

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_FORM_URLENCODED);
headers.setAccept(List.of(MediaType.APPLICATION_JSON));

HttpEntity<MultiValueMap<String, String>> entity =
    new HttpEntity<>(form, headers);

ResponseEntity<TokenResponse> response = template.exchange(
    "https://auth.example/oauth/token",
    HttpMethod.POST,
    entity,
    TokenResponse.class
);
```

`TokenResponse` là DTO ví dụ. Endpoint thực tế cần cơ chế client authentication, TLS, token handling và redaction phù hợp; không hardcode credential vào source/log. Form converter encode key/value theo format URL-encoded. Nó **không** tự biến `MultiValueMap` thành JSON chỉ vì các trường trông như object.

### 7.4. Multipart/form-data

Multipart có thể gửi text field và file cùng một request:

```java
MultiValueMap<String, Object> parts = new LinkedMultiValueMap<>();
parts.add("description", "Ảnh minh họa");

FileSystemResource attachment =
    new FileSystemResource(Path.of("/data/book-cover.png"));
parts.add("file", attachment);

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.MULTIPART_FORM_DATA);

HttpEntity<MultiValueMap<String, Object>> entity =
    new HttpEntity<>(parts, headers);

ResponseEntity<UploadResult> result = template.exchange(
    "https://files.example/api/uploads",
    HttpMethod.POST,
    entity,
    UploadResult.class
);
```

Ví dụ dùng path nội bộ giả định và lược bỏ xử lý an toàn khi đọc file. Với `FileSystemResource`, converter có thể lấy filename. Nếu dùng `ByteArrayResource`, cần cung cấp filename phù hợp khi API server yêu cầu; mặc định một số resource không có tên file.

**Không tự đặt multipart boundary trong header**. Converter sẽ sinh boundary phù hợp khi ghi body. Nếu tự ghi `Content-Type: multipart/form-data; boundary=...` mà không đồng bộ với byte thực tế, server khó hoặc không thể parse các part.

Mỗi part có thể có content type riêng qua `HttpEntity<?>`. Khi upload dữ liệu lớn, xem kỹ cơ chế streaming/buffering của request factory và giới hạn kích thước ở client/server; không giả định mọi converter luôn stream không giữ toàn bộ body trong bộ nhớ.

## 8. Tùy biến Jackson và converter đúng cách

### 8.1. Chọn cấu hình ở một nơi

Trong Spring Boot, Jackson `ObjectMapper` thường được quản lý tập trung để tích hợp module, naming strategy, time format và các quy ước serialization. Nếu bạn thay bằng `new ObjectMapper()` không đồng bộ, converter có thể mất khả năng hỗ trợ `java.time` hoặc chính sách JSON chung.

Ví dụ trên **Spring Boot 3.x** khi đã có `RestTemplateBuilder` và bean `ObjectMapper`:

```java
@Configuration
class CatalogClientConfig {

    @Bean
    RestTemplate catalogRestTemplate(
            RestTemplateBuilder builder,
            ObjectMapper objectMapper) {

        RestTemplate template = builder.build();

        template.getMessageConverters().stream()
            .filter(MappingJackson2HttpMessageConverter.class::isInstance)
            .map(MappingJackson2HttpMessageConverter.class::cast)
            .forEach(converter ->
                converter.setObjectMapper(objectMapper));

        return template;
    }
}
```

Cấu hình này thực hiện tại startup, **trước khi dùng template đồng thời**. Trường hợp Boot đã tự áp dụng `ObjectMapper` chuẩn thì không cần chỉnh thêm; ví dụ chỉ minh họa cách đảm bảo các converter JSON dùng mapper được quản lý. Tùy phiên bản Spring, converter JSON có thể có tên/API khác; kiểm tra danh sách thực tế trước khi áp dụng.

Khi cần thay converter, ưu tiên tùy biến converter sẵn có hoặc sửa danh sách có chọn lọc. **Không** gọi `template.setMessageConverters(List.of(customJsonConverter))` nếu vẫn cần text, byte, form, multipart: cách đó xóa khả năng chuyển đổi còn lại.

### 8.2. Jackson modules và định dạng ngày giờ

Nếu DTO có:

```java
record AuditEvent(
    String id,
    Instant occurredAt,
    LocalDate businessDate
) {}
```

Ứng dụng cần Jackson hỗ trợ `java.time`, thường qua `jackson-datatype-jsr310` hoặc cấu hình mặc định của Spring Boot khi classpath phù hợp. Ví dụ mapper Java thuần:

```java
ObjectMapper mapper = JsonMapper.builder()
    .addModule(new JavaTimeModule())
    .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS)
    .build();
```

Việc tắt timestamp chỉ là lựa chọn định dạng minh họa; contract có thể yêu cầu epoch millis, ISO-8601 hoặc quy ước timezone khác. Hãy xác định chính xác trong API schema rồi cấu hình ở một nơi. Tránh đổi mapper dùng chung giữa các request khi ứng dụng đang chạy.

### 8.3. Converter tùy chỉnh: chỉ khi thật sự cần

Một `HttpMessageConverter` tùy chỉnh có ích nếu API dùng format không có converter sẵn, ví dụ binary protocol nội bộ hoặc dữ liệu phân tách bằng dấu đặc biệt. Có thể kế thừa `AbstractHttpMessageConverter<T>` và triển khai `supports`, `readInternal`, `writeInternal`.

Tuy nhiên, nếu response là JSON với vendor media type như `application/vnd.catalog.v2+json`, converter Jackson thường đã hỗ trợ các media type `application/*+json`. Hãy thử media type thực tế trước khi viết converter mới.

Một converter tự viết phải giải quyết đầy đủ:

- Kiểu Java được hỗ trợ và media type chính xác.
- Charset, field format và giới hạn kích thước.
- Lỗi parse, exception có nghĩa và dữ liệu nhạy cảm.
- Khả năng streaming và bộ nhớ.
- Test round-trip, body trống, malformed data và content negotiation.

Nếu một converter tuyên bố đọc được mọi object và mọi media type, nó có thể được chọn quá sớm và làm hỏng khả năng dùng converter khác.

### 8.4. Thứ tự converter có thể thay đổi hành vi

Ví dụ `StringHttpMessageConverter` và `MappingJackson2HttpMessageConverter` đều có thể tương tác với request/response mang nội dung JSON theo những cách khác nhau, tùy kiểu Java caller yêu cầu. Đặt một converter tùy chỉnh ở đầu danh sách cần có chủ đích và kiểm thử cả trường hợp đọc lẫn ghi.

Để tránh lỗi cấu hình âm thầm:

1. In ra class name và supported media types lúc khởi tạo.
2. Gửi request với DTO, String và byte[] ở các media type cần hỗ trợ.
3. Nhận response với `application/json`, `text/plain`, `application/problem+json` và Content-Type sai.
4. Kiểm tra kiểu đối tượng cuối cùng và byte request thực tế.
5. Kiểm tra converter không làm thay đổi endpoint khác dùng chung client.

## 9. Lỗi chuyển đổi nội dung khác với lỗi HTTP

Có ít nhất bốn nhóm sự cố riêng:

| Nhóm | Ví dụ | Hành động |
|---|---|---|
| HTTP status error | 400, 401, 404, 409, 422, 500 | Đọc status/header/error body; ánh xạ theo hợp đồng |
| Không có converter phù hợp | Server trả `text/html` nhưng caller mong `BookDto` | Kiểm tra `Content-Type`, kiểu đích, converter list và API contract |
| Converter parse thất bại | JSON hỏng, enum lạ, ngày không parse được | Điều tra schema/payload, cấu hình Jackson và version |
| Transport failure | DNS/TLS/timeout/reset | Phân loại mạng riêng; không coi là JSON parse error |

### 9.1. 4xx/5xx và DefaultResponseErrorHandler

Với `RestTemplate` mặc định, response 4xx/5xx thường được phát hiện qua `DefaultResponseErrorHandler` và báo bằng các exception như `HttpClientErrorException` hoặc `HttpServerErrorException`, đều mang status, headers và nội dung lỗi.

```java
try {
    BookDto book = template.getForObject(
        "https://catalog.example/api/books/{id}",
        BookDto.class,
        "missing-id"
    );
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    HttpHeaders headers = ex.getResponseHeaders();
    String errorBody = ex.getResponseBodyAsString();

    // Dựa vào status và schema công khai để ánh xạ lỗi miền.
    // Không ghi errorBody nguyên văn vào log production.
    handleRemoteHttpError(status, headers, errorBody);
}
```

Đừng mặc định converter dùng cho `BookDto` cũng đã parse body của response lỗi thành DTO. Phần decode lỗi có thể được thực hiện riêng qua `ObjectMapper` hoặc policy chuyển đổi lỗi thống nhất.

Với API trả `application/problem+json` theo RFC 9457, nên phân loại bằng HTTP status và `type`/mã lỗi ổn định; `detail` phục vụ con người và có thể thay đổi. Nếu error body sai schema, giữ lại status HTTP thực tế và request ID thay vì để exception JSON parse che mất nguyên nhân gốc.

### 9.2. Content-Type không khớp kiểu đích

Một API cam kết JSON DTO nhưng trả trang HTML khi proxy gặp lỗi:

```http
HTTP/1.1 200 OK
Content-Type: text/html

<html><body>Temporarily unavailable</body></html>
```

`RestTemplate` có thể báo lỗi không tìm thấy converter đọc kiểu `BookDto` từ `text/html`, thay vì trả một `BookDto` lỗi. Chẩn đoán nên kiểm tra:

- Status code thực tế.
- `Content-Type` server gửi.
- Response body đã được che dữ liệu nhạy cảm.
- Kiểu Java mong đợi.
- Các converter trong template.
- Proxy/gateway có thay đổi response hay không.

**Không** khắc phục bằng cách khai báo Jackson hỗ trợ `text/html` trên toàn hệ thống khi API vốn phải trả JSON. Điều đó có thể che giấu bug server và khiến các response HTML không mong đợi được xử lý sai.

### 9.3. Phản hồi không có body

`204 No Content` và nhiều kết quả `HEAD` không có response body theo ngữ nghĩa HTTP. Một số endpoint khác cũng có thể trả body rỗng. Khi phương thức nhận yêu cầu `BookDto.class`, kết quả body có thể là `null`.

Thiết kế adapter phải phân biệt “endpoint cho phép body rỗng” với “endpoint cam kết có body nhưng trả thiếu”. Tránh chuyển `null` thành DTO mặc định trong mọi tình huống, vì làm mất tín hiệu vi phạm hợp đồng.

### 9.4. Khi nào retry?

- JSON hỏng, enum không tương thích, không có converter hoặc Content-Type sai thường là **contract/configuration issue**; retry cùng request không khắc phục nguyên nhân.
- 4xx cần xử lý theo hợp đồng, ví dụ 401 xác thực lại có giới hạn, 409 giải quyết xung đột, 422 sửa payload.
- Timeout mạng hoặc 502/503/504 có thể tạm thời, nhưng retry cần idempotency, giới hạn attempt, backoff, jitter và tổng deadline.
- Timeout sau POST **không chứng minh** server chưa ghi dữ liệu; cần idempotency key hoặc đối soát.

## 10. Các yếu tố vận hành liên quan đến converter

### 10.1. Request/response body có thể lớn

Converter có thể tạo cả byte array hoặc object graph lớn trong bộ nhớ. Đối với API trả hàng nghìn bản ghi, cần:

- Giới hạn tối đa kích thước payload theo hợp đồng.
- Phân trang hoặc lọc trường khi có thể.
- Dùng cơ chế streaming phù hợp với dữ liệu lớn.
- Tránh log nguyên body.
- Theo dõi latency deserialize và GC/memory khi tải tăng.

`RestTemplate` là API đồng bộ; nếu yêu cầu streaming lâu dài/SSE với fan-out rất lớn, hãy đánh giá `WebClient` hoặc thiết kế khác, thay vì giả định chỉ đổi converter là đủ.

### 10.2. Timeout và connection pooling không do converter đảm nhiệm

Connect, read và pool-acquire timeout thuộc transport/request factory. Một converter parse JSON lớn có thể tốn CPU sau lúc nhận dữ liệu; connect timeout không giới hạn giai đoạn này. Deadline nghiệp vụ cần bao gồm cả chờ HTTP và decode/validation nếu thao tác yêu cầu.

RestTemplate hoặc các request factory nên được dùng lại theo vòng đời ứng dụng. Không tạo client/pool/converter mới cho mỗi request; tránh thay đổi danh sách converter khi đang có nhiều lời gọi đồng thời.

### 10.3. Charset, nén và an toàn dữ liệu

- HTTP `Content-Type` với charset phù hợp ảnh hưởng tới text; JSON hiện đại thường dùng UTF-8 theo quy ước JSON.
- `Content-Encoding: gzip` là nén ở tầng HTTP/transport; việc có tự giải nén phụ thuộc transport, không được nhầm với Jackson converter.
- Một response lỗi hoặc JSON từ upstream là **dữ liệu không đáng tin**: kiểm tra giới hạn độ sâu, kích thước và field quan trọng khi cần.
- Không đưa access token, cookie, PII, body thô hoặc stack trace vào log/metric.
- Kiểm soát URL do bên ngoài cung cấp để tránh SSRF, kể cả khi body JSON hoàn toàn hợp lệ.

## 11. Kiểm thử chọn converter và hợp đồng nội dung

Chỉ unit test service với một `BookDto` giả không chứng minh RestTemplate gửi đúng Content-Type hay deserialize đúng response. Cần test ở biên HTTP. `MockRestServiceServer` phù hợp cho kiểm thử ngắn với RestTemplate; WireMock/MockWebServer hữu ích khi cần hành vi socket/transport thật.

### 11.1. Test GET JSON thành DTO

```java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
    MockRestServiceServer.bindTo(template).build();

server.expect(requestTo(
        "https://catalog.example/api/books/b-42"))
    .andExpect(method(HttpMethod.GET))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\",\"price\":25.90}",
        MediaType.APPLICATION_JSON
    ));

BookDto actual = template.getForObject(
    "https://catalog.example/api/books/{id}",
    BookDto.class,
    "b-42"
);

assertNotNull(actual);
assertEquals("b-42", actual.id());
server.verify();
```

Ví dụ lược bỏ imports, JUnit setup và các hàm test được import tĩnh. Test chứng minh JSON có thể được chuyển thành `BookDto` đúng, nhưng chưa chứng minh timeout/DNS/TLS hoạt động; các tình huống mạng cần server/proxy thật hoặc fault injection.

### 11.2. Test POST có request JSON đúng

```java
RestTemplate template = new RestTemplate();
MockRestServiceServer server =
    MockRestServiceServer.bindTo(template).build();

server.expect(requestTo("https://catalog.example/api/books"))
    .andExpect(method(HttpMethod.POST))
    .andExpect(header(
        HttpHeaders.CONTENT_TYPE,
        org.hamcrest.Matchers.startsWith("application/json")
    ))
    .andExpect(content().json("""
        {"title":"HTTP Client","price":25.90}
        """))
    .andRespond(withSuccess(
        "{\"id\":\"b-42\",\"title\":\"HTTP Client\",\"price\":25.90}",
        MediaType.APPLICATION_JSON
    ));

HttpHeaders headers = new HttpHeaders();
headers.setContentType(MediaType.APPLICATION_JSON);

template.postForEntity(
    "https://catalog.example/api/books",
    new HttpEntity<>(
        new CreateBookRequest("HTTP Client", new BigDecimal("25.90")),
        headers
    ),
    BookDto.class
);

server.verify();
```

`content().json(...)` giúp so cấu trúc JSON thay vì phụ thuộc thứ tự field; cần dependency test matcher phù hợp với phiên bản Spring. `Content-Type` có thể kèm charset hoặc tham số, vì thế matcher nên chịu được tham số hợp lệ.

### 11.3. Ma trận test cần có

| Tình huống | Giả lập | Xác minh |
|---|---|---|
| JSON object hợp lệ | 200 + application/json | Deserialize đúng DTO |
| JSON array generic | 200 + application/json | `List<BookDto>` chứa DTO thay vì Map |
| JSON lỗi cú pháp | 200 + JSON sai | Báo lỗi decode, không trả dữ liệu giả |
| Sai Content-Type | 200 + text/html | Báo mismatch theo policy, không nuốt lỗi |
| Empty body | 204 | Ánh xạ body rỗng theo contract |
| Unicode/charset | text/plain và ký tự tiếng Việt | Không mất hoặc sai ký tự |
| JSON có field mới | Extra property | Policy unknown field hoạt động đúng |
| JSON có Instant/LocalDate | ISO-8601 | Jackson module/date policy đúng |
| Form URL-encoded | POST + MultiValueMap | Content-Type và bytes form đúng |
| Multipart | POST có file và text part | Boundary, filename, part headers đúng |
| Body lớn | Payload có kích thước giới hạn | Không vượt memory budget, lỗi rõ |
| 400 + Problem Details | Lỗi từ upstream | Giữ status/error code, không parse như success DTO |
| 404 body trống | Lỗi không có JSON | Fallback vẫn giữ status |
| 500 trả HTML | Gateway response | Không lộ HTML thô trong thông báo người dùng |

### 11.4. Test hành vi thật của transport

`MockRestServiceServer` mô phỏng request/response trong tầng Spring, nên không tự kiểm chứng DNS, TCP, TLS handshake, read timeout hay connection pool. Với các tình huống sau, dùng HTTP stub server hoặc fault injection:

- Server chờ lâu trước khi gửi response headers.
- Gửi headers nhanh nhưng truyền body rất chậm.
- Cắt kết nối giữa JSON khiến response không hoàn chỉnh.
- Trả body lớn làm lộ chi phí memory/deserialize.
- Trả redirect và thay đổi host/Content-Type.
- Trả status không thành công cùng Problem Details hoặc HTML từ proxy.

Quan sát cả HTTP status, loại exception, thời gian chờ, số attempt và connection cleanup. Không viết test chỉ assert “có exception” vì nó không xác định lỗi nằm ở transport hay converter.

## 12. Quy trình chẩn đoán lỗi chuyển đổi trong production

Khi xuất hiện lỗi “Could not extract response”, “no suitable HttpMessageConverter” hoặc mapping exception, thực hiện theo thứ tự:

1. **Xác định request:** HTTP method, route template, request DTO type và `Content-Type` thực tế.
2. **Xác định response:** status, `Content-Type` thực tế, có body hay không, kích thước và format.
3. **Kiểm tra kiểu Java đích:** `BookDto`, `String`, `List<BookDto>` hay `byte[]`; generic type có được bảo toàn không?
4. **Kiểm tra converter list:** converter nào hỗ trợ media type và Java type tương ứng, thứ tự ra sao?
5. **Kiểm tra Jackson config:** JavaTimeModule, naming strategy, enum, unknown properties, field alias và date format.
6. **Phân biệt HTTP status error:** error handler có ném exception trước bước decode DTO thành công không?
7. **Đối chiếu upstream:** API/gateway có thay content type, schema, encoding hoặc trả HTML hay không?
8. **Bổ sung stub test:** tái hiện đúng header/body lỗi, xác minh mapping sau sửa.
9. **Đánh giá retry:** chỉ retry nếu có lý do tin lỗi mang tính tạm thời; không retry JSON parse failure theo mặc định.

Ví dụ: lỗi chỉ xuất hiện sau khi server đổi từ `application/json` sang `text/html` nhưng body vẫn chứa JSON. Giải pháp bền vững là sửa hoặc thống nhất lại hợp đồng Content-Type với server, có test bảo vệ. Thêm JSON converter xử lý toàn bộ `text/html` để “chạy qua” có thể che giấu các response HTML thật khi gateway lỗi.

## 13. Những hiểu lầm phổ biến

1. **“Content-Type trong request quyết định response server.”** Không. `Accept` đề xuất định dạng response; server quyết định/ghi `Content-Type` response.
2. **“Có Jackson dependency là mọi response đều parse được.”** Không. Kiểu Java, content type, schema và cấu hình converter vẫn phải phù hợp.
3. **“String.class sẽ tự trả DTO vì body là JSON.”** Không. Nó thường trả chuỗi thô.
4. **“List.class và List<BookDto> giống nhau.”** Không. Generic type có thể bị xóa và phần tử thành Map.
5. **“RestTemplate tự đổi mọi lỗi 4xx thành ProblemDetail.”** Không. Error handler mặc định thường ném exception trước luồng deserialize kết quả thành công.
6. **“Bỏ hết converter chỉ giữ JSON cho đơn giản.”** Cách đó làm hỏng text, byte, form và multipart.
7. **“Thêm Jackson converter là cải thiện timeout.”** Không. Network timeout thuộc request factory; JSON deserialize còn tốn CPU/memory.
8. **“Đọc file lớn bằng byte[] luôn an toàn.”** Không. Body có thể làm cạn memory; cần streaming và giới hạn.
9. **“Đặt Content-Type multipart thủ công kèm boundary là đủ.”** Boundary phải khớp chính xác nội dung multipart do converter tạo.
10. **“Retry sẽ sửa lỗi JSON sai schema.”** Hầu hết không; cần sửa hợp đồng hoặc cấu hình.

## 14. Checklist triển khai

- [ ] Endpoint định nghĩa rõ request và response media type, charset và body có bắt buộc không.
- [ ] Dùng DTO và `ParameterizedTypeReference` khi response có generic type.
- [ ] `Content-Type` request mô tả đúng byte thực tế, `Accept` phù hợp định dạng mong muốn.
- [ ] Jackson ObjectMapper được quản lý tập trung, hỗ trợ date/time và naming strategy theo contract.
- [ ] Không xóa các converter mặc định cần cho String, byte[], form, multipart.
- [ ] Không sửa danh sách converter sau khi RestTemplate đã phục vụ concurrent requests.
- [ ] Có giới hạn kích thước và chiến lược streaming cho response lớn.
- [ ] Phân biệt lỗi HTTP status, mismatch content type, parse failure và network failure.
- [ ] Error body được parse an toàn và giữ status code thực tế.
- [ ] Không log token, cookie, PII hoặc raw body nhạy cảm.
- [ ] Có kiểm thử JSON DTO, generic list, malformed JSON, empty body, form, multipart và non-JSON content type.
- [ ] Cấu hình timeout, connection reuse và retry ở tầng phù hợp, không nhầm với converter.

## 15. Câu hỏi tự kiểm tra

1. Vì sao một response có body JSON hợp lệ vẫn không đọc được thành `BookDto` nếu `Content-Type` là `text/html`?
2. Khi POST một `CreateBookRequest`, vai trò của `Content-Type`, `Accept` và converter khác nhau như thế nào?
3. Khi đọc JSON array, vì sao `List.class` dễ tạo `List<LinkedHashMap>`? Dùng API nào để giữ `List<BookDto>`?
4. Nếu `getForObject(url, String.class)` trả JSON dưới dạng String, đó có phải lỗi không? Khi nào nên dùng DTO class?
5. Nếu ứng dụng tự thay toàn bộ converter list bằng một Jackson converter, thao tác nào có thể hỏng?
6. Vì sao response 404 có Problem Details không được mặc định giải mã thành DTO thành công?
7. Khi gửi multipart file, boundary do bên nào tạo? Vì sao `ByteArrayResource` đôi khi cần cung cấp filename?
8. Một API trả ảnh 200 MB. Bạn chọn `byte[].class` hay streaming? Nêu rủi ro của từng cách.
9. JSON chứa `Instant` và `LocalDate` nhưng deserialize thất bại. Bạn kiểm tra những dependency và configuration nào?
10. Hãy thiết kế một test bảo đảm client không âm thầm chấp nhận response HTML khi contract yêu cầu JSON.

## 16. Tài liệu tham khảo

- **Spring Framework — REST Clients:** RestTemplate, request/response extraction, HTTP messages và cấu hình converter. https://docs.spring.io/spring-framework/reference/integration/rest-clients.html
- **Spring Framework — HTTP Message Conversion:** danh sách converter và khả năng đọc/ghi. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **Spring Framework — `HttpMessageConverter` Javadoc:** hợp đồng `canRead`, `canWrite`, `read`, `write`. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/converter/HttpMessageConverter.html
- **Spring Framework — `RestTemplate` Javadoc:** các phương thức `getForObject`, `exchange`, `execute` và converter list. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/client/RestTemplate.html
- **Spring Framework — `ParameterizedTypeReference` Javadoc:** biểu diễn generic type khi gọi API. https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/ParameterizedTypeReference.html
- **FasterXML Jackson — Databind:** JSON object mapping, cấu hình mapper và module. https://github.com/FasterXML/jackson-databind
- **RFC 9110 — HTTP Semantics:** Content-Type, Accept, Content-Encoding, HTTP status và representation. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** cách mô tả body lỗi chuẩn. https://www.rfc-editor.org/rfc/rfc9457

**Điểm cần nhớ:** `HttpMessageConverter` giải quyết chuyển đổi giữa **Java object và HTTP body**. Muốn chuyển đổi chính xác phải đồng bộ **Java type, request/response Content-Type, Accept, converter list và schema**; muốn client tin cậy còn phải kiểm soát lỗi HTTP, kích thước payload, timeout, retry, tài nguyên kết nối và kiểm thử contract thực tế.
