# MockMvc và phạm vi pipeline HTTP được mô phỏng

## 1. Mục tiêu học tập

Trong chương **HTTP và Spring MVC** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta thiết kế kiểm thử tích hợp để xác minh tương tác giữa API, service, database, messaging và các phụ thuộc bên ngoài. Các công cụ JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo một bộ kiểm thử đáng tin cậy trong CI. Với HTTP API dùng Spring MVC, **MockMvc** là công cụ trung tâm để kiểm tra request đi qua các thành phần MVC mà không cần khởi động một HTTP server trên cổng mạng thật.

Đặc điểm ấy vừa là ưu điểm, vừa là giới hạn. Một bài test MockMvc có thể xác nhận rằng controller nhận JSON, gọi service, thực hiện validation và trả response đúng contract. Nhưng chỉ riêng việc thấy HTTP `201 Created` trong kết quả MockMvc **không đủ** để kết luận rằng TCP connection, reverse proxy, TLS, embedded servlet container hay broker Kafka hoạt động.

Sau bài này, người học cần:

1. Giải thích chính xác những gì MockMvc mô phỏng và những thành phần Spring MVC nào có thể được chạy thật.
2. Phân biệt `MockMvcBuilders.standaloneSetup`, `@WebMvcTest` và `@SpringBootTest + @AutoConfigureMockMvc`.
3. Chọn test double theo ranh giới mong muốn, không vô tình mock đi phần tích hợp cần kiểm tra.
4. Thiết kế assertion cho HTTP mapping, JSON serialization, validation, security filter và exception handling.
5. Biết khi nào phải dùng HTTP thật kết hợp PostgreSQL/Kafka Testcontainers thay vì chỉ dựa vào MockMvc.
6. Tránh các test xanh giả do transaction của test, fixture dùng chung hoặc cấu hình MVC khác production.

> **Nguyên tắc:** MockMvc mô phỏng lớp **Servlet request/response** và cho Spring MVC xử lý request trong cùng tiến trình. Mức độ “tích hợp thật” ở phía sau controller phụ thuộc vào **ApplicationContext và những bean test sử dụng**, không phụ thuộc vào tên MockMvc.

## 2. MockMvc thực sự đi qua pipeline nào?

Trong ứng dụng Spring MVC dùng Servlet stack, một HTTP request thật thường đi qua server container rồi tới hệ thống filter và `DispatcherServlet`. MockMvc thay phần mạng và container bằng các đối tượng request/response giả lập, sau đó thực thi pipeline Spring MVC trong process test.

```mermaid
flowchart TB
    subgraph LIVE["HTTP thật"]
      CLIENT["Client bên ngoài"] --> NET["TCP/TLS + HTTP parser"]
      NET --> CONTAINER["Tomcat/Jetty/Undertow và cấu hình container"]
      CONTAINER --> FILTERS["Servlet Filter chain"]
    end
    subgraph MOCK["MockMvc"]
      JUNIT["JUnit test"] --> MREQ["MockHttpServletRequest"]
      MREQ --> MF["Configured filters (nếu có)"]
    end
    FILTERS --> DISPATCH["DispatcherServlet"]
    MF --> DISPATCH
    DISPATCH --> MAP["HandlerMapping / HandlerAdapter"]
    MAP --> CTRL["Controller + argument binding / validation"]
    CTRL --> SVC["Service"]
    SVC --> ADAPT["Repository / messaging adapter"]
    ADAPT --> DEP["Database / broker / external dependency"]
    CTRL --> RESP["MessageConverter / exception resolver"]
    RESP --> MRES["MockHttpServletResponse trong MockMvc"]
```

Sơ đồ nhằm phân biệt **hai đường đi** tới phần MVC; response của HTTP thật quay về qua servlet container và mạng, còn MockMvc ghi vào `MockHttpServletResponse`. Những thành phần phía sau service có thể là **bean thật, mock, fake hoặc container thật** tùy loại test.

### 2.1. Các thành phần có thể được kiểm tra bằng MockMvc

Tùy cách dựng context và MockMvc, request có thể chạy qua:

- `DispatcherServlet`, `HandlerMapping` và `HandlerAdapter` thật của Spring MVC.
- Annotation như `@GetMapping`, `@PostMapping`, `@PathVariable`, `@RequestParam` và `@RequestBody`.
- JSON/XML serialization và deserialization thông qua `HttpMessageConverter` được cấu hình.
- Bean Validation trên request DTO, ví dụ `@Valid`, `@NotBlank`, `@Positive`.
- `HandlerExceptionResolver`, `@ControllerAdvice` và các quy tắc trả lỗi.
- `HandlerInterceptor`, servlet filters, Spring Security filter chain **nếu được đưa vào MockMvc**.
- Service, repository, transaction và dependency thật **nếu test context thực sự nạp chúng**.

Lưu ý chữ “nếu”: `MockMvcBuilders.standaloneSetup` không tự nạp mọi cấu hình production. `@WebMvcTest` chủ động thu hẹp Spring context. `@SpringBootTest` có thể nạp gần như toàn bộ ứng dụng nhưng vẫn có thể dùng mock/stub hoặc profile test.

### 2.2. Những điều MockMvc không tự chứng minh

| Điều cần xác minh | MockMvc có tự xác minh không? | Cách bổ sung khi cần |
| --- | --- | --- |
| Request mapping, status, JSON response, validation trong Spring MVC | **Có thể**, nếu MVC configuration phù hợp | `@WebMvcTest` hoặc full context MockMvc. |
| Controller gọi service đúng tham số | **Có thể**, qua mock verification hoặc hiệu ứng thật | Mockito với slice hoặc test thực qua DB. |
| Spring service commit dữ liệu trong PostgreSQL | **Chỉ khi** service/repository/DB thật và test quan sát đúng ranh giới transaction | `@SpringBootTest + MockMvc + PostgreSQL Testcontainers`. |
| Broker nhận event Kafka | **Không**, trừ khi chạy publisher thật và quan sát Kafka thật | Testcontainers Kafka + consumer test và assertion message. |
| HTTP request đi qua socket, embedded web server, thực thi mạng thực | **Không** | `@SpringBootTest(RANDOM_PORT)` + HTTP client thật. |
| TLS termination, ingress/proxy, load balancer, HTTP/2 hoặc timeout mạng | **Không** | Test với server/mạng thật trong môi trường phù hợp. |
| Behavior của container-specific error dispatch, encoding, session/container config | **Không đầy đủ** | Test server thực hoặc staging theo rủi ro. |
| Dịch vụ đối tác thanh toán thực chấp nhận request | **Không** nếu adapter bị mock/stub | Provider sandbox/contract test riêng. |

Một test có thể đi qua toàn bộ controller, service và PostgreSQL bằng MockMvc nhưng vẫn **không là end-to-end HTTP qua mạng**. Nên diễn đạt phạm vi test rõ: “Spring MVC dispatch + service + PostgreSQL” thay vì “HTTP server production được kiểm thử”.

## 3. Ba cách xây dựng MockMvc và phạm vi khác nhau

### 3.1. `MockMvcBuilders.standaloneSetup`: MVC thu gọn, chủ động lắp từng mảnh

`standaloneSetup` tạo một môi trường Spring MVC tối thiểu từ controller object do test cung cấp:

```java
OrderService service = Mockito.mock(OrderService.class);
OrderController controller = new OrderController(service);

MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .setControllerAdvice(new ApiExceptionHandler())
        .build();
```

Ví dụ giả định `OrderController` và `ApiExceptionHandler` có sẵn. Cách này không yêu cầu Spring Boot `ApplicationContext`, thường nhanh và cho phép unit/component test lớp MVC.

**Giới hạn:** standalone setup có cơ chế MVC mặc định của builder, nhưng không tự động mang mọi `@ControllerAdvice`, filter, security, custom converter, interceptor và configuration của ứng dụng vào test. Phải khai báo rõ những phần quan trọng. Nó dễ tạo test xanh khi ứng dụng thật bị lỗi MVC wiring hoặc security.

Phù hợp khi chỉ cần kiểm tra logic controller và những quy tắc MVC được cấu hình có chủ đích; không nên coi đó là bằng chứng cho toàn bộ HTTP pipeline production.

### 3.2. `@WebMvcTest`: Spring MVC slice

`@WebMvcTest(OrderController.class)` dựng một Spring TestContext chuyên cho web layer: controller được chọn, MVC infrastructure và các thành phần web liên quan theo quy tắc auto-configuration/scan của Spring Boot. Nó **không có nghĩa** toàn bộ `@Service`, `@Repository` hay datasource ứng dụng đều có sẵn.

```java
@WebMvcTest(OrderController.class)
class OrderControllerWebMvcTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;
}
```

`@MockitoBean` là API bean override của Spring Framework 6.2+ (được các phiên bản Spring Boot phù hợp sử dụng). Với Spring Boot cũ hơn, `@MockBean` từng là API phổ biến; phải chọn theo phiên bản thực tế thay vì trộn các imports.

Mục đích của `@MockitoBean` ở đây là cung cấp `OrderService` trong MVC slice. Nếu test cần kiểm tra quy tắc transaction hoặc SQL của service, thì **không được** thay service/repository bằng mock rồi tuyên bố đã kiểm thử tích hợp database.

**Ưu điểm:** kiểm tra MVC wiring và nhiều auto-configuration web thực tế hơn standalone; thường nhẹ hơn full application context. **Giới hạn:** việc cắt slice khiến những bean không thuộc web slice bị loại trừ có chủ đích, kể cả bean mà endpoint dùng trong production.

### 3.3. `@SpringBootTest + @AutoConfigureMockMvc`: context rộng, HTTP transport vẫn là mock

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
class OrderFlowIT {
    @Autowired MockMvc mvc;
}
```

Spring Boot nạp application context theo cấu hình test; `@AutoConfigureMockMvc` cung cấp MockMvc để dispatch đến Spring MVC. **WebEnvironment.MOCK không mở cổng HTTP server thật.** Nếu các bean service, repository và PostgreSQL được cấu hình thật, request MockMvc có thể thực thi toàn bộ luồng từ controller tới DB thật.

Điều đó hữu ích khi muốn phát hiện wiring, validation, mapping, transaction và persistence trong một test tích hợp không chịu chi phí khởi động socket server.

**Giới hạn:** nó không thử hệ TCP/TLS/container. Đồng thời, profile test, `@MockitoBean`, `@TestConfiguration` hoặc property override có thể khiến một số adapter không còn là adapter production. Phải công bố rõ ranh giới được thay thế.

### 3.4. Bảng quyết định nhanh

| Cách dựng | Spring context | Service/DB mặc định | HTTP socket thực | Mục tiêu điển hình |
| --- | --- | --- | --- | --- |
| `standaloneSetup(controller)` | Không dùng full Spring context | Do test tự dựng/gắn vào | Không | Mapping/controller đơn lẻ; cấu hình MVC tối thiểu. |
| `@WebMvcTest` | MVC slice | Thường không nạp service/repository tùy ý; cần mock/import có chủ đích | Không | Request/response contract, validation, security/advice ở web layer. |
| `@SpringBootTest(MOCK) + @AutoConfigureMockMvc` | Application context rộng | Có thể là bean thật hoặc test override | Không | Spring MVC → service → DB/messaging trong process. |
| `@SpringBootTest(RANDOM_PORT)` với HTTP client | Application context rộng + embedded server | Có thể là bean thật hoặc test override | **Có** | HTTP transport, web server config và luồng tích hợp thực. |

Không có cách nào luôn “tốt hơn” trong mọi trường hợp. Hãy quyết định theo **điều cần chứng minh** và **chi phí chấp nhận được** của CI.

## 4. Ví dụ một HTTP contract để thực hành

Giả định service quản lý đơn hàng có endpoint:

```text
POST /api/orders
Content-Type: application/json

{"productId":"SKU-42","quantity":2}

201 Created
Location: /api/orders/<UUID>
Content-Type: application/json

{"orderId":"<UUID>","status":"PENDING"}
```

Hợp đồng từ chối quantity không hợp lệ bằng HTTP `400`, không gọi service tạo order khi Bean Validation báo lỗi. Đây là hợp đồng **giả định của bài học**, không phải quy định chung bắt buộc cho mọi API.

Ví dụ Java 17+ dùng Jakarta Bean Validation:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.net.URI;
import java.util.UUID;

record CreateOrderRequest(
        @NotBlank String productId,
        @Positive int quantity
) {}

record CreateOrderCommand(String productId, int quantity) {}

record CreateOrderResponse(UUID orderId, String status) {}

interface OrderService {
    UUID create(CreateOrderCommand command);
}

@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        UUID id = orders.create(new CreateOrderCommand(
                request.productId(), request.quantity()
        ));

        return ResponseEntity
                .created(URI.create("/api/orders/" + id))
                .body(new CreateOrderResponse(id, "PENDING"));
    }
}
```

Mẫu trên cố ý để `OrderService` là interface: ở test MVC slice, service được thay bằng Mockito; trong integration test rộng, ứng dụng cần một implementation thật được đăng ký làm bean. `@Positive` áp dụng cho `int` với giá trị `0` là không hợp lệ. Để validation được kích hoạt, project cần Bean Validation provider và cấu hình Spring Boot tương ứng (thường qua validation starter).

Đoạn code minh họa mapping và validation, chưa có implementation service, repository, migration hoặc cơ chế bảo mật. Khi áp dụng vào dự án thật, các phần đó phải được cung cấp đúng và không nên suy rằng snippet này là ứng dụng hoàn chỉnh có thể chạy độc lập.

## 5. Viết `@WebMvcTest` có assertion đủ rõ

Một test web slice tốt trả lời **một câu hỏi về HTTP contract** tại mỗi test method:

- Payload hợp lệ → controller bind JSON, gọi đúng service command và trả status/body/Location.
- Payload quantity không hợp lệ → MVC validation trả `400` và service **không** được gọi.
- JSON sai cú pháp → message converter từ chối request theo contract, thay vì lỗi transaction/DB.

Ví dụ, giả định ứng dụng có Spring Security và endpoint cho phép một user đã xác thực tạo đơn hàng với CSRF token. Nếu ứng dụng **không dùng Spring Security**, bỏ `@WithMockUser` và `with(csrf())` cùng dependency security-test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.security.test.context.support.WithMockUser;

import java.util.UUID;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.never;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@WebMvcTest(OrderController.class)
@WithMockUser(username = "tester", roles = "USER")
class OrderControllerWebMvcTest {

    @Autowired MockMvc mvc;
    @MockitoBean OrderService orders;

    @Test
    void validJsonReturns201AndCorrectLocation() throws Exception {
        UUID id = UUID.randomUUID();
        given(orders.create(any(CreateOrderCommand.class)))
                .willReturn(id);

        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .accept(MediaType.APPLICATION_JSON)
                        .content("""
                                {"productId":"SKU-42","quantity":2}
                                """))
                .andExpect(status().isCreated())
                .andExpect(header().string(
                        "Location", "/api/orders/" + id))
                .andExpect(content().contentTypeCompatibleWith(
                        MediaType.APPLICATION_JSON))
                .andExpect(jsonPath("$.orderId").value(id.toString()))
                .andExpect(jsonPath("$.status").value("PENDING"));

        then(orders).should().create(
                new CreateOrderCommand("SKU-42", 2)
        );
    }

    @Test
    void invalidQuantityReturns400WithoutCallingService()
            throws Exception {
        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {"productId":"SKU-42","quantity":0}
                                """))
                .andExpect(status().isBadRequest());

        then(orders).should(never())
                .create(any(CreateOrderCommand.class));
    }

    @Test
    void malformedJsonReturns400() throws Exception {
        mvc.perform(post("/api/orders")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{"))
                .andExpect(status().isBadRequest());

        then(orders).should(never())
                .create(any(CreateOrderCommand.class));
    }
}
```

**Điều kiện của ví dụ:** Spring Framework/Spring Boot hỗ trợ `@MockitoBean`, JUnit Jupiter, Mockito, Spring MVC Test, Jackson, Jakarta Validation, và nếu security được bật thì Spring Security Test với chính sách xác thực/phân quyền/CSRF tương ứng. Nếu project dùng cấu hình security khác, status thực tế có thể là `401`, `403` hoặc chuyển hướng; test phải điều chỉnh theo **hợp đồng bảo mật thực** thay vì vô hiệu hóa filter để khớp ví dụ.

### 5.1. Những gì test ở trên thực sự chứng minh

Test xác nhận:

1. Spring MVC tìm được handler cho `POST /api/orders`.
2. Body JSON được parse thành request DTO và validation có hiệu lực trong MVC slice.
3. Controller gọi `OrderService` bằng `CreateOrderCommand` như mong muốn.
4. Response được serialize ra JSON với HTTP status, header và field đã quy định.

Test **không chứng minh**:

- `OrderService` thật được đăng ký hoặc hoạt động đúng.
- PostgreSQL lưu thành công hay transaction được commit.
- Kafka nhận `OrderCreated`.
- Endpoint hoạt động qua HTTP socket/embedded server thật.
- Application-level security hoàn chỉnh của production đã được import y hệt nếu slice chỉ mang một phần cấu hình.

Mock service giúp cô lập hợp đồng HTTP nhưng đồng thời làm mất bằng chứng ở các lớp được mock. Không gọi đây là “kiểm thử xuyên suốt API đến database”.

### 5.2. Vì sao không chỉ assert status?

Ví dụ một test chỉ có:

```java
mvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(validJson))
    .andExpect(status().isCreated());
```

Nó có thể xanh dù response thiếu `Location`, response JSON sai `orderId`, trường `status` bị đổi tên hoặc controller chuyển sai quantity tới service. Cần một nhóm assertion thống nhất với **một hành vi API**, không nhất thiết chỉ một `andExpect`.

Tuy nhiên, cũng không nên đưa vào cùng test mọi kiểm tra transaction rollback, duplicate request, Kafka retry và email. Đó là những tình huống khác nhau cần test riêng để khi đỏ biết điều tra ở đâu.

## 6. Exception handling, validation và content negotiation

MockMvc đặc biệt có ích để xác minh những lỗi xảy ra ngay ở ranh giới web:

| Yêu cầu | Nguồn lỗi có thể gặp | Assertion thích hợp |
| --- | --- | --- |
| JSON sai cú pháp | Jackson/HttpMessageConverter không parse được | HTTP `400`; error body theo `@ControllerAdvice` nếu có. |
| Field invalid (`quantity=0`) | Bean Validation trên `@RequestBody` | HTTP `400`; field error nếu API cam kết trả. |
| Content-Type không hỗ trợ | Mapping/HttpMessageConverter | HTTP `415 Unsupported Media Type` theo contract. |
| Client yêu cầu response format không thể cung cấp | Content negotiation | HTTP `406 Not Acceptable` nếu contract và config quy định. |
| Đường dẫn không có handler | Handler mapping | HTTP `404` hoặc hành vi routing theo cấu hình. |
| Service ném exception nghiệp vụ | `@ControllerAdvice`/`HandlerExceptionResolver` | HTTP `409`/`422`/`500` theo mapping cụ thể. |
| Thiếu xác thực/quyền/CSRF | Security filter chain | HTTP `401`/`403`/redirect theo security policy. |

Không giả định tất cả ứng dụng đều dùng cùng error JSON. Spring Boot có thể dùng `ProblemDetail`/RFC-style error hoặc cấu trúc riêng; Spring Security và MVC cũng có đường xử lý lỗi riêng. Test phải kiểm tra contract được dự án công bố, tránh snapshot toàn bộ error body có timestamp/trace ID thay đổi khiến suite flaky.

### 6.1. Ví dụ kiểm tra ánh xạ exception bằng advice

Giả sử `OrderService` có thể ném `DuplicateRequestException`, ứng dụng ánh xạ exception thành HTTP `409`:

```java
@RestControllerAdvice
class OrderErrorAdvice {

    @ExceptionHandler(DuplicateRequestException.class)
    ResponseEntity<Map<String, String>> duplicate(
            DuplicateRequestException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(Map.of("code", "DUPLICATE_ORDER"));
    }
}
```

Trong `@WebMvcTest` có thể cho mock service ném exception:

```java
given(orders.create(any(CreateOrderCommand.class)))
        .willThrow(new DuplicateRequestException("request-id reused"));

mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                        {"productId":"SKU-42","quantity":2}
                        """))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("DUPLICATE_ORDER"));
```

Các type `DuplicateRequestException`, `Map`, `HttpStatus`, `ResponseEntity` cùng imports được giả định phù hợp dự án. Điều quan trọng là advice phải **được đăng ký trong test context**. `@WebMvcTest` thường phát hiện `@ControllerAdvice` phù hợp với slice; khi advice nằm ngoài phạm vi scan hoặc được cấu hình đặc biệt, dùng `@Import(OrderErrorAdvice.class)` có chủ đích. Với `standaloneSetup` cần khai báo `setControllerAdvice(...)`.

Test này xác nhận **mapping exception → HTTP response**, không chứng minh database thật đã thực sự phát sinh duplicate hay unique constraint bảo vệ cạnh tranh. Kịch bản đó cần repository/transaction integration test khác.

### 6.2. Nguyên nhân thường gặp của HTTP 400 mà không phải logic nghiệp vụ

`400` có thể đến từ JSON parse, thiếu field bắt buộc, kiểu dữ liệu không hợp lệ, validation failure hoặc một custom resolver. Khi test đỏ, xem `MvcResult.getResolvedException()`, phần request content, binding/validation errors và log MVC để tránh nhầm “service từ chối đơn” với “controller chưa nhận request hợp lệ”.

Có thể bật:

```java
mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
        .andDo(print());
```

`print()` hữu ích lúc phát triển, nhưng trong CI cần cân nhắc kích thước log và redaction: request body, headers hoặc cookies có thể chứa token và dữ liệu nhạy cảm. Không bật in payload cá nhân đầy đủ trên pipeline dùng chung.

## 7. Security filter chain là một phần của ranh giới kiểm thử

Trong ứng dụng có Spring Security, filter chain thường là yếu tố quan trọng trước khi request đến controller. Nếu test MockMvc không đưa filter chain tương ứng vào, nó có thể trả `201` dù production sẽ trả `401 Unauthorized` hoặc `403 Forbidden`.

Các tình huống cần tách:

| Tình huống | Mục tiêu | Lưu ý |
| --- | --- | --- |
| Request không có authentication | Kiểm tra chính sách chặn người chưa xác thực | Mong đợi `401`/redirect theo cơ chế auth thực. |
| User có role phù hợp | Kiểm tra quyền vào endpoint | Với Spring Security Test, dùng `@WithMockUser` hoặc request post-processor thích hợp. |
| User thiếu role | Kiểm tra authorization | `403` thường gặp, tùy policy. |
| POST không có CSRF token | Kiểm tra CSRF khi chính sách bật | `403` thường gặp với browser/session-based security. |
| POST có CSRF token | Tách lỗi CSRF khỏi kiểm tra validation/controller | Dùng `.with(csrf())` khi ứng dụng bật CSRF. |

**Không nên sử dụng `@AutoConfigureMockMvc(addFilters = false)` chỉ để test chuyển xanh** nếu mục tiêu là kiểm chứng security. Tùy chọn này khiến filters không được thêm vào MockMvc; nó có thể hữu ích cho một bài test controller cô lập hoàn toàn, nhưng lúc đó phải tuyên bố rõ **security đã nằm ngoài phạm vi** và có test riêng bảo vệ security policy.

Đồng thời, `@WithMockUser` tạo security context cho test, **không tự kiểm chứng** quá trình giải mã JWT, xác thực session, identity provider hay việc token thực đi qua mạng. Khi cần xác minh authentication filter với JWT đã ký, cần cung cấp request/token và cấu hình decoder tương ứng; khi cần xác minh proxy/TLS/IdP, dùng test tích hợp với môi trường thật phù hợp.

## 8. Filter, interceptor và async MVC: tránh tưởng rằng mọi thứ chạy mặc định

### 8.1. Filter và interceptor

MockMvc có thể chạy servlet filters được đăng ký trong WebApplicationContext. Tuy nhiên, với `standaloneSetup`, phải thêm filter/interceptor hoặc cấu hình MVC liên quan một cách tường minh. Ví dụ:

```java
MockMvc mvc = MockMvcBuilders
        .standaloneSetup(controller)
        .addFilters(correlationIdFilter)
        .addInterceptors(localeInterceptor)
        .build();
```

Đây là minh họa khi `correlationIdFilter` và `localeInterceptor` là các instance đã được tạo. Chỉ kiểm tra response của controller mà không chạy các filter production quan trọng có thể bỏ lọt lỗi correlation ID, security, audit header hoặc locale negotiation.

Ngược lại, chạy mock filter không chứng minh container mapping/filter order trong web server production đã hoàn toàn giống; cần test deployment/server thật nếu filter order theo container là rủi ro chính.

### 8.2. Endpoint xử lý bất đồng bộ

Spring MVC hỗ trợ controller trả `Callable`, `DeferredResult` hoặc cơ chế async tương ứng. Với MockMvc, không nên luôn giả định một `perform()` đã chứa response cuối:

```java
MvcResult pending = mvc.perform(get("/api/reports/42"))
        .andExpect(request().asyncStarted())
        .andReturn();

mvc.perform(asyncDispatch(pending))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(42));
```

Ví dụ giả định endpoint trả response JSON sau async dispatch và có đủ import `get`, `asyncDispatch`, `MvcResult`, `request`, `status`, `jsonPath`. Nếu async task có timing phụ thuộc worker/executor, phải có timeout rõ và test fixture được cô lập. Một test async MockMvc vẫn **không** tự mô phỏng chất lượng mạng hoặc thread scheduling của một embedded server trên tải production.

### 8.3. JSON serialization cũng là tích hợp

Test MVC slice có thể phát hiện lỗi Jackson:

- Record/DTO property bị đổi tên hoặc annotation `@JsonProperty` sai.
- Enum serialize ra string khác contract.
- Ngày giờ bị format khác kỳ vọng vì module/timezone.
- Field optional/null bị xuất hiện hoặc biến mất.
- API trả response type không có converter phù hợp.

Khi schema JSON là hợp đồng công khai, kiểm tra đúng các field và kiểu dữ liệu quan trọng. Đừng chỉ so string JSON toàn bộ nếu thứ tự field không thuộc contract; dùng `jsonPath` hoặc deserialize response thành object để kiểm tra có ý nghĩa.

## 9. Tích hợp thật từ MockMvc tới PostgreSQL với Spring Boot và Testcontainers

Muốn chứng minh “controller gọi service, transaction được commit và PostgreSQL có order”, có thể dùng MockMvc với **full Spring TestContext** và database container thật. Đây vẫn là một bài test **HTTP dispatch trong process**, nhưng service/repository/persistence có thể là thật.

Giả định hệ thống có:

- `OrderController` dùng hợp đồng ở phần 4.
- `OrderService` implementation thật có `@Transactional`, ghi vào bảng `orders(product_id, quantity, status, ...)`; hệ thống chấp nhận productId test không cần danh mục sản phẩm cố định.
- PostgreSQL schema được tạo qua migration ứng dụng, datasource do Spring Boot quản lý.
- Test có Spring Boot test, `spring-boot-starter-jdbc` hoặc tương đương, PostgreSQL driver, Testcontainers JUnit Jupiter/PostgreSQL, JUnit, AssertJ và các dependency MVC/security nếu cần.
- Nếu ứng dụng có bảo mật, test request được xác thực và cấp CSRF theo policy; ví dụ dưới dùng mock user để minh họa đường đi vào controller.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.*;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.MOCK)
@AutoConfigureMockMvc
@Testcontainers
@WithMockUser(username = "tester", roles = "USER")
class OrderHttpToDatabaseIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void postOrderPersistsPendingOrderInRealPostgres()
            throws Exception {
        String sku = "IT-" + UUID.randomUUID();

        try {
            mvc.perform(post("/api/orders")
                            .with(csrf())
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("""
                                    {"productId":"%s","quantity":2}
                                    """.formatted(sku)))
                    .andExpect(status().isCreated())
                    .andExpect(jsonPath("$.status").value("PENDING"));

            Integer count = jdbc.queryForObject(
                    """
                    select count(*) from orders
                    where product_id = ? and quantity = 2
                          and status = 'PENDING'
                    """,
                    Integer.class, sku
            );

            assertThat(count).isEqualTo(1);
        } finally {
            jdbc.update("delete from orders where product_id = ?", sku);
        }
    }
}
```

**Đây là mô hình minh họa**: tên bảng/cột, schema, business rule và chính sách security phải sửa theo ứng dụng. Nếu productId bị ràng buộc foreign key với bảng sản phẩm, hãy tạo **fixture sản phẩm hợp lệ** cho SKU riêng trước request và dọn dữ liệu phụ thuộc theo đúng thứ tự. Đừng nới lỏng constraint production chỉ để ví dụ chạy.

### 9.1. Vì sao bài test trên sâu hơn `@WebMvcTest`?

Ở `@WebMvcTest`, `OrderService` là mock, nên chỉ kiểm tra mapping JSON và tương tác controller–mock. Trong `OrderHttpToDatabaseIT`, khi application context dùng service/repository/DB thật, request đi từ `DispatcherServlet` qua controller, service, transaction và PostgreSQL. Query `JdbcTemplate` sau request cung cấp bằng chứng dữ liệu đã xuất hiện trong DB thật.

Nhưng **vẫn không kiểm tra mạng HTTP**. `MockMvc.perform` không kết nối tới socket, không chứng minh embedded Tomcat/Jetty được cấu hình đúng và không xác minh ingress/proxy hoặc TLS.

### 9.2. Điểm cần đặc biệt lưu ý về transaction

MockMvc dispatch thường chạy trong **thread của bài test**; nếu test method bị gắn `@Transactional`, service dùng propagation `REQUIRED` có thể **tham gia test-managed transaction**. Khi ấy:

- Query DB trong test có thể nhìn thấy dữ liệu chưa commit của chính transaction ấy.
- Spring TestContext có thể rollback khi test kết thúc.
- Test xanh ở assertion “có record” **không chứng minh record đã được commit bền vững**.
- Listener `@TransactionalEventListener(AFTER_COMMIT)` có thể không chạy nếu transaction test cuối cùng rollback.

Trong mẫu trên **không gắn `@Transactional` lên test method**, để `@Transactional` của service (nếu có) mở và hoàn tất transaction theo thiết kế. Cleanup được thực hiện bằng JDBC theo SKU riêng.

Trong khi đó, với `@SpringBootTest(webEnvironment = RANDOM_PORT)` và HTTP client thật, server xử lý request trên **thread khác**; transaction test không tự bọc/rollback transaction do server tạo. Đây là khác biệt dễ bỏ sót khi chuyển từ MockMvc sang HTTP integration test.

### 9.3. Không biến tích hợp toàn context thành test ngoài phạm vi

Nếu ứng dụng tạo order đồng thời gọi thanh toán/Kafka trong startup hoặc use case, `@SpringBootTest` có thể cần những dependency ấy. Quyết định rõ:

- Nếu mục tiêu là “HTTP → service → PostgreSQL”, có thể thay payment client bằng stub có kiểm soát **theo ranh giới đã công bố**.
- Nếu mục tiêu là “đơn hàng tạo thành công phải publish event”, cần Kafka thật hoặc outbox được quan sát, không mock đi publisher rồi tuyên bố message đã gửi.
- Nếu dùng `@MockitoBean` cho repository, test không còn bảo vệ SQL/migration/transaction PostgreSQL dù database container vẫn khởi động.

Container thật được tạo **không tự chứng minh** request đi qua nó. Assertion phải quan sát dữ liệu thuộc **request ID/SKU của test hiện tại**.

## 10. Khi nào cần chuyển sang HTTP server thật?

Một số lỗi chỉ xuất hiện khi request đi qua network và embedded servlet container:

- Connector/port binding, context path, request URI rewriting, HTTP parser giới hạn kích thước header/body.
- TLS/HTTPS, proxy headers, load balancer, ingress, redirect URL.
- Session/cookie behavior chịu ảnh hưởng của container và transport.
- Connection timeout, keep-alive, client disconnect, streaming/chunked transfer.
- Các trường hợp error dispatch, encoding và filter registration phụ thuộc container hoặc deployment.

Khi những rủi ro này quan trọng, chạy:

```java
@SpringBootTest(
        webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RealHttpTransportIT {

    @LocalServerPort
    int port;

    @Autowired
    TestRestTemplate http;

    @Test
    void healthEndpointRespondsOverRealHttp() {
        ResponseEntity<String> response =
                http.getForEntity("/actuator/health", String.class);

        assertThat(response.getStatusCode().is2xxSuccessful()).isTrue();
    }
}
```

Ví dụ giả định ứng dụng có actuator endpoint `/actuator/health` được bật và có thể truy cập theo security policy; lược imports cho gọn. Trong Spring Boot, `TestRestTemplate` có thể dùng base URL với local random port ở môi trường test phù hợp. Nếu cấu hình/project không tự thiết lập base URL hoặc cần chắc chắn, xây URL từ `http://localhost:` + `port` và kiểm tra host theo môi trường. Có thể dùng `WebTestClient` được bind tới server thực, REST Assured hoặc client HTTP khác tương đương.

**HTTP thật có socket** không đồng nghĩa toàn bộ hệ thống là production: datasource và service vẫn có thể là test doubles. Khi cần một hành trình xuyên suốt thật, hãy chạy service/repository với Testcontainers PostgreSQL/Kafka phù hợp và dùng assertion trên DB/message để xác minh sau request.

### 10.1. Phân bổ trách nhiệm giữa các loại test

| Loại kiểm thử | Cần bao nhiêu test? | Lỗi chủ yếu muốn bắt |
| --- | --- | --- |
| MVC slice với MockMvc | Nhiều case mapping, validation, error, auth | HTTP contract ở web layer. |
| Full context MockMvc + DB/broker thật | Các luồng chính và trường hợp lỗi tích hợp | Spring wiring, transaction, SQL, message contract. |
| Real HTTP `RANDOM_PORT` | Một số luồng đại diện; tăng khi transport là rủi ro chính | Embedded server, network HTTP, cấu hình connector/filter thực. |
| Staging/sandbox qua proxy/IdP thật | Theo rủi ro vận hành và hợp đồng bên ngoài | TLS, ingress, authentication thật và tương tác provider. |

Không cần lặp lại toàn bộ 100 tình huống validation ở từng mức. Chọn các test có bằng chứng bổ sung nhau và tránh cùng một assertion bị chạy bốn lần mà vẫn bỏ sót commit hoặc security.

## 11. Chẩn đoán thất bại MockMvc theo tầng

| Triệu chứng | Vùng cần kiểm tra đầu tiên | Gợi ý xử lý |
| --- | --- | --- |
| `Failed to load ApplicationContext` ở `@WebMvcTest` | Controller dependency thiếu, slice không tải service, config/advice import | Xem exception chain; dùng `@MockitoBean` nếu chỉ kiểm tra MVC. |
| HTTP `404` | Handler mapping/path/context path, method/URI | Xác nhận `@RequestMapping`, path, HTTP verb, cấu hình MVC. |
| HTTP `405` | Đường dẫn có handler nhưng method sai | Kiểm tra `@GetMapping`/`@PostMapping` và request method. |
| HTTP `415` | `Content-Type` và converter/`consumes` không phù hợp | Kiểm tra media type, converter, input DTO. |
| HTTP `406` | `Accept`/`produces` hoặc converter response | Kiểm tra content negotiation và endpoint contract. |
| HTTP `400` | JSON parse, field binding, Bean Validation | Xem `getResolvedException`, lỗi field và request body. |
| HTTP `401`/`403` | Auth, role, CSRF, security filter | Chọn security context/token phù hợp, không vội vô hiệu filter. |
| HTTP `500` | Service/exception mapping, bean/runtime error | Đọc exception chain; tách lỗi application khỏi mock HTTP. |
| HTTP đúng nhưng DB không có record | Service/repository mock, transaction/commit, query sai datasource | Kiểm tra bean thật và đọc DB sau transaction, đúng ID test. |
| Test xanh với MockMvc, đỏ với real HTTP | Thread transaction, server/container, network/proxy, security khác | So hai pipeline và cấu hình, không gộp lỗi vào “flaky”. |
| Response async chưa có kết quả | Async chưa dispatch hoặc worker chưa hoàn thành | `asyncDispatch`, timeout hữu hạn, quan sát đúng phase. |

### 11.1. Cách lấy thông tin khi response không đúng

```java
MvcResult result = mvc.perform(post("/api/orders")
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
        .andReturn();

int status = result.getResponse().getStatus();
Exception resolved = result.getResolvedException();
String responseBody = result.getResponse().getContentAsString();
```

Với test failure, giữ status, error type, request method/path, content type, active profiles, tên test và correlation ID nếu có. **Không** đưa password, bearer token hoặc PII trong request/response vào log/artifact CI không kiểm soát.

Với lỗi ở database/broker, bổ sung log Testcontainers, migration và datasource/bootstraps đã được che thông tin nhạy cảm. Nếu test fail trước khi `perform` bắt đầu, quan sát Spring context startup chứ không cố debug response chưa được tạo.

## 12. Quản lý fixture và độ ổn định trong CI

MockMvc nhanh hơn HTTP qua socket ở một số tình huống, nhưng không tự loại trừ các nguồn flaky khác:

1. **Dữ liệu dùng chung:** hai test tạo cùng order ID hoặc SKU khiến unique constraint lỗi ngẫu nhiên. Dùng UUID/correlation ID riêng; kiểm tra và dọn đúng dữ liệu của mình.
2. **Transaction giả định:** `@Transactional` ở test làm query thấy dữ liệu chưa commit hoặc rollback cuối test, khác server HTTP thật.
3. **Spring context caching:** test thay đổi mutable singleton/cache state hoặc cấu hình bean ảnh hưởng test khác. Reset state, không lạm dụng `@DirtiesContext`.
4. **Message bất đồng bộ:** MockMvc nhận response thành công trước khi consumer xử lý. Dùng chờ theo điều kiện với timeout hữu hạn; không dùng `Thread.sleep(5000)` để đoán timing.
5. **Filter/security khác nhau:** slice chưa import đúng config hoặc test chủ động tắt filters. Ghi rõ phạm vi được kiểm tra và có test security riêng.
6. **DB migration khác nhau:** H2 trong MVC/full test có thể không giống PostgreSQL production. Khi SQL/constraint là mục tiêu, dùng database engine tương ứng và migration thật.
7. **Container được chia sẻ không cô lập:** cùng Redis key, Kafka topic, broker consumer group hoặc DB schema khiến test phụ thuộc thứ tự.
8. **Điều kiện môi trường CI:** Docker chưa sẵn sàng, image tag trôi, port/network mismatch. Xác định startup failure riêng với lỗi HTTP assertion.

Ví dụ với consumer sau request:

```java
// Khi kịch bản thực sự yêu cầu chờ consumer cập nhật projection:
await().atMost(Duration.ofSeconds(10)).untilAsserted(() -> {
    Integer count = jdbc.queryForObject(
            "select count(*) from order_projection where order_id = ?",
            Integer.class, orderId
    );
    assertThat(count).isEqualTo(1);
});
```

Đoạn trích giả định Awaitility, PostgreSQL/JdbcTemplate, projection schema và `orderId` có sẵn trong test. Đây là assertion tại **consumer result boundary**, không phải điều MockMvc tự thực hiện. Nếu chỉ muốn kiểm tra controller trả response sớm, tách test đó riêng khỏi consumer test để biết nguyên nhân khi thất bại.

### 12.1. Tách log và báo cáo theo loại lỗi

Khi một suite gồm MVC slice và full context test cùng chạy trên CI, nên gắn tag/nhóm và tên test rõ ràng:

```java
@Tag("integration")
@Tag("http")
class OrderHttpToDatabaseIT {
    // ...
}
```

Tag là metadata của JUnit Platform, không thay đổi phạm vi thực thi. Một class mang `http` có thể vẫn dùng mock transport; nếu cần phân biệt, nhóm có thể đặt tag `mvc-slice`, `mvc-db` và `real-http` với ý nghĩa/documentation rõ ràng. Theo dõi số test thực thi để tránh một filter CI vô tình bỏ qua những integration test quan trọng.

## 13. Bài tập thực hành

### Tình huống A — Test controller xanh nhưng production thiếu bean

Trong `@WebMvcTest`, `@MockitoBean OrderService` giúp context chạy. Nhưng khi ứng dụng khởi động thật, Spring không tìm thấy implementation của `OrderService`.

**Câu hỏi:** liệu test MVC slice có sai không?

**Gợi ý:** không nhất thiết; nó chỉ chứng minh MVC mapping và contract với test double. Cần thêm ít nhất một test full context có service bean thật và đúng adapter để phát hiện lỗi component scan/`@Profile`/`@ConditionalOnProperty`. Không ép slice làm nhiệm vụ của full integration.

### Tình huống B — MockMvc thấy order trong DB, nhưng HTTP thật không thấy

Test MockMvc được gắn `@Transactional`, gọi service rồi query cùng transaction và thấy hàng order. Khi chuyển sang server thật, một thay đổi logic khiến transaction server rollback và không có order.

**Câu hỏi:** assertion cũ đã chứng minh commit chưa?

**Gợi ý:** chưa. MockMvc có thể chạy cùng test-managed transaction và quan sát write chưa commit. Đổi test để service tự commit hoặc dùng `TestTransaction` có kiểm soát, rồi query ngoài transaction; trong real HTTP test, đọc DB sau response và cleanup theo ID.

### Tình huống C — Request bị `403` trước validation

Test POST payload invalid mong `400` nhưng nhận `403`. Ứng dụng có CSRF protection.

**Gợi ý:** xác minh request đã được xác thực và cung cấp CSRF token hợp lệ cho test validation. Viết **test khác** thiếu CSRF để bảo vệ policy security; không dùng `addFilters=false` để bỏ qua tất cả security vì mục tiêu test đang cần cả hai ranh giới.

### Tình huống D — Một request MockMvc không tìm thấy advice

`standaloneSetup` tạo controller, nhưng exception `DuplicateRequestException` bị ném ra thay vì chuyển thành HTTP `409`.

**Gợi ý:** bổ sung `setControllerAdvice(new OrderErrorAdvice())` hoặc chuyển sang MVC slice có advice được scan/import; kiểm tra assertion `$.code` và status, không chỉ so exception text.

### Tình huống E — Full context MockMvc không phát hiện lỗi TLS

Suite MockMvc xanh, nhưng khi deploy API qua HTTPS reverse proxy, redirect `Location` sai scheme và cookie thiếu thuộc tính bảo vệ.

**Gợi ý:** MockMvc không qua proxy/TLS thật. Thêm real HTTP/deployment integration test có proxy và forwarded headers/HTTPS, kiểm tra URL/cookie theo contract; đừng đổi lời hứa của MockMvc thành “đã kiểm tra toàn bộ HTTP production”.

### Bài tập tổng hợp: thiết kế ba lớp bằng chứng

Với endpoint `POST /api/orders` và PostgreSQL:

1. **MVC contract:** dùng `@WebMvcTest`, mock service. Kiểm tra JSON hợp lệ/không hợp lệ, status, Location, serialization và việc service không bị gọi khi validation fail.
2. **Component-flow:** dùng `@SpringBootTest(MOCK) + @AutoConfigureMockMvc`, service/repository thật và PostgreSQL Testcontainers. Kiểm tra một request hợp lệ tạo một hàng `PENDING` đã commit; không gắn transaction test che kết quả.
3. **Real HTTP:** dùng `RANDOM_PORT`, HTTP client thật, profile/fixture tương đương. Kiểm tra endpoint qua socket; nếu có proxy/TLS cần thêm test phù hợp ở môi trường triển khai.

Với từng test, viết rõ **Given/When/Then**, bean nào thật/giả, dependency nào được chạy, điểm quan sát nào có thể chứng minh và điều nào **chưa** được xác minh. Sau đó nêu cách phân biệt lỗi `400` do validation, `403` do security và `500` do repository/DB.

## 14. Checklist trước khi đánh giá một bài test MockMvc

- [ ] Đã nêu rõ dùng `standaloneSetup`, `@WebMvcTest` hay full `@SpringBootTest + @AutoConfigureMockMvc`.
- [ ] Đã xác định MockMvc **không mở HTTP socket thực** trong kiểu thiết lập này.
- [ ] Đã xác định controller, advice, converters, interceptors và filters nào thực sự được nạp.
- [ ] Nếu có security, test xử lý authentication/authorization/CSRF theo policy, không tùy tiện tắt filters.
- [ ] Có assertion cho HTTP method/path, status, header, JSON/error contract ở đúng phạm vi.
- [ ] Nếu dùng mock service, kết luận chỉ giới hạn ở controller–mock contract, không suy ra DB/broker thành công.
- [ ] Nếu cần kiểm tra persistence, service/repository/DB thật được kết nối, migration/fixture hợp lệ và kết quả đọc sau transaction.
- [ ] Không dùng `@Transactional` ở test làm dữ liệu chưa commit bị hiểu nhầm là dữ liệu đã commit.
- [ ] Nếu cần HTTP transport/server/proxy/TLS, đã có test riêng qua HTTP thật.
- [ ] Các kịch bản async/consumer có điều kiện chờ hữu hạn và correlation ID riêng.
- [ ] Suite cô lập dữ liệu, không phụ thuộc thứ tự test hoặc tài nguyên container còn sót.
- [ ] Báo cáo CI ghi rõ tập test chạy, lỗi setup/HTTP/DB/broker và bằng chứng cần điều tra.

## Kết luận

**MockMvc không phải “HTTP server giả chạy giống hệt production”**; nó là công cụ thực thi Spring MVC trên request/response mô phỏng mà **không cần mạng thật**. Giá trị kiểm thử phụ thuộc vào cách dựng test: `standaloneSetup` giúp cô lập controller, `@WebMvcTest` bảo vệ web contract với MVC slice, còn `@SpringBootTest + @AutoConfigureMockMvc` có thể kiểm tra cả service, transaction và PostgreSQL thật nhưng vẫn không qua socket. Khi cần kiểm tra embedded server, proxy hay TLS, hãy sử dụng HTTP integration test thực. Việc nói đúng ranh giới, chọn assertion theo hành vi và cô lập fixture/transaction giúp suite JUnit–Spring TestContext–Testcontainers cung cấp bằng chứng đáng tin cậy, không chỉ một trạng thái xanh trong CI.
