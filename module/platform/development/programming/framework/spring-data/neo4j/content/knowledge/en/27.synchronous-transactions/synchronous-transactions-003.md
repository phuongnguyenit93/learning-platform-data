# Placing @Transactional at the Service Layer

A business operation in a Spring Data Neo4j application typically consists of multiple data operations: reading related nodes, checking conditions, creating new nodes, connecting relationships, and recording history. If each operation runs in its own separate transaction, the application can leave the graph in an inconsistent, partial state when a later step fails.

Placing `@Transactional` at the service layer defines the boundary of a complete business operation. Repositories, `Neo4jTemplate`, and `Neo4jClient` called within that method can join the same Spring transaction, provided they use the same Neo4j transaction manager configuration. As a result, all changes within the scope of the business operation are committed together or rolled back together.

## 1. Why Should Transactions Reside at the Service Layer?

A repository typically represents operations on a single aggregate or entity type. A real-world business operation may need to coordinate multiple repositories and multiple types of operations.

For example, enrolling a student in a course requires:

1. Reading `Student` and `Course`.
2. Checking that the student and course exist.
3. Checking that the course is currently open for enrollment.
4. Creating an `Enrollment` node connected to the student and course.
5. Creating an `EnrollmentAudit` history node recording the enrollment event.

If step 4 succeeds but step 5 fails, enrollment data may exist without the corresponding audit history. This is an undesirable business state.

When the transaction is placed at the service, all of the operations above belong to one unit of work. The service is where the application knows which business steps must succeed together, so it is usually the appropriate place to define the transaction boundary.

Repositories can still declare transactions for individual operations. However, a transaction on the service clearly expresses the boundary of a multi-step business workflow, rather than letting each repository call decide when to commit on its own.

## 2. How Does Spring Data Neo4j Participate in Transactions?

Spring Data Neo4j integrates transactions with Spring through `Neo4jTransactionManager`. In a Spring Boot application using the starter and standard Driver configuration, the transaction manager is typically auto-configured. If you configure Neo4j infrastructure manually, you must register a transaction manager that uses the same `Driver` and database selection as the SDN beans.

When a service method annotated with `@Transactional` is invoked through a Spring proxy:

1. The transaction interceptor asks the transaction manager to start or join a transaction.
2. `Neo4jTransactionManager` opens a Neo4j transaction and binds the session/transaction resource to the current context.
3. Repositories, `Neo4jTemplate`, and `Neo4jClient` use the managed transaction resource.
4. When the method completes normally, Spring requests a commit.
5. When an exception triggers a rollback, Spring requests a transaction rollback.

Operations must use the same transaction manager to participate in the same transaction. Do not manually open an independent session and transaction using the Neo4j Java Driver and assume it automatically joins the Spring-managed transaction.

## 3. Course Enrollment Model Example

Suppose the graph has `Student`, `Course`, `Enrollment`, and `EnrollmentAudit` nodes:

```text
(Enrollment)-[:FOR_STUDENT]->(Student)
(Enrollment)-[:FOR_COURSE]->(Course)
(EnrollmentAudit)-[:ABOUT]->(Enrollment)
```

`Enrollment` is the business node representing the registration. `EnrollmentAudit` stores the audit trail of creating the enrollment. Both nodes can be saved in the same transaction.

Abbreviated entity examples:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("Enrollment")
public class Enrollment {

    @Id
    private String enrollmentId;

    private String status;
    private ZonedDateTime registeredAt;

    @Relationship(type = "FOR_STUDENT", direction = Relationship.Direction.OUTGOING)
    private Student student;

    @Relationship(type = "FOR_COURSE", direction = Relationship.Direction.OUTGOING)
    private Course course;

    // Constructor, getters and domain methods
}
```

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("EnrollmentAudit")
public class EnrollmentAudit {

    @Id
    private String auditId;

    private String action;
    private ZonedDateTime occurredAt;

    @Relationship(type = "ABOUT", direction = Relationship.Direction.OUTGOING)
    private Enrollment enrollment;

    // Constructor and getters
}
```

`Student` and `Course` are separately mapped entities. For example, `Course` has an `isEnrollmentOpen()` method to check whether enrollment is open.

## 4. Placing @Transactional on a Service Method

The service executes the entire business workflow inside a single transaction:

```java
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.UUID;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EnrollmentService {

    private final StudentRepository studentRepository;
    private final CourseRepository courseRepository;
    private final EnrollmentRepository enrollmentRepository;
    private final EnrollmentAuditRepository auditRepository;

    public EnrollmentService(
            StudentRepository studentRepository,
            CourseRepository courseRepository,
            EnrollmentRepository enrollmentRepository,
            EnrollmentAuditRepository auditRepository) {
        this.studentRepository = studentRepository;
        this.courseRepository = courseRepository;
        this.enrollmentRepository = enrollmentRepository;
        this.auditRepository = auditRepository;
    }

    @Transactional
    public Enrollment register(String studentId, String courseCode) {
        Student student = studentRepository.findById(studentId)
            .orElseThrow(() -> new IllegalArgumentException("Student not found"));

        Course course = courseRepository.findById(courseCode)
            .orElseThrow(() -> new IllegalArgumentException("Course not found"));

        if (!course.isEnrollmentOpen()) {
            throw new IllegalStateException("Course is not open for enrollment");
        }

        ZonedDateTime now = ZonedDateTime.now(ZoneOffset.UTC);
        Enrollment enrollment = new Enrollment(
            UUID.randomUUID().toString(),
            "REGISTERED",
            now,
            student,
            course
        );

        Enrollment saved = enrollmentRepository.save(enrollment);

        EnrollmentAudit audit = new EnrollmentAudit(
            UUID.randomUUID().toString(),
            "ENROLLMENT_CREATED",
            now,
            saved
        );
        auditRepository.save(audit);

        return saved;
    }
}
```

`@Transactional` wraps the `register` call. Both `save` calls and the preceding read operations participate in the current transaction. If `auditRepository.save(audit)` throws a runtime exception and the exception escapes the method, the transaction rolls back; the newly created `Enrollment` node is not committed individually either.

If `@Transactional` is omitted from the service, repository methods can still create their own transactions for each individual call. In that case, saving `Enrollment` can commit before saving the audit starts. If saving the audit fails, the enrollment may still exist. This is why the transaction boundary for a multi-step business workflow should be placed on the service.

## 5. Calling Repository, Neo4jTemplate, and Neo4jClient in the Same Transaction

A service can coordinate multiple SDN APIs within the same method:

```java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.data.neo4j.core.Neo4jTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseAdministrationService {

    private final CourseRepository courseRepository;
    private final Neo4jTemplate neo4jTemplate;
    private final Neo4jClient neo4jClient;

    public CourseAdministrationService(
            CourseRepository courseRepository,
            Neo4jTemplate neo4jTemplate,
            Neo4jClient neo4jClient) {
        this.courseRepository = courseRepository;
        this.neo4jTemplate = neo4jTemplate;
        this.neo4jClient = neo4jClient;
    }

    @Transactional
    public void closeCourse(String courseCode) {
        Course course = courseRepository.findById(courseCode)
            .orElseThrow();

        course.closeEnrollment();
        courseRepository.save(course);

        neo4jTemplate.save(CourseChange.closed(courseCode));

        neo4jClient.query("""
            MATCH (c:Course {courseCode: $courseCode})
            SET c.lastStatusCheck = datetime()
            """)
            .bind(courseCode).to("courseCode")
            .run();
    }
}
```

This illustrates multiple APIs participating in one Spring transaction; `CourseChange` is a hypothetical history entity in the application. The key requirement is that the repository, template, and client are created from the same Spring Data Neo4j configuration and use the same transaction manager. Do not manually create a different `Driver` or open an independent Driver transaction in one step and expect the service transaction to control it.

Parameters for `Neo4jClient` must be bound separately using `.bind(...).to(...)`. Using parameters prevents input data from being interpreted as Cypher syntax.

## 6. @Transactional at the Class Level and Method Level

The annotation can be placed at the class level:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
@Transactional(readOnly = true)
public class CourseQueryService {

    public Optional<Course> findCourse(String courseCode) {
        return courseRepository.findById(courseCode);
    }
}
```

When placed on the class, methods receive transactions according to that configuration. If a method needs to write, it can override at the method level:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional
public Course updateCourse(Course course) {
    return courseRepository.save(course);
}
```

A method-level annotation takes higher precedence than class-level metadata. A common pattern is placing `@Transactional(readOnly = true)` on read-specialized services while annotating write methods with `@Transactional`. For services mixing reads and writes, annotating each method explicitly makes the transaction mode easy to see.

Avoid placing `readOnly = true` on an entire service and forgetting to override it for update methods. `readOnly` is metadata/a hint for the transaction manager and data access layer; it is not a security authorization layer replacing Neo4j permissions.

## 7. Reading Data with readOnly = true

For read-only operations, you can use:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(readOnly = true)
public Optional<Enrollment> findEnrollment(String enrollmentId) {
    return enrollmentRepository.findById(enrollmentId);
}
```

`readOnly = true` clearly expresses the method's intent and allows the transaction manager to optimize or route read queries depending on the Neo4j infrastructure configuration. In a cluster environment with primary/secondary members, routing can use read-only metadata to choose where to execute read queries.

Do not treat `readOnly = true` as a guarantee that all write statements will be blocked like a database permission. Design read-only services not to call write paths and configure Neo4j permissions according to security requirements.

## 8. How Spring Proxies Activate Transactions

Spring typically applies `@Transactional` via an AOP proxy. When another bean calls a managed method, the proxy opens a transaction before delegating control to the method and completes the transaction when the method finishes.

Therefore, keep in mind:

- Place the annotation on service methods called through a Spring-managed bean.
- Avoid calling another transactional method via `this.method()` within the same class if you expect a new transaction boundary; self-invocation does not go through the proxy.
- Avoid invoking the constructor directly with `new` to create a service; manually instantiated objects do not have a transaction proxy.
- Keep transactional methods public and invoke them from outside the bean so behavior is consistent with the default proxy mechanism.
- Do not place the annotation on private methods expecting the Spring proxy to intercept those calls.

An example that easily causes misunderstanding:

```java
@Service
public class EnrollmentService {

    public void process(String studentId) {
        registerInternal(studentId); // self-invocation
    }

    @Transactional
    public void registerInternal(String studentId) {
        // Data write operations
    }
}
```

Calling `registerInternal` from `process` goes directly within the same instance without going through the proxy. Move the transactional business logic to another service bean or place the transaction on the outer public method called directly by another bean.

## 9. Propagation: Joining the Current Transaction

`Propagation` defines how a transactional method interacts with an existing transaction. For typical business workflows, `REQUIRED` is the appropriate choice and is also the default:

```java
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Transactional(propagation = Propagation.REQUIRED)
public Enrollment register(...) {
    // Enrollment business logic
}
```

Behavior of `REQUIRED`:

- If no transaction exists yet, Spring starts a new transaction.
- If a transaction already exists, the method joins that transaction.
- If the shared transaction rolls back, operations inside this method also roll back.

For example, a controller calls `EnrollmentService.register`, and then the service calls `AuditService.record`. If both use `REQUIRED` and the same transaction manager, the audit operation joins the current enrollment transaction.

`REQUIRES_NEW` requests an independent transaction. When using it, understand that the inner transaction can commit even if the outer transaction rolls back. This is usually not desirable for steps that must be atomic within the same business workflow. Only use it when the inner data is allowed to exist independently and the transaction manager is configured to support that behavior.

Do not assume `NESTED` behaves like a SQL savepoint. Nested transaction capabilities depend on the transaction manager and Neo4j's mechanisms; verify support in the version in use before designing around nested transactions.

## 10. Default Rollback Rules

Under Spring's default rules:

- `RuntimeException` and `Error` cause the transaction to roll back.
- Checked exceptions do not automatically trigger a rollback without additional configuration.

If a business workflow throws a checked exception and needs a rollback, declare `rollbackFor`:

```java
import org.springframework.transaction.annotation.Transactional;

@Transactional(rollbackFor = IOException.class)
public void importCourse(InputStream input) throws IOException {
    // Read data and write multiple entities
}
```

Multiple exception types can be specified in `rollbackFor`. If you only want to exclude an exception from rollback, Spring provides `noRollbackFor`; use it only when the data state after that exception is well understood.

Do not catch an exception and ignore it:

```java
@Transactional
public void register(...) {
    enrollmentRepository.save(...);

    try {
        auditRepository.save(...);
    } catch (DataAccessException ex) {
        log.error("Failed to write audit record", ex);
        // Swallowed exception: transaction may still commit
    }
}
```

If an exception is caught and not rethrown, the interceptor may treat the method as having completed normally and commit. If the error prevents the business operation from completing, throw an appropriate exception to trigger rollback or mark the transaction as rollback-only using Spring's mechanism.

## 11. Keep Transactions Short and Avoid External Work

A transaction should enclose the operations that require atomicity in Neo4j. Do not keep a transaction open while making HTTP calls, waiting for user input, sending emails, or processing large files.

For example, if course enrollment needs to send a confirmation email, do not call the mail server before the Neo4j transaction finishes. Instead, you can:

1. Save `Enrollment` and an outbox record in the same transaction.
2. Commit the transaction.
3. Have a worker read the outbox and send the email afterward.
4. Mark the event as sent or retry when needed.

A Neo4j transaction only guarantees atomicity for operations inside that Neo4j transaction. It does not automatically create a distributed transaction spanning an HTTP service, email provider, Kafka, or an independent database. Across multiple systems, design an outbox, saga, or appropriate compensating mechanism.

Keeping transactions short also reduces lock hold times and helps the system handle concurrency better.

## 12. Transactions Do Not Replace Concurrency Control

Transactions guarantee that a group of operations commits or rolls back according to the defined boundary, but they do not automatically solve all business race conditions.

For example, two requests simultaneously read that a course still has available seats, and then both enroll. If availability is checked only in Java before writing, both requests may pass the check without an appropriate coordination mechanism.

Concurrency control options include:

- Conditional updates in Cypher so the check and mutation occur in the same database operation.
- Using optimistic locking with `@Version` on entities when updating through Spring Data mapping fits the model.
- Designing uniqueness constraints for business identifiers, such as preventing a student from enrolling twice in the same course per system rules.
- Using transactions and locking appropriate for the data, then handling conflicts/bounded retries.

Example of declaring a version field:

```java
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Course")
public class Course {

    @Id
    private String courseCode;

    @Version
    private Long version;

    private boolean enrollmentOpen;
}
```

`@Version` helps detect concurrent updates through Spring Data Neo4j's mapping mechanism. Cypher statements writing directly outside the version mechanism do not automatically update or check this version; design separately if multiple write paths exist.

## 13. Synchronous Transactions and Reactive Flows

This lesson uses imperative `Neo4jRepository`, `Neo4jTemplate`, and `Neo4jClient`. In the synchronous model, Spring-managed transactions are bound to the current execution thread. Do not offload part of the work to another thread using `@Async`, an executor, or an asynchronous callback and expect the imperative transaction to propagate automatically to that thread.

If the application uses a reactive stack, use `ReactiveNeo4jRepository`, `ReactiveNeo4jTemplate`, the reactive transaction manager, and the Reactor transaction context. Do not call blocking imperative APIs inside a reactive pipeline as a substitute for reactive transactions.

## 14. Testing Service-Layer Transactions

Tests should verify the atomicity of the entire business workflow, not only that each individual repository method works in isolation.

An integration test for course enrollment can perform:

1. Set up a `Student` and a `Course` open for enrollment.
2. Call `EnrollmentService.register`.
3. Verify that the `Enrollment` node, both relationships, and the `EnrollmentAudit` node were saved.
4. Simulate a failure when saving the audit after the enrollment has already been saved.
5. Call the service and verify that an exception is thrown.
6. Re-read the database and verify that neither `Enrollment` nor the audit record was committed.
7. Test the case where the course is closed for enrollment; verify no enrollment is created.

Rollback tests should re-read data in a new transaction or after the test transaction ends to avoid checking only the state in the current persistence context. If the test framework wraps tests in a transaction itself, pay attention to the boundary between the test transaction and the service transaction.

## 15. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| First step succeeds but data remains when a later step fails | Each repository call committed separately because the service had no shared transaction | Place `@Transactional` on the service method coordinating the business workflow. |
| `@Transactional` has no effect | Called via self-invocation or object created manually with `new` | Invoke through the Spring-managed proxy and keep transactional methods at a public boundary. |
| Exception occurs but data still commits | Checked exception or caught and swallowed | Use `rollbackFor` when needed or rethrow the exception; mark rollback-only if appropriate. |
| Repository and Neo4jClient do not roll back together | Client/Driver uses an independent configuration or transaction | Use Spring's `Neo4jClient` bean and the same transaction manager. |
| `readOnly` method can still execute write statements | Confusing the read-only hint with security permissions | Avoid calling write paths in read-only methods and configure database permissions. |
| Data overwritten under two concurrent requests | Transactions do not replace optimistic locking or conditional checks | Use `@Version`, constraints, or conditional updates. |
| Transaction lost when running async tasks | Imperative transactions are bound to the current thread | Do not move work to another thread within a transaction; use an outbox or appropriate reactive transactions. |
| Transaction held too long | Calling external APIs or heavy processing inside the transaction | Narrow the transaction to the Neo4j reads/writes requiring atomicity. |

## 16. Checklist for Placing Transactions at the Service Layer

1. Identify a complete business workflow and the Neo4j changes that must succeed together.
2. Place `@Transactional` on the public service method invoked through the Spring proxy.
3. Ensure repositories, `Neo4jTemplate`, and `Neo4jClient` use the same transaction manager.
4. Use the default `REQUIRED` propagation so inner services join the current transaction.
5. Choose `readOnly = true` for read flows; use read-write transactions for write operations.
6. Define rollback rules, especially for checked exceptions and caught exceptions.
7. Keep transactions short; move email, HTTP, or asynchronous work to a post-commit step.
8. Add concurrency control if the business workflow is prone to race conditions.
9. Write integration tests proving that data commits together or rolls back together.

## 17. Key Takeaways

Placing `@Transactional` at the service layer groups multiple repository, `Neo4jTemplate`, and `Neo4jClient` operations into a single business unit. The Spring transaction manager coordinates the Neo4j transaction; operations using the same transaction manager join the current transaction. When the method completes normally, changes are committed; when an exception triggers rollback, all changes in the transaction are rolled back.

Pay attention to Spring proxies, self-invocation, propagation, and default rollback rules. `readOnly = true` expresses read intent rather than security permissions; transactions also do not automatically solve race conditions or distributed operations with external systems. Keep transactions short, apply concurrency control when needed, and test rollback at the service level to ensure the graph always reflects a complete business operation.
