# @WebMvcTest và phạm vi kiểm tra lớp web

## 1. Vì sao cần web slice khi học integration test?

Trong ứng dụng Spring Boot, một yêu cầu HTTP đi qua nhiều tầng: web server/Servlet filter, Spring MVC, controller, application service, repository, database và đôi khi cả Kafka hoặc dịch vụ bên ngoài. Một bài test không nhất thiết phải khởi động **toàn bộ hệ thống** để kiểm tra từng loại lỗi.

Ví dụ, API `POST /orders` có thể trả sai HTTP status, không đọc được trường JSON, bỏ qua `@Valid` hoặc chuyển exception thành mã `500` thay vì `409`. Những lỗi này thuộc **hợp đồng lớp web**. Chạy PostgreSQL, Kafka và mọi worker nền để kiểm tra từng dấu phẩy trong JSON sẽ làm bộ test chậm, khó chẩn đoán và phụ thuộc quá nhiều tài nguyên.

`@WebMvcTest` của Spring Boot là công cụ kiểm thử theo **lát cắt (test slice)** tập trung vào Spring MVC. Nó khởi tạo một phần application context phục vụ controller, binding, validation, serialization, exception handling và các thành phần web thích hợp, thay vì nạp toàn bộ service/repository của ứng dụng như `@SpringBootTest` thông thường.

Bài thuộc chương **Spring Boot và test slice** của mô-đun **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**, tập trung xây bộ kiểm thử tích hợp xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI. Trong bức tranh đó, web slice là **một lớp kiểm chứng có giới hạn rõ ràng**, bổ sung chứ không thay thế integration test xuyên tầng.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích `@WebMvcTest` nạp những phần nào của Spring MVC và phần nào **không được mặc định nạp**.
2. Viết JUnit test dùng `MockMvc` để kiểm tra HTTP status, header, request mapping, JSON, Bean Validation và exception handler.
3. Thay service bằng `@MockitoBean` có chủ đích, phân biệt Mockito `@Mock` thông thường và mock trong Spring context.
4. Xử lý security/CSRF khi web slice có Spring Security mà không vô tình vô hiệu hóa filter.
5. Quyết định khi nào dùng `@WebMvcTest`, `@SpringBootTest` + `MockMvc`, `@SpringBootTest(RANDOM_PORT)` hoặc `@DataJpaTest`.
6. Nhận ra một test web slice xanh **chưa chứng minh** transaction, SQL, Kafka hay phụ thuộc HTTP bên ngoài hoạt động thật.

## 2. @WebMvcTest thực sự kiểm tra điều gì?

`@WebMvcTest` là annotation trong `org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest`. Khi dùng với một controller cụ thể:

~~~java
@WebMvcTest(controllers = OrderController.class)
class OrderControllerWebTest {
    @Autowired MockMvc mvc;
}
~~~

Spring Boot tạo context phục vụ phần MVC được chọn, cấu hình `MockMvc` và một số auto-configuration liên quan. Thông thường nó không component-scan các bean `@Service`, `@Repository` hoặc `@Component` ứng dụng tùy ý như một full application context.

| Phần được kiểm tra | Thường có trong web slice? | Ý nghĩa và giới hạn |
| --- | --- | --- |
| Controller được chỉ định | **Có** | Chạy method controller thật, mapping và logic ở controller |
| `RequestMappingHandlerMapping`, argument resolution | **Có** | Xác minh URL, HTTP method, path variable, query/body mapping |
| HTTP message conversion (ví dụ Jackson) | **Có** khi dependency/cấu hình phù hợp | JSON deserialize/serialize, response body |
| Bean Validation | **Có** khi validator/provider và annotation phù hợp được cấu hình | Kiểm tra `@Valid`, `@NotBlank`, `@Min` tại web boundary |
| `@ControllerAdvice` / `@RestControllerAdvice` | Có thể được đưa vào slice qua quy tắc scan/import | Kiểm tra chuyển exception thành HTTP response |
| MVC filter, converter, interceptor, `WebMvcConfigurer` | Các kiểu web phù hợp có thể được nạp | Cần xác minh chính xác cấu hình và phạm vi thật của test |
| Spring Security filters | Thường được auto-configure nếu Spring Security hiện diện | Có thể nhận `401`/`403` trước khi tới controller |
| Application service | **Không mặc định** | Phải cung cấp mock/fake hoặc import khi có lý do |
| JPA repository, database, transaction thật | **Không mặc định** | Không chứng minh SQL, mapping JPA, commit hay rollback |
| Kafka producer/consumer | **Không mặc định** | Không chứng minh broker, serializer, topic hay offset |
| HTTP server mở cổng TCP | **Không** với `MockMvc` thuần | Kiểm tra MVC trong tiến trình; không chứng minh TLS, proxy hoặc socket |

**“Có thể được nạp” không có nghĩa tất cả bean MVC của ứng dụng đều luôn hiện diện.** Component scanning, bean type, test annotations, import và Spring Boot version ảnh hưởng thành phần trong context. Nếu behavior cần kiểm tra phụ thuộc một `@ControllerAdvice`, `SecurityFilterChain`, Jackson customizer hoặc filter cụ thể, hãy xác nhận nó thật sự có mặt; đừng đoán chỉ dựa vào tên annotation.

### MockMvc không đồng nghĩa mock controller

`MockMvc` cung cấp đối tượng request/response Servlet mô phỏng, gọi **controller Spring thật** qua Spring MVC infrastructure. Nó không phải Mockito mock của controller. Khi bạn thay `OrderApplicationService` bằng Mockito mock, lời gọi controller là thật nhưng đoạn business logic của service **không chạy**.

Do vậy, bài test có thể kiểm chứng web contract đúng ngay cả khi repository chưa kết nối được PostgreSQL. Đây là ưu điểm về tốc độ và là **ranh giới cần công bố trung thực**.

## 3. Sơ đồ ranh giới: phần thật và phần bị thay

Giả sử ứng dụng quản lý đơn hàng theo luồng:

~~~mermaid
flowchart LR
    A["HTTP client"] --> F["Servlet filters / Security"]
    F --> C["OrderController"]
    C --> S["OrderApplicationService"]
    S --> R["OrderRepository"]
    R --> DB[("PostgreSQL")]
    S --> O[("Outbox")]
    O --> K[("Kafka")]
~~~

Với `@WebMvcTest(OrderController.class)`, ta thường có:

~~~mermaid
flowchart LR
    T["JUnit + MockMvc"] --> M["Spring MVC mapping / converters / validation"]
    M --> C["OrderController thật"]
    C --> X["Mockito mock của OrderApplicationService"]
    Y["PostgreSQL / Kafka / HTTP ngoài"] -. "Không tham gia test này" .-> X
~~~

Từ đây có hai câu phát biểu cần tách bạch:

- **Có thể kết luận:** khi nhận JSON phù hợp, Spring MVC gọi controller, map dữ liệu thành DTO và controller trả HTTP `201` với body đúng như hợp đồng đã định; với payload không hợp lệ, validation từ chối và không gọi service.
- **Không thể kết luận:** service đã kiểm tra tồn kho, ghi `orders`, commit transaction, phát `OrderCreated` lên Kafka hoặc gọi Email API đúng. Những hành vi ấy nằm **sau dependency đã bị mock**.

Không nên đánh giá độ “tích hợp” chỉ qua tên `@WebMvcTest` hay `@SpringBootTest`. Hãy liệt kê **những ranh giới thật mà request đã đi qua**.

## 4. So sánh các lựa chọn kiểm thử Spring Boot

| Kiểu test | Hệ thống khởi tạo | Cách gửi request | Phạm vi chính | Điểm không được tự suy diễn |
| --- | --- | --- | --- | --- |
| JUnit + Mockito thuần | Object/controller tự dựng, không cần Spring | Gọi method trực tiếp | Thuật toán/ủy quyền đơn giản | Spring MVC binding/filter/wiring |
| `@WebMvcTest` + `MockMvc` | Spring MVC slice | Mock Servlet request | HTTP contract lớp web | Service/DB/broker thực |
| `@SpringBootTest(webEnvironment=MOCK)` + `@AutoConfigureMockMvc` | Application context rộng | Mock Servlet request | MVC + service/repository nếu thực sự có bean và DB | Socket/TLS thực vì MockMvc không mở HTTP server |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` | Application context rộng + HTTP server nhúng | `TestRestTemplate`, `WebTestClient` hoặc client thật phù hợp | HTTP socket → Spring → service/DB, tùy cấu hình | Kafka/HTTP ngoài nếu các dependency đó vẫn bị mock |
| `@DataJpaTest` | JPA/repository slice | Repository/JPA | Mapping, query, transaction persistence | Controller và HTTP contract |
| Full stack + PostgreSQL/Kafka Testcontainers | Application context và các dependency chọn là thật | Client phù hợp | Transaction, message, integration behavior | External service production nếu chỉ stub |

**Không có một annotation giải quyết mọi mục tiêu.** Một strategy hợp lý thường kết hợp web slice nhanh để bảo vệ hợp đồng HTTP với các integration test đầy đủ hơn để kiểm tra tính nhất quán database, transaction và messaging.

### Khi nào nên chọn @WebMvcTest?

Chọn web slice khi thay đổi hoặc rủi ro liên quan trực tiếp đến:

- HTTP endpoint được route đúng method/path và trả đúng status.
- JSON request được parse đúng, field bắt buộc bị từ chối, validation hoạt động.
- Header, query parameter, path variable và response content type.
- Exception handler tạo response lỗi, mã và cấu trúc nhất quán.
- Security filter và quy tắc HTTP access khi slice được cấu hình đủ.
- Cách controller chuyển dữ liệu và gọi service (ở mức hợp đồng biên).

Chuyển sang full integration test nếu mục tiêu là chứng minh kết quả service/repository, commit và rollback thật, constraint PostgreSQL, Kafka hoặc HTTP outbound adapter.

## 5. Chuẩn bị ví dụ: hợp đồng một API đặt hàng

Giả sử controller cung cấp:

~~~text
POST /orders
Content-Type: application/json

{
  "customerId": "C-101",
  "items": [
    {"sku": "BOOK-1", "quantity": 2}
  ]
}

HTTP/1.1 201 Created
Content-Type: application/json

{
  "orderId": "ORD-123",
  "status": "CREATED"
}
~~~

Dữ liệu đầu vào có các quy tắc web:

- `customerId` không được rỗng hoặc chỉ gồm khoảng trắng.
- `items` không được là danh sách rỗng.
- Mỗi `sku` không rỗng và `quantity >= 1`.
- Nếu body lỗi validation, HTTP `400`; service **không được gọi**.
- Với dữ liệu hợp lệ, controller gọi `OrderApplicationService.create(request)` và chuyển kết quả thành HTTP `201`.
- Một `DuplicateOrderException` có thể được chuyển thành HTTP `409` thông qua `@RestControllerAdvice`.

Đây là **hợp đồng giả định để minh họa**, không phải API có sẵn của Spring Boot. Khi áp dụng vào dự án, chọn endpoint, DTO, response và lỗi theo đặc tả thực tế.

### Controller và DTO giả định

Mã minh họa dùng Java record, Spring MVC và Jakarta Bean Validation. Dự án cần Java version hỗ trợ record, Spring Boot 3+/Jakarta Validation và validation provider thích hợp (ví dụ starter validation).

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;

import java.util.List;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {

    private final OrderApplicationService service;

    OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderCreatedResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderCreatedResponse result = service.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(result);
    }
}

record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

record OrderItemRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record OrderCreatedResponse(String orderId, String status) {}

interface OrderApplicationService {
    OrderCreatedResponse create(CreateOrderRequest request);
}
~~~

Một số lưu ý:

- `@Valid` trên `@RequestBody` kích hoạt validation khi request được bind. `@NotEmpty` đảm bảo danh sách có phần tử; `List<@Valid OrderItemRequest>` yêu cầu validation đi sâu xuống item.
- Mã giả định tất cả class/record nằm trong package mà test và Spring nhìn thấy, hoặc chúng được khai báo public ở file Java đúng quy định.
- Trong production, service có thể dùng command/domain object riêng thay vì nhận trực tiếp web DTO. Nếu dùng mapper, test web cũng nên kiểm tra việc chuyển DTO thành command.
- Không có database hoặc message broker trong đoạn controller. Web slice sẽ thay interface `OrderApplicationService` bằng mock để tránh khởi động toàn bộ business graph.

## 6. Viết @WebMvcTest với MockMvc và @MockitoBean

Đây là ví dụ trọng tâm. Nó dùng controller thật, Spring MVC thật và Mockito mock cho service. Các ví dụ có Spring Security dùng `@WithMockUser` và `csrf()` để request `POST` đi qua filter theo cấu hình security của ứng dụng.

**Dependency tối thiểu:** Spring Boot Test, JUnit Jupiter, Mockito, Spring MVC/Jackson, Bean Validation provider; với các dòng security: Spring Security và Spring Security Test. Với Spring Framework 6.2+/Spring Boot 3.4+ có thể dùng `@MockitoBean`. Dự án dùng Spring Boot cũ hơn có thể cần `@MockBean` tương ứng; không nhập cả hai API một cách tùy tiện.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

@WebMvcTest(controllers = OrderController.class)
class OrderControllerWebTest {

    @Autowired
    MockMvc mvc;

    // Service không được @WebMvcTest đưa vào slice mặc định:
    // Spring sẽ đưa Mockito mock vào context để controller inject.
    @MockitoBean
    OrderApplicationService service;

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void validRequest_returns201AndResponseJson() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderCreatedResponse("ORD-123", "CREATED"));

        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .accept(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 2}
                      ]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(APPLICATION_JSON))
            .andExpect(jsonPath("$.orderId").value("ORD-123"))
            .andExpect(jsonPath("$.status").value("CREATED"));

        ArgumentCaptor<CreateOrderRequest> captured =
            ArgumentCaptor.forClass(CreateOrderRequest.class);
        verify(service).create(captured.capture());

        assertThat(captured.getValue().customerId()).isEqualTo("C-101");
        assertThat(captured.getValue().items()).hasSize(1);
        assertThat(captured.getValue().items().get(0).sku())
            .isEqualTo("BOOK-1");
        assertThat(captured.getValue().items().get(0).quantity())
            .isEqualTo(2);
    }

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void quantityZero_returns400_withoutCallingService() throws Exception {
        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 0}
                      ]
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void blankCustomerId_returns400_withoutCallingService() throws Exception {
        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": " ",
                      "items": [
                        {"sku": "BOOK-1", "quantity": 1}
                      ]
                    }
                    """))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }
}
~~~

### Vì sao @MockitoBean không dùng enforceOverride=true trong ví dụ này?

`@WebMvcTest` **cố ý không nạp service ứng dụng**. Annotation `@MockitoBean` trong Spring TestContext có thể tạo mock bean mới cho type không có trong slice để controller nhận đúng dependency. Nếu dùng `@MockitoBean(enforceOverride = true)` ở đây, Spring có thể báo lỗi vì **không có bean service thật sẵn trong slice để thay**.

Trong **full context** nơi mục tiêu là thay đúng một bean tồn tại, `enforceOverride=true` lại hữu ích để tránh vô tình tạo mock khác thay vì thay bean thật. Hai trường hợp có mục đích khác nhau, không thể áp dụng một công thức cho mọi test.

### Ba assertion có ý nghĩa khác nhau

1. `status().isCreated()` và `jsonPath(...)` bảo vệ **HTTP response contract**.
2. `ArgumentCaptor` xác nhận **request JSON được bind thành DTO đúng** và chuyển sang service đúng dữ liệu.
3. `verifyNoInteractions(service)` ở request sai bảo vệ ranh giới: **validation của lớp web từ chối trước khi gọi nghiệp vụ**.

Nó không chứng minh service có thật đã lưu đơn. Với request `ORD-123`, giá trị là response do mock cung cấp, không phải ID được PostgreSQL sinh.

## 7. Khi cần kiểm tra exception mapping và JSON lỗi

Một web API tốt phải có hợp đồng lỗi ổn định. Giả sử service ném `DuplicateOrderException`; controller advice chuyển nó thành HTTP `409 Conflict` với body `ProblemDetail` theo quy tắc API.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class OrderApiExceptionHandler {

    @ExceptionHandler(DuplicateOrderException.class)
    ProblemDetail duplicate(DuplicateOrderException error) {
        ProblemDetail detail = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, error.getMessage()
        );
        detail.setTitle("ORDER_ALREADY_EXISTS");
        return detail;
    }
}

class DuplicateOrderException extends RuntimeException {
    DuplicateOrderException(String message) {
        super(message);
    }
}
~~~

Có thể viết test với advice được import rõ ràng:

~~~java
@WebMvcTest(controllers = OrderController.class)
@Import(OrderApiExceptionHandler.class)
class OrderControllerErrorsTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderApplicationService service;

    @Test
    @WithMockUser(roles = "CUSTOMER")
    void duplicateRequest_returns409ProblemDetail() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenThrow(new DuplicateOrderException("Order key exists"));

        mvc.perform(post("/orders")
                .with(csrf())
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 2}]
                    }
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.title").value("ORDER_ALREADY_EXISTS"))
            .andExpect(jsonPath("$.detail").value("Order key exists"));
    }
}
~~~

Các import `@Import`, `MockMvc`, Mockito, security và request builders được lược trong đoạn thứ hai để tập trung vào logic test; dùng cùng import tương ứng từ ví dụ trước khi đưa vào mã. Mặc dù `@RestControllerAdvice` thuộc nhóm có thể được MVC slice quét, `@Import` giúp **nêu rõ** chính xác advice cần thiết trong bài test này.

**Cẩn thận với API thực tế:** nếu ứng dụng sử dụng một error schema khác, hãy assert schema đó, không áp đặt `ProblemDetail`. Nếu ứng dụng định nghĩa global exception handler hoặc message source đặc biệt, phải cấu hình slice tương ứng để kết quả khớp production.

## 8. Bean Validation: kiểm tra hơn một trường JSON

Bean Validation kết hợp với Spring MVC có thể từ chối request sai trước khi gọi controller method hoặc application service. Đây là lý do web slice hữu ích: request JSON phải trải qua message conversion, data binding và validation như tầng web thật.

### Các trường hợp đáng có trong ma trận test

| Tình huống | Điều kiểm tra | Kỳ vọng theo hợp đồng ví dụ |
| --- | --- | --- |
| Body hợp lệ | Bind các trường và nested list | HTTP `201`, gọi service một lần |
| Thiếu `customerId` | `@NotBlank` | HTTP `400`; service không được gọi |
| `customerId` chỉ có khoảng trắng | `@NotBlank` | HTTP `400`; service không được gọi |
| `items=[]` | `@NotEmpty` | HTTP `400`; service không được gọi |
| `quantity=0` | `@Min(1)` nested | HTTP `400`; service không được gọi |
| `sku=""` | `@NotBlank` nested | HTTP `400`; service không được gọi |
| JSON sai cú pháp | Jackson parse | HTTP `400`; controller/service không chạy |
| `Content-Type` không được hỗ trợ | HTTP message converter | HTTP `415` nếu mapping chỉ chấp nhận JSON theo cấu hình |
| HTTP method không được hỗ trợ | Spring MVC mapping | HTTP `405` khi path tồn tại nhưng method không được hỗ trợ |
| JSON extra fields | Jackson unknown property policy | Theo quy tắc serializer của ứng dụng; không đoán mặc định |

Lưu ý: `@Valid` không tự động xuất hiện mọi nơi nếu dependency Bean Validation không có; và nested validation cần annotation thích hợp. Nếu test quantity bằng 0 lại trả `201`, kiểm tra DTO, annotation, validation provider và MVC configuration trước khi kết luận rule không được áp dụng.

### Tránh assert nội dung lỗi không ổn định

Mã lỗi và cấu trúc JSON là một phần contract; nhưng chuỗi error message mặc định của Bean Validation có thể thay đổi theo locale, provider hoặc message source. Nếu contract không buộc một câu chữ chính xác, ưu tiên assert HTTP status, mã lỗi ứng dụng và JSON field path cần thiết, thay vì assert nguyên một câu văn đa ngôn ngữ.

Đối với API dùng `ProblemDetail` hay lỗi tùy biến, viết một controller advice/translator rõ ràng và test schema ổn định.

## 9. Spring Security và CSRF trong @WebMvcTest

Khi ứng dụng có Spring Security trên classpath, `@WebMvcTest` thường auto-configure phần bảo mật thích hợp, bao gồm các filters nếu cấu hình cho phép. Vì vậy, một test `POST` có thể trả `401`, `403` hoặc redirect trước khi chạy validation/controller.

Đây **không phải lúc nào cũng là lỗi của controller**; đôi khi người viết test chưa chuẩn bị authentication hoặc CSRF token.

### 9.1. @WithMockUser kiểm tra security context ở ranh giới giả lập

~~~java
@Test
@WithMockUser(username = "customer-1", roles = "CUSTOMER")
void authenticatedCustomer_canPostOrder() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf())
            .contentType(APPLICATION_JSON)
            .content("""
                {
                  "customerId":"C-101",
                  "items":[{"sku":"BOOK-1","quantity":2}]
                }
                """))
        .andExpect(status().isCreated());
}
~~~

`@WithMockUser` tạo security context test; nó **không xác minh** JWT token có chữ ký hợp lệ, OAuth/OIDC handshake hay hệ thống identity provider thật. `csrf()` thêm token phù hợp với Spring Security Test khi CSRF protection được áp dụng cho request. Nếu API thực tế dùng stateless JWT và CSRF được tắt có chủ đích, kiểm tra theo SecurityFilterChain của dự án, không thêm/bỏ CSRF chỉ theo thói quen.

### 9.2. Không tắt filter chỉ để test “xanh”

Một cách né tránh thường thấy:

~~~java
@AutoConfigureMockMvc(addFilters = false)
~~~

Cách này có thể hữu ích trong một bài test **chủ đích loại trừ security filters** để chỉ kiểm tra mapping, nhưng nếu bộ test được mô tả là xác minh authentication/authorization thì tắt filters sẽ tạo false confidence. Nên tách test contract MVC và test security khi cần, mô tả ranh giới từng bộ.

### 9.3. Kiểm tra 401, 403 và redirect theo chính sách của ứng dụng

Không khẳng định mọi request chưa xác thực đều trả `401`. Một security configuration dùng form login có thể redirect `302`, trong khi HTTP Basic/Bearer API thường trả `401`. Forbidden role hoặc thiếu CSRF token có thể trả `403`. Xác định expected status từ **SecurityFilterChain và hợp đồng client** đang kiểm tra.

Nếu dùng `@PreAuthorize` hoặc method security, cần bảo đảm test context thực sự bật phương thức bảo mật và tạo proxy phù hợp. Web slice chỉ thấy một phần bean graph, do đó không thể suy diễn nó tự kiểm tra mọi rule nằm trên service.

## 10. @WebMvcTest + @MockitoBean và các lỗi khởi tạo context

Một lỗi phổ biến khi dùng web slice:

~~~text
UnsatisfiedDependencyException:
No qualifying bean of type 'OrderApplicationService'
~~~

Điều này thường có nghĩa controller cần application service mà web slice không nạp. Đây là **hành vi đúng theo phạm vi slice**, không phải dấu hiệu `@WebMvcTest` bị hỏng.

Cách giải quyết:

1. Nếu service **không thuộc phạm vi cần kiểm tra**, dùng `@MockitoBean OrderApplicationService service` hoặc cung cấp fake/test bean thích hợp.
2. Nếu muốn service **thật**, hãy xem lại mục tiêu: có thể cần `@SpringBootTest` + `@AutoConfigureMockMvc`, hoặc `@Import` có chủ đích nếu graph nhỏ và các phụ thuộc rõ ràng.
3. Nếu lỗi do `SecurityFilterChain`, `@ControllerAdvice`, message converter hoặc bean MVC custom, thêm/import đúng thành phần web cần thiết, không bật component scanning toàn bộ ứng dụng một cách tùy tiện.
4. Với nhiều bean cùng interface, dùng bean name/qualifier để chọn đúng.
5. Nếu mock một interface không có trong slice, đó có thể là **tạo một mock bean mới**, không phải override bean production. Trong trường hợp này, không dùng `enforceOverride=true` khi thực sự không có target bean.

### Bảng chẩn đoán nhanh

| Lỗi/triệu chứng | Khả năng | Cách xử lý |
| --- | --- | --- |
| `No qualifying bean` của service | Service không nằm trong web slice | `@MockitoBean` hoặc đổi phạm vi test |
| HTTP `403` trước validation | CSRF/security filter | Test authentication/CSRF đúng theo policy |
| HTTP `302` không mong đợi | Security login redirect | Kiểm tra filter chain và request Accept/header |
| HTTP `400` dù JSON đúng | DTO binding/validation/provider | Kiểm tra annotations, record mapping, converter |
| `jsonPath` không thấy field | DTO response/serializer/visibility | Kiểm tra JSON output contract |
| Exception thành `500` thay vì `409` | ControllerAdvice thiếu hoặc mapping sai | `@Import` advice cần thiết, assert schema |
| Test xanh nhưng DB thực lỗi | Repository/service bị mock | Viết full integration test với DB thật |
| Test chậm bất thường | Slice import quá rộng hoặc context cache bị phân mảnh | Giảm imports/mock tùy ý, giữ cấu hình nhất quán |
| Hai lớp dùng khác field name mock | Có thể tạo context cache key khác | Cố định qualifier/name trong cấu hình test |
| Test security xanh nhưng JWT production fail | Chỉ dùng `@WithMockUser` | Thêm test token/filter/security integration |

Đừng chữa lỗi context bằng `@SpringBootTest` cho mọi bài test một cách tự động. Hãy quyết định trước **trường hợp nào cần service thật**; chỉ mở rộng context khi có thêm hợp đồng cần bảo vệ.

## 11. Context cache, mock lifecycle và chạy suite

Spring TestContext có cơ chế cache `ApplicationContext` giữa các test class tương thích để tiết kiệm startup. Nhưng điều đó làm việc cấu hình mock/fake cần nhất quán:

- `@MockitoBean` là bean override trong test context; các mock khác type, name hoặc qualifier có thể khiến context cache key khác nhau.
- Framework tích hợp có cơ chế reset Mockito mocks theo lifecycle được hỗ trợ; dù vậy, người viết vẫn phải cấu hình stubbing rõ tại từng test và hiểu cơ chế reset theo phiên bản đang dùng.
- Không dùng mutable static map/counter để lưu “expected response” cho nhiều test. Khi chạy song song, dữ liệu có thể bị ghi đè.
- `@DirtiesContext` có thể cần khi thực sự đổi context state không thể reset, nhưng nó làm chậm suite. Nó **không dọn** database, Kafka topic hoặc HTTP request journal ngoài context.
- Nếu chọn full integration test và container class-scoped, phải bảo đảm cached context không sống lâu hơn container đã dừng.
- Test MVC slice thường không cần PostgreSQL/Kafka container; không khởi tạo chúng vô ích chỉ vì đã có harness dùng chung.

**Cô lập fixture:** với mock response, mỗi method nên tự stub theo input cần kiểm tra; không dựa vào test trước. Nếu response trong test chứa `orderId="ORD-123"`, đó là dữ liệu giả định để kiểm tra JSON mapping, không phải ID thực từ DB.

**Kiểm tra lỗi âm tính:** đối với payload sai, `verifyNoInteractions(service)` chỉ chứng minh lớp web đã không gọi service mock; không chứng minh không có side effect trong database từ các background job khác, vì database không thuộc phạm vi web slice.

## 12. Bổ sung integration test thật để đóng khoảng trống

Một chiến lược tốt không dừng lại ở web slice. Sau khi controller contract được bảo vệ, thêm một số integration test sâu hơn cho các đường nghiệp vụ quan trọng.

Giả sử service tạo đơn, giảm tồn kho và ghi `outbox_events` trong cùng PostgreSQL transaction. Hãy dùng `@SpringBootTest` với PostgreSQL Testcontainers, repository/service thật và HTTP request qua server nhúng hoặc MockMvc full context. Ví dụ khung:

~~~java
@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrderFlowIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void validOrder_commitsOrderStockAndOutbox() {
        // Arrange: seed customer/SKU có requestKey riêng, đã commit.
        // Act: POST /orders qua HTTP thật.
        // Assert: 201; một order, stock giảm đúng và một outbox sau commit.
        // Cleanup: xóa theo requestKey/fixture hoặc bỏ DB riêng.
    }
}
~~~

Đoạn mã này là **khung kiến trúc, chưa phải ví dụ có thể chạy độc lập**: cần import, DTO, schema/migration, HTTP request, fixture/cleanup và logic assertion phù hợp. `@DirtiesContext(AFTER_CLASS)` chỉ nên dùng khi cần đồng bộ vòng đời cached context với container class-scoped, không mặc định cần trên mọi lớp.

### Những khác biệt quan trọng khi lên full integration test

- `MockMvc` của `@WebMvcTest` không mở cổng mạng. `TestRestTemplate` với `RANDOM_PORT` kiểm tra đường HTTP qua web server nhúng thật.
- `@SpringBootTest` rộng hơn slice nhưng vẫn có thể mock một số adapter ngoài; hãy ghi rõ phụ thuộc nào là thật.
- Với `RANDOM_PORT`, HTTP request chạy trong transaction/thread khác với method JUnit. Thêm `@Transactional` lên method test **không rollback** thay đổi đã commit của request. Dùng fixture đã commit và cleanup/tài nguyên riêng.
- `PostgreSQLContainer` cung cấp JDBC URL/port động; dùng `@DynamicPropertySource` thay vì hard-code `localhost:5432`.
- Kafka/email cần test riêng hoặc mở rộng full test bằng Kafka Testcontainers và HTTP stub khi ranh giới ấy nằm trong mục tiêu.

### Ma trận chiến lược bao phủ

| Hợp đồng | Web slice | Full API + PostgreSQL | Kafka/HTTP adapter test |
| --- | --- | --- | --- |
| Request mapping và validation | **Chính** | Có thể được kiểm tra lại ở luồng quan trọng | Không cần |
| JSON request/response | **Chính** | Chọn lọc | Adapter protocol khi liên quan |
| Security filter/controller access | Chính nếu context đủ filter/rule | Nên có test thêm cho cấu hình thực | Tùy hệ |
| Chọn service đúng dữ liệu | Verify mock arguments | Service nhận input thực | Không cần |
| Kiểm tra tồn kho, tổng tiền | **Không** nếu service mock | **Chính** | Không cần |
| Transaction commit/rollback | Không | **Chính** | Tùy luồng |
| Outbox row đúng | Không | **Chính** | Publisher test dùng outbox làm fixture |
| Kafka topic, serializer, consumer | Không | Chỉ khi Kafka thật được bật | **Chính** |
| HTTP outbound thật từ adapter | Không nếu gateway mock | Chỉ khi adapter thật | **Chính** với stub ngoài |
| Retry và idempotency xuyên hệ | Không | Một phần | Phối hợp integration theo ranh giới |

## 13. Bẫy thường gặp và cách tránh

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Gọi `@WebMvcTest` là end-to-end test | Đánh giá sai phạm vi đã kiểm chứng | Ghi rõ MVC slice và dependency mock |
| Mock cả controller | Không kiểm tra mapping/binding Spring MVC | Dùng controller bean thật với MockMvc |
| Không tạo mock cho service mà slice không nạp | Context fail `NoSuchBeanDefinition` | Dùng `@MockitoBean` theo type/name |
| `@MockitoBean(enforceOverride=true)` với service vắng mặt trong slice | Không có bean để override | Dùng mặc định tạo/replace trong slice |
| Mock repository rồi kiểm tra số bản ghi thật | Test không thể chứng minh persistence | Viết full test + PostgreSQL Testcontainers |
| Thiếu Bean Validation starter | `@Valid` có thể không được áp dụng như kỳ vọng | Thêm provider và test case âm tính |
| Dùng `@WithMockUser` rồi tuyên bố JWT đúng | Không kiểm tra token parser/identity provider | Viết test filter/JWT riêng |
| Bỏ toàn bộ security filters để nhận `201` | Che lỗi access/CSRF | Cấu hình authentication/CSRF thật theo scope |
| Assert nguyên chuỗi lỗi phụ thuộc locale | Test flaky khi môi trường đổi | Assert error code/structure theo contract |
| Tạo `@SpringBootTest` cho mọi kiểm tra web nhỏ | Suite chậm, khó chẩn đoán | Web slice cho contract, full test có chọn lọc |
| Chỉ chạy web slice, không có test transaction | Lỗi DB/outbox/Kafka không được phát hiện | Tạo ma trận bao phủ nhiều ranh giới |
| Spring context cache dùng config không nhất quán | Nhiều context hoặc state test rò rỉ | Chuẩn hóa setup/mock và lifecycle |
| Dùng data thật của production làm fixture | Rủi ro bảo mật/khó tái hiện | Dùng dữ liệu tổng hợp có ID rõ |
| Dùng sleep để chờ async nhưng chỉ test controller | Tăng thời gian mà không thêm bằng chứng | Test async ở ranh giới service/broker thực |

## 14. Bài tập thực hành

Một API thanh toán có `PaymentController` nhận `POST /payments`. Request chứa `invoiceId`, `amount` và `Idempotency-Key`. Quy tắc web: `invoiceId` không rỗng, `amount > 0`, header idempotency bắt buộc. Khi service báo invoice đã trả, API phải trả `409` và body mã `INVOICE_ALREADY_PAID`. Service thật kiểm tra invoice trong PostgreSQL, ghi `payments` + `outbox` và publisher phát `PaymentCaptured` lên Kafka.

**Yêu cầu thiết kế:**

1. Viết danh sách `@WebMvcTest(PaymentController.class)` cases: một request hợp lệ, thiếu invoiceId, amount bằng 0, thiếu header, service báo duplicate/already-paid.
2. Chỉ rõ bean nào là thật, bean nào được `@MockitoBean` và vì sao không có PostgreSQL/Kafka trong web slice.
3. Với case hợp lệ, assert status, JSON, header và argument captor; với input sai, assert service mock không được gọi.
4. Với xử lý lỗi, bảo đảm `@RestControllerAdvice` phù hợp được nạp và trả schema lỗi có kiểm chứng.
5. Bổ sung test `@SpringBootTest` + PostgreSQL Testcontainers để xác minh invoice chuyển trạng thái, payment/outbox commit và rollback thật.
6. Bổ sung test Kafka/consumer khi cần kiểm chứng `PaymentCaptured` đi qua broker và Ledger API stub đúng contract.

### Đáp án gợi ý

| Kịch bản | @WebMvcTest cần assert | Integration test bổ sung |
| --- | --- | --- |
| Request hợp lệ | `201`, JSON payment ID, service nhận đúng DTO/header | `payments`/`outbox` đúng, invoice thay đổi sau commit |
| Invoice ID rỗng | `400`, không gọi service | Không cần DB nếu validation tại web đủ |
| Amount không dương | `400`, không gọi service | Kiểm tra tính toán/constraint ở tầng khác khi có rủi ro |
| Thiếu `Idempotency-Key` | `400` theo contract, không gọi service | Constraint/idempotency thật trong full test |
| Invoice đã thanh toán | `409`, error code, advice xử lý đúng | Transaction không tạo payment/outbox |
| Kafka consumer replay event | Ngoài phạm vi slice | Kafka Testcontainers + Ledger HTTP stub |

**Câu hỏi suy luận:** `@WebMvcTest` của bạn trả `201` và có `orderId="ORD-123"`. Vậy có thể khẳng định PostgreSQL đã tạo order `ORD-123` không? **Không.** Đây có thể chỉ là giá trị mock trả về. Muốn chứng minh persistence, phải giữ service/repository thật và quan sát database sau transaction.

## 15. Checklist review một web slice đáng tin cậy

- [ ] Đã xác định chính xác controller và HTTP contract cần kiểm chứng.
- [ ] Dùng `@WebMvcTest(controllers=...)` với `MockMvc`; controller là bean thật.
- [ ] Các service ngoài phạm vi slice được mock/fake **có chủ đích**.
- [ ] Hiểu `@MockitoBean` trong slice có thể **tạo** mock khi service bean không có, không tùy tiện dùng `enforceOverride=true`.
- [ ] Có ít nhất một test request hợp lệ kiểm tra status, content type và JSON.
- [ ] Có test negative của Bean Validation (missing/blank field, nested invalid quantity).
- [ ] Test input sai xác minh service **không được gọi**.
- [ ] Advice, converter, filter hoặc cấu hình custom cần thiết thực sự được nạp vào slice.
- [ ] Security tests dùng authentication/CSRF phù hợp; không tắt filter chỉ để xanh.
- [ ] Expected HTTP status 401/403/302 dựa trên SecurityFilterChain/contract, không đoán.
- [ ] Không tuyên bố web slice đã kiểm chứng SQL, transaction, Kafka hoặc HTTP adapter ngoài.
- [ ] Có full integration test cho các nghiệp vụ cần chứng minh persistence và message.
- [ ] Mock lifecycle, context cache và dữ liệu đầu vào được cô lập để chạy riêng và theo suite.
- [ ] Build/CI chạy được lớp test, không phụ thuộc service production hay secret thật.

**Kết luận:** `@WebMvcTest` là công cụ bảo vệ **hợp đồng lớp web** bằng Spring MVC thật và dependency thay thế có kiểm soát. Nó nhanh, giúp định vị lỗi binding, validation, JSON, security và error handling; nhưng không thay cho các integration test chứng minh tương tác giữa API, service, PostgreSQL, Kafka và phụ thuộc bên ngoài. Phân chia test theo ranh giới rõ ràng sẽ mang lại độ tin cậy tốt hơn và thời gian CI hợp lý hơn.
