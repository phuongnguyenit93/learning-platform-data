# Kết hợp CQRS mà không mặc định tách cơ sở dữ liệu hoặc dùng event sourcing

## 1. CQRS tách cách ghi và cách đọc

CQRS (Command Query Responsibility Segregation) tách hai mục đích:

- **Command** yêu cầu thay đổi trạng thái và thực thi quy tắc nghiệp vụ.
- **Query** chỉ đọc dữ liệu, không gây side effect.

Một hệ thống học tập có thể cần lệnh đăng ký học viên và màn hình hiển thị số người đã đăng ký. Hai thao tác có nhu cầu khác nhau: command phải bảo vệ sức chứa và chống đăng ký trùng; query cần trả dữ liệu gọn, dễ hiển thị. CQRS cho phép thiết kế hai luồng phù hợp với từng mục đích.

**CQRS không đồng nghĩa với hai database, microservices hay event sourcing.** Có thể tách command/query model ở application và dùng chung một database quan hệ. Chỉ thêm read database hoặc event sourcing khi có yêu cầu cụ thể về tải đọc, scale độc lập, lịch sử thay đổi hoặc projection bất đồng bộ.

Bài thuộc chương **Đối chiếu kiến trúc** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể tách command và query ở mức use case, đặt hai port ở application, dùng chung persistence khi phù hợp, chọn read projection riêng và kiểm thử consistency mà không thêm event sourcing một cách máy móc.

## 2. Phân biệt các lựa chọn thường bị đánh đồng

| Khái niệm | Điều được tách | Điều không bắt buộc |
| --- | --- | --- |
| CQRS | Model/handler xử lý command và query | Hai database |
| Database-per-side | Nơi lưu write model và read model | Event sourcing |
| Event sourcing | Nguồn sự thật là chuỗi event, state được dựng từ event | CQRS |
| Outbox/projection | Cách phát event và cập nhật read model tin cậy | Event sourcing |

CRUD thông thường vẫn phù hợp khi thao tác đọc và ghi đơn giản, dùng cùng model và chưa có nhu cầu tối ưu riêng. CQRS hữu ích khi command và query có quy tắc, hình dạng dữ liệu hoặc tải khác nhau rõ rệt.

Ví dụ:

- `EnrollLearner` là command: kiểm tra điều kiện đăng ký, ghi enrollment và trả kết quả.
- `GetCourseEnrollmentSummary` là query: trả tên khóa học, sức chứa và số người đang đăng ký.
- Query có thể dùng SQL projection để lấy dữ liệu từ nhiều bảng, trong khi command dùng transaction để bảo vệ invariant.

Không cần tạo hai service chỉ để có hai handler. Ranh giới ban đầu có thể chỉ là hai use case và hai output port trong cùng application.

## 3. Tách command và query ở application

Command mô tả ý định thay đổi trạng thái:

```java
// application/EnrollLearnerCommand.java
package com.acme.learning.enrollment.application;

public record EnrollLearnerCommand(String learnerId, String courseId) {
    public EnrollLearnerCommand {
        if (learnerId == null || learnerId.isBlank()
                || courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ENROLLMENT_COMMAND");
        }
    }
}
```

Domain object chứa dữ liệu được ghi:

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
    String id,
    String learnerId,
    String courseId,
    Instant registeredAt
) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(registeredAt);
    }
}
```

Output port cho command và kết quả của nó:

```java
// application/port/out/EnrollmentWriteResult.java
package com.acme.learning.enrollment.application.port.out;

public enum EnrollmentWriteResult {
    CREATED,
    COURSE_NOT_FOUND,
    REGISTRATION_CLOSED,
    ALREADY_ENROLLED,
    COURSE_FULL
}
```

```java
// application/port/out/EnrollmentWriter.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentWriter {
    EnrollmentWriteResult enroll(Enrollment enrollment);
}
```

Query trả read model phù hợp với màn hình, không buộc trả nguyên entity:

```java
// application/port/out/CourseEnrollmentSummary.java
package com.acme.learning.enrollment.application.port.out;

public record CourseEnrollmentSummary(
    String courseId,
    String title,
    int capacity,
    int activeEnrollments
) {
    public int availableSeats() {
        return Math.max(0, capacity - activeEnrollments);
    }
}
```

```java
// application/port/out/CourseEnrollmentReader.java
package com.acme.learning.enrollment.application.port.out;

import java.util.Optional;

public interface CourseEnrollmentReader {
    Optional<CourseEnrollmentSummary> findSummary(String courseId);
}
```

Hai port đều do application sở hữu. `EnrollmentWriter` diễn đạt khả năng thay đổi trạng thái; `CourseEnrollmentReader` diễn đạt dữ liệu mà query cần. Chúng không nhắc đến JDBC, ORM, Redis hay tên database.

## 4. Command handler thực thi nghiệp vụ

Use case nhận các dependency cần thiết và trả kết quả command. ID và thời gian được cung cấp qua dependency để test xác định:

```java
// application/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    String nextId();
}
```

```java
// application/EnrollLearner.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.util.Objects;

public final class EnrollLearner {
    private final EnrollmentWriter writer;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public EnrollLearner(
            EnrollmentWriter writer,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.writer = Objects.requireNonNull(writer);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public EnrollmentWriteResult execute(EnrollLearnerCommand command) {
        var enrollment = new Enrollment(
            ids.nextId(),
            command.learnerId(),
            command.courseId(),
            clock.instant()
        );
        return writer.enroll(enrollment);
    }
}
```

Adapter thực hiện kiểm tra và ghi trong một transaction. Với đăng ký có giới hạn sức chứa, transaction cần khóa hoặc cập nhật có điều kiện để hai request đồng thời không cùng chiếm chỗ cuối:

```sql
BEGIN;

-- Khóa hàng khóa học để tuần tự hóa các lần đăng ký cùng khóa.
SELECT id, registration_open, capacity, enrolled_count
FROM courses
WHERE id = :course_id
FOR UPDATE;

-- Kiểm tra khóa tồn tại, còn mở, chưa đăng ký trùng
-- và enrolled_count < capacity.
-- Nếu không đạt điều kiện: trả kết quả tương ứng, không ghi enrollment.

INSERT INTO enrollments
    (id, learner_id, course_id, registered_at, status)
VALUES
    (:id, :learner_id, :course_id, :registered_at, 'ACTIVE');

UPDATE courses
SET enrolled_count = enrolled_count + 1
WHERE id = :course_id;

COMMIT;
```

Đây là phác thảo transaction; adapter cần rollback khi insert/update lỗi và có unique constraint cho cặp học viên/khóa học để bảo vệ trường hợp request lặp. Chi tiết khóa hàng và cú pháp có thể thay đổi theo database. Invariant được bảo vệ ở write side, không dựa vào số chỗ từ một query cache cũ.

## 5. Query handler dùng read model riêng

Query handler chỉ phụ thuộc reader port:

```java
// application/GetCourseEnrollmentSummary.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import java.util.Optional;
import java.util.Objects;

public final class GetCourseEnrollmentSummary {
    private final CourseEnrollmentReader reader;

    public GetCourseEnrollmentSummary(CourseEnrollmentReader reader) {
        this.reader = Objects.requireNonNull(reader);
    }

    public Optional<CourseEnrollmentSummary> execute(String courseId) {
        if (courseId == null || courseId.isBlank()) {
            throw new IllegalArgumentException("COURSE_ID_REQUIRED");
        }
        return reader.findSummary(courseId);
    }
}
```

Một JDBC read adapter có thể lấy projection bằng một truy vấn:

```sql
SELECT
    c.id AS course_id,
    c.title,
    c.capacity,
    COUNT(e.id) AS active_enrollments
FROM courses c
LEFT JOIN enrollments e
    ON e.course_id = c.id
   AND e.status = 'ACTIVE'
WHERE c.id = :course_id
GROUP BY c.id, c.title, c.capacity;
```

Adapter ánh xạ các cột thành `CourseEnrollmentSummary`. Đây là read model: nó được thiết kế cho nhu cầu hiển thị, không nhất thiết trùng cấu trúc entity `Enrollment`.

Command và query có thể dùng **cùng database, cùng transaction manager và cùng schema**. Có thể đặt chúng ở hai adapter riêng để tối ưu truy vấn độc lập, hoặc một adapter implement cả hai port nếu quy mô nhỏ và ranh giới vẫn rõ.

## 6. Cùng database là lựa chọn mặc định hợp lý

Một triển khai CQRS đơn giản có thể như sau:

```mermaid
flowchart TB
    Client --> CommandAPI["Command endpoint"]
    Client --> QueryAPI["Query endpoint"]
    CommandAPI --> CommandUseCase["EnrollLearner"]
    QueryAPI --> QueryUseCase["GetCourseEnrollmentSummary"]
    CommandUseCase --> WriterPort["EnrollmentWriter port"]
    QueryUseCase --> ReaderPort["CourseEnrollmentReader port"]
    WriterPort --> WriteAdapter["Transactional write adapter"]
    ReaderPort --> ReadAdapter["Projection read adapter"]
    WriteAdapter --> DB[("One relational database")]
    ReadAdapter --> DB
    Root["Composition Root"] -. wires .-> WriteAdapter
    Root -. wires .-> ReadAdapter
```

Lợi ích:

- Không có replication lag giữa hai database độc lập.
- Command commit xong, query đọc primary database có thể thấy dữ liệu mới theo transaction isolation phù hợp.
- Vận hành, backup và triển khai đơn giản hơn.
- Vẫn tối ưu query bằng projection, index và SQL riêng mà không làm nhiễm domain model.

Đừng nhầm “cùng database” với “phải dùng chung model”. Có thể có write model chuẩn hóa và read projection riêng trên cùng một relational database.

## 7. Khi nào mới cần read database riêng hoặc projection bất đồng bộ?

Tách read store có thể hợp lý khi:

- Tải đọc lớn gây ảnh hưởng command workload.
- Query cần denormalized view hoặc search index khó phục vụ hiệu quả từ write schema.
- Read side cần scale, deploy hoặc lưu trữ độc lập.
- Nhiều nguồn dữ liệu phải được hợp nhất vào một projection.

Khi read model cập nhật bất đồng bộ, consistency thay đổi thành eventual consistency. Ví dụ command trả `CREATED` sau khi transaction ghi thành công, nhưng dashboard có thể chưa thấy số lượng mới cho tới khi projection worker xử lý event.

Để tránh mất event giữa commit và publish, có thể dùng **Transactional Outbox**:

1. Trong cùng transaction ghi enrollment và một outbox record.
2. Worker đọc outbox và phát event.
3. Projection consumer cập nhật read store idempotently theo event ID/version.
4. Đánh dấu event đã xử lý; retry nếu consumer lỗi.

Outbox là cơ chế chuyển sự kiện tin cậy. Nó không có nghĩa hệ thống đang dùng event sourcing.

Nếu người dùng cần read-your-writes, có thể trả command receipt/version và cho query chờ projection đạt version đó, hoặc đọc từ write database trong một khoảng thời gian. Không hứa dữ liệu query mới ngay khi kiến trúc đã chọn projection bất đồng bộ.

## 8. Event sourcing là quyết định độc lập

Trong CRUD + CQRS:

- Database lưu trạng thái hiện tại của enrollment/course.
- Command cập nhật các row trong transaction.
- Query đọc projection từ các bảng đó.

Trong event sourcing:

- Nguồn sự thật là chuỗi event bất biến, ví dụ `LearnerEnrolled`, `EnrollmentCancelled`.
- Trạng thái hiện tại được dựng bằng cách áp dụng event.
- Read model thường là projection từ event stream.

Event sourcing bổ sung yêu cầu về event schema evolution, replay, idempotency, ordering, snapshot và xử lý dữ liệu lịch sử. Chỉ chọn khi lịch sử thay đổi là dữ liệu cốt lõi, cần audit/replay hoặc có lý do nghiệp vụ rõ. Không cần event sourcing chỉ để tách command và query.

## 9. Kiểm thử hai luồng độc lập

Use case test có thể dùng fake writer để kiểm tra command và fake reader để kiểm tra projection. Không cần mock thứ tự gọi nội bộ.

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CqrsUseCaseTest {
    @Test
    void commandWritesEnrollmentAndReturnsWriteOutcome() {
        var saved = new AtomicReference<Enrollment>();
        EnrollmentWriter writer = enrollment -> {
            saved.set(enrollment);
            return EnrollmentWriteResult.CREATED;
        };

        var useCase = new EnrollLearner(
            writer,
            () -> "enrollment-42",
            Clock.fixed(
                Instant.parse("2026-05-01T10:00:00Z"),
                ZoneOffset.UTC
            )
        );

        var result = useCase.execute(
            new EnrollLearnerCommand("learner-7", "course-9")
        );

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals("enrollment-42", saved.get().id());
        assertEquals("learner-7", saved.get().learnerId());
        assertEquals("course-9", saved.get().courseId());
        assertEquals(
            Instant.parse("2026-05-01T10:00:00Z"),
            saved.get().registeredAt()
        );
    }

    @Test
    void queryReturnsReadProjectionWithoutChangingState() {
        var expected = new CourseEnrollmentSummary(
            "course-9", "Clean Architecture", 30, 18
        );
        CourseEnrollmentReader reader =
            courseId -> Optional.of(expected);

        var query = new GetCourseEnrollmentSummary(reader);

        var result = query.execute("course-9");

        assertEquals(Optional.of(expected), result);
        assertEquals(12, result.orElseThrow().availableSeats());
    }

    @Test
    void queryReturnsEmptyWhenCourseDoesNotExist() {
        CourseEnrollmentReader reader = courseId -> Optional.empty();

        var query = new GetCourseEnrollmentSummary(reader);

        assertTrue(query.execute("missing-course").isEmpty());
    }
}
```

Các test trên xác minh kết quả và dữ liệu tại boundary. Chúng không chứng minh SQL, transaction lock hoặc unique constraint hoạt động đúng. Hãy bổ sung integration test với database thật để kiểm tra:

- Hai command đồng thời tranh chỗ cuối không thể cùng thành công.
- Đăng ký trùng bị chặn bởi constraint và trả kết quả phù hợp.
- Sau khi command commit, query cùng database đọc được trạng thái mới.
- Nếu dùng outbox/read store riêng, event được phát lại an toàn và projection không áp dụng trùng.

## 10. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| Nghĩ CQRS bắt buộc hai database | Tăng vận hành và consistency complexity sớm | Bắt đầu bằng hai use case/port, một database |
| Dùng chung một DTO cho command và query | Contract bị gắn với một hình dạng dữ liệu | Command nhận ý định; query trả projection |
| Query có side effect | Retry/cache query gây thay đổi trạng thái | Query chỉ đọc |
| Command dựa vào read projection cũ | Quyết định sai về sức chứa/quyền | Kiểm tra invariant trong write transaction |
| Tách read database quá sớm | Replication lag, outbox, monitoring và recovery phức tạp | Chỉ tách khi có yêu cầu tải/scale rõ |
| Nhầm outbox với event sourcing | Thiết kế event store không cần thiết | Outbox chỉ đảm bảo phát event; database vẫn có thể là source of truth |
| Hứa read-your-writes với async projection | UI hiển thị trạng thái cũ sau command | Trả version/receipt hoặc đọc write side tạm thời |
| Test chỉ kiểm tra mock interactions | Không phát hiện state sai hoặc SQL sai | Assert outcome; thêm integration test cho adapter |

## 11. Quy trình lựa chọn

1. Xác định command thay đổi trạng thái và quy tắc phải bảo vệ.
2. Xác định query cần dữ liệu/hình dạng nào; tạo read projection nếu có ích.
3. Đặt command/query handler và output port riêng trong application.
4. Triển khai hai adapter trên cùng database trước nếu đáp ứng tải và consistency.
5. Kiểm tra transaction, concurrency, unique constraint và read-your-writes.
6. Chỉ thêm outbox/read store riêng khi cần projection bất đồng bộ hoặc scale đọc.
7. Chỉ chọn event sourcing khi lịch sử event là nguồn sự thật có giá trị nghiệp vụ.

**Kết luận:** CQRS là cách tách trách nhiệm ghi và đọc, không phải gói công nghệ gồm hai database và event sourcing. Bắt đầu bằng command/query use case cùng các port riêng trong application; dùng chung database và transaction khi điều đó đáp ứng yêu cầu. Khi có nhu cầu rõ về scale hoặc projection bất đồng bộ, hãy thêm read store và outbox có kiểm soát consistency. Event sourcing vẫn là một quyết định kiến trúc độc lập.
