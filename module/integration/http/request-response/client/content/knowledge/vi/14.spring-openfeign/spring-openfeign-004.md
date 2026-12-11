# Encoder, Decoder và xử lý kiểu dữ liệu trả về trong Spring Cloud OpenFeign

## 1. Bài toán: interface Java không loại bỏ hợp đồng HTTP

Spring Cloud OpenFeign cho phép ứng dụng khai báo HTTP client bằng một interface Java có `@FeignClient`, `@GetMapping`, `@PostMapping` và các annotation kiểu Spring MVC. Thay vì tự gọi HTTP bằng `RestTemplate` hoặc `RestClient` tại từng vị trí, code nghiệp vụ gọi phương thức như `catalogClient.getBook("b-42")`.

Tuy nhiên, một phương thức Java có kiểu trả về `BookDto` không đủ để bảo đảm request đúng định dạng và response được giải mã chính xác. Một HTTP call thực tế vẫn cần chuyển đổi hai chiều:

1. **Encoder:** đưa request body Java thành byte theo `Content-Type`, ví dụ `CreateBookRequest` thành JSON.
2. **Decoder:** đọc HTTP response body thành kiểu Java khai báo, ví dụ JSON thành `BookDto` hoặc `List<BookDto>`.
3. **ErrorDecoder:** xử lý status không thành công theo cơ chế lỗi của Feign, thường chuyển 4xx/5xx thành exception thích hợp.

Nếu không phân biệt ba vai trò, lập trình viên dễ gặp lỗi như JSON bị gửi dưới dạng text sai, `List<Map>` thay vì `List<BookDto>`, mất `Location`/`ETag`, 404 bị coi là `null` một cách tùy tiện hoặc decoder lỗi bị retry như lỗi mạng.

Bài học thuộc chương **Spring Cloud OpenFeign** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Module tập trung thiết kế HTTP client tin cậy cho ứng dụng tích hợp: URI, header, phương thức, phản hồi, xác thực, timeout, retry, connection pooling, quan sát và kiểm thử mạng bất thường. Phần này đi sâu vào **Encoder, Decoder và kiểu dữ liệu trả về**, đồng thời chỉ ra liên hệ với các tầng bên ngoài việc chuyển đổi nội dung.

**Kết quả học tập:** sau bài này bạn có thể đọc luồng Feign từ interface đến transport và ngược lại; chọn kiểu trả về phù hợp với response; cấu hình converter mà không làm mất tính năng mặc định; xử lý 404/204 và lỗi 4xx/5xx rõ ràng; kiểm thử HTTP contract, media type và số lần gửi request.

> **Phạm vi phiên bản:** ví dụ Java 17, Spring Boot 3.x, Spring Cloud OpenFeign 4.x cùng Feign Core tương thích. Spring Cloud OpenFeign được tài liệu hiện hành mô tả là đã ổn định về tính năng; khi triển khai dự án mới, có thể cân nhắc Spring HTTP Service Clients. Dù vậy, những ví dụ dưới đây vẫn hữu ích cho các hệ thống đang dùng `@FeignClient`. Hãy đối chiếu chữ ký API, BOM và các giá trị mặc định theo phiên bản dependency thực tế.

## 2. Luồng chuyển đổi: Contract → Encoder → Transport → Decoder

```mermaid
flowchart TD
    A["Gọi phương thức trên @FeignClient"] --> B["SpringMvcContract / RequestTemplate"]
    B --> C["Expand path, query, headers"]
    C --> D{"Có request body?"}
    D -->|Có| E["Encoder: Java object -> HTTP body"]
    D -->|Không| F["Không cần encode body"]
    E --> G["Feign Client / HTTP transport"]
    F --> G
    G --> H["Nhận status, headers, body"]
    H --> I{"Status / return type"}
    I -->|"2xx có response body"| J["Decoder: body -> Java return type"]
    I -->|"2xx no-content / void"| K["Hoàn tất không có DTO"]
    I -->|"4xx/5xx"| L["ErrorDecoder -> exception"]
    I -->|"404 + dismiss404 (policy)"| M["Nhánh decode 404 theo cấu hình"]
    J --> N["DTO / List / ResponseEntity / ..."]
    K --> O["void / null theo contract"]
    L --> P["Lỗi miền / FeignException"]
    M --> Q["Kiểm tra empty-body và kiểu trả về"]
```

Trong một client Spring Cloud OpenFeign điển hình:

- `SpringMvcContract` diễn giải annotation của interface và xây request template (method, URI, query, header, body mapping).
- `SpringEncoder` chuyển **request body** từ Java object sang biểu diễn HTTP bằng các `HttpMessageConverter` của Spring.
- `ResponseEntityDecoder` bọc `SpringDecoder` để hỗ trợ kiểu `ResponseEntity<T>` và metadata response.
- `SpringDecoder` dùng cơ chế `HttpMessageConverter` để đọc body thành kiểu Java thích hợp.
- `ErrorDecoder` nhận response lỗi và trả exception; **khác** với `Decoder` dành cho dữ liệu bình thường.
- Bên dưới là HTTP client cụ thể (Feign mặc định, OkHttp hoặc Apache HttpClient 5 tùy classpath/cấu hình), chịu trách nhiệm kết nối, pool và trao đổi byte.

Tài liệu Spring Cloud OpenFeign mô tả decoder mặc định là `ResponseEntityDecoder` bao quanh `SpringDecoder`, encoder mặc định là `SpringEncoder`. Một số phiên bản/cấu hình còn có decorator như `OptionalDecoder`. Vì vậy, nếu ghi đè bean `Decoder`, không chỉ thay cách parse JSON mà còn có thể làm mất xử lý `ResponseEntity`/`Optional` và các chức năng khác của decoder chain.

**Điểm mấu chốt:** `Contract` quyết định cách ánh xạ annotation thành HTTP request; `Encoder` giải quyết body **gửi đi**; `Decoder` giải quyết body **nhận về**; `ErrorDecoder` giải quyết response được Feign phân loại là lỗi.

## 3. Khởi tạo một Feign client có hợp đồng rõ ràng

### 3.1. Dependency và kích hoạt client

Trong ứng dụng dùng Spring Cloud, thêm starter `spring-cloud-starter-openfeign` và import BOM Spring Cloud tương thích với Spring Boot. Không đoán phiên bản dựa vào ví dụ trên mạng: cần dùng compatibility matrix của release train.

Kích hoạt scanning ở cấu hình ứng dụng:

```java
@SpringBootApplication
@EnableFeignClients(clients = CatalogFeignClient.class)
public class IntegrationApplication {
    public static void main(String[] args) {
        SpringApplication.run(IntegrationApplication.class, args);
    }
}
```

Lưu ý: `@EnableFeignClients` hỗ trợ chỉ định class hoặc package để tìm các interface. Ví dụ chỉ định class để tránh scan nhầm nhiều client không liên quan.

### 3.2. Interface minh họa

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}"
)
public interface CatalogFeignClient {

    @GetMapping(
        value = "/api/books/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    BookDto find(@PathVariable("id") String id);

    @GetMapping(
        value = "/api/books",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    List<BookDto> list();

    @GetMapping(
        value = "/api/books/{id}",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<BookDto> findWithMetadata(
        @PathVariable("id") String id
    );

    @PostMapping(
        value = "/api/books",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    ResponseEntity<BookDto> create(
        @RequestBody CreateBookRequest command
    );

    @DeleteMapping("/api/books/{id}")
    void delete(@PathVariable("id") String id);
}
```

DTO minh họa:

```java
public record BookDto(
    String id,
    String title,
    BigDecimal price
) {}

public record CreateBookRequest(
    String title,
    BigDecimal price
) {}
```

Cấu hình:

```yaml
clients:
  catalog:
    base-url: https://catalog.example

spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            connectTimeout: 1500
            readTimeout: 3000
            dismiss404: false
```

Các số timeout chỉ minh họa, **không** là giá trị khuyến nghị chung. `name`/`contextId` quyết định nơi gắn per-client config; nếu nhiều client trùng name nhưng cần config khác nhau, xem xét `contextId` và tên cấu hình rõ ràng.

Lời gọi:

```java
BookDto book = catalogFeignClient.find("b-42");
```

Feign proxy sẽ thực hiện HTTP exchange đồng bộ và giải mã response trước khi method trả về. Khai báo interface không làm nó reactive/non-blocking.

## 4. Encoder: chuyển request body Java thành bytes

### 4.1. Nhiệm vụ và chữ ký

Feign Core định nghĩa `feign.codec.Encoder` với phương thức chính:

```java
void encode(
    Object object,
    Type bodyType,
    RequestTemplate template
) throws EncodeException;
```

Encoder nhận đối tượng Java, thông tin kiểu và request template, rồi thiết lập body/header cần thiết. `SpringEncoder` dùng các `HttpMessageConverter` để serialize JSON, text, binary hoặc định dạng khác khi converter phù hợp tồn tại.

Những thứ **không** phải trách nhiệm chính của Encoder:

- Lập route/path/query: phần lớn thuộc `Contract`, URI template, `@PathVariable`, `@RequestParam` hoặc `@SpringQueryMap`.
- Lấy Bearer token và ký request: thường thuộc `RequestInterceptor` hoặc hạ tầng auth.
- Kết nối TCP/TLS và timeout: thuộc HTTP transport và Feign `Request.Options`/cấu hình.
- Quyết định retry: thuộc `Retryer`/resilience policy.

### 4.2. JSON với @RequestBody và consumes

```java
@PostMapping(
    value = "/api/books",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
BookDto create(@RequestBody CreateBookRequest command);
```

Với:

```java
new CreateBookRequest(
    "HTTP Client", new BigDecimal("125000")
)
```

HTTP request có thể tương tự:

```http
POST /api/books HTTP/1.1
Host: catalog.example
Content-Type: application/json
Accept: application/json

{"title":"HTTP Client","price":125000}
```

`consumes` biểu thị media type request endpoint nhận và được contract Feign sử dụng khi tạo request; `produces` liên quan tới media type response mong đợi, thường ảnh hưởng `Accept`. Response `Content-Type` thực tế vẫn do server cung cấp. Không nhầm hai chiều này.

**Quan trọng:** tên field, số thập phân, ngày giờ, enum, giá trị `null` và unknown properties phụ thuộc hợp đồng JSON/Jackson. Chỉ test DTO round-trip trong Java chưa đủ; cần assert byte JSON mà upstream thực sự nhận.

### 4.3. Không nhầm @RequestParam với @RequestBody

Ví dụ:

```java
@GetMapping("/api/books")
List<BookDto> search(
    @RequestParam("q") String query,
    @RequestParam("page") int page
);
```

Hai tham số này chủ yếu được dùng để xây **query string**. Chúng không phải JSON body để `SpringEncoder` serialize. Khi cần lọc phức tạp qua query object:

```java
public record BookFilter(String author, Integer page) {}

@GetMapping("/api/books")
List<BookDto> search(@SpringQueryMap BookFilter filter);
```

`@SpringQueryMap` dùng cơ chế query-map encoding, khác với body `Encoder`. Không đưa dữ liệu nhạy cảm như token hoặc password vào URL query vì dễ bị ghi vào access logs và browser/history.

### 4.4. Text và binary request

Nếu API thật sự nhận text thuần:

```java
@PostMapping(
    value = "/api/notes",
    consumes = MediaType.TEXT_PLAIN_VALUE
)
void createNote(@RequestBody String note);
```

Nếu API nhận bytes:

```java
@PostMapping(
    value = "/api/files/raw",
    consumes = MediaType.APPLICATION_OCTET_STREAM_VALUE
)
void uploadBytes(@RequestBody byte[] content);
```

Không gửi một String chứa JSON nhưng khai báo text/plain nếu server đòi `application/json`. Với binary/file lớn, phải xét hạn mức memory, streaming và transport thật; `byte[]` thường đã chứa toàn bộ dữ liệu trong heap.

### 4.5. Form URL-encoded và multipart không phải JSON thông thường

Form URL-encoded:

```http
POST /oauth/token HTTP/1.1
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=catalog.read
```

Multipart:

```http
POST /api/uploads HTTP/1.1
Content-Type: multipart/form-data; boundary=generated-boundary

--generated-boundary
Content-Disposition: form-data; name="file"; filename="cover.png"
Content-Type: image/png

...binary bytes...
--generated-boundary--
```

Các trường hợp này cần converter/encoder hỗ trợ media type và parameter binding đúng. Với multipart trong hệ Spring, một interface mẫu:

```java
@PostMapping(
    value = "/api/uploads",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
UploadResult upload(@RequestPart("file") MultipartFile file);
```

`UploadResult` là DTO tự định nghĩa. Tùy Spring Cloud OpenFeign và dependency, multipart có thể cần cách biểu diễn `Resource` hoặc form encoder tương thích; không mặc định mọi file upload đều có thể replay hoặc stream. **Phải test boundary, part name, filename, part Content-Type và kích thước** với stub HTTP thật.

Trong các bản Spring Cloud OpenFeign hiện đại, `SpringEncoder` có hỗ trợ form qua hạ tầng form writer. Tuy nhiên, ví dụ cũ trên Internet dùng `SpringFormEncoder` có thể thuộc phiên bản/dependency khác; không sao chép cấu hình đó mà không kiểm tra BOM và encoder đã auto-configured.

### 4.6. Charset trong SpringEncoder

Tài liệu Spring Cloud OpenFeign mô tả `SpringEncoder` mặc định để charset là `null` với binary content types và dùng UTF-8 cho các loại còn lại. Có cấu hình lấy charset từ `Content-Type`:

```yaml
spring:
  cloud:
    openfeign:
      encoder:
        charset-from-content-type: true
```

Không bật chỉ vì “UTF-8 luôn tốt hơn”: lựa chọn phải phù hợp media type và contract. Với JSON, cần tuân thủ encoding được API công bố; với text legacy có charset khác, cần test byte-level và ký tự tiếng Việt/Unicode.

## 5. Decoder: chuyển response body thành kiểu Java

### 5.1. Nhiệm vụ và chữ ký

Feign Core định nghĩa `feign.codec.Decoder`:

```java
Object decode(
    Response response,
    Type type
) throws IOException, FeignException;
```

Ở nhánh response được decode, Decoder nhận HTTP response và **kiểu Java đầy đủ** mà phương thức client khai báo. Điều này giải thích tại sao interface khai báo `List<BookDto>` thường giữ được kiểu phần tử, không nhất thiết trở thành `List<Map>` như cách sử dụng `List.class` ở API nhận `Class<?>` thô.

`SpringDecoder` dùng các `HttpMessageConverter` được Spring quản lý. Nó phải tìm converter đọc được **media type thực tế** và **target type**.

| Kiểu trả về trong interface | Body response giả định | Kết quả mong muốn |
|---|---|---|
| `BookDto` | JSON object | DTO |
| `List<BookDto>` | JSON array | List chứa BookDto |
| `Map<String, BookDto>` | JSON object với value là object | Map có value kiểu BookDto |
| `PageEnvelope<BookDto>` | JSON object chứa items và pagination | Wrapper được định nghĩa bởi ứng dụng |
| `String` | Text/JSON dạng chuỗi thô | Java String |
| `byte[]` | Binary | Mảng bytes |
| `ResponseEntity<BookDto>` | 200 + JSON + headers | Status + headers + DTO |
| `void` hoặc `Void` | 204 / response không cần body | Không có DTO để xử lý |

Số lượng và loại converter thực tế phụ thuộc classpath, Spring Boot auto-configuration và custom configuration. Với JSON, Jackson thường đảm nhận mapping; với kiểu raw binary, text hoặc XML, converter có thể khác.

### 5.2. Generic collection và type erasure

Ví dụ response:

```json
[
  {"id":"b-42","title":"Reliable HTTP","price":125000},
  {"id":"b-43","title":"Networking","price":99000}
]
```

Đúng:

```java
@GetMapping("/api/books")
List<BookDto> list();
```

Nên tránh interface khai báo:

```java
@GetMapping("/api/books")
List listRaw(); // Không mang thông tin kiểu phần tử.
```

Khi dùng raw `List`, Jackson có thể tạo các phần tử `LinkedHashMap` thay vì `BookDto`. Vấn đề không nằm ở mạng: nó nằm ở **không truyền đủ type information tới decoder**.

Với wrapper, định nghĩa DTO có cấu trúc:

```java
public record PageEnvelope<T>(
    List<T> items,
    int page,
    int size,
    long total
) {}

@GetMapping("/api/books")
PageEnvelope<BookDto> page(@RequestParam("page") int page);
```

`PageEnvelope` là kiểu do ứng dụng định nghĩa và chỉ đúng nếu API trả JSON tương thích. Đừng suy một JSON object có field `content`/`totalElements` sẽ tự phù hợp với mọi `Page<T>` của Spring Data. Cơ chế Jackson cho Spring Data `Page`/`Sort` phụ thuộc phiên bản và dependency; với API công khai, wrapper DTO tường minh thường dễ kiểm soát hơn.

### 5.3. Media type quyết định converter được chọn

Ví dụ server trả JSON đúng:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"b-42","title":"Reliable HTTP","price":125000}
```

Decoder có thể chuyển body thành `BookDto`.

Nếu server trả body y hệt nhưng header:

```http
Content-Type: text/html
```

thì việc đọc thành `BookDto` có thể thất bại vì converter JSON không nhận media type đó. Đây là **vi phạm content contract**, không phải lý do mặc định để ép Jackson đọc mọi `text/html` trên toàn ứng dụng.

Khi gặp lỗi decode, cần ghi nhận:

- HTTP status thật.
- Response `Content-Type` và charset.
- Target Java type.
- Converter list / ObjectMapper configuration.
- Raw body **đã giới hạn kích thước và che dữ liệu nhạy cảm**, nếu chính sách cho phép.
- Upstream/gateway nào tạo response.

### 5.4. Lỗi JSON hợp lệ về cú pháp nhưng không map được

Các trường hợp hay gặp:

- Java record field khác tên JSON field, cần `@JsonProperty` hoặc naming strategy.
- `Instant`, `LocalDate` thiếu module phù hợp.
- JSON enum mang giá trị mới mà ứng dụng chưa biết.
- API đổi field bắt buộc thành `null`.
- Số tiền bị đọc qua `double` làm sai độ chính xác; nên chọn `BigDecimal` khi cần.
- JSON bị cắt do lỗi network hoặc server trả HTML error page với status 200.
- Nested generic / polymorphic type không có metadata Jackson thích hợp.

`DecodeException` hoặc exception chuyển đổi tương đương phản ánh sự cố mapping. **Retry nguyên response một cách mù quáng** hiếm khi giúp nếu contract bị sai hoặc deploy của server không tương thích.

## 6. ResponseEntityDecoder: giữ status và headers

Spring Cloud OpenFeign mặc định dùng `ResponseEntityDecoder` bao quanh `SpringDecoder` nhằm hỗ trợ kiểu trả về `ResponseEntity<T>`.

### 6.1. Lấy cả body và ETag

```java
@GetMapping("/api/books/{id}")
ResponseEntity<BookDto> findWithMetadata(
    @PathVariable("id") String id
);
```

Sử dụng:

```java
ResponseEntity<BookDto> response =
    catalogFeignClient.findWithMetadata("b-42");

HttpStatusCode status = response.getStatusCode();
String etag = response.getHeaders().getETag();
BookDto body = response.getBody();
```

`ResponseEntityDecoder` nhận biết wrapper `ResponseEntity<T>`, để phần body cho decoder bên dưới rồi tạo response entity có status, headers và body tương ứng. Không coi wrapper này là cơ chế bỏ qua `ErrorDecoder`: status lỗi vẫn thường được Feign xử lý ở nhánh lỗi trước khi decoder thành công.

### 6.2. POST 201 Created và Location

```java
@PostMapping(
    value = "/api/books",
    consumes = MediaType.APPLICATION_JSON_VALUE
)
ResponseEntity<BookDto> create(@RequestBody CreateBookRequest body);
```

Server có thể trả:

```http
HTTP/1.1 201 Created
Location: /api/books/b-42
Content-Type: application/json

{"id":"b-42","title":"HTTP Client","price":125000}
```

Client:

```java
ResponseEntity<BookDto> result =
    catalogFeignClient.create(command);

if (result.getStatusCode().value() == 201) {
    URI location = result.getHeaders().getLocation();
    BookDto created = result.getBody();
}
```

Nếu interface trả `BookDto` thay vì `ResponseEntity<BookDto>`, adapter mất quyền truy cập trực tiếp tới `Location` và metadata khác trong kết quả. Chọn return type theo **nhu cầu thực của caller**.

### 6.3. 202 Accepted chưa phải kết quả hoàn tất

Một API gửi lệnh tạo report có thể trả 202 Accepted với `Location` trỏ tới job:

```http
HTTP/1.1 202 Accepted
Location: /api/jobs/j-81
Content-Type: application/json

{"jobId":"j-81","status":"QUEUED"}
```

Hợp đồng nên khai báo:

```java
@PostMapping("/api/reports")
ResponseEntity<JobAcceptedDto> createReport(
    @RequestBody ReportCommand command
);
```

`JobAcceptedDto` và `ReportCommand` là DTO ví dụ. Không đánh đồng 202 với “report đã sinh thành công”; cần polling/callback theo workflow đã công bố, có backoff và deadline.

## 7. void, Void, 204 No Content và body rỗng

### 7.1. Khi không cần body

Với DELETE:

```java
@DeleteMapping("/api/books/{id}")
void delete(@PathVariable("id") String id);
```

Nếu API cam kết 204 No Content, caller chỉ cần biết lời gọi không bị ném lỗi, return type `void` có thể phù hợp. Tuy nhiên, `void` không cho caller xem status hoặc response headers.

Khi cần phân biệt 200 với 204 hoặc lấy validator:

```java
@DeleteMapping("/api/books/{id}")
ResponseEntity<Void> deleteWithStatus(
    @PathVariable("id") String id
);
```

Với `ResponseEntity<Void>`, bạn giữ status và headers, còn body theo loại `Void`. Đây là lựa chọn tốt hơn nếu caller cần ETag, Location hoặc metadata dù server không trả representation.

### 7.2. Không coi mọi body rỗng là lỗi

HTTP 204, HEAD và một số response có thể hợp lệ khi không có body. Nếu interface khai báo `BookDto` nhưng server trả 204, hành vi mặc định thường không có object để giải mã và caller có thể nhận `null` tùy Feign/decoder/return type.

Điều đó **không tự chứng minh** API sai. Cần đọc contract endpoint:

- Nếu 204 là kết quả hợp lệ, dùng kiểu trả về hoặc response wrapper có thể phân biệt trạng thái.
- Nếu endpoint cam kết 200 + JSON DTO, 204 là contract violation mà adapter nên báo.
- Nếu cần status/headers, `ResponseEntity<BookDto>` hoặc `ResponseEntity<Void>` rõ ràng hơn.
- Với return type primitive như `int`/`boolean`, body rỗng cần thử rõ vì không thể trả null như object wrapper.

### 7.3. String.class không phải JSON DTO

```java
@GetMapping("/api/health")
String health();
```

Nếu response body chứa JSON, return type `String` thường đem lại **chuỗi thô** theo converter, không tự ánh xạ thành domain DTO. Chỉ dùng String khi hợp đồng thực sự muốn text hoặc khi adapter chủ động xử lý raw payload; không che sự cố schema bằng cách luôn nhận String rồi tự parse ngoài luồng.

## 8. Optional<T> và 404: không tự suy luận thành Optional.empty()

`Optional<BookDto>` có thể là return type trong một số cấu hình Feign có `OptionalDecoder`. Nhưng **HTTP 404 không mặc nhiên biến thành `Optional.empty()`** chỉ vì phương thức khai báo Optional.

Mặc định 404 thường là response lỗi và đi qua `ErrorDecoder`. Spring Cloud OpenFeign cung cấp chính sách `dismiss404` để cho phép xử lý 404 theo nhánh decode (trước đây một số bản gọi `decode404`). Khi bật:

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}",
    dismiss404 = true
)
interface OptionalCatalogClient {
    @GetMapping("/api/books/{id}")
    Optional<BookDto> find(@PathVariable("id") String id);
}
```

Hoặc theo cấu hình client:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            dismiss404: true
```

**Cảnh báo quan trọng:**

1. `dismiss404` là chính sách **cấp Feign client**, không phải annotation chỉ cho một method.
2. Khi bật, 404 có thể được đưa tới decoder; giá trị cuối cùng phụ thuộc return type, body và decoder stack thực tế. Cần test `Optional.empty()`, `null` hoặc lỗi decode theo phiên bản/config.
3. Nếu API trả 404 có Problem Details, tùy chọn này có thể khiến body lỗi đi vào decoder của `BookDto`, gây lỗi mapping; không bật hàng loạt cho mọi endpoint mà không kiểm tra.
4. Nếu 404 che giấu resource do chính sách bảo mật, không được coi mọi trường hợp là dữ liệu không tồn tại mà không xem hợp đồng.
5. Với client có nhiều phương thức, cân nhắc tách client config hoặc ánh xạ `FeignException.NotFound` tại adapter cho trường hợp “not found là dữ liệu bình thường” thay vì đổi toàn client.

Ví dụ xử lý tại adapter, giữ nguyên behavior mặc định:

```java
public Optional<BookDto> findBook(String id) {
    try {
        return Optional.ofNullable(catalogFeignClient.find(id));
    } catch (FeignException.NotFound ex) {
        return Optional.empty(); // Chỉ khi API cho phép 404 => absent.
    }
}
```

Mã này an toàn về *ý nghĩa* khi contract cho phép 404 đại diện “resource không tồn tại”. Nếu client có fallback/circuit breaker, cần kiểm tra exception không bị bọc bởi lớp khác trước khi catch.

## 9. ErrorDecoder và Decoder xử lý hai nhánh khác nhau

### 9.1. ErrorDecoder nhận status lỗi

`ErrorDecoder` có chữ ký:

```java
Exception decode(String methodKey, Response response);
```

Khi Feign phân loại response thành lỗi, nó gọi ErrorDecoder để lấy exception. Feign Core mặc định thường ném các subtype `FeignException` với status code tương ứng hoặc exception retryable theo chính sách riêng. Với Spring Cloud OpenFeign, `Retryer.NEVER_RETRY` là bean mặc định theo tài liệu, nên **khác với hành vi retry mặc định của Feign Core thuần**.

Mặc dù `ErrorDecoder` thường nhận non-2xx, vẫn phải lưu ý các trường hợp có xử lý đặc biệt như `dismiss404`, raw `feign.Response` và behavior theo phiên bản. Không tự khẳng định mọi 3xx/4xx đều có cùng một nhánh trong mọi cấu hình.

### 9.2. Tạo ErrorDecoder theo mã HTTP

Ví dụ đơn giản không đọc body lỗi:

```java
public final class CatalogErrorDecoder implements ErrorDecoder {

    private final ErrorDecoder fallback = new ErrorDecoder.Default();

    @Override
    public Exception decode(String methodKey, Response response) {
        return switch (response.status()) {
            case 404 -> new CatalogNotFoundException(methodKey);
            case 409 -> new CatalogConflictException(methodKey);
            case 422 -> new CatalogValidationException(methodKey);
            default -> fallback.decode(methodKey, response);
        };
    }
}
```

Các exception miền trong ví dụ là lớp do ứng dụng định nghĩa; `ErrorDecoder.Default` có sẵn ở Feign Core phổ biến nhưng phiên bản mới hơn có thể khuyến nghị `DefaultErrorDecoder`. Dùng đúng lớp có trong dependency thực tế.

Đăng ký cấu hình **chỉ cho một client**:

```java
public class CatalogFeignConfig {
    @Bean
    ErrorDecoder catalogErrorDecoder() {
        return new CatalogErrorDecoder();
    }
}
```

```java
@FeignClient(
    name = "catalogApi",
    url = "${clients.catalog.base-url}",
    configuration = CatalogFeignConfig.class
)
public interface CatalogFeignClient {
    // Endpoint methods...
}
```

**Không đặt cấu hình client-specific vào package bị `@ComponentScan` quét toàn cục nếu điều đó khiến beans Decoder/Encoder/ErrorDecoder trở thành default cho mọi Feign client.** Spring Cloud OpenFeign tạo context cấu hình riêng theo client; cần đặt config ở ngoài vùng scan chung hoặc kiểm soát phạm vi bean rõ.

### 9.3. Đọc Problem Details trong ErrorDecoder

Khi API trả `application/problem+json` theo RFC 9457, body có thể chứa:

```json
{
  "type": "https://api.example/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "code": "QUANTITY_LIMIT_EXCEEDED",
  "errors": [
    {"field": "quantity", "code": "MUST_BE_POSITIVE"}
  ]
}
```

Nguyên tắc:

- Dùng **HTTP status thực tế** và `code`/`type` ổn định để phân loại lỗi.
- Không so sánh `title`/`detail` để quyết định nghiệp vụ vì có thể bản địa hóa.
- Giới hạn số byte đọc từ error body, không parse/log body không giới hạn.
- Body là stream có thể chỉ đọc được một lần; nếu tự đọc trong ErrorDecoder, quản lý đóng stream và không truyền body đã bị consume cho decoder khác như thể vẫn còn nguyên.
- Nếu body lỗi rỗng, HTML từ proxy hoặc JSON hỏng, fallback exception vẫn phải giữ status, request ID và upstream name.
- Không đưa token, cookie, SQL, stack trace hoặc PII vào exception message/log.

Trong OpenFeign, `ErrorDecoder` trả về `Exception`, không phải Java DTO. Nếu nghiệp vụ thật sự muốn coi một HTTP status là một loại *kết quả* bình thường, phải thiết kế chính sách phù hợp (ví dụ adapter catch 404), thay vì ép ErrorDecoder trả object thành công.

### 9.4. Response 200 chứa lỗi nghiệp vụ

Một số upstream trả HTTP 200 nhưng JSON body có `success=false` hoặc `errorCode`. Theo HTTP status thì đây là response thành công; `ErrorDecoder` không phải nơi mặc định để tìm lỗi này.

Giải pháp hợp đồng tốt hơn là upstream trả status HTTP phù hợp. Nếu không thay được, decode thành envelope rõ ràng rồi **validate ở tầng adapter**:

```java
public record ApiEnvelope<T>(
    boolean success,
    String errorCode,
    T data
) {}

@GetMapping("/api/books/{id}")
ApiEnvelope<BookDto> findEnvelope(
    @PathVariable("id") String id
);
```

Ứng dụng kiểm tra `success` và `errorCode` để ánh xạ thành domain outcome. Đừng ghi đè Decoder toàn cục chỉ để “bắt” một format kỳ lạ của một endpoint.

## 10. Kiểu trả về đặc biệt: byte[], Resource và feign.Response

### 10.1. Download nhỏ bằng byte[] hoặc ResponseEntity<byte[]>

```java
@GetMapping(
    value = "/api/files/{id}",
    produces = MediaType.APPLICATION_OCTET_STREAM_VALUE
)
ResponseEntity<byte[]> downloadSmall(
    @PathVariable("id") String id
);
```

Cách này phù hợp file kích thước nhỏ đã biết. Caller nhận `byte[]` trong heap cùng metadata như `Content-Type`, `Content-Length` và checksum header nếu có. Nếu file hàng trăm MB, phương pháp này có thể gây OOM; cần streaming và giới hạn dữ liệu.

### 10.2. Trả Response thô để kiểm soát stream

Feign Core hỗ trợ return type `feign.Response`. Trong tình huống download lớn:

```java
@GetMapping("/api/files/{id}")
Response downloadRaw(@PathVariable("id") String id);
```

Đọc và đóng đúng cách:

```java
try (Response response = fileClient.downloadRaw(fileId)) {
    if (response.status() != 200 || response.body() == null) {
        throw new IOException(
            "Unexpected file response: " + response.status()
        );
    }

    try (InputStream in = response.body().asInputStream();
         OutputStream out = Files.newOutputStream(destination)) {
        in.transferTo(out);
    }
}
```

`fileClient` và `destination` là biến từ tầng ứng dụng; code lược bỏ xử lý partial download, checksum, dung lượng tối đa và việc xóa file không hoàn chỉnh khi lỗi. `feign.Response` triển khai `Closeable` trong các bản Feign Core thông dụng; dùng try-with-resources để giải phóng response body/socket.

**Quan trọng:** raw `Response` không đi qua decoder DTO thông thường và có những điểm khác với cách Feign mặc định xử lý lỗi cho return type object. Đừng chỉ dựa vào annotation: phải kiểm tra `response.status()` và exception thực tế với phiên bản đang dùng, đồng thời không bỏ quên `close()`.

### 10.3. Resource có đồng nghĩa streaming không?

Kiểu `Resource` có thể được một `HttpMessageConverter` hỗ trợ, nhưng không được suy ra mọi `Resource` từ Feign là streaming, giữ socket đúng vòng đời hoặc không buffer toàn bộ body. Hành vi cụ thể phụ thuộc decoder, converter và backend HTTP client.

Nếu cần streaming đáng tin cậy, hãy dùng return type/phương thức có contract tài nguyên rõ, test với payload lớn, timeout và cancellation. Đừng trả `InputStream` đã đóng ra ngoài một scope đã kết thúc.

## 11. Khi nào cần tùy biến Encoder hoặc Decoder?

**Ưu tiên cấu hình có sẵn**, chỉ viết codec tùy chỉnh khi API thực sự khác convention chuẩn.

Ví dụ các nhu cầu chính đáng:

- Upstream dùng media type riêng và format không có converter tương ứng.
- JSON có field naming/date format đặc biệt không thể thay đổi ở API.
- Có định dạng binary nghiệp vụ không phải JSON/XML.
- Một endpoint trả envelope đặc biệt cần giải mã theo schema riêng.
- Muốn áp giới hạn body nghiêm ngặt hoặc kiểm tra Content-Type trước khi decode DTO.

### 11.1. Điều chỉnh Jackson trước khi thay Decoder

Nếu vấn đề là `Instant` hoặc `LocalDate`, hãy kiểm tra `ObjectMapper`/`HttpMessageConverters` của Spring Boot và Jackson module Java Time. Thay toàn bộ `Decoder` chỉ để hỗ trợ một loại ngày có thể làm mất support `ResponseEntity`, `Optional`, HATEOAS hoặc page converters.

Nếu cần riêng cho một upstream, cân nhắc cấu hình riêng `HttpMessageConverter`/`ObjectMapper` thông qua client-specific Feign configuration, nhưng kiểm tra phạm vi bean để không tác động các client còn lại.

### 11.2. Decorator thay vì xóa hết tính năng của chain

Một decorator có thể chuyển trách nhiệm decode thật cho decoder nền:

```java
public final class ValidatingDecoder implements Decoder {
    private final Decoder delegate;

    public ValidatingDecoder(Decoder delegate) {
        this.delegate = delegate;
    }

    @Override
    public Object decode(Response response, Type targetType)
            throws IOException, FeignException {
        Object result = delegate.decode(response, targetType);
        // Kiểm tra invariant an toàn nếu có contract cụ thể.
        return result;
    }
}
```

Để đăng ký decorator đúng, cần bảo toàn **toàn bộ decoder chain mặc định của phiên bản đang dùng** (bao gồm xử lý `ResponseEntity`/`Optional` nếu có). Không tạo bean kiểu `Decoder` rồi inject chính `Decoder` đó vào constructor một cách vòng lặp. Có thể cấu hình từ các factory/converters rõ ràng hoặc dùng các extension point mà phiên bản Spring Cloud hỗ trợ.

Ví dụ nếu **tự xây lại** chain cho một client cụ thể, về mặt khái niệm:

```java
Decoder springDecoder = new SpringDecoder(messageConverters);
Decoder entityDecoder = new ResponseEntityDecoder(springDecoder);
Decoder validated = new ValidatingDecoder(entityDecoder);
```

Đây là **sơ đồ lắp các thành phần**, không phải code hoàn chỉnh có thể thay default an toàn trong mọi version. Nếu project cần `OptionalDecoder`, `HttpMessageConverterCustomizer` hoặc HATEOAS/Spring Data support, chain ví dụ phải được bổ sung tương ứng. `messageConverters` là `ObjectFactory<HttpMessageConverters>` do Spring quản lý.

### 11.3. Thứ tự tùy biến và phạm vi context

Spring Cloud OpenFeign thường tạo một nhóm component riêng cho mỗi Feign client. Có thể thay Encoder/Decoder qua:

- Bean trong class cấu hình gắn với `@FeignClient(configuration=...)`.
- Properties `spring.cloud.openfeign.client.config.<clientName>.encoder` / `decoder`.
- Một số extension point/Feign builder customization phù hợp với bản đang dùng.

Ví dụ:

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            decoder: com.example.feign.CatalogDecoder
            encoder: com.example.feign.CatalogEncoder
```

Các class cấu hình qua property cần là bean tương ứng hoặc có constructor mặc định theo tài liệu. **Không** thêm tên class ví dụ nếu class chưa tồn tại trong project. Khi có cả Java bean config và properties, độ ưu tiên phụ thuộc thuộc tính `spring.cloud.openfeign.client.default-to-properties`; mặc định properties thường ưu tiên hơn. Cần test config cuối cùng đã được áp dụng cho đúng client, không sửa global codec một cách vô tình.

### 11.4. Những lỗi thường do cấu hình tùy biến gây ra

- Ghi đè `Decoder` bằng Jackson decoder thuần: `ResponseEntity<T>` không còn được xử lý như Spring wrapper.
- Thêm converter chấp nhận `*/*` quá rộng: nuốt body HTML lỗi thay vì báo contract mismatch.
- Dùng một ObjectMapper mới không có JavaTimeModule: mất hỗ trợ `Instant`.
- Mã hóa String chứa JSON thêm một lần: server nhận JSON string thay vì JSON object.
- Đọc response body trong logger/filter rồi decoder đọc lại: stream đã bị consume.
- Cho custom ErrorDecoder trả exception chứa toàn bộ response body: lộ PII hoặc secret.
- Sửa encoder/decoder chung khi chỉ một upstream có format đặc biệt: phá client khác.

## 12. HTTP method, headers và hợp đồng kiểu dữ liệu

| Hợp đồng API | Annotation/client | Return type phù hợp | Ghi chú |
|---|---|---|---|
| GET 200 + JSON object | `@GetMapping` | `BookDto` | Cần converter JSON |
| GET 200 + JSON array | `@GetMapping` | `List<BookDto>` | Giữ generic element type |
| GET 200 + JSON + ETag | `@GetMapping` | `ResponseEntity<BookDto>` | Đọc cả headers |
| POST 201 + Location + JSON | `@PostMapping` | `ResponseEntity<BookDto>` | Đọc Location và DTO |
| POST 202 + job descriptor | `@PostMapping` | `ResponseEntity<JobAcceptedDto>` | Không coi là hoàn tất nghiệp vụ |
| DELETE 204 | `@DeleteMapping` | `void` hoặc `ResponseEntity<Void>` | Tùy có cần status/headers |
| HEAD với metadata | `@RequestMapping(method=HEAD)` | `ResponseEntity<Void>` | Không kỳ vọng response body |
| GET text/plain | `@GetMapping` | `String` | Không tự parse thành DTO |
| GET file nhỏ | `@GetMapping` | `byte[]` / `ResponseEntity<byte[]>` | Kiểm soát kích thước |
| GET file lớn | `@GetMapping` | `feign.Response` với close | Streaming và kiểm tra status thủ công |
| GET 404 là absent hợp lệ | `@GetMapping` | `Optional<BookDto>` + policy/test | Không tự assume 404 được decode |
| POST 422 validation error | `@PostMapping` | Exception miền từ ErrorDecoder | Không decode body lỗi thành DTO thành công |

Một interface có thể khai báo nhiều kiểu trả về, nhưng **mỗi method phải phù hợp contract cụ thể**. Không có return type “tốt nhất” cho mọi REST API.

## 13. Kiểm thử Encoder bằng request thật

Test unit gọi thẳng encoder cho một object đơn giản không đủ chứng minh Feign proxy tạo đúng URI, method, Content-Type và body. Nên dùng WireMock hoặc MockWebServer và gọi interface thực.

### 13.1. Test POST JSON

Giả sử stub nhận:

```http
POST /api/books HTTP/1.1
Content-Type: application/json

{"title":"HTTP Client","price":125000}
```

Test nên assert:

1. Method đúng `POST` và path đúng `/api/books`.
2. `Content-Type` đúng `application/json` (cho phép charset parameter nếu hợp đồng chấp nhận).
3. `Accept` đúng media type server cam kết.
4. JSON body đúng field name, number format, null policy, encoding.
5. Server trả 201 + JSON và Java return type đọc đúng.
6. Không có Authorization/correlation header bị lặp hoặc lộ dữ liệu nhạy cảm.

Ví dụ pseudocode WireMock:

```java
stubFor(post(urlEqualTo("/api/books"))
    .willReturn(aResponse()
        .withStatus(201)
        .withHeader("Content-Type", "application/json")
        .withHeader("Location", "/api/books/b-42")
        .withBody("""
            {"id":"b-42","title":"HTTP Client","price":125000}
            """)));

ResponseEntity<BookDto> created = client.create(
    new CreateBookRequest(
        "HTTP Client", new BigDecimal("125000"))
);

assertEquals(201, created.getStatusCode().value());
assertEquals("b-42", created.getBody().id());

verify(postRequestedFor(urlEqualTo("/api/books"))
    .withHeader("Content-Type", containing("application/json"))
    .withRequestBody(matchingJsonPath("$.title",
        equalTo("HTTP Client"))));
```

Đây là **đoạn minh họa WireMock/JUnit**: lược bỏ server setup, imports và cấu hình `@FeignClient` trỏ tới port động. Matcher cần được điều chỉnh theo phiên bản WireMock của dự án. Với server thật, test network chậm hoặc TCP reset cần fault injection chứ không phải chỉ mock decoder.

### 13.2. Test form và multipart

Đối với form URL-encoded, kiểm tra byte body chứa key/value được encode đúng. Đối với multipart, kiểm tra:

- `Content-Type: multipart/form-data` và boundary thực.
- Part name, filename và media type từng part.
- File bytes thực sự được truyền, không chỉ tên file.
- Body/stream được đóng và request có thể retry hoặc không theo thiết kế.
- Giới hạn kích thước tránh OOM và thời gian chờ quá dài.

**Không** chỉ assert HTTP 200 cho upload: server có thể chấp nhận request nhưng không nhận đúng file part.

## 14. Kiểm thử Decoder và các kiểu trả về

### 14.1. Ma trận response cần bao phủ

| Response giả lập | Return type | Điều cần xác minh |
|---|---|---|
| 200 application/json object | `BookDto` | Field mapping chính xác |
| 200 application/json array | `List<BookDto>` | Phần tử là BookDto, không phải Map |
| 200 JSON envelope | `PageEnvelope<BookDto>` | Pagination/items đúng |
| 200 application/json + ETag | `ResponseEntity<BookDto>` | Header, status, DTO được giữ |
| 201 + Location + JSON | `ResponseEntity<BookDto>` | Location đúng |
| 202 + job descriptor | `ResponseEntity<JobAcceptedDto>` | Kết quả chưa hoàn tất |
| 204 no body | `void` / `ResponseEntity<Void>` | Không cố parse JSON |
| 200 text/plain | `String` | Charset và Unicode đúng |
| 200 application/octet-stream | `byte[]` | Byte-for-byte bằng stub |
| 200 body JSON sai | `BookDto` | Decode failure, không trả object giả |
| 200 text/html thay JSON | `BookDto` | Báo content contract mismatch |
| 404 + Problem Details | `BookDto` | Default error path, không ra DTO |
| 404 + dismiss404 | `Optional<BookDto>` | Cụ thể empty/null/exception theo version |
| 409 / 422 + Problem Details | Exception miền | Error code và status đúng |
| 503 + HTML proxy page | Exception upstream | Không log HTML thô hoặc retry vô hạn |
| 200 body rỗng | `BookDto` | Adapter phát hiện contract violation nếu API yêu cầu body |
| 200 JSON date-time | DTO chứa `Instant` | Mapper/module đúng |
| Body cực lớn | `byte[]` / stream | Memory budget, cleanup và deadline |

### 14.2. Test lỗi không được retry mù

Với Spring Cloud OpenFeign, tài liệu nêu bean retry mặc định là `Retryer.NEVER_RETRY`, khác Feign Core mặc định. Kiểm thử phải xác minh số HTTP request được gửi cho:

- 400/422 validation: thông thường chỉ một lần.
- 401: nếu có cơ chế token refresh, chỉ retry khi credential thực sự có thể làm mới và request có thể replay.
- 403: không lặp lại với cùng quyền.
- 409/412: cần xử lý xung đột/validator mới.
- 429/503: có thể backoff/retry theo hợp đồng, số attempt hữu hạn.
- Network reset sau POST: trạng thái server chưa chắc chắn; cần idempotency key/deduplication.

Đừng chỉ assert method ném exception: hãy assert **số request thực** ở stub để phát hiện các retry ẩn hoặc double retry giữa Feign, Spring Retry và Resilience4j.

### 14.3. Test body rỗng và response không chuẩn

Các proxy/gateway có thể trả response không có `Content-Type`, HTML khi upstream bị lỗi hoặc JSON bị cắt giữa chừng. Decoder cần fail rõ, không nuốt status và không ghi raw body nhạy cảm vào log.

Đối với response lỗi, ErrorDecoder nên giữ status HTTP thực tế ngay cả khi Problem Details JSON bị hỏng. Nếu JSON body có `status` mâu thuẫn với HTTP response status, ghi nhận contract violation và vẫn dựa vào status HTTP thực tế.

## 15. Timeout, retry, pool và observability không thuộc Encoder/Decoder

Một client có codec đúng vẫn có thể không tin cậy nếu transport không có timeout hoặc connection pool phù hợp.

### 15.1. Cấu hình timeout per-client

```yaml
spring:
  cloud:
    openfeign:
      client:
        config:
          catalogApi:
            connectTimeout: 1500
            readTimeout: 3000
```

Giá trị thường biểu thị mili giây theo tài liệu cấu hình, nhưng phải đối chiếu phiên bản và backend HTTP client. `connectTimeout` giới hạn giai đoạn kết nối; `readTimeout` liên quan đợi phản hồi theo semantics transport, không thay **business deadline tổng**.

Nếu Feign chạy trên OkHttp hoặc Apache HC5, connection pooling, TLS, proxy, redirect và pending acquire thuộc backend client tương ứng. Encoder/Decoder không tự kiểm soát những tài nguyên này.

### 15.2. Logging và quan sát

OpenFeign tích hợp logger và có thể dùng Micrometer Observation khi dependency/registry phù hợp. Nên thu thập:

| Trường/metric | Mục đích |
|---|---|
| Upstream client name | Xác định dịch vụ phụ thuộc |
| Method và route template | Nhận diện thao tác mà không dùng URL ID |
| HTTP status hoặc nhóm lỗi | Đo error rate |
| Encode/decode failure category | Phân biệt JSON problem với network error |
| Request duration và attempt count | Theo dõi p95/p99, retry |
| Correlation/trace ID | Liên kết logs và traces |
| Payload size bucket | Phát hiện response quá lớn, không lưu raw body |

Feign logging ở mức FULL có thể ghi request/response headers và body; **không bật bừa trong production** khi có Authorization, cookie, PII hoặc dữ liệu tài chính. Redact dữ liệu nhạy cảm, dùng sampling và giới hạn kích thước.

### 15.3. Retry budget và idempotency

Một POST đã được server xử lý nhưng response bị mất có thể gây lỗi network ở Feign. Retry không kiểm soát có thể tạo tài nguyên trùng. Sử dụng idempotency key hoặc workflow đối soát khi contract cho phép.

Nếu bật retry tùy chỉnh, cần biết có thêm lớp retry ở Spring Retry, circuit breaker hay load balancer không. Tất cả attempt và backoff phải nằm trong tổng deadline nghiệp vụ. Không dùng `ErrorDecoder` để tự động retry mọi 5xx không phân biệt.

## 16. Tình huống thực tế

### 16.1. POST thành công nhưng mất Location

**Hiện tượng:** client khai báo `BookDto create(...)`, server trả 201 và `Location`, nhưng nghiệp vụ cần URL tài nguyên mới.

**Nguyên nhân:** return type chỉ giữ DTO.

**Sửa:** khai báo `ResponseEntity<BookDto>`, kiểm tra status, đọc `getHeaders().getLocation()`. Không cố suy URI từ ID nếu contract yêu cầu URL do server cấp.

### 16.2. JSON array thành Map thay vì BookDto

**Hiện tượng:** client khai báo raw `List` hoặc kiểu bao `Object`; caller ép phần tử sang BookDto và bị `ClassCastException`.

**Nguyên nhân:** mất generic type.

**Sửa:** đổi return type thành `List<BookDto>` hoặc `PageEnvelope<BookDto>`, test phần tử thực sự là DTO.

### 16.3. Server trả 422 nhưng client báo DecodeException

**Hiện tượng:** custom decoder cố parse mọi response thành `CreateBookResponse`, cả body Problem Details từ 422.

**Nguyên nhân:** trộn nhánh lỗi với nhánh decode thành công hoặc custom config thay default ErrorDecoder.

**Sửa:** dùng ErrorDecoder để ánh xạ 422 theo status/Problem Details; decoder thành công chỉ xử lý representation hợp đồng. Giữ fallback cho lỗi JSON.

### 16.4. Chuyển decoder để hỗ trợ ngày giờ làm hỏng ResponseEntity

**Hiện tượng:** `BookDto` đọc đúng khi dùng JacksonDecoder mới, nhưng `ResponseEntity<BookDto>` không còn được tạo đúng.

**Nguyên nhân:** thay decoder chain và làm mất `ResponseEntityDecoder`.

**Sửa:** cấu hình Jackson thông qua Spring-managed converters hoặc bọc lại đầy đủ decoder stack phù hợp phiên bản. Test cả DTO trực tiếp lẫn ResponseEntity và Optional.

### 16.5. Tải file lớn gây tăng heap

**Hiện tượng:** endpoint trả 200 MB, Feign interface khai báo `byte[]`; heap và GC tăng mạnh.

**Nguyên nhân:** toàn bộ body phải nằm trong mảng byte.

**Sửa:** dùng `feign.Response` và stream file trong scope try-with-resources, áp byte limit, checksum, timeout và cleanup file lỗi. Kiểm tra response stream có được đóng để connection có thể tái sử dụng.

### 16.6. 404 bị chuyển thành empty vô điều kiện

**Hiện tượng:** bật `dismiss404=true` cho client nhiều endpoint, trong đó một số API trả 404 có body lỗi mô tả quyền truy cập hoặc resource đã bị xóa.

**Nguyên nhân:** chính sách 404 của toàn client không phản ánh ý nghĩa riêng từng endpoint.

**Sửa:** chia client/policy hoặc giữ 404 như exception và ánh xạ sang Optional.empty chỉ ở method cho phép not found là kết quả bình thường. Có test cho 404 body trống và 404 Problem Details.

## 17. Lỗi thiết kế phổ biến

1. **Cho rằng Encoder chọn cả URL và query.** Thực tế RequestTemplate/Contract, `@PathVariable`, `@RequestParam`, `@SpringQueryMap` cũng tham gia; body encoder không thay các thành phần đó.
2. **Nhầm Decoder với ErrorDecoder.** Decoder đọc response body theo return type; ErrorDecoder quyết định exception cho lỗi HTTP.
3. **Tin rằng tất cả 4xx đi thẳng vào DTO decoder.** Mặc định lỗi thường đi qua ErrorDecoder, 404 có thể tùy cấu hình.
4. **Dùng `String` ở mọi endpoint để “an toàn”.** Có thể làm mất schema validation và phải tự parse JSON.
5. **Khai báo raw `List`.** Mất generic element type.
6. **Dùng `BookDto` khi cần ETag hoặc Location.** Nên chọn `ResponseEntity<BookDto>`.
7. **Thay Decoder bằng JacksonDecoder thuần mà không giữ wrapper.** Có thể phá ResponseEntity/Optional support.
8. **Đặt custom Feign config trong package component scan chung.** Có thể ảnh hưởng tất cả Feign clients.
9. **Bật `dismiss404` không có test.** Không đảm bảo mọi 404 thành Optional.empty.
10. **Dùng `void` rồi cố đọc status/headers.** Kiểu trả về không mang metadata.
11. **Đọc file rất lớn thành byte[].** Nguy cơ OOM và GC pause.
12. **Giữ raw feign.Response mà không close.** Rò response body/connection.
13. **Bật FULL logging với thông tin nhạy cảm.** Nguy cơ lộ token/body.
14. **Giải quyết 422 bằng retry.** Nếu payload không đổi, lỗi validation thường tiếp tục.
15. **Cho rằng Feign luôn tự retry.** Spring Cloud OpenFeign mặc định `Retryer.NEVER_RETRY` theo tài liệu, khác Feign Core.
16. **Cho rằng declarative Feign là non-blocking.** Client Spring Cloud OpenFeign truyền thống là đồng bộ.
17. **Tăng converter/media type sang `*/*` để nuốt HTML lỗi.** Che bug upstream, có thể gây decode sai.
18. **Dùng một ErrorDecoder đọc body vô hạn.** Rủi ro memory, log bí mật và mất dữ liệu stream cho handler tiếp theo.

## 18. Checklist trước khi đưa vào production

- [ ] Dependency Spring Boot/Spring Cloud/OpenFeign/Feign Core tương thích BOM.
- [ ] Interface khai báo HTTP method, path, `@PathVariable`, query và body binding rõ ràng.
- [ ] `consumes`/`produces` phù hợp `Content-Type` request và `Accept`.
- [ ] JSON mapper có Java Time, enum, null, number và naming policy đúng schema.
- [ ] Return type là DTO, generic collection, ResponseEntity, Void, Optional hoặc Response có chủ đích.
- [ ] `ResponseEntity<T>` giữ đủ status, headers, Location và ETag khi cần.
- [ ] 204/HEAD/body rỗng được test và không ép parse JSON.
- [ ] 404/dismiss404/Optional được kiểm thử theo từng endpoint.
- [ ] HTTP 4xx/5xx được ánh xạ qua ErrorDecoder hoặc adapter, giữ status và error code.
- [ ] Không làm mất default decoder chain khi dùng custom Decoder.
- [ ] Custom Feign config có phạm vi đúng client, không ảnh hưởng client khác.
- [ ] Form/multipart được kiểm thử bằng byte thật, boundary và filename.
- [ ] Dữ liệu lớn có giới hạn memory hoặc streaming và cleanup đúng.
- [ ] Connect/read timeout, connection pool và tổng business deadline được xác định.
- [ ] Retry có giới hạn, backoff, idempotency; số attempt được quan sát.
- [ ] Log/metric không lộ token, cookie, PII hoặc body thô.
- [ ] Có stub test cho 200, 201, 202, 204, 400, 401, 403, 404, 409, 412, 422, 429, 503.
- [ ] Có test transport thật cho headers chậm, body chậm, socket reset và TLS.
- [ ] Test method có raw Response luôn đóng stream/response.
- [ ] So sánh HTTP contract với upstream sau mọi thay đổi Encoder/Decoder.

## 19. Bài tập tự kiểm tra

1. Trong Spring Cloud OpenFeign, `SpringEncoder` và `SpringDecoder` khác nhau như thế nào?
2. Vai trò của `ResponseEntityDecoder` là gì? Nếu thay bằng decoder JSON thuần, tính năng nào có thể bị mất?
3. Vì sao `@RequestParam` và `@SpringQueryMap` không tương đương với `@RequestBody`?
4. Có thể dùng return type `List<BookDto>` để giữ generic element type không? Khi nào raw `List` gây vấn đề?
5. Nếu GET trả 200 JSON + ETag, bạn chọn `BookDto` hay `ResponseEntity<BookDto>`? Giải thích.
6. Với POST 201 + Location nhưng body rỗng, return type nào phù hợp?
7. Khi một API trả 204, tại sao return type `BookDto` có thể là thiết kế không rõ ý nghĩa?
8. `Optional<BookDto>` có tự động biến HTTP 404 thành empty không? `dismiss404` làm thay đổi chính sách nào?
9. Tại sao `ErrorDecoder` là nơi phù hợp xử lý lỗi 422, còn `Decoder` thường không?
10. Khi server trả HTTP 200 nhưng `Content-Type: text/html` và body HTML, client mong `BookDto` nên làm gì?
11. Hãy thiết kế ErrorDecoder ánh xạ 409 và 412 sang hai exception miền khác nhau mà không log body.
12. Khi custom Decoder để hỗ trợ một vendor format, làm thế nào bảo toàn ResponseEntity/Optional handling?
13. Tại sao không nên đọc file 500 MB qua `byte[]` và cần đóng `feign.Response`?
14. Spring Cloud OpenFeign mặc định retry khác Feign Core ra sao? Vì sao cần kiểm thử số HTTP attempt?
15. Tại sao Feign declarative API không đồng nghĩa non-blocking reactive client?
16. Hãy liệt kê tối thiểu tám trường hợp kiểm thử cho một endpoint gồm GET DTO, POST JSON và DELETE.

## 20. Tài liệu tham khảo

- **Spring Cloud OpenFeign — Reference:** client-specific configuration, SpringEncoder, ResponseEntityDecoder, SpringDecoder, timeout, dismiss404 và Retryer. https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html
- **Spring Cloud OpenFeign — Version 4.1 Reference:** các bean mặc định và cấu hình client theo tên. https://docs.spring.io/spring-cloud-openfeign/reference/4.1/spring-cloud-openfeign.html
- **Spring Cloud OpenFeign — Source:** cấu hình và implementation có thể thay đổi theo phiên bản. https://github.com/spring-cloud/spring-cloud-openfeign
- **OpenFeign — Main Repository:** Feign Core, Encoder/Decoder, ErrorDecoder, Response, Retryer và các transport modules. https://github.com/OpenFeign/feign
- **Feign Core — ErrorDecoder:** xử lý response lỗi, 404 và exception. https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/codec/ErrorDecoder.java
- **Feign Core — Response:** body stream và vòng đời close. https://github.com/OpenFeign/feign/blob/master/core/src/main/java/feign/Response.java
- **Spring Framework — HTTP Message Conversion:** chọn converter theo kiểu Java và media type. https://docs.spring.io/spring-framework/reference/web/webmvc/message-converters.html
- **RFC 9110 — HTTP Semantics:** Content-Type, Accept, status 201/202/204/404/409/412/422 và response metadata. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs:** định dạng body lỗi chuẩn. https://www.rfc-editor.org/rfc/rfc9457

**Ghi nhớ:** `Encoder` chịu trách nhiệm **Java object → request body**, `Decoder` chịu trách nhiệm **response body → Java return type**, còn `ErrorDecoder` xử lý **HTTP error → exception**. Trong Spring Cloud OpenFeign, chọn kiểu trả về đúng hợp đồng (DTO, generic, ResponseEntity, void, Optional hoặc raw Response) quan trọng không kém việc cấu hình JSON. Một client đáng tin cậy cần bổ sung timeout, retry/idempotency, connection lifecycle, logging an toàn và test HTTP thực tế.
