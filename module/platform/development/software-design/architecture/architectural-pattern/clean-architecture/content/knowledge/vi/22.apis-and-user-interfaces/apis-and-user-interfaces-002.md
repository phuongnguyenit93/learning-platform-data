# Phân biệt endpoint theo tài nguyên với use case theo mục tiêu nghiệp vụ

## 1. Cùng một hành động, hai cách nhìn

Một nền tảng học tập cho phép người học đăng ký khóa học và quản trị viên phê duyệt đăng ký. Khi thiết kế API, nhóm có thể bắt đầu từ **tài nguyên**: Course, Enrollment, Approval. Hoặc bắt đầu từ **mục tiêu nghiệp vụ**: tạo đăng ký hợp lệ, phê duyệt đăng ký đang chờ, hủy đăng ký, xem danh sách đăng ký.

Hai cách nhìn không loại trừ nhau. **Endpoint theo tài nguyên** mô tả cách client truy cập representation qua giao thức HTTP. **Use case** mô tả kết quả nghiệp vụ ứng dụng phải thực hiện, bất kể yêu cầu đến từ HTTP, CLI, message consumer hay giao diện khác.

Nếu đánh đồng chúng, API thường rơi vào hai cực: CRUD tổng quát làm lộ trạng thái nội bộ, hoặc một endpoint cho mọi method như checkCapacity, validateApprover, setStatusApproved. Cả hai khiến hợp đồng khó tiến hóa.

Bài thuộc chương **API và giao diện** của module Clean Architecture. Mục tiêu là tách chính sách nghiệp vụ khỏi HTTP, database và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter và kiểm thử phụ thuộc.

Sau bài, người học có thể:

1. Phân biệt resource-oriented API với use case theo mục tiêu nghiệp vụ.
2. Chọn URI và HTTP method theo semantics của tài nguyên.
3. Thiết kế endpoint cho hành động nhiều bước mà không phơi nội bộ use case.
4. Ánh xạ request/response qua controller, input/output port và presenter.
5. Giữ domain/use case độc lập HTTP framework.
6. Xử lý authorization, validation, concurrency, idempotency và lỗi giao thức.
7. Kiểm thử domain, use case, API contract và adapter ở đúng tầng.

## 2. Endpoint là hợp đồng giao thức; use case là hợp đồng ứng dụng

| Khía cạnh | Endpoint theo tài nguyên | Use case theo mục tiêu |
| --- | --- | --- |
| Câu hỏi | Client truy cập/thay đổi tài nguyên nào? | Người dùng muốn đạt kết quả nghiệp vụ gì? |
| Đơn vị | URI, method, representation, status, headers | Command/query, policy, outcome |
| Consumer | Web, mobile, third-party client | HTTP controller, CLI, worker, scheduler |
| Phụ thuộc | HTTP semantics và API contract | Domain rules và application ports |
| Ví dụ | POST /courses/{id}/enrollments | CreateEnrollment |

**Endpoint không phải use case.** Endpoint là điểm vào của adapter; use case là hành vi application. Một use case có thể được gọi từ nhiều endpoint/kênh. Một endpoint có thể điều phối nhiều bước bên trong một use case.

~~~text
HTTP POST /courses/42/enrollments
  -> HTTP Controller
  -> CreateEnrollment.execute(command)
  -> Domain + repository ports
  -> Application result
  -> HTTP Presenter
  -> 201 Created

CLI: enroll --course 42
  -> CLI Adapter
  -> CreateEnrollment.execute(command)
  -> cùng application policy
  -> CLI result
~~~

Use case không cần biết yêu cầu đến từ nút “Đăng ký”, form web hay CLI. HTTP adapter phải biết status code, header, body và authentication mechanism.

## 3. Resource-oriented endpoint bắt đầu từ danh từ và quan hệ

Một API theo tài nguyên thường biểu diễn collection và member:

| Mục tiêu client | Endpoint ví dụ | Ý nghĩa |
| --- | --- | --- |
| Xem khóa học | GET /courses/{courseId} | Đọc Course |
| Liệt kê khóa học | GET /courses?category=design | Đọc collection đã lọc |
| Tạo đăng ký | POST /courses/{courseId}/enrollments | Tạo Enrollment thuộc Course |
| Xem đăng ký | GET /enrollments/{enrollmentId} | Đọc một Enrollment |
| Xem đăng ký của tôi | GET /students/me/enrollments | Đọc collection theo actor hiện tại |
| Hủy đăng ký | DELETE /enrollments/{id} hoặc tạo cancellation resource | Tùy lifecycle nghiệp vụ |

HTTP method mang semantics chuẩn: GET đọc, POST tạo hoặc xử lý, PUT thay representation tại URI, PATCH cập nhật một phần, DELETE yêu cầu xóa tài nguyên.

**Resource-oriented không có nghĩa mọi thứ phải CRUD.** Cho client tự gán trạng thái bằng PATCH tổng quát có thể bỏ qua policy:

~~~http
PATCH /enrollments/enr-42
Content-Type: application/json

{ "status": "APPROVED" }
~~~

API phải xác định rõ ai có quyền chuyển trạng thái, transition nào hợp lệ, version nào được cập nhật và audit event nào cần ghi. Client không được tự quyết policy chỉ vì status là một field JSON.

## 4. Hành động nghiệp vụ có thể cần command/action endpoint

Một hành động có semantics riêng có thể được biểu diễn:

~~~http
POST /enrollments/enr-42/approval
If-Match: "7"
Content-Type: application/json

{ "reason": "Đã kiểm tra điều kiện đầu vào" }
~~~

Có hai cách diễn giải:

- Nếu Approval có ID, người phê duyệt, thời điểm và lịch sử riêng, POST /enrollments/{id}/approvals tạo resource con.
- Nếu phê duyệt chỉ là command chuyển trạng thái không có lifecycle resource riêng, POST /enrollments/{id}/approve hoặc /approval có thể là action endpoint. Đây là phong cách thiên RPC hơn, nhưng vẫn có thể là hợp đồng HTTP hợp lý.

Không có URI duy nhất bắt buộc. Chọn theo **lifecycle và nhu cầu consumer**; công bố rõ điều kiện, kết quả và retry semantics.

Nếu dùng action endpoint mà không tạo Approval resource, tên `/approve` thường diễn đạt rõ command hơn `/approval`. Nếu tạo resource con, response có thể là 201 cùng Location tới resource Approval. Đừng trả 201 chỉ vì command đã được nhận; phải xác định tài nguyên nào thực sự đã được tạo.

| Câu hỏi | Resource con | Action endpoint |
| --- | --- | --- |
| Kết quả có identity/lifecycle riêng? | Phù hợp | Không nhất thiết |
| Client cần đọc lịch sử kết quả? | URI riêng có lợi | Có thể trả result trực tiếp |
| Hành động là transition có điều kiện? | Có thể dùng subresource | Thường dễ diễn đạt |
| Có nhiều bước nghiệp vụ? | URI không cần phơi từng bước | Command có thể biểu đạt mục tiêu |

## 5. Endpoint không sao chép tên method nội bộ

Không nên yêu cầu client điều khiển từng bước:

~~~text
POST /enrollmentRepository/save
POST /checkCapacity
POST /validateApprover
POST /setStatusApproved
POST /sendApprovalEmail
~~~

Client phải biết trình tự nội bộ, có thể gọi thiếu bước hoặc sai thứ tự. Thay vào đó, endpoint biểu đạt mục tiêu. Server tự điều phối authenticate, authorize, load aggregate, kiểm domain transition/capacity, persist với concurrency guard và commit.

**Ranh giới API ổn định theo mục tiêu client và nghiệp vụ**, không theo cấu trúc package hiện tại.

## 6. Một endpoint không đồng nghĩa một use case

~~~mermaid
flowchart TB
    HTTP["HTTP POST /enrollments/{id}/approval"] --> UC["ApproveEnrollment"]
    CLI["CLI approve --enrollment id"] --> UC
    MSG["Verified command message"] --> UC
    UC --> PORT["EnrollmentRepository port"]
    UC --> DOMAIN["Enrollment domain"]
    PORT -.-> DB["Persistence adapter"]
~~~

Nhiều inbound adapters có thể gọi cùng một use case. Ngược lại, một endpoint tạo Enrollment có thể điều phối kiểm tra điều kiện khóa học, quyền người học, giữ chỗ và ghi Enrollment. Client chỉ cần gọi một operation có ý nghĩa.

Không ép tỷ lệ 1:1 giữa endpoint và class use case. Nhưng side effect nghiệp vụ phải có **application boundary rõ**, không đặt logic đó trong controller.

## 7. Định nghĩa application input/output contracts bằng Java

Command:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public record ApproveEnrollmentCommand(
    UUID actorId,
    UUID enrollmentId,
    long expectedVersion,
    String reason
) {}
~~~

Kết quả:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public sealed interface ApproveEnrollmentResult {
    record Approved(UUID enrollmentId, long newVersion)
        implements ApproveEnrollmentResult {}
    record NotFound() implements ApproveEnrollmentResult {}
    record Forbidden() implements ApproveEnrollmentResult {}
    record InvalidTransition() implements ApproveEnrollmentResult {}
    record Conflict() implements ApproveEnrollmentResult {}
}
~~~

Các record trong sealed result có thể là nested types như trên hoặc đặt thành file riêng. Trong dự án Java, mỗi public top-level type thường nằm trong file tương ứng.

Input port:

~~~java
package com.acme.enrollment.application;

public interface ApproveEnrollment {
    ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    );
}
~~~

Port không nhận HttpServletRequest, ResponseEntity, JPA entity hoặc JSON tree. Adapter chuyển If-Match thành expectedVersion; CLI/message adapter có thể lấy version từ tham số hoặc metadata.

Hợp đồng cần quy định: Approved chỉ trả khi persistence contract đã commit; Conflict biểu thị version không còn khớp; InvalidTransition là từ chối theo trạng thái domain; Forbidden là từ chối authorization. Lỗi database/commit không được giả làm NotFound.

## 8. Domain entity giữ transition rule

~~~java
package com.acme.enrollment.domain;

import java.time.Instant;
import java.util.UUID;

public final class Enrollment {
    public enum Status { PENDING, APPROVED, CANCELLED }

    private final UUID id;
    private final UUID courseId;
    private final UUID studentId;
    private final Status status;
    private final Instant approvedAt;

    private Enrollment(
        UUID id, UUID courseId, UUID studentId,
        Status status, Instant approvedAt
    ) {
        this.id = id;
        this.courseId = courseId;
        this.studentId = studentId;
        this.status = status;
        this.approvedAt = approvedAt;
    }

    public Enrollment approve(Instant now) {
        if (status != Status.PENDING) {
            throw new IllegalStateException("INVALID_TRANSITION");
        }
        if (now == null) {
            throw new IllegalArgumentException("TIME_REQUIRED");
        }
        return new Enrollment(
            id, courseId, studentId, Status.APPROVED, now
        );
    }

    public UUID id() { return id; }
    public UUID courseId() { return courseId; }
    public Status status() { return status; }
    public Instant approvedAt() { return approvedAt; }
}
~~~

Entity không biết endpoint /approve, HTTP 409, If-Match hay framework. Cùng hành vi có thể được kích hoạt từ web, CLI hoặc worker.

Production cần factory khôi phục state hợp lệ, value objects cho ID và invariant đầy đủ (ví dụ APPROVED phải có approvedAt). Snippet tập trung vào transition.

## 9. Use case điều phối policy và ports

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Optional;

public final class ApproveEnrollmentService
    implements ApproveEnrollment {

    private final EnrollmentRepository repository;
    private final ApproverAccess access;
    private final Clock clock;

    public ApproveEnrollmentService(
        EnrollmentRepository repository,
        ApproverAccess access,
        Clock clock
    ) {
        this.repository = repository;
        this.access = access;
        this.clock = clock;
    }

    @Override
    public ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    ) {
        Optional<LoadedEnrollment> loaded =
            repository.findById(command.enrollmentId());

        if (loaded.isEmpty()) {
            return new ApproveEnrollmentResult.NotFound();
        }

        LoadedEnrollment current = loaded.get();
        if (current.version() != command.expectedVersion()) {
            return new ApproveEnrollmentResult.Conflict();
        }

        if (!access.canApprove(
            command.actorId(), current.enrollment().courseId()
        )) {
            return new ApproveEnrollmentResult.Forbidden();
        }

        final Enrollment approved;
        try {
            approved = current.enrollment().approve(clock.instant());
        } catch (IllegalStateException invalid) {
            return new ApproveEnrollmentResult.InvalidTransition();
        }

        boolean saved = repository.saveApprovedIfVersionMatches(
            approved, current.version(), command.reason()
        );
        if (!saved) return new ApproveEnrollmentResult.Conflict();

        return new ApproveEnrollmentResult.Approved(
            approved.id(), current.version() + 1
        );
    }
}
~~~

Các port thuộc application:

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.Enrollment;
import java.util.Optional;
import java.util.UUID;

public interface EnrollmentRepository {
    Optional<LoadedEnrollment> findById(UUID id);

    // Atomic version predicate; false nếu version đã đổi.
    // true chỉ sau khi transaction chứa write (và outbox nếu có) commit.
    boolean saveApprovedIfVersionMatches(
        Enrollment updated, long expectedVersion, String reason
    );
}

public interface ApproverAccess {
    boolean canApprove(UUID actorId, UUID courseId);
}

public record LoadedEnrollment(Enrollment enrollment, long version) {}
~~~

Clock là abstraction chuẩn của JDK, có thể inject Clock.fixed(...) trong test. Adapter phải thực hiện version predicate nguyên tử; nếu cần outbox, ghi event cùng transaction với transition. Use case không gọi broker trước commit.

## 10. Controller/presenter ánh xạ HTTP

Ví dụ Spring MVC:

~~~java
@RestController
@RequestMapping("/enrollments")
public final class EnrollmentController {
    private final ApproveEnrollment useCase;

    public EnrollmentController(ApproveEnrollment useCase) {
        this.useCase = useCase;
    }

    @PostMapping("/{id}/approval")
    public ResponseEntity<?> approve(
        @PathVariable UUID id,
        @RequestHeader("If-Match") String ifMatch,
        @RequestBody ApprovalRequest body,
        @AuthenticationPrincipal AppPrincipal principal
    ) {
        long version = parseStrongVersionTag(ifMatch);

        var result = useCase.execute(
            new ApproveEnrollmentCommand(
                principal.userId(), id, version, body.reason()
            )
        );

        if (result instanceof ApproveEnrollmentResult.Approved ok) {
            return ResponseEntity.ok()
                .eTag(quoteVersion(ok.newVersion()))
                .body(new ApprovalResponse(
                    ok.enrollmentId(), ok.newVersion()
                ));
        }
        if (result instanceof ApproveEnrollmentResult.NotFound) {
            return ResponseEntity.notFound().build();
        }
        if (result instanceof ApproveEnrollmentResult.Forbidden) {
            return ResponseEntity.status(403).build();
        }
        if (result instanceof ApproveEnrollmentResult.InvalidTransition) {
            return ResponseEntity.status(409).build();
        }
        return ResponseEntity.status(412).build();
    }
}
~~~

Đây là phác họa Spring MVC; ApprovalRequest, ApprovalResponse, AppPrincipal, parseStrongVersionTag và quoteVersion cần được định nghĩa. Pattern instanceof dùng được từ Java 16. Actor phải đến từ authentication middleware đã xác minh, không lấy từ body client tự khai.

HTTP status là quyết định của adapter/API contract, không phải domain rule:

| Status | Ý nghĩa thường dùng |
| --- | --- |
| 400 | Request sai cú pháp/shape |
| 401 | Chưa xác thực |
| 403 | Đã xác thực nhưng không có quyền |
| 404 | Không tìm thấy (hoặc ẩn resource theo security policy) |
| 409 | Conflict trạng thái nghiệp vụ |
| 412 | Precondition If-Match không đúng |
| 201 | Resource mới đã được tạo; thường kèm Location |
| 202 | Đã nhận xử lý bất đồng bộ, chưa hoàn tất |
| 204 | Thành công, không cần body |

Chọn status theo semantics đã công bố; không trả raw SQL error hoặc stack trace cho client.

## 11. DTO API không phải domain entity

~~~java
public record ApprovalRequest(String reason) {}

public record ApprovalResponse(
    UUID enrollmentId,
    long version
) {}
~~~

Không trả thẳng Enrollment hoặc JPA entity ra JSON: domain có thể chứa field không công khai; persistence entity có relation/lazy proxy/cascade; client contract cần ổn định khi schema/domain refactor. Presenter chuyển application result thành response DTO. UI có thể có view model riêng theo màn hình; không ép frontend phụ thuộc database entity hoặc class nội bộ Java.

## 12. Validation và authorization ở đúng boundary

| Loại | Ví dụ | Nơi xử lý |
| --- | --- | --- |
| Parse giao thức | Path ID không phải UUID | HTTP adapter |
| Request shape | Thiếu reason | Request DTO/adapter |
| Authentication | Token sai chữ ký/hết hạn | Middleware/auth adapter |
| Authorization | Actor có quyền trên Course? | Use case qua port/policy |
| Domain invariant | Enrollment phải PENDING | Domain |
| Concurrency | Version còn hiện hành? | Use case + persistence guard |
| Persistence integrity | Unique/FK/check constraint | DB adapter/schema |

Không chỉ validate ở frontend. UI validation cải thiện trải nghiệm; client có thể bị bypass. Domain/use case phải bảo vệ invariant ở server. Domain không cần biết JSON sai cú pháp; controller không được quyết định transition có hợp lệ hay không.

Một số API chọn 404 thay 403 để không tiết lộ resource; đó là security policy phải nhất quán. Authentication xác minh actor; authorization kiểm tra quyền trên hành động/tài nguyên.

Ví dụ use case ở trên trả NotFound trước khi kiểm tra quyền nên có thể phân biệt resource không tồn tại với resource tồn tại nhưng actor bị từ chối. Nếu threat model yêu cầu che giấu sự tồn tại, dùng lookup có scope theo actor hoặc map hai trường hợp về cùng response theo một policy nhất quán.

## 13. UI flow không nhất thiết trùng API endpoint

~~~mermaid
sequenceDiagram
    participant UI as Web/Mobile UI
    participant API as HTTP Adapter
    participant UC as CreateEnrollment
    participant DB as Persistence Adapter
    UI->>API: POST /courses/42/enrollments
    API->>API: Authenticate + parse
    API->>UC: CreateEnrollment command
    UC->>DB: Atomic create/reserve
    DB-->>UC: Created / duplicate / full
    UC-->>API: Application result
    API-->>UI: 201 / 200 / 409
    UI->>UI: Update view state
~~~

UI không cần biết use case cập nhật bao nhiêu bảng. Nếu workflow bất đồng bộ và Enrollment chưa được tạo, trả 202 Accepted với operation/status URL; không trả 201 Created như thể resource đã tồn tại.

Backend-for-Frontend (BFF) có thể tổng hợp dữ liệu hoặc tối ưu representation cho web/mobile. BFF vẫn là adapter; không sao chép business rules vào từng backend giao diện.

## 14. Concurrency, ETag và idempotency

Hai quản trị viên cùng đọc Enrollment version 7. Người thứ nhất phê duyệt; người thứ hai gửi lệnh với version cũ. API có thể dùng conditional request:

~~~http
GET /enrollments/enr-42

HTTP/1.1 200 OK
ETag: "7"
~~~

~~~http
POST /enrollments/enr-42/approval
If-Match: "7"
Content-Type: application/json

{ "reason": "Đủ điều kiện" }
~~~

Server chỉ commit khi version vẫn khớp; thành công trả ETag "8". Repository phải kiểm version nguyên tử (ví dụ UPDATE ... WHERE version = ?); kiểm tra ở controller rồi update vô điều kiện vẫn có race.

~~~sql
UPDATE enrollments
SET status = 'APPROVED', version = version + 1
WHERE enrollment_id = :id
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

Adapter kiểm tra số hàng được cập nhật: đúng một hàng là thành công; không hàng nào là conflict/not-current theo contract. Nếu cần outbox, insert event trong **cùng transaction**. Parser If-Match cần xử lý cú pháp entity-tag theo contract API; ví dụ này chỉ dùng một strong ETag.

Phân biệt:

- **ETag/If-Match:** ngăn ghi từ representation/version cũ.
- **Idempotency-Key:** retry cùng command không lặp side effect.
- **Business uniqueness:** ngăn tạo hai Enrollment theo khóa nghiệp vụ.

Nếu server commit POST nhưng response bị mất, retry có thể cần Idempotency-Key hoặc business key để trả kết quả gốc. Không mặc định mọi POST đều idempotent; công bố key scope, payload fingerprint và thời gian lưu.

Với lệnh phê duyệt, ETag ngăn hai lần ghi từ version cũ nhưng chưa chắc đủ để trả lại kết quả gốc sau timeout. Nếu client cần retry command và nhận cùng outcome, lưu operation/idempotency record theo key trong boundary commit phù hợp.

## 15. Query API và command API

~~~text
GET /courses/42/enrollments?status=PENDING
  -> ListPendingEnrollments query
  -> read port / query adapter
  -> page DTO

POST /enrollments/42/approval
  -> ApproveEnrollment command
  -> domain + write repository
  -> application result
~~~

Đây là phân biệt đọc và thay đổi, không bắt buộc triển khai CQRS/event sourcing đầy đủ. Query projection có thể tối ưu riêng; command phải bảo vệ invariant. Không dùng read model eventual-consistent để quyết định quyền hoặc capacity nếu nghiệp vụ yêu cầu dữ liệu nhất quán mạnh.

## 16. API evolution: giữ contract, không đóng băng domain

Domain có thể đổi state machine chi tiết hơn mà API không cần lộ mọi trạng thái mới. Presenter có thể giữ response cũ hoặc phát hành API version mới.

- Không expose persistence column names hoặc ORM types.
- Thêm field response thường an toàn hơn xóa/đổi field đã công bố; consumer strict vẫn cần kiểm tra.
- Đổi ý nghĩa field/status là breaking change dù JSON schema không đổi.
- Version theo contract/consumer needs, không version mỗi class nội bộ.
- Error response nên có schema ổn định (code, message, correlationId), không có stack trace.
- Có deprecation timeline và đo consumer usage trước khi gỡ endpoint.

Use case có thể được tách/gộp nội bộ; public contract tiến hóa theo nhu cầu consumer và chính sách sản phẩm, không theo tên method Java hiện tại.

## 17. Kiểm thử domain và use case

Domain test kiểm invariant:

~~~java
@Test
void onlyPendingEnrollmentCanBeApproved() {
    Enrollment pending = pendingEnrollment();

    Enrollment approved = pending.approve(
        Instant.parse("2026-01-01T00:00:00Z")
    );

    assertEquals(Enrollment.Status.APPROVED, approved.status());
    assertThrows(
        IllegalStateException.class,
        () -> approved.approve(Instant.now())
    );
}
~~~

Use case test inject fake ports:

~~~java
@Test
void rejectsUnauthorizedApproverWithoutWriting() {
    FakeEnrollmentRepository repository =
        new FakeEnrollmentRepository(pendingEnrollment(), 7);

    ApproverAccess access = (actor, course) -> false;

    ApproveEnrollmentService useCase =
        new ApproveEnrollmentService(
            repository, access,
            Clock.fixed(
                Instant.parse("2026-01-01T00:00:00Z"),
                ZoneOffset.UTC
            )
        );

    var result = useCase.execute(new ApproveEnrollmentCommand(
        managerId(), enrollmentId(), 7, "reason"
    ));

    assertInstanceOf(
        ApproveEnrollmentResult.Forbidden.class, result
    );
    assertEquals(0, repository.writeCount());
}
~~~

Fixture helpers như FakeEnrollmentRepository, pendingEnrollment và ID factories do test định nghĩa. Test này chứng minh use case không ghi khi không có quyền; nó **không** chứng minh HTTP trả 403 hoặc database có optimistic lock.

## 18. Kiểm thử API contract và persistence adapter

**HTTP integration tests** nên kiểm:

- Thiếu token → 401, use case không được gọi.
- Path ID sai → 400.
- Không có quyền → 403 (hoặc 404 nếu policy ẩn resource).
- Transition sai → 409.
- If-Match cũ → 412 theo contract.
- Thành công → body, ETag và Location chính xác.
- Lỗi hạ tầng → error handler không lộ SQL/stack trace.

**Persistence/concurrency test** dùng DB thật và hai connection:

1. Seed Enrollment version 7, trạng thái PENDING.
2. Gửi đồng thời hai lệnh approve cùng expectedVersion 7.
3. Chỉ một lệnh commit.
4. Đọc lại bằng connection mới: APPROVED, version 8.
5. Nếu có outbox, chỉ có một event đã commit.

Fault injection: làm outbox insert thất bại; xác minh update Enrollment rollback nếu hai thay đổi thuộc cùng atomic contract.

Nếu thay SQL bằng ORM, chạy cùng repository contract suite để kiểm version, mapping, transaction và error semantics. Fake in-memory không chứng minh locking/rollback thật.

## 19. Anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Controller chứa business rules | HTTP là kênh duy nhất hiểu nghiệp vụ | Chuyển policy vào domain/use case |
| Một endpoint cho mỗi method nội bộ | Client phải biết trình tự implementation | API theo resource/intent |
| PATCH cho phép tự set mọi status | Bỏ qua transition policy | Command endpoint có guard |
| Use case nhận HttpServletRequest | Application phụ thuộc framework | Command DTO và input port |
| Trả JPA entity trực tiếp | Lộ schema, proxy, dữ liệu nhạy cảm | Response DTO/presenter |
| Domain quyết định HTTP status | Domain biết giao thức | Map result ở adapter |
| Chỉ kiểm quyền ở UI | Có thể bypass | Server-side authorization |
| Chỉ check version ở controller | Race giữa check và write | Atomic version predicate |
| Retry POST không idempotency | Side effect trùng | Idempotency key/business key |
| GET gây side effect | Phá semantics/cache | Method/command phù hợp |
| Bắt mọi lỗi thành 404 | Che lỗi DB | Error taxonomy rõ |
| Dùng một DTO cho UI, DB và domain | Thay đổi lan khắp hệ thống | DTO theo boundary |

## 20. Quy trình thiết kế endpoint

1. Xác định actor và mục tiêu: ai muốn làm gì trên đối tượng nào?
2. Tìm resource/lifecycle: kết quả có identity và lịch sử riêng không?
3. Viết invariant và hậu điều kiện khi báo thành công.
4. Chọn URI, method, request, response, status, header và retry semantics.
5. Định nghĩa application command/query không chứa framework types.
6. Giữ authorization và transition policy trong application/domain.
7. Tạo controller/presenter chỉ parse, xác thực, gọi input port và map result.
8. Dùng DTO riêng; không trả domain aggregate/ORM entity.
9. Bảo vệ concurrency/idempotency khi cần.
10. Kiểm thử domain, use case, API contract và persistence integration.

## 21. Bài tập ngắn

**Bài 1.** API có PATCH /enrollments/42 với status APPROVED. Rủi ro?

*Gợi ý:* Client đang tự chọn trạng thái; cần authorization, transition, version và audit. Cân nhắc command endpoint.

**Bài 2.** Use case được gọi từ HTTP và queue worker. Có cần hai domain service?

*Gợi ý:* Không nếu cùng mục tiêu/policy. Hai inbound adapters xác minh danh tính/producer riêng rồi gọi cùng input port.

**Bài 3.** Khi nào /enrollments/42/approvals phù hợp hơn /enrollments/42/approve?

*Gợi ý:* Khi Approval có identity/lifecycle/lịch sử riêng. Nếu chỉ là command transition, action endpoint cũng hợp lý.

**Bài 4.** Server enqueue workflow rồi trả 201 dù Enrollment chưa tạo. Chính xác không?

*Gợi ý:* Không nếu 201 hàm ý resource đã tồn tại. Có thể trả 202 với operation/status resource.

**Bài 5.** Vì sao check If-Match ở controller chưa đủ?

*Gợi ý:* Race giữa check và write. Repository phải có atomic version predicate.

**Bài 6.** UI ẩn nút approve với người không phải manager. Có cần authorization use case?

*Gợi ý:* Có. UI không phải security boundary.

## 22. Checklist review

- URI thể hiện resource/quan hệ hoặc hành động rõ ràng?
- HTTP method phù hợp semantics; GET không side effect?
- Client có phải gọi từng bước nội bộ để hoàn tất nghiệp vụ?
- Use case độc lập HTTP framework và DTO giao thức?
- Controller chỉ parse/authenticate/map/invoke/present?
- Domain giữ invariant; application điều phối policy và ports?
- Request/response DTO tách khỏi domain/persistence model?
- Error/status mapping ổn định, không lộ dữ liệu nhạy cảm?
- Version/If-Match bảo vệ concurrent update?
- Retry POST có idempotency/business key phù hợp?
- Workflow chưa hoàn tất dùng 202/status resource?
- UI chỉ phản ánh kết quả server, không tự quyết thành công?
- Tests bao phủ auth, serialization, status và persistence?
- API versioning phản ánh contract, không phản ánh refactor nội bộ?

## 23. Tổng kết

**Endpoint theo tài nguyên** trả lời client truy cập hoặc thay đổi representation nào. **Use case theo mục tiêu nghiệp vụ** trả lời ứng dụng phải thực hiện hành động gì và giữ invariant nào. Chúng phối hợp qua adapter, không thay thế nhau.

Trong Clean Architecture:

- Endpoint thuộc inbound adapter, chuyển request thành command/query.
- Use case điều phối policy và ports, không phụ thuộc framework.
- Domain entity giữ invariant; persistence adapter bảo vệ transaction/concurrency.
- Presenter chuyển application result thành HTTP response; UI chuyển response thành view state.
- API contract được thiết kế theo nhu cầu consumer và lifecycle tài nguyên, không sao chép tên method nội bộ.

Một API tốt vừa dễ hiểu theo tài nguyên và HTTP semantics, vừa thể hiện rõ mục tiêu nghiệp vụ, mà không buộc client biết cấu trúc bên trong ứng dụng. Khi endpoint, use case và domain giữ đúng trách nhiệm, có thể thay UI/framework/database mà không làm đổi những cam kết nghiệp vụ đã công bố.
