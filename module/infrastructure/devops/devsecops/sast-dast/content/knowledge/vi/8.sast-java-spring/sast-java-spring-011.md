# Phát hiện rò rỉ thông tin qua log, thông báo lỗi và phản hồi API

## 1. Một ứng dụng Spring có thể làm lộ dữ liệu mà không bị tấn công trực tiếp

Giả sử một API Java/Spring xác thực người dùng. Khi đăng nhập thất bại, ứng dụng ghi toàn bộ đối tượng yêu cầu vào log để hỗ trợ điều tra. Một exception từ tầng database lại được trả nguyên văn cho client. Ở endpoint khác, controller trả về một thực thể chứa cả `passwordHash` và `resetToken`. Cả ba tình huống đều có thể làm lộ thông tin, dù các endpoint không có SQL injection hay XSS.

Ba con đường rò rỉ phổ biến là:

1. **Log và telemetry:** dữ liệu đi vào tệp log, stdout, log aggregator, hệ thống APM hoặc nền tảng giám sát.
2. **Thông báo lỗi:** exception message, stack trace, tên class, câu SQL, đường dẫn nội bộ hoặc chi tiết xác thực được đưa ra client.
3. **Phản hồi API:** bộ tuần tự hóa JSON trả nhiều trường hơn mức người gọi được phép thấy, kể cả trường thuộc entity hoặc DTO nội bộ.

Bài này thuộc chương **SAST Java và Spring** của module **DEVSECOPS_SAST_DAST**. Mục tiêu tổng thể của module là phân biệt phân tích bảo mật tĩnh **SAST** với kiểm thử động **DAST**, chọn kỹ thuật phù hợp, xác minh cảnh báo và xử lý false positive, rồi tích hợp các công cụ như **Semgrep, CodeQL và OWASP ZAP** trong CI/CD. Với bài học này, SAST được dùng để tìm những đường dữ liệu có nguy cơ rò rỉ trong mã Java; DAST và bài kiểm thử API giúp xác minh hành vi thực tế của bản triển khai.

### Sau bài học, người học có thể

- Liệt kê dữ liệu cần bảo vệ và những **sink** thường gây lộ qua SLF4J/Logback, Spring MVC error handling hoặc Jackson serialization.
- Nhận diện lỗ hổng từ `log.info(...)`, `exception.getMessage()`, `ResponseEntity`, `@RestControllerAdvice`, entity và DTO.
- Phân tích đường đi **nguồn dữ liệu nhạy cảm → biến/hàm → log, lỗi hoặc response**, kể cả khi dữ liệu không trực tiếp đến từ HTTP.
- Viết các phương án sửa ở đúng tầng: log tối thiểu, redaction, xử lý exception tập trung và **response DTO theo allowlist**.
- Giải thích giới hạn của Semgrep/CodeQL, xác minh false positive/false negative và bổ sung kiểm thử bằng MockMvc/ZAP.
- Đưa chính sách phát hiện rò rỉ thông tin vào pull request và CI/CD mà không biến việc kiểm thử thành một nguồn rò rỉ mới.

## 2. Mô hình đe dọa: “thông tin nhạy cảm” là những gì?

Không chỉ có mật khẩu rõ ràng mới là bí mật. Với Java/Spring, cần phân loại ít nhất các nhóm sau:

| Nhóm | Ví dụ | Hậu quả nếu lộ |
|---|---|---|
**Thông tin xác thực** | Mật khẩu, access/refresh token, API key, cookie phiên, mã OTP, reset token | Chiếm phiên, truy cập trái phép, dùng lại bí mật trong hệ thống khác. |
**Bí mật hệ thống** | Khóa ký JWT, database credential, client secret, private key | Ảnh hưởng rộng tới dịch vụ/hạ tầng. |
**Dữ liệu cá nhân (PII)** | Email, số điện thoại, địa chỉ, định danh khách hàng, thông tin sức khỏe | Vi phạm quyền riêng tư, tiết lộ danh tính hoặc thông tin cá nhân. |
**Dữ liệu nội bộ** | Tên máy chủ, URL private, schema DB, đường dẫn file, stack trace, cấu hình | Giúp suy luận cấu trúc hệ thống hoặc hỗ trợ tấn công tiếp theo. |
**Dữ liệu nghiệp vụ có giới hạn quyền** | Số dư, lệnh thanh toán, chiết khấu nội bộ, trạng thái phê duyệt, dữ liệu tenant khác | Truy cập ngoài phạm vi được cấp phép, gian lận hoặc mất tính riêng tư. |
**Giá trị dẫn xuất nhạy cảm** | Hash mật khẩu, token đã được lưu ở DB, dữ liệu giải mã tạm thời | Có thể vẫn được khai thác hoặc mang nghĩa riêng tư; không tự an toàn vì đã biến đổi. |

**Mức nhạy cảm phụ thuộc ngữ cảnh.** Một mã đơn hàng công khai có thể không cần giấu, nhưng mã đơn hàng gắn với danh tính khách hàng trong log chia sẻ rộng có thể cần được kiểm soát. Dù một giá trị đã được băm, mã hóa hoặc che một phần, vẫn phải xét khả năng tái nhận diện và chính sách lưu trữ.

### 2.1. Nguồn dữ liệu nhạy cảm không giống nguồn taint “input không tin cậy”

Một rule tìm SQL injection thường coi input do user gửi là **source**. Nhưng rule tìm **rò rỉ thông tin** còn phải coi dữ liệu nội bộ có độ nhạy cao là source, chẳng hạn:

- `LoginRequest.password()`, `Authorization` header hoặc session cookie.
- `UserEntity.getPasswordHash()`, `getResetToken()` từ database.
- Giá trị lấy từ secret manager hoặc biến môi trường.
- Exception message chứa connection string hoặc câu SQL có dữ liệu thật.
- Response từ service nội bộ chứa dữ liệu người dùng hoặc chi tiết xác thực.

Không thể chỉ dùng quy tắc “đầu vào người dùng đi đến sink nguy hiểm” để phát hiện mọi rò rỉ. Nhiều dữ liệu cần bảo vệ **được tạo ở server**, lấy từ DB hoặc hệ thống xác thực.

### 2.2. Ba điểm thoát dữ liệu cần theo dõi

```mermaid
flowchart LR
    A["Nguồn nhạy cảm: request, DB, secret, exception"] --> B["Java/Spring xử lý dữ liệu"]
    B --> L["SLF4J / stdout / APM / log"]
    B --> E["Exception handler / error JSON"]
    B --> R["Controller return / Jackson JSON"]
    L --> LS["Kho log và người có quyền đọc"]
    E --> C["HTTP client"]
    R --> C
```

Một biến có thể xuất hiện **ở nhiều sink**. Ví dụ controller vừa log đối tượng đăng nhập, vừa trả lại token trong response không đúng đối tượng; việc sửa log không tự xử lý rò rỉ qua response.

## 3. Rò rỉ qua log trong Spring Boot

Ứng dụng Spring thường sử dụng **SLF4J** làm logging facade; Logback hoặc một backend khác xử lý việc ghi log. Dòng log có thể được đẩy lên stdout của container, hệ thống tập trung, APM hoặc công cụ giám sát của bên thứ ba. Những nơi này có **quyền truy cập và thời hạn lưu riêng** với database ứng dụng.

### 3.1. Lỗi phổ biến: log nguyên đối tượng chứa bí mật

Ví dụ **cố ý không an toàn**, chỉ minh họa đoạn controller:

```java
// Ví dụ Spring MVC/Java: không sao chép cách logging này vào ứng dụng thật.
record LoginRequest(String username, String password) {}

@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest body) {
    log.info("Login attempt: {}", body);
    return ResponseEntity.ok(authService.authenticate(body));
}
```

`record` của Java sinh `toString()` từ các thành phần record, bao gồm `password` nếu không có thiết kế bảo vệ khác. Vì vậy lời gọi `log.info("... {}", body)` có thể ghi cả mật khẩu. Với DTO sử dụng Lombok `@Data`/`@ToString` hoặc `toString()` tự viết, cần xem **kết quả biểu diễn đối tượng thực tế** chứ không suy ra từ tên lớp.

Cách an toàn hơn:

```java
@PostMapping("/api/login")
public ResponseEntity<?> login(@RequestBody LoginRequest body) {
    AuthenticationResult result = authService.authenticate(body);

    // Ghi sự kiện tối thiểu, không ghi request DTO hoặc token.
    log.info("login outcome=success");
    return ResponseEntity.ok(result.toPublicResponse());
}
```

Đây là ví dụ sử dụng các type/service giả định, **không phải một controller hoàn chỉnh có thể chạy độc lập**. Ứng dụng thực cần định nghĩa `AuthenticationResult`, response công khai, chính sách trả token và quản lý lỗi đăng nhập. Khi cần xác định tài khoản để điều tra, phải dùng mã định danh nội bộ được phép ghi log hoặc giá trị đã được bảo vệ theo chính sách; không tùy tiện log username/email.

### 3.2. Lỗi phổ biến: ghi header và body HTTP

```java
String authorization = request.getHeader("Authorization");
log.debug("Authorization header: {}", authorization); // Không an toàn.

log.info("Request cookies: {}", Arrays.toString(request.getCookies()));
// Có nguy cơ làm lộ session cookie.
```

Những thành phần trung gian như filter, interceptor, HTTP client logging, request/response logging middleware và APM auto-instrumentation cũng có thể ghi:

- Header `Authorization`, `Cookie`, `Set-Cookie`, API key tùy biến.
- Body đăng nhập, đổi mật khẩu, thanh toán, hồ sơ cá nhân.
- Query string chứa token hoặc thông tin người dùng.
- Response body của endpoint trả dữ liệu nhạy cảm.
- URL nội bộ, cơ sở dữ liệu, lỗi chi tiết hoặc thông tin trao đổi với bên thứ ba.

**Giảm log level từ DEBUG xuống INFO không phải biện pháp bảo vệ dữ liệu đáng tin cậy.** Mức log có thể đổi khi khắc phục sự cố, cấu hình có thể khác ở từng môi trường và APM vẫn có thể thu thập ngoài luồng SLF4J.

### 3.3. Lỗi phổ biến: exception bị ghi nguyên nội dung

```java
try {
    paymentService.process(requestData);
} catch (RuntimeException ex) {
    log.error("Payment failed: {}", ex.getMessage(), ex);
    throw ex;
}
```

Lệnh này có thể ghi **exception message và stack trace**, trong khi message đôi lúc chứa câu SQL, giá trị input, thông tin kết nối hoặc payload từ hệ thống phụ thuộc. Không thể mặc định mọi exception đều chỉ chứa thông tin vô hại.

Một chiến lược thận trọng:

```java
try {
    paymentService.process(requestData);
} catch (RuntimeException ex) {
    String errorId = UUID.randomUUID().toString();
    log.error("payment_failed errorId={} type={}",
              errorId, ex.getClass().getSimpleName());
    throw new PaymentOperationException(errorId, ex);
}
```

Ví dụ này chỉ cho thấy **log có allowlist trường**; `PaymentOperationException` là lớp giả định. Nếu cần stack trace cho chẩn đoán, phải có chính sách lưu trữ hạn chế, redaction đã kiểm chứng và người có quyền truy cập. Việc bọc exception không tự loại dữ liệu nhạy cảm khỏi mọi nơi exception có thể được ghi tiếp.

### 3.4. Tránh nhầm logging có cấu trúc với logging an toàn

Structured logging làm log dễ truy vấn nhưng vẫn có thể làm lộ bí mật:

```json
{
  "event": "login_attempt",
  "outcome": "failure",
  "authorization": "Bearer <sensitive-value>",
  "password": "<sensitive-value>"
}
```

Đoạn trên **cố ý minh họa cấu trúc sai**, không phải mẫu cần lưu. Hãy dùng cấu trúc theo **allowlist**:

```json
{
  "event": "login_attempt",
  "outcome": "failure",
  "service": "identity-api",
  "requestId": "req-1042"
}
```

Các mã request nên được tạo/chuẩn hóa bởi tầng đáng tin, không trở thành bí mật thay thế; chúng chỉ giúp ghép sự kiện. `MDC`, tracing baggage hoặc các trường context có thể mang theo giá trị request: cần kiểm soát trường nào được đưa vào, ai được quyền truy cập và thời hạn giữ.

## 4. Rò rỉ thông tin qua thông báo lỗi và stack trace

Một lỗi kỹ thuật nội bộ không nhất thiết phải được phản ánh nguyên văn ra bên ngoài. Thông báo như tên bảng SQL, class Java, đường dẫn file hoặc tên host nội bộ có thể hữu ích cho người phát triển nhưng không phù hợp với người gọi API.

### 4.1. Phản hồi không an toàn từ exception

```java
@GetMapping("/api/orders/{id}")
public ResponseEntity<?> getOrder(@PathVariable long id) {
    try {
        return ResponseEntity.ok(orderService.findOrder(id));
    } catch (Exception ex) {
        return ResponseEntity.status(500)
            .body(Map.of("error", ex.getMessage()));
    }
}
```

Nếu `ex.getMessage()` chứa tên database, query có dữ liệu thật, stack trace rút gọn hoặc thông tin hệ thống, client có thể nhận được thông tin nội bộ. Việc trả **500** không làm nội dung an toàn hơn.

Những mẫu khác cần review:

| Mẫu code/cấu hình | Vấn đề có thể xảy ra |
|---|---|
`ResponseEntity.status(...).body(ex.toString())` | Trả loại exception và message ra client. |
`Map.of("exception", ex.getClass().getName())` | Tiết lộ tên class/package nội bộ. |
`ex.printStackTrace(...)` vào response stream | Đẩy stack trace ra client. |
`ProblemDetail.setDetail(ex.getMessage())` | Vẫn lộ message dù dùng định dạng lỗi chuẩn. |
Controller trả nguyên object lỗi của thư viện | Có thể chứa stack, query, path và dữ liệu phụ thuộc. |
Error handler trả lỗi validate thô | Có thể tiết lộ giá trị input, cấu trúc model hoặc trường nội bộ. |

### 4.2. Dùng `@RestControllerAdvice` và `ProblemDetail` có kiểm soát

Với **Spring Framework 6 / Spring Boot 3**, `ProblemDetail` là một cách biểu diễn lỗi HTTP. Ví dụ handler sau cố ý giữ thông tin trả ra ngắn và không tiết lộ exception message:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception ex) {
        String errorId = UUID.randomUUID().toString();

        // Không ghi message/stack không kiểm soát vào log thông thường.
        log.error("unexpected_error errorId={} exceptionType={}",
                  errorId, ex.getClass().getSimpleName());

        ProblemDetail body =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);
        body.setTitle("Không thể xử lý yêu cầu");
        body.setDetail("Hãy thử lại hoặc liên hệ hỗ trợ với mã lỗi.");
        body.setProperty("errorId", errorId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }
}
```

Đoạn minh họa cần các import và hệ thống logging phù hợp, không phải một ứng dụng độc lập. Nó chỉ giải quyết **đường phản hồi từ exception đi qua handler này**; các lỗi từ security filter, container, gateway hoặc `/error` có thể đi theo đường khác và phải được kiểm tra riêng.

Điểm thiết kế:

- **Client nhận mã lỗi ổn định**, status, thông điệp đủ để dùng API và `errorId` để hỗ trợ tra cứu.
- **Không trả `ex.getMessage()` hoặc stack trace** cho lỗi nội bộ chưa được phân loại.
- **Không giả định exception không chứa bí mật** khi đưa vào log; kiểm soát nơi lưu stack trace riêng nếu thật sự cần.
- Các lỗi nghiệp vụ dự kiến có thể trả `400`, `404`, `409` hoặc status thích hợp theo hợp đồng API, nhưng nội dung vẫn phải giới hạn trường và tránh tiết lộ dữ liệu thuộc tài nguyên người khác.

### 4.3. Cấu hình error response của Spring Boot

Ví dụ cấu hình theo những thuộc tính `server.error` thường có trong Spring Boot:

```yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
    include-exception: false
```

Các thuộc tính này giúp **giảm thông tin trong một số response lỗi mặc định do Spring Boot tạo ra**. Chúng **không thay thế** việc sửa controller hoặc `@ExceptionHandler` đang tự trả `ex.getMessage()`, không che lỗi do proxy/WAF hoặc filter tùy biến và không đảm bảo redaction trong log. Cấu hình và hành vi cụ thể phải được đối chiếu với phiên bản Spring Boot đang sử dụng.

Ngoài ra, phân biệt profile development với production: khả năng nhìn thấy stack trace ở trang debug hoặc log phát triển không có nghĩa có thể bật tương tự trên môi trường cho người dùng truy cập.

### 4.4. Lỗi xác thực và nguy cơ liệt kê tài khoản

Hai phản hồi khác nhau như “email này không tồn tại” và “mật khẩu sai” có thể làm lộ **sự tồn tại của tài khoản**. Đây là một dạng lộ thông tin qua semantics của phản hồi, có thể không được SAST rule tìm `getMessage()` phát hiện.

Một chính sách có thể chọn thông điệp chung cho những trường hợp cần tránh liệt kê tài khoản. Tuy nhiên, phải xem yêu cầu UX, tính dễ sử dụng, khả năng chống lạm dụng, rate limit và cơ chế xác minh quyền. Không áp cùng một thông điệp cho mọi loại lỗi nếu làm mất khả năng vận hành của API hợp lệ.

## 5. Rò rỉ thông tin qua phản hồi API và Jackson

Trong Spring MVC, một controller `@RestController` hoặc `@ResponseBody` thường trả object được message converter tuần tự hóa, ví dụ bằng **Jackson** thành JSON. Lỗ hổng có thể xuất hiện khi chọn **sai đối tượng hoặc quá nhiều trường** để trả về.

### 5.1. Trả nguyên mô hình nội bộ

Ví dụ mô hình nội bộ giả định:

```java
public record AccountInternal(
    long id,
    String displayName,
    String email,
    String passwordHash,
    String resetToken,
    boolean internalRiskFlag
) {}

@GetMapping("/api/accounts/{id}")
public AccountInternal getAccount(@PathVariable long id) {
    return accountService.loadAccount(id);
}
```

Với Jackson hỗ trợ Java records và cấu hình thông thường, các thành phần của record có thể được tuần tự hóa ra JSON. Ở ví dụ này, API có nguy cơ trả cả `passwordHash`, `resetToken`, email và cờ rủi ro nội bộ. **Dù người dùng có quyền xem tên hiển thị**, họ chưa chắc được phép xem tất cả các trường này.

Trả nguyên **JPA entity** có getter công khai cũng có thể gây vấn đề tương tự. Quan hệ entity còn có thể kéo theo dữ liệu liên kết hoặc làm phát sinh truy vấn ngoài dự kiến. Không thể dựa vào tên lớp `Entity` hay annotation `@Entity` để tự kết luận JSON có những trường nào: phải kiểm tra getter, annotation, projection và cấu hình serializer thực tế.

### 5.2. Dùng response DTO theo allowlist

Cách ưu tiên là định nghĩa rõ hợp đồng công khai:

```java
public record AccountPublicResponse(
    long id,
    String displayName
) {}

@GetMapping("/api/accounts/{id}")
public AccountPublicResponse getAccount(@PathVariable long id) {
    // findAuthorizedAccount phải thực thi kiểm tra quyền theo tài nguyên.
    AccountInternal account = accountService.findAuthorizedAccount(id);
    return new AccountPublicResponse(
        account.id(),
        account.displayName()
    );
}
```

Controller chỉ trả **hai trường được chọn có chủ đích**. Nếu sau này entity có thêm thuộc tính bí mật, DTO công khai không tự phơi bày trường mới, miễn là mapping không tự động sao chép mọi property.

`@JsonIgnore` có thể hữu ích như **một lớp bảo vệ bổ sung** cho một trường nhất định, nhưng không nên là biện pháp duy nhất khi API trả entity nội bộ: annotation có thể bị thay đổi, áp dụng khác giữa các serializer/view, và dữ liệu vẫn có thể bị lộ qua endpoint khác hoặc log. DTO allowlist và kiểm tra response trong test tạo ranh giới rõ hơn.

### 5.3. Trả “đúng đối tượng” chưa đủ: còn phải đúng quyền

Giả sử `AccountPublicResponse` chỉ chứa `id` và `displayName`. Nếu tài khoản A có thể gọi `GET /api/accounts/{id}` và lấy dữ liệu của B trái chính sách, đó vẫn là **lỗi phân quyền ở mức đối tượng (BOLA/IDOR)**.

Hai câu hỏi độc lập:

1. **Field-level exposure:** đối tượng được trả có các trường vượt quyền không?
2. **Object-level authorization:** người gọi có quyền truy cập tài nguyên được yêu cầu không?

SAST có thể tìm pattern trả entity/field nhạy cảm; kiểm thử API bằng hai tài khoản khác nhau cần xác minh đúng ranh giới sở hữu tại runtime. **Sửa serialization không thay thế kiểm tra quyền**.

### 5.4. Những điểm đặc biệt cần review trong Spring

| Khu vực | Nguy cơ | Gợi ý kiểm soát |
|---|---|---|
`@RestController` trả entity | Getter mới vô tình trở thành field JSON. | Response DTO/projection rõ ràng, test hợp đồng API. |
Jackson `@JsonProperty`, `@JsonView`, mixin | Cấu hình tạo các tập trường khác nhau theo endpoint. | Review theo từng view và serializer thực tế. |
Mapping `BeanUtils.copyProperties` hoặc mapper tự động | Sao chép trường không dự định, nhất là khi dùng mapping chung. | Mapping allowlist và test field công khai. |
Endpoint xuất dữ liệu CSV/PDF/file | Thông tin nhạy cảm ngoài JSON. | Chọn trường, kiểm tra quyền và kiểm soát download. |
GraphQL field resolver | Client có thể yêu cầu trường lẽ ra là nội bộ. | Schema cho phép trường phù hợp và kiểm tra quyền ở resolver. |
Error/validation response | Echo giá trị input, object invalid hoặc chi tiết service. | Response contract không tiết lộ giá trị nhạy cảm. |
Debug endpoint/Actuator | Có thể phơi bày thông tin cấu hình/health quá chi tiết. | Hạn chế exposure, xác thực/phân quyền và network policy. |

Không giả định mọi cấu hình trên luôn gây lộ dữ liệu. Chúng là **điểm cần kiểm tra ngữ cảnh và dữ liệu thực tế**.

## 6. Vì sao SAST có thể phát hiện hoặc bỏ sót những vấn đề này?

**Data-flow/taint analysis** theo dõi cách dữ liệu từ nguồn đi qua biến, hàm, đối tượng rồi đến sink. Nhưng phát hiện rò rỉ thông tin trong Spring có ít nhất **hai dạng phân tích**:

1. **Taint/source–sink:** ví dụ giá trị `request.getHeader("Authorization")` đi qua helper rồi tới `log.info`; hoặc `ex.getMessage()` được đưa vào `ResponseEntity.body`.
2. **Cấu trúc và ngữ nghĩa kiểu dữ liệu:** controller trả lớp chứa `passwordHash`, dùng Jackson serialize entity, hoặc endpoint lộ trường nội bộ dù giá trị lấy từ DB. Nhiều trường hợp cần biết **tên trường, annotation, serializer, return type và hợp đồng API**, không chỉ theo dõi input từ request.

### 6.1. Bản đồ nguồn và sink

| Nguồn | Bước trung gian | Sink cần chú ý | Kết quả cần xác minh |
|---|---|---|---|
`Authorization` header | Hàm helper lấy token, truyền qua biến | `log.debug`, `log.info`, MDC/tracing | Token hoặc một phần token có được ghi và ai đọc được? |
`LoginRequest.password` | DTO `toString()`/record `toString()` | Logging placeholder `{}` | Password có nằm trong log thật không? |
`Exception.getMessage()` | `Map`, `ProblemDetail.setDetail` | `ResponseEntity.body` | Client có nhìn thấy thông tin kỹ thuật/bí mật không? |
`UserEntity.passwordHash` | Getter, mapper, Jackson serialization | JSON API response | Trường có trong response và người gọi có quyền xem không? |
Secret từ config/secret manager | Ghép chuỗi, ghi trường debug | Console, APM hoặc error response | Secret có bị lộ qua môi trường quan sát không? |
SQL query / bind values | ORM logging hoặc data-source proxy | Hệ thống log tập trung | Có bật ghi giá trị bind chứa PII/secret không? |

### 6.2. Những giới hạn đáng chú ý

- Dữ liệu có thể đi **qua nhiều hàm/file** hoặc framework callback; không phải mọi rule đều hỗ trợ liên hàm.
- `toString()` do Java record/Lombok tạo ra, Jackson getter, reflection hoặc serialization tự động có thể không hiện rõ trong mã được quét.
- Exception message được tạo từ thư viện ngoài; source “thông điệp có bí mật” không phải lúc nào được model nhận diện.
- APM, middleware HTTP logging, reverse proxy, WAF hoặc gateway có thể lộ dữ liệu **ngoài vùng mã Java được quét**.
- Quy tắc quá rộng có thể cảnh báo mọi lời gọi logger mà không xác định giá trị nhạy cảm, tạo false positive.
- Quy tắc quá hẹp có thể chỉ nhận `log.info`, bỏ qua `log.debug`, wrapper `auditLogger.write`, metric labels hoặc client logging.

Một kết quả SAST không có finding **chỉ giới hạn trong code, mô hình, ngôn ngữ và cấu hình đã phân tích**; nó không chứng minh toàn hệ thống không rò rỉ thông tin.

## 7. Đọc finding theo đường rò rỉ

Khi nhận cảnh báo từ Semgrep/CodeQL, hãy xác minh theo thứ tự:

1. **Loại dữ liệu:** giá trị thực sự là secret, PII, dữ liệu nội bộ hay chỉ là một giá trị không nhạy cảm có tên tương tự?
2. **Nguồn và quyền kiểm soát:** dữ liệu đến từ HTTP, DB, secret manager, exception hay đối tượng do server sinh?
3. **Propagation:** các phép gán, helper, logging wrapper, `toString()`, serialization có thực sự giữ giá trị nhạy cảm không?
4. **Sink:** log, APM, HTTP body, error handler hay route khác? Có path nào thực thi được không?
5. **Biện pháp bảo vệ:** field allowlist, redaction, kiểm tra quyền, serialization config hoặc thông điệp lỗi cố định có hoạt động thật không?
6. **Ngữ cảnh triển khai:** mức log, profile, filter, endpoint, quyền truy cập kho log, môi trường và thời gian lưu.
7. **Bằng chứng:** có thể tái hiện an toàn bằng dữ liệu giả và kiểm tra output/log đã ẩn secret không?

```mermaid
flowchart TD
    A["Finding SAST"] --> B["Xác định dữ liệu nhạy cảm và nguồn"]
    B --> C["Theo dõi path / serializer / handler"]
    C --> D{"Sink có xuất dữ liệu ra ngoài vùng dự kiến?"}
    D -- "Có" --> E["Xác minh quyền, redaction, cấu hình runtime"]
    D -- "Không / chưa rõ" --> F["Đối chiếu test và model rule"]
    E --> G{"Có vi phạm chính sách bảo mật?"}
    G -- "Có" --> H["Sửa tận nguồn + regression"]
    G -- "Chưa đủ dữ liệu" --> F
    F --> I["Kết luận FP / coverage gap / cần review"]
```

### 7.1. Phân biệt sai dương, bỏ sót và thiếu bằng chứng

| Trường hợp | Cách đánh giá phù hợp |
|---|---|
Rule báo `log.info("requestId={}", id)` nhưng `id` là mã correlation vô hại theo chính sách | **Có thể FP** nếu rule gán nhãn nhạy cảm quá rộng. |
Rule báo `log.info("{}", loginRequest)`, record chứa `password` | **Finding cần xác minh**: `toString()` có xuất password và dòng log có chạy không? |
Không có finding nhưng filter cấu hình log toàn bộ HTTP request body | **Có thể FN hoặc ngoài phạm vi rule**; cần kiểm tra runtime/middleware. |
Code dùng `@JsonIgnore` cho `passwordHash` nhưng vẫn trả `resetToken` | Không thể đóng finding tổng quát “lộ dữ liệu” chỉ vì đã ẩn một trường. |
Log còn ghi token nhưng chỉ team vận hành đọc được | **Vẫn là rủi ro dữ liệu**; kiểm soát truy cập giảm tác động nhưng không tự xóa vấn đề ghi secret. |
Không tái hiện được vì endpoint yêu cầu role khác | **Chưa đủ dữ liệu/thiếu coverage**, không tự coi là FP. |

**Không biến “không nhìn thấy dữ liệu” thành “không có lỗi”** nếu test chưa tới endpoint, chưa kích hoạt nhánh lỗi hoặc chưa có quyền xem đúng kho log.

## 8. Quy tắc Semgrep minh họa cho Java/Spring

Semgrep có thể tìm các mẫu AST và, với rule phù hợp, theo dõi một số luồng dữ liệu. Để bắt đầu, có thể dùng **rule cú pháp hẹp** phát hiện việc đưa trực tiếp `Authorization` header vào lời gọi logger.

Ví dụ cấu hình học tập:

```yaml
rules:
  - id: demo.java-log-authorization-header-direct
    languages: [java]
    severity: WARNING
    message: "Không ghi trực tiếp Authorization header vào log."
    pattern-either:
      - pattern: $LOG.info(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.debug(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.warn(..., $REQUEST.getHeader("Authorization"), ...)
      - pattern: $LOG.error(..., $REQUEST.getHeader("Authorization"), ...)
```

**Ý nghĩa và giới hạn:**

- Rule chỉ tìm các lời gọi có cú pháp tương ứng với `getHeader("Authorization")` **nằm trực tiếp trong tham số logger**.
- Nó không theo được biến trung gian `token = request.getHeader(...)`, wrapper logger, tên header khác, trường hợp chữ hoa/thường hoặc interceptor tự động, trừ khi bổ sung mẫu/model.
- Nó có thể trùng khớp tên method giống logger trong code khác; cần review type/ngữ cảnh và test rule trước khi bật gate.
- `severity: WARNING` là mức của quy tắc, **không tự xác nhận dữ liệu thật đã bị lộ**.

Giả sử nhóm lưu quy tắc vào `rules/java-sensitive-log.yml` ở repository **thực hành** của mình, có thể chạy:

```bash
# File rules/java-sensitive-log.yml chỉ là đường dẫn minh họa.
semgrep scan --config rules/java-sensitive-log.yml src/main/java

semgrep scan --config rules/java-sensitive-log.yml \
  --json --output semgrep-sensitive-log.json src/main/java
```

Không có file `rules/java-sensitive-log.yml` nào được tạo bởi bài học này. Trước khi triển khai, cần chạy validation/test rule với phiên bản Semgrep được pin và dùng codebase đại diện. Đừng mặc định ví dụ chỉ vài pattern này có thể phát hiện mọi đường rò rỉ qua log.

### 8.1. Nên bổ sung những nhóm pattern nào?

| Nhóm | Ví dụ cần thử | Loại phân tích |
|---|---|---|
Log credential trực tiếp | `log.info("{}", req.password())` | Pattern theo getter/field và dữ liệu nhạy cảm. |
Log DTO nguyên object | `log.debug("{}", loginRequest)` | Kiểm tra type, `toString()`, record/Lombok. |
Log header/cookie/body | `request.getHeader("Authorization")`, `getCookies()` | Pattern và taint propagation. |
Exception trả cho client | `body(ex.getMessage())`, `setDetail(ex.getMessage())` | Pattern và data flow. |
Entity/DTO lộ field | Controller trả type có `passwordHash` hoặc `resetToken` | Type/serialization analysis, custom review. |
Wrapper logger nội bộ | `auditLog.write(payload)` | Cần mô hình sink bổ sung. |

Một chính sách SAST hiệu quả thường gồm **nhiều rule chuyên biệt** thay vì một rule gắn nhãn mọi logging là lỗ hổng. Quy tắc càng rộng, chi phí triage càng lớn; quy tắc càng hẹp, khả năng bỏ sót càng cao.

### 8.2. Mô hình taint không thay thế data classification

Nếu muốn theo dõi dữ liệu từ `request.getHeader("Authorization")` qua helper đến `log.info`, có thể nghiên cứu **Semgrep taint mode** và định nghĩa source/sink phù hợp. Nhưng nếu dữ liệu bị lộ là `UserEntity.passwordHash` từ database, rule chỉ biết `request.getHeader` làm source sẽ không tìm thấy.

Một rule taint tốt phải có **đặc tả rõ giá trị nào được xem là nhạy cảm**, đường lan truyền, sink thực và cơ chế bảo vệ. Phép gọi `mask()` có thể làm giảm rủi ro nếu triển khai đúng, nhưng tên hàm không đủ chứng minh đã che mọi loại secret và độ dài/định dạng của chúng.

## 9. CodeQL: kết hợp luồng dữ liệu và mô hình Java

**CodeQL** phân tích mã nguồn được trích xuất thành database và dùng query để truy vấn cấu trúc chương trình cùng luồng dữ liệu. Những query có khả năng path tracking có thể giúp reviewer nhìn thấy các bước từ **nguồn nhạy cảm tới sink**.

Trong Java/Spring, những khả năng quan trọng gồm:

- Theo dõi tham số request qua controller/service/helper tới logger hoặc object trả về.
- Xác định các lệnh xử lý exception và đường dữ liệu đến response.
- Dùng mô hình thư viện/framework để nhận dạng API nhạy cảm.
- Kết hợp query về type/annotation/cấu trúc controller, đặc biệt khi việc trả object tạo exposure thông qua Jackson.

Nhưng **không có bảo đảm một query pack mặc định đã nhận diện mọi secret, DTO hay serialization path của ứng dụng**. Với wrapper nội bộ, serializer custom, thư viện khác hoặc code sinh, cần mở rộng model/query, code review và kiểm thử động.

Ví dụ quy trình CodeQL CLI cho dự án Java có build phù hợp:

```bash
# Chạy ở dự án thực hành có Maven Wrapper và môi trường build đã sẵn sàng.
codeql database create codeql-db-java \
  --language=java --source-root=. \
  --command="./mvnw -DskipTests compile"

codeql database analyze codeql-db-java codeql/java-queries \
  --format=sarif-latest --output=codeql-results.sarif
```

Đây là **lệnh minh họa**. Với Gradle, monorepo, multi-module, Kotlin hoặc bản CodeQL có chế độ build khác, cách tạo database có thể thay đổi. Cần kiểm tra log extraction, module thực sự được build và query pack có chứa quy tắc đúng mục tiêu hay không.

### 9.1. Khi đọc SARIF/CodeQL finding

Ghi:

1. Query ID và mô tả chính xác loại rò rỉ được tìm.
2. Source: password/header/token/exception/field nhạy cảm có đúng loại dữ liệu không?
3. Sink: logger, HTTP response, serializer, file hoặc telemetry.
4. Path: có bước helper, mapper, annotation, formatter hay sanitizer nào ảnh hưởng không?
5. Cấu hình runtime: profile log, mức log, handler/filter, đường vào và quyền đọc output.
6. Kết luận: lỗi xác minh được, false positive, chưa đủ dữ liệu hay khoảng trống phân tích.

Chỉ khi query thật sự cung cấp đường path mới nên diễn giải nó như bằng chứng về **chuỗi lan truyền**. Một finding theo cú pháp/annotation có thể hợp lý nhưng không chứng minh toàn bộ đường đi dữ liệu.

## 10. Xác minh runtime bằng Spring tests và DAST

SAST cho biết code có mẫu nguy hiểm; **kiểm thử runtime** xác định dữ liệu nào thực sự đi ra ngoài trong một điều kiện nhất định. Với Java/Spring, nên có kiểm thử tự động cho cả response và logging.

### 10.1. Kiểm thử response không chứa trường nhạy cảm

Ví dụ khung test dùng MockMvc/JUnit 5, giả sử endpoint trả `AccountPublicResponse`, có xác thực và test fixture đã cấu hình:

```java
@Test
void accountResponseDoesNotExposeInternalFields() throws Exception {
    mockMvc.perform(get("/api/accounts/7")
            .with(user("test-user")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(7))
        .andExpect(jsonPath("$.displayName").exists())
        .andExpect(jsonPath("$.passwordHash").doesNotExist())
        .andExpect(jsonPath("$.resetToken").doesNotExist())
        .andExpect(jsonPath("$.internalRiskFlag").doesNotExist());
}
```

Đoạn minh họa giả định test sử dụng Spring Security test support, dữ liệu có ID 7 và quyền truy cập hợp lệ; **không phải test chạy độc lập**. Test cần thiết lập fixture và authentication phù hợp với dự án. Nên kiểm thử **toàn bộ tập trường được phép** thay vì chỉ liệt kê vài tên trường cấm, vì có thể xuất hiện tên bí mật mới sau này.

### 10.2. Kiểm thử khi exception chứa thông tin nhạy cảm

Trong test, mock service ném exception với chuỗi đánh dấu **giả lập**, sau đó kiểm tra HTTP body không tiết lộ:

```java
// Pseudocode JUnit/MockMvc: service mock và handler đã được cấu hình.
when(accountService.findAuthorizedAccount(7L))
    .thenThrow(new IllegalStateException(
        "db_password=LAB_ONLY_SENTINEL"));

MvcResult result = mockMvc.perform(get("/api/accounts/7")
        .with(user("test-user")))
    .andExpect(status().isInternalServerError())
    .andReturn();

String response = result.getResponse().getContentAsString();
assertFalse(response.contains("LAB_ONLY_SENTINEL"));
assertFalse(response.contains("IllegalStateException"));
assertFalse(response.contains("java.lang."));
```

Trong kiểm thử thật, nên kiểm tra thêm schema lỗi đã công bố (`title`, `status`, `detail`, `errorId`) và đảm bảo giá trị `LAB_ONLY_SENTINEL` không bị ghi vào kênh logging thông thường. Không dùng secret thật làm test marker; kiểm thử nên chạy với dữ liệu giả.

### 10.3. Kiểm tra log bằng test appender

Đối với Logback, có thể gắn **test appender** hoặc cơ chế capture logs do dự án sử dụng để kiểm tra:

- Không ghi password, token, cookie hoặc sentinel từ exception vào log message/argument.
- Không vô tình gọi `toString()` trên DTO nhạy cảm.
- Sự kiện vận hành cần thiết (`event`, `outcome`, request ID được phép) vẫn tồn tại.
- Mức log DEBUG/TRACE trong môi trường test không làm lộ body hoặc header qua filter/interceptor.

Không chỉ assert `logger.info` trong một controller: còn có HTTP client/server instrumentation, ORM bind logging, APM và gateway logs nằm ngoài lớp đó. Với những lớp này cần kiểm tra tích hợp và cấu hình thực tế.

### 10.4. DAST với OWASP ZAP hỗ trợ ở đâu?

ZAP quan sát request/response của **ứng dụng đang chạy**. Nó có thể phát hiện một số dạng thông tin kỹ thuật trong response, ví dụ stack trace hoặc dấu hiệu cấu hình, tùy rule và cấu hình quét. ZAP **không tự có danh mục đầy đủ những trường nào là bí mật nghiệp vụ của riêng hệ thống**.

Đối với endpoint trả JSON, kết hợp:

- DAST qua URL staging được cấp phép, với phiên đăng nhập và role thích hợp.
- API contract/schema tests đối với trường được phép.
- Test đa tài khoản/đa tenant để xác minh quyền đối tượng.
- Review log/APM trong môi trường test có dữ liệu giả, không chỉ xem HTTP response.

Ví dụ quét baseline trên staging bằng Docker (shell tương thích POSIX):

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

`staging.example.test` là tên miền minh họa. Baseline chủ yếu dựa trên discovery và **passive scanning**, không thay thế test có xác thực hoặc kiểm thử từng workflow. Chỉ chạy trên môi trường/URL được cấp phép; không đặt token thật vào command, log hay artifacts.

## 11. Phân loại tác động và ưu tiên sửa

Mức độ nghiêm trọng phụ thuộc loại dữ liệu, người có thể xem, thời gian lưu và tác động thực tế.

| Phát hiện | Tác động tiềm ẩn | Cần xác minh |
|---|---|---|
Access/refresh token được ghi log | Có thể chiếm phiên/tài khoản nếu log bị truy cập trái phép. | Token loại gì, còn hiệu lực không, kho log và quyền đọc. |
Mật khẩu rõ trong `LoginRequest.toString()` | Lộ bí mật tài khoản; có thể lan sang log tập trung. | Log level, đường code thực thi, giá trị thực bị log chưa. |
Stack trace trong HTTP 500 | Lộ chi tiết hệ thống, thư viện, path, query. | Response qua điểm vào công khai, có message chứa secret không. |
`passwordHash` trong JSON | Tiết lộ dữ liệu xác thực nội bộ. | Controller/serializer, quyền caller và response thực tế. |
Email của tenant khác trong API | Vi phạm phân quyền/dữ liệu cá nhân. | Quan hệ chủ sở hữu, role và phạm vi dữ liệu hợp lệ. |
Mã lỗi và correlation ID được phép | Thường là dữ liệu phục vụ hỗ trợ; chưa chắc là lỗ hổng. | ID có chứa dữ liệu bí mật không và có thể suy ra thông tin nhạy cảm không. |
Chi tiết lỗi DB trong log có quyền chặt | Vẫn có rủi ro tùy nội dung/retention. | Có cần log giá trị này không, có thể mask và giảm phạm vi người đọc không? |

Đừng gán severity chỉ vì một rule phát hiện tên biến `password`. Một biến có tên nhạy cảm nhưng chỉ chứa giá trị giả hoặc không được phát ra bên ngoài có thể là cảnh báo sai. Ngược lại, một trường tên `data` nhưng thực chất chứa token vẫn có thể gây lộ dữ liệu.

### 11.1. Phạm vi ảnh hưởng cần xét cả hệ thống log

Nếu một secret đã được ghi:

1. Xác định secret đã xuất hiện trong **những nơi nào**: log container, aggregator, backup, APM và artifact CI.
2. Ngăn các lần ghi mới bằng thay đổi code hoặc cấu hình.
3. Hạn chế truy cập và áp dụng quy trình xử lý dữ liệu đã lộ theo chính sách tổ chức.
4. **Cân nhắc thu hồi/rotate credential hoặc invalidate token** khi cần, bởi xóa log không tự làm bí mật cũ mất hiệu lực.
5. Xử lý dữ liệu tồn lưu và thời hạn giữ theo quy trình được phép; tránh xóa dấu vết cần phục vụ điều tra.
6. Thêm hồi quy để lỗi không tái diễn.

**Sửa một dòng log không đồng nghĩa dữ liệu từng bị ghi đã biến mất.** Khi đánh giá rủi ro, phải xét cả bản sao đã lưu, quyền truy cập và thời gian hiệu lực của bí mật.

## 12. Một quy trình triage có thể thực hiện được

Giả sử Semgrep báo tại:

```java
log.info("Login attempt: {}", loginRequest);
```

Một hồ sơ triage mẫu:

| Trường | Nội dung cần ghi |
|---|---|
Finding ID | `demo.java-sensitive-request-log` (minh họa). |
Location | Controller đăng nhập, dòng logging. |
Source | `LoginRequest` chứa `password`. |
Propagation | Logging placeholder gọi cơ chế biểu diễn đối tượng; kiểm tra `toString()`. |
Sink | SLF4J/Logback tới stdout hoặc log aggregator. |
Khả năng xảy ra | Xác định mức log/cấu hình và liệu endpoint có được gọi. |
Bằng chứng | Test với password giả; log được capture có hoặc không chứa sentinel. |
Rủi ro | Dữ liệu xác thực có thể đi vào kho log có thời hạn lưu/phân quyền riêng. |
Sửa | Không log DTO; chỉ ghi event/outcome/request ID an toàn. |
Kiểm thử lại | SAST, test capture log và kiểm tra một lần đăng nhập trên staging. |

Nếu DTO đã override `toString()` để luôn che password, finding có thể là FP **đối với việc lộ password qua lời gọi này**. Nhưng cần xác minh cả các biến thể logging khác và tính đầy đủ của redaction. Không suppress mọi finding `log.info("{}", $OBJ)` trên repository chỉ vì một DTO đã an toàn.

## 13. Kiểm soát cảnh báo sai và bỏ sót cho quy tắc Java/Spring

### 13.1. Bộ ca kiểm thử tối thiểu cho rule

| Case | Code hoặc ngữ cảnh | Kỳ vọng kiểm tra |
|---|---|---|
L01 | `log.info("{}", loginRequest)` với `toString()` chứa password | Phát hiện hoặc review bằng rule/kiểm tra kiểu dữ liệu. |
L02 | `log.debug("{}", request.getHeader("Authorization"))` | Rule direct-header nên báo. |
L03 | Authorization truyền qua helper rồi `auditLogger.write(value)` | Kiểm tra khả năng bắt qua source/sink custom. |
L04 | `log.info("outcome={}", "success")` | Không báo lộ secret theo chính sách. |
E01 | `ResponseEntity.status(500).body(ex.getMessage())` | Báo dấu hiệu lộ message từ exception. |
E02 | `ProblemDetail.setDetail("Lỗi xử lý yêu cầu")` | Không báo lộ message từ exception. |
R01 | Controller trả record có `passwordHash` | Cần phát hiện hoặc bắt bằng test response/contract. |
R02 | Controller trả response DTO allowlist không có trường nội bộ | Không có lộ trường theo DTO này. |
R03 | DTO an toàn nhưng A đọc được dữ liệu của B | Cần thêm kiểm thử BOLA; rule field exposure có thể không bắt. |

Một số ca trên cần **test cấu hình runtime** để xác minh, không thể kết luận hoàn toàn bằng pattern. Nếu scanner không hỗ trợ phân tích `toString()` hoặc Jackson, phải ghi **coverage gap**, không tự coi là true negative.

### 13.2. Phân biệt các trạng thái báo cáo

- **Verified leak:** có bằng chứng dữ liệu nhạy cảm đi tới sink trái chính sách.
- **Likely risk / needs review:** đường code đáng ngờ nhưng thiếu thông tin runtime/serializer.
- **False positive:** sau review xác định dữ liệu không nhạy cảm hoặc cơ chế bảo vệ làm cho đường đi này an toàn.
- **Not covered:** không quét đúng module, parser lỗi, thiếu query/model, hoặc chưa kiểm tra được đường runtime.
- **Risk accepted:** có lộ/rủi ro thật nhưng được chấp nhận tạm thời theo quy trình; **khác** false positive.

Đối với các cảnh báo sai lặp lại, ưu tiên điều chỉnh rule/model hoặc cấu hình scanner hơn là tắt toàn bộ nhóm phát hiện rò rỉ. Một suppression cần có owner, bằng chứng, đường dẫn cụ thể và thời điểm xem lại.

## 14. Đưa kiểm tra rò rỉ thông tin vào CI/CD

Mục tiêu là kiểm tra **code trước khi triển khai** và **response/log thực tế sau khi triển khai**, với môi trường và dữ liệu phù hợp.

```mermaid
flowchart TD
    A["Pull request Java/Spring"] --> B["Semgrep / CodeQL"]
    B --> C["Review source–sink và DTO"]
    C --> D["Unit + MockMvc + capture-log tests"]
    D --> E["Build và deploy staging với dữ liệu giả"]
    E --> F["ZAP + API schema/authorization tests"]
    F --> G["Kiểm tra log/APM đã redacted"]
    G --> H{"Có rò rỉ hoặc thiếu coverage?"}
    H -- "Có" --> I["Sửa code/config/model, tạo regression"]
    I --> A
    H -- "Không trong phạm vi kiểm thử" --> J["Triage và quyết định release"]
```

### 14.1. Gợi ý phân chia công việc

| Giai đoạn | Kiểm tra | Điều kiện cần thấy |
|---|---|---|
IDE/PR | Rule SAST cho logging, exception response, serialization nguy hiểm | Finding mới có đường dẫn, rule ID và người chịu trách nhiệm. |
Build | CodeQL extraction và Semgrep parse đầy đủ các module Java quan trọng | Không âm thầm bỏ qua code vì lỗi scan. |
Unit tests | Kiểm tra DTO mapping, handler trả lỗi tổng quát | Không có trường bí mật trong response object. |
Integration tests | MockMvc/HTTP test dùng secret giả, log capture | Exception và request nhạy cảm không lộ sentinel. |
Staging | DAST/ZAP và kiểm thử API có xác thực | Endpoint thực sự được gọi, kiểm tra body/header/status. |
Observability | Kiểm tra log và APM theo chính sách dữ liệu | Không thu thập secret ngoài nhu cầu; quyền và retention phù hợp. |
Release | Triage verified findings và coverage gap | Lỗi nghiêm trọng được sửa hoặc xử lý theo quy trình rủi ro. |

### 14.2. Kiểm soát nguy cơ chính bài quét làm lộ thông tin

SAST reports có thể chứa đoạn code, đường dẫn nội bộ hoặc literal secret. DAST reports có thể chứa request headers/cookies, response body và các marker cá nhân. Vì vậy:

- Dùng test accounts và token có phạm vi/hạn dùng phù hợp, **không dùng secret thật trong testcase**.
- Mask dữ liệu nhạy cảm trước khi lưu SARIF, JSON, HTML và CI artifacts.
- Giới hạn quyền xem artifact; lưu theo thời hạn đã định.
- Không log toàn bộ HTTP traffic chỉ để phục vụ kiểm thử và không tải báo cáo chưa ẩn dữ liệu lên nơi công khai.
- Dùng môi trường staging được cấp phép; không chạy active scan tự động trên production thiếu kế hoạch và cơ chế bảo vệ.
- Khi scanner không xác thực được hoặc bị WAF/rate-limit chặn, ghi là **thiếu coverage**, không ghi “an toàn”.

### 14.3. Đánh giá gate theo rủi ro, không chỉ theo số alert

Một policy có thể ưu tiên chặn:

- Dữ liệu xác thực hoặc secret mới được đưa vào log/response theo finding đã xác minh.
- Controller mới trả trực tiếp object chứa trường bí mật.
- Lỗi HTTP phản hồi exception message/stack trace trong đường truy cập công khai.

Với rule phát hiện gián tiếp chưa đủ độ chính xác, nên thử **non-blocking**, kiểm chứng bằng corpus và pilot trước khi bật chặn merge. Tránh chặn toàn bộ PR vì một rule tên trường rộng gây false positive, hoặc tắt rule chỉ để làm sạch dashboard.

## 15. Bài thực hành: tìm ba đường rò rỉ trong một API

Đọc mã Spring MVC giả định:

```java
record PasswordResetRequest(String email, String oneTimeCode) {}

record CustomerRecord(
    long id,
    String email,
    String passwordHash,
    String passwordResetToken
) {}

@RestController
class ExampleController {
    @PostMapping("/api/password-reset/verify")
    ResponseEntity<?> verify(@RequestBody PasswordResetRequest request) {
        log.info("Verification request: {}", request);
        try {
            return ResponseEntity.ok(resetService.verify(request));
        } catch (RuntimeException ex) {
            return ResponseEntity.status(500)
                .body(Map.of("detail", ex.getMessage()));
        }
    }

    @GetMapping("/api/customers/{id}")
    CustomerRecord readCustomer(@PathVariable long id) {
        return customerService.findById(id);
    }
}
```

**Lưu ý:** đoạn code cố ý không an toàn, các dependency/service và khai báo logger được lược bỏ; chỉ dùng trong bài học, không triển khai làm endpoint thật.

### 15.1. Yêu cầu

1. Chỉ ra **nguồn dữ liệu nhạy cảm và sink** trong từng đường rò rỉ.
2. Đánh giá nguy cơ `record.toString()` đối với `oneTimeCode`.
3. Nêu thông tin nào có thể lộ từ `ex.getMessage()`, kể cả khi status là `500`.
4. Đề xuất một `CustomerPublicResponse` có allowlist trường và cách xác minh quyền truy cập theo owner.
5. Phác thảo rule Semgrep kiểm tra việc log trực tiếp OTP và pattern trả `ex.getMessage()`; nêu ít nhất hai FN mà rule pattern có thể bỏ sót.
6. Thiết kế test MockMvc với dữ liệu giả: OTP sentinel và các trường `passwordHash`/`passwordResetToken` không được xuất hiện ở response.
7. Cho biết nên kiểm tra thêm lớp nào ngoài Java controller: HTTP filter, ORM logging, APM, reverse proxy và gateway.

### 15.2. Gợi ý đối chiếu

| Đường | Source | Sink | Hướng khắc phục |
|---|---|---|---|
Log OTP | `PasswordResetRequest.oneTimeCode` | `log.info(..., request)` → `toString()` | Không log DTO; ghi event/outcome và mã correlation cho phép. |
Lỗi nội bộ | `RuntimeException.getMessage()` | `ResponseEntity.status(500).body(...)` | Handler tạo message công khai cố định và error ID. |
API field exposure | `CustomerRecord.passwordHash/passwordResetToken` | JSON serializer của object trả về | DTO allowlist, kiểm thử JSON và phân quyền đối tượng. |

**Gợi ý mở rộng:** thêm một trường mới `internalNote` vào model nội bộ. Kiểm tra rằng DTO công khai không tự sinh trường này; nếu API trả entity nguyên bản, test có phát hiện sự thay đổi contract không?

## 16. Những ngộ nhận thường gặp

**“Log chỉ có developer đọc nên ghi mật khẩu cũng được.”** Sai. Log thường được thu thập, sao lưu và chia sẻ qua nhiều hệ thống. Nguyên tắc tốt là **không ghi secret từ đầu**, kết hợp phân quyền và retention.

**“DEBUG không bật ở production nên không có rủi ro.”** Không chắc. Cấu hình có thể thay đổi, thư viện có thể log ở mức khác và môi trường test/CI cũng chứa dữ liệu cần bảo vệ.

**“Có `@RestControllerAdvice` thì mọi lỗi sẽ được ẩn.”** Sai. Nội dung handler quyết định việc lộ dữ liệu; filter, proxy và error handling mặc định có thể ở ngoài luồng đó.

**“Dùng `ProblemDetail` bảo đảm không lộ thông tin.”** Sai. `setDetail(ex.getMessage())` vẫn đưa message kỹ thuật ra client.

**“Dùng `@JsonIgnore` cho password là đủ.”** Chưa đủ. Có thể còn token, PII, endpoint khác, log hoặc lỗi phân quyền. DTO allowlist và test contract giúp quản lý tốt hơn.

**“SAST không báo thì chắc chắn API không lộ dữ liệu.”** Sai. Jackson mapping, reflection, Lombok, proxy/APM và quyền theo đối tượng có thể nằm ngoài model rule.

**“DAST thấy 403 nên vấn đề đã được sửa.”** Sai. Có thể WAF/gateway chặn request; code hoặc serializer vẫn cần được kiểm tra.

## 17. Tổng kết

Rò rỉ thông tin trong Java/Spring thường không phải một lỗi đơn lẻ. Dữ liệu có thể thoát ra ngoài qua **SLF4J/log aggregator**, **exception và error handler**, hoặc **JSON serialization của object trả về**. Để phát hiện đúng, cần xác định dữ liệu nào nhạy cảm, nó được tạo ở đâu và được ghi/trả ra ở sink nào. Phương án bảo vệ ưu tiên là **logging theo allowlist, không ghi secret, response lỗi công khai có kiểm soát và DTO chỉ chứa những trường được phép**.

SAST bằng **Semgrep/CodeQL** giúp tìm các mẫu nguy hiểm sớm trong code; kiểm thử MockMvc/API và DAST bằng **OWASP ZAP** giúp quan sát response thực tế và xử lý khoảng trống của model tĩnh. Trong CI/CD, hãy đo cả findings và coverage, xác minh cảnh báo sai, giữ bằng chứng đã ẩn dữ liệu nhạy cảm và đưa regression tests vào những đường rò rỉ quan trọng. Khi sửa code, đừng quên kiểm tra **dữ liệu từng được ghi trong log và thời gian hiệu lực của các bí mật có thể đã lộ**.
