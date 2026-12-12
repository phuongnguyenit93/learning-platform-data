# Content-Type, response header và exception handler

Bài học thuộc module **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**, trong chương **Java thực hành**. Nội dung hướng dẫn cách xác định đúng media type cho request và response, xây dựng response header an toàn, và xử lý exception tập trung trong ứng dụng Java. Mục tiêu là để browser, API client và các thành phần trung gian hiểu chính xác loại dữ liệu đang trao đổi, đồng thời ngăn lỗi nội bộ làm lộ stack trace, SQL, đường dẫn, cấu hình hoặc dữ liệu nhạy cảm.

Trong Java web application, ba khái niệm thường bị nhầm là `Content-Type` của request, `Accept` của client và `Content-Type` của response. Chúng có vai trò khác nhau. Tương tự, exception message do thư viện hoặc runtime tạo ra là thông tin chẩn đoán, không phải nội dung mặc định để trả cho người dùng. Một thiết kế an toàn phải kết hợp media type đúng, serialization theo schema, header được kiểm soát và exception handler ánh xạ lỗi nội bộ sang response công khai ổn định.

## 1. Phân biệt request Content-Type, Accept và response Content-Type

Ba header này mô tả hai chiều trao đổi khác nhau:

| Header | Hướng | Ý nghĩa |
|---|---|---|
| `Content-Type` trong request | Client → Server | Media type của body mà client gửi. |
| `Accept` trong request | Client → Server | Các media type client có thể chấp nhận trong response. |
| `Content-Type` trong response | Server → Client | Media type thực tế của body server trả về. |

Ví dụ client gửi JSON và mong nhận JSON:

~~~http
POST /api/profiles HTTP/1.1
Content-Type: application/json
Accept: application/json

{"displayName":"An"}
~~~

Server xử lý request và trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json

{"id":"p_123","displayName":"An"}
~~~

`Content-Type: application/json` ở request nói rằng body gửi lên là JSON. `Accept: application/json` nói rằng client muốn nhận JSON. `Content-Type: application/json` ở response xác nhận body trả về là JSON.

Không dùng `Accept` để suy ra kiểu body request. Cũng không copy request `Content-Type` sang response một cách máy móc: client có thể gửi multipart, XML hoặc media type khác trong khi endpoint luôn trả JSON.

## 2. Vì sao Content-Type quan trọng với bảo mật?

Media type ảnh hưởng cách framework, browser và client diễn giải bytes. Nếu server gắn sai `Content-Type`, consumer có thể parse dữ liệu theo định dạng khác với ý định của ứng dụng.

Một số rủi ro thường gặp:

- JSON bị trả dưới dạng `text/html`, khiến browser hoặc thành phần khác xử lý nội dung theo ngữ cảnh HTML.
- Nội dung người dùng tải lên bị trả với media type chủ động như `text/html` hoặc `image/svg+xml` mà không có policy phù hợp.
- Response chứa text hoặc binary nhưng khai báo media type không đúng, dẫn đến parser khác diễn giải.
- API nhận XML hoặc form data ngoài hợp đồng, nhưng code vẫn đưa bytes vào parser không được thiết kế cho định dạng đó.
- Client dựa vào MIME sniffing để đoán type khi server không khai báo rõ.
- Error handler trả HTML cho endpoint JSON, khiến frontend nhận một trang lỗi chứa thông tin nội bộ.

`Content-Type` đúng không tự làm nội dung an toàn. JSON vẫn có thể chứa dữ liệu nhạy cảm; HTML vẫn cần output encoding; file upload vẫn cần xác minh định dạng; response vẫn cần authorization. Media type chỉ là một phần của hợp đồng trao đổi dữ liệu.

## 3. Kiểm soát media type đầu vào trong Spring MVC

Spring MVC sử dụng `HttpMessageConverter` để chuyển đổi request body thành object Java. Converter được chọn dựa trên media type và kiểu tham số của controller.

Có thể khai báo rõ endpoint chỉ nhận JSON:

~~~java
@RestController
@RequestMapping("/api/profiles")
class ProfileController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<ProfileResponse> create(
            @Valid @RequestBody CreateProfileRequest request) {

        ProfileResponse created = profileService.create(request);
        return ResponseEntity.status(HttpStatus.CREATED).body(created);
    }
}
~~~

`consumes` giới hạn media type được chấp nhận ở request. `produces` mô tả media type mà endpoint tạo ra. Nếu client gửi media type không được endpoint hỗ trợ, Spring có thể trả `415 Unsupported Media Type`. Nếu client yêu cầu response type không thể đáp ứng, framework có thể trả `406 Not Acceptable`.

Đây là kiểm soát hợp đồng ở tầng HTTP. Nó không thay thế validation nội dung. Một request khai báo `application/json` vẫn có thể chứa JSON sai schema, field thừa, chuỗi quá dài hoặc giá trị ngoài miền nghiệp vụ. Dùng Bean Validation hoặc validator chuyên biệt để kiểm tra dữ liệu sau khi converter parse thành object.

Không tự đọc toàn bộ body thành String rồi parse tùy tiện nếu framework đã có converter chuẩn. Tránh tự viết parser bằng regex hoặc dựa vào `Content-Type` do client khai báo như bằng chứng rằng nội dung chắc chắn đúng định dạng.

## 4. Validation DTO sau khi parse JSON

Dùng DTO đầu vào riêng, khai báo kiểu và constraint cần thiết. Ví dụ:

~~~java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @Email
    @Size(max = 254)
    String email
) {}
~~~

Controller dùng `@Valid` để kích hoạt validation:

~~~java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
             produces = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<ProfileResponse> create(
        @Valid @RequestBody CreateProfileRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
            .body(profileService.create(request));
}
~~~

Cần hiểu giới hạn của annotation:

- `@NotBlank` kiểm tra chuỗi không null, không rỗng và có ký tự không phải whitespace.
- `@Size` giới hạn độ dài hoặc số phần tử theo kiểu dữ liệu.
- `@Email` kiểm tra định dạng email theo validator; không xác minh hộp thư tồn tại hoặc người gửi sở hữu nó.
- Validation cấp DTO không thay thế authorization, kiểm tra uniqueness hoặc invariant trong database.

Đối với field có ý nghĩa bảo mật như `tenantId`, `ownerId`, `role` hoặc `isAdmin`, không lấy giá trị từ DTO để quyết định quyền. Identity và tenant context phải được lấy từ principal đã xác thực; quyền truy cập resource phải được kiểm tra riêng.

## 5. Chọn Content-Type cho response theo kiểu dữ liệu thực tế

Khi trả object Java qua Spring MVC, `HttpMessageConverter` thường serialize object thành JSON nếu endpoint và client negotiation chọn JSON. Có thể khai báo `produces` để hợp đồng rõ ràng.

~~~java
@GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
ProfileResponse getProfile(@PathVariable UUID id) {
    return profileService.getProfile(id);
}
~~~

Nếu trả text thuần:

~~~java
@GetMapping(value = "/health/message", produces = MediaType.TEXT_PLAIN_VALUE)
String healthMessage() {
    return "available";
}
~~~

Nếu trả HTML, phải khai báo media type HTML và bảo đảm mọi dữ liệu động được encode theo ngữ cảnh HTML. Không trả chuỗi do người dùng kiểm soát như HTML chỉ vì endpoint có `produces = text/html`.

Với JSON, dùng serializer như Jackson thông qua Spring converter. Không nối chuỗi JSON bằng cách ghép field thủ công. Serializer xử lý escaping cú pháp JSON; nó không thay thế authorization, redaction hoặc output encoding nếu dữ liệu sau đó được đưa vào HTML.

Không gắn `application/json` cho body thực chất là HTML, XML hoặc binary. Media type phải mô tả bytes thực tế.

## 6. Response header phải được tạo từ policy server-side

Response header ảnh hưởng cách browser và proxy xử lý response. Các header nên được cấu hình từ logic server hoặc security middleware, không ghép trực tiếp giá trị không tin cậy từ request.

Một số header thường gặp:

| Header | Mục đích |
|---|---|
| `Content-Type` | Khai báo media type của response body. |
| `X-Content-Type-Options: nosniff` | Ngăn một số hành vi MIME sniffing của browser khi áp dụng. |
| `Content-Disposition` | Chỉ định cách trình duyệt hiển thị hoặc tải file xuống. |
| `Cache-Control` | Kiểm soát cache; response chứa dữ liệu nhạy cảm thường cần policy riêng như `no-store`. |
| `Content-Security-Policy` | Giới hạn một số khả năng thực thi/tải tài nguyên trong browser. |
| `Referrer-Policy` | Kiểm soát thông tin referrer gửi trong điều hướng/request tiếp theo. |
| `X-Frame-Options` | Kiểm soát frame embedding theo cơ chế tương thích cũ; CSP `frame-ancestors` là cơ chế hiện đại hơn. |

Không thêm mọi header theo một cấu hình máy móc. Chọn theo loại response, browser support và threat model. Ví dụ `Content-Disposition: attachment` phù hợp với file không cần render inline; `Cache-Control: no-store` phù hợp với response nhạy cảm; CSP cần policy được thiết kế cho ứng dụng.

## 7. X-Content-Type-Options: nosniff

Browser có thể thực hiện MIME sniffing trong một số tình huống nếu media type không rõ hoặc cách xử lý cho phép. Với response web, nên gửi:

~~~http
X-Content-Type-Options: nosniff
~~~

Header này yêu cầu browser không tự suy đoán MIME type theo một số thuật toán sniffing được định nghĩa. Nó bổ sung cho việc khai báo `Content-Type` chính xác.

Ví dụ cấu hình Spring Security hoặc filter có thể đặt header tập trung. Với Spring Security, cấu hình header thường được quản lý trong `HttpSecurity` theo phiên bản framework:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http.headers(headers -> headers
        .contentTypeOptions(Customizer.withDefaults())
    );

    return http.build();
}
~~~

Kiểm tra cấu hình thực tế của phiên bản Spring Security đang dùng; một số header có thể đã được bật mặc định. Không thêm filter trùng lặp hoặc tạo response header mâu thuẫn.

`nosniff` không xác minh file upload, không quét malware và không biến HTML/SVG thành nội dung an toàn. Server vẫn phải xác định media type từ nội dung đã xác minh và chọn cách phục vụ phù hợp.

## 8. Content-Disposition và file download

Khi phục vụ file, `Content-Disposition` có thể yêu cầu browser tải file thay vì hiển thị inline.

Ví dụ:

~~~http
Content-Type: application/pdf
Content-Disposition: attachment; filename="report.pdf"
X-Content-Type-Options: nosniff
~~~

Trong Java, dùng API header builder thay vì nối chuỗi raw:

~~~java
@GetMapping("/documents/{id}/download")
ResponseEntity<Resource> download(@PathVariable UUID id) {
    StoredDocument document = documentService.getAuthorizedDocument(id);

    ContentDisposition disposition = ContentDisposition.attachment()
            .filename(document.safeDownloadName(), StandardCharsets.UTF_8)
            .build();

    return ResponseEntity.ok()
            .contentType(document.verifiedMediaType())
            .header(HttpHeaders.CONTENT_DISPOSITION, disposition.toString())
            .header("X-Content-Type-Options", "nosniff")
            .body(document.resource());
}
~~~

Ví dụ giả định `verifiedMediaType()` và `safeDownloadName()` trả metadata do server kiểm soát sau bước xác minh file. Không lấy MIME type hoặc filename raw từ multipart part để đưa thẳng vào response.

Các điểm cần bảo đảm:

- User có quyền tải đúng document đó; biết UUID không đồng nghĩa có quyền.
- Media type dựa trên định dạng server đã xác minh hoặc output đã chuyển đổi.
- Filename không chứa CR/LF, path separator hoặc header control.
- Dùng API hỗ trợ encoding filename theo chuẩn.
- File chủ động như HTML/SVG không được render inline từ origin nhạy cảm nếu không có thiết kế cô lập.
- Storage path nội bộ không xuất hiện trong response hoặc `Content-Disposition`.

`attachment` không biến file độc hại thành an toàn. Nó chỉ hướng browser tải xuống; vẫn cần scan, parser validation, access control và storage policy.

## 9. Không cho dữ liệu không tin cậy điều khiển response header

HTTP header có cấu trúc dòng. Nếu nối dữ liệu do client cung cấp vào header mà không kiểm tra, ký tự CR/LF có thể gây header injection hoặc response splitting trong những môi trường/thư viện cấu hình không an toàn.

Ví dụ không nên làm:

~~~java
response.setHeader(
    "Content-Disposition",
    "attachment; filename=\"" + request.getParameter("filename") + "\""
);
~~~

Cách này dùng raw filename trong cấu trúc header. Hãy dùng `ContentDisposition` builder hoặc API tương đương, chuẩn hóa tên file và từ chối control character. Với header custom, chỉ chấp nhận giá trị từ enum hoặc allowlist do server quản lý.

Không cho client tự đặt:

- `Content-Type` của response.
- `Content-Disposition` tùy ý.
- `Location` redirect tùy ý.
- `Access-Control-Allow-Origin` tùy ý.
- `Set-Cookie` hoặc thuộc tính cookie tùy ý.
- CSP hoặc security header tùy ý.

Nếu response cần chứa một URL hoặc filename do người dùng chọn, validate theo contract rồi đưa vào field body đã serialize hoặc API builder phù hợp. Không để raw input quyết định cú pháp header.

## 10. Redirect và Location header

`Location` thường được dùng với response 3xx hoặc một số response tạo resource. Nếu lấy URL từ request rồi phản chiếu trực tiếp vào `Location`, endpoint có thể trở thành open redirect hoặc tạo header injection.

Không làm:

~~~java
return ResponseEntity.status(HttpStatus.FOUND)
        .header(HttpHeaders.LOCATION, request.getParameter("next"))
        .build();
~~~

Thay vào đó, dùng route nội bộ allowlist hoặc kiểm tra URI theo policy:

~~~java
private URI safeReturnUri(String requestedTarget) {
    Map<String, URI> targets = Map.of(
        "home", URI.create("/app"),
        "profile", URI.create("/app/profile"),
        "settings", URI.create("/app/settings")
    );

    return targets.getOrDefault(requestedTarget, URI.create("/app"));
}
~~~

Ví dụ chỉ nhận key nghiệp vụ như `home`, `profile`, `settings`; client không được gửi URL tùy ý. Nếu cần redirect tới domain ngoài, parse URI, kiểm tra scheme/host/port chính xác theo allowlist và tránh userinfo hoặc protocol không được phép.

Redirect policy và authorization vẫn là hai bước riêng. Một URL nằm trong allowlist không chứng minh user có quyền truy cập trang đích.

## 11. Exception handler là ranh giới giữa lỗi nội bộ và response công khai

Exception có thể chứa thông tin do framework, database, parser hoặc hệ điều hành tạo ra. Một số exception message chứa:

- SQL statement, table/column name hoặc constraint.
- Absolute path, tên file tạm hoặc storage root.
- Class name, package, source file và line number.
- Stack trace và dependency version.
- Hostname, database URL hoặc connection detail.
- Giá trị input, token, PII hoặc dữ liệu record.
- Command line, stdout hoặc stderr từ process con.

Không trả `exception.getMessage()`, `exception.toString()` hoặc stack trace trực tiếp cho client. Handler cần phân loại lỗi và tạo response có schema ổn định.

Ví dụ response lỗi công khai:

~~~json
{
  "type": "about:blank",
  "title": "Yêu cầu không hợp lệ",
  "status": 400,
  "detail": "Một hoặc nhiều trường không đáp ứng yêu cầu.",
  "code": "VALIDATION_FAILED",
  "requestId": "req-7f8c..."
}
~~~

`requestId` giúp liên kết response với log nội bộ. Body không chứa tên class, SQL, path hoặc stack trace.

## 12. Dùng @RestControllerAdvice cho lỗi REST tập trung

Trong Spring MVC, `@RestControllerAdvice` cho phép xử lý exception từ nhiều controller và trả body được serialize theo response contract.

Ví dụ với Spring Framework 6/Spring Boot 3 có thể dùng `ProblemDetail`:

~~~java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.BAD_REQUEST,
                "Một hoặc nhiều trường không đáp ứng yêu cầu."
        );
        problem.setTitle("Yêu cầu không hợp lệ");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("requestId", requestId(request));

        return ResponseEntity.badRequest()
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            ResourceNotFoundException exception,
            HttpServletRequest request) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Không tìm thấy tài nguyên được yêu cầu."
        );
        problem.setTitle("Không tìm thấy");
        problem.setProperty("code", "RESOURCE_NOT_FOUND");
        problem.setProperty("requestId", requestId(request));

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .contentType(MediaType.APPLICATION_PROBLEM_JSON)
                .body(problem);
    }
}
~~~

`ProblemDetail` hỗ trợ định dạng lỗi theo Problem Details for HTTP APIs. Các property bổ sung như `code` và `requestId` là contract của ứng dụng. Dùng nội dung `detail` đã được viết sẵn cho client; không lấy message từ exception làm detail.

Tên exception ở đây là ví dụ theo ứng dụng. Cần định nghĩa exception nghiệp vụ phù hợp và tránh bắt một loại quá rộng khiến lỗi không mong đợi bị phân loại nhầm thành lỗi client.

## 13. Xử lý lỗi không dự kiến mà không làm lộ internals

Ngoài các lỗi đã biết, cần một handler cuối cùng để trả response 500 an toàn. Log nội bộ phải giữ correlation ID và exception đầy đủ ở sink có kiểm soát truy cập; response công khai chỉ có thông báo chung.

~~~java
@ExceptionHandler(Exception.class)
ResponseEntity<ProblemDetail> handleUnexpected(
        Exception exception,
        HttpServletRequest request) {

    String requestId = requestId(request);

    log.error("Unhandled request failure requestId={}", requestId, exception);

    ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "Đã xảy ra lỗi. Vui lòng thử lại sau."
    );
    problem.setTitle("Lỗi hệ thống");
    problem.setProperty("code", "INTERNAL_ERROR");
    problem.setProperty("requestId", requestId);

    return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .header("Cache-Control", "no-store")
            .body(problem);
}
~~~

Trong ví dụ, exception được ghi vào log nội bộ cùng request ID. Log cần có access control, retention, redaction và không được hiển thị công khai. Nếu exception có thể chứa secret hoặc payload nhạy cảm, dùng logging policy để lọc/redact context trước khi ghi; không giả định mọi stack trace đều vô hại.

Không bật Spring Boot `include-message`, `include-stacktrace` hoặc error detail rộng trong production chỉ để frontend hiển thị lỗi. Cấu hình `server.error.include-message`, `server.error.include-binding-errors` và `server.error.include-stacktrace` cần được xem xét theo phiên bản Spring Boot; mặc định production nên tránh đưa thông tin nội bộ vào response.

## 14. Ánh xạ exception sang HTTP status có chủ đích

Không phải mọi exception đều là 500, và không phải mọi lỗi đều nên trả cùng một thông báo. Ánh xạ theo ngữ nghĩa HTTP và contract API:

| Tình huống | Status thường phù hợp | Public code ví dụ |
|---|---:|---|
| JSON malformed hoặc field sai schema | 400 | `INVALID_REQUEST` |
| Chưa xác thực | 401 | `UNAUTHENTICATED` |
| Đã xác thực nhưng không có quyền | 403 hoặc 404 theo policy | `FORBIDDEN` |
| Resource không tồn tại hoặc không được phép tiết lộ | 404 | `RESOURCE_NOT_FOUND` |
| Xung đột trạng thái/uniqueness | 409 | `RESOURCE_CONFLICT` |
| Body vượt giới hạn | 413 | `PAYLOAD_TOO_LARGE` |
| Request Content-Type không hỗ trợ | 415 | `UNSUPPORTED_MEDIA_TYPE` |
| Accept không đáp ứng được | 406 | `NOT_ACCEPTABLE` |
| Validation ngữ nghĩa không thỏa policy | 400 hoặc 422 theo API contract | `VALIDATION_FAILED` |
| Rate limit | 429 | `RATE_LIMITED` |
| Lỗi nội bộ không dự kiến | 500 | `INTERNAL_ERROR` |
| Phụ thuộc tạm thời không khả dụng | 503 | `SERVICE_UNAVAILABLE` |

Chọn 400 hay 422 theo semantics và convention của API, sau đó giữ nhất quán. Không dùng status code khác nhau để tiết lộ tài nguyên có tồn tại hay không nếu endpoint có nguy cơ bị enumeration.

Không trả status 200 cho mọi lỗi với một field `success=false` nếu API contract cần HTTP semantics. Client, proxy, cache và monitoring dựa vào status code để xử lý retry, alert và thống kê.

## 15. Phân biệt lỗi validation với lỗi hệ thống

Lỗi validation là trường hợp input không đáp ứng hợp đồng. Có thể trả lỗi có cấu trúc, chỉ rõ field nào sai ở mức an toàn.

~~~json
{
  "type": "about:blank",
  "title": "Yêu cầu không hợp lệ",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "errors": [
    {"field": "displayName", "code": "REQUIRED"},
    {"field": "email", "code": "INVALID_FORMAT"}
  ],
  "requestId": "req-7f8c..."
}
~~~

Không phản hồi lại raw value nếu nó có thể chứa password, token, PII hoặc payload độc hại. Không đưa tên class validator, expression nội bộ hoặc stack trace vào `errors`.

Lỗi hệ thống như database unavailable, parser crash, filesystem permission hoặc process failure cần thông báo công khai ổn định và chi tiết nội bộ được ghi riêng. Không chuyển mọi exception thành `VALIDATION_FAILED`; điều đó làm sai status, che lỗi vận hành và khiến client không biết nên retry hay sửa input.

## 16. Validation exception trong Spring: chỉ trả field và mã lỗi an toàn

Spring có thể ném `MethodArgumentNotValidException` khi Bean Validation thất bại. Có thể trích tên field và mã lỗi, nhưng không nên trả toàn bộ `FieldError` hoặc binding result vì chúng có thể chứa rejected value và chi tiết validator.

Ví dụ:

~~~java
private List<Map<String, String>> safeFieldErrors(
        MethodArgumentNotValidException exception) {

    return exception.getBindingResult().getFieldErrors().stream()
            .map(error -> Map.of(
                    "field", error.getField(),
                    "code", safeValidationCode(error.getCode())
            ))
            .toList();
}

private String safeValidationCode(String code) {
    if (code == null) return "INVALID";
    return switch (code) {
        case "NotNull", "NotBlank", "NotEmpty" -> "REQUIRED";
        case "Email" -> "INVALID_FORMAT";
        case "Size", "Length" -> "INVALID_LENGTH";
        case "Min", "Max", "DecimalMin", "DecimalMax" -> "OUT_OF_RANGE";
        default -> "INVALID";
    };
}
~~~

Không trả `error.getRejectedValue()` trong response. Nếu cần log để điều tra, phải cân nhắc độ nhạy cảm, redact và giới hạn. Tên field công khai nên thuộc schema API; tránh để exception nội bộ làm lộ property không được public.

## 17. Request ID và correlation ID

Khi trả lỗi an toàn, operator vẫn cần tìm nguyên nhân. Request/correlation ID liên kết response, application log, trace và event từ worker hoặc service khác.

Một filter có thể tạo request ID:

~~~java
@Component
class RequestIdFilter extends OncePerRequestFilter {

    static final String ATTRIBUTE = "requestId";

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String requestId = UUID.randomUUID().toString();

        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader("X-Request-Id", requestId);

        try (MDC.MDCCloseable ignored = MDC.putCloseable("requestId", requestId)) {
            chain.doFilter(request, response);
        }
    }
}
~~~

Ví dụ tạo ID ở server để tránh tin giá trị tùy ý do client gửi. Nếu hệ thống cần nhận correlation ID từ gateway, chỉ chấp nhận header từ proxy được tin cậy, validate format/length và ghi nhận nguồn. Không dùng request ID làm credential hoặc authorization token.

Đảm bảo MDC được dọn sau request; try-with-resources giúp khôi phục context. Với async processing, truyền trace context qua executor/message broker theo cơ chế được hỗ trợ, không dựa vào ThreadLocal tự động qua thread khác.

## 18. HTML error page và API error response phải tách biệt

Ứng dụng có thể phục vụ cả browser page và REST API. Hai loại response có format khác nhau:

- API thường trả JSON hoặc `application/problem+json`.
- Trang HTML có thể trả error template được render server-side.
- File download có thể cần media type đã xác minh và `Content-Disposition`.
- Endpoint text/plain nên trả text thuần.

Không trả HTML error page cho client đang mong JSON nếu contract yêu cầu JSON. Cũng không trả JSON có exception message rồi để frontend đưa thẳng vào `innerHTML`.

Nếu render HTML error page bằng template engine, dùng auto-escaping và text binding cho dữ liệu động. Không ghép exception message hoặc user input thành HTML. Nếu API client nhận `detail`, frontend hiển thị bằng text sink, không dùng HTML injection.

`Content-Type` đúng giúp consumer chọn parser, nhưng không tự encode nội dung. Một response `text/html` vẫn có thể XSS nếu template render dữ liệu không an toàn; một response `application/json` vẫn có thể bị frontend sử dụng sai ngữ cảnh.

## 19. Không để exception handler ghi đè response header sai

Exception handler cần trả media type và security header nhất quán với loại response lỗi. Nếu endpoint thành công trả JSON nhưng exception handler trả một body text hoặc HTML không được khai báo, frontend có thể parse sai hoặc browser có thể xử lý ngoài dự kiến.

Các điểm cần kiểm tra:

- Error body được serialize bằng Jackson hoặc serializer chuẩn.
- `Content-Type` là `application/problem+json` hoặc `application/json` theo contract.
- `Cache-Control` phù hợp; lỗi chứa thông tin user-specific không nên bị cache dùng chung.
- `X-Content-Type-Options: nosniff` được áp dụng cho response cần thiết.
- Không copy header từ request vào response.
- Không đưa exception message vào `Location`, `Set-Cookie` hoặc custom header.
- Response header được tạo qua API framework, tránh nối chuỗi raw.

Nếu response đã commit trước khi exception xảy ra (ví dụ streaming response), exception handler có thể không thay được status/header/body. Với streaming/download, thiết kế error handling trước khi bắt đầu ghi body, hoặc dùng protocol/task status riêng để báo kết quả xử lý.

## 20. Không để lỗi bị che bởi catch block chung chung

Một số code bắt mọi exception rồi trả `null`, chuỗi rỗng hoặc status 200. Cách này có thể khiến client tưởng request thành công và làm mất dấu lỗi vận hành.

Không làm:

~~~java
try {
    return service.process(request);
} catch (Exception exception) {
    return null;
}
~~~

Thay vào đó, xử lý lỗi có ngữ nghĩa ở service boundary hoặc để exception truyền tới global handler. Chỉ catch khi có thể phục hồi, chuyển đổi hoặc bổ sung context có ích. Nếu wrap exception, giữ cause ở nội bộ và không đưa nó vào response.

Không catch `Throwable` một cách tổng quát để tiếp tục xử lý sau lỗi nghiêm trọng của JVM. Xử lý `Exception` theo loại và để runtime xử lý các lỗi fatal theo cơ chế phù hợp.

## 21. Logging exception an toàn

Log exception giúp điều tra nhưng có thể chứa input nhạy cảm, query hoặc path. Logging policy cần xác định:

- Log code/category và request ID cho mọi lỗi.
- Stack trace chỉ ở sink nội bộ có access control.
- Redact token, password, cookie, connection string và PII.
- Không log raw request body hoặc toàn bộ rejected value.
- Không log stdout/stderr hoặc file content tùy tiện.
- Escape control character và newline trong dữ liệu user để chống log injection.
- Dùng structured logging thay cho nối chuỗi.
- Giới hạn retention và quyền truy cập log/trace.

Ví dụ:

~~~java
log.warn("Request validation failed requestId={} code={}",
        requestId, "VALIDATION_FAILED");

log.error("Unhandled application error requestId={}",
        requestId, exception);
~~~

Dòng log thứ hai chỉ phù hợp khi logger/sink đã được cấu hình để bảo vệ dữ liệu exception. Không mặc định rằng stack trace không chứa secret. Với lỗi từ thư viện có thể đưa payload vào message, dùng sanitizer hoặc log metadata thay vì ghi nguyên exception.

## 22. Kiểm thử Content-Type và exception handler

Cần test response thực tế ở tầng MVC/filter/proxy, không chỉ unit test mapper.

### Content-Type negotiation

- Request JSON đúng media type và body hợp lệ.
- Request thiếu Content-Type hoặc media type không hỗ trợ.
- Request khai báo JSON nhưng body malformed.
- Request dùng Accept không tương thích.
- Endpoint JSON trả đúng `application/json` hoặc `application/problem+json`.
- Endpoint HTML trả `text/html` với charset phù hợp.
- File download trả media type từ metadata server đã xác minh.
- Header `X-Content-Type-Options: nosniff` xuất hiện đúng nơi.

### Response header

- Filename có CR/LF, quote, Unicode hoặc separator.
- URL redirect là external host không nằm trong allowlist.
- Header không bị phản chiếu từ request.
- Response sau reverse proxy/CDN không có duplicate hoặc header xung đột.
- Response nhạy cảm có cache policy phù hợp.

### Exception handler

- Bean validation thất bại trả field/code an toàn.
- Resource không tồn tại trả status và public code theo contract.
- Access denied không tiết lộ chi tiết resource.
- Database/parser/process exception trả generic 500/503 phù hợp.
- Response không chứa marker giả cho stack trace, SQL, path, token hoặc secret.
- Request ID có trong response và log tương ứng.
- HTML error page không render raw exception hoặc user input.
- Streaming response và async exception được xử lý theo contract.

Dùng `MockMvc` hoặc test client tương đương để assert status, headers và JSON fields. Với browser-facing HTML, bổ sung integration test hoặc browser automation để kiểm tra MIME handling và rendering.

## 23. Ví dụ test với MockMvc

Ví dụ kiểm tra lỗi validation trả đúng media type và không lộ rejected value:

~~~java
@WebMvcTest(ProfileController.class)
@Import(ApiExceptionHandler.class)
class ProfileControllerTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void invalidRequestReturnsSafeProblemDetails() throws Exception {
        mockMvc.perform(post("/api/profiles")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_PROBLEM_JSON)
                .content("""
                    {
                      "displayName": "",
                      "email": "not-an-email"
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
            .andExpect(jsonPath("$.errors").exists())
            .andExpect(content().string(not(containsString("not-an-email"))));
    }
}
~~~

Test cần import matcher phù hợp và cấu hình validator theo project. Ví dụ chỉ minh họa ý tưởng: response có public code, media type đúng và không phản chiếu raw rejected value. Bổ sung test riêng cho generic exception để xác nhận không xuất hiện class name, stack trace, SQL hoặc path.

## 24. Những sai lầm thường gặp

- **Nhầm Content-Type với Accept:** một header mô tả body gửi, header kia mô tả response mong muốn.
- **Copy request Content-Type sang response:** media type response phải phản ánh body server thực sự tạo.
- **Tin Content-Type do client khai báo:** converter parse thành công không thay thế schema validation.
- **Gắn JSON cho body HTML hoặc binary:** consumer có thể parse sai.
- **Dùng raw filename trong Content-Disposition:** có nguy cơ header injection và lộ path.
- **Phản chiếu URL vào Location:** có thể tạo open redirect hoặc header injection.
- **Trả exception.getMessage():** có thể lộ SQL, path, class và dữ liệu nhạy cảm.
- **Trả stack trace trong production:** tiết lộ cấu trúc và dependency nội bộ.
- **Trả toàn bộ FieldError:** có thể phản chiếu rejected value.
- **Bắt mọi exception rồi trả 200/null:** che lỗi và làm sai semantics API.
- **Chỉ test controller success path:** bỏ sót error handler, proxy và response header.
- **Coi nosniff là kiểm tra file:** header không xác minh nội dung upload hoặc loại bỏ malware.

## 25. Checklist triển khai

- [ ] Phân biệt request Content-Type, request Accept và response Content-Type.
- [ ] Khai báo consumes/produces cho endpoint có hợp đồng media type rõ ràng.
- [ ] Dùng HttpMessageConverter/Jackson hoặc serializer chuẩn.
- [ ] Validate DTO sau parse; không coi media type đúng là input hợp lệ.
- [ ] Chọn response media type theo bytes và representation thực tế.
- [ ] Áp dụng X-Content-Type-Options: nosniff theo policy.
- [ ] Xác minh file trước khi chọn download media type.
- [ ] Dùng ContentDisposition/header builder; không nối raw filename vào header.
- [ ] Redirect chỉ tới route hoặc origin được allowlist.
- [ ] Không lấy header bảo mật từ request để phản chiếu sang response.
- [ ] Dùng @RestControllerAdvice hoặc cơ chế tập trung tương đương.
- [ ] Ánh xạ exception sang HTTP status và public error code có chủ đích.
- [ ] Không trả exception message, stack trace, SQL, path hoặc rejected value.
- [ ] Dùng ProblemDetail hoặc schema lỗi ổn định; có request/correlation ID.
- [ ] Log nội bộ có access control, redaction, retention và structured fields.
- [ ] Không bật error detail/stack trace công khai trong production.
- [ ] Tách HTML error page và API error response; template phải auto-escape.
- [ ] Có tests cho negotiation, header injection, validation errors, generic errors và response sau proxy.

## 26. Kết luận

Trong ứng dụng Java, hãy dùng Content-Type request để xác định body client gửi, Accept để thương lượng response và Content-Type response để mô tả chính xác body server trả. Khai báo consumes/produces, dùng converter/serializer chuẩn, validate DTO và tạo response header từ policy server-side. Dùng exception handler tập trung để ánh xạ lỗi sang HTTP status và mã lỗi công khai ổn định; giữ stack trace, SQL, path và chẩn đoán trong log nội bộ có kiểm soát. nosniff, Content-Disposition, cache policy và request ID bổ sung cho thiết kế, nhưng không thay thế validation, authorization hay output encoding theo ngữ cảnh.
