# Trích xuất port, bọc dependency cũ bằng adapter và ghép nối tại composition root

## 1. Tái cấu trúc từng bước mà vẫn giữ hệ thống chạy được

Một hệ thống cũ có thể để use case gọi trực tiếp DAO, SDK hoặc framework. Muốn đưa nó về Clean Architecture, không nhất thiết phải viết lại toàn bộ persistence hay tách service trong một lần. Có thể tạo một ranh giới mới quanh dependency hiện tại, rồi chuyển từng luồng sử dụng sang ranh giới đó.

Ba bước cốt lõi:

1. **Trích xuất port:** application định nghĩa capability mà use case cần bằng ngôn ngữ nghiệp vụ của mình.
2. **Bọc dependency cũ bằng adapter:** adapter implement port và chuyển đổi model, tham số, kết quả hoặc lỗi của API cũ.
3. **Ghép nối tại Composition Root:** nơi khởi tạo chọn adapter cụ thể và inject nó vào use case.

Cách làm này đảo hướng phụ thuộc mã nguồn mà vẫn tái sử dụng được dependency cũ. Trong giai đoạn đầu, adapter có thể chỉ là một lớp dịch mỏng gọi lại DAO cũ. Khi có điều kiện thay thế dependency, chỉ adapter cần đổi.

Bài thuộc chương **Tái cấu trúc từng bước** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

## 2. Bắt đầu từ hành vi hiện có

Giả sử luồng đăng ký khóa học cũ gọi trực tiếp DAO:

```java
// LegacyEnrollmentService.java — cách gọi cũ
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import com.acme.legacy.enrollment.LegacyEnrollmentRow;
import java.sql.Timestamp;
import java.util.UUID;

public final class LegacyEnrollmentService {
    private final LegacyEnrollmentDao dao;

    public LegacyEnrollmentService(LegacyEnrollmentDao dao) {
        this.dao = dao;
    }

    public boolean enroll(long studentNo, String courseCode) {
        var row = new LegacyEnrollmentRow(
            studentNo,
            courseCode,
            UUID.randomUUID().toString(),
            1,
            new Timestamp(System.currentTimeMillis())
        );
        return dao.insertIfAbsent(row) == 1;
    }
}
```

Luồng này gắn application logic với API cũ, kiểu ID của hệ thống cũ và đồng hồ hệ thống. Trước khi thay đổi, hãy ghi nhận hành vi bằng characterization test: đăng ký mới thành công, đăng ký trùng bị từ chối, khóa học không hợp lệ được xử lý ra sao, và dữ liệu nào được lưu.

Không vội thay đổi quy tắc nghiệp vụ trong cùng bước trích xuất port. Mục tiêu đầu tiên là tạo seam và giữ nguyên hành vi quan sát được. Nếu vừa đổi boundary vừa thay đổi quy tắc, khi test thất bại sẽ khó xác định nguyên nhân.

## 3. Định nghĩa port theo nhu cầu của application

Port không nên sao chép nguyên xi tên method hoặc kiểu dữ liệu của DAO cũ. Nó phải diễn đạt điều use case cần.

Ví dụ domain model nhỏ:

```java
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

public record LearnerId(long value) {
    public LearnerId {
        if (value <= 0) throw new IllegalArgumentException("INVALID_LEARNER_ID");
    }
}
```

```java
// domain/CourseId.java
package com.acme.learning.enrollment.domain;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_COURSE_ID");
        }
    }
}
```

```java
// domain/EnrollmentId.java
package com.acme.learning.enrollment.domain;

public record EnrollmentId(String value) {
    public EnrollmentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_ENROLLMENT_ID");
        }
    }
}
```

```java
// domain/Enrollment.java
package com.acme.learning.enrollment.domain;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
    EnrollmentId id,
    LearnerId learnerId,
    CourseId courseId,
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

Application sở hữu output port:

```java
// application/port/out/EnrollmentWriteResult.java
package com.acme.learning.enrollment.application.port.out;

public enum EnrollmentWriteResult {
    CREATED,
    ALREADY_EXISTS
}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.Enrollment;

public interface EnrollmentRepository {
    EnrollmentWriteResult createIfAbsent(Enrollment enrollment);
}
```

Tên `createIfAbsent` diễn đạt một thao tác có semantics rõ: tạo nếu chưa có, nếu đã tồn tại thì trả kết quả tương ứng. Adapter phải bảo đảm thao tác này là atomic, ví dụ dựa vào unique constraint ở database. Không dùng cặp `exists()` rồi `insert()` riêng rẽ nếu có thể có request đồng thời, vì cả hai request có thể cùng thấy “chưa tồn tại”.

Ví dụ legacy ở phần sau giả định DAO đã có thao tác `insertIfAbsent` được bảo vệ bằng unique key. Nếu dependency hiện tại chỉ có `existsActive()` và `insert()` riêng rẽ, adapter gọi tuần tự hai method đó vẫn không tạo ra atomicity. Hãy bổ sung unique constraint/transactional operation ở persistence boundary trước khi tuyên bố port mới bảo đảm `createIfAbsent`; nếu chưa thể làm, ghi rõ giới hạn concurrency trong contract và ADR liên quan.

Port không chứa `LegacyEnrollmentRow`, `JdbcTemplate`, mã trạng thái của vendor hay exception của thư viện cũ. Nó là hợp đồng do application sở hữu.

## 4. Bọc API cũ bằng adapter

Giả sử dependency cũ có API và model như sau. Đây là shape minh họa cho một legacy module đã tồn tại; trong quá trình migration, giữ nguyên API cũ và chỉ gọi nó qua adapter.

```java
// legacy/LegacyEnrollmentRow.java
package com.acme.legacy.enrollment;

import java.sql.Timestamp;

public record LegacyEnrollmentRow(
    long studentNumber,
    String courseCode,
    String enrollmentReference,
    int statusCode,
    Timestamp createdAt
) {}
```

```java
// legacy/LegacyEnrollmentDao.java
package com.acme.legacy.enrollment;

public interface LegacyEnrollmentDao {
    // Trả 1 nếu insert thành công, 0 nếu unique key đã tồn tại.
    // Database bảo vệ atomicity bằng unique key (student_number, course_code).
    int insertIfAbsent(LegacyEnrollmentRow row);
}
```

Adapter chuyển kiểu nội bộ sang kiểu legacy, gọi API cũ và dịch kết quả về contract của application:

```java
// adapter/out/legacy/LegacyEnrollmentRepositoryAdapter.java
package com.acme.learning.enrollment.adapter.out.legacy;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.Enrollment;
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import com.acme.legacy.enrollment.LegacyEnrollmentRow;
import java.sql.Timestamp;
import java.util.Objects;

public final class LegacyEnrollmentRepositoryAdapter
        implements EnrollmentRepository {
    private static final int ACTIVE_STATUS = 1;

    private final LegacyEnrollmentDao legacyDao;

    public LegacyEnrollmentRepositoryAdapter(LegacyEnrollmentDao legacyDao) {
        this.legacyDao = Objects.requireNonNull(legacyDao);
    }

    @Override
    public EnrollmentWriteResult createIfAbsent(Enrollment enrollment) {
        var legacyRow = new LegacyEnrollmentRow(
            enrollment.learnerId().value(),
            enrollment.courseId().value(),
            enrollment.id().value(),
            ACTIVE_STATUS,
            Timestamp.from(enrollment.registeredAt())
        );

        int affectedRows = legacyDao.insertIfAbsent(legacyRow);
        return switch (affectedRows) {
            case 1 -> EnrollmentWriteResult.CREATED;
            case 0 -> EnrollmentWriteResult.ALREADY_EXISTS;
            default -> throw new IllegalStateException(
                "Unexpected legacy insert result: " + affectedRows
            );
        };
    }
}
```

Adapter chịu trách nhiệm chuyển đổi:

- `LearnerId` thành `studentNumber`.
- `EnrollmentId` thành `enrollmentReference`.
- `Instant` thành `Timestamp`.
- Hằng số trạng thái nội bộ của legacy thành `ACTIVE_STATUS`.
- Số row bị ảnh hưởng thành `EnrollmentWriteResult`.

Nếu API cũ ném exception riêng, adapter cũng phải translate sang lỗi nội bộ của application hoặc exception kỹ thuật ổn định. Không để `LegacyDuplicateException`, ORM entity hay vendor response đi xuyên qua port.

## 5. Use case chỉ phụ thuộc port

Use case mới không import DAO cũ:

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.EnrollmentId;

public interface EnrollmentIdGenerator {
    EnrollmentId nextId();
}
```

```java
// application/EnrollLearner.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.util.Objects;

public final class EnrollLearner {
    private final EnrollmentRepository enrollments;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public EnrollLearner(
            EnrollmentRepository enrollments,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.enrollments = Objects.requireNonNull(enrollments);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public EnrollmentWriteResult execute(LearnerId learnerId, CourseId courseId) {
        var enrollment = new Enrollment(
            ids.nextId(),
            learnerId,
            courseId,
            clock.instant()
        );
        return enrollments.createIfAbsent(enrollment);
    }
}
```

Use case chỉ phụ thuộc vào `EnrollmentRepository`, `EnrollmentIdGenerator` và `Clock`. Nếu sau này thay legacy DAO bằng JDBC adapter mới hoặc remote service, application không cần biết implementation nào được chọn.

## 6. Composition Root ghép implementation cũ vào port mới

Composition Root là nơi biết cả abstraction và implementation. Ví dụ với Spring:

```java
// bootstrap/EnrollmentConfiguration.java
package com.acme.learning.bootstrap;

import com.acme.learning.enrollment.adapter.out.legacy.LegacyEnrollmentRepositoryAdapter;
import com.acme.learning.enrollment.application.EnrollLearner;
import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.EnrollmentId;
import com.acme.legacy.enrollment.LegacyEnrollmentDao;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class EnrollmentConfiguration {
    @Bean
    EnrollmentRepository enrollmentRepository(LegacyEnrollmentDao legacyDao) {
        return new LegacyEnrollmentRepositoryAdapter(legacyDao);
    }

    @Bean
    EnrollmentIdGenerator enrollmentIdGenerator() {
        return () -> new EnrollmentId(UUID.randomUUID().toString());
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    EnrollLearner enrollLearner(
            EnrollmentRepository repository,
            EnrollmentIdGenerator ids,
            Clock clock) {
        return new EnrollLearner(repository, ids, clock);
    }
}
```

Spring chỉ xuất hiện ở bootstrap. `LegacyEnrollmentDao` có thể được cung cấp bởi cấu hình cũ hoặc module legacy; Composition Root nối nó vào adapter. Domain và application không import Spring hoặc package legacy.

Trong ứng dụng không dùng Spring, constructor wiring trong `main` hoặc bootstrap module cũng thực hiện cùng vai trò.

## 7. Chuyển từng caller, không chuyển toàn hệ thống cùng lúc

Một lộ trình an toàn:

1. **Characterize:** viết test ghi nhận kết quả và side effect của luồng cũ.
2. **Extract port:** đặt interface ở application, chọn method diễn đạt nhu cầu use case.
3. **Wrap:** viết adapter gọi API cũ và map model/result/error.
4. **Wire:** đăng ký adapter ở Composition Root.
5. **Migrate one caller:** chuyển một use case sang port mới; caller cũ khác tiếp tục chạy theo đường cũ.
6. **Verify:** so sánh kết quả, dữ liệu ghi, lỗi và metric với hành vi trước migration.
7. **Repeat:** chuyển từng caller tiếp theo; khi không còn caller trực tiếp, loại bỏ đường phụ thuộc cũ khỏi application.

Không dual-write sang cả đường cũ và đường mới nếu hai đường cùng tạo side effect. Điều đó có thể tạo bản ghi trùng hoặc gửi event hai lần. Nếu cần shadow comparison, chỉ so sánh kết quả đọc hoặc chạy adapter ở chế độ không ghi; phải xác định rõ side effect nào được phép.

Trong giai đoạn chuyển tiếp, có thể giữ một cấu hình rollback ở Composition Root để chọn implementation cũ hoặc adapter mới. Không đặt feature flag phụ thuộc framework vào domain. Khi migration ổn định, bỏ nhánh rollback và mã legacy không còn được sử dụng.

## 8. Kiểm thử port và adapter

### 8.1. Unit test use case bằng fake port

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EnrollLearnerTest {
    @Test
    void createsEnrollmentThroughApplicationPort() {
        var captured = new AtomicReference<Enrollment>();
        EnrollmentRepository repository = enrollment -> {
            captured.set(enrollment);
            return EnrollmentWriteResult.CREATED;
        };

        var useCase = new EnrollLearner(
            repository,
            () -> new EnrollmentId("enrollment-42"),
            Clock.fixed(
                Instant.parse("2026-06-01T09:00:00Z"),
                ZoneOffset.UTC
            )
        );

        var result = useCase.execute(
            new LearnerId(7),
            new CourseId("course-9")
        );

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals("enrollment-42", captured.get().id().value());
        assertEquals(7, captured.get().learnerId().value());
        assertEquals("course-9", captured.get().courseId().value());
        assertEquals(
            Instant.parse("2026-06-01T09:00:00Z"),
            captured.get().registeredAt()
        );
    }
}
```

Test chứng minh use case gọi contract nội bộ và tạo đúng dữ liệu. Nó không cần biết adapter được nối với legacy DAO hay database mới.

### 8.2. Unit test adapter để kiểm tra mapping

Fake DAO ghi lại row legacy mà adapter gửi:

```java
package com.acme.learning.enrollment.adapter.out.legacy;

import com.acme.learning.enrollment.application.port.out.EnrollmentWriteResult;
import com.acme.learning.enrollment.domain.*;
import com.acme.legacy.enrollment.*;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LegacyEnrollmentRepositoryAdapterTest {
    @Test
    void mapsApplicationEnrollmentToLegacyRow() {
        var inserted = new AtomicReference<LegacyEnrollmentRow>();
        LegacyEnrollmentDao dao = row -> {
            inserted.set(row);
            return 1;
        };
        var adapter = new LegacyEnrollmentRepositoryAdapter(dao);
        var instant = Instant.parse("2026-06-01T09:00:00Z");

        var result = adapter.createIfAbsent(new Enrollment(
            new EnrollmentId("enrollment-42"),
            new LearnerId(7),
            new CourseId("course-9"),
            instant
        ));

        assertEquals(EnrollmentWriteResult.CREATED, result);
        assertEquals(7L, inserted.get().studentNumber());
        assertEquals("course-9", inserted.get().courseCode());
        assertEquals("enrollment-42", inserted.get().enrollmentReference());
        assertEquals(1, inserted.get().statusCode());
        assertEquals(Timestamp.from(instant), inserted.get().createdAt());
    }

    @Test
    void translatesExistingLegacyRowToAlreadyExists() {
        LegacyEnrollmentDao dao = row -> 0;
        var adapter = new LegacyEnrollmentRepositoryAdapter(dao);

        var result = adapter.createIfAbsent(new Enrollment(
            new EnrollmentId("enrollment-43"),
            new LearnerId(7),
            new CourseId("course-9"),
            Instant.parse("2026-06-01T09:00:00Z")
        ));

        assertEquals(EnrollmentWriteResult.ALREADY_EXISTS, result);
    }
}
```

Hai test bảo vệ mapping và semantics của adapter. Nếu đổi schema legacy hoặc thay DAO, test sẽ chỉ ra phần dịch nào cần cập nhật.

### 8.3. Integration test với dependency thật

Fake không chứng minh unique constraint hoặc transaction. Với database test/container, kiểm tra:

- Gọi `createIfAbsent` hai lần cho cùng học viên/khóa học: chỉ một lần tạo row.
- Hai request đồng thời tranh cùng khóa: unique constraint bảo vệ kết quả.
- Lỗi giữa transaction: không để lại row dở dang.
- Giá trị timestamp và status được đọc lại đúng sau khi ghi.

Nếu API legacy đã bảo đảm atomicity, integration test nên xác minh chính contract đó trước khi adapter dựa vào nó.

## 9. Những lỗi thường gặp khi trích xuất port

| Lỗi | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Port sao chép nguyên API legacy | Core vẫn mang tên và semantics của công nghệ cũ | Đặt tên theo nhu cầu application |
| Port đặt cạnh implementation | Application phụ thuộc vòng ngoài | Đưa port vào application |
| Adapter chỉ đổi tên method nhưng để lọt legacy DTO | Dependency cũ vẫn rò qua boundary | Map request, response và lỗi |
| Composition Root nằm trong use case | Core biết framework và wiring | Đưa cấu hình ra bootstrap |
| Chuyển nhiều caller trong một lần | Khó khoanh vùng lỗi và rollback | Migrate từng luồng |
| Dual-write trong giai đoạn chuyển tiếp | Side effect trùng lặp | Chọn một đường ghi có thẩm quyền |
| Chỉ test fake repository | Không chứng minh SQL/constraint/transaction | Thêm adapter integration test |
| Giữ cả đường cũ sau migration | Hai cách truy cập tiếp tục phân kỳ | Tìm caller còn lại rồi xóa đường cũ có kiểm soát |

## 10. Checklist hoàn thành migration

- [ ] Có characterization test cho hành vi cũ.
- [ ] Port được định nghĩa trong application và dùng kiểu nội bộ.
- [ ] Adapter implement port, bọc dependency cũ và map dữ liệu/lỗi.
- [ ] Atomicity, idempotency và transaction của thao tác ghi được xác định.
- [ ] Composition Root là nơi chọn và inject adapter.
- [ ] Use case không import package legacy hoặc framework.
- [ ] Unit test use case dùng fake port.
- [ ] Unit test adapter kiểm tra mapping và error translation.
- [ ] Integration test xác minh constraint/transaction của dependency thật.
- [ ] Từng caller được chuyển và xác minh trước khi loại bỏ đường cũ.

**Kết luận:** Trích xuất port, bọc dependency cũ và ghép nối tại Composition Root cho phép đưa Dependency Rule vào hệ thống đang chạy mà không cần viết lại tất cả. Giữ port theo ngôn ngữ application, để adapter hấp thụ model và lỗi legacy, rồi chuyển từng caller với test bảo vệ hành vi. Khi mọi caller đã đi qua boundary mới, dependency cũ có thể được thay hoặc loại bỏ ở vòng ngoài.
