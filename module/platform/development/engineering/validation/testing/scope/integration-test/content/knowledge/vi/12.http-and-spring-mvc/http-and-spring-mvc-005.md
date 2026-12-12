# Bean Validation, exception handler và cấu trúc thông báo lỗi

## 1. Vì sao lỗi HTTP cũng là hợp đồng tích hợp?

Trong ứng dụng Spring Boot, một request không hợp lệ có thể bị từ chối ở nhiều nơi: bộ giải mã JSON, lớp binding, Bean Validation, Spring Security, controller, service, transaction hoặc một dependency ngoài. Nếu mỗi nơi trả một định dạng lỗi khác nhau, client khó xử lý, log khó truy vết và integration test dễ bỏ sót tác dụng phụ.

Ví dụ, client gọi `POST /orders` với số lượng bằng 0. Hợp đồng mong đợi là HTTP `400 Bad Request` với mã lỗi ổn định, chỉ rõ trường vi phạm và **không tạo đơn hàng hay outbox event**. Nếu Spring MVC trả `500` do lỗi JSON, hoặc controller gọi service trước khi phát hiện đầu vào sai, vấn đề không chỉ thuộc giao diện API: nó có thể lan đến PostgreSQL, Kafka và các hệ thống bên ngoài.

Bài **“Bean Validation, exception handler và cấu trúc thông báo lỗi”** thuộc chương **HTTP và Spring MVC** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu của mô-đun là kiểm chứng tương tác thật giữa API, service, database, messaging và dependency ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu, nhằm tạo bộ integration test ổn định trong CI.

Sau bài học, người học có thể:

1. Xác định request bị từ chối ở bước nào: JSON parsing, data binding, Bean Validation, method validation hay nghiệp vụ.
2. Dùng Jakarta Bean Validation đúng cách với `@Valid`, `@NotBlank`, `@NotEmpty`, `@NotNull`, `@Min` và đối tượng lồng nhau.
3. Viết `@RestControllerAdvice` để chuyển lỗi thành HTTP status và cấu trúc `ProblemDetail` nhất quán.
4. Thiết kế mã lỗi ổn định, danh sách field violations, correlation ID và thông tin được phép công bố.
5. Kiểm thử contract lỗi bằng JUnit, `@WebMvcTest`, `MockMvc` và Mockito.
6. Bổ sung full integration test với PostgreSQL Testcontainers để chứng minh request lỗi không ghi dữ liệu hoặc phát sự kiện ngoài ý muốn.

## 2. Luồng xử lý request và điểm có thể xảy ra lỗi

Một request đi qua nhiều ranh giới trước khi chạm tới database:

~~~mermaid
flowchart TD
    A["Client gửi HTTP request"] --> B["Security filters"]
    B --> C["Handler mapping + Content-Type"]
    C --> D["JSON deserialization / argument binding"]
    D --> E["Jakarta Bean Validation"]
    E --> F["Controller + service"]
    F --> G["PostgreSQL transaction / outbox"]
    G --> H["Kafka / HTTP outbound"]
    B -. "401/403 hoặc redirect" .-> X["HTTP error response"]
    C -. "404/405/415" .-> X
    D -. "400: malformed request" .-> X
    E -. "400: field validation" .-> X
    F -. "409/422/...: lỗi nghiệp vụ" .-> Y["ControllerAdvice / domain mapping"]
    Y --> X
    G -. "Lỗi hạ tầng được phân loại" .-> Y
~~~

Không phải mọi exception đều đến được một `@RestControllerAdvice`. Ví dụ, Spring Security có thể từ chối request **trong filter chain** trước khi controller được gọi. Khi cần cấu trúc lỗi thống nhất cả ở `401`/`403`, phải cấu hình `AuthenticationEntryPoint` và `AccessDeniedHandler` tương ứng, không chỉ viết handler cho controller.

| Nguồn lỗi | Loại thường gặp | Trạng thái HTTP theo hợp đồng minh họa | Điều cần kiểm tra |
| --- | --- | --- | --- |
| JSON không parse được | `HttpMessageNotReadableException` | 400 | Request không vào service |
| Thiếu body bắt buộc | `HttpMessageNotReadableException` hoặc cơ chế binding khác | 400 | Lỗi dễ hiểu, không làm lộ parser detail |
| Vi phạm `@Valid @RequestBody` | `MethodArgumentNotValidException` | 400 | Field path và mã vi phạm chính xác |
| Thiếu header bắt buộc | `MissingRequestHeaderException` | 400 | Header được gọi tên hợp lý, không echo secret |
| Path/query sai kiểu | `MethodArgumentTypeMismatchException` | 400 | Không trả stack trace |
| Vi phạm constraint trực tiếp trên method parameter | `HandlerMethodValidationException` trên Spring MVC hiện đại trong các điều kiện tương ứng | 400 đối với input | Không nhầm với lỗi validation return value |
| Trùng idempotency key không tương thích | Domain exception | 409 | Không tạo side effect mới |
| Không tìm thấy tài nguyên | Domain exception / Spring MVC resolution | 404 | Phân biệt với endpoint không tồn tại |
| Từ chối xác thực/phân quyền | Spring Security | 401/403 hoặc redirect tùy chính sách | Không tưởng rằng ControllerAdvice luôn bắt được |
| Lỗi DB/broker ngoài dự kiến | Exception infrastructure | 5xx phù hợp, không công bố chi tiết nội bộ | Transaction/compensation và log an toàn |

Bảng trên mô tả **một chính sách API đề xuất**, không áp đặt status cho mọi ứng dụng. `422 Unprocessable Content` có thể phù hợp với một số lỗi nghiệp vụ theo hợp đồng, nhưng không tự động thay cho `400` của Bean Validation. Tương tự, không phải mọi `DataIntegrityViolationException` đều nên biến thành `409`: cần biết constraint nào đại diện cho xung đột nghiệp vụ.

## 3. Phân biệt parsing, binding và validation

Ba bước dễ bị gộp thành “validate request” nhưng có cơ chế khác nhau:

### 3.1. JSON parsing

Client gửi JSON sai cú pháp:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"customerId": "C-101", "items": [}
~~~

Jackson không thể deserialize body thành DTO. Với `@RequestBody` trong Spring MVC, tình huống thường đi tới `HttpMessageNotReadableException`. Không có `BindingResult` chứa danh sách `@Min` hoặc `@NotBlank`, vì DTO chưa được dựng thành công. Handler nên trả mã như `MALFORMED_JSON` mà không sao chép nguyên thông báo parser ra cho client.

### 3.2. Data binding và conversion

JSON đúng cú pháp nhưng không chuyển được kiểu, ví dụ gửi `"quantity": "abc"` trong khi DTO yêu cầu `Integer`. Đây là lỗi conversion/deserialization, khác với một `Integer` có giá trị 0 vi phạm `@Min(1)`. Ở một số kiểu input như query/path parameter, Spring có thể phát sinh `MethodArgumentTypeMismatchException`.

### 3.3. Bean Validation

DTO tạo được nhưng giá trị không thỏa constraint:

~~~json
{
  "customerId": " ",
  "items": [
    {"sku": "BOOK-1", "quantity": 0}
  ]
}
~~~

`@NotBlank` và `@Min(1)` phát hiện giá trị sai. Trong trường hợp `@Valid @RequestBody` với đối tượng lồng nhau, Spring MVC thường ném `MethodArgumentNotValidException` khi validation không thành công và không có tham số `BindingResult` ngay sau đối tượng để xử lý trong controller.

**Điểm cần nhớ:** `@Valid` tự nó không đặt ra quy tắc; nó yêu cầu chạy validation theo những constraint đã gắn. Dự án Spring Boot phải có Jakarta Validation API và một provider tương ứng (ví dụ `spring-boot-starter-validation`), nếu không test có thể không thực hiện constraint như mong muốn.

## 4. Thiết kế DTO và constraint theo hợp đồng nghiệp vụ

Giả sử API tạo đơn hàng có hợp đồng:

- `customerId` bắt buộc, không được chỉ chứa khoảng trắng.
- `items` phải có ít nhất một phần tử.
- Mỗi `sku` không được rỗng.
- Mỗi `quantity` bắt buộc và lớn hơn hoặc bằng 1.
- Header `Idempotency-Key` bắt buộc.
- Khi tạo thành công, trả `201 Created` với `orderId` và `Location`.

Mã DTO minh họa dùng Java record và Jakarta Validation:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

public record OrderItemRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderCreatedResponse(
    String orderId,
    String status
) {}
~~~

Lý do chọn `Integer` thay vì `int` cho `quantity`: `null` và `0` là hai tình huống có ý nghĩa khác nhau. `@NotNull` bắt thiếu giá trị, còn `@Min(1)` bắt số nhỏ hơn 1. Với primitive `int`, một số cấu hình deserializer có thể chuyển null hoặc thiếu thành giá trị mặc định 0, khiến test không phân biệt đúng nguyên nhân.

Validation lồng nhau cần chú ý:

- `@NotEmpty` trên `List` kiểm tra danh sách không null và không rỗng; nó không thay thế validation của từng item.
- `List<@Valid OrderItemRequest>` cho phép Jakarta Validation đi sâu vào các phần tử.
- `@NotBlank` dành cho chuỗi ký tự; dùng `@NotNull` cho đối tượng nói chung và `@Min`/`@Positive` cho số theo quy tắc.
- Constraint chỉ nên mô tả điều kiện có thể xác định tại web boundary. Ví dụ “khách hàng đang bị khóa” phải kiểm tra bằng logic nghiệp vụ và dữ liệu thật, không thể xác minh chỉ qua `@NotBlank`.
- Nếu cần xác minh quan hệ giữa nhiều trường (ví dụ ngày bắt đầu không sau ngày kết thúc), có thể dùng custom constraint trên class hoặc kiểm tra ở service; test cần bao phủ đường đi tương ứng.

Với bài test ứng dụng thật, các record phải được khai báo trong file Java hợp lệ và thuộc package phù hợp, hoặc cấu trúc class lồng nhau phải được định nghĩa rõ. DTO và route ở đây là **hợp đồng minh họa**, không phải API sẵn có của Spring Boot.

## 5. Controller: kiểm tra web boundary trước khi giao cho service

Controller ví dụ nhận DTO và header, còn transaction/database thuộc service:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderCreatedResponse> create(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody CreateOrderRequest request) {

        OrderCreatedResponse created =
            service.create(idempotencyKey, request);

        return ResponseEntity
            .created(URI.create("/orders/" + created.orderId()))
            .body(created);
    }
}

interface OrderApplicationService {
    OrderCreatedResponse create(
        String idempotencyKey,
        CreateOrderRequest request
    );
}
~~~

Khi `@Valid` phát hiện lỗi trong request body, controller thường **không được gọi**, do Spring MVC chặn trước đó. Header `@RequestHeader` mặc định là required; thiếu header có thể phát sinh exception binding ở MVC layer.

Một header tồn tại nhưng chứa chuỗi rỗng là tình huống **khác** với header bị thiếu. Nếu hợp đồng yêu cầu header không blank, cần thêm constraint như `@NotBlank` và kiểm tra method parameter validation theo Spring version, hoặc chuẩn hóa việc kiểm tra tại ranh giới service. Không nên suy diễn `required=true` đồng nghĩa nội dung header hợp lệ.

**Không nên bắt mọi exception ngay trong controller** để trả cùng một `400`: làm vậy sẽ che phân biệt lỗi khách hàng, xung đột nghiệp vụ và sự cố server. Hãy tập trung chuyển đổi exception ở tầng advice hoặc bộ xử lý HTTP phù hợp.

## 6. Thiết kế cấu trúc lỗi nhất quán bằng ProblemDetail

Spring Framework hiện đại cung cấp `org.springframework.http.ProblemDetail` để thể hiện lỗi HTTP theo chuẩn Problem Details (RFC 9457). Trong Spring MVC, ta có thể dùng `ResponseEntityExceptionHandler` để tùy chỉnh các exception do framework phát sinh.

Một response ví dụ khi `quantity=0`:

~~~json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Các trường trong yêu cầu không hợp lệ.",
  "instance": "/orders",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "items[0].quantity",
      "rule": "Min"
    }
  ]
}
~~~

Các trường nền của Problem Details:

| Trường | Ý nghĩa | Quy tắc dùng |
| --- | --- | --- |
| `type` | URI định danh loại vấn đề; mặc định có thể là `about:blank` | Dùng URI ổn định nếu muốn tài liệu hóa từng loại lỗi |
| `title` | Tên ngắn loại lỗi | Ổn định, không chứa dữ liệu người dùng |
| `status` | HTTP status liên quan | Trùng với HTTP response status |
| `detail` | Mô tả phù hợp cho client | Không lộ SQL, stack trace hoặc secret |
| `instance` | URI xác định request/problem instance | Có thể do framework cấp; không buộc hiện diện trong mọi response |
| `code` | Extension field do ứng dụng quy định | Ổn định để client viết logic xử lý |
| `violations` | Danh sách field vi phạm | Field path và mã constraint; không nhất thiết chứa rejected value |

Trong Spring MVC cấu hình Jackson ProblemDetail phù hợp, các extension properties từ `setProperty(...)` được serialize thành các trường mở rộng cấp cao nhất, chẳng hạn `code` và `violations`. Vì `instance` là trường tùy chọn và có thể được framework bổ sung, test không nên cố định nó nếu không thuộc hợp đồng API.

Một hệ thống cũng có thể dùng envelope JSON riêng, ví dụ `{"error": {"code": "...", "fields": [...]}}`. Chọn một dạng phù hợp với client và sử dụng **nhất quán**; không trộn ProblemDetail, chuỗi text và HTML error page một cách tình cờ.

### 6.1. Có nên trả rejectedValue?

Thường **không**. Trường bị từ chối có thể chứa email, số thẻ, access token, địa chỉ hoặc dữ liệu riêng tư. Danh sách lỗi nên chứa tên field, mã quy tắc và khi cần thông điệp đã kiểm soát. Không trả trực tiếp `FieldError.getRejectedValue()` hoặc toàn bộ object request.

### 6.2. Mã lỗi ổn định hơn message mặc định

Client nên dựa vào `VALIDATION_FAILED` hoặc `ORDER_CONFLICT`, không so sánh chuỗi `must not be blank`/`không được để trống` vì message phụ thuộc locale và provider. Nếu muốn mã field-level ổn định qua thay đổi framework, định nghĩa bảng ánh xạ constraint code sang mã API chính thức; không buộc client phụ thuộc mọi tên exception nội bộ.

## 7. Một @RestControllerAdvice xử lý lỗi MVC và lỗi nghiệp vụ

Dùng `ResponseEntityExceptionHandler` giúp thống nhất các nhóm exception được Spring MVC hỗ trợ. Mẫu sau dành cho Spring Framework 6.x/Spring Boot 3.x có `ProblemDetail`, dùng HTTP status và danh sách violation được sắp xếp để test không phụ thuộc thứ tự ngẫu nhiên.

~~~java
import java.util.Comparator;
import java.util.List;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

record FieldViolation(String field, String rule) {}

@RestControllerAdvice
public class ApiErrorAdvice extends ResponseEntityExceptionHandler {

    private static ProblemDetail problem(
            HttpStatus status, String code, String detail) {

        ProblemDetail result =
            ProblemDetail.forStatusAndDetail(status, detail);
        result.setProperty("code", code);
        return result;
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<FieldViolation> violations =
            exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> new FieldViolation(
                    error.getField(),
                    error.getCode() == null
                        ? "Invalid"
                        : error.getCode()
                ))
                .distinct()
                .sorted(
                    Comparator.comparing(FieldViolation::field)
                        .thenComparing(FieldViolation::rule)
                )
                .toList();

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "VALIDATION_FAILED",
            "Các trường trong yêu cầu không hợp lệ."
        );
        body.setProperty("violations", violations);

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "MALFORMED_JSON",
            "Nội dung yêu cầu không đọc được."
        );

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @Override
    protected ResponseEntity<Object> handleServletRequestBindingException(
            ServletRequestBindingException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "REQUEST_BINDING_FAILED",
            "Thiếu hoặc sai thành phần bắt buộc của yêu cầu."
        );

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @ExceptionHandler(DuplicateOrderException.class)
    ResponseEntity<ProblemDetail> duplicateOrder(
            DuplicateOrderException exception) {

        ProblemDetail body = problem(
            HttpStatus.CONFLICT,
            "ORDER_CONFLICT",
            "Yêu cầu tạo đơn xung đột với dữ liệu hiện tại."
        );
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }
}
~~~

Domain exception minh họa:

~~~java
public class DuplicateOrderException extends RuntimeException {
    public DuplicateOrderException(String message) {
        super(message);
    }
}
~~~

### Những gì mẫu handler đã và chưa xử lý

- **Đã xử lý:** body có field validation errors, body không deserialize được, lỗi servlet binding như thiếu required header, và một lỗi nghiệp vụ cụ thể.
- **Chưa mặc định chuẩn hóa theo cùng extension code:** một số exception MVC khác như path/query type mismatch, method validation, media type không hỗ trợ hoặc status do framework tạo. `ResponseEntityExceptionHandler` có xử lý chung cho nhiều trường hợp, nhưng không phải mọi response đều mang `code` do ứng dụng định nghĩa trong ví dụ. Nếu hợp đồng bắt buộc mọi lỗi đều có `code`, cần override/centralize thêm các đường exception liên quan và kiểm tra chúng.
- **Chưa xử lý trong advice:** lỗi `401/403` bị Spring Security filters chặn trước controller, lỗi network bên ngoài không đi qua Spring MVC, hoặc lỗi ở asynchronous task khi HTTP request đã kết thúc.
- **Không làm gì với transaction:** advice chỉ chuyển exception thành response. Việc rollback phải được service/transaction manager đảm bảo; không kết luận rằng HTTP `409` đồng nghĩa dữ liệu đã rollback.

Lý do override phương thức `handleMethodArgumentNotValid` thay vì khai báo một `@ExceptionHandler(MethodArgumentNotValidException.class)` trong subclass này: `ResponseEntityExceptionHandler` đã có cơ chế `@ExceptionHandler` cho các exception MVC được hỗ trợ. Khai báo thêm handler trùng trong cùng cấu trúc có thể dẫn tới mapping xung đột. Với `@RestControllerAdvice` **không** kế thừa lớp đó, chiến lược annotation handler có thể khác.

**Ràng buộc phiên bản:** chữ ký các protected handler và loại exception thay đổi qua các đời Spring Framework. Đoạn mã này dựa trên API Spring Framework 6.x tương ứng và cần điều chỉnh theo dependency thực tế; không sao chép vào Spring 5/Boot 2 rồi kỳ vọng import Jakarta/`HttpStatusCode` hoạt động. `FieldViolation.rule` đang dùng code của framework như `Min`/`NotBlank` để dạy cách kiểm tra; một API public cần contract ổn định qua version thì nên ánh xạ sang mã quy tắc riêng.

## 8. Test @WebMvcTest: từ request lỗi đến ProblemDetail

Ở web slice, controller, argument binding, validation và advice là thật; `OrderApplicationService` được thay bằng mock để tránh DB và broker. Ví dụ sử dụng `@MockitoBean` (Spring Framework 6.2+/Spring Boot 3.4+). Với phiên bản Boot cũ, cần sử dụng cơ chế mock bean tương ứng.

Giả định ví dụ không có Spring Security filter chặn endpoint, hoặc security đã được cấu hình phù hợp cho test. Nếu dự án có security, phần 11 trình bày cách chuẩn bị authentication/CSRF; không nên tắt filter chỉ để test pass.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.http.MediaType.APPLICATION_PROBLEM_JSON;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(ApiErrorAdvice.class)
class OrderApiErrorWebTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderApplicationService service;

    @Test
    void validRequest_returns201AndCallsService() throws Exception {
        when(service.create(eq("it-key-1"), any(CreateOrderRequest.class)))
            .thenReturn(new OrderCreatedResponse("ORD-123", "CREATED"));

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-1")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 2}]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string("Location", "/orders/ORD-123"))
            .andExpect(jsonPath("$.orderId").value("ORD-123"))
            .andExpect(jsonPath("$.status").value("CREATED"));

        ArgumentCaptor<CreateOrderRequest> request =
            ArgumentCaptor.forClass(CreateOrderRequest.class);
        verify(service).create(eq("it-key-1"), request.capture());

        assertThat(request.getValue().customerId()).isEqualTo("C-101");
        assertThat(request.getValue().items().get(0).quantity())
            .isEqualTo(2);
    }

    @Test
    void invalidQuantity_returnsFieldViolation() throws Exception {
        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-2")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 0}]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
            .andExpect(jsonPath("$.violations[0].field")
                .value("items[0].quantity"))
            .andExpect(jsonPath("$.violations[0].rule")
                .value("Min"));

        verifyNoInteractions(service);
    }

    @Test
    void malformedJson_returns400WithoutParserDetails()
            throws Exception {

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-3")
                .contentType(APPLICATION_JSON)
                .content("""
                    {"customerId":"C-101", "items":[}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("MALFORMED_JSON"));

        verifyNoInteractions(service);
    }

    @Test
    void missingHeader_returnsBindingError() throws Exception {
        mvc.perform(post("/orders")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId":"C-101",
                      "items":[{"sku":"BOOK-1","quantity":1}]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("REQUEST_BINDING_FAILED"));

        verifyNoInteractions(service);
    }

    @Test
    void duplicateOrder_returnsConflictCode() throws Exception {
        when(service.create(eq("it-key-4"), any(CreateOrderRequest.class)))
            .thenThrow(new DuplicateOrderException("internal detail"));

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-4")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId":"C-101",
                      "items":[{"sku":"BOOK-1","quantity":1}]
                    }
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.code").value("ORDER_CONFLICT"))
            .andExpect(jsonPath("$.detail").value(
                "Yêu cầu tạo đơn xung đột với dữ liệu hiện tại."));

        verify(service).create(eq("it-key-4"),
            any(CreateOrderRequest.class));
    }
}
~~~

### Các assertion bảo vệ những hợp đồng nào?

| Assertion | Hợp đồng kiểm tra | Chưa chứng minh |
| --- | --- | --- |
| `status().isBadRequest()` | Validation/binding từ chối request | DB không có side effect |
| `$.violations[0].field` | Trường lỗi được chỉ rõ, kể cả danh sách lồng nhau | Các quy tắc nghiệp vụ trong service |
| `$.code` | Client nhận mã phân loại ổn định | Bản ghi audit/log đã được ghi chính xác |
| `verifyNoInteractions(service)` | Controller không gọi service mock khi request sai | Worker nền của ứng dụng không chạy |
| HTTP `409` và `ORDER_CONFLICT` | Advice dịch domain exception đúng | Transaction thật đã rollback |
| `Location`, `orderId` | HTTP response của controller đúng | Order ID thực đã được PostgreSQL sinh |

`@WebMvcTest` không mặc định nạp service/repository ứng dụng. `@MockitoBean` ở đây **tạo mock bean** cho service thiếu trong slice; không dùng `enforceOverride=true` khi mục tiêu không có bean service thật để override. `@Import(ApiErrorAdvice.class)` giúp xác nhận advice thực sự tham gia web context; trong một số cấu hình Spring Boot, advice vốn có thể được quét sẵn.

## 9. Method validation khác validation của @RequestBody

`@Valid @RequestBody` thường cho `MethodArgumentNotValidException` nếu body DTO sai. Tuy nhiên, các constraint đặt **trực tiếp** lên method parameter như `@Min` trên `@RequestParam`, hoặc kiểm tra giá trị trả về method, có đường xử lý khác tùy Spring version, proxy và cấu hình method validation.

Ví dụ:

~~~java
@GetMapping("/orders/search")
List<OrderSummary> search(
        @RequestParam @Min(1) int page,
        @RequestParam @Min(1) int size) {
    return service.search(page, size);
}
~~~

Với Spring MVC hỗ trợ method validation tích hợp, lỗi method parameter có thể được biểu diễn bằng `HandlerMethodValidationException` thay vì `MethodArgumentNotValidException`. Nếu `@Validated` kích hoạt AOP method validation theo một cấu hình khác, loại exception có thể khác nữa. Đừng kiểm thử một nhánh và giả định mọi trường hợp constraint đều dùng cùng handler.

Khi muốn chuẩn hóa API:

1. Liệt kê tất cả dạng input: JSON body, query, path, header và method parameter constraints.
2. Thêm handler cho `HandlerMethodValidationException` hoặc cơ chế tương ứng của phiên bản Spring; xử lý riêng input errors và return value errors.
3. Với type mismatch (ví dụ `page=abc`), kiểm tra `MethodArgumentTypeMismatchException`/đường chuyển đổi tương ứng.
4. Viết test thật cho mỗi dạng sai, xác minh HTTP status, mã lỗi và field path thích hợp.
5. Tránh biến lỗi do **server vi phạm constraint trên return value** thành HTTP `400` như thể client đã gửi sai.

Nếu đang kế thừa `ResponseEntityExceptionHandler`, hãy kiểm tra protected method dành cho method validation trong version đang dùng rồi override đúng chữ ký; không gắn `@ExceptionHandler` trùng đường xử lý có sẵn.

## 10. Business exception và tính nguyên tử của dữ liệu

Bean Validation chỉ biết request có cấu trúc và giá trị hợp lệ theo constraint. Nó không biết customer còn hoạt động, SKU còn tồn kho hay request key đã được dùng cho payload khác.

Giả sử `POST /orders` nhận dữ liệu hợp lệ nhưng trùng `Idempotency-Key` với một order có nội dung khác. Service có thể ném `DuplicateOrderException`, advice trả HTTP `409`. Muốn khẳng định không tạo tác dụng phụ, phải kiểm tra transaction và database thật.

### Luồng thành công và thất bại

~~~mermaid
sequenceDiagram
    actor C as Client/Test
    participant MVC as Spring MVC
    participant S as OrderService
    participant DB as PostgreSQL
    participant O as Outbox
    C->>MVC: POST /orders
    alt Bean Validation lỗi
        MVC-->>C: 400 + VALIDATION_FAILED
        Note over S,DB: Không gọi service, không ghi DB
    else Dữ liệu hợp lệ
        MVC->>S: create(request)
        S->>DB: Check tồn kho, idempotency
        alt Xung đột nghiệp vụ
            S-->>MVC: DuplicateOrderException
            MVC-->>C: 409 + ORDER_CONFLICT
        else Thành công
            S->>DB: INSERT orders + UPDATE stock
            S->>O: INSERT outbox trong transaction
            DB-->>S: Commit
            S-->>MVC: OrderCreated
            MVC-->>C: 201 + Location
        end
    end
~~~

Một HTTP `400` hoặc `409` là **biểu hiện ở web boundary**. Để kết luận transaction không tạo order/outbox hay không trừ stock, cần một integration test qua service/repository thật và PostgreSQL Testcontainers. Với xử lý bất đồng bộ, cần kiểm tra thêm event không bị publish ngoài ý muốn khi branch đã kết thúc.

**Bẫy:** một test dùng `@MockitoBean OrderApplicationService` rồi `verifyNoInteractions(service)` có thể chứng minh validation ở lớp MVC, nhưng **không** chứng minh transaction, SQL, outbox, Kafka hay email.

## 11. Integration test sâu hơn: xác minh không ghi dữ liệu khi request lỗi

Ví dụ kiến trúc sau minh họa một test HTTP thực với `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers và `JdbcTemplate`. Để chạy được, dự án phải có ứng dụng Spring Boot, migration tạo các bảng giả định và endpoint `POST /orders` từ phần trước; đây không phải chương trình độc lập có thể copy chạy ngay.

Giả định `products(sku, stock, unit_price)`, `orders(id, request_key, ...)` và `outbox_events(id, request_key, ...)`. Test sử dụng request key/SKU riêng để không phụ thuộc dữ liệu test khác.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderInvalidRequestIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void zeroQuantity_doesNotCreateOrderOrOutbox() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, stock, unit_price) VALUES (?, ?, ?)",
            sku, 7, new BigDecimal("100.00")
        );

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        Map<String, Object> payload = Map.of(
            "customerId", "C-TEST",
            "items", List.of(
                Map.of("sku", sku, "quantity", 0)
            )
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();
        assertThat(stock).isEqualTo(7);
    }
}
~~~

**Phạm vi chứng minh:** request đi qua HTTP server nhúng và Spring MVC, rồi test truy vấn PostgreSQL thật để kiểm tra không có order/outbox theo request key, stock vẫn giữ nguyên. Cần chọn transaction semantics phù hợp: fixture được `JdbcTemplate` insert và commit trước khi HTTP server thread xử lý request; `@Transactional` ở method JUnit không thể dùng để rollback transaction của server thread trong trường hợp `RANDOM_PORT`.

**Giới hạn:** test đang kiểm tra đầu vào bị chặn tại web boundary, chưa chứng minh rollback giữa hai lệnh ghi khi outbox lỗi. Một test khác phải gây lỗi **sau khi** service đã thực hiện một phần thao tác ghi trong cùng transaction rồi xác minh rollback. Nếu ứng dụng có consumer/scheduler bất đồng bộ, phải kiểm soát chúng hoặc cô lập môi trường khi assert không có message. `@DirtiesContext(AFTER_CLASS)` giúp tránh cached Spring context trỏ về container class-scoped đã dừng; nó không thay thế cleanup trong class có nhiều method.

Nếu database container được tạo riêng cho class và dừng sau class, không nhất thiết phải xóa riêng row trước khi container bị hủy. Với suite dùng DB chung hoặc nhiều method, hãy cleanup theo request key/SKU hoặc dùng schema riêng, không `TRUNCATE` toàn bảng khi chạy song song.

## 12. Security, 401/403 và ranh giới exception handler

Security thường xử lý request **trước** Spring MVC controller. Khi request thiếu token hoặc role, controller advice thông thường có thể không được gọi. Do đó:

- Dùng `AuthenticationEntryPoint` để chuẩn hóa lỗi xác thực `401` trong Security filter chain.
- Dùng `AccessDeniedHandler` để chuẩn hóa `403` khi quyền không đủ.
- Giữ cùng cấu trúc lỗi hoặc mã lỗi ở mức client contract, nhưng tránh lộ thông tin nội bộ về authentication provider.
- Trong `@WebMvcTest` với Spring Security, chuẩn bị `@WithMockUser` và `csrf()` nếu cần. Không tắt filters rồi tuyên bố đã kiểm tra authorization.
- `@WithMockUser` không kiểm tra chữ ký JWT hay tích hợp IdP thật; cần test security adapter/filter riêng nếu đó là mục tiêu.

Ví dụ minh họa setup cho test POST có CSRF protection:

~~~java
@Test
@WithMockUser(roles = "CUSTOMER")
void invalidRequestWithSecurityStillReturns400() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf())
            .header("Idempotency-Key", "it-valid-security")
            .contentType(APPLICATION_JSON)
            .content("""
                {
                  "customerId":"C-101",
                  "items":[{"sku":"BOOK-1","quantity":0}]
                }
                """))
        .andExpect(status().isBadRequest());
}
~~~

Cần import `@WithMockUser` và static `csrf()` từ Spring Security Test, đồng thời security policy thực tế phải chấp nhận user/role được tạo. Trường hợp dùng stateless JWT thường có chính sách CSRF khác; đừng thêm/bỏ CSRF như một mẹo làm test xanh.

## 13. Thiết kế error contract ổn định và an toàn

### 13.1. Sắp xếp, loại trùng và xác định trường lỗi

Bean Validation không cam kết một thứ tự field violations cố định. Nếu test assert `violations[0]` khi request có **hai** field lỗi, test có thể flaky nếu handler giữ nguyên thứ tự từ provider. Một chiến lược là chuẩn hóa bằng cách:

1. Lấy field path và rule code.
2. Loại bản ghi trùng nếu contract yêu cầu.
3. Sắp xếp theo field path rồi mã rule.
4. Serialize thành danh sách nhất quán.

Mẫu handler ở phần 7 đã sắp xếp. Với request chỉ có một field vi phạm, test `violations[0]` đơn giản; với nhiều field, nên assert tập trường/rule hoặc thứ tự đã chuẩn hóa rõ.

### 13.2. Localization không nên làm đổi mã lỗi

Thông điệp hiển thị có thể đa ngôn ngữ qua `MessageSource` và `Accept-Language`. Mã `VALIDATION_FAILED`/`ORDER_CONFLICT` và field path vẫn cần ổn định. Không hard-code nguyên câu tiếng Anh vào test nếu ứng dụng hỗ trợ tiếng Việt, trừ khi bài test đang cố ý xác minh locale.

### 13.3. Không để lộ chi tiết hạ tầng

Tránh đưa các dữ liệu sau vào response lỗi:

- Stack trace, Java class/package nội bộ, SQL query, tên constraint DB nhạy cảm.
- JDBC URL/username/password, token, cookie, email thật hay nội dung Kafka record có PII.
- Error message thô của exception từ provider ngoài.
- `rejectedValue` của những trường có thể chứa thông tin riêng tư.

Đối với lỗi `5xx`, client nên nhận mã và thông điệp tổng quát; log server có thể chứa correlation ID và exception cần thiết theo chính sách bảo mật của tổ chức. Một số hệ thống thêm `traceId` vào ProblemDetail để người vận hành tra log, nhưng không dùng traceId làm secret hoặc thông tin nhận dạng cá nhân.

### 13.4. Đồng nhất status và header

Ngoài JSON body, test nên kiểm tra:

- HTTP status khớp trường `status` trong ProblemDetail.
- `Content-Type` là `application/problem+json` nếu chọn dùng ProblemDetail.
- `Location` xuất hiện khi `201 Created` và URL hợp lệ theo hợp đồng.
- `Retry-After` nếu API có chính sách retry/rate limit cụ thể.
- Các header bảo mật và CORS nằm trong trách nhiệm đúng layer; không nhầm CORS preflight với lỗi validation của controller.

Với một endpoint `POST` được bảo vệ CSRF/authorization, test phải đi qua chính security policy đó trước khi kỳ vọng handler validation chạy.

## 14. Ma trận test HTTP lỗi nên có

| Kịch bản | HTTP contract đề xuất | Kiểm tra web slice | Kiểm tra tích hợp sâu |
| --- | --- | --- | --- |
| JSON hợp lệ, tất cả field đúng | 201 + JSON + Location | Controller gọi service đúng input | Order/stock/outbox commit |
| `customerId` rỗng hoặc blank | 400 + VALIDATION_FAILED | Field `customerId`, không gọi service | Không ghi DB |
| `items=[]` | 400 + VALIDATION_FAILED | Field `items`, không gọi service | Không có order/outbox |
| `quantity=0` | 400 + VALIDATION_FAILED | Field `items[0].quantity` | Stock không giảm |
| `quantity=null` | 400 + VALIDATION_FAILED | Rule `NotNull` | Không có tác dụng phụ |
| JSON sai cú pháp | 400 + MALFORMED_JSON | Không lộ parser details | Không có DB write |
| JSON đúng nhưng sai kiểu | 400 + MALFORMED_JSON hoặc mã binding đã quy định | Test binding/converter path | Không vào nghiệp vụ |
| Thiếu `Idempotency-Key` | 400 + REQUEST_BINDING_FAILED | Không gọi service | Không tạo order |
| Header có giá trị blank | Theo contract header validation | Test riêng; `required` không đủ | Không dùng key sai gây trùng |
| Duplicate/idempotency conflict | 409 + ORDER_CONFLICT | Advice map exception đúng | Không sinh order/event trái phép |
| Resource không tồn tại | 404 + mã nghiệp vụ | Advice mapping nếu từ service | DB không đổi |
| Sai Content-Type | 415 theo routing/consumes | MVC response | Không gọi service |
| Sai HTTP method | 405 theo method mapping | MVC response | Không ghi DB |
| Thiếu quyền/CSRF | 401/403/redirect theo security policy | Filter/security response | Không vào service |
| DB tạm thời không sẵn sàng | 5xx/503 theo contract | Mapping lỗi nếu giả lập | Timeout, retry và transaction nhất quán |

Đây không phải danh sách bắt buộc phải chạy mọi thứ trong một lớp. **Web slice** nên bao phủ nhiều biến thể đầu vào nhanh và xác định. **Full integration test** chọn các nhánh quan trọng để chứng minh transaction, database, outbox, Kafka và dependency thực.

## 15. Sai lầm phổ biến và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ thêm `@Valid` mà không có provider | Constraint không được thực thi như kỳ vọng | Cấu hình validation starter/provider và viết test âm tính |
| Dùng `@NotNull` cho chuỗi cần không blank | `"   "` vẫn hợp lệ | Dùng `@NotBlank` đúng phạm vi |
| Dùng `int` và muốn phân biệt thiếu/null/0 | Dễ mất thông tin đầu vào | Dùng `Integer` + `@NotNull` + `@Min` |
| Không validate nested item | Quantity sai có thể lọt | Dùng `List<@Valid Item>` và constraint trong item |
| Bắt mọi exception rồi trả 400 | Lỗi server bị ngụy trang thành lỗi client | Phân loại exception và status hợp đồng |
| Trả `exception.getMessage()` trực tiếp | Lộ parser/DB/provider details | Dùng mã và message công khai có kiểm soát |
| Trả `rejectedValue` trong errors | Có thể lộ dữ liệu nhạy cảm | Chỉ trả field path và rule |
| Handler trùng với `ResponseEntityExceptionHandler` | Ambiguous exception mapping | Override đúng protected handler |
| Chỉ xử lý `MethodArgumentNotValidException` | Bỏ sót header, query, method validation, JSON parsing | Lập bảng các đường exception và test từng đường |
| Cho rằng advice bắt được mọi 401/403 | Security filters có thể chặn trước controller | Cấu hình entry point/access denied handler |
| Assert thứ tự violations không kiểm soát | Test flaky | Sort/deduplicate hoặc assert không phụ thuộc thứ tự |
| Dùng `@WebMvcTest` mock service và kết luận DB không ghi | Không kiểm chứng transaction | Full integration test với PostgreSQL |
| Chỉ assert HTTP error status | Dữ liệu/side effect có thể vẫn bị thay đổi | Assert DB, outbox và Kafka ở test phù hợp |
| Nuốt lỗi cleanup hoặc rollback giả | Suite xanh giả, dữ liệu còn sót | Test transaction thật và cleanup theo owner |
| Test dùng cả dịch vụ production ngoài CI | Flaky, tác dụng phụ không mong muốn | Testcontainers/HTTP stub và endpoint riêng |
| Dựa vào message locale để nhận diện lỗi | Client/test dễ vỡ khi đổi ngôn ngữ | Dùng stable machine-readable `code` |

## 16. Bài tập áp dụng: lỗi thanh toán và side effect

Một hệ thống có `POST /payments`, request gồm `invoiceId`, `amount` và `Idempotency-Key`. Ứng dụng dùng PostgreSQL bảng `invoices`, `payments`, `outbox_events`; publisher phát `PaymentCaptured` lên Kafka và consumer gọi Ledger API.

**Yêu cầu:**

1. Thiết kế DTO bằng Jakarta Validation: `invoiceId` bắt buộc; `amount` phải dương và không null; header idempotency bắt buộc. Giải thích nơi nào kiểm tra một invoice thực sự tồn tại.
2. Định nghĩa ProblemDetail cho ba lỗi: amount không hợp lệ (`400`), invoice đã thanh toán (`409`), Ledger API tạm unavailable (có thể là `503` theo hợp đồng nếu response cần trả ngay, hoặc được xử lý bất đồng bộ nếu workflow đã chấp nhận request).
3. Viết `@WebMvcTest` xác minh amount bằng 0 trả cấu trúc `VALIDATION_FAILED` và không gọi service.
4. Viết full integration test qua HTTP + PostgreSQL Testcontainers: invoice còn `OPEN`, gửi request không hợp lệ, xác minh không có payment/outbox và invoice không đổi.
5. Viết test khác gây lỗi ghi outbox **sau khi** service đã ghi payment, chứng minh toàn transaction rollback.
6. Khi test Kafka và Ledger HTTP stub, mô tả điều kiện chờ xử lý và cách xác minh không có request bị gửi ngoài chủ đích.

### Gợi ý đáp án

| Phần | Thiết kế đúng ranh giới |
| --- | --- |
| DTO | `@NotBlank invoiceId`, `@NotNull @DecimalMin("0.01") amount` hoặc quy tắc tiền phù hợp |
| Invoice tồn tại | Service/repository thật, không cố giải quyết bằng annotation chuỗi đơn giản |
| MVC validation | `MockMvc` + service mock, assert 400 và field `amount`, không gọi service |
| Trùng payment | Domain exception map sang 409, expected code ổn định |
| Rollback | Transaction service thật, DB và outbox thực; fault injection có kiểm soát |
| Kafka/Ledger | Kafka Testcontainers + HTTP stub, correlation ID, deadline và kiểm tra đúng side effect |
| Cleanup | Fixture theo ID riêng hoặc database/container test mới; không xóa dữ liệu test khác |

**Câu hỏi suy luận:** nếu `@WebMvcTest` trả 400 và `verifyNoInteractions(paymentService)` thành công, bạn có thể kết luận mọi transaction và Kafka consumer trong production không tạo side effect không? **Không.** Kết luận đó cần bằng chứng ở các ranh giới chạy thật, không thể suy ra từ web slice.

## 17. Checklist review và tiêu chí hoàn thành

- [ ] Có ranh giới rõ giữa JSON parsing, data binding, Bean Validation và business validation.
- [ ] DTO dùng đúng các constraint cho null, blank, empty, range và nested object.
- [ ] Header/query/path input có test riêng, không chỉ test request body.
- [ ] `@RestControllerAdvice`/`ResponseEntityExceptionHandler` không khai báo handler trùng nhau.
- [ ] API lỗi có HTTP status, `ProblemDetail`/envelope và mã `code` nhất quán theo hợp đồng.
- [ ] Mã lỗi và field path ổn định; message có thể localize nhưng không phá client.
- [ ] Không trả parser details, SQL, stack trace, rejected values hoặc token nhạy cảm.
- [ ] Danh sách violations được sắp xếp hoặc test không phụ thuộc thứ tự không xác định.
- [ ] Có test request hợp lệ, body invalid, JSON malformed, header missing và domain conflict.
- [ ] `@WebMvcTest` xác minh service không được gọi khi web validation chặn request.
- [ ] Spring Security `401/403` được xử lý ở đúng filter boundary khi có yêu cầu.
- [ ] Có full integration test xác minh database không đổi sau request lỗi quan trọng.
- [ ] Transaction commit/rollback và outbox được kiểm chứng bằng PostgreSQL thật khi thuộc phạm vi.
- [ ] Kafka/HTTP outbound có test riêng với Testcontainers hoặc stub thích hợp khi cần.
- [ ] Fixture, correlation ID và cleanup đủ cô lập cho chạy riêng và cả CI suite.
- [ ] Kết quả test không chỉ dựa vào HTTP status; kiểm tra cả tác dụng phụ được phép và bị cấm.

**Kết luận:** Bean Validation giúp chặn dữ liệu sai ở ranh giới HTTP; exception handler chuyển lỗi sang thông báo nhất quán, dễ xử lý và an toàn cho client. Tuy nhiên, một HTTP response đúng mới chỉ là một lớp bằng chứng. Integration test đáng tin cậy phải phân biệt rõ điều web slice đã kiểm chứng với việc transaction, PostgreSQL, Kafka và dependency bên ngoài thật sự đã xử lý đúng hoặc không tạo tác dụng phụ ngoài chủ đích.
