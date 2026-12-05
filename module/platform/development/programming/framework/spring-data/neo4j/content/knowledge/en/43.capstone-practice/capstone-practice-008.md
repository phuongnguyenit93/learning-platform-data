# Building a Transactional Reactive Read–Write Flow

In this integrated lab, you will build a feature to enroll a student in a course that has available seats. A single request must load the student and course, validate business conditions, create the ENROLLED_IN relationship, and then read back the enrollment count and remaining seats. All database operations belong to the same reactive transaction.

This lab brings together core parts of Spring Data Neo4j (SDN):

- `@Node` entities and attributed relationships with `@RelationshipProperties`.
- Reactive repositories returning `Mono` and `Flux`.
- `ReactiveNeo4jClient` for custom Cypher queries.
- `ReactiveNeo4jTransactionManager` and `@Transactional`.
- Reactor pipelines, error handling, rollbacks, and testing with `StepVerifier`.

The end result is a WebFlux endpoint returning a publisher. The request executes only when the framework subscribes; the application never calls `block()` or `subscribe()` inside services.

## 1. Problem Statement and Business Requirements

The application manages two node types:

- Student: a student with an ID, name, and list of enrollments.
- Course: a course with an ID, title, capacity, and current enrollment count.

The ENROLLED_IN relationship connects a student to a course. The relationship has these properties:

- enrollmentId: business enrollment ID.
- enrolledAt: enrollment timestamp.
- status: status such as ACTIVE or CANCELLED.

A successful enrollment flow must:

1. Confirm Student exists.
2. Confirm Course exists.
3. Prevent the same Student from enrolling in the same Course twice while an enrollment is ACTIVE.
4. Not exceed the Course's capacity.
5. Create the ENROLLED_IN relationship.
6. Read back the enrollment count and remaining seats after writing.

If validation or writing fails, all changes in the transaction must roll back. For example, if the Course is already full, the counter must not increment and the relationship must not be created.

### Graph to Build

```mermaid
graph LR
    S["Student<br/>studentId, fullName"] -->|"ENROLLED_IN<br/>enrollmentId, enrolledAt, status"| C["Course<br/>courseId, title, capacity, enrolledCount"]
```

`enrolledCount` is a counter maintained inside the same transaction as the relationship. The lab convention is that every enroll/cancel operation must update the counter through the same service or an equivalent command. Never write the relationship directly through another path that bypasses the counter.

## 2. Preparing Dependencies

The example uses Spring Boot and Gradle Kotlin DSL. To keep library versions aligned, let the Spring Boot BOM manage SDN, the Neo4j Java Driver, and Reactor:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
    implementation("org.springframework.boot:spring-boot-starter-webflux")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:testcontainers-junit-jupiter")
    testImplementation("org.testcontainers:testcontainers-neo4j")
}
```

`spring-boot-starter-data-neo4j` provides SDN and the driver; when Project Reactor is on the classpath, Spring Boot can auto-configure reactive repositories and `ReactiveNeo4jTemplate`. `spring-boot-starter-webflux` provides WebFlux and Reactor types for HTTP endpoints.

If your project does not use Spring Boot, declare compatible Reactor, Neo4j Driver, and SDN dependencies explicitly, and configure the driver, reactive client, template, repository scanning, and transaction manager manually.

## 3. Declaring Entities and Relationships

### Student

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Student")
public class Student {

    @Id
    private String studentId;

    @Version
    private Long version;

    private String fullName;

    @Relationship(
            type = "ENROLLED_IN",
            direction = Relationship.Direction.OUTGOING)
    private List<Enrollment> enrollments = new ArrayList<>();

    protected Student() {
    }

    public Student(String studentId, String fullName) {
        this.studentId = studentId;
        this.fullName = fullName;
    }

    public String getStudentId() {
        return studentId;
    }

    public String getFullName() {
        return fullName;
    }

    public List<Enrollment> getEnrollments() {
        return enrollments;
    }
}
```

`studentId` is an application-assigned business ID. `@Version` helps SDN detect new/existing state and supports optimistic locking. Do not manually assign or increment version; SDN manages this field.

Create a uniqueness constraint for the business ID via a Cypher migration:

```cypher
CREATE CONSTRAINT student_id_unique IF NOT EXISTS
FOR (s:Student)
REQUIRE s.studentId IS UNIQUE;
```

If the database already holds data, inspect and resolve Students with duplicate `studentId` values before creating the constraint. Run schema migrations before seeding fixtures or accepting enrollment requests.

### Course

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Course")
public class Course {

    @Id
    private String courseId;

    @Version
    private Long version;

    private String title;

    private int capacity;

    private int enrolledCount;

    protected Course() {
    }

    public Course(String courseId, String title, int capacity) {
        this.courseId = courseId;
        this.title = title;
        this.capacity = capacity;
        this.enrolledCount = 0;
    }

    public String getCourseId() {
        return courseId;
    }

    public String getTitle() {
        return title;
    }

    public int getCapacity() {
        return capacity;
    }

    public int getEnrolledCount() {
        return enrolledCount;
    }
}
```

`enrolledCount` is a counter used for fast capacity checks. The Cypher query in a later section increments the counter with an update that directly depends on its prior value, causing Neo4j to acquire a write lock on the Course node before reading and updating the property.

Create the corresponding uniqueness constraint:

```cypher
CREATE CONSTRAINT course_id_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.courseId IS UNIQUE;
```

Similarly, clean up any Courses with duplicate `courseId` values before creating the constraint. `@Id` on an entity does not create a uniqueness constraint in the database automatically.

### Enrollment Relationship Properties

```java
import java.time.ZonedDateTime;

import org.springframework.data.neo4j.core.schema.RelationshipId;
import org.springframework.data.neo4j.core.schema.RelationshipProperties;
import org.springframework.data.neo4j.core.schema.TargetNode;

@RelationshipProperties
public class Enrollment {

    @RelationshipId
    private Long id;

    private String enrollmentId;

    private ZonedDateTime enrolledAt;

    private String status;

    @TargetNode
    private Course course;

    protected Enrollment() {
    }

    public String getEnrollmentId() {
        return enrollmentId;
    }

    public ZonedDateTime getEnrolledAt() {
        return enrolledAt;
    }

    public String getStatus() {
        return status;
    }

    public Course getCourse() {
        return course;
    }
}
```

`@RelationshipId` is the internal Neo4j-managed relationship identity. `enrollmentId` is the business code that can be returned in APIs or logged. The two values serve different purposes.

In this lab, the service creates the relationship via Cypher so it can check the capacity condition inside the same statement. When SDN loads a Student with ENROLLED_IN relationships, the mapping above allows mapping those relationships into `Enrollment` objects.

## 4. Creating Reactive Repositories

Reactive repositories extend `ReactiveNeo4jRepository`. CRUD operations return publishers rather than synchronous results:

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface StudentRepository
        extends ReactiveNeo4jRepository<Student, String> {
}
```

```java
import org.springframework.data.neo4j.repository.ReactiveNeo4jRepository;

public interface CourseRepository
        extends ReactiveNeo4jRepository<Course, String> {
}
```

Commonly used return types:

| Type | Purpose |
|---|---|
| `Mono<Student>` | Find at most one student |
| `Mono<Course>` | Find at most one course |
| `Mono<Boolean>` | Evaluate a condition |
| `Mono<Long>` | Count or return a numeric value |
| `Flux<Student>` | Emit multiple students |
| `Flux<Course>` | Emit multiple courses |

Do not call `block()` to retrieve entities from a repository. Chain publishers with `map`, `flatMap`, `switchIfEmpty`, `zip`, or other operators matching the business sequence.

## 5. Configuring ReactiveNeo4jTransactionManager

This is a critical configuration step. Spring Boot can auto-configure reactive repositories and templates when Reactor is present, but it does not automatically create a `ReactiveTransactionManager` for reactive Neo4j applications. Declare the `ReactiveNeo4jTransactionManager` bean:

```java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.ReactiveDatabaseSelectionProvider;
import org.springframework.data.neo4j.core.transaction.ReactiveNeo4jTransactionManager;

@Configuration(proxyBeanMethods = false)
public class ReactiveNeo4jConfiguration {

    @Bean
    ReactiveNeo4jTransactionManager reactiveTransactionManager(
            Driver driver,
            ReactiveDatabaseSelectionProvider databaseSelectionProvider) {

        return new ReactiveNeo4jTransactionManager(
                driver,
                databaseSelectionProvider);
    }
}
```

Spring Boot provides `Driver` and `ReactiveDatabaseSelectionProvider` in standard configuration. The transaction manager uses that driver to open reactive transactions against the selected database.

In the following examples, the annotation explicitly specifies `transactionManager = "reactiveTransactionManager"` to avoid confusion with an imperative transaction manager if an application uses both access styles.

If configuring Spring Data Neo4j outside Spring Boot, enable reactive repository scanning and register the corresponding transaction manager manually. Do not instantiate a separate `Driver` in services; share the single `Driver` bean used by SDN, the client, and the transaction manager.

## 6. Creating ReactiveNeo4jClient and Result DTOs

`ReactiveNeo4jClient` is appropriate when repository methods cannot express a Cypher query or when custom record mapping is needed. The client integrates with Spring's transaction manager: queries invoked within the same Reactor context participate in the open transaction.

Declare DTOs:

```java
import java.time.ZonedDateTime;

public record EnrollmentWriteResult(
        String outcome,
        long enrolledCount) {
}

public record CourseSummary(
        String courseId,
        String title,
        int capacity,
        long activeEnrollments,
        long availableSeats) {
}

public record EnrollmentReceipt(
        String enrollmentId,
        String studentId,
        String courseId,
        ZonedDateTime enrolledAt,
        long enrolledCount) {
}

public record EnrollmentResult(
        EnrollmentReceipt enrollment,
        CourseSummary course) {
}
```

The client is injected into the service:

```java
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;

public EnrollmentService(
        StudentRepository studentRepository,
        CourseRepository courseRepository,
        ReactiveNeo4jClient neo4jClient) {
    this.studentRepository = studentRepository;
    this.courseRepository = courseRepository;
    this.neo4jClient = neo4jClient;
}
```

When mapping records to DTOs, use `fetchAs(...).mappedBy(...)`. The publisher executes the query only when subscribed to.

## 7. Reading Course Information via a Reactive Pipeline

The read flow consists of two operations:

1. Use `CourseRepository` to fetch course metadata.
2. Use `ReactiveNeo4jClient` to count `ENROLLED_IN` relationships with `ACTIVE` status.

```java
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Transactional(
        transactionManager = "reactiveTransactionManager",
        readOnly = true)
public Mono<CourseSummary> getCourseSummary(String courseId) {

    return courseRepository.findById(courseId)
            .switchIfEmpty(Mono.error(
                    new CourseNotFoundException(courseId)))
            .flatMap(course -> neo4jClient.query("""
                    MATCH (c:Course {courseId: $courseId})
                    OPTIONAL MATCH
                        (:Student)-[e:ENROLLED_IN {status: 'ACTIVE'}]->(c)
                    RETURN count(e) AS activeEnrollments
                    """)
                    .bind(courseId).to("courseId")
                    .fetchAs(Long.class)
                    .mappedBy((typeSystem, record) ->
                            record.get("activeEnrollments").asLong())
                    .one()
                    .map(active -> new CourseSummary(
                            course.getCourseId(),
                            course.getTitle(),
                            course.getCapacity(),
                            active,
                            Math.max(0, course.getCapacity() - active))));
}
```

`OPTIONAL MATCH` ensures the query still returns a row with `count(e) = 0` when no students are enrolled yet. `readOnly = true` marks this as a read-only flow; do not use this transaction to create or update relationships.

This is a reactive transaction spanning multiple reads. If you do not need to group multiple queries into one transaction, you can omit the annotation and let each operation use SDN's default transaction.

## 8. Writing Enrollments and Protecting Capacity Under Concurrent Requests

Reading `enrolledCount`, comparing it against `capacity`, and then saving the relationship is not safe under concurrent requests. Two transactions could both read the last remaining seat and both decide to allow enrollment.

In Neo4j, transactions use read-committed isolation by default. With `SET c.enrolledCount = coalesce(c.enrolledCount, 0) + 1`, the right-hand side reads the very property being updated. Neo4j acquires a write lock on the Course node before reading that value. Requests updating the same Course concurrently are thus serialized at that node.

The Cypher statement below:

1. Matches Student and Course.
2. Increments `enrolledCount`, thereby acquiring a write lock on Course.
3. Checks whether the counter exceeds capacity.
4. Checks whether the student already has an `ACTIVE` enrollment.
5. Creates the relationship only when `outcome` is `CREATED`.
6. Returns the outcome and updated count.

```cypher
MATCH (s:Student {studentId: $studentId})
MATCH (c:Course {courseId: $courseId})
SET c.enrolledCount = coalesce(c.enrolledCount, 0) + 1
SET c.version = coalesce(c.version, 0) + 1
SET s.version = coalesce(s.version, 0) + 1
WITH s, c,
     CASE
         WHEN c.enrolledCount > c.capacity
             THEN 'CAPACITY_REACHED'
         WHEN EXISTS {
             MATCH (s)-[existing:ENROLLED_IN]->(c)
             WHERE existing.status = 'ACTIVE'
         }
             THEN 'ALREADY_ENROLLED'
         ELSE 'CREATED'
     END AS outcome
FOREACH (_ IN CASE WHEN outcome = 'CREATED' THEN [1] ELSE [] END |
    CREATE (s)-[:ENROLLED_IN {
        enrollmentId: $enrollmentId,
        enrolledAt: $enrolledAt,
        status: 'ACTIVE'
    }]->(c)
)
RETURN outcome, c.enrolledCount AS enrolledCount;
```

If the result is `CAPACITY_REACHED` or `ALREADY_ENROLLED`, the query temporarily incremented the counter inside the transaction without creating a relationship. The service emits a domain error; Spring rolls back the transaction and restores the counter to its previous value.

Never swallow the error and return a success response inside the same transaction. Turning the error into a normal value could commit the incremented counter without a matching relationship.

### Method Executing the Write Statement

```java
private Mono<EnrollmentWriteResult> reserveSeat(
        String studentId,
        String courseId,
        String enrollmentId,
        ZonedDateTime enrolledAt) {

    return neo4jClient.query("""
            MATCH (s:Student {studentId: $studentId})
            MATCH (c:Course {courseId: $courseId})
            SET c.enrolledCount = coalesce(c.enrolledCount, 0) + 1,
                c.version = coalesce(c.version, 0) + 1,
                s.version = coalesce(s.version, 0) + 1
            WITH s, c,
                 CASE
                     WHEN c.enrolledCount > c.capacity
                         THEN 'CAPACITY_REACHED'
                     WHEN EXISTS {
                         MATCH (s)-[existing:ENROLLED_IN]->(c)
                         WHERE existing.status = 'ACTIVE'
                     }
                         THEN 'ALREADY_ENROLLED'
                     ELSE 'CREATED'
                 END AS outcome
            FOREACH (_ IN CASE WHEN outcome = 'CREATED' THEN [1] ELSE [] END |
                CREATE (s)-[:ENROLLED_IN {
                    enrollmentId: $enrollmentId,
                    enrolledAt: $enrolledAt,
                    status: 'ACTIVE'
                }]->(c)
            )
            RETURN outcome, c.enrolledCount AS enrolledCount
            """)
            .bind(studentId).to("studentId")
            .bind(courseId).to("courseId")
            .bind(enrollmentId).to("enrollmentId")
            .bind(enrolledAt).to("enrolledAt")
            .fetchAs(EnrollmentWriteResult.class)
            .mappedBy((typeSystem, record) ->
                    new EnrollmentWriteResult(
                            record.get("outcome").asString(),
                            record.get("enrolledCount").asLong()))
            .one();
}
```

`ZonedDateTime` is converted by the Neo4j Java Driver into a Cypher temporal value. Parameters are bound by name—never concatenate user input into Cypher strings.

Both `Student` and `Course` have `@Version`, but custom Cypher bypasses SDN's entity mapper. Therefore, the write query increments the `version` property explicitly on both nodes. Any `Student`/`Course` objects loaded before running this query hold stale versions and relationship state; do not save those objects afterward. If subsequent persistence operations need the aggregate, reload it to obtain the new version and graph state.

### Reading the Summary Within the Same Transaction

After creating the relationship, reuse the read query from the previous section. Because this operation still runs inside the same reactive transaction, it sees the newly written changes without waiting for commit or replication to another cluster member.

```java
private Mono<CourseSummary> readSummaryWithinTransaction(Course course) {

    return neo4jClient.query("""
            MATCH (c:Course {courseId: $courseId})
            OPTIONAL MATCH
                (:Student)-[e:ENROLLED_IN {status: 'ACTIVE'}]->(c)
            RETURN count(e) AS activeEnrollments
            """)
            .bind(course.getCourseId()).to("courseId")
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) ->
                    record.get("activeEnrollments").asLong())
            .one()
            .map(active -> new CourseSummary(
                    course.getCourseId(),
                    course.getTitle(),
                    course.getCapacity(),
                    active,
                    Math.max(0, course.getCapacity() - active)));
}
```

## 9. Combining the Full Enrollment Flow into One Service Method

This is the centerpiece of the capstone. The method returns `Mono<EnrollmentResult>` and is marked transactional. All reads, relationship creation, and summary re-read reside in the same pipeline.

```java
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import reactor.core.publisher.Mono;

@Service
public class EnrollmentService {

    private final StudentRepository studentRepository;
    private final CourseRepository courseRepository;
    private final ReactiveNeo4jClient neo4jClient;

    public EnrollmentService(
            StudentRepository studentRepository,
            CourseRepository courseRepository,
            ReactiveNeo4jClient neo4jClient) {
        this.studentRepository = studentRepository;
        this.courseRepository = courseRepository;
        this.neo4jClient = neo4jClient;
    }

    @Transactional(transactionManager = "reactiveTransactionManager")
    public Mono<EnrollmentResult> enrollAndRead(
            String studentId,
            String courseId) {

        return Mono.defer(() -> {
            String enrollmentId = UUID.randomUUID().toString();
            ZonedDateTime enrolledAt =
                    ZonedDateTime.now(ZoneOffset.UTC);

            return studentRepository.findById(studentId)
                    .switchIfEmpty(Mono.error(
                            new StudentNotFoundException(studentId)))
                    .flatMap(student ->
                            courseRepository.findById(courseId)
                                    .switchIfEmpty(Mono.error(
                                            new CourseNotFoundException(courseId)))
                                    .flatMap(course ->
                                            reserveSeat(
                                                    studentId,
                                                    courseId,
                                                    enrollmentId,
                                                    enrolledAt)
                                                    .switchIfEmpty(Mono.error(
                                                            new EnrollmentWriteException(
                                                                    "Student or Course not found during write")))
                                                    .flatMap(writeResult ->
                                                            toEnrollmentResult(
                                                                    student,
                                                                    course,
                                                                    enrollmentId,
                                                                    enrolledAt,
                                                                    writeResult))));
        });
    }

    private Mono<EnrollmentResult> toEnrollmentResult(
            Student student,
            Course course,
            String enrollmentId,
            ZonedDateTime enrolledAt,
            EnrollmentWriteResult writeResult) {

        if ("ALREADY_ENROLLED".equals(writeResult.outcome())) {
            return Mono.error(
                    new AlreadyEnrolledException(student.getStudentId(), course.getCourseId()));
        }

        if ("CAPACITY_REACHED".equals(writeResult.outcome())) {
            return Mono.error(new CourseFullException(course.getCourseId()));
        }

        if (!"CREATED".equals(writeResult.outcome())) {
            return Mono.error(new EnrollmentWriteException(
                    "Unsupported outcome: " + writeResult.outcome()));
        }

        EnrollmentReceipt receipt = new EnrollmentReceipt(
                enrollmentId,
                student.getStudentId(),
                course.getCourseId(),
                enrolledAt,
                writeResult.enrolledCount());

        return readSummaryWithinTransaction(course)
                .map(summary -> new EnrollmentResult(receipt, summary));
    }

    // Place reserveSeat(...) and readSummaryWithinTransaction(...)
    // from the previous two sections inside the same service class.
}
```

Domain exceptions such as `StudentNotFoundException`, `CourseNotFoundException`, `AlreadyEnrolledException`, `CourseFullException`, and `EnrollmentWriteException` should extend `RuntimeException`. By default, Spring rolls back a reactive transaction when the publisher terminates with a runtime exception or error.

Example definitions of the exceptions used in tests:

```java
public class CourseFullException extends RuntimeException {
    public CourseFullException(String courseId) {
        super("Course is full: " + courseId);
    }
}

public class AlreadyEnrolledException extends RuntimeException {
    public AlreadyEnrolledException(String studentId, String courseId) {
        super("Student " + studentId + " is already enrolled in " + courseId);
    }
}

public class StudentNotFoundException extends RuntimeException {
    public StudentNotFoundException(String studentId) {
        super("Student not found: " + studentId);
    }
}

public class CourseNotFoundException extends RuntimeException {
    public CourseNotFoundException(String courseId) {
        super("Course not found: " + courseId);
    }
}

public class EnrollmentWriteException extends RuntimeException {
    public EnrollmentWriteException(String message) {
        super(message);
    }
}
```

In a real project, place each public exception class in its own Java file or use nested classes per package conventions.

`Mono.defer` generates the enrollment ID and timestamp at subscription time. That keeps generated values scoped to each publisher execution rather than creating them eagerly before the pipeline runs.

### What Makes This Method a Single Transaction?

`@Transactional` is applied by Spring via a proxy. When a method returns `Mono`, the transaction interceptor uses `ReactiveTransactionManager`. The transaction starts when the pipeline is subscribed to and lives in the Reactor Context until the pipeline completes or errors.

In the pipeline above:

1. `findById(studentId)` loads the Student.
2. `findById(courseId)` loads the Course.
3. `reserveSeat(...)` increments the counter and creates the relationship.
4. `readSummaryWithinTransaction(...)` re-reads the graph.
5. When the pipeline completes, Spring commits the transaction.
6. If any step emits an error, Spring rolls back the transaction.

Do not break steps apart with a separate `subscribe()` call. Calling `subscribe()` inside a service can execute that branch outside the proxy-managed transaction and leave the service without control over its outcome.

## 10. Exposing the Reactive Flow via WebFlux

The controller simply translates the request into a service call and returns the publisher to WebFlux:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/courses")
public class EnrollmentController {

    private final EnrollmentService enrollmentService;

    public EnrollmentController(EnrollmentService enrollmentService) {
        this.enrollmentService = enrollmentService;
    }

    @PostMapping("/{courseId}/students/{studentId}")
    public Mono<ResponseEntity<EnrollmentResult>> enroll(
            @PathVariable String courseId,
            @PathVariable String studentId) {

        return enrollmentService.enrollAndRead(studentId, courseId)
                .map(result -> ResponseEntity
                        .status(HttpStatus.CREATED)
                        .body(result));
    }
}
```

WebFlux subscribes to the publisher and writes the response once the result is ready. The controller does not spawn threads or wait synchronously.

In a real application, map domain exceptions to clear HTTP statuses—for example, Student/Course not found to 404, duplicate enrollment to 409, and course full to 409 or 422 per API conventions.

## 11. Testing with StepVerifier and Neo4j Testcontainers

Integration tests need a real Neo4j instance because the goal is verifying Cypher, relationships, transactions, and rollbacks. The example below uses Spring Boot 4.x, Testcontainers 2.x, `@ServiceConnection`, and `Neo4jContainer` from `org.testcontainers.neo4j`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.data.neo4j.core.ReactiveNeo4jClient;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@SpringBootTest
class EnrollmentServiceIT {

    @Container
    @ServiceConnection
    static final Neo4jContainer<?> neo4j =
            new Neo4jContainer<>("neo4j:5");

    @Autowired
    StudentRepository studentRepository;

    @Autowired
    CourseRepository courseRepository;

    @Autowired
    EnrollmentService enrollmentService;

    @Autowired
    ReactiveNeo4jClient neo4jClient;

    private void seed() {
        StepVerifier.create(
                neo4jClient.query("MATCH (n) DETACH DELETE n").run()
                        .then(studentRepository.save(
                                new Student("student-1", "An")))
                        .then(studentRepository.save(
                                new Student("student-2", "Binh")))
                        .then(courseRepository.save(
                                new Course("course-1", "Graph Data", 1))))
                .expectNextCount(1)
                .verifyComplete();
    }

    @Test
    void enrollsAndReadsBackInsideOneReactiveFlow() {
        seed();

        StepVerifier.create(
                enrollmentService.enrollAndRead("student-1", "course-1"))
                .assertNext(result -> {
                    assertThat(result.enrollment().enrollmentId())
                            .isNotBlank();
                    assertThat(result.course().activeEnrollments())
                            .isEqualTo(1);
                    assertThat(result.course().availableSeats())
                            .isZero();
                })
                .verifyComplete();
    }

    @Test
    void rollsBackCounterWhenCourseIsFull() {
        seed();

        StepVerifier.create(
                enrollmentService.enrollAndRead("student-1", "course-1"))
                .expectNextCount(1)
                .verifyComplete();

        StepVerifier.create(
                enrollmentService.enrollAndRead("student-2", "course-1"))
                .expectError(CourseFullException.class)
                .verify();

        StepVerifier.create(courseRepository.findById("course-1"))
                .assertNext(course ->
                        assertThat(course.getEnrolledCount()).isEqualTo(1))
                .verifyComplete();

        StepVerifier.create(countActiveEnrollments("course-1"))
                .expectNext(1L)
                .verifyComplete();
    }

    private Mono<Long> countActiveEnrollments(String courseId) {
        return neo4jClient.query("""
                MATCH (c:Course {courseId: $courseId})
                OPTIONAL MATCH
                    (:Student)-[e:ENROLLED_IN {status: 'ACTIVE'}]->(c)
                RETURN count(e) AS total
                """)
                .bind(courseId).to("courseId")
                .fetchAs(Long.class)
                .mappedBy((typeSystem, record) ->
                        record.get("total").asLong())
                .one();
    }
}
```

Testcontainers 2.x uses `org.testcontainers.neo4j.Neo4jContainer`. With Spring Boot 3.x paired with Testcontainers 1.x, `Neo4jContainer` lives in `org.testcontainers.containers`. Match imports to the major version managed by your project's Spring Boot BOM. `@ServiceConnection` requires the `spring-boot-testcontainers` dependency.

In the test above:

- `StepVerifier` subscribes to the publisher and asserts `onNext`, `onComplete`, or `onError` signals.
- The first test confirms the relationship is created and the end-of-transaction read sees the newly written data.
- The second test confirms the second enrollment is rejected; both the counter and relationship count remain unchanged after rollback.

The `seed` helper uses `StepVerifier` to drive publishers in tests. That is a test boundary; production services and controllers still never call `block()`.

## 12. Testing Duplicate Enrollments and Rollback

Add another test verifying that the same student cannot enroll in the same course twice:

```java
@Test
void rollsBackCounterWhenStudentAlreadyEnrolled() {
    seed();

    StepVerifier.create(
            enrollmentService.enrollAndRead("student-1", "course-1"))
            .expectNextCount(1)
            .verifyComplete();

    StepVerifier.create(
            enrollmentService.enrollAndRead("student-1", "course-1"))
            .expectError(AlreadyEnrolledException.class)
            .verify();

    StepVerifier.create(courseRepository.findById("course-1"))
            .assertNext(course ->
                    assertThat(course.getEnrolledCount()).isEqualTo(1))
            .verifyComplete();

    StepVerifier.create(countActiveEnrollments("course-1"))
            .expectNext(1L)
            .verifyComplete();
}
```

When the query returns `ALREADY_ENROLLED`, the service translates that outcome into `Mono.error`. The reactive transaction manager catches the error signal and rolls back the `enrolledCount` increment performed at the start of the Cypher query. The test checks both the counter and the relationships to catch any divergence.

## 13. Simulating Multiple Concurrent Requests

When a course has only one seat left, multiple students may submit requests nearly simultaneously. You can simulate this with `Flux`:

```java
Flux<EnrollmentResult> attempts = Flux.range(1, 10)
        .flatMap(index -> enrollmentService
                .enrollAndRead("student-" + index, "course-1")
                .onErrorResume(CourseFullException.class, error -> Mono.empty()),
                10);
```

The snippet above illustrates issuing 10 concurrent requests and ignoring rejections caused by full capacity. In a real test, seed all 10 Students, set an appropriate capacity, and assert:

- Active enrollments do not exceed `capacity`.
- `enrolledCount` equals the number of `ACTIVE` relationships.
- Each Student has at most one `ACTIVE` relationship to that Course.
- Exactly as many requests succeed as there were initially available seats.

These transactions are independent subscriptions, each opening its own transaction. `SET c.enrolledCount = coalesce(c.enrolledCount, 0) + 1` creates a serialization point on the Course node. While one transaction holds the write lock, other transactions needing to update the same node must wait.

Lock contention can increase latency when a Course is hot. Under high traffic, measure lock wait times, timeouts, and deadlocks; consider partitioning limited resources or using a dedicated reservation model.

## 14. Key Principles for Designing Reactive Transactions

### Publishers Must Be Chained in the Same Pipeline

Correct:

```java
return studentRepository.findById(studentId)
        .flatMap(student ->
                courseRepository.findById(courseId)
                        .flatMap(course -> reserveSeat(...)));
```

Avoid:

```java
studentRepository.findById(studentId).subscribe();
return courseRepository.findById(courseId);
```

The standalone `subscribe()` fires off an independent execution. The service's transaction cannot wrap or guarantee atomicity across that detached call.

### Never Block the Event Loop

Do not use `block()`, `blockFirst()`, or `blockLast()` inside WebFlux services. Do not call synchronous, long-running HTTP/JDBC APIs on the event loop. If a library exposes only blocking APIs, isolate it with a deliberately designed integration and dedicated scheduler.

### Reactor Context Instead of ThreadLocal

Reactive transactions live in the Reactor Context, not bound to a fixed thread. A pipeline can hop threads while retaining its transaction as long as operators remain within the same context. Never use `ThreadLocal` to pass transactions or bookmarks across operators.

### Transaction Boundaries Must Go Through Spring Proxies

`@Transactional` operates via proxies. Calling a transactional method from another method in the same instance (self-invocation) bypasses the proxy and opens no new transaction. Place transaction boundaries on public service methods invoked from other beans, or use `TransactionalOperator` when wrapping a specific pipeline segment.

### Do Not Run Dependent Queries in Parallel Inside the Same Transaction

Order-dependent read/write steps should be sequenced with `flatMap` or `then`. Do not use `Mono.when` or `zip` to dispatch multiple concurrent writes inside a single transaction/session unless verified to be supported by the driver and use case. Here, loading Student, loading Course, writing the enrollment, and reading the summary require a clear sequential order.

### Handle Errors in the Right Place

- Use `switchIfEmpty(Mono.error(...))` for missing entities.
- Use `Mono.error(...)` for business violations requiring rollback.
- You may use `onErrorMap` to translate technical errors into domain exceptions, preserving the error signal.
- Never use `onErrorResume(error -> Mono.just(defaultValue))` inside a transaction if prior writes must roll back.

If an error must be converted into a normal response, do so after the transaction has rolled back or mark the transaction rollback-only via the appropriate mechanism.

## 15. Using TransactionalOperator for Programmatic Transaction Boundaries

Beyond `@Transactional`, Spring provides `TransactionalOperator` for reactive flows. This is useful when transaction boundaries are built dynamically or do not fit AOP proxies:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.reactive.TransactionalOperator;
import reactor.core.publisher.Mono;

@Component
public class EnrollmentWorkflow {

    private final TransactionalOperator transactionalOperator;
    private final EnrollmentService enrollmentService;

    public EnrollmentWorkflow(
            TransactionalOperator transactionalOperator,
            EnrollmentService enrollmentService) {
        this.transactionalOperator = transactionalOperator;
        this.enrollmentService = enrollmentService;
    }

    public Mono<EnrollmentResult> run(String studentId, String courseId) {
        return Mono.defer(() ->
                enrollmentService.enrollAndRead(studentId, courseId))
                .as(transactionalOperator::transactional);
    }
}
```

In this example, `EnrollmentService.enrollAndRead` already carries `@Transactional`; in a real app, do not wrap the same method twice with `TransactionalOperator`. The snippet merely demonstrates the API. Pick a single owner for the transaction boundary to avoid unnecessary nested transactions.

If moving the transaction boundary entirely to `TransactionalOperator`, remove the annotation from the target method and inject an operator backed by the right `ReactiveNeo4jTransactionManager`:

```java
TransactionalOperator operator =
        TransactionalOperator.create(reactiveNeo4jTransactionManager);

return workflow.as(operator::transactional);
```

## 16. Ensuring Consistency Between Counter and Relationships

`Course.enrolledCount` is derived data reflecting the number of `ACTIVE` relationships. The counter keeps capacity checks simple and provides a single property to serialize concurrent requests. However, the counter stays trustworthy only if every write path preserves the invariant:

```text
Course.enrolledCount
    = count of ENROLLED_IN relationships with status = ACTIVE
```

When cancelling an enrollment, perform these steps in one transaction:

1. Acquire a write lock on Course via an update with a direct dependency on the property.
2. Locate the matching `ACTIVE` relationship between Student and Course.
3. Transition `status` to `CANCELLED` or delete the relationship according to business policy.
4. Decrement `enrolledCount` exactly once only if the `ACTIVE` relationship actually existed.
5. Read back the summary before committing.

Never decrement the counter if no `ACTIVE` relationship was found. If a cancel request is retried, the operation must be idempotent so the counter never goes negative or drops below the real relationship count.

Schedule periodic verification comparing `enrolledCount` with the count of `ACTIVE` relationships. If drift is detected from legacy data or external writes, run an audited reconciliation process.

## 17. Bookmarks and Read-Your-Writes

In `enrollAndRead`, the summary read query runs after the write query within the same Spring reactive transaction. Because both operations share the same transaction, the read query sees the newly created relationship immediately without waiting for commit or cluster replication.

After the transaction commits, SDN and the Neo4j Driver manage causal bookmarks for subsequent transactions. If a separate read request hits another instance and must observe the just-written data, that is a new causal flow; ensure bookmarks are propagated appropriately when cross-instance read-your-writes is required.

Do not manage bookmarks manually for ordinary flows. SDN integrates bookmark management into the transaction manager; explicit configuration is needed only when capturing or seeding bookmarks across session or process boundaries.

## 18. Common Pitfalls in the Capstone

| Symptom | Cause | Fix |
|---|---|---|
| Reactive repositories exist yet `@Transactional` does not roll back | Missing `ReactiveNeo4jTransactionManager` bean | Register the reactive transaction manager bean |
| Transaction wraps only one query | Operations were subscribed to separately | Chain all publishers inside one pipeline |
| `@Transactional` has no effect when called from the same class | Self-invocation bypasses proxy | Call through a bean proxy or use `TransactionalOperator` |
| Using `PlatformTransactionManager` for `Mono` | Picked imperative transaction manager by mistake | Use `ReactiveTransactionManager` |
| Calling `block()` slows down WebFlux | Blocks event loop threads | Return publishers end-to-end across controllers and services |
| Two requests both claim the last seat | Reading capacity and writing in unlocked steps | Use write-locking property update and check within one transaction |
| `enrolledCount` increments despite rejected enrollment | Error swallowed into a success value | Emit a runtime error so the transaction rolls back |
| Counter drifts from relationship count | Write/cancel path bypassed the counter | Enforce the invariant in all commands and add reconciliation |
| Newly created relationship is invisible to read | Read query ran in a separate transaction or outside pipeline | Ensure client participates in the same Reactor Context |
| Duplicate enrollment | Checked only before transaction, not inside write command | Verify `ACTIVE` relationship inside the same transaction |
| Tests only mock repositories | Cypher, locking, and real rollbacks remain unverified | Use Neo4j Testcontainers and `StepVerifier` |
| `Flux` returns huge payloads | Unbounded result set | Use pagination, limits, and backpressure |

## 19. Lab Completion Checklist

1. Student and Course have appropriate `@Node`, `@Id`, and `@Version`.
2. ENROLLED_IN relationship has `@RelationshipProperties`, `@RelationshipId`, and `@TargetNode`.
3. Repositories extend `ReactiveNeo4jRepository`.
4. Spring context includes `ReactiveNeo4jTransactionManager`.
5. Service methods return `Mono` or `Flux` and reference the reactive transaction manager.
6. All read–write–re-read operations reside in the same pipeline.
7. Cypher verifies duplicates and capacity within the same transaction.
8. Counter update acquires a write lock on Course to serialize competing requests.
9. Business errors are emitted as error signals to trigger rollback.
10. Controller returns publishers to WebFlux without blocking.
11. `StepVerifier` tests cover success, duplicate enrollment, and full capacity.
12. Integration tests verify the counter and relationship count always match.
13. Simulated concurrent requests and measured lock contention.

## 20. Extensions

After finishing the core flow, you can extend it in the following directions:

- Add cancellation and guarantee the counter decrements exactly once.
- Add a `WAITLISTED` status when the course is full.
- Emit post-commit events to send emails or notifications. Never send notifications before the transaction commits successfully.
- Use an outbox node/relationship to reliably publish events after commit.
- Add pagination for students enrolled in a course using `Flux` or an appropriate pageable repository method.
- Add optimistic locking for Student/Course profile updates via entity save.
- Add bounded retries for transient failures; never retry domain errors like `CourseFullException`.
- Add tracing and metrics to measure latency of each pipeline stage.

## 21. Self-Check Questions

1. Why do reactive repositories return `Mono` or `Flux` instead of entities directly?
2. Does Spring Boot auto-configure `ReactiveNeo4jTransactionManager` when Reactor is present?
3. Is a reactive transaction stored in `ThreadLocal` or Reactor Context?
4. Why must all database operations in a transaction remain in the same reactive pipeline?
5. What happens if you call `subscribe()` inside a service?
6. How must `@Transactional` be invoked through a Spring proxy?
7. How does `ReactiveNeo4jClient` join the active transaction?
8. Why can reading capacity and writing a relationship in two separate transactions exceed capacity?
9. How does `SET c.enrolledCount = c.enrolledCount + 1` serialize concurrent updates?
10. Why must business errors be emitted as error signals to roll back the counter?
11. Which reactive signals does `StepVerifier` assert?
12. Why must tests verify both relationship count and counter after a rollback?

Upon completing this capstone, you can build a fully reactive Neo4j read–write use case using repositories for entity operations, `ReactiveNeo4jClient` for custom Cypher, and a single reactive transaction covering business validation, graph mutation, and re-reading results. This provides a solid foundation for implementing more complex reactive workflows while preserving data atomicity and consistency.

## References

- [Spring Boot — Working with NoSQL Technologies / Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Spring Data Neo4j — FAQ and reactive configuration](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — ReactiveNeo4jTransactionManager](https://docs.spring.io/spring-data/data-neo4j/reference/api/java/org/springframework/data/neo4j/core/transaction/ReactiveNeo4jTransactionManager.html)
- [Spring Data Neo4j API — ReactiveNeo4jClient](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/ReactiveNeo4jClient.html)
- [Spring Data Neo4j API — ReactiveNeo4jRepository](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/ReactiveNeo4jRepository.html)
- [Spring Framework — Declarative Transaction Implementation](https://docs.spring.io/spring/reference/7.0/data-access/transaction/declarative/tx-decl-explained.html)
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Neo4j Java Driver — Reactive Streams](https://neo4j.com/docs/java-manual/current/reactive/)
- [Neo4j Operations Manual — Concurrent Data Access and Locks](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/)
