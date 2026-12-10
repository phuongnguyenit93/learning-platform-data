# Xử lý quy tắc cần truy vấn dữ liệu như tính duy nhất và hạn mức tổng hợp

## 1. Vì sao có validation không thể kiểm tra trên một object?

Một nền tảng học tập cho phép người học đăng ký khóa học. Các quy tắc nghiệp vụ gồm:

- Mỗi người học chỉ có một đăng ký đang hoạt động cho một đợt mở lớp.
- Một người học có tối đa **3 đăng ký đang hoạt động trong một học kỳ**.
- Một đợt mở lớp có tối đa **30 chỗ**.
- Chỉ đợt đang mở mới nhận đăng ký.

Kiểm tra ID, chuỗi rỗng hoặc định dạng email có thể thực hiện ngay trên request. Nhưng để biết người học đã đăng ký chưa, đang có bao nhiêu đăng ký trong học kỳ, hoặc còn chỗ hay không, ứng dụng phải **truy vấn trạng thái hiện tại**.

Đây là validation dựa trên dữ liệu (data-dependent validation). Thách thức kiến trúc là giữ ý nghĩa quy tắc trong domain/application, không để chúng phụ thuộc SQL, ORM hoặc HTTP framework. Đồng thời, kết quả truy vấn đúng tại thời điểm đọc có thể trở nên sai trước khi ghi.

Bài thuộc chương **Validation** của module Clean Architecture. Mục tiêu là thiết kế validation cần tra cứu dữ liệu như uniqueness và aggregate limits, bảo vệ chúng bằng transaction/constraint, và kiểm thử hành vi khi nhiều request chạy đồng thời.

Sau bài, người học có thể phân biệt input validation, domain invariant và data-dependent rule; đặt query qua port; giữ policy thuần; nhận diện TOCTOU; bảo vệ uniqueness/hạn mức bằng transaction và constraint; phân loại lỗi; viết unit và integration tests.

## 2. Các tầng validation có trách nhiệm khác nhau

| Tầng | Ví dụ | Nơi xử lý |
| --- | --- | --- |
| **Input/schema validation** | ID sai định dạng, thiếu trường bắt buộc | HTTP/CLI/message adapter |
| **Domain invariant** | Capacity âm, transition không hợp lệ | Entity/value object/domain policy |
| **Data-dependent rule** | Đã đăng ký chưa? Đạt giới hạn học kỳ chưa? | Application policy qua query port |
| **Concurrent invariant** | Hai request cùng tranh chỗ cuối | Transaction/constraint/locking trong persistence adapter |

JSON sai kiểu là lỗi đầu vào giao thức; không cần đưa JSON parser vào domain. Nhưng “người học không được vượt quá ba đăng ký đang hoạt động trong một học kỳ” là policy nghiệp vụ và phải được bảo vệ ở server.

**Query cung cấp facts; policy quyết định facts có thỏa quy tắc hay không.** Adapter thực hiện truy vấn, domain/application sở hữu ý nghĩa của kết quả.

## 3. Phân biệt uniqueness và aggregate limit

| Quy tắc | Phạm vi dữ liệu | Cách bảo vệ phù hợp |
| --- | --- | --- |
| Uniqueness | Một student + một offering | Unique constraint/index |
| Quota người học | Nhiều Enrollment của một student trong term | Locked quota row hoặc serialize |
| Sức chứa offering | Nhiều Enrollment của một offering | Locked/conditional update |

Uniqueness thường được bảo vệ bằng **unique constraint/index**. Aggregate limit cần tính tổng hoặc duy trì counter; một CHECK constraint trên một row Enrollment không thể bảo đảm tổng số row. Capacity là invariant có tranh chấp, cần thao tác nguyên tử.

Quy ước ví dụ: hủy đăng ký chuyển Enrollment sang `CANCELLED`, giải phóng quota và chỗ. Người học có thể đăng ký lại sau khi hủy; uniqueness chỉ áp dụng cho `PENDING` và `APPROVED`.

## 4. Query trước rồi insert có race condition

Một cách kiểm tra ngây thơ:

~~~text
SELECT xem người học đã đăng ký chưa
SELECT số Enrollment đang hoạt động trong kỳ
SELECT số chỗ đã được giữ
IF hợp lệ:
    INSERT Enrollment
~~~

Hai request có thể cùng đọc:

~~~text
Request A: activeCount = 2, max = 3
Request B: activeCount = 2, max = 3

A: thấy còn một chỗ trong quota
B: thấy còn một chỗ trong quota
A: INSERT -> activeCount thành 3
B: INSERT -> activeCount thành 4
~~~

Đây là **time-of-check to time-of-use (TOCTOU)**: dữ liệu đổi giữa lúc kiểm tra và lúc ghi. `SELECT COUNT(*)` rồi `INSERT` không tự bảo vệ hạn mức, kể cả mỗi câu chạy trong transaction `READ COMMITTED`.

Phân biệt hai mục đích:

- **Preview/pre-check:** đọc để hiển thị thông báo sớm. Kết quả chỉ là snapshot, có thể cũ.
- **Command/commit:** kiểm tra lại và ghi trong transaction có cơ chế concurrency. Đây mới là nơi quyết định cuối cùng.

Nếu preview báo “còn chỗ”, command vẫn có thể trả “đã hết chỗ” vì request khác đã commit trước. UI phải xử lý kết quả cuối từ server.

## 5. Đặt policy trong domain, query qua port

Domain không nhận `Connection`, `EntityManager` hoặc ORM entity. Nó nhận facts đã được adapter đọc và ánh xạ:

~~~java
// domain/RegistrationFacts.java
package com.acme.enrollment.domain;

public record RegistrationFacts(
    boolean alreadyActive,
    boolean offeringOpen,
    int activeInTerm,
    int maxActiveInTerm,
    int reservedSeats,
    int capacity
) {
    public RegistrationFacts {
        if (activeInTerm < 0 || maxActiveInTerm < 0 ||
            reservedSeats < 0 || capacity < 0) {
            throw new IllegalArgumentException("NEGATIVE_COUNT");
        }
        if (activeInTerm > maxActiveInTerm ||
            reservedSeats > capacity) {
            throw new IllegalArgumentException("INCONSISTENT_FACTS");
        }
    }
}
~~~

Policy thuần:

~~~java
// domain/RegistrationPolicy.java
package com.acme.enrollment.domain;

public final class RegistrationPolicy {
    public enum Decision {
        ALLOWED,
        ALREADY_REGISTERED,
        OFFERING_CLOSED,
        TERM_LIMIT_REACHED,
        OFFERING_FULL
    }

    public Decision evaluate(RegistrationFacts facts) {
        if (facts.alreadyActive()) {
            return Decision.ALREADY_REGISTERED;
        }
        if (!facts.offeringOpen()) {
            return Decision.OFFERING_CLOSED;
        }
        if (facts.activeInTerm() >= facts.maxActiveInTerm()) {
            return Decision.TERM_LIMIT_REACHED;
        }
        if (facts.reservedSeats() >= facts.capacity()) {
            return Decision.OFFERING_FULL;
        }
        return Decision.ALLOWED;
    }
}
~~~

Thứ tự quyết định là một phần của business contract. Ví dụ, người đã đăng ký nhận `ALREADY_REGISTERED` kể cả khi offering vừa đóng. Nếu muốn ưu tiên `OFFERING_CLOSED`, đổi thứ tự có chủ ý và cập nhật tests.

Một custom Bean Validation constraint có truy vấn database cũng chỉ là **pre-check**: nó cải thiện thông báo nhưng vẫn có race giữa validate và commit. Không dùng validator annotation thay unique index hoặc transaction guard.

## 6. Query port và preview use case

~~~java
// application/RegistrationFactsReader.java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.RegistrationFacts;
import java.util.Optional;
import java.util.UUID;

public interface RegistrationFactsReader {
    Optional<RegistrationFacts> load(UUID studentId, UUID offeringId);
}
~~~

Kết quả preview:

~~~java
package com.acme.enrollment.application;

public sealed interface PreviewResult {
    record Eligible() implements PreviewResult {}
    record OfferingNotFound() implements PreviewResult {}
    record AlreadyRegistered() implements PreviewResult {}
    record OfferingClosed() implements PreviewResult {}
    record TermLimitReached() implements PreviewResult {}
    record OfferingFull() implements PreviewResult {}
}
~~~

Use case:

~~~java
package com.acme.enrollment.application;

import com.acme.enrollment.domain.RegistrationPolicy;
import java.util.UUID;

public final class PreviewRegistration {
    private final RegistrationFactsReader reader;
    private final RegistrationPolicy policy;

    public PreviewRegistration(
        RegistrationFactsReader reader,
        RegistrationPolicy policy
    ) {
        this.reader = reader;
        this.policy = policy;
    }

    public PreviewResult execute(UUID studentId, UUID offeringId) {
        var facts = reader.load(studentId, offeringId);
        if (facts.isEmpty()) {
            return new PreviewResult.OfferingNotFound();
        }

        return switch (policy.evaluate(facts.get())) {
            case ALLOWED -> new PreviewResult.Eligible();
            case ALREADY_REGISTERED -> new PreviewResult.AlreadyRegistered();
            case OFFERING_CLOSED -> new PreviewResult.OfferingClosed();
            case TERM_LIMIT_REACHED -> new PreviewResult.TermLimitReached();
            case OFFERING_FULL -> new PreviewResult.OfferingFull();
        };
    }
}
~~~

Preview phục vụ UI; nó **không giữ chỗ** và không bảo đảm lần submit sau vẫn thành công. `eligible: true` chỉ có nghĩa facts tại thời điểm truy vấn thỏa policy.

## 7. Command port biểu đạt thao tác nguyên tử

Khi người học thực sự đăng ký, application gọi output port có contract rõ:

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public interface EnrollmentRegistration {
    RegistrationOutcome registerAtomically(UUID studentId, UUID offeringId);
}
~~~

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public sealed interface RegistrationOutcome {
    record Created(UUID enrollmentId) implements RegistrationOutcome {}
    record AlreadyRegistered(UUID enrollmentId) implements RegistrationOutcome {}
    record OfferingNotFound() implements RegistrationOutcome {}
    record OfferingClosed() implements RegistrationOutcome {}
    record TermLimitReached() implements RegistrationOutcome {}
    record OfferingFull() implements RegistrationOutcome {}
}
~~~

~~~java
package com.acme.enrollment.application;

import java.util.UUID;

public final class RegisterEnrollment {
    private final EnrollmentRegistration registration;

    public RegisterEnrollment(EnrollmentRegistration registration) {
        this.registration = registration;
    }

    public RegistrationOutcome execute(UUID studentId, UUID offeringId) {
        if (studentId == null || offeringId == null) {
            throw new IllegalArgumentException("INVALID_COMMAND");
        }
        return registration.registerAtomically(studentId, offeringId);
    }
}
~~~

`registerAtomically` là một boundary nghiệp vụ: `Created` chỉ được trả sau khi Enrollment và counter liên quan đã commit. Adapter được phép query database và dùng transaction/locking; application không nhận SQL hay driver type.

## 8. Database constraint bảo vệ uniqueness và counter

Schema PostgreSQL minh họa:

~~~sql
CREATE TABLE student_term_quota (
    student_id UUID NOT NULL,
    term_id UUID NOT NULL,
    active_count INTEGER NOT NULL CHECK (active_count >= 0),
    max_active INTEGER NOT NULL CHECK (max_active >= 0),
    PRIMARY KEY (student_id, term_id),
    CHECK (active_count <= max_active)
);

CREATE TABLE offerings (
    offering_id UUID PRIMARY KEY,
    term_id UUID NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('OPEN', 'CLOSED')),
    capacity INTEGER NOT NULL CHECK (capacity >= 0),
    reserved_seats INTEGER NOT NULL CHECK (reserved_seats >= 0),
    CHECK (reserved_seats <= capacity)
);

CREATE TABLE enrollments (
    enrollment_id UUID PRIMARY KEY,
    student_id UUID NOT NULL,
    offering_id UUID NOT NULL REFERENCES offerings(offering_id),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'APPROVED', 'CANCELLED'))
);

CREATE UNIQUE INDEX uq_active_student_offering
    ON enrollments(student_id, offering_id)
    WHERE status IN ('PENDING', 'APPROVED');
~~~

Partial unique index cho phép đăng ký lại sau khi bản ghi cũ chuyển `CANCELLED`, nhưng không cho hai đăng ký đang hoạt động cùng cặp student/offering. `CHECK` bảo vệ counter trên từng row; unique index bảo vệ khóa nghiệp vụ. Quota rows phải được provision trước. Nếu thiếu row, đó là lỗi provisioning/invariant dữ liệu, không giả làm `TERM_LIMIT_REACHED`.

`offerings.term_id` được xem là bất biến trong flow này. Nếu cho phép đổi term, thao tác đổi phải điều phối lại quota/counter trong transaction.

## 9. Bảo vệ hạn mức tổng hợp bằng transaction và row locks

Duy trì hai counter:

- `student_term_quota.active_count`: số đăng ký hoạt động của một student trong term.
- `offerings.reserved_seats`: số chỗ đang được giữ trong một offering.

Quy trình trong **một transaction**:

1. Đọc `term_id` của offering; trường này bất biến trong flow đăng ký.
2. Khóa quota row bằng `SELECT ... FOR UPDATE`.
3. Khóa offering row bằng `SELECT ... FOR UPDATE`.
4. Đọc Enrollment đang hoạt động và tạo facts từ các row đã khóa.
5. Chạy `RegistrationPolicy`.
6. Nếu bị từ chối, không thực hiện write.
7. Nếu được phép, tăng quota, tăng reserved seats, insert Enrollment và outbox event nếu cần.
8. Commit rồi mới trả `Created`.

SQL cốt lõi (dùng bind parameters, không nối chuỗi đầu vào):

Tên tham số `:student_id` và `:offering_id` dưới đây là ký hiệu bind minh họa; JDBC driver/template thực tế ánh xạ chúng sang placeholder mà thư viện hỗ trợ, chẳng hạn `$1` hoặc `?`.

~~~sql
BEGIN;

-- term_id bất biến trong flow này.
SELECT term_id
FROM offerings
WHERE offering_id = :offering_id;

-- Khóa quota trước.
SELECT active_count, max_active
FROM student_term_quota
WHERE student_id = :student_id
  AND term_id = :term_id
FOR UPDATE;

-- Khóa offering sau, giữ thứ tự khóa nhất quán.
SELECT status, capacity, reserved_seats, term_id
FROM offerings
WHERE offering_id = :offering_id
FOR UPDATE;

-- Sau khi giữ locks, đọc duplicate.
SELECT enrollment_id
FROM enrollments
WHERE student_id = :student_id
  AND offering_id = :offering_id
  AND status IN ('PENDING', 'APPROVED');

-- Chỉ khi policy ALLOWED:
UPDATE student_term_quota
SET active_count = active_count + 1
WHERE student_id = :student_id
  AND term_id = :term_id
  AND active_count < max_active;

UPDATE offerings
SET reserved_seats = reserved_seats + 1
WHERE offering_id = :offering_id
  AND status = 'OPEN'
  AND reserved_seats < capacity;

INSERT INTO enrollments (
    enrollment_id, student_id, offering_id, status
) VALUES (
    :enrollment_id, :student_id, :offering_id, 'PENDING'
);

-- Nếu cần outbox, insert event tại đây trong cùng transaction.
COMMIT;
~~~

Adapter phải kiểm tra mỗi `UPDATE` cập nhật đúng một row; nếu không, rollback toàn transaction. Hai counter và Enrollment **không được commit riêng lẻ**. Nếu policy từ chối, không có write.

### Vì sao khóa quota trước rồi offering?

Mọi đường ghi liên quan phải dùng thứ tự khóa nhất quán để giảm deadlock. Với lệnh hủy cũng cần thứ tự khóa tương thích. Nếu một thao tác giữ nhiều quota/offering rows, khóa theo thứ tự ID ổn định.

Đọc `term_id` trước khi khóa quota chỉ an toàn nếu term bất biến; khi khóa offering, kiểm tra lại term. Nếu offering biến mất hoặc term thay đổi, hủy transaction và xử lý theo contract.

Ở isolation `READ COMMITTED`, hai transaction có thể cùng đọc count 2 rồi cùng insert, làm count thành 4. Row lock trên quota serializes các command của cùng student/term; conditional updates và constraints tạo lớp bảo vệ bổ sung. Một lựa chọn khác là `SERIALIZABLE` kèm retry toàn transaction khi serialization failure.

## 10. Adapter thực hiện query và gọi domain policy

Pseudocode Java mô tả cấu trúc adapter:

~~~java
public final class JdbcEnrollmentRegistration
    implements EnrollmentRegistration {

    private final JdbcTransactionRunner transactions;
    private final RegistrationPolicy policy;
    private final EnrollmentIdGenerator ids;

    public JdbcEnrollmentRegistration(
        JdbcTransactionRunner transactions,
        RegistrationPolicy policy,
        EnrollmentIdGenerator ids
    ) {
        this.transactions = transactions;
        this.policy = policy;
        this.ids = ids;
    }

    @Override
    public RegistrationOutcome registerAtomically(
        UUID studentId,
        UUID offeringId
    ) {
        return transactions.inTransaction(connection -> {
            // Đọc term, khóa quota rồi offering.
            // Đọc duplicate và tạo facts từ cùng transaction.
            LockedRegistrationState state =
                loadAndLockState(connection, studentId, offeringId);

            if (state == null) {
                return new RegistrationOutcome.OfferingNotFound();
            }

            var decision = policy.evaluate(state.facts());
            if (decision != RegistrationPolicy.Decision.ALLOWED) {
                return mapDenial(decision, state);
            }

            incrementQuota(connection, state);
            reserveOfferingSeat(connection, state);

            UUID enrollmentId = ids.next();
            insertEnrollment(
                connection, enrollmentId, studentId, offeringId
            );
            insertOutboxIfRequired(
                connection, enrollmentId, studentId, offeringId
            );

            // Runner chỉ trả kết quả ra ngoài sau COMMIT.
            return new RegistrationOutcome.Created(enrollmentId);
        });
    }

    // Helper JDBC thực thi SQL ở mục 9, kiểm row count
    // và ném lỗi nếu invariant bị phá.
}
~~~

Đây là **pseudocode có chủ ý**: `JdbcTransactionRunner`, `LockedRegistrationState`, `EnrollmentIdGenerator` và các helper cần được triển khai. Contract của runner phải rollback khi callback ném lỗi, commit khi callback thành công và không trả `Created` trước khi commit được xác nhận.

Adapter không sở hữu business rule chỉ vì nó gọi policy. Nó cung cấp facts nhất quán từ database rồi gọi policy thuần thuộc domain; hướng phụ thuộc vẫn là adapter → domain. Port có tên `registerAtomically` gom các thao tác cần cùng transaction thành một contract có ý nghĩa, thay vì để use case điều khiển từng câu SQL.

Nếu unique index phát hiện duplicate từ một đường ghi cạnh tranh khác, transaction phải rollback toàn bộ counter changes. Adapter chỉ map lỗi vi phạm đúng constraint uniqueness thành `AlreadyRegistered` sau khi xác minh bản ghi tương ứng; constraint errors khác là lỗi dữ liệu/hạ tầng. Với PostgreSQL, sau constraint violation transaction ở trạng thái failed; phải rollback trước khi query xác minh trong transaction mới, không tiếp tục query trong transaction đã lỗi.

### Cancellation cũng phải cập nhật counter

Khi Enrollment chuyển từ `PENDING`/`APPROVED` sang `CANCELLED`, cùng transaction cần cập nhật trạng thái, giảm `active_count`, giảm `reserved_seats` và ghi event nếu có. Nếu chỉ đổi trạng thái mà quên counter, dữ liệu sẽ lệch. Hệ thống nhiều đường ghi nên có reconciliation/monitoring để phát hiện drift.

## 11. Phân loại kết quả nghiệp vụ và lỗi kỹ thuật

| Tình huống | Kết quả phù hợp |
| --- | --- |
| Đã có Enrollment hoạt động | `AlreadyRegistered` |
| Offering đã đóng | `OfferingClosed` |
| Đạt quota học kỳ | `TermLimitReached` |
| Offering hết chỗ | `OfferingFull` |
| Offering không tồn tại | `OfferingNotFound` |
| Counter/version đổi ngoài dự kiến | Retryable conflict hoặc technical concurrency error |
| Database timeout | Technical failure |
| Không rõ commit đã thành công chưa | Unknown outcome; cần idempotency/reconciliation |

Không catch mọi `SQLException` rồi trả `OfferingFull`. Làm vậy biến database outage thành từ chối nghiệp vụ và che tín hiệu giám sát.

Nếu connection mất ngay lúc commit, caller có thể không biết transaction đã commit hay chưa. Dùng operation ID/idempotency key hoặc tra business key để retry an toàn; không tự khẳng định rollback.

HTTP adapter có thể map `OfferingNotFound` thành 404; `TermLimitReached`/`OfferingFull` thành 409 hoặc 422 theo API contract; lỗi kỹ thuật thành 5xx với correlation ID, không lộ SQL detail.

## 12. Unit tests cho domain policy

Policy thuần có thể kiểm thử không cần DB:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegistrationPolicyTest {
    private final RegistrationPolicy policy =
        new RegistrationPolicy();

    private RegistrationFacts facts(
        boolean duplicate, boolean open,
        int active, int max, int reserved, int capacity
    ) {
        return new RegistrationFacts(
            duplicate, open, active, max, reserved, capacity
        );
    }

    @Test
    void allowsWhenAllRulesAreSatisfied() {
        assertEquals(
            RegistrationPolicy.Decision.ALLOWED,
            policy.evaluate(facts(false, true, 2, 3, 29, 30))
        );
    }

    @Test
    void duplicateHasDefinedPriority() {
        assertEquals(
            RegistrationPolicy.Decision.ALREADY_REGISTERED,
            policy.evaluate(facts(true, false, 3, 3, 30, 30))
        );
    }

    @Test
    void rejectsTermLimitAtTheBoundary() {
        assertEquals(
            RegistrationPolicy.Decision.TERM_LIMIT_REACHED,
            policy.evaluate(facts(false, true, 3, 3, 10, 30))
        );
    }

    @Test
    void rejectsFullOfferingAtTheBoundary() {
        assertEquals(
            RegistrationPolicy.Decision.OFFERING_FULL,
            policy.evaluate(facts(false, true, 1, 3, 30, 30))
        );
    }

    @Test
    void rejectsClosedOffering() {
        assertEquals(
            RegistrationPolicy.Decision.OFFERING_CLOSED,
            policy.evaluate(facts(false, false, 1, 3, 10, 30))
        );
    }
}
~~~

Tests bảo vệ thứ tự và ngưỡng (`>=`, không phải `>`). Bổ sung boundary cases: capacity 0, maxActive 0, count âm và reserved lớn hơn capacity. Constructor `RegistrationFacts` đã từ chối số âm/trạng thái counter không nhất quán.

## 13. Use case và integration/concurrency tests

### Use case test

~~~java
@Test
void delegatesRegistrationAndReturnsAtomicOutcome() {
    UUID studentId = UUID.randomUUID();
    UUID offeringId = UUID.randomUUID();
    UUID enrollmentId = UUID.randomUUID();

    EnrollmentRegistration port = (student, offering) -> {
        assertEquals(studentId, student);
        assertEquals(offeringId, offering);
        return new RegistrationOutcome.Created(enrollmentId);
    };

    RegisterEnrollment useCase = new RegisterEnrollment(port);

    assertEquals(
        new RegistrationOutcome.Created(enrollmentId),
        useCase.execute(studentId, offeringId)
    );
}
~~~

Test này xác nhận command đi qua đúng port; **không** chứng minh adapter có transaction/locking đúng.

### Integration test hạn mức với database thật

Dùng database cùng engine chính như production (ví dụ PostgreSQL qua Testcontainers), hai connection và fixture đã provision quota row:

~~~java
// Pseudocode: hai offering cùng term,
// quota student có max_active=1, active_count=0.
var first = executor.submit(() ->
    registrationA.registerAtomically(studentId, offeringA)
);
var second = executor.submit(() ->
    registrationB.registerAtomically(studentId, offeringB)
);

var outcomes = List.of(first.get(), second.get());

assertEquals(
    1,
    outcomes.stream()
        .filter(RegistrationOutcome.Created.class::isInstance)
        .count()
);
assertEquals(1, readCommittedActiveCount(studentId, termId));
assertTrue(readCommittedActiveCount(studentId, termId) <= 1);
~~~

Test tương tự cho **một chỗ cuối**: hai student khác nhau cùng đăng ký offering capacity 1; chỉ một `Created`, `reserved_seats` bằng 1.

Test uniqueness: hai request cùng student/offering chạy song song; chỉ một Enrollment active tồn tại và counter không tăng hai lần.

### Fault injection

Ép `INSERT enrollments` hoặc `INSERT outbox` thất bại sau khi adapter đã tăng counter. Đọc bằng connection mới và xác nhận:
- `active_count` không tăng,
- `reserved_seats` không tăng,
- Enrollment không tồn tại,
- outbox event không tồn tại.

Đây là cách kiểm **rollback thật**; fake repository không thay thế được.

## 14. Anti-pattern và checklist thiết kế

| Anti-pattern | Vấn đề | Điều chỉnh |
| --- | --- | --- |
| Query exists rồi insert, không unique constraint | Race tạo duplicate | Unique index + map đúng conflict |
| COUNT rồi insert ở READ COMMITTED | Hai request cùng vượt quota | Locked quota row/conditional update hoặc serializable + retry |
| Chỉ validate ở frontend | Bypass được | Server-side policy và persistence guard |
| Domain gọi repository/SQL trực tiếp | Vi phạm Dependency Rule | Facts qua port; policy thuần |
| ORM entity làm validation model | Coupling schema/lifecycle | Facts DTO/record và mapper |
| Catch mọi DB error thành “hết chỗ” | Che outage/bug | Error taxonomy |
| Trả success trước commit | Báo thành công giả | Outcome sau commit |
| Tăng counter và insert ở hai transaction | Counter drift | Một transaction atomic |
| Cancellation quên giảm counter | Quota/capacity bị rò | Cùng transaction khi đổi trạng thái |
| Dùng preview như reservation | Snapshot stale | Revalidate trong command transaction |

Trước khi hoàn tất data-dependent validation, hãy kiểm tra:

- Quy tắc là **unique, per-row hay aggregate limit**?
- Facts nào cần đọc và port nào sở hữu query?
- Policy có thể test thuần với facts không?
- Preview có được công bố là snapshot không?
- Hai requests cùng đọc một snapshot sẽ được xử lý ra sao?
- Database có unique/check constraint phù hợp không?
- Aggregate counter được lock/conditional update/serialize thế nào?
- Create, cancel và admin adjustment có giữ cùng invariant?
- Các thay đổi có cùng commit/rollback không?
- Retry có idempotent và có giới hạn không?
- Technical failure có tách khỏi business rejection không?
- Tests có dùng DB thật cho concurrency và rollback không?

## 15. Tổng kết

Quy tắc cần truy vấn dữ liệu không nên biến domain thành nơi gọi database. Hãy **đọc facts qua port, đánh giá bằng policy có ý nghĩa nghiệp vụ, rồi bảo vệ kết quả ghi bằng transaction và constraint**.

Với uniqueness, database unique index là lớp bảo vệ cuối. Với aggregate limits, cần cơ chế đồng bộ như locked quota row, conditional update hoặc serializable transaction có retry. Một lần query trước insert không đủ khi có concurrent requests.

Trong Clean Architecture, adapter truy vấn và ánh xạ dữ liệu; domain/application sở hữu policy và outcome; use case gọi output port; persistence adapter bảo đảm uniqueness, counter, transaction và commit semantics; tests tách unit policy khỏi integration/concurrency/rollback.

**Validation đúng không chỉ trả lời “dữ liệu hiện tại có hợp lệ không?”, mà còn bảo đảm “sau khi commit, invariant vẫn đúng dù nhiều request chạy đồng thời”.**
