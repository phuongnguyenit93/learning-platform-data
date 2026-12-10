# Tránh mock quá nhiều và tránh gắn kiểm thử với thứ tự gọi không có ý nghĩa

## 1. Kiểm thử hành vi, không kiểm tra kịch bản nội bộ

Một use case đăng ký khóa học có thể đọc khóa học, kiểm tra đăng ký hiện có, tạo enrollment và lưu lại. Test nên trả lời câu hỏi nghiệp vụ: **khóa học hợp lệ thì enrollment được tạo; khóa đầy thì không có enrollment mới**.

Test trở nên mong manh khi mock mọi dependency rồi xác minh từng lời gọi theo đúng trình tự hiện tại. Khi refactor cách đọc dữ liệu mà kết quả và side effect vẫn đúng, test lại thất bại dù hành vi không đổi.

Trong Clean Architecture, kiểm thử use case qua input boundary và output ports. Ưu tiên domain object thật, fake repository nhỏ và dữ liệu cố định. Dùng mock khi bản thân tương tác với hệ thống bên ngoài là điều cần xác minh, chẳng hạn gửi đúng lệnh thanh toán hoặc phát đúng event.

Bài thuộc chương **Kiểm thử use case** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc.

Sau bài này, bạn có thể phân biệt stub, fake và mock; viết test use case bằng dependency thật hoặc fake; xác minh kết quả và trạng thái sau thao tác; và chỉ kiểm tra thứ tự gọi khi thứ tự đó là một phần của contract nghiệp vụ.

## 2. Chọn test double theo điều cần chứng minh

| Loại | Cách hoạt động | Dùng khi |
| --- | --- | --- |
| Stub | Trả dữ liệu đã định trước | Cần cung cấp kết quả truy vấn để đi qua một nhánh |
| Fake | Implementation đơn giản nhưng hoạt động được, ví dụ in-memory repository | Cần kiểm tra trạng thái được lưu hoặc đọc lại |
| Mock | Ghi nhận/lập trình hành vi tương tác | Bản thân lời gọi tới boundary bên ngoài là điều cần xác minh |
| Real dependency | Dùng implementation thật | Domain object hoặc policy thuần có thể chạy nhanh và ổn định |

Không mock mọi thứ chỉ vì dependency có interface. Một `Enrollment`, `Money`, `RegistrationPolicy` hoặc `Clock.fixed(...)` thường nên là object thật. Mock domain entity khiến test xác minh cách test double phản hồi thay vì quy tắc domain.

**Ưu tiên:** object thật cho logic thuần; fake cho stateful port; stub cho dữ liệu đầu vào; mock cho side effect bên ngoài khó hoặc không phù hợp để chạy thật.

## 3. Ví dụ: use case đăng ký khóa học

Các kết quả nghiệp vụ của use case:

- Không tìm thấy khóa học.
- Đăng ký đã đóng.
- Học viên đã đăng ký.
- Khóa học đã đầy.
- Tạo enrollment thành công.

Các type domain tối thiểu:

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
// domain/LearnerId.java
package com.acme.learning.enrollment.domain;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("INVALID_LEARNER_ID");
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

Application định nghĩa output ports và contract:

```java
// application/port/out/CourseSnapshot.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.CourseId;

public record CourseSnapshot(
    CourseId id,
    boolean registrationOpen,
    int activeCount,
    int capacity
) {
    public CourseSnapshot {
        if (activeCount < 0 || capacity < 0 || activeCount > capacity) {
            throw new IllegalArgumentException("INVALID_CAPACITY_FACTS");
        }
    }
}
```

```java
// application/port/out/CourseCatalogReader.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.CourseId;
import java.util.Optional;

public interface CourseCatalogReader {
    Optional<CourseSnapshot> find(CourseId courseId);
}
```

```java
// application/port/out/EnrollmentRepository.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.*;

public interface EnrollmentRepository {
    boolean existsActive(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}
```

```java
// application/port/out/EnrollmentIdGenerator.java
package com.acme.learning.enrollment.application.port.out;

import com.acme.learning.enrollment.domain.EnrollmentId;

@FunctionalInterface
public interface EnrollmentIdGenerator {
    EnrollmentId nextId();
}
```

```java
// application/RegisterCommand.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.*;

public record RegisterCommand(LearnerId learnerId, CourseId courseId) {}
```

```java
// application/RegisterResult.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.domain.EnrollmentId;

public sealed interface RegisterResult {
    record Created(EnrollmentId enrollmentId) implements RegisterResult {}
    record CourseNotFound() implements RegisterResult {}
    record RegistrationClosed() implements RegisterResult {}
    record AlreadyRegistered() implements RegisterResult {}
    record CourseFull() implements RegisterResult {}
}
```

Mỗi public top-level type được đặt trong file riêng. Các snippet được chia theo tên file để có thể ghép vào package tương ứng.

Use case điều phối port và trả kết quả nghiệp vụ:

```java
// application/RegisterEnrollment.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.Clock;
import java.util.Objects;

public final class RegisterEnrollment {
    private final CourseCatalogReader courses;
    private final EnrollmentRepository enrollments;
    private final EnrollmentIdGenerator ids;
    private final Clock clock;

    public RegisterEnrollment(
            CourseCatalogReader courses,
            EnrollmentRepository enrollments,
            EnrollmentIdGenerator ids,
            Clock clock) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    public RegisterResult execute(RegisterCommand command) {
        var course = courses.find(command.courseId());
        if (course.isEmpty()) return new RegisterResult.CourseNotFound();

        var snapshot = course.get();
        if (!snapshot.registrationOpen()) {
            return new RegisterResult.RegistrationClosed();
        }
        if (enrollments.existsActive(command.learnerId(), command.courseId())) {
            return new RegisterResult.AlreadyRegistered();
        }
        if (snapshot.activeCount() >= snapshot.capacity()) {
            return new RegisterResult.CourseFull();
        }

        var enrollment = new Enrollment(
            ids.nextId(),
            command.learnerId(),
            command.courseId(),
            clock.instant()
        );
        enrollments.save(enrollment);
        return new RegisterResult.Created(enrollment.id());
    }
}
```

Use case không biết fake, mock, JDBC hoặc Spring. Nó chỉ dùng contract application-owned. `Clock` và ID generator được inject để test có kết quả xác định.

## 4. Dùng fake để kiểm tra trạng thái

Fake repository giữ state trong bộ nhớ và thực hiện contract mà use case cần:

```java
// test/FakeEnrollmentRepository.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.EnrollmentRepository;
import com.acme.learning.enrollment.domain.*;
import java.util.*;

final class FakeEnrollmentRepository implements EnrollmentRepository {
    private record Key(LearnerId learnerId, CourseId courseId) {}

    private final Map<Key, Enrollment> active = new HashMap<>();

    @Override
    public boolean existsActive(LearnerId learnerId, CourseId courseId) {
        return active.containsKey(new Key(learnerId, courseId));
    }

    @Override
    public void save(Enrollment enrollment) {
        active.put(
            new Key(enrollment.learnerId(), enrollment.courseId()),
            enrollment
        );
    }

    List<Enrollment> savedEnrollments() {
        return List.copyOf(active.values());
    }
}
```

Fake catalog là một map đơn giản:

```java
// test/FakeCourseCatalog.java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.CourseId;
import java.util.*;

final class FakeCourseCatalog implements CourseCatalogReader {
    private final Map<CourseId, CourseSnapshot> courses = new HashMap<>();

    void put(CourseSnapshot course) {
        courses.put(course.id(), course);
    }

    @Override
    public Optional<CourseSnapshot> find(CourseId id) {
        return Optional.ofNullable(courses.get(id));
    }
}
```

Các fake này không mô phỏng SQL, transaction hay ORM. Chúng nhanh, dễ đọc và cho phép test kiểm tra dữ liệu đã lưu thay vì kiểm tra `save()` được gọi bao nhiêu lần.

## 5. Test theo kết quả và trạng thái sau thao tác

Một fixture cố định dependency dùng chung:

```java
package com.acme.learning.enrollment.application;

import com.acme.learning.enrollment.application.port.out.*;
import com.acme.learning.enrollment.domain.*;
import java.time.*;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class RegisterEnrollmentTest {
    private static final CourseId COURSE = new CourseId("course-1");
    private static final LearnerId LEARNER = new LearnerId("learner-1");
    private static final EnrollmentId ENROLLMENT =
        new EnrollmentId("enrollment-1");
    private static final Instant NOW =
        Instant.parse("2026-04-15T08:00:00Z");

    private final FakeCourseCatalog catalog = new FakeCourseCatalog();
    private final FakeEnrollmentRepository repository =
        new FakeEnrollmentRepository();

    private final RegisterEnrollment useCase = new RegisterEnrollment(
        catalog,
        repository,
        () -> ENROLLMENT,
        Clock.fixed(NOW, ZoneOffset.UTC)
    );

    private RegisterCommand command() {
        return new RegisterCommand(LEARNER, COURSE);
    }

    private void openCourse(int enrolled, int capacity) {
        catalog.put(new CourseSnapshot(COURSE, true, enrolled, capacity));
    }

    @Test
    void createsEnrollmentForOpenCourse() {
        openCourse(3, 10);

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.Created(ENROLLMENT), result);
        assertEquals(
            List.of(new Enrollment(ENROLLMENT, LEARNER, COURSE, NOW)),
            repository.savedEnrollments()
        );
    }

    @Test
    void returnsCourseFullWithoutPersistingEnrollment() {
        openCourse(10, 10);

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.CourseFull(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void returnsNotFoundWithoutPersistingEnrollment() {
        var result = useCase.execute(command());

        assertEquals(new RegisterResult.CourseNotFound(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void returnsRegistrationClosedWithoutPersistingEnrollment() {
        catalog.put(new CourseSnapshot(COURSE, false, 3, 10));

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.RegistrationClosed(), result);
        assertTrue(repository.savedEnrollments().isEmpty());
    }

    @Test
    void rejectsDuplicateEnrollmentWithoutCreatingAnother() {
        openCourse(3, 10);
        repository.save(new Enrollment(
            new EnrollmentId("existing-1"),
            LEARNER,
            COURSE,
            NOW.minusSeconds(60)
        ));

        var result = useCase.execute(command());

        assertEquals(new RegisterResult.AlreadyRegistered(), result);
        assertEquals(1, repository.savedEnrollments().size());
    }
}
```

Các assertion tập trung vào ba điều:

- Use case trả đúng kết quả nghiệp vụ.
- State sau thao tác đúng.
- Từ chối thao tác không tạo dữ liệu mới.

Không cần xác minh catalog được gọi trước repository, hoặc `save()` phải là lời gọi cuối cùng, trừ khi thứ tự đó có ý nghĩa nghiệp vụ được định nghĩa rõ.

## 6. Vì sao verify thứ tự gọi thường làm test mong manh?

Một test quá gắn với implementation có thể trông như sau. Giả sử `catalog` và `repository` là Mockito mocks:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.*;

InOrder order = inOrder(catalog, repository);
order.verify(catalog).find(COURSE);
order.verify(repository).existsActive(LEARNER, COURSE);
order.verify(repository).save(any(Enrollment.class));
verifyNoMoreInteractions(catalog, repository);
```

Test này thất bại nếu code được tối ưu để lấy dữ liệu duplicate cùng query catalog, dù kết quả và dữ liệu lưu không đổi. `verifyNoMoreInteractions` còn khiến những truy vấn telemetry, cache hoặc read model bổ sung làm hỏng test.

Hãy hỏi: **Nếu thứ tự các lời gọi đổi nhưng kết quả nghiệp vụ và side effect vẫn giống nhau, test có nên thất bại không?** Nếu câu trả lời là không, đừng khóa thứ tự đó trong test.

Thứ tự chỉ đáng kiểm tra khi nó là một phần của contract, ví dụ:

- Xác minh chữ ký webhook phải xảy ra trước khi tin payload.
- Ghi idempotency key trước khi gửi lệnh thanh toán ra provider.
- Commit transaction trước khi ACK message.
- Kiểm tra quyền trước khi trả dữ liệu nhạy cảm.

Ngay cả khi thứ tự có ý nghĩa, ưu tiên test hành vi quan sát được (ví dụ không gọi provider khi chữ ký sai, không ACK khi transaction rollback). Dùng `InOrder` khi không thể diễn đạt contract đó bằng kết quả/state.

## 7. Khi nào mock thực sự hữu ích?

Mock phù hợp khi lời gọi tới một boundary là side effect cần xác minh và không có fake thực tế hợp lý. Ví dụ use case cần gửi đúng idempotency key tới cổng thanh toán. Test chỉ kiểm tra command gửi ra, không kiểm tra thứ tự gọi các method nội bộ:

```java
verify(paymentGateway).capture(argThat(command ->
    command.idempotencyKey().equals("register-course-1-learner-1")
        && command.amount().equals(expectedAmount)
));
```

Đây là fragment Mockito trong test có mock `paymentGateway` và biến `expectedAmount` đã được thiết lập. Nếu có thể dùng fake gateway ghi lại các command, fake thường giúp test ít phụ thuộc Mockito hơn. Tránh mock `Money`, `Enrollment`, `CourseSnapshot`, `Clock.fixed()` hoặc các value object thuần.

Không dùng mock để xác minh một chi tiết vốn là trách nhiệm của database. Fake repository không chứng minh unique constraint hay transaction isolation; các điều đó cần integration test với database thật.

## 8. Phân lớp test theo ranh giới cần bảo vệ

| Loại test | Dependency | Điều cần chứng minh |
| --- | --- | --- |
| Domain unit test | Object thật, không I/O | Invariant, policy và state transition |
| Use case unit test | Fake/stub cho output ports | Result và state/command ở boundary |
| Adapter integration test | Database/provider test instance | SQL mapping, constraint, transaction và protocol |
| Architecture test | Bytecode/package graph | Dependency Rule, không import framework vào core |
| End-to-end test | Hệ thống tích hợp | Một vài luồng quan trọng qua các boundary |

Không dùng end-to-end test để thay tất cả unit test. Cũng không dùng fake repository để tuyên bố database constraint đã đúng.

Với ví dụ đăng ký, unit test xác minh `CourseFull` không tạo enrollment. Integration test mới xác minh hai request đồng thời không vượt capacity và unique constraint ngăn đăng ký trùng.

## 9. Dấu hiệu test đang over-mock

- Mỗi class được test đều cần nhiều mock dù logic chỉ là tính toán hoặc quyết định thuần.
- Test kiểm tra số lần gọi getter, mapper hoặc helper nội bộ.
- Test dùng `InOrder` cho các truy vấn không có semantics.
- `verifyNoMoreInteractions` xuất hiện ở hầu hết test.
- Chỉ cần đổi tên method hoặc tách helper là nhiều test hỏng.
- Test setup dài hơn hành vi đang kiểm tra.
- Test pass dù state cuối sai vì chỉ verify mock được gọi.

Cách cải thiện là dùng object thật, fixture builder nhỏ, fake có state và assertion vào kết quả công khai. Nếu fake quá phức tạp để duy trì, cân nhắc test adapter thật với database nhẹ hoặc chỉ mock đúng boundary cần thiết.

## 10. Quy trình viết use case test

1. Viết một câu mô tả outcome cần chứng minh.
2. Tạo domain object thật và dữ liệu đầu vào cố định.
3. Dùng fake cho repository/catalog stateful; dùng stub cho query response đơn giản.
4. Inject `Clock.fixed()` và ID generator cố định nếu use case cần thời gian/ID.
5. Gọi input method đúng như production caller.
6. Assert result, state đã lưu hoặc command gửi qua boundary.
7. Chỉ assert interaction/order khi đó là contract nghiệp vụ hoặc side effect bắt buộc.
8. Bổ sung integration test cho database, broker và provider semantics mà fake không thể chứng minh.

## 11. Bài tập thực hành

1. **Giảm mock:** Viết lại test use case có ba mock repository bằng một in-memory fake. Assert result và state cuối.
2. **Loại bỏ thứ tự thừa:** Xóa `InOrder` giữa catalog reader và repository. Giữ lại assertion chứng minh không có enrollment khi khóa đầy.
3. **Side effect có ý nghĩa:** Dùng recording fake cho event publisher; kiểm tra event chứa đúng enrollment ID sau khi tạo thành công.
4. **Ranh giới thật:** Viết integration test với database để xác minh unique constraint khi hai request đăng ký đồng thời.
5. **Review test:** Với mỗi `verify`, giải thích tương tác đó có thuộc contract bên ngoài hay chỉ phản ánh cách implementation đang chạy.

**Kết luận:** Một use case test tốt chứng minh **kết quả và side effect có ý nghĩa**, không tái hiện từng bước code nội bộ. Dùng object thật và fake repository để kiểm tra state; dành mock cho boundary mà lời gọi tự nó là điều cần xác minh. Chỉ khóa thứ tự khi thứ tự đó bảo vệ một contract nghiệp vụ. Nhờ vậy test vẫn hữu ích khi refactor, đồng thời tiếp tục kiểm tra đúng các boundary của Clean Architecture.
