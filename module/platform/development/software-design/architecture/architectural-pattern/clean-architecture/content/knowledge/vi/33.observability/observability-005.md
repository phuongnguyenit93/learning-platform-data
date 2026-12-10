# Thiết kế audit port khi việc lưu vết là yêu cầu của ứng dụng

## 1. Khi nào audit là trách nhiệm của application?

Không phải mọi log đều cần một output port. Log phục vụ debug, metric đo hiệu năng và trace theo dõi request thường thuộc hạ tầng quan sát. Chúng có thể được thêm bằng middleware, interceptor hoặc agent mà use case không cần biết.

Audit trail khác ở chỗ nó ghi lại **ai đã thực hiện hành động nghiệp vụ nào, trên đối tượng nào, khi nào và với kết quả gì** để phục vụ trách nhiệm giải trình, điều tra hoặc yêu cầu tuân thủ. Nếu một thao tác chỉ được coi là hoàn tất khi bản ghi audit được lưu bền vững, audit là một phần contract của ứng dụng. Khi đó application cần định nghĩa một output port.

Ví dụ: quản trị viên cấp hoặc thu hồi quyền truy cập khóa học. Hệ thống phải lưu được người thực hiện, học viên bị tác động, khóa học, trạng thái trước/sau, lý do và thời điểm. Nếu lưu quyền thành công nhưng audit bị mất, tổ chức không thể giải thích ai đã thay đổi quyền. Use case phải kiểm soát cả hai kết quả.

Hãy đặt câu hỏi:

- Bản ghi có phải bằng chứng nghiệp vụ hoặc bảo mật cần giữ lâu dài không?
- Hành động có được xem là thành công nếu audit không được ghi không?
- Có yêu cầu tra cứu theo actor, subject, thời gian hoặc correlation ID không?
- Có quy định về tính toàn vẹn, quyền đọc và thời hạn lưu giữ không?

Nếu câu trả lời cho thấy audit là một cam kết nghiệp vụ, định nghĩa `AuditPort` trong application. Nếu chỉ cần log để chẩn đoán, không đưa logger vào mọi use case và không biến log kỹ thuật thành audit record.

## 2. Phân biệt audit trail với log, metric, trace và event sourcing

| Cơ chế | Câu hỏi chính | Nội dung thường ghi |
| --- | --- | --- |
| Diagnostic log | Điều gì đã xảy ra trong chương trình? | Exception, message, debug context |
| Metric | Hệ thống hoạt động nhanh/chậm hoặc lỗi bao nhiêu? | Counter, gauge, histogram |
| Distributed trace | Một request đi qua những service nào? | Span, timing, trace ID |
| Audit trail | Ai đã làm gì với đối tượng nào? | Actor, action, subject, outcome, time |
| Domain event/event sourcing | Trạng thái nghiệp vụ thay đổi như thế nào? | Sự kiện domain hoặc chuỗi sự kiện làm nguồn sự thật |

Audit trail không tự động là event sourcing. Audit có thể chỉ lưu những hành động cần truy cứu, trong khi event sourcing lưu sự kiện như nguồn sự thật để dựng lại trạng thái. Một domain event cũng không mặc nhiên là audit record: nó có thể thiếu actor, lý do, nguồn xác thực hoặc thông tin phục vụ điều tra.

Một hệ thống có thể phát sinh cả ba: use case thay đổi quyền tạo domain event CourseAccessGranted, audit record ghi actor và lý do, còn diagnostic log ghi thời gian xử lý. Mỗi loại có mục đích, quyền truy cập và chính sách lưu giữ riêng.

## 3. Đặt audit port đúng ranh giới

Application sở hữu interface và kiểu dữ liệu audit vì use case cần cam kết ghi nhận. Adapter hiện thực port bằng database, append-only store hoặc outbox. Domain không phụ thuộc logger, SQL, message broker hay hệ thống SIEM.

```mermaid
flowchart LR
    HTTP["HTTP / Admin UI"] --> UC["ChangeCourseAccess use case"]
    UC --> AUTH["Authorization policy port"]
    UC --> REPO["CourseAccessRepository port"]
    UC --> AUDIT["AuditPort"]
    REPO --> DB["Access persistence adapter"]
    AUDIT --> OUTBOX["Audit outbox adapter"]
    OUTBOX --> DB
    DB --> DISPATCH["Outbox dispatcher"]
    DISPATCH --> SIEM["Audit archive / SIEM"]
```

Luồng phụ thuộc hướng vào trong: use case gọi các port do application định nghĩa. Adapter biết công nghệ lưu trữ và vận chuyển. Nếu audit phải được commit cùng thay đổi nghiệp vụ, adapter ghi outbox vào cùng database transaction; dispatcher chuyển bản ghi sang hệ thống audit bên ngoài sau commit.

Không inject Logger, EntityManager, JdbcTemplate hoặc SDK SIEM trực tiếp vào entity/use case. Điều đó khiến chính sách nghiệp vụ bị buộc vào một cơ chế vận hành.

## 4. Thiết kế audit record có ngữ nghĩa ổn định

Một audit record hữu ích thường cần:

- **Event ID:** định danh duy nhất để chống ghi lặp và đối soát.
- **Actor:** danh tính đã xác thực thực hiện hành động; có thể là người dùng hoặc service account.
- **Action:** loại hành động có tên ổn định.
- **Subject:** đối tượng bị tác động, chẳng hạn quyền truy cập của học viên trong khóa học.
- **Outcome:** kết quả hoặc trạng thái trước/sau.
- **Occurred at:** thời điểm nghiệp vụ xảy ra, lưu theo UTC.
- **Correlation ID:** liên kết với request/workflow liên quan.
- **Reason/context:** mã lý do và metadata tối thiểu được phép lưu.

Không ghi toàn bộ request body vào audit. Token, mật khẩu, secret, thông tin thanh toán nhạy cảm hoặc dữ liệu cá nhân không cần thiết phải bị loại bỏ. Ưu tiên metadata có schema và allowlist thay vì map tự do.

### 4.1. Model và port do application sở hữu

```java
// application/audit/ActorId.java
package vn.edu.learning.application.audit;

public record ActorId(String value) {
    public ActorId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Actor ID is required");
        }
    }
}
```

```java
// application/audit/AuditAction.java
package vn.edu.learning.application.audit;

public enum AuditAction {
    COURSE_ACCESS_GRANTED,
    COURSE_ACCESS_REVOKED
}
```

```java
// application/audit/AuditRecord.java
package vn.edu.learning.application.audit;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record AuditRecord(
        UUID eventId,
        ActorId actorId,
        AuditAction action,
        String subjectType,
        String subjectId,
        String previousState,
        String newState,
        String reasonCode,
        Instant occurredAt,
        String correlationId) {
    public AuditRecord {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(actorId);
        Objects.requireNonNull(action);
        Objects.requireNonNull(occurredAt);
        requireText(subjectType, "subjectType");
        requireText(subjectId, "subjectId");
        requireText(previousState, "previousState");
        requireText(newState, "newState");
        requireText(reasonCode, "reasonCode");
        requireText(correlationId, "correlationId");
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

```java
// application/audit/AuditPort.java
package vn.edu.learning.application.audit;

public interface AuditPort {
    void append(AuditRecord record);
}
```

Phương thức append có contract rõ: record được thêm vào cùng unit of work với thay đổi nghiệp vụ; nếu adapter không thể ghi vào transaction/outbox hiện tại, nó phải báo lỗi. Record chỉ bền vững sau khi transaction bên ngoài commit thành công. Với outbox, điều đó có nghĩa hàng outbox đã commit cùng thay đổi nghiệp vụ, chưa nhất thiết đã được chuyển tới SIEM.

### 4.2. Actor phải đến từ nguồn tin cậy

HTTP adapter lấy ActorId từ principal/session/token đã được xác thực rồi tạo command. Không nhận actorId tùy ý từ JSON body để use case ghi vào audit. Nếu một service account thực hiện hành động, actor phải phản ánh service identity đã xác thực và có thể truy vết.

## 5. Ví dụ use case thay đổi quyền truy cập

Để tập trung vào audit, ví dụ dùng aggregate đơn giản với hai trạng thái. Trong hệ thống thật, hành vi grant/revoke và authorization policy phải phản ánh quy tắc của domain.

### 5.1. Model miền và repository port

```java
// domain/access/AccessStatus.java
package vn.edu.learning.domain.access;

public enum AccessStatus {
    REVOKED,
    GRANTED
}
```

```java
// domain/access/CourseAccess.java
package vn.edu.learning.domain.access;

import java.util.Objects;

public final class CourseAccess {
    private final String learnerId;
    private final String courseId;
    private AccessStatus status;

    public CourseAccess(String learnerId, String courseId, AccessStatus status) {
        this.learnerId = requireText(learnerId);
        this.courseId = requireText(courseId);
        this.status = Objects.requireNonNull(status);
    }

    public boolean grant() {
        if (status == AccessStatus.GRANTED) {
            return false;
        }
        status = AccessStatus.GRANTED;
        return true;
    }

    public boolean revoke() {
        if (status == AccessStatus.REVOKED) {
            return false;
        }
        status = AccessStatus.REVOKED;
        return true;
    }

    public String learnerId() { return learnerId; }
    public String courseId() { return courseId; }
    public AccessStatus status() { return status; }

    private static String requireText(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("ID is required");
        }
        return value;
    }
}
```

```java
// application/access/CourseAccessRepository.java
package vn.edu.learning.application.access;

import vn.edu.learning.domain.access.CourseAccess;

public interface CourseAccessRepository {
    CourseAccess get(String learnerId, String courseId);
    void save(CourseAccess access);
}
```

```java
// application/access/AccessChangeAuthorizer.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.ActorId;

public interface AccessChangeAuthorizer {
    void ensureCanChange(ActorId actorId, String learnerId, String courseId);
}
```

Authorization port giúp use case kiểm tra quyền trước khi thay đổi. Adapter phải cung cấp actor đã xác thực; policy có thể được hiện thực bằng domain/application service hoặc adapter tùy nguồn dữ liệu, nhưng contract được application sở hữu.

### 5.2. Command và use case

```java
// application/access/ChangeCourseAccessCommand.java
package vn.edu.learning.application.access;

import java.util.Objects;
import vn.edu.learning.application.audit.ActorId;

public record ChangeCourseAccessCommand(
        ActorId actorId,
        String learnerId,
        String courseId,
        boolean grant,
        String reasonCode,
        String correlationId) {
    public ChangeCourseAccessCommand {
        Objects.requireNonNull(actorId);
        requireText(learnerId, "learnerId");
        requireText(courseId, "courseId");
        requireText(reasonCode, "reasonCode");
        requireText(correlationId, "correlationId");
    }

    private static void requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " is required");
        }
    }
}
```

```java
// application/access/ChangeCourseAccess.java
package vn.edu.learning.application.access;

import java.time.Clock;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;
import vn.edu.learning.application.audit.*;
import vn.edu.learning.domain.access.*;

public final class ChangeCourseAccess {
    private final AccessChangeAuthorizer authorizer;
    private final CourseAccessRepository repository;
    private final AuditPort audit;
    private final Clock clock;
    private final Supplier<UUID> eventIds;

    public ChangeCourseAccess(
            AccessChangeAuthorizer authorizer,
            CourseAccessRepository repository,
            AuditPort audit,
            Clock clock,
            Supplier<UUID> eventIds) {
        this.authorizer = Objects.requireNonNull(authorizer);
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
        this.clock = Objects.requireNonNull(clock);
        this.eventIds = Objects.requireNonNull(eventIds);
    }

    public boolean execute(ChangeCourseAccessCommand command) {
        authorizer.ensureCanChange(
                command.actorId(), command.learnerId(), command.courseId());

        CourseAccess access = repository.get(
                command.learnerId(), command.courseId());
        AccessStatus before = access.status();
        boolean changed = command.grant() ? access.grant() : access.revoke();
        if (!changed) {
            return false;
        }

        repository.save(access);
        AuditAction action = command.grant()
                ? AuditAction.COURSE_ACCESS_GRANTED
                : AuditAction.COURSE_ACCESS_REVOKED;
        audit.append(new AuditRecord(
                eventIds.get(),
                command.actorId(),
                action,
                "COURSE_ACCESS",
                command.learnerId() + ":" + command.courseId(),
                before.name(),
                access.status().name(),
                command.reasonCode(),
                clock.instant(),
                command.correlationId()));
        return true;
    }
}
```

Use case chỉ tạo audit record khi trạng thái thật sự đổi. Lệnh grant lặp lại không tạo một audit event giả về thay đổi đã không xảy ra. Nếu tổ chức cần lưu cả lần thử bị từ chối hoặc lệnh không làm thay đổi trạng thái, định nghĩa action/outcome riêng cho các trường hợp đó thay vì làm sai ý nghĩa COURSE_ACCESS_GRANTED.

## 6. Bảo đảm audit và thay đổi nghiệp vụ nhất quán

Đây là quyết định quan trọng nhất của audit port. Nếu quyền truy cập được lưu nhưng audit không được ghi, hệ thống có trạng thái không thể giải trình. Nếu audit được ghi nhưng thay đổi quyền bị rollback, audit lại mô tả một thay đổi chưa từng commit.

### 6.1. Cùng transaction khi cùng database

Nếu repository và audit store dùng cùng database, adapter có thể ghi cả hai trong một transaction:

1. Load và cập nhật CourseAccess.
2. Insert audit record vào bảng audit hoặc outbox.
3. Commit transaction.
4. Chỉ khi commit thành công, use case mới được xem là hoàn tất.

Transaction boundary thường được cấu hình ở composition root hoặc decorator bao quanh use case. Cả repository adapter và audit adapter phải tham gia cùng transaction/connection. Chỉ gọi hai adapter liên tiếp không tự tạo ra atomicity.

### 6.2. Outbox khi audit archive nằm ngoài hệ thống

Không gọi trực tiếp SIEM hoặc audit service qua mạng trong transaction của use case rồi giả định hai hệ thống commit nguyên tử. Thay vào đó:

- AuditPort.append ghi audit envelope vào outbox trong transaction nghiệp vụ.
- Commit làm cho thay đổi domain và audit envelope cùng tồn tại hoặc cùng rollback.
- Dispatcher đọc outbox sau commit và gửi tới audit archive.
- Nếu gửi thất bại, dispatcher retry theo chính sách; event ID giúp consumer xử lý idempotent.
- Chỉ đánh dấu delivered sau khi nhận acknowledgement theo contract.

Outbox giúp tránh mất audit record giữa commit nghiệp vụ và lần gửi message. Nó không tự bảo đảm delivery exactly-once; consumer nên deduplicate theo event ID.

### 6.3. Audit failure policy

| Loại dữ liệu | Khi không ghi được | Hành vi phù hợp |
| --- | --- | --- |
| Audit bắt buộc cho hành động nhạy cảm | Không thể hoàn thành cam kết | Fail use case/rollback transaction |
| Diagnostic log | Logging backend tạm lỗi | Thường không chặn nghiệp vụ; có fallback/metric |
| Metric/trace export | Collector không sẵn sàng | Buffer/drop theo policy vận hành |
| Audit archive bên ngoài, đã có outbox bền vững | SIEM tạm lỗi sau commit | Giữ pending, retry và cảnh báo backlog |

Không âm thầm nuốt exception của AuditPort khi audit là yêu cầu bắt buộc. Ngược lại, cũng không dùng audit port để gửi mọi debug message; như vậy làm hệ thống phụ thuộc không cần thiết vào audit storage.

## 7. Adapter ghi audit và composition root

Một implementation có thể ghi vào bảng outbox. Ví dụ dưới đây tập trung vào contract; AuditOutboxStore là adapter persistence dùng cùng transaction với CourseAccessRepository.

```java
// adapters/audit/AuditOutboxStore.java
package vn.edu.learning.adapters.audit;

import vn.edu.learning.application.audit.AuditRecord;

interface AuditOutboxStore {
    void insert(AuditRecord record);
}
```

```java
// adapters/audit/SqlAuditAdapter.java
package vn.edu.learning.adapters.audit;

import java.util.Objects;
import vn.edu.learning.application.audit.AuditPort;
import vn.edu.learning.application.audit.AuditRecord;

public final class SqlAuditAdapter implements AuditPort {
    private final AuditOutboxStore store;

    public SqlAuditAdapter(AuditOutboxStore store) {
        this.store = Objects.requireNonNull(store);
    }

    @Override
    public void append(AuditRecord record) {
        store.insert(record);
    }
}
```

AuditOutboxStore.insert phải ghi bền vững và tham gia cùng transaction. Adapter không tự bắt exception rồi trả thành công. Nếu store không ghi được, lỗi phải truyền về transaction boundary để rollback.

Composition root nối implementation:

```java
var auditPort = new SqlAuditAdapter(auditOutboxStore);
var accessUseCase = new ChangeCourseAccess(
        accessChangeAuthorizer,
        courseAccessRepository,
        auditPort,
        Clock.systemUTC(),
        UUID::randomUUID);
```

Đoạn wiring là ví dụ khái niệm; transaction manager/decorator của ứng dụng phải bảo đảm repository và outbox store dùng chung transaction. Use case không tự khởi tạo SQL adapter hoặc SIEM client.

## 8. Kiểm thử use case với fake AuditPort

Trong unit test, fake audit port có thể lưu record vào list để xác minh nội dung. Fake này không kiểm tra durability/transaction của database; nó chỉ chứng minh use case tạo đúng audit record qua boundary.

### 8.1. Fake repository và fake audit

```java
// test/support/InMemoryCourseAccessRepository.java
package vn.edu.learning.application.access;

import java.util.HashMap;
import java.util.Map;
import vn.edu.learning.domain.access.CourseAccess;

final class InMemoryCourseAccessRepository implements CourseAccessRepository {
    private record Key(String learnerId, String courseId) {}
    private final Map<Key, CourseAccess> data = new HashMap<>();

    InMemoryCourseAccessRepository(CourseAccess... initial) {
        for (CourseAccess access : initial) {
            data.put(new Key(access.learnerId(), access.courseId()), access);
        }
    }

    @Override
    public CourseAccess get(String learnerId, String courseId) {
        CourseAccess access = data.get(new Key(learnerId, courseId));
        if (access == null) {
            throw new IllegalArgumentException("Access record not found");
        }
        return new CourseAccess(
                access.learnerId(), access.courseId(), access.status());
    }

    @Override
    public void save(CourseAccess access) {
        data.put(
                new Key(access.learnerId(), access.courseId()),
                new CourseAccess(
                        access.learnerId(), access.courseId(), access.status()));
    }
}
```

```java
// test/support/InMemoryAuditPort.java
package vn.edu.learning.application.access;

import java.util.ArrayList;
import java.util.List;
import vn.edu.learning.application.audit.*;

final class InMemoryAuditPort implements AuditPort {
    private final List<AuditRecord> records = new ArrayList<>();

    @Override
    public void append(AuditRecord record) {
        records.add(record);
    }

    List<AuditRecord> records() {
        return List.copyOf(records);
    }
}
```

Fake authorizer cho test use case:

```java
// test/application/access/AllowAccessChange.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.ActorId;

final class AllowAccessChange implements AccessChangeAuthorizer {
    @Override
    public void ensureCanChange(ActorId actorId, String learnerId, String courseId) {
        // Test fixture grants permission.
    }
}
```

### 8.2. Kiểm tra state và audit record

```java
// test/application/access/ChangeCourseAccessTest.java
package vn.edu.learning.application.access;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.audit.*;
import vn.edu.learning.domain.access.*;

class ChangeCourseAccessTest {
    private static final Instant NOW =
            Instant.parse("2026-11-20T10:00:00Z");
    private static final UUID EVENT_ID =
            UUID.fromString("00000000-0000-0000-0000-000000000123");

    @Test
    void recordsActorActionSubjectAndStateTransition() {
        var actor = new ActorId("admin-9");
        var repository = new InMemoryCourseAccessRepository(
                new CourseAccess("learner-7", "course-3", AccessStatus.REVOKED));
        var audit = new InMemoryAuditPort();
        var useCase = new ChangeCourseAccess(
                new AllowAccessChange(),
                repository,
                audit,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> EVENT_ID);

        boolean changed = useCase.execute(new ChangeCourseAccessCommand(
                actor, "learner-7", "course-3", true,
                "SUPPORT_REQUEST", "request-abc"));

        assertTrue(changed);
        assertEquals(
                AccessStatus.GRANTED,
                repository.get("learner-7", "course-3").status());
        assertEquals(1, audit.records().size());

        AuditRecord record = audit.records().get(0);
        assertEquals(EVENT_ID, record.eventId());
        assertEquals(actor, record.actorId());
        assertEquals(AuditAction.COURSE_ACCESS_GRANTED, record.action());
        assertEquals("COURSE_ACCESS", record.subjectType());
        assertEquals("learner-7:course-3", record.subjectId());
        assertEquals("REVOKED", record.previousState());
        assertEquals("GRANTED", record.newState());
        assertEquals("SUPPORT_REQUEST", record.reasonCode());
        assertEquals(NOW, record.occurredAt());
        assertEquals("request-abc", record.correlationId());
    }

    @Test
    void doesNotAppendAuditWhenStateDoesNotChange() {
        var repository = new InMemoryCourseAccessRepository(
                new CourseAccess("learner-7", "course-3", AccessStatus.GRANTED));
        var audit = new InMemoryAuditPort();
        var useCase = new ChangeCourseAccess(
                new AllowAccessChange(),
                repository,
                audit,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> EVENT_ID);

        boolean changed = useCase.execute(new ChangeCourseAccessCommand(
                new ActorId("admin-9"), "learner-7", "course-3", true,
                "SUPPORT_REQUEST", "request-def"));

        assertFalse(changed);
        assertTrue(audit.records().isEmpty());
    }
}
```

Test cố định Clock và event ID để không phụ thuộc thời gian hoặc UUID ngẫu nhiên.

### 8.3. Kiểm tra audit failure

Nếu audit là bắt buộc, use case không được nuốt lỗi:

```java
// test/application/access/FailingAuditPort.java
package vn.edu.learning.application.access;

import vn.edu.learning.application.audit.AuditPort;
import vn.edu.learning.application.audit.AuditRecord;

final class FailingAuditPort implements AuditPort {
    @Override
    public void append(AuditRecord record) {
        throw new IllegalStateException("Audit store unavailable");
    }
}
```

Thêm method sau vào class ChangeCourseAccessTest:

```java
@Test
void propagatesFailureWhenRequiredAuditCannotBeAppended() {
    var repository = new InMemoryCourseAccessRepository(
            new CourseAccess("learner-7", "course-3", AccessStatus.REVOKED));
    var useCase = new ChangeCourseAccess(
            new AllowAccessChange(),
            repository,
            new FailingAuditPort(),
            Clock.fixed(NOW, ZoneOffset.UTC),
            () -> EVENT_ID);
    var command = new ChangeCourseAccessCommand(
            new ActorId("admin-9"), "learner-7", "course-3", true,
            "SUPPORT_REQUEST", "request-failure");

    assertThrows(
            IllegalStateException.class,
            () -> useCase.execute(command));
}
```

Unit test này chỉ xác minh failure được truyền lên. Fake repository trong bộ nhớ không có transaction rollback; việc chứng minh access update cũng rollback khi outbox insert thất bại phải là adapter integration test với database/transaction manager thật.

## 9. Kiểm thử adapter và tính toàn vẹn audit

Unit test use case không chứng minh audit được ghi bền vững. Cần thêm kiểm thử ở boundary lưu trữ:

| Test | Điều cần xác minh |
| --- | --- |
| Adapter mapping | AuditRecord được map đúng sang các cột/schema |
| Transaction atomicity | Outbox insert lỗi thì thay đổi quyền cũng rollback |
| Durability | Sau commit, audit record vẫn tồn tại sau khi tạo lại repository |
| Idempotency | Gửi lại cùng event ID không tạo bản ghi trùng ngoài ý muốn |
| Append-only | Role ứng dụng không thể sửa/xóa audit đã commit |
| Dispatcher retry | Lỗi archive không làm mất outbox record |
| Authorization | Actor không đủ quyền không thể tạo thay đổi trái phép |
| Privacy | Secret/token/PII ngoài allowlist không xuất hiện trong record |

Test transaction atomicity nên dùng database tương thích production hoặc Testcontainers. Test fake/in-memory không thể thay thế việc xác minh isolation, rollback và unique constraint của database.

## 10. Bảo mật, quyền truy cập và lưu giữ

Audit record thường nhạy cảm hơn diagnostic log vì nó cho biết ai đã làm gì. Thiết kế cần:

- Quyền append tách khỏi quyền đọc; ứng dụng nghiệp vụ không có quyền tùy tiện update/delete record cũ.
- Hạn chế truy cập truy vấn audit theo role, mục đích và phạm vi tenant.
- Dùng mã action ổn định, UTC timestamp và event ID duy nhất.
- Chỉ lưu dữ liệu cần thiết; tránh token, mật khẩu, secret và payload thô.
- Có retention policy, quy trình archive và xử lý legal hold nếu phù hợp.
- Ghi nhận correlation ID để nối audit với request mà không cần copy toàn bộ request.
- Phát hiện gap, duplicate, outbox backlog và dispatcher failure bằng metric/alert riêng.

Append-only không đồng nghĩa dữ liệu không bao giờ được xóa trong mọi hoàn cảnh. Quy định pháp lý/retention có thể yêu cầu xóa hoặc ẩn danh sau một thời hạn; việc đó cần quy trình được kiểm soát, audit lại và phân quyền rõ.

Nếu yêu cầu chống sửa đổi mạnh, cân nhắc quyền database riêng, immutable storage, chữ ký/hash chain hoặc archive có kiểm soát. Hash chain chỉ hữu ích khi khóa và checkpoint được bảo vệ; thêm một cột hash không tự tạo ra bằng chứng chống giả mạo.

## 11. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng logger thay audit port cho hành động bắt buộc | Log có thể bị lọc, mất hoặc không có schema ổn định | Định nghĩa AuditPort và AuditRecord |
| Ghi audit trực tiếp từ entity | Domain phụ thuộc hạ tầng và actor/request context | Use case gọi output port |
| Nuốt lỗi audit rồi trả success | Hành động không có bằng chứng cần thiết | Fail transaction khi audit bắt buộc |
| Gọi SIEM đồng bộ trong transaction | Tăng latency, phụ thuộc mạng, khó atomic | Ghi outbox cùng transaction |
| Ghi toàn bộ request body | Lộ secret/PII và khó kiểm soát schema | Allowlist field có ý nghĩa |
| Dùng free-form action string | Khó tổng hợp, dễ sai chính tả | Enum/code ổn định, có versioning |
| Coi audit là event sourcing | Nhầm mục tiêu lưu vết với nguồn sự thật | Xác định rõ semantics từng record |
| Cho phép update/delete tùy tiện | Mất tính toàn vẹn | Append-only permission và retention process |
| Chỉ test fake AuditPort | Không kiểm tra transaction/durability | Adapter integration tests |

## 12. Quy trình thiết kế audit port

1. Xác định hành động nào bắt buộc phải có audit và hành động nào chỉ cần diagnostic log.
2. Định nghĩa actor, action, subject, outcome, timestamp, correlation và reason.
3. Xác định dữ liệu được phép lưu; loại secret và PII không cần thiết.
4. Đặt AuditPort cùng AuditRecord trong application.
5. Gọi port từ use case tại điểm đã xác định semantics của thay đổi.
6. Chọn failure policy: rollback khi audit bắt buộc; best-effort chỉ cho telemetry.
7. Dùng transaction chung hoặc outbox để bảo đảm không mất record.
8. Viết unit tests cho nội dung record và nhánh không thay đổi/thất bại.
9. Viết adapter tests cho durability, rollback, idempotency, access control và retention.
10. Theo dõi backlog, retry, duplicate và quyền truy cập audit trong vận hành.

## 13. Kết luận

Khi audit là một cam kết nghiệp vụ hoặc bảo mật, hãy mô hình hóa nó thành output port do application sở hữu. Use case tạo audit record có cấu trúc và gọi port; adapter chịu trách nhiệm lưu trữ, transaction, outbox và vận chuyển. Cách này giữ domain độc lập với logger, database và SIEM nhưng vẫn làm rõ rằng hành động chỉ hoàn tất khi audit bắt buộc đã được ghi bền vững.

Kiểm thử cần đi qua hai tầng: unit test xác minh actor/action/subject/state/time/correlation được tạo đúng; adapter integration test xác minh rollback, durability, append-only và retry. Phân biệt audit với log/metric/trace, giới hạn dữ liệu nhạy cảm và không nuốt lỗi audit bắt buộc.

**Câu hỏi tự đánh giá:** Nếu database hoặc SIEM tạm thời không ghi được, use case nào phải rollback, use case nào có thể tiếp tục, và bằng chứng nào cho thấy audit không bị mất giữa commit nghiệp vụ và lúc chuyển tới archive? Nếu trả lời được, audit port đã có contract và failure semantics đủ rõ.
