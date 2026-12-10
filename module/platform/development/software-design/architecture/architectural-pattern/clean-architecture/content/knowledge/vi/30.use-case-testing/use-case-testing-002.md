# Thay output port bằng fake, stub hoặc mock theo mục tiêu xác minh

## 1. Vì sao use case cần test doubles?

Trong Clean Architecture, use case gọi các output port do application sở hữu để đọc/ghi dữ liệu hoặc yêu cầu hệ thống bên ngoài thực hiện một hành động. Khi unit test use case, không nhất thiết phải khởi động database, gửi email thật hay gọi API thật. Ta có thể thay implementation của port bằng một **test double** để kiểm soát đầu vào và quan sát kết quả.

Fake, stub và mock đều là test doubles nhưng phục vụ mục tiêu khác nhau:

- **Stub** trả về câu trả lời đã định trước để kiểm soát tình huống test.
- **Fake** là implementation đơn giản nhưng có hành vi thực, thường giữ trạng thái trong bộ nhớ.
- **Mock** ghi nhận tương tác để test xác minh một lời gọi hoặc side effect có ý nghĩa.

Chọn double theo điều cần chứng minh. Nếu cần kiểm tra trạng thái sau use case, fake thường rõ hơn. Nếu cần cố định kết quả từ một dependency, stub phù hợp. Nếu cần xác minh một thông điệp hoặc lệnh đã được gửi, mock có thể hữu ích.

Không nên mock tất cả port theo cùng một khuôn mẫu. Mục tiêu là kiểm tra hành vi use case qua boundary, không kiểm tra từng dòng triển khai.

## 2. Phân biệt các loại test double

| Loại | Hành vi | Dùng khi | Ví dụ |
| --- | --- | --- | --- |
| Dummy | Được truyền vào nhưng không dùng | Hàm cần một tham số nhưng test không đi qua nhánh sử dụng nó | No-op audit context |
| Stub | Trả kết quả cố định theo lời gọi | Cần kiểm soát dữ liệu hoặc lỗi từ dependency | Course reader luôn trả một khóa học đang mở |
| Fake | Có implementation hoạt động nhưng đơn giản hóa | Cần kiểm tra trạng thái thay đổi qua nhiều thao tác | Repository lưu enrollment trong Map |
| Mock | Ghi nhận lời gọi và cho phép xác minh kỳ vọng | Tương tác là một phần kết quả cần bảo đảm | Xác minh event publisher nhận sự kiện |

### 2.1. Stub không phải fake

Stub thường chỉ cung cấp câu trả lời được chuẩn bị cho một test. Nó không nhất thiết mô phỏng lưu trữ hoặc quy tắc của hệ thống thật. Fake có hành vi đủ thật để hỗ trợ một luồng kiểm thử, ví dụ save rồi find trả lại cùng bản ghi.

### 2.2. Mock không chỉ là object giả

Mock thường được cấu hình kỳ vọng và xác minh tương tác. Một mock có thể trả dữ liệu giống stub, nhưng điểm đặc trưng là test quan tâm đến lời gọi: có được gọi không, với tham số nào, bao nhiêu lần và có tương tác ngoài dự kiến không.

Ví dụ bên dưới dùng Java 17, JUnit 5 và Mockito. Mockito là thư viện tạo mock cho Java; fake và stub cũng có thể được viết bằng class/lambda thông thường, không cần thư viện mocking.

## 3. Ví dụ use case: đăng ký khóa học

Ta kiểm thử use case đăng ký một học viên vào khóa học. Các quy tắc của luồng:

1. Khóa học phải tồn tại và đang mở đăng ký.
2. Học viên chưa được đăng ký khóa học đó.
3. Khi hợp lệ, lưu enrollment.
4. Sau khi lưu, yêu cầu phát sự kiện EnrollmentCreated.

Use case không biết repository được triển khai bằng JPA hay JDBC, event được đưa vào outbox hay message broker. Nó chỉ biết các output port.

### 3.1. Domain types thuần

```java
// domain/enrollment/LearnerId.java
package vn.edu.learning.domain.enrollment;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("learnerId is required");
        }
    }
}
```

```java
// domain/enrollment/CourseId.java
package vn.edu.learning.domain.enrollment;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("courseId is required");
        }
    }
}
```

```java
// domain/enrollment/EnrollmentId.java
package vn.edu.learning.domain.enrollment;

import java.util.Objects;
import java.util.UUID;

public record EnrollmentId(UUID value) {
    public EnrollmentId {
        Objects.requireNonNull(value);
    }
}
```

```java
// domain/enrollment/CourseOffering.java
package vn.edu.learning.domain.enrollment;

import java.util.Objects;

public record CourseOffering(CourseId id, boolean enrollmentOpen) {
    public CourseOffering {
        Objects.requireNonNull(id);
    }
}
```

```java
// domain/enrollment/Enrollment.java
package vn.edu.learning.domain.enrollment;

import java.time.Instant;
import java.util.Objects;

public record Enrollment(
        EnrollmentId id,
        LearnerId learnerId,
        CourseId courseId,
        Instant enrolledAt) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(enrolledAt);
    }
}
```

```java
// domain/enrollment/EnrollmentCreated.java
package vn.edu.learning.domain.enrollment;

import java.time.Instant;
import java.util.Objects;

public record EnrollmentCreated(
        EnrollmentId enrollmentId,
        LearnerId learnerId,
        CourseId courseId,
        Instant occurredAt) {
    public EnrollmentCreated {
        Objects.requireNonNull(enrollmentId);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(occurredAt);
    }
}
```

Các type được tách thành file riêng theo quy tắc Java. Domain types không import JUnit, Mockito, Spring hoặc persistence library.

### 3.2. Application command, output ports và lỗi use case

```java
// application/enrollment/EnrollLearnerCommand.java
package vn.edu.learning.application.enrollment;

import java.util.Objects;
import vn.edu.learning.domain.enrollment.CourseId;
import vn.edu.learning.domain.enrollment.LearnerId;

public record EnrollLearnerCommand(LearnerId learnerId, CourseId courseId) {
    public EnrollLearnerCommand {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
    }
}
```

```java
// application/enrollment/CourseOfferingReader.java
package vn.edu.learning.application.enrollment;

import java.util.Optional;
import vn.edu.learning.domain.enrollment.CourseId;
import vn.edu.learning.domain.enrollment.CourseOffering;

public interface CourseOfferingReader {
    Optional<CourseOffering> find(CourseId courseId);
}
```

```java
// application/enrollment/EnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.Optional;
import vn.edu.learning.domain.enrollment.*;

public interface EnrollmentRepository {
    Optional<Enrollment> find(LearnerId learnerId, CourseId courseId);
    void save(Enrollment enrollment);
}
```

```java
// application/enrollment/EnrollmentEventPublisher.java
package vn.edu.learning.application.enrollment;

import vn.edu.learning.domain.enrollment.EnrollmentCreated;

public interface EnrollmentEventPublisher {
    void publish(EnrollmentCreated event);
}
```

```java
// application/enrollment/EnrollmentRejected.java
package vn.edu.learning.application.enrollment;

public final class EnrollmentRejected extends RuntimeException {
    public enum Reason {
        COURSE_NOT_FOUND,
        ENROLLMENT_CLOSED,
        ALREADY_ENROLLED
    }

    private final Reason reason;

    public EnrollmentRejected(Reason reason) {
        super(reason.name());
        this.reason = reason;
    }

    public Reason reason() {
        return reason;
    }
}
```

```java
// application/enrollment/EnrollLearner.java
package vn.edu.learning.application.enrollment;

import vn.edu.learning.domain.enrollment.EnrollmentId;

public interface EnrollLearner {
    EnrollmentId execute(EnrollLearnerCommand command);
}
```

Các interface là output/input boundary do application sở hữu. Chúng không kế thừa interface của Spring Data hoặc message broker.

### 3.3. Interactor

```java
// application/enrollment/EnrollLearnerService.java
package vn.edu.learning.application.enrollment;

import java.time.Clock;
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;
import vn.edu.learning.domain.enrollment.*;

public final class EnrollLearnerService implements EnrollLearner {
    private final CourseOfferingReader courses;
    private final EnrollmentRepository enrollments;
    private final EnrollmentEventPublisher events;
    private final Clock clock;
    private final Supplier<UUID> ids;

    public EnrollLearnerService(
            CourseOfferingReader courses,
            EnrollmentRepository enrollments,
            EnrollmentEventPublisher events,
            Clock clock,
            Supplier<UUID> ids) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
    }

    @Override
    public EnrollmentId execute(EnrollLearnerCommand command) {
        Objects.requireNonNull(command);

        CourseOffering course = courses.find(command.courseId())
                .orElseThrow(() -> new EnrollmentRejected(
                        EnrollmentRejected.Reason.COURSE_NOT_FOUND));

        if (!course.enrollmentOpen()) {
            throw new EnrollmentRejected(
                    EnrollmentRejected.Reason.ENROLLMENT_CLOSED);
        }

        if (enrollments.find(command.learnerId(), command.courseId()).isPresent()) {
            throw new EnrollmentRejected(
                    EnrollmentRejected.Reason.ALREADY_ENROLLED);
        }

        Enrollment enrollment = new Enrollment(
                new EnrollmentId(ids.get()),
                command.learnerId(),
                command.courseId(),
                clock.instant());

        enrollments.save(enrollment);
        events.publish(new EnrollmentCreated(
                enrollment.id(),
                enrollment.learnerId(),
                enrollment.courseId(),
                enrollment.enrolledAt()));
        return enrollment.id();
    }
}
```

Clock và ID supplier được truyền vào để test thời gian/ID xác định. Đây là dependency nhỏ của use case, không phải framework service. Trong production composition root có thể cung cấp Clock.systemUTC() và UUID::randomUUID.

## 4. Dùng stub để kiểm soát câu trả lời của output port

CourseOfferingReader chỉ cần trả lời câu hỏi khóa học có tồn tại và đang mở đăng ký không. Trong test, lambda có thể đóng vai trò stub:

```java
CourseId courseId = new CourseId("clean-architecture");
CourseOfferingReader openCourseStub =
        requestedId -> Optional.of(new CourseOffering(requestedId, true));
```

Stub luôn trả khóa học đang mở để test tập trung vào phần còn lại của use case. Với nhánh khác, tạo stub trả Optional.empty() hoặc CourseOffering có enrollmentOpen = false.

Stub hữu ích khi cần điều khiển dependency response. Nó không chứng minh truy vấn database thật đúng; điều đó thuộc adapter integration test.

## 5. Dùng fake cho repository có trạng thái

Repository là nơi fake thường đem lại test dễ đọc: lưu enrollment trong Map, tìm theo learner/course và cho test quan sát state sau khi use case chạy.

```java
// test/application/enrollment/InMemoryEnrollmentRepository.java
package vn.edu.learning.application.enrollment;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import vn.edu.learning.domain.enrollment.*;

final class InMemoryEnrollmentRepository implements EnrollmentRepository {
    private record Key(LearnerId learnerId, CourseId courseId) {}

    private final Map<Key, Enrollment> data = new HashMap<>();

    @Override
    public Optional<Enrollment> find(LearnerId learnerId, CourseId courseId) {
        return Optional.ofNullable(data.get(new Key(learnerId, courseId)));
    }

    @Override
    public void save(Enrollment enrollment) {
        Key key = new Key(enrollment.learnerId(), enrollment.courseId());
        if (data.putIfAbsent(key, enrollment) != null) {
            throw new IllegalStateException("Duplicate enrollment");
        }
    }

    int size() {
        return data.size();
    }
}
```

Fake có hành vi thật ở mức cần cho test: save làm thay đổi state, find đọc lại state và khóa learner/course không thể bị ghi trùng. Nó không mô phỏng transaction, isolation, index, SQL constraint hay concurrency của database. Không dùng fake này làm implementation production.

## 6. Dùng mock để xác minh tương tác có ý nghĩa

EnrollmentEventPublisher đại diện cho một yêu cầu phát sự kiện. Test có thể dùng Mockito mock để xác minh use case phát đúng event sau khi enrollment được lưu.

Không nên verify mọi lời gọi getter hoặc mọi phương thức nội bộ. Chỉ xác minh tương tác nếu nó là một phần hành vi cần bảo đảm: gửi event, gọi payment provider, ghi audit bắt buộc hoặc phát lệnh đến một hệ thống ngoài.

Ví dụ test thành công kết hợp ba loại double:

```java
// test/application/enrollment/EnrollLearnerServiceTest.java
package vn.edu.learning.application.enrollment;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import vn.edu.learning.domain.enrollment.*;

class EnrollLearnerServiceTest {
    private static final Instant NOW =
            Instant.parse("2026-11-20T10:00:00Z");
    private static final UUID ENROLLMENT_UUID =
            UUID.fromString("00000000-0000-0000-0000-000000000123");

    @Test
    void savesEnrollmentAndPublishesEvent() {
        var learnerId = new LearnerId("learner-7");
        var courseId = new CourseId("clean-architecture");

        CourseOfferingReader courseStub =
                id -> Optional.of(new CourseOffering(id, true));
        var repositoryFake = new InMemoryEnrollmentRepository();
        var eventMock = mock(EnrollmentEventPublisher.class);
        var service = new EnrollLearnerService(
                courseStub,
                repositoryFake,
                eventMock,
                Clock.fixed(NOW, ZoneOffset.UTC),
                () -> ENROLLMENT_UUID);

        EnrollmentId result = service.execute(
                new EnrollLearnerCommand(learnerId, courseId));

        assertEquals(new EnrollmentId(ENROLLMENT_UUID), result);
        Enrollment saved = repositoryFake.find(learnerId, courseId)
                .orElseThrow();
        assertEquals(result, saved.id());
        assertEquals(NOW, saved.enrolledAt());

        ArgumentCaptor<EnrollmentCreated> eventCaptor =
                ArgumentCaptor.forClass(EnrollmentCreated.class);
        verify(eventMock).publish(eventCaptor.capture());
        assertEquals(result, eventCaptor.getValue().enrollmentId());
        assertEquals(learnerId, eventCaptor.getValue().learnerId());
    }
}
```

Trong test này:

- CourseOfferingReader là **stub**: kiểm soát câu trả lời khóa học đang mở.
- InMemoryEnrollmentRepository là **fake**: giữ state để assertion kiểm tra enrollment đã được lưu.
- EnrollmentEventPublisher là **mock**: xác minh event được phát với đúng enrollment ID.

Kết hợp doubles theo vai trò giúp test vừa kiểm tra kết quả/state vừa kiểm tra một tương tác có ý nghĩa.

## 7. Test nhánh từ chối và xác minh không có side effect

Test quan trọng không chỉ xác minh thành công. Khi học viên đã đăng ký, use case phải từ chối và không phát event lần nữa.

```java
@Test
void rejectsDuplicateEnrollmentWithoutPublishingAnotherEvent() {
    var learnerId = new LearnerId("learner-7");
    var courseId = new CourseId("clean-architecture");
    var repositoryFake = new InMemoryEnrollmentRepository();
    repositoryFake.save(new Enrollment(
            new EnrollmentId(UUID.fromString(
                    "00000000-0000-0000-0000-000000000111")),
            learnerId,
            courseId,
            NOW));

    CourseOfferingReader courseStub =
            id -> Optional.of(new CourseOffering(id, true));
    var eventMock = mock(EnrollmentEventPublisher.class);
    var service = new EnrollLearnerService(
            courseStub,
            repositoryFake,
            eventMock,
            Clock.fixed(NOW, ZoneOffset.UTC),
            () -> ENROLLMENT_UUID);

    EnrollmentRejected error = assertThrows(
            EnrollmentRejected.class,
            () -> service.execute(new EnrollLearnerCommand(learnerId, courseId)));

    assertEquals(EnrollmentRejected.Reason.ALREADY_ENROLLED, error.reason());
    assertEquals(1, repositoryFake.size());
    verifyNoInteractions(eventMock);
}
```

Fake cho biết state vẫn chỉ có một enrollment; mock xác minh event publisher không bị gọi. Đây là assertion về hành vi quan sát được, không phải kiểm tra thứ tự gọi từng private method.

Đoạn test duplicate phía trên là method thứ hai trong cùng test class; nó dùng các imports và fixture constants đã khai báo ở ví dụ trước. Một nhánh khác có thể dùng stub trả khóa học đã đóng và xác minh use case từ chối trước khi truy vấn/lưu enrollment. Nếu điều kiện “không gọi repository” là contract quan trọng, có thể dùng mock cho repository trong riêng test đó; không cần biến mọi test thành interaction test.

## 8. Chọn double theo mục tiêu xác minh

| Câu hỏi test cần trả lời | Double nên cân nhắc | Assertion tiêu biểu |
| --- | --- | --- |
| Nếu port trả dữ liệu X, use case xử lý ra sao? | Stub | Kết quả hoặc lỗi use case |
| Sau thao tác, trạng thái trong bộ nhớ thay đổi thế nào? | Fake | find/size/state sau execute |
| Use case có phát event/lệnh bắt buộc không? | Mock | verify event và payload |
| Một dependency không được dùng ở nhánh này? | Dummy hoặc mock không tương tác | No interaction nếu đó là yêu cầu |
| Repository adapter có truy vấn đúng database không? | Database thật/test container hoặc integration environment | Kết quả query, transaction, constraint |

### 8.1. Tránh over-mocking

Nếu test tạo mock cho mọi port, stub mọi getter và verify mọi lời gọi, test có thể pass khi implementation làm đúng chuỗi tương tác nhưng sai kết quả nghiệp vụ. Nó cũng dễ vỡ khi refactor nội bộ mà hành vi bên ngoài không đổi.

Ưu tiên:

1. Assert output/result của use case.
2. Dùng fake để kiểm tra state khi state là điều cần xác minh.
3. Dùng stub để tạo điều kiện đầu vào có kiểm soát.
4. Dùng mock cho side effect hoặc giao tiếp mà việc phát lệnh là một phần contract.

Không cần verify rằng một getter được gọi một lần. Chỉ verify tương tác có ý nghĩa đối với người dùng, hệ thống ngoài hoặc ranh giới use case.

## 9. Giới hạn của fake và mock

Fake repository không chứng minh SQL đúng, unique constraint hoạt động, transaction rollback hay isolation chống race condition. Mock event publisher không chứng minh broker đã nhận message hoặc message được giao đúng một lần.

Kiểm tra find rồi save trong use case cũng có race condition: hai request đồng thời có thể cùng thấy chưa đăng ký. Database cần unique constraint trên cặp learner/course (hoặc cơ chế concurrency tương đương), và adapter phải chuyển conflict thành kết quả phù hợp. Fake giúp kiểm tra luồng tuần tự; nó không chứng minh tính duy nhất dưới tải đồng thời.

Vì vậy cần các lớp kiểm thử bổ sung:

- **Adapter integration test:** chạy repository thật với database tương thích để xác minh query, mapping, constraint và transaction.
- **Contract test:** xác minh adapter hiện thực đúng semantics của output port.
- **Messaging integration test:** xác minh outbox/producer và consumer theo cơ chế giao nhận thực tế.
- **Concurrency test:** kiểm tra hai request đăng ký đồng thời không tạo enrollment trùng.

Trong production, nếu save enrollment và phát event phải nguyên tử, không dựa vào hai lời gọi rời rạc để bảo đảm điều đó. Một transactional outbox có thể ghi enrollment và event record trong cùng transaction; publisher nền chuyển event đến broker sau commit. Unit test use case có thể xác minh yêu cầu publish, nhưng không thay thế integration test cho tính nguyên tử.

## 10. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mock tất cả output port | Test phụ thuộc chuỗi gọi và khó đọc | Dùng stub/fake cho dữ liệu và state |
| Dùng stub để giả lập repository phức tạp | Không mô phỏng state giữa các thao tác | Dùng fake nhỏ hoặc database integration test |
| Fake mô phỏng cả database/ORM | Fake lớn, khác semantics thật | Chỉ implement hành vi cần cho use case |
| Verify mọi method call | Refactor nhỏ làm test vỡ | Verify side effect/contract quan trọng |
| Mock entity/value object | Bỏ qua invariant domain | Tạo object thật |
| Dùng mock để chứng minh SQL đúng | Không có database thực thi SQL | Integration test với DB |
| Coi mock publish là message đã giao | Nhầm yêu cầu gửi với delivery | Test outbox/broker riêng |
| Fake không có constraint liên quan | Test chấp nhận state mà adapter thật từ chối | Fake mô phỏng invariant cần thiết và thêm contract test |
| Dùng dữ liệu/thời gian ngẫu nhiên | Test khó tái lập | Fixture và Clock cố định |

## 11. Quy trình viết use case test

1. Xác định hành vi người dùng và kết quả cần xác minh.
2. Liệt kê output port use case gọi.
3. Với mỗi port, quyết định cần câu trả lời cố định, stateful behavior hay xác minh tương tác.
4. Dùng stub cho câu trả lời cố định; fake cho state đơn giản; mock cho side effect/interaction quan trọng.
5. Cố định thời gian, ID và dữ liệu để test có tính xác định.
6. Viết happy path, các nhánh từ chối và điều kiện không được phát side effect.
7. Tránh verify chi tiết triển khai không thuộc contract.
8. Bổ sung adapter/contract/integration tests cho database, transaction và broker.

## 12. Kết luận

Fake, stub và mock là các công cụ khác nhau để kiểm thử use case qua output port. **Stub** điều khiển câu trả lời của dependency; **fake** cung cấp implementation đơn giản có state; **mock** xác minh tương tác có ý nghĩa. Một test tốt có thể kết hợp cả ba, miễn là mỗi double phục vụ một mục tiêu xác minh rõ ràng.

Trong Clean Architecture, application sở hữu port và test cung cấp implementation thay thế mà không cần khởi động framework. Hãy kiểm tra kết quả nghiệp vụ và state trước, chỉ mock những side effect/giao tiếp cần xác minh. Fake/mock không thay thế integration tests cho SQL, transaction, message delivery hoặc concurrency.

**Câu hỏi tự đánh giá:** Tôi đang cần kiểm soát câu trả lời, quan sát state hay xác minh một tương tác? Nếu chọn đúng loại double cho từng mục tiêu, test sẽ tập trung vào hành vi của use case và ít phụ thuộc vào cách triển khai bên trong.
