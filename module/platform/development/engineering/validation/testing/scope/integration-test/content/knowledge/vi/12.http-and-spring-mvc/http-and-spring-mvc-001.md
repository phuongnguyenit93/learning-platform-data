# Kiểm thử routing, binding và chuyển đổi request vào controller

Một API có thể trả HTTP `200` hoặc `201` nhưng vẫn xử lý sai request: URL vô tình khớp handler khác, giá trị `quantity` bị mất khi chuyển JSON vào DTO, `customerId` lấy từ query thay vì path, hoặc chuỗi ngày được parse theo định dạng không mong muốn. Nếu integration test chỉ gọi thẳng phương thức controller bằng Java, những lỗi này có thể không bao giờ xuất hiện.

**Kiểm thử routing, binding và chuyển đổi request vào controller** là xác minh *đường đi từ HTTP request thực sự được diễn giải bởi Spring MVC* đến phương thức controller và các argument của nó, trước khi tiếp tục quan sát nghiệp vụ bên dưới. Bài test phải trả lời được: request có đi tới đúng handler không, dữ liệu từ URL/header/query/body được lấy và chuyển kiểu đúng không, lỗi đầu vào có bị chặn đúng tầng không, và kết quả HTTP có tương ứng với contract không?

Bài thuộc chương **HTTP và Spring MVC** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Phạm vi học phần là thiết kế kiểm thử tích hợp cho API, service, database, messaging và các phụ thuộc bên ngoài; thực hành với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm xây dựng bộ test ổn định trong CI. Ở bài này, trọng tâm là **request đi vào controller qua Spring MVC**, sau đó mới chọn khi nào cần mở rộng kiểm chứng xuống database hoặc broker.

## 1. Request đi qua những bước nào trước controller?

Với Spring MVC trong servlet stack, đường xử lý khái quát như sau:

```mermaid
flowchart TD
    A["HTTP request: method, path, query, headers, body"] --> B["Servlet filters / Spring Security nếu có"]
    B --> C["DispatcherServlet"]
    C --> D["HandlerMapping chọn handler"]
    D --> E{"Đủ điều kiện route?"}
    E -- "Không" --> X["HTTP lỗi: 404 / 405 / 415 / 406 ..."]
    E -- "Có" --> F["HandlerAdapter xử lý method"]
    F --> G["Argument resolvers và data binding"]
    G --> H["Type conversion / HttpMessageConverter"]
    H --> I["Bean Validation nếu được kích hoạt"]
    I --> J{"Argument hợp lệ?"}
    J -- "Không" --> K["Exception resolver / @ControllerAdvice"]
    J -- "Có" --> L["Controller method"]
    L --> M["Service / Repository / dependencies"]
    M --> N["Return value handling / response conversion"]
    N --> O["HTTP status, headers và body"]
```

Sơ đồ chỉ thể hiện trách nhiệm chính; thứ tự chi tiết giữa argument resolver, converter, validator và exception handling thay đổi theo loại tham số và framework configuration. Một request có thể bị từ chối **trước khi controller được gọi**, ví dụ vì không khớp HTTP method hoặc không thể deserialize JSON.

### 1.1. Ranh giới cần đo bằng assertion

| Lớp xử lý | Ví dụ lỗi cần phát hiện | Assertion có ý nghĩa |
|---|---|---|
| Routing | `GET` vô tình khớp endpoint dành cho `POST` | HTTP method/path chọn đúng controller hoặc trả 405 |
| Path variable | `/orders/abc` bị chuyển thành ID sai | ID được parse thành UUID đúng; ID không hợp lệ bị từ chối |
| Query parameter | Bỏ qua `page` hoặc dùng sai default | Service nhận đúng giá trị đã chuyển kiểu |
| Headers | Thiếu tenant, correlation hoặc content type | Header được đọc đúng; thiếu header trả lỗi theo contract |
| Request body | JSON mapping thiếu field hoặc khác kiểu | DTO nhận đúng dữ liệu; payload không hợp lệ không đi vào service |
| Bean Validation | `quantity = 0` vẫn tới nghiệp vụ | HTTP 400 và không gọi service khi constraint bị vi phạm |
| Content negotiation | `Accept: application/xml` bị trả JSON không đúng contract | Đúng `Content-Type` hoặc trạng thái không chấp nhận |
| Response conversion | Trả body không đúng JSON schema | Kiểm cả status, header và field JSON |
| Downstream integration | Controller nhận đúng dữ liệu nhưng lưu DB sai | Bổ sung API → service → PostgreSQL test |

**Cảnh báo false positive:** `new OrderController(fakeService).create(dto)` chỉ kiểm Java method; nó bỏ qua `DispatcherServlet`, `HandlerMapping`, các HTTP message converters, binding và validation của Spring MVC.

## 2. Mapping: Spring chọn handler dựa trên những điều kiện nào?

Spring MVC không chỉ dựa vào tên method Java. `@RequestMapping` và các annotation rút gọn như `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, `@DeleteMapping` định nghĩa điều kiện chọn handler.

Một route có thể phụ thuộc đồng thời vào:

- **Đường dẫn URL:** `/api/v1/orders/{id}`, path pattern hoặc path prefix.
- **HTTP method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`…
- **Query parameters:** điều kiện `params = "mode=fast"` hoặc `params = "customerId"`.
- **Headers:** điều kiện `headers = "X-API-Version=2"`.
- **Kiểu body request:** `consumes = "application/json"`.
- **Kiểu response mà client chấp nhận:** `produces = "application/json"`.

Ví dụ:

```java
@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
class OrderController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        // ...
    }

    @GetMapping("/{id}")
    OrderResponse get(@PathVariable UUID id) {
        // ...
    }

    @GetMapping(
        path = "/search",
        params = "customerId"
    )
    List<OrderResponse> search(
            @RequestParam String customerId) {
        // ...
    }
}
```

Đây là ví dụ các route có cùng base path nhưng khác method, path và điều kiện query. Nếu `/search` có route tĩnh, Spring sẽ xét độ đặc hiệu của pattern khi chọn handler; đừng viết test dựa trên kỳ vọng mơ hồ rằng handler khai báo trước sẽ được ưu tiên.

### 2.1. Đường dẫn, trailing slash và URL encoding

Các cấu hình và phiên bản Spring Framework có thể khác nhau về trailing slash, path pattern matching và cách xử lý ký tự được mã hóa. Ví dụ `/api/v1/orders` và `/api/v1/orders/` không nên được xem là luôn tương đương nếu chưa xác định contract.

Một ma trận routing cơ bản:

| Request | Kỳ vọng minh họa |
|---|---|
| `POST /api/v1/orders` với JSON hợp lệ | Chọn create handler |
| `GET /api/v1/orders/{uuid}` | Chọn get handler |
| `GET /api/v1/orders/search?customerId=c1` | Chọn search handler |
| `PUT /api/v1/orders` không có mapping tương ứng | Thường 405 nếu path có handler nhưng method không được phép |
| `GET /api/v2/orders` khi chưa định nghĩa | Thường 404 |
| `GET /api/v1/orders/invalid-id` | Lỗi chuyển `String → UUID`, thường 400 |
| `POST /api/v1/orders/` | Phải assert theo quy định trailing-slash thực của API |

Với request `GET /search` **không có** `customerId`, kết quả tùy route mapping khác và chính sách của framework. Nếu chỉ tồn tại mapping đòi `params = "customerId"`, có thể xảy ra lỗi điều kiện tham số không khớp; không tự gán mã 404/400 khi chưa xác định cấu hình dự án.

### 2.2. Mã HTTP lỗi mapping không nên đoán từ một nguyên nhân

Trong cấu hình Spring MVC tiêu chuẩn, thường gặp:

| Vấn đề | Phản hồi thường gặp | Điều cần kiểm thêm |
|---|---|---|
| Không tìm thấy handler phù hợp | 404 | Có static resource handling, fallback routing hay exception handler tùy biến không? |
| Path phù hợp nhưng HTTP method sai | 405 | Header `Allow`, exception translation |
| Content type request không được handler chấp nhận | 415 | `consumes`, request `Content-Type` |
| Không thể tạo representation phù hợp `Accept` | 406 | `produces` và converter sẵn có |
| Thiếu query/header bắt buộc hoặc type conversion sai | 400 | Exception handler và error response |
| JSON body malformed hoặc không thể deserialize | 400 | Jackson configuration, loại lỗi được expose |
| Bean Validation thất bại | 400 theo thiết lập mặc định thường gặp | `@ControllerAdvice` có đổi status/body không? |

Các mã trên là định hướng, **không phải cam kết mọi project trả cùng JSON lỗi**, vì Spring Security, controller advice, cấu hình converters và phiên bản framework có thể thay đổi đường xử lý.

## 3. Binding: một giá trị đến từ đâu?

**Binding** là quá trình đưa dữ liệu HTTP vào tham số/đối tượng Java. Trong Spring MVC, những annotation sau có ngữ nghĩa khác nhau.

| Annotation | Nguồn dữ liệu | Ví dụ | Ghi chú |
|---|---|---|---|
| `@PathVariable` | Thành phần trong URL path | `/orders/{id}` → `UUID id` | Có bước convert `String → UUID` |
| `@RequestParam` | Query parameter hoặc form parameter theo bối cảnh | `?page=2` → `int page` | Có `required` và `defaultValue` |
| `@RequestHeader` | HTTP header | `X-Correlation-ID` | Header có thể thiếu hoặc nhiều giá trị |
| `@CookieValue` | Cookie | `SESSION=...` | Không tự xác thực nguồn cookie |
| `@RequestBody` | HTTP entity body | JSON → Java DTO | Qua `HttpMessageConverter` phù hợp |
| `@ModelAttribute` | Request parameters vào object/model | Form/query → filter DTO | Không đồng nghĩa JSON deserialization |
| `@RequestPart` | Part của multipart request | JSON part hoặc file part | Phụ thuộc Content-Type của từng part |
| `@RequestAttribute` | Attribute đã đặt trên request | Middleware → controller | Không phải giá trị trực tiếp từ query/body |

Ví dụ:

```java
@GetMapping("/api/v1/orders/{id}")
ResponseEntity<OrderResponse> find(
    @PathVariable("id") UUID orderId,
    @RequestParam(defaultValue = "false") boolean includeItems,
    @RequestHeader(name = "X-Correlation-ID", required = false)
        String correlationId
) {
    // ...
}
```

Trong ví dụ, test phải phân biệt:

- `orderId` lấy từ path và đã được chuyển thành `UUID`.
- `includeItems` lấy từ query và có default `false` khi không được cung cấp.
- `correlationId` lấy từ header; khi thiếu, giá trị có thể là `null` vì `required = false`.

Không kiểm điều này bằng cách gọi trực tiếp `find(uuid, false, null)`, vì như vậy **không xác minh** cơ chế trích xuất/convert HTTP.

### 3.1. Chuỗi rỗng, thiếu parameter và mặc định là các ca khác nhau

Với `@RequestParam(required = true)`, các trường hợp `?page=2`, `?page=` và không có `page` có thể được xử lý khác nhau. `defaultValue` còn có thể thay giá trị khi parameter thiếu hoặc rỗng theo cơ chế của Spring.

Thiết kế test nên chứa ít nhất:

1. Parameter hợp lệ.
2. Parameter bị thiếu.
3. Parameter rỗng.
4. Parameter có giá trị không thể chuyển kiểu.
5. Parameter lặp lại nhiều lần nếu endpoint có hỗ trợ danh sách.
6. Default và boundary value.

Nếu `page` có quy tắc tối thiểu 0 hoặc 1, cần cấu hình validation và assert quy tắc đó; chỉ việc chuyển `String → int` không tự từ chối một số âm.

### 3.2. Binding object từ query/form qua `@ModelAttribute`

Một endpoint tìm kiếm có thể dùng:

```java
public record SearchOrderFilter(
    String customerId,
    Integer page,
    String status
) {}

@GetMapping("/api/v1/orders")
List<OrderResponse> search(@ModelAttribute SearchOrderFilter filter) {
    // ...
}
```

Cơ chế tạo/ghi dữ liệu vào DTO của `@ModelAttribute` phụ thuộc khả năng bind record/constructor/setter và phiên bản Spring. Với record, hãy bảo đảm project thực sự hỗ trợ binding theo constructor mong đợi. Nếu không, dùng bean DTO có constructor/property thích hợp hoặc explicit query parameters.

**Không dùng `@RequestBody` để kỳ vọng Spring tự map `?page=2` thành JSON DTO.** `@RequestBody` hướng tới body qua message converter, còn `@ModelAttribute` hướng tới binding từ request parameters.

## 4. Chuyển đổi kiểu: request ban đầu là chuỗi, DTO có kiểu mạnh

Nhiều giá trị từ URL/header/query ban đầu được biểu diễn dưới dạng text. Spring dùng conversion service, property editors, formatter và các argument resolver để chuyển thành Java type phù hợp.

Ví dụ:

```java
@GetMapping("/api/v1/reports/{day}")
ReportResponse report(
    @PathVariable
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    LocalDate day,
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(required = false) OrderStatus status
) {
    // ...
}
```

Để kiểm chuyển đổi, không chỉ test `day = "2026-12-12"` mà còn cần `day = "12/12/2026"`, ngày không tồn tại, số âm, enum sai chữ hoa/thường và query rỗng theo contract.

### 4.1. Converter, Formatter và Jackson không cùng nhiệm vụ

| Trường hợp | Thành phần chính | Ví dụ |
|---|---|---|
| `@PathVariable UUID` | ConversionService / argument resolver | `"8fae..."` → `UUID` |
| `@RequestParam LocalDate` với `@DateTimeFormat` | Formatter/ConversionService | `"2026-12-12"` → `LocalDate` |
| `@RequestParam OrderStatus` | Converter enum thích hợp | `"CREATED"` → `OrderStatus.CREATED` |
| `@RequestBody CreateOrderRequest` từ JSON | `HttpMessageConverter` và Jackson nếu được cấu hình | JSON object → record/class |
| JSON response từ controller | Return value handler / `HttpMessageConverter` | Record/class → JSON |

Nếu hệ thống cần nhận `status=created` nhưng enum là `CREATED`, hãy quyết định đó là một giá trị hợp lệ theo contract hay không. Có thể đăng ký converter riêng; **không mặc định conversion enum luôn ignore case**.

### 4.2. Bẫy về số và boolean

`quantity` có các trường hợp quan trọng:

- JSON number `2`.
- JSON string `"2"`.
- JSON decimal `2.5`.
- JSON negative `-1`.
- JSON null.
- Trường bị thiếu.
- Số quá lớn vượt giới hạn kiểu `Integer`.

Jackson có thể thực hiện coercion tùy `ObjectMapper` configuration và version. Nếu API **phải từ chối** string cho integer, không thể chỉ dựa vào một test bình thường và giả định mọi cấu hình mặc định đều strict; phải cấu hình coercion rõ và kiểm ca `"quantity":"2"`.

Với query `@RequestParam boolean enabled`, conversion có thể chấp nhận một số dạng text như `true`/`false` ngoài đúng hai chuỗi đó tùy conversion service. Nếu contract yêu cầu chỉ một dạng cụ thể, cần validator/converter có chủ đích và các test negative.

## 5. JSON body: `@RequestBody`, Jackson và Bean Validation

Một DTO tạo order có thể là:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
```

Ví dụ này dùng namespace `jakarta.validation` phù hợp các dòng Spring Boot 3.x. Các dự án Spring Boot 2.x thường dùng namespace `javax.validation`; cần chọn dependency/import theo version thực tế.

Giả sử controller khai báo:

```java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderResponse> create(
    @Valid @RequestBody CreateOrderRequest request
) {
    // ...
}
```

Các pha cần kiểm:

1. `Content-Type` cho biết body được gửi theo format mà route có thể tiêu thụ.
2. `HttpMessageConverter` được chọn để deserialize body; với JSON thường là Jackson converter.
3. JSON được map vào DTO; những field bị thiếu có thể tạo `null` với kiểu reference.
4. `@Valid` kích hoạt Bean Validation cho đối tượng argument khi cơ chế hỗ trợ đã được cấu hình.
5. Nếu validation thất bại, controller có thể không được gọi.
6. Nếu hợp lệ, controller nhận DTO với giá trị đã được chuyển đổi.

**`@Valid` không phải là cơ chế chống mọi JSON sai kiểu.** JSON không parse được có thể thất bại **trước bước Bean Validation**; còn một JSON parse được nhưng `quantity = 0` có thể bị từ chối bởi `@Min(1)` sau đó. Hai lỗi cần phân biệt trong bài test khi API contract yêu cầu error code/body cụ thể.

### 5.1. Ma trận body cần có

| Body | Bước có thể thất bại | Mong đợi theo ví dụ contract |
|---|---|---|
| `{"customerId":"c1","sku":"b1","quantity":2}` | Không | Đi vào service |
| `{"customerId":"","sku":"b1","quantity":2}` | Bean Validation | 400 |
| `{"customerId":"c1","sku":"b1","quantity":0}` | Bean Validation | 400 |
| `{"customerId":"c1","sku":"b1"}` | Bean Validation vì `quantity == null` | 400 |
| `{"customerId":"c1","sku":"b1","quantity":null}` | Bean Validation vì `@NotNull` | 400 |
| `{"customerId":"c1","sku":"b1","quantity":"oops"}` | JSON deserialization | 400 |
| `{"customerId":"c1",` | JSON parsing | 400 |
| Body rỗng dù `@RequestBody` bắt buộc | Request body resolution | 400 |
| JSON có field lạ | Phụ thuộc Jackson unknown-property policy | Định nghĩa contract rồi test |

Mã phản hồi **400** mô tả chính sách thông dụng trong Spring MVC. Nếu ứng dụng có `@RestControllerAdvice` trả 422 cho Bean Validation hoặc có error schema riêng, test phải áp dụng **contract của ứng dụng**, không dùng bảng như bộ quy tắc tuyệt đối.

### 5.2. Kiểm phản hồi lỗi đủ chính xác nhưng không giòn

Không nên chỉ assert status 400 nếu hệ thống có error contract công khai. Có thể kiểm các thuộc tính ổn định như:

```json
{
  "code": "INVALID_REQUEST",
  "message": "Request contains invalid fields",
  "fields": [
    {"name": "quantity", "reason": "must be greater than or equal to 1"}
  ]
}
```

Đây là **schema minh họa**, không phải format lỗi mặc định của mọi Spring Boot version. Tránh assert nguyên văn thông điệp từ validation provider nếu nội dung phụ thuộc locale, version hoặc wording, trừ khi wording thật sự là contract cần giữ.

Bài test tốt còn xác minh service/repository **không nhận lệnh tạo đơn** khi controller đã từ chối body, tránh hiện tượng request lỗi nhưng vẫn tạo side effect.

## 6. Chọn cấp kiểm thử: gọi controller, MockMvc hay HTTP server thật?

| Cách kiểm thử | Có đi qua Spring MVC routing/binding? | Có kiểm socket HTTP thật? | Dùng khi |
|---|---|---|---|
| Gọi Java method trực tiếp | Không | Không | Unit test logic trong controller |
| `MockMvcBuilders.standaloneSetup(controller)` | Có một phần MVC infrastructure được tạo thủ công | Không | Kiểm controller và các resolver được cấu hình tường minh |
| `@WebMvcTest` + `MockMvc` | Có MVC slice theo cấu hình Spring Boot | Không | Routing, binding, validation, error mapping |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Có MVC qua application context được nạp | Không | API → service → repository/DB trong JVM |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | Có và đi qua embedded HTTP server | Có (loopback) | HTTP stack, server thread, filter, serialization |
| Test trên hệ thống đã deploy | Theo deployment thực | Có, gồm các tầng ingress đã cấu hình | TLS/proxy/routing/network giữa service |

`MockMvc` là lựa chọn rất phù hợp cho đề bài routing/binding vì nó chạy qua hạ tầng Spring MVC **mà không cần mở TCP port**. Nhưng nếu mục tiêu là HTTP/2, TLS termination, reverse proxy, container network hay hành vi của web server, phải bổ sung test ở tầng tương ứng.

### 6.1. Cần tránh ngộ nhận về `@WebMvcTest`

`@WebMvcTest(OrderController.class)` thường khởi tạo MVC infrastructure và controller được chọn, cùng những web components thích hợp như controller advice, JSON converters, filters theo cấu hình. Nó **không tự nạp toàn bộ service, repository, message broker**.

Nếu controller cần `OrderApplicationService` thì phải cấp một collaborator hợp lệ cho slice, ví dụ mock/fake hoặc bean import có mục đích. Khi đang kiểm **binding**, mock service phù hợp để kiểm controller nhận được DTO gì. Khi đang kiểm **API → database**, không được dùng mock repository rồi tuyên bố đã kiểm PostgreSQL.

### 6.2. Security nằm trước controller

Nếu ứng dụng dùng Spring Security, request có thể bị từ chối bởi filter chain trước khi đạt tới mapping hoặc controller. Ví dụ POST có thể cần authentication và CSRF token theo chính sách bảo mật hiện tại.

Đừng dùng `@AutoConfigureMockMvc(addFilters = false)` một cách mặc định chỉ để làm test xanh: cách đó bỏ qua một ranh giới có thể là một phần của API contract. Với test mục tiêu là MVC binding không bao gồm security, có thể tách cấu hình có chủ đích; với test API security, gửi request với authentication/CSRF phù hợp và assert status đúng.

Các đoạn test bên dưới **giả định không có security filter cản request**, hoặc security đã được cấu hình để cho phép request thử nghiệm. Nếu project có Spring Security thì cần thêm `spring-security-test` và sử dụng request post-processors, ví dụ `with(csrf())`, hoặc cấu hình mock user theo policy thực tế.

## 7. Ví dụ controller có contract rõ ràng

Giả định một controller Spring Boot 3.x xử lý đơn hàng. Để có ví dụ tự chứa về MVC, ta dùng một service interface; phần triển khai thật sẽ được đưa vào trong application code.

Request và response:

```java
import java.util.UUID;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderResponse(
    UUID id,
    String customerId,
    String sku,
    int quantity
) {}

public interface OrderApplicationService {
    OrderResponse create(CreateOrderRequest request);
    OrderResponse find(UUID id);
}
```

Controller:

```java
import java.net.URI;
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public class OrderController {

    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body) {

        OrderResponse created = service.create(body);

        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + created.id()))
            .body(created);
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResponse> get(
            @PathVariable UUID id) {
        return ResponseEntity.ok(service.find(id));
    }
}
```

**Đường đi cần chứng minh cho POST:**

```text
POST /api/v1/orders
    Content-Type: application/json
    Accept: application/json
    body: {"customerId":"...","sku":"...","quantity":2}
       |
       v
@RequestMapping + @PostMapping
       |
       v
Jackson: JSON -> CreateOrderRequest
       |
       v
Bean Validation: @NotBlank, @NotNull, @Min
       |
       v
OrderController.create(body)
       |
       v
OrderApplicationService.create(body)
       |
       v
HTTP 201 + Location + JSON OrderResponse
```

Việc trả `201 Created` và `Location` là một lựa chọn contract minh họa. Không phải mọi REST API phải trả body giống ví dụ; kiểm theo đặc tả dự án.

### 7.1. Vì sao dùng `Integer` thay vì `int` ở request DTO?

Với `int`, giá trị primitive không biểu diễn được `null`, nên khi thiếu field hoặc JSON null có thể bị chuyển thành default hay gây lỗi tùy deserialization config. Dùng `Integer` cùng `@NotNull` giúp thể hiện **trường bắt buộc** rõ hơn trong Bean Validation. Điều đó không thay thế test các trường hợp thiếu, null và sai kiểu.

### 7.2. Vì sao `Location` cần được assert?

Một test chỉ kiểm HTTP 201 có thể bỏ qua lỗi tạo resource URL:

- Ghép sai version API.
- Trả `Location` trỏ nhầm ID.
- Thiếu header trong khi public contract yêu cầu.
- Có response body nhưng không thể truy cập resource mới qua GET.

Trong API trả resource location, kiểm cả ID trong body và `Location` giúp đảm bảo response conversion và semantics nhất quán.

## 8. Ví dụ JUnit + `@WebMvcTest` kiểm routing, binding và validation

Để tách MVC khỏi database, ví dụ sử dụng `@WebMvcTest` cho `OrderController` và khai báo service mock như một bean trong test configuration. Cách này tránh phụ thuộc vào annotation mock bean có tên khác giữa các dòng Spring Boot; Mockito được cung cấp bởi `spring-boot-starter-test` tương ứng.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(OrderControllerMvcIT.TestBeans.class)
class OrderControllerMvcIT {

    private static final UUID ORDER_ID =
        UUID.fromString("c5a3579e-b64f-448b-bbd7-2e7894f3d31a");

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderApplicationService service;

    @BeforeEach
    void resetMockBetweenTestMethods() {
        Mockito.reset(service);
    }

    @Test
    void postRouteBindsJsonAndReturnsCreatedResource() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(
                ORDER_ID, "it-customer-1", "book-01", 2));

        String json = """
            {
              "customerId":"it-customer-1",
              "sku":"book-01",
              "quantity":2
            }
            """;

        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/api/v1/orders/" + ORDER_ID))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
            .andExpect(jsonPath("$.customerId").value("it-customer-1"))
            .andExpect(jsonPath("$.quantity").value(2));

        ArgumentCaptor<CreateOrderRequest> captured =
            ArgumentCaptor.forClass(CreateOrderRequest.class);

        verify(service).create(captured.capture());

        assertThat(captured.getValue().customerId())
            .isEqualTo("it-customer-1");
        assertThat(captured.getValue().sku())
            .isEqualTo("book-01");
        assertThat(captured.getValue().quantity())
            .isEqualTo(2);
    }

    @Test
    void invalidQuantityIsRejectedBeforeService() throws Exception {
        String json = """
            {
              "customerId":"it-customer-2",
              "sku":"book-01",
              "quantity":0
            }
            """;

        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    void getConvertsUuidPathVariable() throws Exception {
        when(service.find(ORDER_ID))
            .thenReturn(new OrderResponse(
                ORDER_ID, "it-customer-1", "book-01", 2));

        mvc.perform(get("/api/v1/orders/{id}", ORDER_ID)
                    .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(ORDER_ID.toString()));

        verify(service).find(ORDER_ID);
    }

    @Test
    void malformedUuidIsRejectedBeforeService() throws Exception {
        mvc.perform(get("/api/v1/orders/not-a-uuid"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    void unsupportedMethodIsRejected() throws Exception {
        mvc.perform(put("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{}"))
            .andExpect(status().isMethodNotAllowed());

        verifyNoInteractions(service);
    }

    @Test
    void wrongContentTypeIsRejected() throws Exception {
        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                    .content("customerId=c1&sku=b1&quantity=2"))
            .andExpect(status().isUnsupportedMediaType());

        verifyNoInteractions(service);
    }

    @Test
    void unacceptableResponseTypeIsRejected() throws Exception {
        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_XML)
                    .content("""
                        {"customerId":"c1","sku":"b1","quantity":2}
                        """))
            .andExpect(status().isNotAcceptable());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {

        @Bean
        OrderApplicationService orderApplicationService() {
            return Mockito.mock(OrderApplicationService.class);
        }
    }
}
```

**Điều kiện để ví dụ có ý nghĩa:** source code có DTO/controller/interface ở mục 7, các dependency Spring Boot MVC Test, JUnit Jupiter, Mockito và Jakarta Bean Validation (thường có từ `spring-boot-starter-validation` nếu dự án khai báo). Nếu thiếu Bean Validation provider, ca `quantity = 0` không còn chứng minh rule như kỳ vọng. Các ví dụ dùng Spring Boot 3.x; khi dự án dùng Boot 4 hoặc các API đã thay đổi, kiểm đúng package/artifact tương ứng. Nếu security filter cản request, phải thiết lập security theo contract trước khi kiểm routing/binding.

### 8.1. Vì sao phải capture DTO được truyền vào service?

Chỉ assert HTTP 201 là chưa đủ vì service mock có thể trả response “đúng” dù controller làm mất một field. `ArgumentCaptor` giúp chứng minh **giá trị controller truyền sang service sau JSON binding**.

Những assertion có giá trị:

- `customerId` trùng JSON nguồn, không bị trim/lowercase nếu contract không yêu cầu.
- `sku` được giữ nguyên đúng định dạng.
- `quantity` được chuyển thành số nguyên `2`.
- Sau lỗi validation/conversion, service **không nhận bất kỳ lệnh nào**.

Nhưng captor này không chứng minh database đã lưu. Nếu mục tiêu là đường API → repository thật, cần bổ sung test `@SpringBootTest` ở mục tiếp theo.

### 8.2. Vì sao reset Mockito giữa các test?

`@WebMvcTest` dùng Spring TestContext và có thể tái sử dụng context giữa test methods. Bean mock do `@TestConfiguration` tự tạo là một singleton theo lifecycle của context; nó có thể giữ stubbing/interaction của method trước. `@BeforeEach Mockito.reset(service)` làm ví dụ này tách các test method.

Nếu sử dụng annotation bean override do Spring Boot/Spring Framework cung cấp (chẳng hạn `@MockBean` hoặc `@MockitoBean` ở các phiên bản tương ứng), framework có cơ chế quản lý/reset riêng theo cấu hình. Không mặc định mang quy tắc reset của cách tự tạo mock sang mọi API khác.

### 8.3. Ca response 406 phụ thuộc mapping `produces`

Trong ví dụ, controller khai báo `produces = application/json`. Vì vậy request `Accept: application/xml` không thỏa route có representation phù hợp, thường nhận 406 ở MVC layer. Nếu ứng dụng có converter hoặc controller advice trả XML, hoặc route thực không có `produces`, kỳ vọng cần được xét lại.

Không áp đặt status ở những trường hợp contract cho phép nhiều kiểu response.

## 9. Negative test nên kết hợp status với việc handler không chạy

Một số bài test chỉ kiểm `status().isBadRequest()` nhưng không biết lỗi xuất hiện ở tầng nào. Hãy ghép assertion phù hợp.

| Tình huống | Assertion thứ nhất | Assertion thứ hai |
|---|---|---|
| JSON sai cú pháp | HTTP 400 | Service chưa nhận lệnh |
| UUID path sai | HTTP 400 | Method tìm kiếm service không được gọi |
| Quantity vi phạm `@Min` | HTTP lỗi theo contract | Không tạo order/side effect |
| HTTP method sai | 405 | Service không chạy |
| `Content-Type` sai | 415 | Service không chạy |
| `Accept` không phù hợp | 406 | Service không chạy |
| Request hợp lệ | 201, header/JSON đúng | Captor chứng minh field binding đúng |
| Header bắt buộc thiếu | 400 hoặc policy-specific | Không gọi nghiệp vụ trước khi xác thực header |
| User chưa xác thực | 401/403 tùy policy | Không lẫn lỗi security với lỗi binding |

Khi thêm `@ControllerAdvice`, error response schema cũng phải được kiểm. Nhưng đừng quá gắn với exception message nội bộ của Spring/Jackson vì wording dễ thay đổi theo version.

**Bẫy test âm tính:** nếu mock service không bao giờ được gọi vì request đã bị Spring Security chặn từ đầu, bài test validation có thể xanh giả khi chỉ assert `4xx`. Do đó, cần assert **mã lỗi cụ thể**, error code theo contract và điều kiện security hợp lệ để phân biệt ranh giới.

## 10. Mở rộng kiểm chứng API → service → PostgreSQL với Testcontainers

`@WebMvcTest` tốt cho controller binding nhưng không chứng minh dữ liệu đã được lưu. Khi cần bảo vệ đường đi **HTTP request → MVC → service → repository → PostgreSQL**, dùng một integration test có Spring context và database thật.

```mermaid
sequenceDiagram
    participant T as JUnit + MockMvc
    participant MVC as Spring MVC
    participant S as OrderService
    participant DB as PostgreSQL Testcontainer
    T->>MVC: POST /api/v1/orders với JSON hợp lệ
    MVC->>MVC: Route / bind / validate
    MVC->>S: create(CreateOrderRequest)
    S->>DB: INSERT order trong transaction
    S->>DB: COMMIT
    S-->>MVC: OrderResponse
    MVC-->>T: 201 + Location + JSON
    T->>DB: Đọc order đã lưu theo ID
    DB-->>T: Customer/SKU/quantity
```

Ví dụ dưới đây **giả định** ứng dụng có `CheckoutApplication`, `OrderController`, implementation `OrderApplicationService` thật, `OrderRepository` và schema/migration PostgreSQL. Các tên đó là ví dụ domain; source code của hệ thống cần triển khai theo contract tương ứng.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Testcontainers
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", db::getJdbcUrl);
        props.add("spring.datasource.username", db::getUsername);
        props.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void bindsAndPersistsQuantityOnRealPostgres() throws Exception {
        String customerId = "it-" + UUID.randomUUID();

        String json = """
            {
              "customerId":"%s",
              "sku":"book-01",
              "quantity":2
            }
            """.formatted(customerId);

        var result = mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.quantity").value(2))
            .andReturn();

        String idText = JsonPath.read(
            result.getResponse().getContentAsString(), "$.id");
        UUID id = UUID.fromString(idText);

        var persisted = orders.findById(id);

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
            .isEqualTo(customerId);
        assertThat(persisted.orElseThrow().getQuantity())
            .isEqualTo(2);
    }
}
```

Ví dụ yêu cầu Spring Boot Test starter, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL module và migration hoặc schema setup của dự án. Tọa độ artifact/package của Testcontainers có thể khác giữa các major version; chọn cùng một bộ phiên bản dependency được dự án quản lý.

### 10.1. Những lỗi mà test kết hợp có thể phát hiện thêm

- DTO đã map đúng nhưng service truyền nhầm `quantity` vào entity.
- Repository mapping bỏ quên field.
- Database constraint hoặc SQL dialect không phù hợp.
- Migration thiếu cột.
- Transaction không commit như mong đợi.
- API trả ID không trùng ID thực được lưu.

Đổi lại, bài test rộng hơn có chi phí khởi tạo application context, PostgreSQL container và migration. Không cần dùng nó cho mọi biến thể JSON sai kiểu; nên có cả test MVC hẹp và một số bài API → DB tích hợp quan trọng.

### 10.2. Lưu ý về transaction của test

Nếu gắn `@Transactional` lên test method, một request `MockMvc` đồng bộ có thể tham gia test-managed transaction, làm assertion repository thấy dữ liệu chưa commit trong cùng transaction và cuối cùng rollback. Điều đó **không chứng minh** database state sau commit.

Để kiểm committed state như trong ví dụ:

- Không đặt transaction bao ngoài test method nếu không có nhu cầu cụ thể.
- Gọi service qua Spring proxy với transaction boundary thật.
- Đọc lại dữ liệu sau khi request xử lý xong, trong transaction thích hợp.
- Dùng query/transaction khác hoặc clear persistence context khi cần tránh first-level cache.
- Cleanup theo ID test hoặc dùng database/container riêng có vòng đời rõ.

Với `RANDOM_PORT`, request đi qua embedded server thread nên rollback của test method không tự dọn transaction phía server.

## 11. Header, query, path và body: đặt test theo nguồn dữ liệu

Một endpoint có thể dùng cùng tên logic từ nhiều nguồn. Ví dụ:

```java
@GetMapping("/api/v1/tenants/{tenantId}/orders/{orderId}")
ResponseEntity<OrderResponse> get(
    @PathVariable UUID tenantId,
    @PathVariable UUID orderId,
    @RequestHeader("X-Correlation-ID") String correlationId,
    @RequestParam(defaultValue = "false") boolean includeItems
) {
    // ...
}
```

Các tình huống cần kiểm:

| Test case | Đầu vào | Điều cần xác minh |
|---|---|---|
| Path values | Hai UUID khác nhau | Đúng tenantId/orderId, không đảo vị trí |
| Header present | `X-Correlation-ID: trace-123` | Handler nhận đúng string |
| Header missing | Không có correlation header | Lỗi bắt buộc, thường 400 |
| Query absent | Không có `includeItems` | Default false |
| Query valid | `?includeItems=true` | Boolean true |
| Query invalid | `?includeItems=perhaps` | Lỗi conversion theo contract |
| Header with unexpected input | Header rất dài/không hợp lệ | Chính sách validation và giới hạn |

Có thể dùng captor cho một service method nhận command object chứa các giá trị đã trích xuất. Nếu handler chỉ chuyển tiếp chúng, captor làm rõ liệu annotation và tên biến đã đúng hay không.

### 11.1. Khi nào phải chỉ định tên trong annotation?

`@PathVariable UUID id` và `@RequestParam String sort` có thể dựa vào parameter name metadata của Java/Spring. Nếu build không cung cấp tên parameter phù hợp hoặc tên argument không khớp path placeholder, binding có thể lỗi. Để giảm phụ thuộc vào metadata khi cần, khai báo tường minh:

```java
@PathVariable("orderId") UUID id
@RequestParam(name = "page", defaultValue = "0") int page
@RequestHeader("X-Correlation-ID") String correlation
```

Một test HTTP thực sẽ phát hiện lỗi mapping tên này; gọi Java method trực tiếp sẽ không.

### 11.2. Dữ liệu lặp và collection binding

Một endpoint hỗ trợ `?status=CREATED&status=PAID` có thể bind vào `List<OrderStatus>` hoặc array nếu khai báo phù hợp. Cần kiểm:

- Thứ tự nếu contract coi thứ tự có ý nghĩa.
- Phần tử rỗng.
- Một phần tử sai enum.
- Danh sách rất dài hoặc vượt ngưỡng.
- Khi không có param: null, empty hay default theo API?

Không mặc định việc cung cấp một chuỗi phân tách bằng dấu phẩy tương đương nhiều query parameters; kiểm hành vi converter thực tế mà ứng dụng hỗ trợ.

## 12. Multipart, file upload và form binding

Một API upload thường dùng `multipart/form-data` và có thể gồm cả metadata lẫn file.

```java
@PostMapping(
    path = "/api/v1/documents",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> upload(
    @RequestPart("file") MultipartFile file,
    @RequestParam("category") String category
) {
    // ...
    return ResponseEntity.accepted().build();
}
```

Kiểm bằng `MockMvcRequestBuilders.multipart(...)`:

```java
MockMultipartFile file = new MockMultipartFile(
    "file",
    "invoice.txt",
    MediaType.TEXT_PLAIN_VALUE,
    "invoice-data".getBytes(StandardCharsets.UTF_8)
);

mvc.perform(multipart("/api/v1/documents")
        .file(file)
        .param("category", "invoice"))
    .andExpect(status().isAccepted());
```

Ví dụ có controller/service phù hợp trong context, cần import `MockMultipartFile` và `StandardCharsets`. Với multipart test, nên thêm ca thiếu part, MIME type không được phép, file rỗng, quá kích thước giới hạn, tên file có ký tự đặc biệt, và bảo đảm không ghi file vào vùng dữ liệu ngoài scope test.

**Giới hạn:** multipart MockMvc không chứng minh hoàn toàn hành vi reverse proxy, upload streaming hoặc cấu hình tối đa kích thước thực của deployment. Các quy tắc file size có thể do servlet container hoặc ingress kiểm; khi cần, bổ sung test server/deployment.

## 13. Kiểm thử response conversion và content negotiation

Routing/binding không kết thúc ở lúc controller được gọi. HTTP response còn có:

- **Status:** 200, 201, 204, 400, 404...
- **Headers:** `Content-Type`, `Location`, `ETag`, cache-control, correlation ID...
- **Body:** field JSON, kiểu dữ liệu, null/default, danh sách hoặc error schema.
- **Media type:** `Accept` phía client và `produces` của handler.
- **Encoding:** Unicode, UTF-8, special characters.

Ví dụ assertion:

```java
mvc.perform(get("/api/v1/orders/{id}", ORDER_ID)
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
    .andExpect(jsonPath("$.quantity").value(2));
```

Nếu test một endpoint trả `204 No Content`, không nên đồng thời kỳ vọng JSON body. Nếu có `Location`, kiểm giá trị tuyệt đối/tương đối theo contract. `Content-Type` có thể chứa charset; dùng matcher compatible khi mục tiêu là media type tương thích thay vì so khớp nguyên văn không cần thiết.

### 13.1. Unicode và normalization

Dữ liệu người dùng có tiếng Việt như `"Nguyễn Văn An"` hoặc SKU có ký tự đặc biệt giúp phát hiện lỗi encoding, serializer và database collation.

```json
{
  "customerId": "khach-viet-001",
  "sku": "sach-tieng-viet",
  "quantity": 2,
  "displayName": "Sách tiếng Việt"
}
```

Nếu DTO/controller có `displayName`, test nên kiểm field được giữ nguyên sau JSON round-trip và sau lưu database khi đó là mục tiêu. Tuy nhiên, **không mặc định so sánh chuỗi Unicode theo byte** nếu hệ thống có quy tắc normalization chính thức; quy tắc này cần được định nghĩa rõ.

## 14. Exception handling: phân biệt lỗi binding và lỗi nghiệp vụ

Hai loại lỗi có thể cùng trả HTTP 400 nhưng nguồn khác nhau:

1. **Lỗi nhập liệu:** JSON malformed, sai type, thiếu required param, Bean Validation thất bại.
2. **Lỗi nghiệp vụ:** `OrderService` từ chối order vì tồn kho không đủ hoặc trạng thái không hợp lệ.

Nếu API public contract có mã lỗi khác nhau, cần kiểm ngay từ MVC slice hoặc integration context thích hợp.

Ví dụ controller advice:

```java
@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> invalidBody(
            MethodArgumentNotValidException exception) {

        return ResponseEntity.badRequest()
            .body(new ApiError(
                "INVALID_REQUEST",
                "Input fields are invalid"
            ));
    }
}

record ApiError(String code, String message) {}
```

Đây là ví dụ rút gọn; ứng dụng production có thể cần danh sách field errors, localized messages, trace ID, cấu trúc `ProblemDetail` hoặc cơ chế error contract khác. Chỉ thiết kế một error schema có các thành phần thực sự ổn định.

### 14.1. Nên test những loại exception nào?

| Trường hợp | Nguồn lỗi thường gặp | Hướng kiểm |
|---|---|---|
| JSON sai cú pháp | `HttpMessageNotReadableException` | 400 + error code, không gọi service |
| `@Valid @RequestBody` thất bại | `MethodArgumentNotValidException` trong nhiều trường hợp | 400 + field error nếu contract yêu cầu |
| `@RequestParam int` không chuyển được | Type mismatch/conversion error | 400 và tên param |
| UUID path sai | Type mismatch | 400, không vào service |
| Không có route | MVC no-handler/resource handling | 404 theo contract |
| Tranh chấp business key | Service/DB constraint conflict được translate | 409 nếu API định nghĩa như vậy |
| Không tìm thấy entity | Business exception → handler | 404 (không nhầm với thiếu route) |
| Client chưa được xác thực | Security filters | 401 theo policy |
| Client thiếu quyền | Security filters | 403 theo policy |

Không nên chỉ viết một `@ExceptionHandler(Exception.class)` trả HTTP 200 hoặc 400 cho tất cả lỗi; cách đó che giấu bug server, làm test xanh giả và phá semantics của HTTP. Nếu có handler tổng quát, vẫn phải phân loại lỗi theo contract.

### 14.2. Mô tả lỗi phải tránh lộ thông tin

Error body không nên phản hồi SQL nội bộ, stack trace, credential hay thông tin nhạy cảm. Integration test có thể kiểm error response có correlation ID và code phù hợp nhưng **không** tiết lộ exception detail từ persistence/network ở các lỗi đầu vào thông thường.

## 15. Chẩn đoán routing và binding khi test thất bại

Một số symptom thường gặp:

| Triệu chứng | Khả năng nguyên nhân | Cách điều tra |
|---|---|---|
| 404 dù đã khai báo `@GetMapping` | Base path khác, controller không được scan, path pattern khác | Xem `RequestMappingHandlerMapping` và test URL |
| 405 khi gọi POST | Chỉ có GET mapping tại path | Kiểm HTTP method/`Allow` |
| 415 khi gửi JSON | `Content-Type` sai hoặc `consumes` không phù hợp | Kiểm request headers và message converters |
| 406 khi client gửi `Accept` | `produces` không phù hợp | Kiểm media types của controller và converters |
| 400 với UUID hợp lệ | Tên `@PathVariable` không khớp, argument resolver hoặc validation | Xem resolved exception |
| 400 khi quantity là `"2"` | Jackson coercion được cấu hình strict | So với JSON contract mong muốn |
| Request hợp lệ nhưng service không chạy | Security/filter chặn hoặc validation lỗi | Kiểm response status, security, resolved exception |
| `@WebMvcTest` không khởi động | Service collaborator thiếu hoặc configuration import sai | Cấp bean mock/fake đúng phạm vi |
| Test xanh với mock nhưng DB sai | Chỉ test MVC, chưa kiểm persistence | Thêm API → service → PostgreSQL test |
| Test chạy riêng xanh, suite đỏ | State mock/fixture/cache context dùng chung | Reset theo lifecycle; scope ID riêng |
| Request POST trả 403 ngoài dự kiến | CSRF/authorization | Sử dụng Spring Security Test và policy đúng |
| DB tích hợp lỗi trên CI | Port/driver/schema/container readiness | Dùng Testcontainers property động, xem log |

`MockMvc` có hỗ trợ in request/result khi chẩn đoán:

```java
mvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(json))
    .andDo(print())
    .andExpect(status().isCreated());
```

`print()` hữu ích khi phát triển nhưng cần chú ý log có thể chứa request/response nhạy cảm. Không bật in toàn bộ body/token trên CI production-like; có thể redaction hoặc chỉ bật khi fail theo chính sách dự án.

### 15.1. Kiểm handler thực sự được chọn

Khi nhiều route gần giống nhau, ngoài HTTP status có thể kiểm tên handler đã khớp bằng matcher của Spring MVC Test:

```java
mvc.perform(get("/api/v1/orders/{id}", ORDER_ID))
    .andExpect(handler().handlerType(OrderController.class))
    .andExpect(handler().methodName("get"))
    .andExpect(status().isOk());
```

Ví dụ chỉ chạy nếu service trong test đã được cấu hình trả kết quả hợp lệ. Handler matcher là một công cụ tốt để khẳng định routing thực, đặc biệt khi lỗi có thể bị che bởi nhiều endpoint cùng trả HTTP 200. Không lạm dụng matcher này trong mọi test nếu mục tiêu chỉ là contract bên ngoài; tên method là implementation detail có thể refactor.

## 16. Fixture, transaction và song song CI ở tầng HTTP

Ngay cả bài test tập trung vào MVC cũng cần isolation nếu test ghi trạng thái, dùng Spring context cached hoặc chạy nhiều worker.

### 16.1. Tách dữ liệu ở đúng ranh giới

Ví dụ request ID riêng:

```java
String customerId = "it-" + UUID.randomUUID();
String idempotencyKey = "idem-" + UUID.randomUUID();
String correlationId = UUID.randomUUID().toString();
```

Với bài test retry, giữ **cùng `idempotencyKey`** cho các lần gửi lại cùng một logical request. Giữa những test/worker không liên quan, dùng key khác nhau.

| State dùng chung | Rủi ro | Cách cô lập |
|---|---|---|
| Mockito mock singleton trong context | Stubbing và interaction rò sang test kế tiếp | Reset hoặc dùng cơ chế mock lifecycle được framework hỗ trợ |
| PostgreSQL database | Unique key/transaction và cleanup đụng nhau | UUID riêng, query theo ownership, schema/container riêng khi cần |
| Redis/cache | Key và TTL bị ghi đè | Prefix theo test run/invocation |
| Kafka/RabbitMQ | Message, topic, consumer group dùng chung | Event/correlation ID và resource scope phù hợp |
| HTTP stub request journal | Assertion đếm request của test khác | Reset per test hoặc instance riêng |
| File upload directory | Tên file đụng nhau, cleanup xóa nhầm | Prefix riêng và cleanup có giới hạn |

### 16.2. Chọn transaction theo mục tiêu test

- `@WebMvcTest` với service mock thường không cần database transaction.
- `@SpringBootTest` + `MockMvc` gọi service thật có thể dùng transaction, nhưng nếu test method có `@Transactional`, các bước đồng bộ có thể cùng transaction và cuối test rollback.
- `@SpringBootTest(RANDOM_PORT)` đưa request vào server thread/transaction khác; rollback test method không tự dọn state phía server.
- Nếu cần chứng minh dữ liệu đã commit, tránh assert chỉ từ JPA managed entity đang nằm trong context; dùng transaction đọc phù hợp sau request.
- Nếu có outbox/event sau commit, test phải chờ mốc commit và kết quả downstream riêng.

Không dùng `@DirtiesContext` để “dọn database”: nó loại Spring context khỏi cache, không xóa order đã commit hoặc message đã gửi.

### 16.3. CI nên chạy những nhóm nào?

| Nhóm | Công cụ | Hạ tầng | Tần suất gợi ý |
|---|---|---|---|
| Routing/binding/validation | `@WebMvcTest` + MockMvc | JVM | Mỗi PR |
| Conversion/config đặc thù | MVC slice với custom converters/advice | JVM | Mỗi PR cho API |
| API → DB | `@SpringBootTest` + MockMvc + PostgreSQL Testcontainers | Container runtime | Mỗi PR luồng quan trọng |
| HTTP real-server | `RANDOM_PORT` + client | Embedded server, DB nếu cần | Theo phạm vi API |
| Messaging sau API | Testcontainers broker + consumer | DB và broker | PR liên quan hoặc pipeline integration |
| Deployment edge | Hệ thống đã deploy | Ingress/proxy/TLS/service discovery | Sau deploy hoặc trước release |

Chạy nhiều worker thì tránh port host cố định và chỉ cấp những dependency thật cần thiết. Nếu Testcontainers khởi động container cho từng test class, cần bảo đảm vòng đời container tương thích với Spring context cache. Đo thời gian startup, tỷ lệ flaky, test retries và nguyên nhân lỗi trước khi giảm độ trung thực của những bài test quan trọng.

## 17. Bài tập tổng hợp: bảo vệ một API tạo đơn

**Bối cảnh:** nhóm phát triển thay endpoint cũ `POST /orders` bằng `POST /api/v1/orders`. Contract mới yêu cầu:

- Body JSON có `customerId`, `sku`, `quantity`.
- `quantity` là số nguyên từ 1 trở lên; thiếu hoặc null phải bị từ chối.
- Response thành công `201` có JSON `id` và header `Location`.
- `GET /api/v1/orders/{id}` nhận UUID.
- Request sai Content-Type hoặc Accept phải được xử lý nhất quán theo media type contract.
- Service ghi PostgreSQL và (ở bài test khác) phát `OrderCreated` sau commit.

Hãy lập test matrix:

| Mã | Request | Mục tiêu | Assertion cần có |
|---|---|---|---|
| H01 | POST JSON hợp lệ | Route + body binding | 201, Location, captor DTO đúng |
| H02 | POST thiếu `quantity` | Bean Validation | 400, service không chạy |
| H03 | POST `quantity = 0` | Numeric constraint | 400, service không chạy |
| H04 | POST `quantity = "oops"` | JSON type conversion | 400, service không chạy |
| H05 | POST malformed JSON | JSON parser | 400, service không chạy |
| H06 | POST form-urlencoded | Consumes condition | 415 |
| H07 | POST với `Accept: application/xml` | Produces condition | 406 |
| H08 | PUT base path | Method condition | 405 |
| H09 | GET path UUID hợp lệ | Path conversion | 200, service nhận UUID đúng |
| H10 | GET path UUID sai | Path conversion error | 400, không gọi service |
| H11 | POST valid → DB | Full application path | Record PostgreSQL đã commit đúng |
| H12 | Hai POST khác worker | Fixture isolation | Không trùng business key |
| H13 | Retry cùng idempotency key | Application idempotency | Không tạo hai order theo contract |
| H14 | POST → outbox/broker | Messaging sau commit | Event và consumer state theo contract |

**Phân chia bài test:**

- H01–H10: chủ yếu ở `@WebMvcTest`, nhanh và dễ chẩn đoán.
- H11–H13: `@SpringBootTest` và database thật.
- H14: integration test có broker/consumer thật, chờ kết quả cuối bằng polling có timeout.

### 17.1. Phân tích một bug cụ thể

Giả sử lập trình viên sửa DTO từ:

```java
record CreateOrderRequest(
    String customerId,
    String sku,
    Integer quantity
) {}
```

thành:

```java
record CreateOrderRequest(
    String customerId,
    String sku,
    Integer count
) {}
```

Nhưng client vẫn gửi `quantity`. Hãy trả lời:

1. Nếu Jackson bỏ qua unknown JSON field và `count` có thể null, controller nhận giá trị nào?
2. Bean Validation có chặn được nếu `count` thiếu `@NotNull` không?
3. Test H01 có `ArgumentCaptor` sẽ phát hiện gì nếu controller truyền `count` vào service?
4. Nếu service mock luôn trả ID hợp lệ bất kể argument, việc chỉ kiểm 201 có phát hiện bug không?
5. Nếu repository đặt default value cho quantity, test API → DB có thể bắt sự khác biệt giữa body và stored row không?
6. Trường hợp converter của hệ thống chặn unknown field, error path có được test riêng không?

Bài học rút ra: **HTTP status thành công không đủ để chứng minh mọi field đã đi qua binding và persistence đúng.** Cần chọn assertion tại các ranh giới quan sát khác nhau.

## 18. Checklist trước khi coi bài test Spring MVC là đáng tin

- [ ] Đã xác định đúng HTTP method, path và các điều kiện `params`, `headers`, `consumes`, `produces`.
- [ ] Request được gửi qua `MockMvc` hoặc HTTP client thật, không chỉ gọi controller method trực tiếp.
- [ ] Có test route đúng và route sai, kể cả 404/405 khi phù hợp.
- [ ] Có test path variable, query parameter, header bắt buộc và default.
- [ ] Có test chuyển UUID, enum, date, boolean và numeric ở những endpoint sử dụng chúng.
- [ ] Có test JSON hợp lệ, thiếu field, null, sai kiểu, malformed JSON và validation.
- [ ] Không giả định Jackson coercion/unknown-field policy nếu chưa cấu hình và kiểm.
- [ ] `@Valid` và validation provider được khai báo để constraint thực sự chạy.
- [ ] Test body hợp lệ capture hoặc kiểm rõ DTO đã truyền sang service.
- [ ] Test lỗi bảo đảm service/side effect không chạy khi đó là contract.
- [ ] Security filter được xử lý có chủ đích, không vô hiệu hóa để che lỗi không liên quan.
- [ ] Response được kiểm cả status, headers/media type và JSON fields quan trọng.
- [ ] `@ControllerAdvice` và error schema được kiểm theo contract riêng của ứng dụng.
- [ ] Web slice không bị gọi nhầm là API → database integration test.
- [ ] Các tuyến API → DB quan trọng có test với repository và PostgreSQL thật.
- [ ] Nếu kiểm commit, test không chỉ đọc managed entity hoặc dữ liệu chưa commit.
- [ ] Dữ liệu fixture và mock interactions được cô lập theo invocation/worker.
- [ ] Container, port, Spring context cache và CI runner có vòng đời tương thích.
- [ ] Khi test thất bại, có log/trace đủ để phân biệt routing, binding, validation, business và persistence.
- [ ] Các giới hạn của `MockMvc` so với HTTP server/deployment thật được ghi rõ.

## Kết luận

**Routing, binding và chuyển đổi request** là những ranh giới tích hợp đầu tiên của một Spring MVC API. Kiểm thử đúng cần gửi HTTP request qua framework, xác minh handler được chọn theo method/path/media type, dữ liệu URL/query/header/body được chuyển thành Java arguments chính xác, và validation từ chối request sai trước khi tạo side effect. `@WebMvcTest` với `MockMvc` giúp bắt phần lớn lỗi controller một cách nhanh và dễ chẩn đoán; `@SpringBootTest` với PostgreSQL Testcontainers bổ sung bằng chứng rằng dữ liệu đã đi đúng từ API qua service tới database thật. Khi gắn các assertion này với fixture riêng, transaction đúng phạm vi và phân tầng CI, bộ integration test sẽ bảo vệ contract HTTP mà không đánh đồng test controller với việc đã kiểm toàn bộ hệ thống.
