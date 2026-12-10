# Giữ mã HTTP, header, cookie và session trong adapter giao tiếp

HTTP là giao thức ở **vòng ngoài**. Status code, header, cookie, request/response object và API web framework giúp trình duyệt với máy chủ trao đổi dữ liệu; chúng không phải ngôn ngữ của chính sách nghiệp vụ. Trong Clean Architecture, **HTTP adapter** nhận những chi tiết đó, chuyển thành input trung lập cho Application, rồi chuyển kết quả Use Case thành HTTP response.

Một Use Case nên hiểu “học viên A muốn ghi danh khóa học B” và kết quả “đã ghi danh”, “khóa học không tồn tại” hoặc “không có quyền”. Nó không cần biết request dùng POST, cookie tên gì, header Authorization ra sao hay phải trả 409 hoặc 403.

Bài thuộc chương **API và giao diện** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu module là tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**, thông qua Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc. Bài tập trung vào **“Giữ mã HTTP, header, cookie và session trong adapter giao tiếp”**.

## 1. HTTP adapter là ranh giới hai chiều

~~~mermaid
flowchart LR
    CLIENT["Browser / API Client"] --> HTTP["HTTP Adapter<br/>Controller / Filter"]
    HTTP --> INPUT["EnrollLearnerUseCase<br/>Input Port"]
    INPUT --> UC["EnrollLearnerInteractor"]
    UC --> DOMAIN["Enrollment / Course<br/>Domain"]
    UC --> PORT["Enrollment Port"]
    PORT --> DB["Persistence Adapter"]
    UC --> RESULT["Application Result"]
    RESULT --> HTTP
    HTTP --> RESPONSE["HTTP Status / Headers / JSON / Cookie"]
    RESPONSE --> CLIENT
~~~

Adapter đảm nhiệm:

- **Inbound:** đọc method, path, query, headers, cookies, body và danh tính đã xác thực; parse định dạng giao thức; tạo Application input.
- **Outbound:** nhận Application result; chọn status code; tạo response DTO; thiết lập headers/cookie; serialize body.

Application chỉ nhận **dữ liệu có ý nghĩa đối với Use Case** và trả **kết quả có ý nghĩa đối với caller**. Không đưa `HttpServletRequest`, `ResponseEntity`, `HttpHeaders`, `Cookie` hoặc `SecurityContextHolder` qua ranh giới.

## 2. Chi tiết HTTP và dữ liệu trung lập

| Chi tiết HTTP | Xử lý ở adapter | Có thể chuyển thành |
| --- | --- | --- |
| POST /courses/{id}/enrollments | Route/method mapping | courseId |
| JSON request body | Deserialize, kiểm tra cú pháp | EnrollLearnerCommand |
| Cookie `__Host-session=...` | Đọc cookie, trích credential | Actor identity hoặc SessionCredential |
| Authorization: Bearer ... | Parse scheme/token, xác minh | Principal/actor identity |
| If-Match: "v7" | Parse ETag | expectedVersion = 7 |
| Accept-Language | Thương lượng nội dung | Locale nếu chính sách ứng dụng cần |
| X-Request-Id | Correlation/tracing | Request context trung lập nếu cần audit |
| Cache-Control, ETag | HTTP cache policy | Version/cache metadata nếu cần |
| Set-Cookie | Tạo cookie và security flags | Session credential do ứng dụng cấp |

Không phải mọi header đều cần đi vào Application. Tracing ID có thể ở logging context; If-Match có thể thành expected version; ngôn ngữ có thể chỉ phục vụ Presenter. **Chỉ chuyển dữ liệu thực sự cần cho quyết định Use Case.**

## 3. Domain và Application không import web framework

~~~java
// PHẢN VÍ DỤ: Application phụ thuộc Spring Web.
public class EnrollLearnerService {
    public ResponseEntity<?> enroll(
            HttpServletRequest request, String courseId) {
        String session = request.getHeader("X-Session");
        // Đọc cookie/header, kiểm tra quyền, ghi database...
        return ResponseEntity.status(201).build();
    }
}
~~~

Dù tên class là `Service`, Use Case vẫn phụ thuộc Spring MVC, header naming, status code và framework request context. Nếu đổi sang CLI, message consumer hoặc GraphQL, phần nghiệp vụ phải viết lại.

Cách đúng: **Controller/Filter dịch giao thức**, Use Case nhận input thuần Java. Dependency Rule được bảo vệ bằng import direction, không phải bằng cách đổi tên class.

## 4. Application contract: actor và command, không phải request HTTP

Ví dụ học viên ghi danh khóa học. Application cần biết **ai đang thực hiện** và **khóa học nào**; không cần biết actor được nhận diện từ cookie hay bearer token.

~~~java
// application/model/LearnerId.java
package com.acme.learning.application.model;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("LEARNER_ID_REQUIRED");
        }
        value = value.trim();
    }
}
~~~

~~~java
// application/model/EnrollLearnerCommand.java
package com.acme.learning.application.model;

public record EnrollLearnerCommand(
        LearnerId actorId,
        String courseId) {}
~~~

~~~java
// application/model/EnrollLearnerResult.java
package com.acme.learning.application.model;

public sealed interface EnrollLearnerResult
        permits EnrollLearnerResult.Enrolled,
                EnrollLearnerResult.CourseNotFound,
                EnrollLearnerResult.AlreadyEnrolled,
                EnrollLearnerResult.Forbidden,
                EnrollLearnerResult.CourseFull {
    record Enrolled(String enrollmentId) implements EnrollLearnerResult {}
    record CourseNotFound() implements EnrollLearnerResult {}
    record AlreadyEnrolled() implements EnrollLearnerResult {}
    record Forbidden() implements EnrollLearnerResult {}
    record CourseFull() implements EnrollLearnerResult {}
}
~~~

`LearnerId` là định danh trung lập, không phải cookie, session ID hay Spring Authentication. Nếu Use Case cần kiểm tra actor có quyền thao tác, chính sách đó vẫn phải được thực hiện trong Application/Domain bằng identity và các port cần thiết.

## 5. Input port và Interactor

~~~java
// application/port/in/EnrollLearnerUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface EnrollLearnerUseCase {
    EnrollLearnerResult execute(EnrollLearnerCommand command);
}
~~~

~~~java
// application/port/out/EnrollCoursePort.java
package com.acme.learning.application.port.out;

import com.acme.learning.application.model.LearnerId;

public interface EnrollCoursePort {
    EnrollmentAttempt enroll(LearnerId learnerId, String courseId);
}
~~~

~~~java
// application/port/out/EnrollmentAttempt.java
package com.acme.learning.application.port.out;

public sealed interface EnrollmentAttempt
        permits EnrollmentAttempt.Created,
                EnrollmentAttempt.MissingCourse,
                EnrollmentAttempt.Duplicate,
                EnrollmentAttempt.Full {
    record Created(String enrollmentId) implements EnrollmentAttempt {}
    record MissingCourse() implements EnrollmentAttempt {}
    record Duplicate() implements EnrollmentAttempt {}
    record Full() implements EnrollmentAttempt {}
}
~~~

~~~java
// application/usecase/EnrollLearnerInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import com.acme.learning.application.port.out.*;

public final class EnrollLearnerInteractor
        implements EnrollLearnerUseCase {
    private final EnrollCoursePort enrollments;

    public EnrollLearnerInteractor(EnrollCoursePort enrollments) {
        this.enrollments = enrollments;
    }

    @Override
    public EnrollLearnerResult execute(EnrollLearnerCommand command) {
        if (command == null || command.actorId() == null ||
                command.courseId() == null ||
                command.courseId().isBlank()) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }

        EnrollmentAttempt attempt = enrollments.enroll(
                command.actorId(), command.courseId().trim());

        if (attempt instanceof EnrollmentAttempt.Created created) {
            return new EnrollLearnerResult.Enrolled(created.enrollmentId());
        }
        if (attempt instanceof EnrollmentAttempt.MissingCourse) {
            return new EnrollLearnerResult.CourseNotFound();
        }
        if (attempt instanceof EnrollmentAttempt.Duplicate) {
            return new EnrollLearnerResult.AlreadyEnrolled();
        }
        if (attempt instanceof EnrollmentAttempt.Full) {
            return new EnrollLearnerResult.CourseFull();
        }
        throw new IllegalStateException("UNHANDLED_ENROLLMENT_ATTEMPT");
    }
}
~~~

Port và Interactor không có tham số HttpServletRequest, Cookie, HttpStatus hoặc ResponseEntity. Cùng Use Case có thể được gọi từ HTTP Controller, CLI hoặc message handler.

Ví dụ rút gọn việc tải Course và kiểm tra quyền để tập trung vào boundary. Hệ thống thực cần bảo vệ capacity/duplicate bằng transaction, constraint hoặc concurrency policy phù hợp.

## 6. Controller dịch HTTP thành Application input

Controller nhận request DTO, lấy actor đã được authentication boundary xác minh và gọi input port.

~~~java
// adapter/in/web/dto/EnrollLearnerHttpRequest.java
package com.acme.learning.adapter.in.web.dto;

public record EnrollLearnerHttpRequest(String courseId) {}
~~~

~~~java
// adapter/in/web/AuthenticatedActor.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.application.model.LearnerId;

public record AuthenticatedActor(LearnerId learnerId) {}
~~~

~~~java
// adapter/in/web/EnrollmentHttpResponse.java
package com.acme.learning.adapter.in.web;

public record EnrollmentHttpResponse(String enrollmentId) {}
~~~

~~~java
// adapter/in/web/EnrollLearnerController.java
package com.acme.learning.adapter.in.web;

import com.acme.learning.adapter.in.web.dto.EnrollLearnerHttpRequest;
import com.acme.learning.application.model.*;
import com.acme.learning.application.port.in.EnrollLearnerUseCase;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/courses")
public final class EnrollLearnerController {
    private final EnrollLearnerUseCase useCase;

    public EnrollLearnerController(EnrollLearnerUseCase useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{courseId}/enrollments")
    public ResponseEntity<?> enroll(
            @PathVariable String courseId,
            @RequestBody EnrollLearnerHttpRequest body,
            @org.springframework.security.core.annotation.AuthenticationPrincipal
            AuthenticatedActor actor) {

        if (body == null || !courseId.equals(body.courseId())) {
            return ResponseEntity.badRequest().build();
        }

        EnrollLearnerResult result = useCase.execute(
                new EnrollLearnerCommand(actor.learnerId(), courseId));

        if (result instanceof EnrollLearnerResult.Enrolled enrolled) {
            return ResponseEntity.status(201)
                    .body(new EnrollmentHttpResponse(enrolled.enrollmentId()));
        }
        if (result instanceof EnrollLearnerResult.CourseNotFound) {
            return ResponseEntity.notFound().build();
        }
        if (result instanceof EnrollLearnerResult.AlreadyEnrolled ||
                result instanceof EnrollLearnerResult.CourseFull) {
            return ResponseEntity.status(409).build();
        }
        if (result instanceof EnrollLearnerResult.Forbidden) {
            return ResponseEntity.status(403).build();
        }
        throw new IllegalStateException("UNMAPPED_APPLICATION_RESULT");
    }
}
~~~

`@AuthenticationPrincipal` là cơ chế Spring ở inbound adapter. `AuthenticatedActor` là object trung lập được adapter tạo ra; không chuyển `Authentication` hoặc `SecurityContext` vào Interactor.

Controller chỉ map Forbidden thành HTTP 403; nó không tự kết luận actor có quyền hay không. **Authentication xác minh danh tính; authorization nghiệp vụ kiểm tra actor có được thực hiện hành động trên tài nguyên không.**

## 7. Status code thuộc HTTP adapter

| Application result | HTTP thường dùng | Ý nghĩa |
| --- | --- | --- |
| Enrolled | 201 Created | Tạo tài nguyên ghi danh |
| CourseNotFound | 404 Not Found | Không tìm thấy tài nguyên |
| AlreadyEnrolled | 409 Conflict | Xung đột trạng thái |
| CourseFull | 409 Conflict | Không thể ghi danh do sức chứa |
| Forbidden | 403 Forbidden | Đã xác thực nhưng không có quyền |
| Thiếu/sai credential | 401 Unauthorized | Chưa xác thực |
| JSON sai cú pháp | 400 Bad Request | Request không hợp lệ |
| Lỗi kỹ thuật không dự kiến | 500 Internal Server Error | Error boundary xử lý |

Đây là mapping gợi ý, không phải luật bất biến. API có thể dùng 422 cho validation hoặc 404 để không tiết lộ tài nguyên. **Không đưa số 201, 404, 409 vào enum Domain**; nếu đổi sang CLI/GraphQL, mapping sẽ khác mà Use Case giữ nguyên.

Khi mapping phức tạp, tách `EnrollLearnerHttpMapper`, `HttpStatusMapper` hoặc `ApiExceptionHandler`. Với một endpoint đơn giản, switch trong Controller có thể đủ; không tạo class chỉ để chuyển một dòng không có giá trị.

## 8. Header request: parse tại biên, truyền ý nghĩa trung lập

Header có thể mang dữ liệu cần cho Use Case, nhưng **tên và cú pháp header vẫn thuộc HTTP**.

Ví dụ `If-Match: "7"` biểu thị client muốn cập nhật trên version 7. Adapter parse thành `expectedVersion = 7`; Application không cần biết header tên If-Match.

~~~java
// adapter/in/web/UpdateCourseController.java — minh họa
@PutMapping("/courses/{courseId}")
public ResponseEntity<?> update(
        @PathVariable String courseId,
        @RequestHeader("If-Match") String ifMatch,
        @RequestBody UpdateCourseHttpRequest body) {

    long expectedVersion;
    try {
        expectedVersion = parseStrongVersionEtag(ifMatch);
    } catch (IllegalArgumentException ex) {
        return ResponseEntity.badRequest().build();
    }

    UpdateCourseResult result = useCase.execute(
        new UpdateCourseCommand(
            new CourseId(courseId), expectedVersion, body.title()
        )
    );

    // Adapter map VersionConflict thành 409 hoặc 412 theo API contract.
    return responseMapper.toResponse(result);
}
~~~

Application nhận expected version, không nhận If-Match. Những header khác:

- `Accept-Language`: chuyển locale nếu chính sách ứng dụng cần; nếu chỉ dịch thông báo HTTP thì giữ ở Presenter.
- `X-Request-Id`: thường dùng correlation/tracing; không cần đưa vào mọi command.
- `Cache-Control`, `ETag`, `Vary`: thuộc HTTP caching/presentation boundary.
- `Authorization`: adapter xác minh credential, không đưa raw header xuống Domain.
- `Origin`: phục vụ CORS/CSRF policy ở web/security boundary.

**Không chuyển nguyên `Map<String, String> headers` vào Use Case.** Điều đó biến Application thành một HTTP handler trá hình.

## 9. Cookie: adapter quản lý cách trình duyệt lưu credential

Cookie là cơ chế của HTTP/browser. Application không cần biết tên cookie, Path, SameSite, HttpOnly hoặc Secure.

~~~java
// adapter/in/web/SessionCookieFactory.java
package com.acme.learning.adapter.in.web;

import org.springframework.http.ResponseCookie;
import java.time.Duration;

public final class SessionCookieFactory {
    public ResponseCookie create(String opaqueSessionId) {
        return ResponseCookie.from("__Host-session", opaqueSessionId)
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ofHours(8))
                .build();
    }

    public ResponseCookie clear() {
        return ResponseCookie.from("__Host-session", "")
                .httpOnly(true)
                .secure(true)
                .sameSite("Lax")
                .path("/")
                .maxAge(Duration.ZERO)
                .build();
    }
}
~~~

Các nguyên tắc:

- **HttpOnly:** JavaScript không đọc được cookie; giảm nguy cơ lấy cookie qua XSS nhưng không loại bỏ XSS.
- **Secure:** chỉ gửi qua HTTPS.
- **SameSite:** giảm một số request cross-site; chọn Lax, Strict hoặc None theo luồng đăng nhập/tích hợp.
- **Path=/:** cookie có phạm vi gửi toàn host theo ứng dụng.
- Prefix `__Host-` yêu cầu Secure, Path=/ và không có Domain theo quy tắc trình duyệt hỗ trợ prefix này.
- Cookie xóa phải dùng cùng tên và phạm vi Path/Domain đã tạo.
- Không đặt access token hoặc session secret vào URL query string.

Cookie thường chứa một **opaque session identifier** thay vì toàn bộ trạng thái nhạy cảm. Session ID phải đủ ngẫu nhiên, được xoay vòng khi đăng nhập/thay đổi quyền và bị thu hồi khi logout/hết hạn. Không log giá trị bí mật.

`ResponseCookie` là Spring type, chỉ xuất hiện trong adapter. Use Case không trả ResponseCookie hoặc Set-Cookie header.

## 10. Session tách khỏi cookie và framework

Cookie chỉ là phương tiện mang credential. Session có thể được quản lý bằng database, Redis hoặc store khác.

~~~text
Browser
  └─ Cookie __Host-session=<opaque-id>
       ↓
SessionAuthenticationFilter (HTTP/Security adapter)
  ├─ đọc cookie
  ├─ chuyển giá trị thành SessionCredential
  ├─ gọi ResolveSessionUseCase
  └─ nếu hợp lệ: tạo AuthenticatedActor principal
       ↓
Controller
  └─ gọi EnrollLearnerUseCase(actorId, courseId)
~~~

Nếu Application sở hữu quy tắc tra session, có thể định nghĩa credential trung lập:

~~~java
// application/model/SessionCredential.java
package com.acme.learning.application.model;

public record SessionCredential(String value) {
    public SessionCredential {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("SESSION_CREDENTIAL_REQUIRED");
        }
    }
}
~~~

~~~java
// application/port/in/ResolveSessionUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface ResolveSessionUseCase {
    SessionResolution execute(SessionCredential credential);
}
~~~

~~~java
// application/model/SessionResolution.java
package com.acme.learning.application.model;

public sealed interface SessionResolution
        permits SessionResolution.Authenticated,
                SessionResolution.Invalid {
    record Authenticated(LearnerId learnerId) implements SessionResolution {}
    record Invalid() implements SessionResolution {}
}
~~~

Filter đọc cookie rồi gọi Use Case xác minh; nếu hợp lệ, nó tạo principal cho Spring Security. **Spring SecurityContext dừng tại adapter**; Controller chỉ nhận actor đã được dịch.

Nhiều ứng dụng có thể để middleware/framework xác minh session và gắn principal mà không cần một `ResolveSessionUseCase` riêng. Dù chọn cách nào, contract phía trong không nhận Cookie hoặc HttpServletRequest.

## 11. Authentication, authorization và CSRF

- **Authentication:** credential/session thuộc về ai? Cookie có hợp lệ, hết hạn hoặc bị thu hồi không?
- **Authorization:** actor đã xác thực có được phép thực hiện hành động trên tài nguyên này không?
- **CSRF:** trình duyệt có bị lợi dụng để gửi request ngoài ý muốn kèm cookie tự động không?

| Tình huống | HTTP thường trả | Ý nghĩa |
| --- | --- | --- |
| Không có cookie/credential | 401 | Chưa xác thực |
| Session hết hạn/không hợp lệ | 401 | Credential không còn hiệu lực |
| Actor hợp lệ nhưng không sở hữu Course | 403 hoặc 404 theo policy | Không có quyền |
| Actor hợp lệ, tài nguyên không tồn tại | 404 | Không tìm thấy |
| Actor hợp lệ, trạng thái xung đột | 409 | Conflict |

Một số API cố ý trả 404 thay vì 403 để không tiết lộ tài nguyên. Đó là quyết định security/API policy phải nhất quán; không có nghĩa bỏ kiểm tra quyền trong Use Case.

Với cookie-based authentication:

- Request thay đổi trạng thái cần CSRF defense phù hợp, ví dụ token và/hoặc kiểm tra Origin/Referer theo threat model.
- SameSite là lớp phòng vệ, không thay thế mọi biện pháp CSRF.
- CORS không phải authorization; chỉ cho phép origin cần thiết.
- Không bật `Access-Control-Allow-Credentials: true` cùng wildcard origin.
- Không dùng GET để thay đổi dữ liệu.
- Logout phải thu hồi session ở store **và** trả cookie hết hạn.
- HttpOnly không loại bỏ XSS; vẫn cần output encoding, CSP và chống injection.
- Không ghi session ID/cookie vào logs hoặc traces.

Những cơ chế này thuộc web/security adapter và cấu hình triển khai. Domain không cần biết CSRF header tên gì, nhưng Use Case vẫn cần kiểm tra quyền theo actor identity.
## 12. Response status, headers và body ở outbound boundary

Application có thể trả kết quả `Enrolled(enrollmentId)`. HTTP adapter tạo status, JSON DTO và header Location. Khi có version, adapter có thể tạo ETag; cache policy tạo Cache-Control/Vary; login/logout tạo Set-Cookie.

Không để Use Case trả:

~~~java
// PHẢN VÍ DỤ
return ResponseEntity.status(201)
        .header("Location", "/enrollments/" + enrollmentId)
        .body(dto);
~~~

Thay vào đó, Presenter/HTTP mapper chuyển Application result:

~~~java
// HTTP adapter — minh họa
public ResponseEntity<EnrollmentHttpResponse> toHttpResponse(
        EnrollLearnerResult result) {
    if (result instanceof EnrollLearnerResult.Enrolled value) {
        return ResponseEntity.status(201)
                .header("Location", "/enrollments/" + value.enrollmentId())
                .body(new EnrollmentHttpResponse(value.enrollmentId()));
    }
    if (result instanceof EnrollLearnerResult.AlreadyEnrolled) {
        return ResponseEntity.status(409).build();
    }
    throw new IllegalArgumentException("UNSUPPORTED_RESULT");
}
~~~

Không cần một class cho mọi header. Tách mapper khi quy tắc lặp lại hoặc Controller phình to. **Không chuyển HttpHeaders vào Application để tái sử dụng tiện lợi.**

## 13. Exception boundary: lỗi HTTP khác kết quả nghiệp vụ

| Nguồn lỗi | Xử lý ở boundary |
| --- | --- |
| JSON không parse được | HTTP adapter trả 400 |
| Session thiếu/hết hạn | Security adapter trả 401 |
| Use Case trả Forbidden | HTTP mapper trả 403/404 theo policy |
| Version conflict | Map 409/412 theo API |
| DB unavailable | Error boundary trả 503/500 theo vận hành |
| Bug không dự kiến | 500, log correlation ID; không lộ stack trace |

Không bắt mọi exception rồi trả 400. Không tạo HttpException(404) trong Domain. Domain/Application dùng result hoặc exception có ý nghĩa nghiệp vụ; adapter quyết định giao thức và mã phản hồi.

Nếu lỗi kỹ thuật xảy ra, không giả thành CourseNotFound. Nếu Use Case từ chối vì actor không có quyền, không coi đó là lỗi parse request. **Phân loại lỗi ở nơi có đủ ngữ cảnh và không làm mất ý nghĩa của lỗi.**

## 14. Các giao diện khác dùng cùng Use Case

~~~mermaid
flowchart TB
    HTTP["HTTP Controller"] --> PORT["EnrollLearnerUseCase"]
    CLI["CLI Adapter"] --> PORT
    MSG["Message Consumer"] --> PORT
    PORT --> UC["EnrollLearnerInteractor"]
    UC --> DOMAIN["Domain Policy"]
    UC --> DB["Output Ports"]
~~~

HTTP Controller parse path/body/cookie và map status/headers. CLI adapter parse arguments và tạo exit code. Message consumer deserialize event, xác minh nguồn và ack/nack theo broker semantics. **Use Case giữ nguyên input/output contract.**

Đừng đổi Application result thành HttpStatus chỉ vì hiện tại mọi caller đều là HTTP. Nếu thêm giao diện khác, mapping sẽ thay đổi ở adapter tương ứng.

## 15. Kiểm thử từng boundary

| Kiểm thử | Điều cần xác minh | Không chứng minh điều gì |
| --- | --- | --- |
| Use Case unit test | Policy với actor ID và fake ports | Cookie/framework hoạt động |
| Controller test | Route, JSON, status, response headers | Authorization đầy đủ ở mọi đường gọi |
| Security/filter test | Cookie hợp lệ, sai, hết hạn, bị thu hồi | Session store production bền vững |
| Cookie test | HttpOnly, Secure, SameSite, Path, expiry | Trình duyệt mọi phiên bản xử lý giống nhau |
| Session integration test | Tạo/tra/thu hồi session, rotation | Use Case nghiệp vụ đúng |
| Architecture test | Domain/Application không import HTTP/Spring | API contract production đúng |

Ví dụ test mapping thuần:

~~~java
@Test
void mapsAlreadyEnrolledToConflict() {
    var mapper = new EnrollLearnerHttpMapper();

    var response = mapper.toHttpResponse(
        new EnrollLearnerResult.AlreadyEnrolled()
    );

    assertEquals(409, response.getStatusCode().value());
}
~~~

Đây là test của HTTP adapter, không phải Use Case. Với session/cookie thật, cần integration test trên cấu hình security tương ứng; unit test kiểm tra string cookie không chứng minh toàn bộ trình duyệt sẽ gửi cookie trong mọi ngữ cảnh.

Architecture test nên chặn org.springframework.web, jakarta.servlet, ResponseEntity, Cookie và SecurityContext trong Domain/Application. Một import rule giúp bảo vệ Dependency Rule khi codebase phát triển.

## 16. Anti-pattern thường gặp

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| Use Case nhận HttpServletRequest | Framework leak | Controller chuyển thành Application command |
| Domain trả ResponseEntity | HTTP trở thành chính sách | Result thuần và HTTP mapper |
| Application so sánh status 409 | Gắn với giao thức | Result AlreadyEnrolled |
| Domain đọc cookie | Trộn transport với nghiệp vụ | Security adapter xác minh session |
| Use Case nhận toàn bộ headers | Application thành HTTP handler | Chỉ truyền dữ liệu cần thiết |
| Controller tự quyết định quyền sở hữu | Authorization nằm sai tầng | Use Case/Domain kiểm tra actor-resource |
| Raw SecurityContext vào Interactor | Framework coupling | Principal trung lập/ActorId |
| Token trong URL | Rò qua logs/history/referrer | Cookie an toàn hoặc Authorization header |
| Cookie thiếu Secure/HttpOnly phù hợp | Tăng nguy cơ đánh cắp | Cookie flags theo threat model |
| SameSite thay mọi CSRF defense | Hiểu sai bảo đảm | CSRF/origin policy đầy đủ |
| Trả 404 cho mọi exception | Che lỗi hệ thống | Error mapping theo nguồn |
| Catch-all đổi thành 400 | Bug/DB outage bị coi lỗi client | Exception boundary có phân loại |
| Dùng GET thay đổi dữ liệu | Cache/prefetch có thể kích hoạt side effect | Method phù hợp như POST/PUT/DELETE |
| Log cookie/session ID | Lộ credential | Redact, log correlation ID |
| Application tự tạo cookie | HTTP leakage | Adapter tạo Set-Cookie |

## 17. Checklist review

- [ ] Domain/Application không import Servlet API, Spring Web, ResponseEntity, Cookie hoặc SecurityContext.
- [ ] Controller/Filter parse HTTP và tạo input trung lập.
- [ ] Application command chứa actor/resource identity cần thiết, không chứa raw request.
- [ ] Authentication được phân biệt với authorization nghiệp vụ.
- [ ] Use Case kiểm tra quyền trên tài nguyên, không dựa riêng vào Controller/UI.
- [ ] Status code được map từ Application result ở HTTP adapter.
- [ ] Header chỉ được chuyển vào Application khi giá trị có ý nghĩa trung lập.
- [ ] Cookie name, flags, path, domain và expiry nằm trong adapter/config.
- [ ] Session credential được xác minh, hết hạn, xoay vòng và thu hồi theo policy.
- [ ] Cookie-based unsafe requests có CSRF defense phù hợp.
- [ ] Response headers/body được tạo ở outbound boundary.
- [ ] Exception kỹ thuật và result nghiệp vụ được phân biệt.
- [ ] Logs/traces không chứa cookie, token hoặc session secret.
- [ ] Có unit test Use Case, controller/security/cookie tests và architecture tests.
- [ ] Có integration tests cho session store và authentication lifecycle.

## 18. Tổng kết

Giữ HTTP status, headers, cookies và session trong adapter giúp giao thức có thể thay đổi mà không làm xáo trộn chính sách nghiệp vụ:

- **Controller/Filter** nhận request, parse headers/cookies, xác minh session và chuyển identity thành dữ liệu trung lập.
- **Application** nhận command/query và actor identity, thực hiện Use Case, trả result theo ngôn ngữ nghiệp vụ.
- **Domain** bảo vệ invariant và authorization thuộc nghiệp vụ, không biết HTTP hoặc browser.
- **HTTP presenter/mapper** đổi result thành status, response DTO và headers/cookie.
- **Session store và credential handling** dùng port/adapter phù hợp; cookie là phương tiện vận chuyển session credential, không phải mô hình Domain.
- **Security policy** phân biệt authentication, authorization, CSRF, CORS và bảo vệ secrets ở đúng boundary.
- **Kiểm thử** tách Use Case khỏi web framework, đồng thời kiểm tra HTTP/security adapter bằng controller, cookie, session và architecture tests.

Trước khi thêm một tham số vào Use Case, hãy hỏi: **“Giá trị này có ý nghĩa với nghiệp vụ hay chỉ mô tả cách HTTP gửi nó?”** Nếu chỉ là method, status code, header name, cookie hoặc framework object, hãy giữ nó ở adapter và chuyển qua boundary phần ý nghĩa mà Application thật sự cần.
