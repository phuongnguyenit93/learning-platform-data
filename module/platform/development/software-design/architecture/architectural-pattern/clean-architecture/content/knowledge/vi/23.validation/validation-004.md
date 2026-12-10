# Giữ quy tắc luôn đúng trong entity và Value Object dù đầu vào đến từ đâu

## 1. Invariant phải được bảo vệ ở nơi sở hữu dữ liệu

Một học viên có thể đăng ký khóa học qua REST API, queue consumer, import job hoặc CLI. Enrollment cũng có thể được đọc lại từ database. Nếu chỉ kiểm tra ở HTTP controller, những đường đi khác có thể tạo object sai.

**Invariant** là điều kiện phải luôn đúng đối với một object hợp lệ. Ví dụ: mã khóa học đúng format, ID không rỗng, enrollment có đủ dữ liệu bắt buộc và trạng thái chỉ thay đổi theo transition được phép.

Trong Clean Architecture, **Entity và Value Object tự bảo vệ invariant của chúng**. Input adapter kiểm tra hình dạng request; use case kiểm tra quy tắc cần dữ kiện bên ngoài; database constraint bảo vệ tính toàn vẹn khi có nhiều writer. Không lớp nào thay thế hoàn toàn lớp còn lại.

Bài thuộc chương **Validation** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể phân biệt input validation với domain invariant; tạo Value Object chỉ có thể tồn tại khi hợp lệ; bảo vệ Entity qua factory và method; áp dụng cùng quy tắc cho HTTP, queue, import và persistence; kết hợp domain validation với database constraints; và viết test cho giá trị biên cùng state transition.

## 2. Đặt validation đúng ranh giới

| Loại kiểm tra | Ví dụ | Nơi chịu trách nhiệm |
| --- | --- | --- |
| Transport/input | JSON sai, thiếu field, file vượt giới hạn | Inbound adapter |
| Value invariant | Course code sai format, ID rỗng | Value Object |
| Entity invariant | Enrollment thiếu ID, hủy hai lần | Entity |
| Quy tắc cần dữ kiện hệ thống | Course đóng đăng ký, hết chỗ | Use case/domain policy qua output port |
| Toàn vẹn dưới cạnh tranh | Hai enrollment ACTIVE trùng nhau | Database constraint + transaction |

Luồng tạo object từ request:

```mermaid
flowchart LR
    Source["HTTP / Queue / CLI"]
    Parse["Parse transport data"]
    Command["Application command"]
    Factory["Value Object factory"]
    Entity["Entity factory / method"]
    Persist["Persistence adapter"]
    Source --> Parse --> Command --> Factory --> Entity --> Persist
```

Dữ liệu đọc từ database cũng phải qua kiểm tra:

```mermaid
flowchart LR
    Row[("Database row")]
    Mapper["Persistence mapper"]
    Rebuild["Domain reconstitution"]
    Valid["Valid domain object"]
    Invalid["Invalid stored data"]
    Row --> Mapper --> Rebuild
    Rebuild --> Valid
    Rebuild --> Invalid
```

Dữ liệu persisted có thể đến từ phiên bản cũ, migration, script vận hành hoặc lỗi ứng dụng. Không mặc định database luôn chứa object hợp lệ.

## 3. Value Object: chỉ tạo được giá trị hợp lệ

Value Object biểu diễn một giá trị có ý nghĩa domain, không có identity riêng. Nó nên immutable, so sánh theo giá trị và kiểm tra invariant ngay khi tạo.

### 3.1. CourseCode

Giả định mã khóa học được chuẩn hóa thành chữ in hoa, dài 4–12 ký tự, bắt đầu bằng chữ cái và phần còn lại chỉ gồm chữ cái hoặc chữ số.

```java
package com.acme.learning.course.domain;

import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public record CourseCode(String value) {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z][A-Z0-9]{3,11}");

    public CourseCode {
        Objects.requireNonNull(value, "course code is required");
        value = value.trim().toUpperCase(Locale.ROOT);
        if (!FORMAT.matcher(value).matches()) {
            throw new InvalidCourseCode();
        }
    }

    public static CourseCode of(String raw) {
        return new CourseCode(raw);
    }
}
```

```java
package com.acme.learning.course.domain;

public final class InvalidCourseCode extends RuntimeException {
    public InvalidCourseCode() {
        super("INVALID_COURSE_CODE");
    }
}
```

Cả hai cách tạo đều chạy canonical constructor:

```java
var a = CourseCode.of(" clean101 ");
var b = new CourseCode("CLEAN101");

assert a.equals(b);
assert a.value().equals("CLEAN101");
```

Không có setter để caller thay giá trị sau khi tạo. Chuẩn hóa chỉ đúng nếu domain quy định hai giá trị đó tương đương; không tự sửa dữ liệu nếu việc sửa làm đổi ý nghĩa.

### 3.2. Vì sao không dùng public setter?

```java
// Không an toàn: caller có thể phá invariant sau khi tạo.
public class CourseCode {
    public String value;

    public void setValue(String value) {
        this.value = value;
    }
}
```

Ưu tiên Java record có canonical validation hoặc class immutable với constructor private và factory public. Với giá trị phức tạp như Money, kiểm tra đồng thời amount và currency; scale/rounding phải theo chính sách tiền tệ rõ ràng, không tự làm tròn để che lỗi.

## 4. Entity: bảo vệ invariant và state transition

Entity có identity và lifecycle. Constructor kiểm tra field bắt buộc; method nghiệp vụ bảo vệ transition. Ví dụ Enrollment chỉ được hủy khi đang ACTIVE.

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public final class Enrollment {
    private final EnrollmentId id;
    private final LearnerId learnerId;
    private final CourseId courseId;
    private final Instant registeredAt;
    private EnrollmentStatus status;

    private Enrollment(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        this.id = Objects.requireNonNull(id);
        this.learnerId = Objects.requireNonNull(learnerId);
        this.courseId = Objects.requireNonNull(courseId);
        this.registeredAt = Objects.requireNonNull(registeredAt);
        this.status = Objects.requireNonNull(status);
    }

    public static Enrollment register(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant now) {
        return new Enrollment(
            id, learnerId, courseId,
            Objects.requireNonNull(now),
            EnrollmentStatus.ACTIVE
        );
    }

    public static Enrollment reconstitute(
            EnrollmentId id,
            LearnerId learnerId,
            CourseId courseId,
            Instant registeredAt,
            EnrollmentStatus status) {
        return new Enrollment(
            id, learnerId, courseId, registeredAt, status
        );
    }

    public void cancel() {
        if (status != EnrollmentStatus.ACTIVE) {
            throw new InvalidEnrollmentTransition(
                status, EnrollmentStatus.CANCELLED
            );
        }
        status = EnrollmentStatus.CANCELLED;
    }

    public EnrollmentId id() { return id; }
    public LearnerId learnerId() { return learnerId; }
    public CourseId courseId() { return courseId; }
    public Instant registeredAt() { return registeredAt; }
    public EnrollmentStatus status() { return status; }
}
```

```java
package com.acme.learning.enrollment.domain;

public enum EnrollmentStatus {
    ACTIVE, CANCELLED, COMPLETED
}
```

```java
package com.acme.learning.enrollment.domain;

public final class InvalidEnrollmentTransition
        extends RuntimeException {
    public InvalidEnrollmentTransition(
            EnrollmentStatus from,
            EnrollmentStatus to) {
        super("INVALID_ENROLLMENT_TRANSITION: " + from + " -> " + to);
    }
}
```

ID nên có type riêng để tránh truyền nhầm:

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId { Objects.requireNonNull(value); }
}
```

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record LearnerId(UUID value) {
    public LearnerId { Objects.requireNonNull(value); }
}
```

```java
package com.acme.learning.enrollment.domain;

import java.util.Objects;
import java.util.UUID;

public record CourseId(UUID value) {
    public CourseId { Objects.requireNonNull(value); }
}
```

Mỗi public top-level record là một file Java riêng. Không gọi system clock ẩn trong entity; use case truyền thời điểm vào factory để logic deterministic và dễ test. Nếu có quy tắc thời gian, truyền now vào policy/factory.

## 5. Reconstitution: dữ liệu đọc lại cũng phải hợp lệ

ORM có thể hydrate persistence object bằng constructor riêng hoặc reflection. Một cách rõ ràng là tách persistence row khỏi domain entity, rồi mapper gọi Enrollment.reconstitute.

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import java.time.Instant;

public record EnrollmentRow(
    String id,
    String learnerId,
    String courseId,
    String status,
    Instant registeredAt
) {}
```

```java
package com.acme.learning.enrollment.adapter.out.persistence;

public final class InvalidStoredEnrollment extends RuntimeException {
    public InvalidStoredEnrollment(Throwable cause) {
        super("INVALID_STORED_ENROLLMENT", cause);
    }
}
```

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.domain.*;
import java.util.UUID;

public final class EnrollmentMapper {
    public Enrollment toDomain(EnrollmentRow row) {
        try {
            return Enrollment.reconstitute(
                new EnrollmentId(UUID.fromString(row.id())),
                new LearnerId(UUID.fromString(row.learnerId())),
                new CourseId(UUID.fromString(row.courseId())),
                row.registeredAt(),
                EnrollmentStatus.valueOf(row.status())
            );
        } catch (IllegalArgumentException | NullPointerException ex) {
            throw new InvalidStoredEnrollment(ex);
        }
    }
}
```

Mapper chuyển representation; domain factory vẫn kiểm tra null và invariant. Nếu database chứa status không còn được hỗ trợ, mapper phải báo lỗi. Không tự đổi status lạ thành ACTIVE hoặc CANCELLED vì điều đó che corruption và thay đổi ý nghĩa nghiệp vụ.

Dữ liệu persisted sai có thể được quarantine, sửa bằng migration hoặc làm cho thao tác đọc thất bại rõ ràng. Log/monitor theo identifier đã kiểm soát; không ghi thông tin cá nhân hoặc payload nhạy cảm.

## 6. Quy tắc cần dữ kiện bên ngoài thuộc use case

Không phải mọi rule đều có thể kiểm tra trong constructor. “Course còn chỗ không?” cần đọc trạng thái hệ thống.

Các contract application tối thiểu cho ví dụ:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

public interface CourseRegistrationPort {
    Optional<CourseRegistrationFacts> findForRegistration(
        UUID tenantId, CourseId courseId
    );
}

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
}

public interface Clock {
    Instant now();
}

public record CourseRegistrationFacts(
    boolean registrationOpen,
    int activeCount,
    int capacity
) {
    public CourseRegistrationFacts {
        if (activeCount < 0 || capacity < 0 || activeCount > capacity) {
            throw new IllegalArgumentException("INVALID_COURSE_CAPACITY_FACTS");
        }
    }
}

public record RegisterCommand(
    UUID tenantId,
    EnrollmentId enrollmentId,
    LearnerId learnerId,
    CourseId courseId
) {}

public record RegisterResult(Kind kind, EnrollmentId enrollmentId) {
    public enum Kind {
        COURSE_NOT_FOUND, REGISTRATION_CLOSED, COURSE_FULL, CREATED
    }

    public static RegisterResult courseNotFound() {
        return new RegisterResult(Kind.COURSE_NOT_FOUND, null);
    }
    public static RegisterResult registrationClosed() {
        return new RegisterResult(Kind.REGISTRATION_CLOSED, null);
    }
    public static RegisterResult courseFull() {
        return new RegisterResult(Kind.COURSE_FULL, null);
    }
    public static RegisterResult created(EnrollmentId id) {
        return new RegisterResult(Kind.CREATED, id);
    }
}
```

Trong dự án thật, mỗi public top-level type nằm trong file riêng. Các contract này thuộc application; chúng không import HTTP, ORM hoặc database driver.

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;

public final class RegisterEnrollment {
    private final CourseRegistrationPort courses;
    private final EnrollmentRepository enrollments;
    private final Clock clock;

    public RegisterEnrollment(
            CourseRegistrationPort courses,
            EnrollmentRepository enrollments,
            Clock clock) {
        this.courses = courses;
        this.enrollments = enrollments;
        this.clock = clock;
    }

    public RegisterResult execute(RegisterCommand command) {
        var course = courses.findForRegistration(
            command.tenantId(), command.courseId()
        );

        if (course.isEmpty()) return RegisterResult.courseNotFound();
        if (!course.get().registrationOpen()) {
            return RegisterResult.registrationClosed();
        }
        if (course.get().activeCount() >= course.get().capacity()) {
            return RegisterResult.courseFull();
        }

        var enrollment = Enrollment.register(
            command.enrollmentId(),
            command.learnerId(),
            command.courseId(),
            clock.now()
        );
        enrollments.save(enrollment);
        return RegisterResult.created(enrollment.id());
    }
}
```

Đây là ví dụ rút gọn về ownership của rule; các port và result là contract application. Trong production, kiểm tra capacity và ghi enrollment phải nằm trong consistency boundary phù hợp. Hai request đồng thời có thể cùng thấy một chỗ cuối nếu chỉ đọc count rồi insert độc lập.

Không đưa repository hoặc HTTP client vào Entity để entity tự truy vấn. Use case phối hợp aggregate qua output ports; Entity bảo vệ state của chính nó.

## 7. Cùng một invariant cho mọi nguồn dữ liệu

| Nguồn | Adapter làm gì? | Domain được tạo ở đâu? |
| --- | --- | --- |
| REST API | Parse JSON, kiểm tra field/size/type | Use case tạo Value Object và Entity |
| Queue | Parse envelope, schema/version/source | Consumer gọi input port; use case tạo domain object |
| CSV/import | Parse encoding, báo lỗi theo dòng/cột | Import use case tạo Value Object |
| CLI/job | Parse arguments/configuration | Use case tạo domain object |
| Database | Map row và kiểm tra enum/ID/null | Mapper gọi reconstitution factory |
| Unit test | Cung cấp dữ liệu hợp lệ hoặc cố ý sai | Factory/constructor domain |

Mọi nguồn gọi cùng factory: CourseCode.of(rawCourseCode). Không viết nhiều regex khác nhau trong controller, consumer và import job. Adapter có thể kiểm tra sớm để trả lỗi thân thiện, nhưng invariant cuối cùng vẫn ở Value Object.

### 7.1. Bean Validation là tiện ích ở boundary

```java
public record CreateCourseRequest(
    @jakarta.validation.constraints.NotBlank
    @jakarta.validation.constraints.Size(max = 12)
    String courseCode
) {}
```

Sau transport validation, controller/application mapper vẫn gọi CourseCode.of(request.courseCode()). Annotation giúp trả lỗi sớm ở HTTP; nó không bảo vệ queue consumer, import hoặc persistence reconstitution. Domain không cần import jakarta.validation.

## 8. Database constraints bảo vệ dữ liệu dưới cạnh tranh

```sql
CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    learner_id UUID NOT NULL,
    course_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT ck_enrollment_status
        CHECK (status IN ('ACTIVE', 'CANCELLED', 'COMPLETED'))
);

CREATE UNIQUE INDEX uq_active_enrollment
ON enrollments (tenant_id, learner_id, course_id)
WHERE status = 'ACTIVE';
```

Domain validation vẫn cần vì object trong bộ nhớ cũng phải hợp lệ và unit test cần kiểm tra rule mà không mở database. Database constraint vẫn cần vì hai request có thể cùng đọc trạng thái cũ rồi cùng ghi.

CHECK thông thường không thể so sánh số enrollment của nhiều row với capacity ở bảng Course. Cần transaction/row lock, atomic counter/reservation hoặc consistency model phù hợp; unique index chỉ bảo vệ uniqueness, không tự bảo vệ quota.

## 9. Chuyển validation error thành phản hồi đúng nghĩa

Domain không nên biết HTTP status. Nó có thể ném exception domain có mã ổn định hoặc trả result type; inbound adapter/error mapper chuyển thành response.

| Trường hợp | Phản hồi API thường dùng |
| --- | --- |
| JSON sai hoặc thiếu field | 400 |
| Value Object không hợp lệ | 400 hoặc 422 theo API contract |
| Không có quyền | 403 |
| Course không tồn tại | 404 |
| Course đầy/đóng đăng ký | 409 |
| Database unavailable | 503 |

Không bắt mọi RuntimeException rồi trả 400. Lỗi lập trình, dữ liệu persisted sai và lỗi hạ tầng phải được phân loại riêng. Không trả stack trace hoặc chi tiết SQL cho client.

## 10. Kiểm thử invariant bằng JUnit 5

### 10.1. Value Object: normalization và giá trị biên

```java
package com.acme.learning.course.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CourseCodeTest {
    @Test
    void trimsAndNormalizesToUppercase() {
        var code = CourseCode.of(" clean101 ");
        assertEquals("CLEAN101", code.value());
    }

    @Test
    void rejectsTooShortCode() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("ABC")
        );
    }

    @Test
    void rejectsInvalidFirstCharacter() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("1CLEAN")
        );
    }

    @Test
    void rejectsSpecialCharacters() {
        assertThrows(
            InvalidCourseCode.class,
            () -> CourseCode.of("CLEAN-101")
        );
    }

    @Test
    void equalNormalizedValuesAreEqual() {
        assertEquals(
            CourseCode.of("clean101"),
            CourseCode.of(" CLEAN101 ")
        );
    }
}
```

### 10.2. Entity: kiểm tra state transition

```java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentTest {
    private Enrollment activeEnrollment() {
        return Enrollment.register(
            new EnrollmentId(UUID.randomUUID()),
            new LearnerId(UUID.randomUUID()),
            new CourseId(UUID.randomUUID()),
            Instant.parse("2026-01-10T09:00:00Z")
        );
    }

    @Test
    void newEnrollmentIsActive() {
        assertEquals(
            EnrollmentStatus.ACTIVE,
            activeEnrollment().status()
        );
    }

    @Test
    void activeEnrollmentCanBeCancelled() {
        var enrollment = activeEnrollment();
        enrollment.cancel();
        assertEquals(EnrollmentStatus.CANCELLED, enrollment.status());
    }

    @Test
    void cancelledEnrollmentCannotBeCancelledAgain() {
        var enrollment = activeEnrollment();
        enrollment.cancel();

        assertThrows(
            InvalidEnrollmentTransition.class,
            enrollment::cancel
        );
    }
}
```

### 10.3. Persistence mapper: dữ liệu cũ không hợp lệ phải bị phát hiện

```java
package com.acme.learning.enrollment.adapter.out.persistence;

import com.acme.learning.enrollment.domain.EnrollmentStatus;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollmentMapperTest {
    private final EnrollmentMapper mapper = new EnrollmentMapper();

    @Test
    void mapsValidStoredRowThroughDomainFactory() {
        var row = new EnrollmentRow(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "ACTIVE",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertEquals(
            EnrollmentStatus.ACTIVE,
            mapper.toDomain(row).status()
        );
    }

    @Test
    void rejectsUnknownPersistedStatus() {
        var row = new EnrollmentRow(
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "PAUSED_UNKNOWN",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertThrows(
            InvalidStoredEnrollment.class,
            () -> mapper.toDomain(row)
        );
    }

    @Test
    void rejectsMalformedPersistedId() {
        var row = new EnrollmentRow(
            "not-a-uuid",
            UUID.randomUUID().toString(),
            UUID.randomUUID().toString(),
            "ACTIVE",
            Instant.parse("2026-01-10T09:00:00Z")
        );

        assertThrows(
            InvalidStoredEnrollment.class,
            () -> mapper.toDomain(row)
        );
    }
}
```

### 10.4. Kiểm thử database constraint riêng

Integration test với database thật nên xác minh status ngoài tập cho phép bị từ chối; enrollment ACTIVE trùng tenant/learner/course bị unique index từ chối; transaction rollback khi insert thất bại; và hai request cạnh tranh không vượt capacity.

Fake repository không chứng minh unique index hoặc locking hoạt động. Unit test chứng minh invariant domain; integration test chứng minh adapter/database thực hiện đúng contract.

## 11. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ validate ở controller | Queue/import/internal call bỏ qua | Kiểm tra invariant trong VO/entity |
| Public setter cho field quan trọng | Object có thể sai sau khi tạo | Immutable VO, method transition |
| Constructor không kiểm tra null | Object sai đi sâu vào hệ thống | Factory/canonical constructor |
| Domain import Spring/Jakarta Validation | Core phụ thuộc framework | Validation thuần Java |
| ORM hydrate thẳng domain entity | Có thể bỏ qua factory | Persistence model + mapper |
| Dữ liệu cũ sai được map sang default | Che corruption | Reject, quarantine hoặc migration |
| Query database trong Entity | Domain phụ thuộc hạ tầng | Use case + output port |
| Chỉ check quota trong Java | Race condition vượt sức chứa | Transaction/locking + DB constraint |
| Bắt mọi exception rồi trả 400 | Che lỗi lập trình/hạ tầng | Error mapping theo loại lỗi |

## 12. Quy trình áp dụng và checklist

1. Liệt kê invariant của từng Entity và Value Object.
2. Phân biệt rule kiểm tra từ giá trị với rule cần dữ kiện bên ngoài.
3. Tạo Value Object immutable có constructor/factory kiểm tra.
4. Kiểm soát Entity constructor và state transition; không mở setter tùy tiện.
5. Tạo reconstitution path có validation cho persistence data.
6. Giữ transport validation ở inbound adapter.
7. Đặt cross-aggregate rules trong use case/domain policy qua ports.
8. Bổ sung database constraints cho uniqueness, reference và concurrency.
9. Viết unit test cho valid/invalid values, state transition và policy.
10. Viết integration test cho mapper, transaction và constraints.

Khi review, xác nhận mọi Value Object được tạo qua factory đã kiểm tra; Entity chỉ thay đổi qua method nghiệp vụ; mapper gọi reconstitution; domain không import framework; và database có constraint cho các invariant cần bảo vệ dưới concurrency.

## 13. Bài tập thực hành

1. **CourseCode:** Tạo Value Object uppercase, dài 4–12 ký tự, bắt đầu bằng chữ cái. Viết test normalization, ký tự sai và độ dài biên.
2. **Certificate:** Thiết kế trạng thái DRAFT, ISSUED, REVOKED. Chỉ DRAFT được issue và chỉ ISSUED được revoke. Viết test mọi transition.
3. **Upload:** Phân loại file quá lớn, content type sai, giảng viên không có quyền, malware và storage key trùng. Xác định boundary, use case, scanner adapter và database chịu trách nhiệm nào.
4. **Legacy row:** Database chứa status PAUSED nhưng domain chỉ hỗ trợ ACTIVE, CANCELLED, COMPLETED. Thiết kế mapper, monitoring và migration; giải thích vì sao không tự map sang CANCELLED.
5. **Capacity race:** Hai học viên tranh chỗ cuối. Đề xuất transaction/locking hoặc atomic reservation cùng constraint để không vượt capacity.

**Kết luận:** Invariant phải được bảo vệ tại **Entity và Value Object**, nơi sở hữu giá trị và trạng thái. Boundary kiểm tra dữ liệu giao thức; use case phối hợp quy tắc cần dữ kiện bên ngoài; persistence mapper khôi phục object qua factory có kiểm tra; database constraint bảo vệ tính toàn vẹn dưới cạnh tranh. Khi mọi đường tạo và thay đổi đều đi qua constructor, factory hoặc method có validation, domain không phải tin rằng mọi caller đều nhớ kiểm tra — và **Dependency Rule** vẫn được giữ vì chính sách không phụ thuộc framework hay database.
