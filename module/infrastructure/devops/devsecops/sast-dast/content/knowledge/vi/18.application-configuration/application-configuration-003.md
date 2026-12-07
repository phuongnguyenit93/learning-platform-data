# Phát hiện trang debug, stack trace và thông tin phiên bản bị lộ

## 1. Vì sao thông tin chẩn đoán có thể trở thành bề mặt tấn công?

Khi một API gặp lỗi, lập trình viên cần biết request đi qua controller nào, câu lệnh nào thất bại và exception phát sinh ở đâu. Trong môi trường phát triển, trang lỗi chi tiết hoặc stack trace có thể giúp tìm nguyên nhân nhanh. Nhưng nếu các chi tiết đó xuất hiện trong response công khai, người dùng không đáng tin có thể nhìn thấy **đường dẫn nội bộ, tên package, framework, thư viện, câu truy vấn, hostname, cấu hình hoặc dữ liệu nhạy cảm**.

Một trang debug còn có thể vô tình mở các chức năng vận hành: xem environment variables, cấu hình ứng dụng, loggers, thread dump, heap dump hoặc restart service. Những endpoint này rất hữu ích cho đội vận hành khi được bảo vệ đúng cách; nếu công khai hoặc phân quyền quá rộng, chúng có thể trở thành nguồn rò rỉ dữ liệu và khả năng điều khiển hệ thống.

**Thông tin phiên bản bị lộ** là một tín hiệu khác. Header `Server`, `X-Powered-By`, banner lỗi, trang mặc định hoặc metadata build có thể giúp nhận diện sản phẩm và phiên bản. Việc tiết lộ phiên bản không tự động chứng minh có lỗ hổng khai thác, nhưng có thể giúp người ngoài tập trung vào các điểm yếu đã biết. Phòng vệ thực chất vẫn là vá lỗi, giảm bề mặt quản trị và không công khai dữ liệu nội bộ.

Bài học thuộc chương **Cấu hình ứng dụng** của module `DEVSECOPS_SAST_DAST`. Nội dung hướng dẫn kết hợp **SAST** (Semgrep, CodeQL) để rà mã nguồn/cấu hình, **DAST** (OWASP ZAP) để quan sát response của ứng dụng đang chạy, và kiểm thử tích hợp để xác minh lỗi thật. Mục tiêu là phát hiện debug page, stack trace và fingerprinting không cần thiết; xử lý false positive/false negative; rồi đưa các kiểm tra phù hợp vào CI/CD.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt debug mode, diagnostic endpoint, error page và thông tin phiên bản.
2. Nhận diện dữ liệu nhạy cảm trong stack trace, exception message, HTTP headers và metadata build.
3. Cấu hình Spring Boot/Spring Security để trả lỗi công khai tối thiểu, giữ chẩn đoán chi tiết ở log nội bộ.
4. Kiểm kê và bảo vệ Spring Boot Actuator, DevTools, H2 console và các trang vận hành.
5. Kiểm tra response cuối qua gateway/proxy, không chỉ nhìn cấu hình trong source code.
6. Dùng ZAP, Semgrep và CodeQL đúng vai trò; phân loại finding và coverage gap.
7. Thiết kế regression test và quality gate CI/CD có bằng chứng.

## 2. Phân biệt các khái niệm dễ bị gọi chung là “debug”

| Khái niệm | Ý nghĩa | Ví dụ | Rủi ro nếu lộ ra ngoài |
| --- | --- | --- | --- |
| **Debug mode** | Cấu hình tăng thông tin hoặc hành vi phục vụ phát triển/chẩn đoán | Framework bật debug logging, dev server | Log quá chi tiết, chức năng phát triển hoặc lỗi cấu hình |
| **Debug page / error page** | Trang HTML hiển thị lỗi và chi tiết nội bộ | Whitelabel error page, debug toolbar | Stack trace, đường dẫn, phiên bản, dữ liệu request |
| **Stack trace** | Chuỗi lời gọi hàm dẫn đến exception | Package, class, method, line number | Tiết lộ cấu trúc và vị trí lỗi, đôi khi cả dữ liệu nhạy cảm |
| **Diagnostic/management endpoint** | API cho phép kiểm tra hoặc điều khiển runtime | `/actuator/env`, `/actuator/loggers` | Lộ secrets, cấu hình, topology hoặc thay đổi hành vi service |
| **Version fingerprinting** | Dấu hiệu nhận diện công nghệ/phiên bản | `Server`, `X-Powered-By`, banner | Hỗ trợ dò tìm điểm yếu theo phiên bản |
| **Application log** | Dữ liệu chẩn đoán được lưu phía máy chủ | Logback/Log4j, trace backend | Lộ dữ liệu nếu log không được bảo vệ; không đồng nghĩa phải gửi cho client |

**Không phải mọi cấu hình `debug=true` đều tạo một trang web hiển thị stack trace.** Ví dụ, trong Spring Boot, cờ `debug` chủ yếu làm tăng một số log chẩn đoán, trong đó có báo cáo điều kiện auto-configuration; nó không tự động bật toàn bộ Actuator endpoint hoặc tạo debug console công khai. Cần xác minh **hành vi cụ thể của framework, dependency và cấu hình đang triển khai**.

Ngược lại, một ứng dụng không bật debug mode vẫn có thể làm lộ stack trace nếu exception handler trả nguyên exception hoặc cấu hình error response cho phép đưa trace vào body.

## 3. Bản đồ bề mặt rò rỉ thông tin

Trước khi quét, lập danh sách nơi có thể trả nội dung hoặc metadata:

| Bề mặt | Ví dụ cần kiểm tra | Câu hỏi |
| --- | --- | --- |
| Trang lỗi HTML | `/error`, trang 404/500, template mặc định | Có class, stack trace, path hoặc exception message không? |
| API error response | JSON lỗi validation, lỗi DB, lỗi parser | Có trường `trace`, `exception`, `message` nội bộ hoặc SQL không? |
| HTTP response headers | `Server`, `X-Powered-By`, `X-AspNet-Version` | Có lộ sản phẩm/phiên bản không cần thiết không? |
| Diagnostic endpoints | `/actuator/*`, `/debug`, `/metrics`, `/admin` | Có endpoint nhạy cảm public hoặc thiếu authz không? |
| Tài liệu/API metadata | `/v3/api-docs`, `/swagger-ui`, `/openapi.json` | Có cần public? Có lộ internal route hoặc schema nhạy cảm không? |
| Static assets | Source maps `*.map`, comment build, package banner | Có lộ source, đường dẫn build hoặc dependency version không? |
| File cấu hình | `.env`, backup, `application*.yml`, config export | Có thể tải trực tiếp từ web root không? |
| Runtime console | H2 console, remote debug, DevTools | Có thể truy cập từ mạng hoặc user không được phép không? |
| Logging/trace | Error response, log viewer, tracing UI | Có dữ liệu secrets hoặc PII; quyền truy cập log có chặt không? |
| Infrastructure | Proxy error page, load balancer, container dashboard | Response lỗi có tiết lộ hostname, IP nội bộ hoặc phiên bản không? |

Không cần thử hàng loạt đường dẫn tùy tiện trên hệ thống ngoài phạm vi. Hãy bắt đầu từ route inventory, cấu hình ứng dụng và tài liệu triển khai được phép xem; sau đó kiểm tra các URL đã xác định trên staging.

### 3.1. Phân loại dữ liệu rò rỉ theo tác động

- **Thông tin cấu trúc:** package, class, method, line number, framework, server software.
- **Thông tin triển khai:** filesystem path, container name, internal hostname, IP, bucket, database/schema name.
- **Thông tin cấu hình:** environment variables, feature flags, connection strings, endpoint nội bộ.
- **Bí mật xác thực:** access token, refresh token, cookie, API key, password, signing secret.
- **Dữ liệu cá nhân/nghiệp vụ:** email, mã học viên, bài nộp, điểm, nội dung request hoặc response.
- **Thông tin vận hành:** log, thread dump, heap dump, health detail, dependency graph.

Không phải tất cả các nhóm đều có mức độ nghiêm trọng giống nhau. Một header tiết lộ tên server có thể là fingerprinting mức thấp; một trang `/actuator/env` trả password hoặc cloud credential là rò rỉ bí mật có tác động lớn hơn nhiều.

## 4. Stack trace và exception message bị lộ

### 4.1. Stack trace tiết lộ điều gì?

Ví dụ response lỗi **không an toàn**:

```text
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

java.lang.IllegalStateException: Cannot load submission
    at com.example.learning.SubmissionService.load(SubmissionService.java:87)
    at com.example.learning.SubmissionController.get(SubmissionController.java:42)
    at org.springframework.web.servlet.FrameworkServlet...
Caused by: org.postgresql.util.PSQLException:
    relation "student_submissions" does not exist
```

Response minh họa này tiết lộ:

- Tên class/package và cấu trúc module.
- Framework và thư viện truy cập cơ sở dữ liệu.
- Tên bảng/schema.
- Vị trí dòng mã và quan hệ giữa các lớp.
- Nguyên nhân nội bộ có thể giúp suy đoán kiến trúc.

Trong một số tình huống, exception message còn chứa SQL, giá trị tham số, đường dẫn file, URL dịch vụ, tên người dùng hoặc token. Stack trace **không phải lúc nào cũng chứa bí mật**, nhưng không nên gửi nguyên vẹn cho client vì không thể bảo đảm mọi exception đều đã được làm sạch.

### 4.2. Các nguồn gây rò rỉ thường gặp

| Nguồn | Dấu hiệu trong ứng dụng | Điều cần rà soát |
| --- | --- | --- |
| Framework error renderer | Trang lỗi mặc định hiển thị exception | Cấu hình error attributes, template và status mapping |
| `server.error.include-stacktrace=always` | Trace xuất hiện trong response Spring Boot | Đổi sang `never` cho môi trường production |
| Exception handler tự viết | `return ex.getMessage()` hoặc serialize exception | Trả mã lỗi ổn định, không trả chi tiết nội bộ |
| Debug middleware/toolbar | Trang lỗi có request headers, locals, SQL | Chỉ cài/enable trong môi trường phát triển |
| Reverse proxy | Proxy-generated 502/503 page tiết lộ phiên bản/path | Cấu hình error page/header ở edge |
| GraphQL/JSON-RPC | Error extension có stack hoặc debug metadata | Tắt debug response và kiểm tra error formatter |
| Template engine | Lỗi render có template path/line | Error template công khai phải tối giản |
| Client-side framework | Source map hoặc debug bundle public | Kiểm tra build output và quyền truy cập asset |

### 4.3. Debug log nội bộ vẫn cần bảo vệ

Không trả stack trace cho client **không có nghĩa là xóa toàn bộ chẩn đoán**. Đội phát triển vẫn cần log đủ để điều tra, nhưng log phải:

- Chỉ được truy cập bởi nhóm có quyền theo nhiệm vụ.
- Không ghi password, bearer token, cookie, API key hoặc nội dung tệp nhạy cảm.
- Có masking/redaction cho header và trường dữ liệu nhạy cảm.
- Có retention, audit truy cập và bảo vệ tính toàn vẹn.
- Có correlation/request ID để nối response công khai với log nội bộ.
- Không đưa raw user input vào log mà không kiểm soát ký tự xuống dòng hoặc log injection.

Một response công khai có thể là:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{
  "code": "INTERNAL_ERROR",
  "message": "Đã xảy ra lỗi khi xử lý yêu cầu.",
  "requestId": "req-7f31a9"
}
```

Người vận hành dùng `requestId` để tra log có quyền truy cập. ID nên được tạo/kiểm soát ở server hoặc tracing middleware; nếu nhận ID do client gửi, cần xác thực định dạng và không dùng nó làm nguồn tin cậy để quyết định quyền.

## 5. Thiết kế error handling an toàn

### 5.1. Hợp đồng lỗi công khai

Một API nên trả cấu trúc lỗi ổn định, đủ để client xử lý nhưng không tiết lộ implementation:

| Trường | Nên chứa | Tránh chứa |
| --- | --- | --- |
| `code` | Mã lỗi ổn định như `INVALID_REQUEST`, `NOT_FOUND`, `INTERNAL_ERROR` | Tên exception/class hoặc SQLSTATE nội bộ nếu không cần |
| `message` | Thông báo ngắn, phù hợp người dùng | Stack trace, raw exception message, filesystem path |
| `requestId` | ID truy vết do server quản lý | Session ID, token hoặc ID có thể dùng làm credential |
| `fieldErrors` | Tên field và lỗi validation đã chuẩn hóa | Giá trị nhạy cảm người dùng đã nhập |
| `timestamp` | Thời điểm nếu hợp đồng cần | Thông tin nội bộ không phục vụ client |

Không phải lỗi nào cũng cần cùng một schema. Hãy giữ contract rõ ràng và nhất quán; với lỗi xác thực/phân quyền, tránh để message tiết lộ tài nguyên hoặc tài khoản tồn tại khi chính sách yêu cầu che thông tin.

### 5.2. Phân biệt lỗi client và lỗi server

| HTTP status | Ý nghĩa điển hình | Response nên làm gì? |
| --- | --- | --- |
| `400 Bad Request` | Request sai cú pháp hoặc không đáp ứng schema | Trả mã lỗi validation đã chuẩn hóa |
| `401 Unauthorized` | Thiếu hoặc credential không hợp lệ | Không trả chi tiết cách kiểm tra token |
| `403 Forbidden` | Đã xác thực nhưng không có quyền | Không trả policy nội bộ hoặc thông tin tài nguyên nhạy cảm |
| `404 Not Found` | Không tìm thấy hoặc cố ý che tài nguyên trái quyền | Không tiết lộ SQL hay path |
| `409 Conflict` | Xung đột trạng thái nghiệp vụ | Trả trạng thái công khai cần thiết, không dump entity |
| `413 Content Too Large` | Request vượt giới hạn | Không trả cấu hình giới hạn nội bộ chi tiết nếu không cần |
| `415 Unsupported Media Type` | Kiểu media không được hỗ trợ | Trả loại được phép theo contract |
| `429 Too Many Requests` | Vượt rate limit | Có thể trả `Retry-After` theo policy |
| `500 Internal Server Error` | Lỗi không dự kiến phía server | Message chung + request ID |
| `502/503/504` | Gateway/service upstream lỗi hoặc timeout | Response gọn; không trả upstream stack/hostname |

Không đổi mọi lỗi thành `200 OK` để “tránh lộ thông tin”. Client và hệ thống giám sát cần status đúng để xử lý. Cần **ẩn chi tiết**, không làm sai ngữ nghĩa HTTP.

### 5.3. Spring `@RestControllerAdvice`: log nội bộ, response tối giản

Ví dụ minh họa:

```java
@RestControllerAdvice
class ApiExceptionHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiExceptionHandler.class);

    @ExceptionHandler(IllegalArgumentException.class)
    ResponseEntity<ApiError> badRequest(
            IllegalArgumentException ex,
            HttpServletRequest request) {
        String requestId = requestIdFromTrustedContext(request);
        // Không trả ex.getMessage() vì có thể chứa dữ liệu đầu vào.
        return ResponseEntity.badRequest().body(
            new ApiError("INVALID_REQUEST",
                         "Yêu cầu không hợp lệ.",
                         requestId)
        );
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> unexpected(
            Exception ex,
            HttpServletRequest request) {
        String requestId = requestIdFromTrustedContext(request);
        // Stack trace chỉ nằm trong log nội bộ có kiểm soát.
        log.error("Unhandled request failure requestId={}",
                  requestId, ex);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(new ApiError(
                "INTERNAL_ERROR",
                "Đã xảy ra lỗi khi xử lý yêu cầu.",
                requestId
            ));
    }

    private String requestIdFromTrustedContext(
            HttpServletRequest request) {
        Object value = request.getAttribute("requestId");
        return value instanceof String id ? id : "unavailable";
    }
}

record ApiError(String code, String message, String requestId) {}
```

Đây là ví dụ cấu trúc. `requestId` cần được tạo bởi filter/tracing middleware tin cậy; nếu không có, có thể tạo ID mới tại exception handler. Cần bổ sung handler riêng cho lỗi nghiệp vụ đã biết, kiểm tra quyền và logging policy. **Không log raw body, cookie, token hoặc toàn bộ đối tượng request** chỉ để điều tra exception.

Handler tổng quát không được che các lỗi nghiệp vụ có ý nghĩa hoặc vô tình biến một lỗi xác thực thành 500. Hãy để các exception đã biết được ánh xạ đúng status; chỉ exception không dự kiến mới dùng thông báo chung.

### 5.4. Không serialize exception trực tiếp

Tránh các mẫu:

```java
return ResponseEntity.internalServerError().body(ex);
```

```java
return Map.of(
    "exception", ex.getClass().getName(),
    "message", ex.getMessage(),
    "trace", ExceptionUtils.getStackTrace(ex)
);
```

Việc serialize exception có thể lộ class, cause, stack trace và thuộc tính của thư viện. Hãy chuyển sang **DTO lỗi được định nghĩa rõ** và chỉ chứa dữ liệu công khai.

## 6. Cấu hình Spring Boot cho production

### 6.1. Error attributes

Trong Spring Boot, các thuộc tính cấu hình lỗi thường dùng gồm:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-binding-errors: never
    include-exception: false
```

Ý nghĩa:

- `include-stacktrace: never`: không đưa stack trace vào error response mặc định.
- `include-message: never`: không đưa exception message vào response mặc định.
- `include-binding-errors: never`: không đưa chi tiết binding error nội bộ vào response mặc định.
- `include-exception: false`: không đưa tên exception vào response mặc định.

Các giá trị và hành vi chi tiết cần đối chiếu với **phiên bản Spring Boot đang dùng**. Đây là cấu hình của error handling mặc định; custom `@ControllerAdvice`, filter, gateway hoặc thư viện GraphQL có thể tự trả dữ liệu khác. Vì vậy phải kiểm tra response thực tế.

`server.error.whitelabel.enabled=false` chỉ tắt trang Whitelabel mặc định trong những trường hợp áp dụng; nó **không tự bảo đảm** mọi lỗi đều an toàn. Nếu tắt trang mặc định, cần có error controller/template thay thế trả nội dung tối giản.

### 6.2. Profile production riêng

Ví dụ cấu hình `application-prod.yml`:

```yaml
server:
  error:
    include-stacktrace: never
    include-message: never
    include-binding-errors: never
    include-exception: false

logging:
  level:
    root: INFO
    org.springframework: INFO

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

Đây là **điểm khởi đầu minh họa**, không phải cấu hình đầy đủ cho mọi dịch vụ. Cần kiểm tra profile production có thực sự được kích hoạt, config từ environment/secret manager có ghi đè hay không, và endpoint health có tiết lộ thông tin vượt nhu cầu. Nếu ứng dụng cần thêm endpoint quản trị, hãy đưa chúng vào **management network/port hoặc cơ chế xác thực và phân quyền riêng**, thay vì expose rộng cho mọi người.

### 6.3. `debug=true` và logging level

Trong Spring Boot, thuộc tính `debug` hoặc tham số `--debug` chủ yếu bật một số thông tin log chẩn đoán, ví dụ báo cáo điều kiện cấu hình. Nó **không đồng nghĩa** với việc tất cả error response sẽ chứa stack trace hoặc mọi Actuator endpoint trở nên public.

Tuy vậy, không nên để cấu hình debug logging rộng trong production nếu không có nhu cầu vận hành cụ thể:

- Kiểm tra `debug`, `trace` và logging level của package/framework.
- Không log authorization header, cookie, mật khẩu hoặc payload upload.
- Không bật log SQL bind values nếu chúng chứa dữ liệu nhạy cảm.
- Khi cần tăng log để điều tra sự cố, đặt phạm vi, thời gian, người phê duyệt và tự động khôi phục.
- Kiểm tra log sink, dashboard và export có phân quyền, masking và retention.

### 6.4. Profile không phải ranh giới bảo mật duy nhất

Các lỗi thường gặp:

- Dev profile vô tình được kích hoạt trong container production.
- `application-prod.yml` bị ghi đè bởi biến môi trường hoặc command line.
- CI build artifact chứa `spring-boot-devtools` hoặc cấu hình test.
- Một instance trong cụm dùng config cũ, instance khác đã cập nhật.
- Gateway trả error page riêng, không theo cấu hình Spring.

Kiểm tra **artifact, runtime profile, effective configuration và response cuối**. Không chỉ đọc file YAML rồi kết luận ứng dụng đang dùng đúng cấu hình.

## 7. Spring Boot Actuator và các endpoint chẩn đoán

### 7.1. Actuator không xấu, nhưng phải giới hạn exposure

Spring Boot Actuator cung cấp endpoint quản trị/quan sát như health, info, metrics, env, configprops, loggers, mappings, beans, conditions, threaddump hoặc heapdump tùy phiên bản, dependency và cấu hình. **Không phải tất cả endpoint đều được expose qua HTTP mặc định**; cấu hình exposure quyết định endpoint nào được công khai qua web.

Một điểm khởi đầu thận trọng:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

Nếu cần metrics cho hệ thống giám sát, cân nhắc expose trên management interface riêng hoặc qua mạng/identity đã được bảo vệ. Không mở rộng `include: "*"` chỉ để tiện debug.

### 7.2. Endpoint nhạy cảm cần kiểm kê

| Endpoint (nếu có trong phiên bản/cấu hình) | Dữ liệu hoặc khả năng | Cần bảo vệ |
| --- | --- | --- |
| `/actuator/env` | Environment/config properties, có thể chứa secrets hoặc giá trị nhạy cảm | Không public; hạn chế endpoint và quyền truy cập |
| `/actuator/configprops` | Cấu hình được bind vào bean | Chỉ nhóm vận hành cần thiết; che giá trị nhạy cảm |
| `/actuator/heapdump` | Heap dump có thể chứa token, password, dữ liệu người dùng | Không expose public; giới hạn truy cập và lưu trữ |
| `/actuator/threaddump` | Thread, stack và thông tin runtime | Management-only, hạn chế quyền và retention |
| `/actuator/loggers` | Xem/đổi logging level | Có thể thay đổi hành vi runtime; chỉ admin vận hành |
| `/actuator/mappings` | Mapping route/controller | Không public nếu không có nhu cầu |
| `/actuator/beans` | Thông tin bean và cấu trúc ứng dụng | Hạn chế cho vận hành |
| `/actuator/conditions` | Báo cáo điều kiện auto-configuration | Có thể lộ cấu trúc và cấu hình |
| `/actuator/shutdown` | Có thể yêu cầu dừng ứng dụng nếu endpoint được hỗ trợ/bật | Không expose công khai; mặc định không bật tùy tiện |
| `/actuator/health` | Trạng thái thành phần hệ thống | Giữ phản hồi tối thiểu; chi tiết chỉ cho nhóm có quyền |
| `/actuator/info` | Metadata build/git/custom info | Không đưa secrets hoặc nội dung nội bộ không cần thiết |

Tên endpoint, khả năng và điều kiện kích hoạt thay đổi theo version/module. Kiểm tra tài liệu đúng phiên bản, danh sách endpoint thực tế và config runtime; không suy luận chỉ từ một URL mẫu.

### 7.3. Health endpoint và readiness

Không nhất thiết phải tắt mọi health check. Orchestrator và load balancer có thể cần liveness/readiness để vận hành. Phân biệt:

- **Liveness:** tiến trình có còn hoạt động theo định nghĩa ứng dụng không?
- **Readiness:** instance có sẵn sàng nhận traffic không?
- **Health detail:** dependency, DB, queue, storage và thông tin nội bộ nào được trả ra?

Có thể giữ endpoint tối thiểu cho health probe nội bộ nhưng **không trả chi tiết dependency, hostname hoặc exception** cho người dùng công khai. Đặt network policy, authentication và `show-details` theo nhu cầu thật.

### 7.4. Management port/network riêng

Một số ứng dụng dùng `management.server.port` hoặc interface riêng để tách traffic quản trị. Điều đó hữu ích nhưng **không tự động bảo vệ endpoint** nếu port vẫn mở ra Internet hoặc firewall/security group cấu hình sai. Xác minh:

1. Port/interface management có chỉ reachable từ mạng vận hành được phép không?
2. Security chain có bảo vệ endpoint nhạy cảm không?
3. User/role nào có quyền xem và thay đổi?
4. Có audit việc truy cập/đổi logging level không?
5. Reverse proxy có vô tình forward management route ra public host không?

## 8. DevTools, H2 console và các tiện ích phát triển

### 8.1. Spring Boot DevTools

`spring-boot-devtools` hỗ trợ restart nhanh và các tiện ích phát triển. Nó được thiết kế chủ yếu cho môi trường development; không nên đóng gói hoặc bật các chức năng remote development trong production nếu không có một trường hợp sử dụng được đánh giá và bảo vệ riêng.

Kiểm tra:

- Dependency có được loại khỏi artifact production theo cấu hình build không?
- Có remote restart/remote debug hay secret cấu hình liên quan không?
- Có live reload hoặc debug integration đang lắng nghe trên interface public không?
- Các profile/container image có chứa dependency và config dev không?

Không nhầm việc có dependency trong file build với bằng chứng endpoint remote đã được mở. Cần xác minh dependency runtime, cấu hình và port thực tế.

### 8.2. H2 console và database console

H2 console hoặc console tương tự hữu ích trong local development, nhưng nếu public có thể cung cấp giao diện thao tác database. Với production:

- Tắt console nếu không có nhu cầu được phê duyệt.
- Không để console lắng nghe trên interface public.
- Không dùng mật khẩu yếu hoặc cấu hình database mặc định.
- Nếu phải dùng công cụ quản trị, đặt sau VPN/management network, xác thực mạnh và audit.
- Không đưa connection string/credential vào trang lỗi hoặc metadata.

Ví dụ cấu hình khi ứng dụng **không cần H2 console**:

```yaml
spring:
  h2:
    console:
      enabled: false
```

Việc tắt property chỉ có tác dụng nếu ứng dụng dùng đúng auto-configuration và profile đó đang được áp dụng; endpoint custom hoặc database console khác vẫn cần kiểm tra riêng.

### 8.3. Debugger và remote management

Remote debugger, JMX, admin console, profiler và giao diện log có thể cung cấp quyền rất mạnh. Kiểm tra port binding, firewall, authentication, network policy, certificate và audit. **Không thử kết nối hoặc thay đổi trạng thái trên hệ thống ngoài phạm vi**; dùng cấu hình và môi trường test được chủ sở hữu phê duyệt.

## 9. Thông tin phiên bản và fingerprinting

### 9.1. Những nơi có thể tiết lộ phiên bản

| Nguồn | Ví dụ | Cách kiểm tra |
| --- | --- | --- |
| HTTP header | `Server: nginx/1.x`, `X-Powered-By: ...` | Đọc response cuối từ edge và origin trong staging |
| Trang lỗi mặc định | Tên server/framework, banner | Gửi request lỗi hợp lệ trong scope |
| HTML source | Comment build, framework banner, generator tag | View source và kiểm tra asset |
| Static bundle/source map | `*.js.map`, tên package và source path | Kiểm tra artifact public và build config |
| API/version endpoint | `/version`, `/build-info`, `/actuator/info` | Xác minh nội dung và quyền truy cập |
| Documentation | Swagger/OpenAPI UI, schema, server metadata | Đánh giá nhu cầu public và dữ liệu nội bộ |
| TLS/certificate | Subject/SAN, chain, metadata certificate | Chỉ là một phần fingerprint, không phải kết luận về version |
| Package metadata | Manifest, dependency lock, build info | Kiểm tra artifact và thông tin công bố |

### 9.2. Version disclosure có phải lỗ hổng?

Không phải lúc nào cũng vậy:

- `Server: nginx` không có version cụ thể có thể là thông tin chung.
- Một trang hiển thị `Spring Boot 3.x` có thể tạo fingerprint nhưng chưa chứng minh runtime dễ khai thác.
- Nếu phiên bản thật đã hết hỗ trợ hoặc có CVE phù hợp, đó là tín hiệu cần đối chiếu với **artifact, dependency và cấu hình thực tế**.
- Nếu header cố tình giả phiên bản khác, điều đó không vá lỗ hổng và có thể làm khó vận hành/incident response.

Ưu tiên **vá và nâng cấp**, loại dependency không dùng, giới hạn endpoint quản trị và giảm banner không cần thiết. Ẩn version là giảm tín hiệu trinh sát, không phải biện pháp thay thế quản lý lỗ hổng.

### 9.3. Giảm header/banner không cần thiết

Có thể cấu hình reverse proxy hoặc server để giảm các header tiết lộ sản phẩm/phiên bản nếu không cần cho chức năng. Tuy nhiên:

- Header do CDN, load balancer, proxy và ứng dụng tạo ra có thể khác nhau.
- Không thể xóa một header ở Spring nếu proxy thêm lại sau đó.
- Một số header phục vụ debug/observability nội bộ; cần tách khỏi response public thay vì xóa mọi nơi.
- Không giả mạo version để che phần mềm chưa vá.

Hãy kiểm tra response **từ điểm nhìn của client**, và kiểm tra riêng origin nếu được phép để xác định lớp nào thêm header.

### 9.4. Source map và debug bundle

Source map JavaScript có thể giúp debug production, nhưng cũng có thể công khai source code gốc, đường dẫn thư mục, tên module và comment. Source code phía client vốn có thể được tải và phân tích; source map làm việc đó thuận tiện hơn và có thể để lộ chi tiết không định phát hành.

Quyết định theo sản phẩm:

- Nếu không cần public source map, loại khỏi artifact public hoặc lưu ở hệ thống theo dõi lỗi có quyền.
- Nếu cần upload source map cho dịch vụ monitoring, không để URL public không kiểm soát.
- Không nhúng secrets vào frontend bundle/source map; mọi dữ liệu gửi tới browser phải được xem là công khai.
- Đối chiếu source map của đúng build với artifact được deploy.

## 10. Kiểm thử lỗi và debug exposure theo ma trận

Không chỉ kiểm tra một trang `/error`. Hãy tạo **request lỗi có kiểm soát** trên staging, với dữ liệu giả và không gây side effect.

| ID | Tình huống | Kỳ vọng công khai | Điều cần xác minh |
| --- | --- | --- | --- |
| **ERR-01** | Gọi route không tồn tại | 404 gọn, không stack trace | HTML/JSON error renderer |
| **ERR-02** | Gửi JSON sai schema | 400 và field error đã chuẩn hóa | Không lộ class/validator nội bộ |
| **ERR-03** | Gửi Content-Type không hỗ trợ | 415 theo contract | Không lộ parser stack |
| **ERR-04** | Gửi ID hợp lệ về cú pháp nhưng không tồn tại | 404/response hợp đồng | Không lộ SQL/schema |
| **ERR-05** | Gọi resource trái quyền | 403 hoặc 404 theo policy | Không lộ resource existence/owner |
| **ERR-06** | Lỗi nghiệp vụ conflict | 409 và mã nghiệp vụ ổn định | Không trả entity hoặc internal exception |
| **ERR-07** | Lỗi phụ thuộc upstream được mô phỏng | 502/503/500 gọn | Không lộ upstream host/credential |
| **ERR-08** | Exception không dự kiến trong test harness | 500 chung + request ID | Stack trace chỉ ở log có quyền |
| **ERR-09** | Gửi request vượt size policy | 413 theo contract | Không lộ path temp hoặc server config |
| **ERR-10** | Lỗi upload/parser trong fixture | Lỗi công khai đã chuẩn hóa | Không trả đường dẫn file hoặc stack |
| **DBG-01** | Truy cập debug page đã biết trong scope | 404/403 hoặc không tồn tại | Không có console công khai |
| **DBG-02** | Kiểm tra Actuator env/configprops | Bị chặn hoặc chỉ management identity | Không lộ secrets/config |
| **DBG-03** | Kiểm tra heapdump/threaddump/loggers | Không public | Không có dữ liệu runtime nhạy cảm |
| **DBG-04** | Kiểm tra H2 console/devtools nếu có | Không mở trên production | Không có giao diện dev public |
| **VER-01** | Đọc response headers | Không có version/banner không cần thiết | Kiểm tra edge và origin |
| **VER-02** | Xem HTML error/static bundle | Không lộ metadata build nhạy cảm | Source map/comment/bundle |
| **VER-03** | Đọc endpoint build/info | Chỉ dữ liệu được duyệt hoặc bị hạn chế | Không có secrets/commit nội bộ ngoài policy |

Các đường dẫn cụ thể cần lấy từ inventory của hệ thống. Không thử những endpoint quản trị ngoài scope; với endpoint nhạy cảm, ưu tiên review cấu hình và test quyền trong staging thay vì gửi request phá hoại.

### 10.1. Response an toàn cần kiểm tra điều gì?

- Không có `trace`, `stackTrace`, `exception`, `cause`, `sql`, `debug` hoặc thông tin nội bộ không nằm trong contract.
- Không có filesystem path, internal hostname, database/schema, bucket hay container ID.
- Không có password, cookie, bearer token, API key hoặc PII.
- Không có stack trace HTML trong response 404/500 hoặc response JSON của API.
- Status code đúng ngữ nghĩa, không biến lỗi thành 200.
- Có request/correlation ID để đội vận hành truy vết mà không tiết lộ secrets.
- Response không bị cache công khai nếu chứa dữ liệu lỗi gắn với người dùng hoặc phiên.

Không nên chỉ tìm từ khóa `Exception` trong mọi response rồi kết luận. Một API có thể có trường `exceptionCode` được định nghĩa công khai; phải đánh giá schema, giá trị và tác động thực tế.

## 11. Thực hành kiểm tra bằng HTTP client

### 11.1. Xem headers và body của response

Trong staging được phép:

```bash
curl -sS -D response-headers.txt \
  -o response-body.txt \
  https://staging.learning.example.test/nonexistent-route
```

Lệnh lưu header và body thành hai file cục bộ. Cần bảo vệ các file đó nếu response có dữ liệu nhạy cảm; không đính kèm nguyên bản vào ticket công khai. Nếu route yêu cầu đăng nhập, dùng tài khoản test và cơ chế credential an toàn được nhóm phê duyệt; **không ghi token thật vào shell history hoặc báo cáo**.

### 11.2. Tạo lỗi có kiểm soát

Ví dụ kiểm tra request JSON sai định dạng:

```http
POST /api/test-validation HTTP/1.1
Host: staging.learning.example.test
Content-Type: application/json

{"pageSize":"not-a-number"}
```

Endpoint `/api/test-validation` là **route minh họa**. Trong hệ thống thật, chọn endpoint test hoặc trường hợp validation đã được cho phép; không gửi payload có thể tạo giao dịch, khóa tài khoản hoặc thay đổi dữ liệu.

### 11.3. Kiểm tra response cuối sau redirect

Một response đầu tiên có thể là `302 Found`, còn trang HTML cuối mới chứa stack trace hoặc banner. Khi kiểm tra redirect, ghi lại:

- URL/host từng bước và origin cuối.
- Status từng response.
- Header/body của tài liệu cuối cùng.
- Có chuyển sang trang login, WAF block hay proxy error không.
- Có thay đổi origin và chính sách credential/cookie không.

Không dùng `curl -I`/HEAD làm bằng chứng duy nhất: server có thể xử lý HEAD khác GET. Với trang HTML, kiểm tra response GET thực tế trên môi trường có quyền.

## 12. DAST với OWASP ZAP

### 12.1. ZAP có thể giúp phát hiện điều gì?

ZAP có thể:

- Thu thập response từ spider, API import và authenticated context.
- Phân tích thụ động error response, header, cookie và một số dấu hiệu rò rỉ.
- Cảnh báo các response có stack trace hoặc thông tin công nghệ/phiên bản trong phạm vi rule phù hợp.
- Lưu request/response làm bằng chứng để triage.
- Chạy baseline scan trên staging mà không chủ động tấn công sâu như một active scan tổng quát.

Tuy nhiên, ZAP **không tự biết** mọi endpoint debug nội bộ, profile đang bật, quyền cần có cho Actuator, hoặc liệu một phiên bản công khai có còn được hỗ trợ hay không. Cần đối chiếu cấu hình và tài liệu đúng version.

### 12.2. Baseline/passive và active scan

| Kiểu quét | Phù hợp cho chủ đề | Giới hạn |
| --- | --- | --- |
| Passive scan | Header, response lỗi, cookie, một số fingerprint | Chỉ phân tích response đã quan sát; không tự tạo mọi lỗi |
| Spider/AJAX spider | Khám phá route công khai và UI | Không đảm bảo thấy management endpoint/authenticated routes |
| OpenAPI import | Khám phá API operation đã khai báo | Không phát hiện endpoint không có trong spec |
| Authenticated scan | Truy cập trang sau login theo context | Nếu auth script sai, kết quả có thể chỉ là trang login |
| Active scan | Kiểm tra thêm các lỗi runtime trên target được phép | Có thể tạo tải/side effect; không cần dùng để tìm mọi trang debug |

Không chạy active scan trên production nếu chưa có phê duyệt và kế hoạch tác động. Với endpoint quản trị, dùng **review cấu hình và test quyền trong staging**; không gọi shutdown, thay logging level hoặc tải heap dump trên môi trường thật chỉ để chứng minh endpoint có tồn tại.

### 12.3. Triage cảnh báo ZAP

| Cảnh báo/quan sát | Cần xác minh | Phân loại ban đầu |
| --- | --- | --- |
| Response chứa stack trace | Có thật là response công khai? Có phải trang debug? | Confirm nếu trace nội bộ lộ cho user không được phép |
| Header `Server` có tên sản phẩm | Có version cụ thể? Có policy cấm? Có CVE phù hợp? | Fingerprinting; đánh giá mức tác động |
| Header `X-Powered-By` | Được thêm ở proxy hay app? Có cần không? | Thường là giảm thông tin, không tự là exploit |
| ZAP báo CSP/header khác | Có liên quan trực tiếp đến debug/version không? | Không gộp sai chủ đề |
| Không có alert | Đã scan đúng authenticated route/response lỗi chưa? | Không có alert trong coverage đã chạy |
| Response trả `302` tới login | Header ở trang đích sau login thế nào? | Chưa chứng minh protection của trang nhạy cảm |

Một cảnh báo có thể là true positive về **information disclosure** dù chưa chứng minh khai thác tiếp theo. Ngược lại, một header lộ tên server có thể là low-risk fingerprint chứ không phải critical chỉ vì có chữ version.

## 13. SAST: tìm đường code có thể làm lộ exception hoặc debug data

### 13.1. Các pattern cần rà soát

| Dấu hiệu trong code | Câu hỏi review | Vì sao cần ngữ cảnh? |
| --- | --- | --- |
| `ex.getMessage()` trong response | Message có chứa dữ liệu nội bộ hoặc input không tin cậy không? | Có thể là message nghiệp vụ đã chuẩn hóa |
| `printStackTrace()` | Trace có được in vào console/log không kiểm soát? | Có thể chỉ nằm trong test code; production logging cần chuẩn hóa |
| Serialize trực tiếp `Exception` | DTO có thể lộ cause/stack không? | Cần theo dõi serializer và response thực |
| `include-stacktrace=always` | Có áp cho production profile không? | Config có thể bị override |
| Debug route/controller | Có authn/authz và giới hạn mạng không? | Có thể là route nội bộ được bảo vệ |
| Actuator exposure `*` | Những endpoint nào được expose và security chain nào bảo vệ? | Có thể management interface riêng |
| Ghi header/version vào response | Có thực sự cần thiết và đã giảm chi tiết chưa? | Một số header do proxy tạo |
| Error handler trả `ex`/`cause` | Client có thể serialize object nội bộ không? | Cần xem framework converter |

### 13.2. Semgrep: rule review cho `getMessage()` trong response

Ví dụ một rule hẹp nhằm **định vị nơi cần review**:

```yaml
rules:
  - id: java.exception-message-in-response-review
    languages: [java]
    severity: WARNING
    message: >-
      Review whether exception details are exposed to an HTTP client.
      Prefer a stable public error code and keep diagnostics in protected logs.
    metadata:
      category: security
      technology: [java, spring]
    pattern: |
      return ResponseEntity.$METHOD(..., $EX.getMessage(), ...);
```

Rule minh họa có thể không match mọi overload hoặc kiểu trả response; nó cũng có thể báo false positive nếu exception message đã được chuẩn hóa và không nhạy cảm. Ngược lại, nó bỏ sót việc serialize exception qua DTO, map hoặc helper khác. Trước khi đưa vào gate, kiểm tra syntax theo phiên bản Semgrep, tạo test dương/âm và tinh chỉnh theo codebase.

Một lệnh khảo sát sau khi lưu rule trong repository:

```bash
semgrep scan --config rules/java-error-disclosure.yml \
  --json --output semgrep-error-review.json .
```

Tên `rules/java-error-disclosure.yml` là đường dẫn ví dụ do nhóm tự tạo. Không coi mọi match là lỗ hổng đã xác nhận.

### 13.3. Semgrep: tìm cấu hình stack trace

Một quy tắc review có thể tìm cấu hình rủi ro trong YAML:

```yaml
rules:
  - id: spring-boot-stacktrace-always-review
    languages: [generic]
    severity: WARNING
    message: >-
      Review server.error.include-stacktrace=always and ensure
      this setting is not active for externally reachable production services.
    paths:
      include:
        - "**/*.yml"
        - "**/*.yaml"
        - "**/*.properties"
    pattern-regex: "(?i)server\\.error\\.include-stacktrace\\s*[:=]\\s*always"
```

Đây là kiểm tra chuỗi cấu hình đơn giản: có thể không nhận ra giá trị đến từ environment variable, config server, command line hoặc profile override; cũng có thể báo trên file test/dev. Cần xác minh **effective runtime config** và response cuối.

### 13.4. CodeQL và source-to-sink

CodeQL có thể giúp lần theo dữ liệu từ exception hoặc request tới response writer/serializer nếu query và model framework hỗ trợ. Có thể rà:

- Exception message/stack trace đi tới response body hoặc template render.
- Input không tin cậy đi tới HTML error page.
- Debug/admin controller trả environment/configuration.
- API nhận request tạo thông tin lỗi có thể phản chiếu dữ liệu nhạy cảm.
- Các cấu hình trong source được query hoặc custom query kiểm tra.

Tuy nhiên, CodeQL không tự biết **profile production nào đang active**, proxy có thêm header gì hoặc Actuator có bị firewall chặn không. Database phải chứa đúng module và build; query suite cần phù hợp. Runtime config, ZAP và HTTP integration test vẫn cần thiết.

### 13.5. Không nhầm lỗi SQL injection với information disclosure

Một SQL error có thể lộ cấu trúc DB, nhưng:

- **SQL injection** là khả năng điều khiển truy vấn ngoài ý muốn.
- **Verbose SQL error disclosure** là thông tin nội bộ bị trả cho client.

Hai vấn đề có thể cùng tồn tại nhưng cần finding và cách sửa riêng. Một truy vấn an toàn bằng prepared statement vẫn có thể trả exception SQL chi tiết; một response lỗi đã được làm sạch cũng không chứng minh truy vấn không thể bị injection.

## 14. Phân biệt true positive, false positive và coverage gap

| Quan sát | Phân loại phù hợp ban đầu | Bằng chứng cần có |
| --- | --- | --- |
| User không có quyền nhận được stack trace có filesystem path | **True positive** nếu response công khai được xác minh | Request/response đã khử nhạy cảm, route, role |
| ZAP báo thiếu `X-Powered-By`, nhưng header không xuất hiện trong response cuối | **False positive hoặc stale evidence** | Lặp lại đúng build/host và xem raw response |
| ZAP không báo Actuator, nhưng route chưa được authenticated scan | **Coverage gap** | Context/authentication và route inventory |
| Semgrep thấy `getMessage()`, nhưng message là mã lỗi đã chuẩn hóa | Có thể **false positive của rule** | Code path và response thực tế |
| Semgrep không báo, nhưng handler serialize exception object | Có thể là **false negative của rule cụ thể** nếu rule có mục tiêu bao phủ mẫu đó | Test rule và response |
| `Server` tiết lộ tên proxy nhưng version đã được ẩn | **Fingerprinting** mức độ cần đánh giá | Policy, version thực tế, exposure và CVE phù hợp |
| `/actuator/health` trả `UP` và tên component nội bộ | **Information disclosure** nếu vượt contract | Cấu hình health details và quyền truy cập |
| Stack trace chỉ ở log được bảo vệ, response trả mã chung | Thường là **hành vi đúng** | Kiểm tra log ACL/masking và response |
| Trang lỗi chỉ có request ID, không có chi tiết | Thường là **hành vi đúng** | Request ID có truy vết nội bộ, không phải credential |

**False negative** chỉ nên gán cho một rule/phương pháp được kỳ vọng phát hiện đúng loại lỗi trong scope đã chạy. Nếu ZAP không truy cập được route quản trị, đó trước tiên là **not tested/coverage gap**, không phải bằng chứng rule ZAP bỏ sót.

### 14.1. Quy trình triage

1. Gắn finding với đúng build/commit, môi trường, hostname, route và thời điểm.
2. Xác minh response cuối đến client có thật sự chứa thông tin bị cảnh báo.
3. Xác định lớp tạo response: Spring, gateway, reverse proxy, CDN hay một service khác.
4. Phân loại dữ liệu lộ: version chung, đường dẫn, cấu hình, secret, PII hay khả năng điều khiển runtime.
5. Đọc code/config và effective runtime profile; không suy luận chỉ từ file cấu hình.
6. Đánh giá ai truy cập được: public, user đã đăng nhập, role thấp hay management identity.
7. Xác minh tác động và phạm vi; redact dữ liệu nhạy cảm trong bằng chứng.
8. Kết luận `confirmed`, `false_positive`, `needs_investigation`, `coverage_gap` hoặc `fixed_and_retested`.
9. Thêm regression test và chỉ đóng finding sau khi chạy lại đúng build đã sửa.

### 14.2. Không đưa secrets vào bằng chứng

Nếu response vô tình chứa token/password, **không sao chép giá trị đó vào ticket/chat/log mới**. Bảo vệ artifact gốc theo quy trình incident, thu hồi/rotate credential nếu cần, rồi tạo bản sao đã redacted để phân tích. Đường dẫn heapdump/config dump phải được xem là tài liệu nhạy cảm vì có thể chứa nhiều dữ liệu hơn những gì scanner hiển thị.

## 15. Kiểm thử tự động với Spring MockMvc

### 15.1. Xác minh error response không có trace

Ví dụ minh họa:

```java
@SpringBootTest
@AutoConfigureMockMvc
class ErrorDisclosureTests {
    @Autowired
    MockMvc mockMvc;

    @Test
    void unknownRouteDoesNotExposeStackTrace() throws Exception {
        mockMvc.perform(get("/route-that-does-not-exist"))
            .andExpect(status().isNotFound())
            .andExpect(content().string(
                not(containsString("at com.example."))
            ))
            .andExpect(content().string(
                not(containsString("java.lang."))
            ));
    }
}
```

Đây là một **ví dụ smoke test**, không phải cách kiểm tra đầy đủ. Nó giả định ứng dụng trả 404 với body có thể đọc; nếu error page có cấu trúc khác, dùng JSONPath/HTML assertion phù hợp. Từ khóa tìm kiếm không bao phủ mọi dạng rò rỉ; cần kiểm tra schema lỗi và các trường nhạy cảm đã biết.

### 15.2. Kiểm tra API error contract

Nếu ứng dụng có `ApiError(code, message, requestId)`:

```java
@Test
void internalErrorReturnsSafePublicContract() throws Exception {
    mockMvc.perform(get("/api/test/trigger-controlled-error"))
        .andExpect(status().isInternalServerError())
        .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
        .andExpect(jsonPath("$.requestId").isNotEmpty())
        .andExpect(jsonPath("$.trace").doesNotExist())
        .andExpect(jsonPath("$.exception").doesNotExist());
}
```

`/api/test/trigger-controlled-error` là route test giả định, chỉ nên tồn tại trong test harness hoặc được bảo vệ nghiêm ngặt. Không tạo một endpoint public chuyên kích hoạt lỗi trong production để phục vụ kiểm thử. Với test controller advice, có thể gọi trực tiếp test fixture thay vì thêm route.

### 15.3. Test headers và management exposure

Có thể kiểm tra header và endpoint health:

```java
@Test
void sensitiveManagementEndpointsAreNotPublic() throws Exception {
    mockMvc.perform(get("/actuator/env"))
        .andExpect(status().isForbidden());
}
```

Kỳ vọng có thể là 404 hoặc 403 tùy cấu hình và endpoint không được expose. Nếu endpoint được phục vụ trên **management port riêng**, MockMvc của application port không chứng minh port riêng đã đóng; cần kiểm tra deployment/network integration.

Không ép một status cụ thể nếu policy đã chọn che endpoint bằng 404; tiêu chí chính là **không truy cập được trái quyền và không lộ nội dung nhạy cảm**.

## 16. Tích hợp kiểm tra vào CI/CD

### 16.1. Phân tầng theo nơi phát hiện tốt nhất

| Giai đoạn | Kiểm tra | Mục tiêu |
| --- | --- | --- |
| **Pull request** | Semgrep/CodeQL rà exception response, debug config, route quản trị | Phát hiện sớm pattern trong source |
| **Unit test** | Error handler, DTO, status mapping, config parsing | Đảm bảo response contract an toàn |
| **Integration test** | Spring Security, Actuator, management port, profile production | Kiểm tra effective configuration trong app |
| **Staging DAST** | ZAP baseline/passive trên authenticated routes và error scenarios | Quan sát response thực qua proxy |
| **Deployment validation** | HTTP header/banner/error smoke tests trên build đã deploy | Phát hiện khác biệt giữa source và runtime |
| **Theo lịch** | Review endpoint inventory, dependency versions, source maps và management exposure | Bắt drift cấu hình |
| **Sau khắc phục** | Reproduce finding và chạy lại regression test | Chứng minh sửa đúng nguyên nhân |

### 16.2. Tách execution health, coverage và finding

| Trạng thái | Ý nghĩa | Quyết định CI |
| --- | --- | --- |
| Scanner/test completed, route coverage đủ, không có finding vượt policy | Đã kiểm tra phạm vi dự kiến | Có thể pass trong phạm vi đã công bố |
| Scanner completed nhưng chưa vào được route authenticated | Coverage thiếu | Không coi `0 alerts` là pass toàn hệ thống |
| ZAP/runner lỗi hoặc bị hủy | Không có kết quả tin cậy cho phần chưa chạy | Báo tool error/canceled, xử lý theo policy |
| Có stack trace/secret được xác minh trong response public | Finding bảo mật | Gate theo severity và chính sách release |
| Header version lộ nhưng không có tác động rõ | Fingerprinting/low-risk candidate | Triage theo policy, không thổi phồng |
| Test error handler thất bại | Regression của ứng dụng | Chặn merge/deploy theo quality gate |

### 16.3. Mẫu metadata báo cáo

```yaml
assessment_id: "APP-CONFIG-STAGING-EXAMPLE-003"
service: "learning-web-example"
environment: "staging"
build: "commit-under-test"
scope:
  routes:
    - "/login"
    - "/teacher/grades"
    - "/api/reports"
    - "/actuator/health"
  authenticated_roles:
    - "student-test"
    - "teacher-test"
execution:
  sast: "completed"
  dast: "completed"
  runtime_config_check: "completed"
coverage:
  public_error_responses: "verified"
  authenticated_error_responses: "verified"
  management_endpoints: "partial"
  proxy_generated_errors: "not_tested"
findings:
  confirmed: 0
  suspected: 1
  false_positive: 1
release_gate: "coverage_incomplete"
owner: "application-security-team"
follow_up: "verify management network and proxy error pages"
```

Đây là dữ liệu **minh họa**. `management_endpoints: partial` không thể được coi là hoàn tất chỉ vì ZAP không báo alert. Report thực tế nên gắn version công cụ/ruleset, thời điểm, cấu hình profile và artifact có quyền truy cập; không lưu raw stack trace có secrets trong báo cáo phát hành.

### 16.4. Quality gate không chỉ dựa vào số alert

Một gate đáng tin cần trả lời:

1. **Đúng build chưa?** SAST, DAST và runtime config phải gắn với cùng commit/artifact hoặc nêu rõ khác biệt.
2. **Đúng route chưa?** Error page, authenticated API và management route phải nằm trong inventory.
3. **Đã kiểm tra response cuối chưa?** Proxy/CDN có thể thêm hoặc thay header/error page.
4. **Có finding đã xác minh không?** Phân biệt stack trace/secret với fingerprinting chung.
5. **Có khoảng trống không?** Auth failure, route không reachable, tool error và skipped test phải hiển thị rõ.
6. **Có ngoại lệ không?** Owner, lý do, thời hạn và biện pháp bù trừ cần được phê duyệt.

## 17. Case study: stack trace lộ qua API nhưng không qua trang chủ

### 17.1. Bối cảnh giả định

Trang chủ `/` trả HTML tối giản và không có lỗi. API `/api/submissions/{id}` khi nhận ID không hợp lệ lại trả JSON chứa:

```json
{
  "error": "org.springframework.dao.InvalidDataAccessApiUsageException",
  "message": "could not execute query ...",
  "trace": "at com.example.learning.SubmissionRepository..."
}
```

ZAP passive scan chỉ crawl trang chủ và không có alert. Đội phát triển ban đầu nghĩ rằng error page đã được cấu hình an toàn.

### 17.2. Phân tích đúng phạm vi

| Quan sát | Điều có thể kết luận | Điều chưa được kết luận |
| --- | --- | --- |
| Trang chủ không lộ trace | Route `/` có response không chứa trace | API authenticated không lộ |
| ZAP không có alert | Trong response đã quan sát không có alert | API error path đã được test |
| API trả trường `trace` | Có dấu hiệu information disclosure | Chưa biết ai truy cập được và dữ liệu thực tế |
| Stack trace có package/repository | Cấu trúc nội bộ bị lộ | Chưa chứng minh có thể khai thác code execution |

### 17.3. Xác minh và sửa

1. Dùng tài khoản test được phép gọi API với ID fixture không hợp lệ.
2. Xác nhận response cuối thực sự có `trace`, exception class hoặc SQL detail.
3. Xác định nguồn tạo JSON: custom exception handler, framework converter hay gateway.
4. Sửa API error DTO, chỉ trả mã lỗi chung và request ID.
5. Log stack trace phía server trong hệ thống log có quyền truy cập và masking.
6. Thêm MockMvc regression test cho error response, cả 400/404/500.
7. Chạy ZAP authenticated scan hoặc API test trên route tương ứng.
8. Xác minh management/error route khác không có cùng lỗi và kiểm tra deployment config.

Không cần cố khai thác stack trace để chứng minh lỗi information disclosure. Nếu response public đã chứa thông tin nội bộ không cần thiết, đó là finding có thể xác minh trực tiếp; mức độ ảnh hưởng được đánh giá theo nội dung, khả năng truy cập và bối cảnh.

## 18. Bài tập thực hành

### Tình huống A: cấu hình stack trace

```yaml
server:
  error:
    include-stacktrace: always
```

**Câu hỏi:** có chắc mọi response đều lộ trace?

**Đáp án định hướng:** Chưa. Cần biết profile/runtime config, loại error renderer và custom handler. Tuy nhiên `always` là cấu hình rủi ro cho ứng dụng public và cần sửa/đánh giá.

### Tình huống B: debug flag

```properties
debug=true
```

**Câu hỏi:** có nghĩa Actuator `/env` đã public?

**Đáp án định hướng:** Không. Debug flag trong Spring Boot chủ yếu ảnh hưởng diagnostic logging; Actuator exposure và network/security là cấu hình riêng. Vẫn cần kiểm tra log level và các endpoint.

### Tình huống C: chỉ có health endpoint

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
```

**Câu hỏi:** đã đủ để khẳng định mọi management endpoint an toàn?

**Đáp án định hướng:** Đây là cấu hình exposure thận trọng, nhưng cần kiểm tra runtime profile, endpoint custom, management port/network và response thực tế.

### Tình huống D: ZAP báo `Server` header

**Câu hỏi:** có thể lập tức đánh mức Critical?

**Đáp án định hướng:** Không. Xác định có version cụ thể không, phần mềm có bị ảnh hưởng bởi CVE phù hợp không, header có public không và tác động thực tế. Ưu tiên vá phần mềm; giảm banner là biện pháp bổ trợ.

### Tình huống E: SAST không tìm thấy `getMessage()`

**Câu hỏi:** có thể kết luận exception không bị lộ?

**Đáp án định hướng:** Không. Có thể serialize exception object, dùng map/helper hoặc framework error attributes. Cần kiểm tra response runtime và query/rule coverage.

## 19. Checklist trước khi bàn giao

- [ ] Có inventory route HTML/API/error/management và xác định route public/authenticated.
- [ ] Error response không chứa stack trace, exception class, SQL, filesystem path, hostname hoặc secrets.
- [ ] Error contract dùng mã lỗi ổn định, thông báo phù hợp và request ID an toàn.
- [ ] Exception chi tiết chỉ được log ở hệ thống nội bộ có ACL, masking, retention và audit.
- [ ] Không serialize trực tiếp `Exception`, `Throwable` hoặc debug object ra HTTP.
- [ ] Spring Boot `server.error.*` được cấu hình phù hợp cho production profile.
- [ ] Profile production thực sự active; environment/command line/config server không ghi đè ngoài ý muốn.
- [ ] Debug/trace logging được giới hạn; không log token, cookie, password hoặc body nhạy cảm.
- [ ] Actuator exposure được allowlist; endpoint nhạy cảm không public và có security/network control.
- [ ] Health/readiness trả tối thiểu thông tin cần thiết, không lộ component/hostname/credential.
- [ ] DevTools, H2 console, remote debugger và admin console không bật công khai trong production nếu không được phê duyệt.
- [ ] Management port/network được bảo vệ độc lập; không dựa vào port khác để mặc định an toàn.
- [ ] `Server`, `X-Powered-By`, banner và build metadata được đánh giá; không giả mạo version thay cho vá lỗi.
- [ ] Source map và debug bundle được quản lý theo policy; không chứa secrets.
- [ ] Đã kiểm tra response cuối qua CDN/proxy, redirect và trang lỗi do hạ tầng tạo.
- [ ] ZAP có authenticated coverage phù hợp; không tính route login/blocked là đã test.
- [ ] Semgrep/CodeQL quét đúng module; finding được xác minh theo source path và response thực tế.
- [ ] Có MockMvc/integration tests cho lỗi validation, 404, 403, 500 và management exposure.
- [ ] False positive, false negative của rule cụ thể, coverage gap và risk acceptance được phân loại rõ.
- [ ] CI/CD phân biệt scan incomplete/tool error với finding bảo mật; không pass chỉ vì `0 alerts`.
- [ ] Report có build, môi trường, route, owner và bằng chứng đã khử nhạy cảm.

**Ghi nhớ:** Debug và thông tin chẩn đoán giúp đội phát triển vận hành ứng dụng, nhưng không nên trở thành dữ liệu công khai. Hãy trả **error contract tối giản** cho client, giữ stack trace trong log được bảo vệ, giới hạn Actuator/console và giảm banner phiên bản không cần thiết. SAST tìm đường mã có thể làm lộ chi tiết; DAST/ZAP quan sát response đang chạy; integration test và kiểm tra cấu hình chứng minh profile, proxy và management network thực sự được bảo vệ. Chỉ kết hợp các bằng chứng đó mới giúp quality gate CI/CD phát hiện đúng lỗi mà không nhầm fingerprinting hoặc coverage gap với lỗ hổng đã xác nhận.
