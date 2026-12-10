# Kiểm thử truy cập bị từ chối, giả mạo danh tính và hành động vượt quyền

Một endpoint trả 403 trong test chưa chứng minh ứng dụng an toàn. Request có thể bị từ chối vì thiếu authentication trước khi authorization thật sự chạy; request khác có thể gửi actorId của chủ tài nguyên trong JSON để giả danh; hoặc người dùng được phép truy cập một khóa học lại sửa được khóa học thuộc tenant khác. Kiểm thử bảo mật phải xác minh **danh tính đến từ nguồn tin cậy, quyền được kiểm tra trên đúng tài nguyên và hành động bị từ chối không tạo side effect**.

Trong Clean Architecture, security adapter xác thực credential và tạo actor context; Application điều phối Use Case; Domain bảo vệ quy tắc ai được làm gì trên tài nguyên nào. Bài thuộc chương **Bảo mật** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`, hướng tới tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule. Trọng tâm là **“Kiểm thử truy cập bị từ chối, giả mạo danh tính và hành động vượt quyền”**. Ví dụ dùng Java 17, JUnit 5 và Spring Security ở adapter; test Domain/Application không cần khởi động Spring.

## 1. Phân biệt authentication và authorization

- **Authentication:** xác minh request thuộc về ai; ví dụ token có chữ ký hợp lệ, chưa hết hạn, đúng issuer/audience hoặc session còn hiệu lực.
- **Authorization:** actor đã xác thực có được phép thực hiện hành động cụ thể trên tài nguyên cụ thể không.
- **Object-level authorization:** kiểm tra quyền trên từng đối tượng, không chỉ trên endpoint hoặc loại tài nguyên.
- **Function-level authorization:** kiểm tra quyền thực hiện chức năng, ví dụ chỉ Course Admin được xóa khóa học.
- **Tenant isolation:** actor chỉ được thao tác trên dữ liệu thuộc tenant mà họ được phép truy cập.

| Tình huống | Kết quả thường gặp | Test cần chứng minh |
| --- | --- | --- |
| Không có credential | 401 Unauthorized | Authentication chặn request trước Use Case |
| Credential sai/hết hạn | 401 Unauthorized | Không tạo principal hợp lệ |
| Đã đăng nhập nhưng thiếu quyền chức năng | 403 Forbidden | Authorization từ chối actor hợp lệ |
| Không sở hữu resource | 403 hoặc 404 theo policy | Object-level policy được áp dụng |
| Resource thuộc tenant khác | Thường 404 để tránh tiết lộ | Truy vấn bị giới hạn tenant |
| Chủ sở hữu hợp lệ | 200/204 | Đường truy cập hợp lệ vẫn hoạt động |

Đừng chỉ assert status code. Khi test authorization, phải chắc chắn actor **đã được xác thực**; nếu principal không hợp lệ, test 403 có thể chỉ đang kiểm tra nhầm authentication.

## 2. Xác định nguồn tin cậy của danh tính

Request có thể chứa cookie session, bearer token, principal do middleware tạo, hoặc các field client tự gửi như actorId, userId, role và tenantId trong body/query/header.

**Chỉ danh tính đã được xác minh tại security boundary mới được dùng làm actor context.** Không tin actorId, role hoặc tenant do client tự gửi để quyết định quyền.

~~~mermaid
flowchart LR
    CLIENT["Client credential"] --> FILTER["Authentication adapter"]
    FILTER --> VERIFY["Verify signature / expiry / issuer / session"]
    VERIFY --> PRINCIPAL["Trusted principal"]
    PRINCIPAL --> CONTROLLER["HTTP adapter"]
    CONTROLLER --> COMMAND["Use Case command + actor context"]
    COMMAND --> POLICY["Domain / Application authorization"]
    POLICY --> RESULT["Allowed / Forbidden / NotFound"]
~~~

Ví dụ principal trung lập mà adapter tạo ra:

~~~java
// adapter/in/security/AuthenticatedActor.java
package com.acme.learning.adapter.in.security;

import java.util.Set;
import java.util.stream.Collectors;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.security.Role;

public record AuthenticatedActor(
        String actorId, String tenantId, Set<String> authorities) {
    public Actor toDomainActor() {
        var roles = authorities.stream()
                .map(Role::valueOf)
                .collect(Collectors.toUnmodifiableSet());
        return new Actor(actorId, tenantId, roles);
    }
}
~~~

Request DTO chỉ chứa dữ liệu mà người dùng được phép yêu cầu:

~~~java
// adapter/in/web/ChangeVisibilityHttpRequest.java
package com.acme.learning.adapter.in.web;

public record ChangeVisibilityHttpRequest(String visibility) {}
~~~

Không thêm actorId, tenantId hay authorities vào request DTO để client tự chọn danh tính. Nếu client gửi các field đó, adapter có thể bỏ qua hoặc từ chối theo contract; **không bao giờ ghi đè principal bằng giá trị request**.

## 3. Đặt authorization trong Use Case và Domain

Ví dụ học viên chỉ được đổi visibility của khóa học do mình sở hữu; Course Admin có thể quản lý khóa học trong cùng tenant.

~~~java
// domain/security/Actor.java
package com.acme.learning.domain.security;

import java.util.Set;

public record Actor(String id, String tenantId, Set<Role> roles) {
    public boolean hasRole(Role role) {
        return roles != null && roles.contains(role);
    }
}
~~~

~~~java
// domain/security/Role.java
package com.acme.learning.domain.security;

public enum Role { LEARNER, COURSE_ADMIN }
~~~

~~~java
// domain/course/Visibility.java
package com.acme.learning.domain.course;

public enum Visibility { PRIVATE, PUBLIC }
~~~

~~~java
// domain/course/CourseAccessDeniedException.java
package com.acme.learning.domain.course;

public final class CourseAccessDeniedException extends RuntimeException {}
~~~

~~~java
// domain/course/Course.java — phần policy liên quan
package com.acme.learning.domain.course;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.security.Role;

public final class Course {
    private final String id;
    private final String tenantId;
    private final String ownerId;
    private Visibility visibility;

    public Course(String id, String tenantId, String ownerId,
                  Visibility visibility) {
        this.id = id;
        this.tenantId = tenantId;
        this.ownerId = ownerId;
        this.visibility = visibility;
    }

    public boolean canBeManagedBy(Actor actor) {
        if (actor == null || !tenantId.equals(actor.tenantId())) {
            return false;
        }
        return ownerId.equals(actor.id())
                || actor.hasRole(Role.COURSE_ADMIN);
    }

    public void changeVisibility(Actor actor, Visibility next) {
        if (!canBeManagedBy(actor)) {
            throw new CourseAccessDeniedException();
        }
        this.visibility = next;
    }
}
~~~

Actor là danh tính đã được adapter xác minh và chuyển thành model trung lập. Domain không đọc JWT, cookie hoặc Spring SecurityContext.

Use Case vẫn phải bảo vệ quyền cho mọi caller, kể cả CLI, message consumer hoặc batch job. Annotation PreAuthorize ở Controller có thể là lớp bảo vệ bổ sung, nhưng **không thay thế policy trong đường nghiệp vụ**.

## 4. Giới hạn truy vấn theo tenant và tài nguyên

Nếu Use Case tải resource toàn cục bằng ID rồi chỉ kiểm tra sau, response có thể tiết lộ resource thuộc tenant khác. Với policy cần che sự tồn tại, dùng truy vấn có tenant scope:

~~~java
// application/port/out/CourseReader.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;
import java.util.Optional;

public interface CourseReader {
    Optional<Course> findByIdInTenant(String courseId, String tenantId);
}
~~~

~~~java
// application/port/out/CourseWriter.java
package com.acme.learning.application.port.out;

import com.acme.learning.domain.course.Course;

public interface CourseWriter {
    void save(Course course);
}
~~~

~~~sql
SELECT *
FROM courses
WHERE course_id = :course_id
  AND tenant_id = :trusted_tenant_id;
~~~

Không dùng tenantId lấy từ body. Nó phải đến từ actor context đã xác thực hoặc policy đáng tin cậy khác.

Có hai lựa chọn API: trả 404 nếu resource không thuộc phạm vi nhìn thấy để tránh tiết lộ sự tồn tại; hoặc trả 403 nếu API được phép tiết lộ resource tồn tại nhưng actor không được thao tác. Chọn policy nhất quán và kiểm thử cả response lẫn query scope.

## 5. Use Case nhận actor context đã xác minh

~~~java
// application/model/ChangeCourseVisibilityCommand.java
package com.acme.learning.application.model;

import com.acme.learning.domain.security.Actor;
import com.acme.learning.domain.course.Visibility;

public record ChangeCourseVisibilityCommand(
        Actor actor, String courseId, Visibility visibility) {}
~~~

~~~java
// application/model/ChangeVisibilityResult.java
package com.acme.learning.application.model;

public sealed interface ChangeVisibilityResult
        permits ChangeVisibilityResult.Changed,
                ChangeVisibilityResult.NotFound,
                ChangeVisibilityResult.Forbidden {
    record Changed() implements ChangeVisibilityResult {}
    record NotFound() implements ChangeVisibilityResult {}
    record Forbidden() implements ChangeVisibilityResult {}
}
~~~

~~~java
// application/port/in/ChangeCourseVisibilityUseCase.java
package com.acme.learning.application.port.in;

import com.acme.learning.application.model.*;

public interface ChangeCourseVisibilityUseCase {
    ChangeVisibilityResult execute(ChangeCourseVisibilityCommand command);
}
~~~

~~~java
// application/usecase/ChangeCourseVisibilityInteractor.java
package com.acme.learning.application.usecase;

import com.acme.learning.application.model.*;
import com.acme.learning.application.port.out.*;
import com.acme.learning.domain.course.Course;

public final class ChangeCourseVisibilityInteractor
        implements ChangeCourseVisibilityUseCase {
    private final CourseReader reader;
    private final CourseWriter writer;

    public ChangeCourseVisibilityInteractor(
            CourseReader reader, CourseWriter writer) {
        this.reader = reader;
        this.writer = writer;
    }

    @Override
    public ChangeVisibilityResult execute(
            ChangeCourseVisibilityCommand command) {
        var course = reader.findByIdInTenant(
                command.courseId(), command.actor().tenantId());

        if (course.isEmpty()) {
            return new ChangeVisibilityResult.NotFound();
        }

        Course target = course.get();
        if (!target.canBeManagedBy(command.actor())) {
            return new ChangeVisibilityResult.Forbidden();
        }

        target.changeVisibility(command.actor(), command.visibility());
        writer.save(target);
        return new ChangeVisibilityResult.Changed();
    }
}
~~~

Đây là ví dụ rút gọn. Ứng dụng thực cần xác thực command, xử lý version và bảo đảm thao tác đọc–kiểm tra–ghi có concurrency control phù hợp. Điều quan trọng là **authorization xảy ra trước side effect**, và actor đến từ trusted boundary.

## 6. Test Domain policy: cho phép và từ chối theo đối tượng

Test policy trực tiếp giúp kiểm tra quy tắc mà không cần Spring, HTTP hoặc database.

~~~java
class CourseAuthorizationTest {
    private final Course course = new Course(
            "course-7", "tenant-a", "owner-1", Visibility.PRIVATE);

    @Test
    void ownerCanManageCourse() {
        var owner = new Actor(
                "owner-1", "tenant-a", Set.of(Role.LEARNER));
        assertTrue(course.canBeManagedBy(owner));
    }

    @Test
    void anotherLearnerCannotManageCourse() {
        var other = new Actor(
                "learner-2", "tenant-a", Set.of(Role.LEARNER));
        assertFalse(course.canBeManagedBy(other));
    }

    @Test
    void adminCanManageCourseInOwnTenant() {
        var admin = new Actor(
                "admin-1", "tenant-a", Set.of(Role.COURSE_ADMIN));
        assertTrue(course.canBeManagedBy(admin));
    }

    @Test
    void adminFromAnotherTenantCannotManageCourse() {
        var admin = new Actor(
                "admin-2", "tenant-b", Set.of(Role.COURSE_ADMIN));
        assertFalse(course.canBeManagedBy(admin));
    }
}
~~~

Test cả trường hợp được phép. Nếu chỉ test deny, implementation luôn trả false vẫn có thể làm mọi negative test pass nhưng phá chức năng hợp lệ.

## 7. Test Use Case: từ chối phải không ghi dữ liệu

Test quan trọng nhất cho hành động vượt quyền là xác minh **không có side effect**. Response Forbidden không đủ nếu Use Case vẫn ghi Course hoặc phát event.

~~~java
@ExtendWith(MockitoExtension.class)
class ChangeCourseVisibilityInteractorTest {
    @Mock CourseReader reader;
    @Mock CourseWriter writer;

    @Test
    void rejectsAnotherLearnerWithoutSavingCourse() {
        var actor = new Actor(
                "learner-2", "tenant-a", Set.of(Role.LEARNER));
        var course = new Course(
                "course-7", "tenant-a", "owner-1", Visibility.PRIVATE);

        when(reader.findByIdInTenant("course-7", "tenant-a"))
                .thenReturn(Optional.of(course));

        var useCase = new ChangeCourseVisibilityInteractor(reader, writer);
        var result = useCase.execute(new ChangeCourseVisibilityCommand(
                actor, "course-7", Visibility.PUBLIC));

        assertInstanceOf(ChangeVisibilityResult.Forbidden.class, result);
        verify(writer, never()).save(any());
    }

    @Test
    void hidesCourseOutsideActorTenant() {
        var actor = new Actor(
                "admin-2", "tenant-b", Set.of(Role.COURSE_ADMIN));

        when(reader.findByIdInTenant("course-7", "tenant-b"))
                .thenReturn(Optional.empty());

        var useCase = new ChangeCourseVisibilityInteractor(reader, writer);
        var result = useCase.execute(new ChangeCourseVisibilityCommand(
                actor, "course-7", Visibility.PUBLIC));

        assertInstanceOf(ChangeVisibilityResult.NotFound.class, result);
        verify(writer, never()).save(any());
    }
}
~~~

Nếu Use Case còn gọi EventPublisher, PaymentPort hoặc AuditPort, test deny cũng phải xác minh các port side effect không bị gọi. Security audit event “attempt denied” có thể được ghi theo thiết kế, nhưng phải phân biệt nó với nghiệp vụ thay đổi trạng thái thành công.

## 8. Test giả mạo danh tính ở HTTP adapter

Controller lấy actor từ principal do security middleware tạo, không lấy từ request body.

~~~java
@RestController
@RequestMapping("/courses")
class ChangeCourseVisibilityController {
    private final ChangeCourseVisibilityUseCase useCase;

    ChangeCourseVisibilityController(ChangeCourseVisibilityUseCase useCase) {
        this.useCase = useCase;
    }

    @PutMapping("/{courseId}/visibility")
    ResponseEntity<Void> change(
            @PathVariable String courseId,
            @RequestBody ChangeVisibilityHttpRequest body,
            @AuthenticationPrincipal AuthenticatedActor principal) {

        Actor actor = principal.toDomainActor();
        var command = new ChangeCourseVisibilityCommand(
                actor, courseId, Visibility.valueOf(body.visibility()));

        var result = useCase.execute(command);
        if (result instanceof ChangeVisibilityResult.Changed) {
            return ResponseEntity.noContent().build();
        }
        if (result instanceof ChangeVisibilityResult.NotFound) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.status(403).build();
    }
}
~~~

Request DTO chỉ có trường được phép:

~~~java
public record ChangeVisibilityHttpRequest(String visibility) {}
~~~

Test với principal là learner-2 nhưng body cố gửi actorId=owner-1. Dù JSON binder bỏ qua hay từ chối field không biết, request **không được chạy như owner**.

~~~java
@WebMvcTest(ChangeCourseVisibilityController.class)
class ChangeCourseVisibilityControllerTest {
    @Autowired MockMvc mvc;
    @MockBean ChangeCourseVisibilityUseCase useCase;

    @Test
    void bodyCannotReplaceAuthenticatedActor() throws Exception {
        when(useCase.execute(any()))
                .thenReturn(new ChangeVisibilityResult.Forbidden());

        var principal = new AuthenticatedActor(
                "learner-2", "tenant-a", Set.of("LEARNER"));

        mvc.perform(put("/courses/course-7/visibility")
                .with(authentication(new UsernamePasswordAuthenticationToken(
                        principal, null,
                        List.of(new SimpleGrantedAuthority("ROLE_LEARNER")))))
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"visibility":"PUBLIC","actorId":"owner-1"}
                    """))
            .andExpect(status().isForbidden());

        var captor = ArgumentCaptor.forClass(
                ChangeCourseVisibilityCommand.class);
        verify(useCase).execute(captor.capture());
        assertEquals("learner-2", captor.getValue().actor().id());
    }
}
~~~

Đây là test minh họa Spring Security test support; dự án cần cấu hình principal type và custom Authentication tương ứng. Nếu endpoint từ chối unknown JSON field, có thể assert 400; điều bắt buộc là không dùng field giả mạo làm actor.

## 9. Test authentication và authorization riêng biệt

**Authentication tests**

- Không có credential → 401.
- Token sai chữ ký, sai issuer/audience hoặc hết hạn → 401.
- Session bị thu hồi → không tạo principal hợp lệ.
- Principal chỉ được tạo sau khi middleware xác minh credential.

**Authorization tests**

- Có principal hợp lệ nhưng thiếu role → 403.
- Có role phù hợp nhưng resource thuộc tenant khác → 404 hoặc policy đã chọn.
- Cùng tenant nhưng không phải owner → 403.
- Owner hoặc admin đúng phạm vi → thành công.
- Actor gửi ID/role/tenant giả trong body → không thay đổi actor context.

Khi test authorization, luôn thiết lập principal hợp lệ. Nếu dùng WithMockUser nhưng ứng dụng yêu cầu AuthenticatedActor custom, test có thể thất bại ở bước cast principal và không hề chạy policy. Dùng test principal đúng loại hoặc custom Authentication factory.

## 10. Kiểm thử object-level và function-level authorization

Một endpoint có role check vẫn có thể mắc IDOR (Insecure Direct Object Reference): người dùng hợp lệ thay courseId trong URL để truy cập đối tượng của người khác.

| Actor | Resource | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| Owner tenant A | Course tenant A của mình | Đổi visibility | Allow |
| Learner khác tenant A | Course tenant A | Đổi visibility | Deny |
| Admin tenant A | Course tenant A | Đổi visibility | Allow |
| Admin tenant B | Course tenant A | Đổi visibility | Deny |
| Learner tenant A | Course tenant B | Đổi visibility | 404 theo tenant policy |
| Learner tenant A | Course tenant A | Xóa course | Deny nếu thiếu quyền chức năng |
| Anonymous | Private course | Đổi visibility | 401 |

Không chỉ test GET /courses/{id}. Kiểm tra mọi hành động nhạy cảm: đọc chi tiết, tải file, sửa, xóa, publish, export, thay owner và truy cập nested resource. Một endpoint khác có thể quên object policy dù endpoint đầu tiên đã bảo vệ đúng.

Với danh sách, query phải scope tenant/permission trước khi phân trang. Không tải toàn bộ dữ liệu rồi chỉ ẩn một phần ở UI.

## 11. Kiểm tra quyền không bị bỏ qua qua adapter khác

Cùng Use Case có thể được gọi từ HTTP, CLI, scheduler hoặc message consumer. Nếu authorization chỉ nằm ở Controller annotation, caller khác có thể vượt qua.

- Gọi Use Case với actor không đủ quyền và xác minh bị từ chối.
- Gọi cùng Use Case qua HTTP và xác minh adapter map kết quả đúng.
- Nếu có consumer/batch adapter, test nó tạo actor context từ nguồn tin cậy và không nhận role tùy ý từ message payload.

PreAuthorize có thể chặn sớm ở adapter, nhưng policy owner/tenant/resource vẫn cần bảo vệ trong Use Case/Domain hoặc policy service mà Use Case gọi.

## 12. Các tình huống tinh vi cần kiểm tra

- **Role escalation:** client gửi role COURSE_ADMIN; actor context vẫn lấy từ credential đã xác minh.
- **Tenant switching:** client gửi tenantId khác; truy vấn vẫn scope theo tenant tin cậy.
- **IDOR:** thay ID resource bằng ID đoán được của người khác; policy vẫn được áp dụng.
- **Stale authorization:** role/ownership bị thu hồi sau khi token phát hành; hệ thống có cơ chế expiry/revocation hoặc kiểm tra lại cho hành động nhạy cảm.
- **Mass assignment:** body gửi ownerId, status, approved, tenantId; DTO allowlist không cho các field này ghi trực tiếp vào Domain.
- **Confused deputy:** backend có quyền service account rộng nhưng không kiểm tra actor cuối cùng; Use Case phải nhận diện người khởi tạo và enforce policy.
- **Race khi quyền đổi:** ownership/role có thể thay đổi đồng thời với write; dùng version/transaction/conditional write phù hợp.
- **Enumeration:** response/time difference tiết lộ resource tồn tại; thống nhất policy 403/404 và tránh message quá chi tiết.
- **Cache leakage:** response riêng tư không bị cache dùng chung giữa actor/tenant; kiểm tra cache key và header phù hợp.

## 13. Bảo vệ test khỏi false positive

Một negative test chỉ có giá trị nếu nó thất bại khi authorization bị bỏ đi.

- Thiết lập actor đã authenticated khi kiểm tra 403.
- Dùng actor khác owner nhưng cùng tenant để kiểm tra horizontal escalation.
- Dùng admin ở tenant khác để kiểm tra tenant boundary.
- Có test owner hợp lệ để chứng minh policy không chặn tất cả.
- Xác minh không gọi writer, event publisher hoặc side-effect port khi bị deny.
- Dùng database integration test cho query tenant scope và row-level policy nếu hệ thống dựa vào chúng.
- Không chỉ assert HTTP status; kiểm tra actor được truyền vào Use Case và dữ liệu không thay đổi.
- Test payload giả mạo bằng principal hợp lệ; không chỉ gửi request thiếu authentication.
- Khi mock Use Case ở controller test, bổ sung Use Case unit tests để policy thật được kiểm tra.
- Chạy mutation test hoặc tạm bỏ điều kiện authorization để xác nhận test liên quan thực sự thất bại.

## 14. Checklist review

- [ ] Actor context chỉ được tạo từ credential/session đã xác minh.
- [ ] Body, query và header không thể tự đặt actor ID, role hoặc tenant.
- [ ] Authentication và authorization có test riêng.
- [ ] Negative authorization test dùng principal đã authenticated.
- [ ] Có test owner/allowed path và unauthorized path.
- [ ] Object-level policy được kiểm tra cho từng resource/action.
- [ ] Tenant scope được áp dụng ngay ở query hoặc policy có kiểm soát.
- [ ] Use Case/Domain bảo vệ policy, không chỉ dựa vào Controller annotation.
- [ ] Denied action không ghi dữ liệu hoặc phát business event.
- [ ] API 403/404 tuân theo policy tiết lộ resource nhất quán.
- [ ] Test role escalation, tenant switching, IDOR và mass assignment.
- [ ] Test adapter khác HTTP không thể bỏ qua authorization.
- [ ] Có integration test cho query/constraint bảo mật phụ thuộc database.
- [ ] Có positive control để tránh policy luôn deny.
- [ ] Log security event có actor/resource/correlation context nhưng không log token hoặc secret.

## 15. Tổng kết

Kiểm thử bảo mật trong Clean Architecture phải kiểm tra **nguồn danh tính, quyết định quyền và hậu quả của hành động**:

- Security adapter xác minh credential và tạo principal đáng tin cậy.
- Controller chuyển principal thành actor context; không lấy danh tính/role/tenant từ body.
- Domain/Application kiểm tra quyền trên đúng resource và tenant cho mọi caller.
- Persistence adapter giới hạn query theo phạm vi truy cập.
- Test authentication riêng với authorization; test cả owner hợp lệ lẫn actor vượt quyền.
- Khi từ chối, không có business side effect; response chỉ tiết lộ thông tin theo policy.
- Kiểm thử nhiều adapter và database thật để phát hiện đường đi bỏ qua policy.

Câu hỏi review cuối cùng: **“Nếu một học viên hợp lệ thay ID khóa học, gửi actorId của chủ sở hữu hoặc tự khai role quản trị, test nào chứng minh hệ thống vẫn dùng danh tính đã xác minh, kiểm tra đúng quyền trên resource và không ghi bất kỳ thay đổi trái phép nào?”** Nếu chưa có test trả lời được cả ba phần đó, authorization boundary chưa được bảo vệ đầy đủ.
