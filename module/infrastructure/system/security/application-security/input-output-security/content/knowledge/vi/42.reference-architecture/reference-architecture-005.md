# Schema, error handler và security header tập trung

## Mục tiêu

Ứng dụng có nhiều controller, API, service và giao diện thường lặp lại ba nhóm kiểm soát: xác thực cấu trúc dữ liệu, chuyển lỗi thành response nhất quán và áp dụng security header. Nếu mỗi endpoint tự định nghĩa quy tắc riêng, các khác biệt nhỏ dễ tạo lỗ hổng: một route quên giới hạn body, một exception handler trả stack trace, hoặc một response lỗi thiếu header bảo vệ.

Kiến trúc tập trung giúp chia sẻ hợp đồng, cấu hình mặc định và cách xử lý chung. Tuy nhiên, dữ liệu vẫn phải được kiểm tra tại từng trust boundary và theo đúng nghiệp vụ của service sở hữu tài nguyên. Một schema dùng chung không tự cấp quyền, một error handler chung không nên tiết lộ chi tiết nội bộ, và một middleware header không thể thay output encoding.

Sau bài học này, bạn có thể:

- Thiết kế schema và validation dùng chung nhưng vẫn kiểm tra tại từng entry point.
- Tách API contract, DTO và domain model để tránh mass assignment.
- Xây dựng error handler tập trung với error code ổn định và response không rò rỉ thông tin.
- Áp dụng security header nhất quán qua application, gateway và CDN.
- Quản lý ngoại lệ theo endpoint, version và môi trường mà không làm yếu default policy.
- Kiểm thử cả response thành công, lỗi, redirect và preflight trên đường đi thực tế.

## 1. Vì sao cần một kiến trúc tập trung?

Khi mỗi thành phần tự triển khai validation, error mapping và security header, hệ thống dễ xuất hiện cấu hình lệch nhau:

- Một API kiểm tra độ dài chuỗi, API khác bỏ qua.
- Một JSON parser có giới hạn độ sâu, parser khác dùng mặc định rộng hơn.
- Một controller trả error code ổn định, controller khác trả exception message.
- Response 200 có CSP nhưng response 500 được tạo ở error path lại thiếu CSP.
- Reverse proxy thêm X-Frame-Options trong khi ứng dụng gửi CSP frame-ancestors khác chính sách.
- Một service dùng CORS allowlist chính xác, service khác phản chiếu mọi Origin.

Kiến trúc tập trung tạo ra các thành phần và hợp đồng dùng chung:

1. **Schema/contract:** định nghĩa cấu trúc, kiểu, giới hạn và version của dữ liệu trao đổi.
2. **Validation components:** parser, validator và DTO constraints được tái sử dụng.
3. **Error handling:** ánh xạ lỗi thành response công khai có cấu trúc và log nội bộ có kiểm soát.
4. **Security header policy:** default header, ngoại lệ có chủ sở hữu và quy tắc triển khai ở đúng lớp.
5. **Observability/audit:** ghi nhận version, kết quả validation, error code và trạng thái policy đang chạy.

Tập trung là chia sẻ cách làm và chính sách mặc định. Mỗi service vẫn chịu trách nhiệm xác minh dữ liệu, quyền truy cập và invariant nghiệp vụ tại ranh giới mà nó sở hữu.

## 2. Kiến trúc tham chiếu

Một request đi qua nhiều lớp. Mỗi lớp có trách nhiệm rõ ràng:

~~~text
Browser / API client / service khác
                 |
                 v
        CDN / Reverse proxy
        - TLS và request size limit
        - Header ở edge nếu được phân công
                 |
                 v
          API Gateway / WAF
        - Route và rate limit
        - Contract checks phù hợp
                 |
                 v
          Application entry point
        - Authentication
        - Parse và schema validation
        - DTO mapping
                 |
                 v
          Service / domain layer
        - Authorization
        - Business invariants
        - Quyết định nghiệp vụ
                 |
                 v
          Output / response layer
        - Context-specific encoding
        - Error mapping
        - Security headers
                 |
                 v
              Client
~~~

Không phải mọi kiểm soát đều cần chạy ở mọi tầng. Ví dụ, gateway có thể giới hạn tổng kích thước request trước khi ứng dụng parse; service vẫn phải xác thực schema và quyền theo contract của nó. Header có thể được đặt ở gateway hoặc ứng dụng, nhưng phải xác định một chủ sở hữu rõ ràng và kiểm tra response cuối cùng client nhận được.

## 3. Tập trung schema và API contract

Schema mô tả hình dạng dữ liệu mà một API hoặc message chấp nhận. Contract có thể được công bố bằng OpenAPI, JSON Schema, Protobuf hoặc một định dạng phù hợp với hệ thống.

Một contract cần xác định:

- Field bắt buộc và tùy chọn.
- Kiểu dữ liệu và cách biểu diễn timestamp, ID, decimal hoặc binary.
- Min/max, độ dài string, pattern và enum.
- Cardinality của array và độ sâu object.
- Cách xử lý field không biết, null và trường bị thiếu.
- Version, tương thích ngược và quy tắc deprecation.
- Error code và định dạng response lỗi liên quan.

Ví dụ JSON Schema rút gọn cho request tạo hồ sơ:

~~~json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["displayName", "email"],
  "properties": {
    "displayName": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80
    },
    "email": {
      "type": "string",
      "format": "email",
      "maxLength": 254
    },
    "locale": {
      "type": "string",
      "enum": ["vi-VN", "en-US"]
    }
  }
}
~~~

Schema này chỉ kiểm tra cấu trúc và một số ràng buộc dữ liệu. Nó không chứng minh email thuộc về người gửi, người gửi có quyền sửa hồ sơ hay locale phù hợp với chính sách tài khoản.

Quyết định dùng additionalProperties false hay cho phép field mở rộng phải theo contract và versioning. Với API nhạy cảm hoặc DTO cập nhật trạng thái, từ chối field không biết giúp phát hiện client gửi nhầm hoặc cố mass assignment. Với event contract cần mở rộng, có thể cho phép consumer bỏ qua field mới theo quy tắc tương thích đã công bố.

## 4. Dùng chung schema nhưng validate ở mọi trust boundary

Một schema registry hoặc package contract dùng chung giảm việc định nghĩa lệch nhau. Tuy nhiên, service nhận dữ liệu phải tự kiểm tra tại boundary của nó. Không giả định gateway hoặc service nguồn đã validate đúng.

Các entry point cần xem xét:

- HTTP request body, path, query và header.
- Message queue, event bus và webhook.
- File import, CSV, JSON, XML hoặc archive.
- Cache hoặc dữ liệu được đọc lại từ storage.
- Response từ service khác.
- Admin console, batch job và tác vụ nội bộ.

Mỗi boundary cần áp dụng parser và giới hạn tài nguyên trước khi chạy logic tốn kém. Sau đó validate schema, kiểu, phạm vi, quan hệ giữa các field và các quy tắc nghiệp vụ.

Không dùng chung một DTO cho mọi luồng chỉ vì field trùng tên. Request tạo mới, request cập nhật và response đọc dữ liệu thường có quyền thay đổi khác nhau. Tạo DTO riêng theo hành động giúp giảm nguy cơ client gửi thêm field nhạy cảm rồi vô tình ghi vào entity.

## 5. Tách contract DTO khỏi domain model

DTO là cấu trúc dữ liệu trao đổi ở ranh giới API. Domain model thể hiện trạng thái và quy tắc nghiệp vụ bên trong service. Không ánh xạ payload không tin cậy trực tiếp vào entity hoặc object có quyền.

Ví dụ Java:

~~~java
public record CreateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName,

    @NotBlank
    @Email
    @Size(max = 254)
    String email,

    @Pattern(regexp = "vi-VN|en-US")
    String locale
) {}
~~~

Controller nhận DTO đã được kiểm tra:

~~~java
@PostMapping("/profiles")
public ResponseEntity<ProfileResponse> createProfile(
        @Valid @RequestBody CreateProfileRequest request,
        Authentication authentication) {

    Profile created = profileService.create(
        authentication.getName(),
        request.displayName(),
        request.email(),
        request.locale()
    );

    return ResponseEntity.status(HttpStatus.CREATED)
        .body(ProfileResponse.from(created));
}
~~~

Ví dụ minh họa dùng Bean Validation. Ứng dụng vẫn cần giới hạn kích thước request trước khi deserialize, xác thực danh tính, kiểm tra authorization và áp dụng invariant trong service. Không nhận field như role, tenantId, approved hoặc accountStatus từ DTO nếu người gọi không được phép điều khiển chúng.

Không dùng validation annotation như một cơ chế authorization. Validation trả lời dữ liệu có đúng hình dạng và miền giá trị không; authorization trả lời caller có quyền thực hiện hành động trên tài nguyên đó không.

## 6. Quản lý version và tương thích schema

Contract được nhiều service dùng chung cần version hóa để tránh triển khai lệch thời điểm.

Các thay đổi thường tương thích hơn:

- Thêm field tùy chọn mà consumer cũ có thể bỏ qua.
- Thêm enum value nếu consumer được thiết kế để xử lý giá trị chưa biết an toàn.
- Nới giới hạn có đánh giá tác động và test tài nguyên.

Các thay đổi có thể phá vỡ tương thích:

- Xóa hoặc đổi tên field bắt buộc.
- Đổi type hoặc đơn vị của field.
- Đổi ý nghĩa nghiệp vụ nhưng giữ nguyên tên.
- Siết enum hoặc validation khiến dữ liệu hợp lệ trước đây bị từ chối.
- Đổi cách diễn giải null, field thiếu hoặc timestamp.

Quy trình thay đổi contract:

1. Tạo diff có ngữ nghĩa và mô tả consumer bị ảnh hưởng.
2. Kiểm tra backward/forward compatibility.
3. Chạy contract test với provider và consumer.
4. Phát hành schema version mới hoặc quy tắc tương thích được công bố.
5. Triển khai theo thứ tự phù hợp, có giai đoạn hỗ trợ hai version khi cần.
6. Theo dõi lỗi validation và usage của version cũ.
7. Ngừng version cũ sau thời hạn deprecation đã thông báo.

Không cập nhật một package schema dùng chung rồi giả định tất cả service đã dùng version mới. Ghi nhận version thực tế của từng service và kiểm tra drift.

## 7. Error handler tập trung: response công khai và log nội bộ

Một error handler chung giúp response có cấu trúc ổn định, nhưng không nên trả chi tiết exception nội bộ cho client. Response công khai cần đủ để client xử lý; log nội bộ cần đủ để điều tra nhưng phải được bảo vệ.

Một error response có thể có dạng:

~~~json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "detail": "One or more fields are invalid.",
  "instance": "/api/profiles",
  "traceId": "01JEV2Y8QX",
  "violations": [
    {
      "field": "displayName",
      "code": "TOO_LONG"
    }
  ]
}
~~~

Không đưa raw rejected value, stack trace, SQL, file path nội bộ, hostname, token hoặc exception message chưa lọc vào response. Chỉ trả tên field và mã lỗi đã được định nghĩa nếu client cần hiển thị lỗi theo field.

### 7.1. Phân loại lỗi ổn định

| Nhóm lỗi | HTTP status thường dùng | Response công khai |
| --- | --- | --- |
| Parse hoặc schema không hợp lệ | 400 | Mã lỗi validation và field cần sửa |
| Chưa xác thực | 401 | Thông tin xác thực cần thiết theo protocol |
| Không có quyền | 403 hoặc 404 theo policy | Mã lỗi chung, không tiết lộ tài nguyên nhạy cảm |
| Không tìm thấy | 404 | Mã resource-not-found |
| Conflict trạng thái | 409 | Mã conflict có thể xử lý |
| Quá nhiều request | 429 | Mã rate-limit và Retry-After nếu phù hợp |
| Lỗi phụ thuộc tạm thời | 502, 503 hoặc 504 | Mã upstream/service-unavailable |
| Lỗi không dự kiến | 500 | Mã internal-error và trace ID |

Status cần phù hợp semantics HTTP và hợp đồng API. Không trả 200 cho lỗi nghiệp vụ chỉ để đơn giản hóa client. Với 401, giữ các header authentication cần thiết như WWW-Authenticate; với 405, giữ Allow; với 429, có thể trả Retry-After.

### 7.2. Log chi tiết ở phía server

Server có thể ghi exception, stack trace và dependency context trong hệ thống log có quyền truy cập phù hợp. Gắn trace ID hoặc correlation ID để nối response công khai với log nội bộ.

Không log toàn bộ request body mặc định. Redact password, token, cookie, API key và PII; giới hạn độ dài; dùng structured logging; xử lý CR/LF và ký tự điều khiển. Error handler không nên tạo một bản sao raw payload trong log.

## 8. Ví dụ Spring ControllerAdvice

Trong Spring, có thể dùng một lớp @RestControllerAdvice để chuẩn hóa lỗi từ controller:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ProblemDetail> handleValidation(
            MethodArgumentNotValidException exception) {

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST,
            "One or more fields are invalid."
        );
        problem.setTitle("Request validation failed");
        problem.setProperty("code", "VALIDATION_FAILED");
        problem.setProperty("traceId", TraceContext.currentId());

        List<Map<String, String>> violations =
            exception.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "code", mapValidationCode(error.getCode())
                ))
                .toList();

        problem.setProperty("violations", violations);
        return ResponseEntity.badRequest().body(problem);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(Exception exception) {
        String traceId = TraceContext.currentId();
        log.error("Unhandled API error traceId={}", traceId, exception);

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "An unexpected error occurred."
        );
        problem.setTitle("Internal server error");
        problem.setProperty("code", "INTERNAL_ERROR");
        problem.setProperty("traceId", traceId);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
~~~

Đây là ví dụ định hướng cho Spring Framework có hỗ trợ ProblemDetail; API cụ thể phụ thuộc version. Hàm mapValidationCode phải trả mã ổn định, không lấy message tự do từ validator. TraceContext phải lấy ID đã được tạo hoặc xác thực tại boundary; không tin một header tùy ý có thể bị client dùng để giả mạo log.

ControllerAdvice không nhất thiết bắt được lỗi phát sinh trước khi request vào MVC, chẳng hạn lỗi ở servlet filter, Spring Security filter chain, reverse proxy hoặc gateway. Cần chuẩn hóa response lỗi ở từng lớp sở hữu và kiểm tra kết quả cuối cùng qua đường đi thực tế.

## 9. Không để error handler trở thành nguồn rò rỉ

Các lỗi thường gặp:

- Trả exception.getMessage() cho mọi lỗi.
- Trả stack trace hoặc class name của dependency.
- Trả SQL query, table name, filesystem path hoặc internal hostname.
- Đưa rejected value vào violations, kể cả token hoặc PII.
- Dùng cùng một thông báo cho lỗi validation và lỗi hệ thống nhưng vẫn trả status sai.
- Bỏ qua header bắt buộc khi tạo response lỗi.
- Tạo lỗi mới trong error handler rồi để framework trả HTML error page mặc định.

Hãy dùng error code ổn định và thông điệp công khai được kiểm soát. Nội dung chi tiết thuộc log nội bộ, có redaction, retention và access control. Với lỗi từ upstream, ánh xạ sang mã lỗi nội bộ; không chuyển tiếp nguyên response body hoặc exception text của service khác.

## 10. Tập trung security header ở đúng lớp

Security header có thể được đặt ở application, API gateway, reverse proxy hoặc CDN. Cần quyết định rõ header nào do lớp nào sở hữu để tránh response thiếu, trùng hoặc mâu thuẫn.

| Header | Mục đích | Lưu ý cấu hình |
| --- | --- | --- |
| Content-Security-Policy | Giới hạn script, style, frame, kết nối và tài nguyên browser | Policy cần theo ứng dụng; nonce phải riêng theo response nếu dùng |
| Strict-Transport-Security | Yêu cầu browser dùng HTTPS trong thời hạn | Chỉ gửi qua HTTPS; cân nhắc includeSubDomains khi toàn bộ subdomain đã sẵn sàng |
| X-Content-Type-Options: nosniff | Ngăn một số kiểu MIME sniffing | Phù hợp với response có Content-Type đúng |
| Referrer-Policy | Giới hạn thông tin referrer được gửi đi | Chọn mức phù hợp với luồng sản phẩm |
| X-Frame-Options | Hạn chế framing ở browser cũ | Phối hợp với CSP frame-ancestors, tránh policy mâu thuẫn |
| Permissions-Policy | Hạn chế một số browser feature | Chỉ cho phép feature cần thiết |
| Cache-Control | Kiểm soát cache, đặc biệt với dữ liệu nhạy cảm | Dùng no-store cho response nhạy cảm theo policy |
| CORS response headers | Quy định origin được phép đọc response cross-origin | Dùng allowlist chính xác; không wildcard cùng credentials |

Không phải mọi header đều cần cùng một giá trị trên mọi route. Ví dụ, CSP có thể khác giữa ứng dụng HTML và API JSON; Cache-Control phụ thuộc độ nhạy cảm; CORS phụ thuộc client origins. Hãy quản lý default policy tập trung và khai báo ngoại lệ có owner, lý do và thời hạn.

## 11. Ví dụ cấu hình header theo policy

Với response HTML, một baseline có thể gồm:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
X-Frame-Options: DENY
~~~

Đây là baseline minh họa, không phải policy hoàn chỉnh cho mọi ứng dụng. CSP cần được mở rộng có chủ đích cho script, style, image, font và connect source thực sự cần. Nếu dùng nonce, ứng dụng phải sinh nonce ngẫu nhiên mật mã cho từng response HTML và gắn nhất quán vào header cùng script được duyệt.

Với response API chứa dữ liệu nhạy cảm:

~~~http
Cache-Control: no-store
X-Content-Type-Options: nosniff
Referrer-Policy: no-referrer
Content-Type: application/json
~~~

Không đặt CSP HTML tùy tiện trên response JSON nếu không có mục đích. Quan trọng là Content-Type đúng, không để browser sniff response thành HTML, và cache policy phù hợp với dữ liệu.

HSTS cần được đặt ở lớp đảm bảo response chỉ đi qua HTTPS. Không gửi HSTS trên kết nối HTTP rồi giả định browser sẽ bảo vệ lần truy cập hiện tại. Chỉ bật includeSubDomains khi mọi subdomain liên quan đã hỗ trợ HTTPS; preload cần quy trình đánh giá riêng vì khó thu hồi nhanh.

## 12. Security header phải có mặt trên response lỗi và redirect

Một lỗi phổ biến là middleware chỉ thêm header cho response thành công. Nhưng browser vẫn nhận response 400, 401, 403, 404, 429 hoặc 500; các response đó cũng cần header theo policy.

Kiểm tra:

- Response do controller tạo.
- Response do ControllerAdvice tạo.
- Response từ authentication entry point và access denied handler.
- Response do servlet filter hoặc gateway tạo.
- Response redirect 3xx.
- Response static content và file download.
- Response từ route không tồn tại và method không được hỗ trợ.

Đừng giả định header ở application sẽ tồn tại nếu gateway thay response hoặc tạo error page riêng. Ngược lại, nếu cả gateway và ứng dụng cùng ghi một header, kiểm tra browser nhận một giá trị nhất quán; một số header có thể bị hợp nhất theo quy tắc không mong muốn.

Với CSP, nhiều policy có thể cùng được browser áp dụng theo hướng hạn chế hơn. Vì vậy, hai lớp phát policy khác nhau không đơn giản là lớp sau ghi đè lớp trước. Chọn một owner hoặc có quy trình merge/validation rõ ràng.

## 13. CORS, CSP và security header không thay thế nhau

CORS và CSP thường được cấu hình cùng khu vực nhưng có mục đích khác nhau:

| Cơ chế | Kiểm soát |
| --- | --- |
| CORS | Browser cho JavaScript ở origin nào đọc response cross-origin |
| CSP | Browser được phép tải hoặc thực thi những loại nội dung nào |
| HSTS | Browser ưu tiên HTTPS cho host trong thời hạn policy |
| X-Content-Type-Options | Browser không tự suy đoán MIME type trong một số trường hợp |
| Referrer-Policy | Thông tin referrer được gửi trong request điều hướng/tài nguyên |
| Authentication | Danh tính người gọi |
| Authorization | Quyền trên tài nguyên và hành động |
| Output encoding | Dữ liệu có bị diễn giải thành cú pháp ở sink hay không |

Không dùng CORS để bảo vệ API khỏi mọi client; công cụ ngoài browser không bị CORS ràng buộc. Không dùng CSP để thay output encoding hoặc HTML sanitizer. Không dùng header thay authentication, authorization hay CSRF protection.

## 14. Tổ chức shared library và policy ownership

Một kiến trúc dùng chung có thể cung cấp:

- Package schema/DTO contract có version.
- Bộ parser/validator với giới hạn mặc định.
- Error response model và mapping error code.
- Logging helper có structured fields và redaction.
- Security header starter hoặc policy configuration.
- Contract test fixture và regression corpus.

Tuy nhiên, tránh tạo một thư viện khổng lồ chứa mọi quy tắc nghiệp vụ. Mỗi service cần sở hữu validation và authorization riêng cho dữ liệu mà nó xử lý. Shared library chỉ nên chứa quy tắc thực sự dùng chung, ổn định và có version.

Quy định owner:

| Thành phần | Owner chính | Trách nhiệm |
| --- | --- | --- |
| API contract/schema | API/domain owner | Định nghĩa field, semantics và version |
| Shared validation package | Platform/security engineering | Parser defaults, validator dùng chung và cập nhật dependency |
| Business validation | Service owner | Invariant nghiệp vụ và authorization |
| Error envelope | API platform | Schema lỗi, mã lỗi và quy tắc không rò rỉ |
| Security header baseline | Security/platform team | Default policy, hướng dẫn và kiểm tra drift |
| App-specific CSP/CORS | Application owner phối hợp security | Nguồn tài nguyên và origins thực sự cần |
| Gateway/edge headers | Infrastructure owner | TLS, proxy response và header ở edge |

Mỗi ngoại lệ cần owner, lý do, phạm vi, môi trường, ngày hết hạn và cách kiểm tra. Không cho phép service âm thầm vô hiệu hóa shared security defaults.

## 15. Rollout và thay đổi an toàn

Khi thay schema, error handler hoặc header policy:

1. Tạo change request và diff có version.
2. Xác định service, route, client và environment chịu ảnh hưởng.
3. Chạy schema compatibility test, negative validation test và error response test.
4. Kiểm tra header trên response success/error/redirect/preflight.
5. Deploy staging và chạy browser/API integration test.
6. Rollout canary hoặc theo nhóm service.
7. Theo dõi validation failure, error code, CSP violation và header drift.
8. Xác nhận runtime version và rollback nếu có regression.

Không mở rộng allowlist chỉ để làm mất lỗi kiểm thử. Xác định dữ liệu hoặc resource nào thực sự cần và đánh giá tác động bảo mật trước khi thay policy.

## 16. Kiểm thử kiến trúc tập trung

Kiểm thử cần xác minh từng lớp và response cuối cùng:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Schema | Thiếu field, sai type, enum lạ | Từ chối theo contract |
| Resource limits | Body lớn, JSON sâu, array quá nhiều phần tử | Bị chặn trước khi cạn tài nguyên |
| Trust boundary | Response từ service khác sai schema | Service nhận từ chối hoặc xử lý fallback an toàn |
| DTO mapping | Payload thêm role, tenant hoặc trạng thái | Không mass assign vào domain entity |
| Authorization | DTO hợp lệ nhưng caller không có quyền | Từ chối độc lập với schema validation |
| Error envelope | Validation, auth, not-found và internal error | Status và error code ổn định |
| Information disclosure | Exception có SQL, path, token hoặc stack trace | Không xuất hiện trong response công khai |
| Correlation | Request ID giả hoặc sai định dạng | Được tạo/kiểm tra theo policy |
| Header success | Response 2xx | Có header phù hợp với loại nội dung |
| Header error | Response 4xx/5xx từ nhiều lớp | Header vẫn được áp dụng nhất quán |
| Redirect | Response 3xx | Không có header mâu thuẫn hoặc thiếu ngoài policy |
| CSP | Nonce và nguồn script | Nonce riêng theo response; nguồn ngoài policy bị chặn |
| HSTS | HTTP và HTTPS endpoint | Chỉ phát HSTS qua HTTPS theo policy |
| CORS | Origin được phép/không được phép và credentials | ACAO/ACAC đúng; không phản chiếu origin tùy ý |
| Gateway integration | Gateway ghi hoặc xóa header | Browser/client nhận đúng policy cuối |
| Version drift | Service chạy schema/header policy cũ | Monitoring phát hiện version không đồng nhất |

Contract test nên chạy ở provider và consumer. Integration test cần đi qua gateway/CDN nếu đó là đường production. Với CSP, CORS và cookie, kiểm tra thêm trên browser thật vì HTTP client thông thường không thực thi đầy đủ browser security model.

## 17. Checklist triển khai

- Có nguồn contract/schema versioned và owner rõ ràng không?
- Mọi entry point có parse, giới hạn tài nguyên và validate schema không?
- DTO có tách khỏi entity/domain model và chỉ nhận field được phép không?
- Authorization và business invariant có được kiểm tra ở service sở hữu tài nguyên không?
- Error response có status, code, trace ID và field violations ổn định không?
- Response công khai có tránh stack trace, SQL, path, token, secret và raw rejected value không?
- Log nội bộ có structured fields, redaction và access control không?
- Security header baseline có owner và policy ngoại lệ có thời hạn không?
- Header có xuất hiện trên success, error, redirect và response do gateway tạo không?
- CSP nonce có được sinh theo response; HSTS chỉ phát qua HTTPS không?
- CORS có allowlist origin chính xác và xử lý credentials đúng không?
- Gateway và application có tránh phát header trùng hoặc mâu thuẫn không?
- Contract, integration và browser tests có gắn với version đang triển khai không?
- Có monitoring phát hiện schema/header policy drift giữa các service không?

Schema, error handler và security header tập trung giúp giảm cấu hình lệch nhau và tạo hợp đồng nhất quán trên toàn hệ thống. Hãy dùng schema và thư viện chung cho phần có thể chuẩn hóa, nhưng validate và authorize tại từng trust boundary; chuẩn hóa error response mà không lộ chi tiết nội bộ; và quản lý security header theo owner rõ ràng trên toàn đường response.
