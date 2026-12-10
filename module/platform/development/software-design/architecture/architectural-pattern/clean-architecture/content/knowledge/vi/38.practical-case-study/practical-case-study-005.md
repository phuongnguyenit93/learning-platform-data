# Lắp ghép ứng dụng tại composition root với adapter thật và adapter trong bộ nhớ

## 1. Tình huống và mục tiêu

Một ứng dụng đăng ký học phần cần tìm thông tin học phần, kiểm tra học phần còn mở và lưu đăng ký. Use case chỉ cần hai khả năng bên ngoài: đọc catalog và lưu enrollment. Trong môi trường production, dữ liệu nằm trong PostgreSQL; trong unit test hoặc demo cục bộ, dữ liệu có thể nằm trong bộ nhớ.

Đây là tình huống phù hợp để áp dụng Dependency Rule:

- Application định nghĩa output ports mô tả khả năng nó cần.
- Adapter JDBC hiện thực các port bằng database thật.
- Adapter in-memory hiện thực cùng contract bằng collection trong JVM.
- Composition root tạo use case và quyết định implementation nào được kết nối.

Mục tiêu là thay adapter mà không sửa use case. Việc chọn adapter là quyết định ở điểm khởi động ứng dụng, không phải logic nghiệp vụ.

## 2. Kiến trúc tổng thể

```mermaid
flowchart TB
    DRIVER["HTTP controller / CLI"] --> UC["RegisterCourse use case"]
    UC --> CATALOG["CourseCatalog port"]
    UC --> ENROLL["EnrollmentRepository port"]
    CATALOG --> JDBC_C["JDBC course catalog"]
    ENROLL --> JDBC_E["JDBC enrollment repository"]
    CATALOG --> MEM_C["In-memory course catalog"]
    ENROLL --> MEM_E["In-memory enrollment repository"]
    ROOT["Composition root"] -. wires one adapter set .-> UC
```

Composition root là nơi biết cả application lẫn adapter cụ thể. Nó tạo object graph hoàn chỉnh và đưa use case đã được cấu hình cho inbound adapter. Domain và use case không import JDBC, Spring Data, PostgreSQL hoặc class in-memory.

Ví dụ này dùng Java 17, JDBC và JUnit 5. Mã SQL minh họa theo PostgreSQL; khi dùng database khác, cú pháp và mã lỗi constraint cần được điều chỉnh ở adapter.

## 3. Xác định domain model và application ports

### 3.1. Các kiểu miền

Mỗi public top-level type dưới đây nằm trong file riêng. Domain model không biết database ID được lưu ở kiểu cột nào.

```java
// domain/course/CourseId.java
package vn.edu.learning.domain.course;

public record CourseId(String value) {
    public CourseId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Course ID is required");
        }
    }
}
```

```java
// domain/learner/LearnerId.java
package vn.edu.learning.domain.learner;

public record LearnerId(String value) {
    public LearnerId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Learner ID is required");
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

    public static EnrollmentId newId() {
        return new EnrollmentId(UUID.randomUUID());
    }
}
```

```java
// domain/course/CourseOffering.java
package vn.edu.learning.domain.course;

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
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.learner.LearnerId;

public record Enrollment(
        EnrollmentId id,
        LearnerId learnerId,
        CourseId courseId,
        Instant registeredAt) {
    public Enrollment {
        Objects.requireNonNull(id);
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
        Objects.requireNonNull(registeredAt);
    }
}
```

### 3.2. Output ports do application sở hữu

Port mô tả nhu cầu của use case, không mô tả công nghệ:

```java
// application/registration/CourseCatalog.java
package vn.edu.learning.application.registration;

import java.util.Optional;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.course.CourseOffering;

public interface CourseCatalog {
    Optional<CourseOffering> find(CourseId courseId);
}
```

```java
// application/registration/EnrollmentRepository.java
package vn.edu.learning.application.registration;

import vn.edu.learning.domain.enrollment.Enrollment;
import vn.edu.learning.domain.learner.LearnerId;
import vn.edu.learning.domain.course.CourseId;

public interface EnrollmentRepository {
    void save(Enrollment enrollment);
    boolean exists(LearnerId learnerId, CourseId courseId);
}
```

Application cũng sở hữu exception trong contract để adapter có thể biểu diễn xung đột nghiệp vụ theo cách công nghệ độc lập:

```java
// application/registration/DuplicateEnrollment.java
package vn.edu.learning.application.registration;

public final class DuplicateEnrollment extends RuntimeException {
    public DuplicateEnrollment() {
        super("Learner is already enrolled in this course");
    }
}
```

Một adapter JDBC có thể nhận unique constraint violation và chuyển thành DuplicateEnrollment. Adapter in-memory có thể phát sinh cùng exception khi key đã tồn tại. Use case không cần biết nguyên nhân kỹ thuật phía dưới.

## 4. Viết use case không phụ thuộc adapter

Use case kiểm tra course tồn tại, đang mở, chưa đăng ký và sau đó lưu enrollment. Clock được inject để thời gian có thể kiểm soát trong test.

```java
// application/registration/RegisterCourseCommand.java
package vn.edu.learning.application.registration;

import java.util.Objects;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.learner.LearnerId;

public record RegisterCourseCommand(
        LearnerId learnerId, CourseId courseId) {
    public RegisterCourseCommand {
        Objects.requireNonNull(learnerId);
        Objects.requireNonNull(courseId);
    }
}
```

```java
// application/registration/RegistrationRejected.java
package vn.edu.learning.application.registration;

public final class RegistrationRejected extends RuntimeException {
    public enum Reason {
        COURSE_NOT_FOUND,
        COURSE_CLOSED,
        ALREADY_REGISTERED
    }

    private final Reason reason;

    public RegistrationRejected(Reason reason) {
        super(reason.name());
        this.reason = reason;
    }

    public RegistrationRejected(Reason reason, Throwable cause) {
        super(reason.name(), cause);
        this.reason = reason;
    }

    public Reason reason() {
        return reason;
    }
}
```

```java
// application/registration/RegisterCourse.java
package vn.edu.learning.application.registration;

import java.time.Clock;
import java.util.Objects;
import vn.edu.learning.domain.enrollment.Enrollment;
import vn.edu.learning.domain.enrollment.EnrollmentId;

public final class RegisterCourse {
    private final CourseCatalog courses;
    private final EnrollmentRepository enrollments;
    private final Clock clock;

    public RegisterCourse(
            CourseCatalog courses,
            EnrollmentRepository enrollments,
            Clock clock) {
        this.courses = Objects.requireNonNull(courses);
        this.enrollments = Objects.requireNonNull(enrollments);
        this.clock = Objects.requireNonNull(clock);
    }

    public EnrollmentId execute(RegisterCourseCommand command) {
        var course = courses.find(command.courseId())
                .orElseThrow(() -> new RegistrationRejected(
                        RegistrationRejected.Reason.COURSE_NOT_FOUND));

        if (!course.enrollmentOpen()) {
            throw new RegistrationRejected(
                    RegistrationRejected.Reason.COURSE_CLOSED);
        }
        if (enrollments.exists(command.learnerId(), command.courseId())) {
            throw new RegistrationRejected(
                    RegistrationRejected.Reason.ALREADY_REGISTERED);
        }

        var enrollment = new Enrollment(
                EnrollmentId.newId(),
                command.learnerId(),
                command.courseId(),
                clock.instant());
        try {
            enrollments.save(enrollment);
        } catch (DuplicateEnrollment ex) {
            // Handles a concurrent request that passed the exists check.
            throw new RegistrationRejected(
                    RegistrationRejected.Reason.ALREADY_REGISTERED, ex);
        }
        return enrollment.id();
    }
}
```

Kiểm tra exists giúp trả lỗi sớm, nhưng không bảo vệ khỏi hai request đồng thời cùng vượt qua bước kiểm tra. Database vẫn cần unique constraint trên (learner_id, course_id); adapter chuyển xung đột constraint thành DuplicateEnrollment.

## 5. Adapter thật: hiện thực ports bằng JDBC

Adapter JDBC dịch giữa model miền và schema lưu trữ. Nó giữ SQL, DataSource, Connection, PreparedStatement và cách diễn giải lỗi ở lớp ngoài.

### 5.1. Schema minh họa

```sql
CREATE TABLE course_offering (
    id VARCHAR(64) PRIMARY KEY,
    enrollment_open BOOLEAN NOT NULL
);

CREATE TABLE enrollment (
    id UUID PRIMARY KEY,
    learner_id VARCHAR(64) NOT NULL,
    course_id VARCHAR(64) NOT NULL REFERENCES course_offering(id),
    registered_at TIMESTAMPTZ NOT NULL,
    CONSTRAINT uq_enrollment_learner_course
        UNIQUE (learner_id, course_id)
);
```

Unique constraint là hàng rào cuối cùng cho tính duy nhất khi có concurrent requests. Kiểm tra ở use case cải thiện trải nghiệm lỗi, còn database bảo vệ invariant dưới tải đồng thời.

### 5.2. Lỗi persistence thuộc adapter

```java
// adapters/persistence/PersistenceFailure.java
package vn.edu.learning.adapters.persistence;

public final class PersistenceFailure extends RuntimeException {
    public PersistenceFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

### 5.3. JDBC course catalog adapter

```java
// adapters/persistence/JdbcCourseCatalogAdapter.java
package vn.edu.learning.adapters.persistence;

import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;
import vn.edu.learning.application.registration.CourseCatalog;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.course.CourseOffering;

public final class JdbcCourseCatalogAdapter implements CourseCatalog {
    private final DataSource dataSource;

    public JdbcCourseCatalogAdapter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<CourseOffering> find(CourseId courseId) {
        String sql = """
                SELECT id, enrollment_open
                FROM course_offering
                WHERE id = ?
                """;
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, courseId.value());
            try (var result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(new CourseOffering(
                        new CourseId(result.getString("id")),
                        result.getBoolean("enrollment_open")));
            }
        } catch (SQLException ex) {
            throw new PersistenceFailure("Could not read course catalog", ex);
        }
    }
}
```

### 5.4. JDBC enrollment repository adapter

```java
// adapters/persistence/JdbcEnrollmentRepositoryAdapter.java
package vn.edu.learning.adapters.persistence;

import java.sql.SQLException;
import java.time.ZoneOffset;
import javax.sql.DataSource;
import org.postgresql.util.PSQLException;
import vn.edu.learning.application.registration.DuplicateEnrollment;
import vn.edu.learning.application.registration.EnrollmentRepository;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.enrollment.Enrollment;
import vn.edu.learning.domain.learner.LearnerId;

public final class JdbcEnrollmentRepositoryAdapter
        implements EnrollmentRepository {
    private final DataSource dataSource;

    public JdbcEnrollmentRepositoryAdapter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public boolean exists(LearnerId learnerId, CourseId courseId) {
        String sql = """
                SELECT 1
                FROM enrollment
                WHERE learner_id = ? AND course_id = ?
                """;
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setString(1, learnerId.value());
            statement.setString(2, courseId.value());
            try (var result = statement.executeQuery()) {
                return result.next();
            }
        } catch (SQLException ex) {
            throw new PersistenceFailure("Could not check enrollment", ex);
        }
    }

    @Override
    public void save(Enrollment enrollment) {
        String sql = """
                INSERT INTO enrollment
                    (id, learner_id, course_id, registered_at)
                VALUES (?, ?, ?, ?)
                """;
        try (var connection = dataSource.getConnection();
             var statement = connection.prepareStatement(sql)) {
            statement.setObject(1, enrollment.id().value());
            statement.setString(2, enrollment.learnerId().value());
            statement.setString(3, enrollment.courseId().value());
            statement.setObject(
                    4, enrollment.registeredAt().atOffset(ZoneOffset.UTC));
            statement.executeUpdate();
        } catch (SQLException ex) {
            if (isEnrollmentPairConflict(ex)) {
                throw new DuplicateEnrollment();
            }
            throw new PersistenceFailure("Could not save enrollment", ex);
        }
    }

    private static boolean isEnrollmentPairConflict(SQLException error) {
        return error instanceof PSQLException postgresError
                && "23505".equals(postgresError.getSQLState())
                && postgresError.getServerErrorMessage() != null
                && "uq_enrollment_learner_course".equals(
                        postgresError.getServerErrorMessage().getConstraint());
    }
}
```

Adapter dùng prepared statement để tránh ghép input vào SQL. Ví dụ kiểm tra SQLState và tên constraint bằng PostgreSQL JDBC driver để chỉ chuyển xung đột learner/course thành DuplicateEnrollment; xung đột primary key hoặc lỗi SQL khác vẫn là PersistenceFailure. Với database khác, thay phần nhận diện bằng mã lỗi/metadata constraint của driver tương ứng.

Trong ví dụ, mỗi thao tác JDBC tự mở connection và use case chỉ có một lần ghi. Nếu một use case cần nhiều lần ghi phải atomic, hãy đưa transaction boundary vào adapter/decorator hoặc Unit of Work để các repository cùng tham gia một transaction; hai lần gọi adapter độc lập không tự tạo atomicity.

## 6. Adapter trong bộ nhớ: cùng contract, implementation khác

In-memory adapter rất hữu ích cho unit test, demo và một số công cụ cục bộ. Nó phải thực hiện đúng semantics của port ở phạm vi đã cam kết, nhưng không giả vờ mô phỏng SQL, transaction isolation hoặc durability.

### 6.1. In-memory course catalog

```java
// adapters/memory/InMemoryCourseCatalog.java
package vn.edu.learning.adapters.memory;

import java.util.Collection;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import vn.edu.learning.application.registration.CourseCatalog;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.course.CourseOffering;

public final class InMemoryCourseCatalog implements CourseCatalog {
    private final Map<CourseId, CourseOffering> courses =
            new ConcurrentHashMap<>();

    public InMemoryCourseCatalog(Collection<CourseOffering> initialCourses) {
        initialCourses.forEach(course -> courses.put(course.id(), course));
    }

    @Override
    public Optional<CourseOffering> find(CourseId courseId) {
        return Optional.ofNullable(courses.get(courseId));
    }
}
```

### 6.2. In-memory enrollment repository

```java
// adapters/memory/InMemoryEnrollmentRepository.java
package vn.edu.learning.adapters.memory;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import vn.edu.learning.application.registration.DuplicateEnrollment;
import vn.edu.learning.application.registration.EnrollmentRepository;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.enrollment.Enrollment;
import vn.edu.learning.domain.learner.LearnerId;

public final class InMemoryEnrollmentRepository
        implements EnrollmentRepository {
    private record Key(LearnerId learnerId, CourseId courseId) {}

    private final Map<Key, Enrollment> enrollments = new ConcurrentHashMap<>();

    @Override
    public void save(Enrollment enrollment) {
        var key = new Key(enrollment.learnerId(), enrollment.courseId());
        if (enrollments.putIfAbsent(key, enrollment) != null) {
            throw new DuplicateEnrollment();
        }
    }

    @Override
    public boolean exists(LearnerId learnerId, CourseId courseId) {
        return enrollments.containsKey(new Key(learnerId, courseId));
    }

    public Optional<Enrollment> find(LearnerId learnerId, CourseId courseId) {
        return Optional.ofNullable(
                enrollments.get(new Key(learnerId, courseId)));
    }

    public int size() {
        return enrollments.size();
    }
}
```

putIfAbsent làm thao tác insert theo key là nguyên tử trong process. Nó không chứng minh database thật có isolation hoặc transaction giống vậy. Các method find và size chỉ hỗ trợ test/demo, không cần đưa vào output port nếu application không yêu cầu chúng.

## 7. Composition root: lắp ghép một object graph hoàn chỉnh

Composition root biết các class cụ thể. Nó tạo adapters, truyền chúng vào use case và trả về application entry point cho inbound adapter.

### 7.1. Runtime và composition root

```java
// bootstrap/ApplicationRuntime.java
package vn.edu.learning.bootstrap;

import vn.edu.learning.application.registration.RegisterCourse;

public record ApplicationRuntime(RegisterCourse registerCourse) {}
```

```java
// bootstrap/ApplicationCompositionRoot.java
package vn.edu.learning.bootstrap;

import java.time.Clock;
import java.util.Collection;
import java.util.Objects;
import javax.sql.DataSource;
import vn.edu.learning.adapters.memory.*;
import vn.edu.learning.adapters.persistence.*;
import vn.edu.learning.application.registration.RegisterCourse;
import vn.edu.learning.domain.course.CourseOffering;

public final class ApplicationCompositionRoot {
    private ApplicationCompositionRoot() {}

    public static ApplicationRuntime inMemory(
            Collection<CourseOffering> seedCourses,
            Clock clock) {
        Objects.requireNonNull(seedCourses);
        var catalog = new InMemoryCourseCatalog(seedCourses);
        var enrollments = new InMemoryEnrollmentRepository();
        var useCase = new RegisterCourse(catalog, enrollments, clock);
        return new ApplicationRuntime(useCase);
    }

    public static ApplicationRuntime production(
            DataSource dataSource,
            Clock clock) {
        Objects.requireNonNull(dataSource);
        var catalog = new JdbcCourseCatalogAdapter(dataSource);
        var enrollments = new JdbcEnrollmentRepositoryAdapter(dataSource);
        var useCase = new RegisterCourse(catalog, enrollments, clock);
        return new ApplicationRuntime(useCase);
    }
}
```

Hai factory method đều tạo cùng kiểu RegisterCourse. Khác biệt nằm ở implementation được truyền vào. Không có if (isTest) trong use case và không có code application tự khởi tạo JDBC adapter.

### 7.2. Chọn cấu hình tại điểm khởi động

Production nhận DataSource đã được cấu hình bởi deployment/framework:

```java
DataSource dataSource = dataSourceFromEnvironment();
var runtime = ApplicationCompositionRoot.production(
        dataSource, Clock.systemUTC());

var controller = new RegistrationController(runtime.registerCourse());
```

Demo hoặc test có thể chọn adapter trong bộ nhớ:

```java
var seed = java.util.List.of(
        new CourseOffering(new CourseId("clean-architecture"), true));
var runtime = ApplicationCompositionRoot.inMemory(
        seed, Clock.fixed(
                java.time.Instant.parse("2026-12-10T09:00:00Z"),
                java.time.ZoneOffset.UTC));

var controller = new RegistrationController(runtime.registerCourse());
```

dataSourceFromEnvironment và RegistrationController là phần wiring/configuration của ứng dụng cụ thể, không phải dependency của use case. Không nên âm thầm fallback sang in-memory khi production database lỗi: ứng dụng có thể trả thành công nhưng dữ liệu biến mất khi process dừng. Hãy chọn mode rõ ràng và fail fast nếu cấu hình production thiếu.

Có thể kiểm tra riêng factory in-memory để chắc chắn composition root nối được use case chạy được:

```java
// test/bootstrap/ApplicationCompositionRootTest.java
package vn.edu.learning.bootstrap;

import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import vn.edu.learning.application.registration.RegisterCourseCommand;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.course.CourseOffering;
import vn.edu.learning.domain.learner.LearnerId;

class ApplicationCompositionRootTest {
    @Test
    void inMemoryFactoryBuildsAUsableApplication() {
        var courseId = new CourseId("course-42");
        var runtime = ApplicationCompositionRoot.inMemory(
                List.of(new CourseOffering(courseId, true)),
                Clock.fixed(
                        Instant.parse("2026-12-10T09:00:00Z"),
                        ZoneOffset.UTC));

        var result = runtime.registerCourse().execute(
                new RegisterCourseCommand(
                        new LearnerId("learner-7"), courseId));

        assertNotNull(result);
    }
}
```

## 8. Kiểm thử use case bằng in-memory adapters

Unit test không cần Spring context hoặc database. Dùng cùng implementation adapter trong bộ nhớ như composition root demo, cố định Clock để kết quả có thể lặp lại.

```java
// test/application/registration/RegisterCourseTest.java
package vn.edu.learning.application.registration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;
import vn.edu.learning.adapters.memory.*;
import vn.edu.learning.domain.course.*;
import vn.edu.learning.domain.learner.LearnerId;

class RegisterCourseTest {
    private static final Instant NOW =
            Instant.parse("2026-12-10T09:00:00Z");

    @Test
    void registersLearnerAndPersistsExpectedValues() {
        var courseId = new CourseId("clean-architecture");
        var learnerId = new LearnerId("learner-7");
        var catalog = new InMemoryCourseCatalog(List.of(
                new CourseOffering(courseId, true)));
        var repository = new InMemoryEnrollmentRepository();
        var useCase = new RegisterCourse(
                catalog, repository, Clock.fixed(NOW, ZoneOffset.UTC));

        var id = useCase.execute(
                new RegisterCourseCommand(learnerId, courseId));

        var saved = repository.find(learnerId, courseId).orElseThrow();
        assertEquals(id, saved.id());
        assertEquals(NOW, saved.registeredAt());
        assertEquals(1, repository.size());
    }

    @Test
    void rejectsClosedCourseWithoutSaving() {
        var courseId = new CourseId("closed-course");
        var learnerId = new LearnerId("learner-7");
        var catalog = new InMemoryCourseCatalog(List.of(
                new CourseOffering(courseId, false)));
        var repository = new InMemoryEnrollmentRepository();
        var useCase = new RegisterCourse(
                catalog, repository, Clock.fixed(NOW, ZoneOffset.UTC));

        var error = assertThrows(
                RegistrationRejected.class,
                () -> useCase.execute(
                        new RegisterCourseCommand(learnerId, courseId)));

        assertEquals(RegistrationRejected.Reason.COURSE_CLOSED, error.reason());
        assertEquals(0, repository.size());
    }

    @Test
    void rejectsDuplicateEnrollment() {
        var courseId = new CourseId("clean-architecture");
        var learnerId = new LearnerId("learner-7");
        var catalog = new InMemoryCourseCatalog(List.of(
                new CourseOffering(courseId, true)));
        var repository = new InMemoryEnrollmentRepository();
        var useCase = new RegisterCourse(
                catalog, repository, Clock.fixed(NOW, ZoneOffset.UTC));
        var command = new RegisterCourseCommand(learnerId, courseId);

        useCase.execute(command);
        var error = assertThrows(
                RegistrationRejected.class, () -> useCase.execute(command));

        assertEquals(
                RegistrationRejected.Reason.ALREADY_REGISTERED,
                error.reason());
        assertEquals(1, repository.size());
    }
}
```

Các test này kiểm tra chính sách use case và semantics của memory adapter. Chúng không chứng minh JDBC query, schema, unique constraint hay transaction; cần integration test riêng cho adapter thật.

## 9. Kiểm thử adapter JDBC với database thật

Adapter thật cần được kiểm tra với database tương thích production, ví dụ PostgreSQL Testcontainers. Test quan trọng là mapping dữ liệu và chuyển đúng unique constraint violation thành exception của application.

```java
// test/integration/JdbcEnrollmentRepositoryAdapterIT.java
package vn.edu.learning.adapters.persistence;

import static org.junit.jupiter.api.Assertions.assertThrows;

import java.sql.SQLException;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import vn.edu.learning.application.registration.DuplicateEnrollment;
import vn.edu.learning.domain.course.CourseId;
import vn.edu.learning.domain.enrollment.*;
import vn.edu.learning.domain.learner.LearnerId;

@Testcontainers(disabledWithoutDocker = true)
class JdbcEnrollmentRepositoryAdapterIT {
    @Container
    private static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private JdbcEnrollmentRepositoryAdapter repository;

    @BeforeEach
    void setUp() throws SQLException {
        var dataSource = new PGSimpleDataSource();
        dataSource.setServerNames(new String[] {POSTGRES.getHost()});
        dataSource.setPortNumbers(new int[] {POSTGRES.getFirstMappedPort()});
        dataSource.setDatabaseName(POSTGRES.getDatabaseName());
        dataSource.setUser(POSTGRES.getUsername());
        dataSource.setPassword(POSTGRES.getPassword());

        try (var connection = dataSource.getConnection();
             var statement = connection.createStatement()) {
            statement.execute("DROP TABLE IF EXISTS enrollment");
            statement.execute("DROP TABLE IF EXISTS course_offering");
            statement.execute("""
                    CREATE TABLE course_offering (
                        id VARCHAR(64) PRIMARY KEY,
                        enrollment_open BOOLEAN NOT NULL
                    )
                    """);
            statement.execute("""
                    CREATE TABLE enrollment (
                        id UUID PRIMARY KEY,
                        learner_id VARCHAR(64) NOT NULL,
                        course_id VARCHAR(64) NOT NULL
                            REFERENCES course_offering(id),
                        registered_at TIMESTAMPTZ NOT NULL,
                        CONSTRAINT uq_enrollment_learner_course
                            UNIQUE (learner_id, course_id)
                    )
                    """);
            statement.executeUpdate("""
                    INSERT INTO course_offering(id, enrollment_open)
                    VALUES ('course-42', TRUE)
                    """);
        }
        repository = new JdbcEnrollmentRepositoryAdapter(dataSource);
    }

    @Test
    void uniqueConstraintIsTranslatedToDuplicateEnrollment() {
        var learner = new LearnerId("learner-7");
        var course = new CourseId("course-42");
        var first = new Enrollment(
                new EnrollmentId(UUID.randomUUID()), learner, course,
                Instant.parse("2026-12-10T09:00:00Z"));
        var duplicate = new Enrollment(
                new EnrollmentId(UUID.randomUUID()), learner, course,
                Instant.parse("2026-12-10T09:01:00Z"));

        repository.save(first);

        org.junit.jupiter.api.Assertions.assertThrows(
                DuplicateEnrollment.class,
                () -> repository.save(duplicate));
    }
}
```

Test này tạo schema và course fixture trong container trước mỗi lần chạy. Integration suite cũng nên kiểm tra JDBC catalog, timestamp round-trip, foreign key và lỗi database không phải duplicate được chuyển thành PersistenceFailure.

## 10. Contract tests để hai adapter có cùng semantics

Khi có nhiều implementation cho cùng port, hãy định nghĩa contract dùng chung. Ví dụ, cả JDBC và in-memory repository đều phải:

- Sau khi lưu, exists trả true cho đúng cặp learner/course.
- Báo DuplicateEnrollment khi cặp learner/course đã tồn tại.
- Không coi hai learner khác nhau là cùng một enrollment.

Có thể viết abstract contract test và chạy nó cho từng adapter:

```java
abstract class EnrollmentRepositoryContract {
    protected abstract EnrollmentRepository newRepository();
    protected abstract void clearRepository();

    @org.junit.jupiter.api.BeforeEach
    void reset() {
        clearRepository();
    }

    @org.junit.jupiter.api.Test
    void rejectsDuplicateLearnerCoursePair() {
        var repository = newRepository();
        var learner = new LearnerId("learner-7");
        var course = new CourseId("course-42");
        var first = new Enrollment(
                EnrollmentId.newId(), learner, course,
                java.time.Instant.parse("2026-12-10T09:00:00Z"));
        var duplicate = new Enrollment(
                EnrollmentId.newId(), learner, course,
                java.time.Instant.parse("2026-12-10T09:01:00Z"));

        repository.save(first);
        org.junit.jupiter.api.Assertions.assertTrue(
                repository.exists(learner, course));

        org.junit.jupiter.api.Assertions.assertThrows(
                DuplicateEnrollment.class,
                () -> repository.save(duplicate));
    }
}
```

Concrete test class cung cấp newRepository và clearRepository cho in-memory hoặc JDBC fixture. Ví dụ adapter trong bộ nhớ:

```java
class InMemoryEnrollmentRepositoryContractTest
        extends EnrollmentRepositoryContract {
    private InMemoryEnrollmentRepository repository;

    @Override
    protected EnrollmentRepository newRepository() {
        return repository;
    }

    @Override
    protected void clearRepository() {
        repository = new InMemoryEnrollmentRepository();
    }
}
```

JDBC contract test có thể kế thừa cùng contract nhưng phải tạo schema/container riêng. Không chạy test đó bằng fake rồi kết luận adapter SQL đúng.

## 11. Transaction boundary và giới hạn của ví dụ

Composition root nối object graph, nhưng tự nó không tạo ra transaction. Nếu use case chỉ insert một row, transaction đơn lẻ của JDBC connection có thể đủ. Khi use case cập nhật nhiều bảng, ghi audit hoặc phát outbox, cần một transaction boundary rõ:

- Một Unit of Work/transaction port do application sở hữu nếu use case cần điều khiển semantics transaction; hoặc
- Một decorator/framework transaction boundary ở outer layer nếu contract nghiệp vụ không cần biết chi tiết transaction.

Các repository adapter phải dùng cùng connection/transaction context. Không để mỗi adapter mở connection riêng rồi giả định tất cả thao tác sẽ cùng commit hoặc rollback.

In-memory adapter cũng không tự mô phỏng transaction rollback, isolation hay durability. Nếu cần test semantics đó, dùng database integration test. Giữ fake nhỏ theo contract mà use case cần, không cố xây một database giả trong JVM.

## 12. Lỗi thường gặp khi lắp ghép adapter

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Use case tự khởi tạo JDBC repository | Application phụ thuộc hạ tầng | Inject port qua constructor |
| Port khai báo trong package adapter | Dependency hướng ra ngoài | Đặt contract ở application |
| Adapter memory có semantics khác adapter JDBC | Test pass nhưng production fail | Dùng chung contract tests |
| Chọn adapter bằng cờ rải rác trong use case | Nghiệp vụ biết môi trường chạy | Chọn một lần ở composition root |
| Production tự fallback sang memory khi DB lỗi | Mất dữ liệu sau khi process dừng | Fail fast khi adapter production không sẵn sàng |
| Fake được dùng để kết luận SQL đúng | Không phát hiện query/schema/constraint lỗi | Integration test với database |
| Mỗi repository tự mở transaction riêng | Không atomic giữa nhiều thao tác | Dùng chung transaction context |
| Nuốt mọi SQLException thành duplicate | Che giấu lỗi vận hành | Chỉ map đúng unique violation |

## 13. Quy trình triển khai

1. Xác định use case và các khả năng bên ngoài mà nó cần.
2. Định nghĩa output ports trong application bằng ngôn ngữ nghiệp vụ.
3. Viết use case chỉ phụ thuộc ports và domain model.
4. Hiện thực adapter thật với persistence/protocol đang dùng.
5. Hiện thực adapter in-memory theo cùng contract.
6. Tạo composition root riêng để nối adapter theo mode production, test hoặc demo.
7. Viết unit tests cho use case bằng adapter trong bộ nhớ.
8. Viết contract tests cho mọi implementation và integration tests cho adapter thật.
9. Xác định transaction, concurrency và failure policy trước khi đưa vào production.
10. Kiểm tra production wiring không thể vô tình chọn adapter trong bộ nhớ.

## 14. Kết luận

Composition root là điểm duy nhất nên biết cả use case lẫn adapter cụ thể. Application định nghĩa ports; JDBC adapter và in-memory adapter cùng hiện thực contract; composition root chọn bộ implementation phù hợp với môi trường. Nhờ vậy, use case không cần đổi khi chuyển từ database thật sang adapter trong bộ nhớ để test hoặc demo.

Unit tests với memory adapters giúp kiểm tra nhanh chính sách và luồng điều phối. Contract tests giữ semantics nhất quán giữa các implementation; integration tests với database thật xác minh SQL, mapping, constraint và transaction. In-memory adapter là một implementation thay thế có giới hạn rõ ràng, không phải bằng chứng rằng hạ tầng production hoạt động đúng.

**Câu hỏi tự đánh giá:** Nếu thay toàn bộ JDBC adapters bằng adapters trong bộ nhớ, application có thể chạy cùng use case mà không thay đổi một dòng nghiệp vụ nào không? Và test nào chứng minh riêng JDBC adapter thực hiện đúng contract với database thật? Trả lời được cả hai câu hỏi nghĩa là composition root và các boundary đã được đặt đúng chỗ.
