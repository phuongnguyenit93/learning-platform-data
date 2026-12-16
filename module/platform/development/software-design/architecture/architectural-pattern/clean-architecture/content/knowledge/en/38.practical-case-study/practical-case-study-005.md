# Wiring the Application at the Composition Root with Real and In-Memory Adapters

## 1. Scenario and Goal

A course registration application needs to look up course information, check whether enrollment is open, and persist enrollments. The use case only requires two external capabilities: reading the catalog and saving enrollments. In production, data lives in PostgreSQL; in unit tests or local demos, data can live in memory.

This is a well-suited scenario for applying the Dependency Rule:

- Application defines output ports describing the capabilities it needs.
- JDBC adapters implement those ports using a real database.
- In-memory adapters implement the same contracts using JVM collections.
- The composition root constructs the use case and decides which implementations get wired.

The goal is to swap adapters without modifying the use case. Choosing adapters is an application startup decision, not business logic.

## 2. Overall Architecture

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

The composition root is the place that knows both the application and the concrete adapters. It builds the complete object graph and hands the configured use case to the inbound adapter. Domain and use cases never import JDBC, Spring Data, PostgreSQL, or in-memory classes.

This example uses Java 17, JDBC, and JUnit 5. SQL snippets follow PostgreSQL; when using another database, syntax and constraint error codes must be adapted in the adapter.

## 3. Define the Domain Model and Application Ports

### 3.1. Domain Types

Each public top-level type below lives in its own file. The domain model does not know which column type stores database IDs.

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

### 3.2. Output Ports Owned by Application

Ports describe the use case's needs, not technologies:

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

Application also owns exceptions in its contract so adapters can express business conflicts in a technology-independent way:

```java
// application/registration/DuplicateEnrollment.java
package vn.edu.learning.application.registration;

public final class DuplicateEnrollment extends RuntimeException {
    public DuplicateEnrollment() {
        super("Learner is already enrolled in this course");
    }
}
```

A JDBC adapter can catch a unique constraint violation and translate it into `DuplicateEnrollment`. An in-memory adapter can throw the same exception when the key already exists. The use case does not need to know the underlying technical cause.

## 4. Write the Use Case Without Adapter Dependencies

The use case checks that the course exists, is open, and is not yet registered, then saves the enrollment. `Clock` is injected so time can be controlled in tests.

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

The `exists` check provides an early error return, yet does not protect against two concurrent requests both passing the check. The database still needs a unique constraint on `(learner_id, course_id)`; the adapter translates a constraint conflict into `DuplicateEnrollment`.

## 5. Real Adapters: Implementing Ports with JDBC

JDBC adapters translate between the domain model and the storage schema. They keep SQL, `DataSource`, `Connection`, `PreparedStatement`, and error interpretation in the outer layer.

### 5.1. Illustrative Schema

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

The unique constraint is the final barrier for uniqueness under concurrent requests. Checking in the use case improves error ergonomics, while the database protects the invariant under concurrent load.

### 5.2. Adapter Persistence Error

```java
// adapters/persistence/PersistenceFailure.java
package vn.edu.learning.adapters.persistence;

public final class PersistenceFailure extends RuntimeException {
    public PersistenceFailure(String message, Throwable cause) {
        super(message, cause);
    }
}
```

### 5.3. JDBC Course Catalog Adapter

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

### 5.4. JDBC Enrollment Repository Adapter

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

The adapter uses prepared statements to avoid concatenating input into SQL. The example checks `SQLState` and the constraint name via the PostgreSQL JDBC driver so only learner/course pair conflicts become `DuplicateEnrollment`; primary key conflicts or other SQL errors remain `PersistenceFailure`. For other databases, replace the detection logic with the corresponding driver's error codes/constraint metadata.

In this example, each JDBC operation opens its own connection and the use case performs a single write. If a use case needs multiple writes to be atomic, introduce a transaction boundary in an adapter/decorator or Unit of Work so repositories share a single transaction; two independent adapter calls do not automatically provide atomicity.

## 6. In-Memory Adapters: Same Contract, Different Implementation

In-memory adapters are useful for unit tests, demos, and certain local tools. They must fulfill the port's semantics within the committed scope, without pretending to simulate SQL, transaction isolation, or durability.

### 6.1. In-Memory Course Catalog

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

### 6.2. In-Memory Enrollment Repository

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

`putIfAbsent` makes inserting by key atomic within the process. It does not prove a real database has identical isolation or transaction behavior. The `find` and `size` methods only support tests/demos and need not be added to the output port unless the application requires them.

## 7. Composition Root: Assembling a Complete Object Graph

The composition root knows the concrete classes. It instantiates adapters, injects them into the use case, and returns the application entry point to the inbound adapter.

### 7.1. Runtime and Composition Root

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

Both factory methods produce the exact same `RegisterCourse` type. The difference lies in the implementations passed in. There is no `if (isTest)` in the use case and no application code instantiating JDBC adapters itself.

### 7.2. Choosing Configuration at Startup

Production accepts a `DataSource` configured by the deployment/framework:

```java
DataSource dataSource = dataSourceFromEnvironment();
var runtime = ApplicationCompositionRoot.production(
        dataSource, Clock.systemUTC());

var controller = new RegistrationController(runtime.registerCourse());
```

A demo or test can select in-memory adapters:

```java
var seed = java.util.List.of(
        new CourseOffering(new CourseId("clean-architecture"), true));
var runtime = ApplicationCompositionRoot.inMemory(
        seed, Clock.fixed(
                java.time.Instant.parse("2026-12-10T09:00:00Z"),
                java.time.ZoneOffset.UTC));

var controller = new RegistrationController(runtime.registerCourse());
```

`dataSourceFromEnvironment` and `RegistrationController` are wiring/configuration parts of the specific application, not dependencies of the use case. Never silently fall back to in-memory when the production database fails: the application could return success while data vanishes when the process stops. Choose the mode explicitly and fail fast if production configuration is missing.

You can separately test the in-memory factory to confirm the composition root wires a working use case:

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

## 8. Test the Use Case with In-Memory Adapters

Unit tests require no Spring context or database. Use the same in-memory adapter implementations as the demo composition root, fixing `Clock` so results are repeatable.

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

These tests verify use case policies and the semantics of the memory adapters. They do not prove JDBC queries, schemas, unique constraints, or transactions; dedicated integration tests are needed for the real adapters.

## 9. Test JDBC Adapters Against a Real Database

Real adapters must be tested against a production-compatible database, such as PostgreSQL Testcontainers. Key tests cover data mapping and translating unique constraint violations into the application exception.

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

This test creates the schema and course fixture inside the container before each run. The integration suite should also verify the JDBC catalog, timestamp round-trip, foreign keys, and that non-duplicate database errors are translated into `PersistenceFailure`.

## 10. Contract Tests So Both Adapters Share Semantics

When multiple implementations exist for the same port, define a shared contract. For example, both JDBC and in-memory repositories must:

- Return `true` from `exists` for the right learner/course pair after saving.
- Throw `DuplicateEnrollment` when the learner/course pair already exists.
- Not treat two different learners as the same enrollment.

You can write an abstract contract test and run it for each adapter:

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

Concrete test classes provide `newRepository` and `clearRepository` for the in-memory or JDBC fixture. Example for the in-memory adapter:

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

A JDBC contract test can extend the same contract, but it must spin up its own schema/container. Never run that test with a fake and conclude the SQL adapter is correct.

## 11. Transaction Boundaries and Limitations of the Example

The composition root wires the object graph, yet by itself does not create transactions. If a use case inserts only a single row, a single JDBC connection transaction may suffice. When a use case updates multiple tables, writes audit logs, or emits an outbox event, an explicit transaction boundary is needed:

- A Unit of Work/transaction port owned by application if the use case needs to control transaction semantics; or
- An outer-layer decorator/framework transaction boundary if the business contract does not need to know transaction details.

Repository adapters must share the same connection/transaction context. Never let each adapter open its own connection and assume all operations will commit or rollback together.

In-memory adapters also do not simulate transaction rollback, isolation, or durability. When testing those semantics, use database integration tests. Keep fakes small and tailored to the contract needed by the use case rather than trying to build a mock database in the JVM.

## 12. Common Mistakes When Wiring Adapters

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Use case instantiates JDBC repository itself | Application depends on infrastructure | Inject ports via constructor |
| Ports declared in adapter package | Dependencies point outward | Place contracts in application |
| Memory adapter has different semantics than JDBC adapter | Tests pass while production fails | Share contract tests |
| Choosing adapter via flags scattered in use case | Business logic knows runtime environment | Choose once in composition root |
| Production falls back to memory when DB fails | Data lost when process stops | Fail fast when production adapter is unavailable |
| Using fakes to conclude SQL is correct | Fails to catch query/schema/constraint bugs | Integration tests with database |
| Each repository opens its own transaction | No atomicity across multiple operations | Share a transaction context |
| Swallowing every `SQLException` as duplicate | Hides operational errors | Map only the specific unique violation |

## 13. Implementation Workflow

1. Identify the use case and the external capabilities it needs.
2. Define output ports in application using business terminology.
3. Write the use case depending only on ports and the domain model.
4. Implement real adapters for the persistence/protocols in use.
5. Implement in-memory adapters adhering to the same contracts.
6. Create a dedicated composition root to wire adapters for production, test, or demo modes.
7. Write unit tests for the use case using in-memory adapters.
8. Write contract tests for every implementation and integration tests for real adapters.
9. Define transaction, concurrency, and failure policies before going to production.
10. Verify production wiring cannot accidentally select in-memory adapters.

## 14. Conclusion

The composition root is the only place that should know both the use case and the concrete adapters. Application defines ports; JDBC adapters and in-memory adapters implement the same contracts; the composition root selects the implementation set appropriate for the environment. As a result, the use case needs no changes when switching from a real database to in-memory adapters for tests or demos.

Unit tests with memory adapters quickly verify policies and orchestration flows. Contract tests keep semantics consistent across implementations; integration tests against a real database verify SQL, mapping, constraints, and transactions. An in-memory adapter is an alternative implementation with clear limits, not proof that production infrastructure works properly.

**Self-assessment question:** If all JDBC adapters are replaced by in-memory adapters, can the application run the same use case without changing a single line of business code? And which test proves specifically that the JDBC adapter fulfills the contract against a real database? Answering both questions means the composition root and boundaries are placed properly.
