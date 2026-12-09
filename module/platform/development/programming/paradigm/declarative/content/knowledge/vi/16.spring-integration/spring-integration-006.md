# Ánh xạ HTTP bằng metadata và ranh giới với logic xử lý

Trong Spring Web MVC, controller có thể khai báo endpoint HTTP bằng annotation như `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PathVariable` và `@RequestBody`. Các annotation này mô tả route, điều kiện chọn handler và cách dữ liệu HTTP được đưa vào tham số Java. Spring đọc metadata đó để đăng ký và định tuyến request, chuyển đổi dữ liệu rồi gọi method phù hợp.

Đây là một ví dụ tích hợp theo hướng khai báo: lập trình viên mô tả request nào thuộc method nào và dữ liệu được ánh xạ ra sao; framework đảm nhận việc tìm handler, bind tham số và chuyển đổi request/response. Tuy nhiên, annotation định tuyến không tự định nghĩa quy tắc nghiệp vụ. Method controller vẫn là mã Java và cần chuyển giao công việc phù hợp cho application service hoặc domain layer.

## 1. Khai báo endpoint bằng annotation

Một controller REST có thể mô tả các thao tác với đơn hàng như sau:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    OrderResponse get(@PathVariable UUID orderId) {
        return orders.get(orderId);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orders.create(request);
        URI location = URI.create("/api/orders/" + created.id());
        return ResponseEntity.created(location).body(created);
    }
}
```

Các kiểu `OrderApplicationService`, `OrderResponse` và `CreateOrderRequest` là kiểu của ứng dụng trong ví dụ. Spring đọc metadata ở class và method để biết:

- Controller xử lý các URL bắt đầu bằng `/api/orders`.
- `GET /api/orders/{orderId}` được ánh xạ tới `get`.
- `POST /api/orders` nhận nội dung JSON và được ánh xạ tới `create`.
- Path segment `orderId` được chuyển thành `UUID`.
- Body JSON được chuyển thành `CreateOrderRequest`.
- Kết quả tạo mới được trả với HTTP 201 và header `Location`.

Người viết không cần tự đọc chuỗi URL, parse JSON hay tạo response HTTP bằng tay. Framework thực hiện các công việc hạ tầng theo metadata và các extension đã đăng ký.

## 2. `@RequestMapping` mô tả điều kiện chọn handler

`@RequestMapping` là annotation tổng quát để mô tả điều kiện ánh xạ request. Có thể dùng ở cấp class, cấp method hoặc kết hợp cả hai.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @RequestMapping(
        path = "/search",
        method = RequestMethod.GET,
        params = "status",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    List<OrderSummary> search(@RequestParam OrderStatus status) {
        // Chuyển yêu cầu tìm kiếm cho application service
        return orderQueryService.search(status);
    }
}
```

Mapping ở cấp class cung cấp phần đường dẫn chung; mapping ở method bổ sung phần còn lại và các điều kiện riêng. Trong ví dụ, endpoint yêu cầu `GET /api/orders/search`, có query parameter `status` và response phù hợp JSON.

Các thuộc tính thường dùng của `@RequestMapping`:

| Thuộc tính | Vai trò |
|---|---|
| `path` hoặc `value` | Mẫu đường dẫn URL |
| `method` | HTTP method như GET, POST, PUT, PATCH, DELETE |
| `params` | Điều kiện dựa trên query parameter |
| `headers` | Điều kiện dựa trên HTTP header |
| `consumes` | Media type mà handler chấp nhận ở request body |
| `produces` | Media type mà handler có thể tạo ra |
| `name` | Tên định danh mapping, hữu ích cho công cụ và truy vết |

`value` là alias của `path` trong annotation. Có thể khai báo nhiều path hoặc nhiều giá trị điều kiện nếu use case cần, nhưng mapping nên đủ rõ để không tạo ra nhiều handler cùng phù hợp với một request.

## 3. Các annotation rút gọn theo HTTP method

Spring cung cấp các composed annotation để biểu đạt ý định rõ hơn:

| Annotation | Điều kiện method tương ứng |
|---|---|
| `@GetMapping` | GET |
| `@PostMapping` | POST |
| `@PutMapping` | PUT |
| `@PatchMapping` | PATCH |
| `@DeleteMapping` | DELETE |

Ví dụ:

```java
@GetMapping("/{id}")
OrderResponse get(@PathVariable UUID id) { ... }

@PutMapping("/{id}")
OrderResponse replace(
        @PathVariable UUID id,
        @Valid @RequestBody ReplaceOrderRequest request) { ... }

@PatchMapping("/{id}/status")
OrderResponse changeStatus(
        @PathVariable UUID id,
        @Valid @RequestBody ChangeOrderStatusRequest request) { ... }

@DeleteMapping("/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) { ... }
```

Các annotation này là dạng chuyên biệt của `@RequestMapping`, giúp tránh phải viết `method = RequestMethod.GET` lặp lại. Mỗi method nên dùng một mapping annotation rõ ràng; không nên chồng nhiều annotation mapping khác nhau trên cùng một method với kỳ vọng chúng được cộng dồn.

## 4. Path, query parameter và header là các phần khác nhau của request

HTTP request chứa nhiều vùng dữ liệu. Spring cung cấp annotation riêng để bind chúng vào tham số Java.

### Path variable

Path variable là một phần của đường dẫn, thường dùng để xác định tài nguyên:

```java
@GetMapping("/{orderId}")
OrderResponse get(@PathVariable UUID orderId) {
    return orders.get(orderId);
}
```

Với request `GET /api/orders/2f1a...`, Spring lấy đoạn path tương ứng và chuyển đổi thành `UUID`. Tên biến Java có thể được dùng làm tên path variable khi metadata tên tham số được lưu phù hợp; cách rõ ràng và bền vững hơn là chỉ định tên tường minh khi cần:

```java
@GetMapping("/{orderId}")
OrderResponse get(@PathVariable("orderId") UUID id) {
    return orders.get(id);
}
```

### Query parameter

Query parameter thường mô tả bộ lọc, phân trang hoặc tùy chọn:

```java
@GetMapping
Page<OrderSummary> list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        @RequestParam(required = false) OrderStatus status) {
    return orders.list(page, size, status);
}
```

`defaultValue` được dùng khi parameter không có hoặc rỗng theo semantics của Spring; khi có default, parameter được xem là không bắt buộc. Với tham số tùy chọn, dùng wrapper hoặc kiểu biểu diễn nullable thay vì primitive nếu cần phân biệt không có giá trị với giá trị mặc định.

### Request header

Header có thể mang thông tin định dạng, tracing hoặc metadata giao thức:

```java
@GetMapping("/{id}")
OrderResponse get(
        @PathVariable UUID id,
        @RequestHeader(name = "X-Request-Source", required = false)
        String source) {
    return orders.get(id, source);
}
```

Không nên dùng header tùy chỉnh để thay thế cơ chế xác thực hoặc phân quyền. Danh tính và quyền thường được thiết lập bởi Spring Security hoặc một lớp bảo mật tương đương trước khi controller xử lý request.

## 5. `consumes` và `produces` điều khiển media type

`consumes` mô tả media type của request body mà handler chấp nhận. `produces` mô tả media type của response mà handler có thể tạo ra.

```java
@PostMapping(
    path = "/imports",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
ImportResult importFile(@RequestPart("file") MultipartFile file) {
    return importService.importFile(file);
}
```

Ở đây, request cần gửi dữ liệu multipart form; response được mô tả là JSON. Nếu request gửi media type không được mapping chấp nhận, Spring có thể trả lỗi 415 Unsupported Media Type. Nếu client yêu cầu response qua `Accept` header nhưng handler không thể tạo media type phù hợp, quá trình content negotiation có thể dẫn tới 406 Not Acceptable.

Không nên dùng `headers = "Content-Type=..."` thay cho `consumes` trong các trường hợp thông thường. `consumes` và `produces` diễn đạt đúng ý nghĩa media type, đồng thời tích hợp với cơ chế content negotiation của Spring.

## 6. Điều kiện mapping theo params và headers

Một path và HTTP method có thể có nhiều cách xử lý theo điều kiện request:

```java
@GetMapping(path = "/reports", params = "format=summary")
ReportSummary summary() {
    return reportService.summary();
}

@GetMapping(path = "/reports", params = "format=detail")
ReportDetail detail() {
    return reportService.detail();
}
```

Spring chọn handler dựa trên path, method và các điều kiện mapping. Cú pháp `params` có thể biểu đạt sự hiện diện, vắng mặt hoặc giá trị của query parameter. `headers` có thể biểu đạt điều kiện tương tự trên header.

Nếu nhiều mapping cùng phù hợp, Spring áp dụng quy tắc so sánh độ cụ thể của mapping. Nếu không thể xác định một handler tốt nhất hoặc hai mapping xung đột, ứng dụng có thể gặp lỗi ambiguous mapping khi khởi tạo hoặc khi xử lý tùy tình huống. Không nên dựa vào thứ tự khai báo method trong file để chọn handler.

## 7. Binding request body bằng `@RequestBody`

`@RequestBody` yêu cầu Spring đọc body và chuyển đổi nó thành kiểu Java. Việc chuyển đổi thường được thực hiện bởi `HttpMessageConverter` tương ứng với media type và kiểu đích.

```java
public record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderLineRequest> lines,
    @NotBlank String currency
) {}

public record CreateOrderLineRequest(
    @NotBlank String productCode,
    @Positive int quantity
) {}

@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    OrderResponse created = orderService.create(request);
    return ResponseEntity.status(HttpStatus.CREATED).body(created);
}
```

Quá trình có thể gồm đọc body, chọn converter, parse JSON, tạo object và chạy Bean Validation khi có `@Valid` cùng provider phù hợp. Nếu JSON sai cú pháp hoặc không chuyển được kiểu, lỗi xảy ra trước khi method controller được gọi. Nếu object được tạo nhưng vi phạm constraint, Spring có thể trả lỗi validation theo cơ chế exception handling đã cấu hình.

`@RequestBody` không có nghĩa request body luôn là JSON. Converter có thể hỗ trợ nhiều định dạng như JSON, XML hoặc text tùy dependency và cấu hình. Mapping `consumes` giúp giới hạn định dạng được chấp nhận.

## 8. `@ModelAttribute` và data binding

`@ModelAttribute` thường dùng để bind query parameter, form field hoặc dữ liệu request phù hợp vào một object. Nó cũng có thể tham gia model của Spring MVC khi render view.

```java
public class OrderSearchForm {
    private String customer;
    private OrderStatus status;
    private Integer page;

    // getters/setters
}

@GetMapping("/search")
List<OrderSummary> search(@ModelAttribute OrderSearchForm form) {
    return orderService.search(form);
}
```

Data binding thuận tiện nhưng cần kiểm soát field được phép bind. Không nên bind trực tiếp request vào JPA entity hoặc domain aggregate có nhiều thuộc tính nhạy cảm. Một request có thể cố gửi thêm field không được dự định cho phép sửa, dẫn tới mass assignment nếu ứng dụng cập nhật object quá rộng.

Nên dùng request DTO riêng cho từng use case, validation phù hợp và allowlist field khi cần. `@InitBinder` có thể cấu hình `WebDataBinder` cho controller, nhưng DTO hẹp và tường minh thường là ranh giới dễ kiểm soát hơn.

## 9. `@PathVariable`, `@RequestParam`, `@RequestHeader` và các resolver

Spring MVC không chỉ đọc annotation bằng reflection rồi tự gọi getter. Framework có cơ chế argument resolution để chuyển request thành tham số method.

Một số annotation thường gặp:

| Annotation | Nguồn dữ liệu |
|---|---|
| `@PathVariable` | Biến nằm trong URL path |
| `@RequestParam` | Query parameter hoặc form parameter |
| `@RequestHeader` | HTTP header |
| `@CookieValue` | Cookie |
| `@RequestBody` | Body được đọc qua message converter |
| `@RequestPart` | Một phần của multipart request |
| `@ModelAttribute` | Data binding vào object hoặc model attribute |
| `@AuthenticationPrincipal` | Principal do Spring Security cung cấp, nếu tích hợp tương ứng |

Các resolver chuẩn xử lý nhiều kiểu tham số. Ứng dụng hoặc thư viện có thể bổ sung `HandlerMethodArgumentResolver` tùy chỉnh để đưa một kiểu ngữ cảnh vào controller. Resolver tùy chỉnh cần có semantics rõ, tránh che giấu việc truy cập dữ liệu hoặc gọi dịch vụ bên ngoài trong bước bind tham số.

## 10. Chuyển đổi kiểu và lỗi binding

Khi path hoặc query parameter được bind vào kiểu Java, Spring có thể dùng `ConversionService`, formatter hoặc converter đã đăng ký. Ví dụ chuỗi `2026-12-09` có thể được chuyển thành `LocalDate`; chuỗi UUID có thể chuyển thành `UUID`.

```java
@GetMapping("/by-date")
List<OrderSummary> byDate(@RequestParam LocalDate date) {
    return orderService.findCreatedOn(date);
}
```

Nếu giá trị không hợp lệ, chẳng hạn `date=tomorrow-ish`, Spring không thể bind tham số và method có thể không được gọi. Đây là lỗi đầu vào/binding, khác với trường hợp ngày hợp lệ về kiểu nhưng không thỏa quy tắc nghiệp vụ.

Ứng dụng có thể đăng ký converter/formatter cho kiểu miền riêng, nhưng nên tránh tạo chuyển đổi mơ hồ hoặc quá rộng. Việc chuyển đổi chuỗi `status=PAID` thành enum là hợp lý; việc tự động chuyển một mã khách hàng thành entity bằng cách truy vấn database trong converter thường làm ranh giới binding và nghiệp vụ khó kiểm soát.

## 11. `@RestController`, `@ResponseBody` và response conversion

`@RestController` là composed annotation kết hợp `@Controller` và `@ResponseBody`. Giá trị trả về của method thường được ghi vào response body thông qua `HttpMessageConverter`, thay vì được xem là tên view.

```java
@RestController
class HealthController {
    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "UP");
    }
}
```

Nếu dùng `@Controller` thông thường, method trả về `String` có thể được hiểu là tên view trừ khi có `@ResponseBody` hoặc cấu hình tương ứng. Vì vậy, cần chọn đúng stereotype theo kiểu ứng dụng.

Với API REST, kiểu trả về nên thể hiện response contract. Có thể trả DTO, `ResponseEntity<T>` khi cần kiểm soát status/header hoặc `ProblemDetail` trong các phiên bản Spring hỗ trợ kiểu này.

## 12. `ResponseEntity` mô tả status, header và body

Một response HTTP không chỉ có body. `ResponseEntity` cho phép khai báo đầy đủ status, header và nội dung:

```java
@GetMapping("/{id}")
ResponseEntity<OrderResponse> get(@PathVariable UUID id) {
    OrderResponse order = orderService.find(id);
    return ResponseEntity.ok()
        .header("X-Resource-Version", order.version().toString())
        .body(order);
}

@DeleteMapping("/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) {
    orderService.delete(id);
    return ResponseEntity.noContent().build();
}
```

Response mapping nên phản ánh semantics HTTP: 200 cho thành công có nội dung, 201 khi tạo resource, 204 khi thành công không có body, 400 cho request sai, 404 khi không tìm thấy tài nguyên và các status khác theo hợp đồng API.

Không nên dùng status code chỉ để phản ánh exception class nội bộ. Hãy thiết kế response contract theo ý nghĩa đối với client và giữ nhất quán giữa các endpoint.

## 13. Từ request đến controller: vai trò của DispatcherServlet

Trong Spring Web MVC, `DispatcherServlet` là front controller nhận request và điều phối tới thành phần xử lý phù hợp. Một luồng khái quát:

```text
HTTP Request
    |
    v
Servlet Filter Chain
    |   (ví dụ: Spring Security, logging, CORS)
    v
DispatcherServlet
    |
    v
HandlerMapping
    |   chọn handler theo mapping metadata
    v
HandlerAdapter
    |   chuẩn bị arguments và gọi method
    v
Argument Resolvers / Data Binding
    |
    v
HttpMessageConverter / Validation
    |
    v
Controller Method
    |
    v
Application Service / Domain Logic
    |
    v
Return Value Handler / Message Converter
    |
    v
HTTP Response
```

Sơ đồ là mô hình khái quát; thứ tự chi tiết giữa resolver, binder, converter, validation và interceptor phụ thuộc loại tham số cùng cấu hình. Security filter chain thường chạy trước `DispatcherServlet`, nên xác thực/phân quyền không nên được xem là trách nhiệm của mapping annotation.

Các thành phần chính:

- `HandlerMapping` tìm handler phù hợp với request dựa trên metadata đã đăng ký.
- `HandlerAdapter` biết cách gọi loại handler tương ứng, ví dụ controller method.
- Argument resolver và binder chuẩn bị tham số method.
- `HttpMessageConverter` đọc body hoặc ghi response body theo media type.
- Return value handler diễn giải kết quả method, chẳng hạn response body, `ResponseEntity` hoặc view name.
- Exception resolver xử lý exception phát sinh trong quá trình dispatch.

Việc tách các vai trò này giúp framework mở rộng được cách định tuyến, bind kiểu đặc biệt và chuyển đổi dữ liệu mà controller không cần tự triển khai toàn bộ giao thức HTTP.

## 14. Mapping metadata không phải logic nghiệp vụ

Một mapping annotation có thể quyết định method nào nhận request, nhưng không nên chứa hoặc thay thế quy tắc nghiệp vụ.

Controller nên tập trung vào:

- Nhận dữ liệu đã được bind.
- Kiểm tra hợp đồng đầu vào ở boundary.
- Chuyển request thành command/query phù hợp.
- Gọi application service.
- Chuyển kết quả thành HTTP response.

Application service điều phối use case: transaction boundary, authorization theo ngữ cảnh nghiệp vụ, gọi domain model và repository. Domain layer giữ invariant và quy tắc cốt lõi.

Ví dụ:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final PlaceOrderService placeOrder;

    OrderController(PlaceOrderService placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request) {
        OrderResult result = placeOrder.handle(
            new PlaceOrderCommand(request.customerId(), request.lines()));

        URI location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location)
            .body(OrderResponse.from(result));
    }
}
```

Controller không tự tính tồn kho, khóa sản phẩm, tính thuế hoặc điều phối thanh toán. Những việc đó thuộc use case và domain/service phù hợp. Nhờ vậy, logic nghiệp vụ có thể được gọi từ HTTP, message consumer, scheduled job hoặc CLI mà không phải phụ thuộc Spring MVC.

## 15. DTO là ranh giới giữa giao thức và domain model

Không nên mặc định dùng cùng một class cho JSON request, entity database và domain aggregate. Các lớp này có vòng đời và mục đích khác nhau.

| Kiểu | Mục đích |
|---|---|
| Request DTO | Biểu diễn dữ liệu client được phép gửi |
| Response DTO | Biểu diễn dữ liệu API công bố |
| Domain model | Giữ invariant và hành vi nghiệp vụ |
| Persistence entity | Ánh xạ trạng thái lưu trữ theo ORM hoặc persistence layer |

Nếu bind trực tiếp request vào entity, client có thể cố gửi field nội bộ như `approved`, `ownerId`, `createdAt` hoặc trạng thái thanh toán. Một DTO riêng giới hạn rõ dữ liệu được phép nhận và tránh vô tình công bố cấu trúc lưu trữ ra API.

Mapping giữa DTO và command/domain model nên tường minh. Khi hợp đồng API đổi, domain model không nhất thiết phải đổi theo; khi schema database đổi, response contract cũng không nhất thiết phải đổi.

## 16. Validation và xử lý lỗi đầu vào

Spring MVC có thể tích hợp Bean Validation khi tham số được đánh dấu `@Valid` hoặc cơ chế tương ứng. Ví dụ:

```java
public record CreateCustomerRequest(
    @NotBlank String name,
    @Email @NotBlank String email,
    @PositiveOrZero int age
) {}

@PostMapping("/customers")
CustomerResponse create(
        @Valid @RequestBody CreateCustomerRequest request) {
    return customerService.create(request);
}
```

Nếu validation thất bại, controller method có thể không được gọi và framework ném exception validation tương ứng. Ứng dụng cần ánh xạ lỗi thành response nhất quán, ví dụ field nào sai và mã lỗi nào được trả về.

Validation ở boundary chỉ kiểm tra điều kiện có thể xác nhận từ request. Các điều kiện phụ thuộc dữ liệu hiện tại như “khách hàng còn hạn mức không?” hoặc “sản phẩm còn tồn kho không?” cần được kiểm tra trong use case/domain với transaction và concurrency control phù hợp.

## 17. Xử lý exception bằng `@ExceptionHandler` và `@ControllerAdvice`

Không nên lặp lại cùng một khối `try/catch` ở mọi controller method. Spring MVC hỗ trợ khai báo exception handler tại controller hoặc dùng `@ControllerAdvice` cho phạm vi rộng hơn.

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "Không tìm thấy đơn hàng được yêu cầu");
        problem.setTitle("Order not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

`ProblemDetail` là kiểu response theo Problem Details được hỗ trợ trong các phiên bản Spring Framework hiện đại. Với phiên bản cũ hơn hoặc API có format riêng, có thể dùng DTO lỗi của ứng dụng. Điều quan trọng là response không làm lộ stack trace, SQL, secret hoặc chi tiết nội bộ.

Exception handler nên ánh xạ exception nghiệp vụ đã được xác định sang semantics HTTP. Không nên bắt mọi `Exception` rồi trả 200 hoặc một lỗi chung mà không log/quan sát đúng cách.

## 18. Mapping annotation không thay thế bảo mật

`@GetMapping`, `@PostMapping` hay `@RequestMapping` chỉ định tuyến request. Chúng không tự xác thực danh tính, kiểm tra quyền sở hữu resource hoặc bảo vệ CSRF.

Trong ứng dụng Spring Security, filter chain thường xử lý xác thực, authorization ở URL hoặc method security trước/trong luồng gọi controller. Use case vẫn có thể cần kiểm tra quyền theo tài nguyên: người dùng được phép xem đơn hàng cụ thể này hay không?

Ví dụ, biết UUID của đơn hàng không có nghĩa người dùng được phép truy cập nó. Controller có thể nhận principal đã xác thực, nhưng application service/domain policy cần bảo đảm quyền phù hợp với khách hàng và đơn hàng.

Không nên coi việc ẩn một endpoint khỏi tài liệu OpenAPI hoặc không hiển thị nút trên UI là cơ chế bảo mật. Mọi request phải được kiểm tra ở server.

## 19. CORS, content negotiation và các lớp giao thức

Một số hành vi HTTP diễn ra ngoài mapping cơ bản:

- CORS quyết định browser origin nào được phép gọi tài nguyên; có thể được xử lý bởi Spring Security, MVC configuration hoặc proxy.
- Content negotiation dùng `Accept`, `produces` và message converter để chọn định dạng response.
- `consumes` kiểm tra media type của request body.
- HTTP method và path mapping quyết định handler phù hợp.
- Filter có thể thêm tracing ID, logging hoặc xác thực trước khi controller được gọi.

Các lớp này phối hợp nhưng không nên gộp thành logic trong controller. Hãy cấu hình CORS và security ở đúng lớp; mapping chỉ mô tả route và điều kiện request mà handler hỗ trợ.

## 20. OpenAPI và tài liệu endpoint

Annotation Spring MVC cung cấp metadata đủ để framework định tuyến, nhưng không phải mọi metadata đều mô tả đầy đủ hợp đồng API cho client. Các công cụ OpenAPI có thể đọc mapping cùng annotation bổ sung hoặc cấu hình để sinh tài liệu endpoint.

Ví dụ, tài liệu API cần biết:

- Path, method và path/query parameters.
- Request body schema và media type.
- Response status, headers và schema.
- Các lỗi có thể xảy ra.
- Yêu cầu authentication/authorization.
- Ý nghĩa nghiệp vụ và ví dụ payload.

Không nên giả định `@RequestMapping` tự mô tả đầy đủ mọi nội dung trên. Có thể cần OpenAPI annotation, schema từ DTO, cấu hình security và mô tả bổ sung. Tài liệu sinh ra nên được kiểm tra để tránh lệch so với hành vi thực tế.

## 21. Kiểm thử mapping và ranh giới xử lý

Spring MVC hỗ trợ kiểm thử web layer bằng `MockMvc` trong môi trường servlet và các công cụ kiểm thử tương ứng cho stack reactive. Với Spring WebFlux, pipeline và API handler khác MVC; không nên lấy chi tiết `DispatcherServlet` áp cho WebFlux.

Các nhóm kiểm thử hữu ích:

| Loại kiểm thử | Điều cần xác nhận |
|---|---|
| Mapping tests | Path và HTTP method chọn đúng handler |
| Condition tests | Params, headers, consumes và produces hoạt động đúng |
| Binding tests | Path/query/header/body chuyển thành tham số Java đúng kiểu |
| Validation tests | Request sai bị từ chối trước khi gọi use case |
| Response tests | Status, header, media type và body đúng hợp đồng |
| Error mapping tests | Exception được ánh xạ thành response nhất quán |
| Security tests | Request chưa xác thực hoặc không đủ quyền bị chặn |
| Controller unit tests | Controller chuyển request thành command và response đúng |
| Application tests | Use case và domain rule đúng mà không cần HTTP layer |

Ví dụ `MockMvc` rút gọn:

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"lines": [], "currency": "VND"}
            """))
    .andExpect(status().isBadRequest());
```

Test cần cấu hình DTO, validation provider và controller phù hợp. Đừng chỉ kiểm tra method được gọi; hãy kiểm tra response mà client quan sát được và xác nhận use case không chạy khi request vi phạm contract.

## 22. Những lỗi thiết kế thường gặp

- **Đưa toàn bộ nghiệp vụ vào controller:** method trở nên khó tái sử dụng và kiểm thử độc lập.
- **Bind thẳng vào entity:** có nguy cơ mass assignment và rò rỉ cấu trúc persistence.
- **Dùng header để thay thế security:** mapping condition không xác thực hay cấp quyền.
- **Không phân biệt `consumes` và `produces`:** request body và response representation là hai hướng khác nhau.
- **Không khai báo rõ parameter name:** build thiếu metadata tên tham số có thể khiến binding không như mong muốn; chỉ định tên tường minh khi cần ổn định.
- **Mapping mơ hồ:** nhiều method có cùng điều kiện khiến Spring không thể chọn handler duy nhất.
- **Xem annotation là logic tự chạy:** annotation cần framework đọc và thực thi.
- **Xử lý lỗi riêng lẻ ở mọi method:** response lỗi thiếu nhất quán.
- **Dựa vào UI để bảo vệ endpoint:** server vẫn phải xác thực và phân quyền mọi request.
- **Trộn Spring MVC và WebFlux pipeline:** hai stack có mô hình runtime và API khác nhau.

## 23. Cách đọc một controller Spring MVC

Khi tiếp cận controller, hãy lần lượt hỏi:

1. Class-level mapping đặt prefix nào và method mapping bổ sung điều kiện gì?
2. Endpoint hỗ trợ HTTP method nào, path nào và params/headers nào?
3. `consumes` và `produces` giới hạn media type ra sao?
4. Tham số đến từ path, query, header, cookie, body hay model binding?
5. Thành phần nào chuyển đổi chuỗi/body thành kiểu Java?
6. Validation diễn ra trước hay sau khi method được gọi?
7. Controller gọi application service nào và có giữ logic nghiệp vụ trong controller không?
8. Response status, header và body được tạo bằng cách nào?
9. Exception được ánh xạ ở đâu và lỗi có lộ dữ liệu nội bộ không?
10. Security filter chain và authorization theo resource được kiểm tra ở lớp nào?
11. Mapping có thể xung đột hoặc mơ hồ với endpoint khác không?
12. Có test xác nhận hành vi HTTP và use case độc lập không?

Ánh xạ HTTP bằng metadata giúp Spring MVC tách định tuyến, binding và chuyển đổi giao thức khỏi logic xử lý ứng dụng. Annotation mô tả request nào được nhận và dữ liệu nào đi vào method; `DispatcherServlet`, `HandlerMapping`, argument resolver và message converter thực hiện phần điều phối. Controller nên giữ vai trò adapter mỏng giữa HTTP và application service, còn domain layer bảo vệ invariant. Khi phân định rõ các trách nhiệm này, endpoint dễ kiểm thử, hợp đồng API dễ quan sát và logic nghiệp vụ có thể được tái sử dụng ngoài HTTP.
