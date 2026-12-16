# Transaction Boundaries Between Tests and Application Components

## 1. The Problem: A Passing Test Where the Real Transaction Has Not Been Verified

Suppose a Spring Boot application receives `POST /api/enrollments` to enroll a learner in a course. According to the business contract, the system must write **one enrollment** and **one `EnrollmentCreated` outbox event within the same PostgreSQL transaction**. If writing the event fails, the enrollment must also roll back; if creation succeeds and HTTP returns `201 Created`, the data must be committed so that other transactions can see it.

An integration test might be written as:

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class EnrollmentApiIT {
    @Autowired MockMvc mvc;
    @Autowired EnrollmentRepository repository;

    @Test
    void createsEnrollment() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(validJson))
            .andExpect(status().isCreated());

        assertThat(repository.findByLearnerIdAndCourseId(
            learnerId, courseId)).isPresent();
    }
}
```

**The problem:** when `MockMvc` processes the request synchronously on the same thread, a service using `@Transactional(propagation = REQUIRED)` can **join the transaction opened by the test**, rather than creating an application transaction of its own. The repository sees the uncommitted data, the assertion passes, yet Spring TestContext **rolls back the test's transaction after the method**. If production is missing the required transaction boundary, this style of test can produce a "false green" result.

Conversely, when a test sends HTTP to a server on a real port, the request typically runs on a different thread; the test's transaction is not automatically carried over to the server, and the test rollback may **fail to delete** the data committed by the request. The exact same `@Transactional` annotation yields different isolation outcomes depending on the execution path.

That is the subject of the lesson **"Transaction Boundaries Between Tests and Application Components"** in the **Transactions** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module's scope is integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run reliably in CI.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **test-managed transactions**, **Spring application-managed transactions**, and **database transactions**.
2. Explain why `@Transactional` on a test, on a service, and on a repository have different scopes.
3. Predict how transactions behave when using same-thread `MockMvc` versus a different-thread `RANDOM_PORT` HTTP server.
4. Use `@Rollback`, `@Commit`, `@BeforeTransaction`, `@AfterTransaction`, and `TestTransaction` intentionally.
5. Verify real commit/rollback behavior using Spring TestContext, PostgreSQL Testcontainers, and an oracle outside the transaction under test.
6. Analyze `REQUIRED`, `REQUIRES_NEW`, `NESTED`, and `NOT_SUPPORTED` propagation as well as self-invocation.
7. Identify side effects that are **not** rolled back automatically: caches, Kafka, HTTP, and asynchronous tasks.
8. Design fixtures, cleanup, concurrency, and CI reporting to avoid order-dependent tests.

## 2. Three Transaction Management Layers to Keep Separate

In a Spring project, a single CRUD operation can be affected by three mechanisms:

| Mechanism | Who initiates/manages it? | Goal | Example |
| --- | --- | --- | --- |
| **Test-managed transaction** | Spring TestContext, typically via `TransactionalTestExecutionListener` | Isolate test data, roll back after the test method | `@Transactional` on `@DataJpaTest` or a test class |
| **Application-managed transaction** | Spring transaction infrastructure/proxy around an application bean | Guarantee business atomicity | `@Transactional` on `EnrollmentService.enroll` |
| **Resource-local/database transaction** | PostgreSQL/JDBC connection or JPA provider | Execute SQL with commit, rollback, and isolation | `BEGIN … INSERT … COMMIT` |

The term "application-managed" here refers to transactions managed by **Spring application components**, not implying that you must manually call `EntityManager.getTransaction()`. Spring applications typically use `PlatformTransactionManager` and `@Transactional` to coordinate database transactions.

### Diagram of Two Boundaries That May Overlap or Differ

```mermaid
flowchart TD
    JT["JUnit test method"] --> TM{"Does test have @Transactional?"}
    TM -->|Yes| TT["Spring TestContext opens test transaction"]
    TM -->|No| NTT["No default test transaction"]
    TT --> MVC["MockMvc same thread"]
    NTT --> MVC
    MVC --> S["@Transactional service proxy"]
    S --> P{"Propagation?"}
    P -->|REQUIRED and tx exists| JOIN["Join current transaction"]
    P -->|REQUIRED and no tx| NEW["Service opens new transaction"]
    P -->|REQUIRES_NEW| INDEP["Suspend old tx, start new tx"]
    JOIN --> PG[("PostgreSQL")]
    NEW --> PG
    INDEP --> PG
    TT -. "After test: default rollback" .-> PG
    NEW -. "After service: commit/rollback" .-> PG
    INDEP -. "After service: independent commit/rollback" .-> PG
```

**Key takeaway:** if a test transaction already exists on the thread and the service uses `REQUIRED`, the service returning **does not mean the transaction has committed**. The service has only exited its own scope, while the actual transaction is still owned by the test and can be rolled back when the JUnit method finishes.

### What Is a Transaction Bound To?

In typical imperative Spring MVC/JDBC/JPA applications, the Spring transaction context is bound to the **execution thread** via `TransactionSynchronizationManager`. It does not automatically propagate across a new HTTP request, a thread pool, a Kafka listener, or an asynchronous task. In reactive applications, the transaction model may use the Reactor context instead of a thread-bound context; this lesson focuses on imperative Spring MVC and JDBC/JPA.

## 3. How Does Spring TestContext's Test-Managed Transaction Work?

When a test is annotated with `@Transactional` and Spring TestContext finds a suitable transaction manager, `TransactionalTestExecutionListener` can open a transaction **before the test method**. By default, that transaction is **rolled back after the test method**.

```java
@DataJpaTest
class EnrollmentRepositoryIT {
    @Autowired EnrollmentRepository repository;

    @Test
    void savesEntity() {
        repository.saveAndFlush(entity);
        // Method ends: the test-managed transaction rolls back by default.
    }
}
```

Spring Boot's `@DataJpaTest` is typically configured to be transactional and roll back by default. This makes total sense for **repository mappings, queries, constraints, and in-transaction CRUD**. It does not automatically verify that an HTTP call commits according to the business contract.

### 3.1. `@Rollback` and `@Commit`

```java
@Transactional
@Rollback
@Test
void rollsBackTestChanges() {
    // Rolls back after the method; this is usually the default.
}

@Transactional
@Commit
@Test
void commitsTestChangesOnPurpose() {
    // Commits after the method, leaving data behind if not cleaned up.
}
```

`@Commit` is semantically equivalent to `@Rollback(false)` for a test-managed transaction. Choose to commit only when the test genuinely needs it; **committing fixtures into a shared DB and failing to clean them up can pollute the suite**.

### 3.2. Not All Attributes of `@Transactional` on a Test Are Handled Like on a Service

Spring TestContext supports using `@Transactional` to select the transaction manager and transactional mode for a test; `Propagation.NOT_SUPPORTED` or `NEVER` typically allows the test to run **without a test-managed transaction**. Annotation attributes such as timeout, isolation, read-only, and rollback rules **should not be assumed to be applied by Spring TestContext the same way an interceptor applies them on an application bean**. Test-managed rollback/commit is governed by test-specific mechanisms such as `@Rollback`, `@Commit`, or `TestTransaction`.

If you need to verify the isolation/timeout/rollback rules of a **service**, reproduce the scenario through a Spring-managed bean with a real transaction, rather than merely placing those attributes on the test class and extrapolating.

### 3.3. A Test-Managed Transaction Does Not Cover Every Operation

- SQL using a Spring-managed `DataSource`/JPA on the same thread can participate in the test transaction.
- Code that manually opens `DriverManager.getConnection(...)` outside Spring's manager can open its own transaction.
- Tasks executing on another thread do not participate automatically.
- Kafka brokers, Redis caches, and external HTTP servers do not roll back alongside a JDBC transaction just because the test ended.
- Data committed by a `REQUIRES_NEW` transaction can **remain after the test rolls back**.

## 4. JUnit Lifecycle and Callbacks: Inside or Outside the Transaction?

When `TransactionalTestExecutionListener` manages the transaction, standard callbacks such as JUnit `@BeforeEach` and `@AfterEach` typically run **inside the test-managed transaction**; whereas class-level `@BeforeAll` and `@AfterAll` do not run inside an individual test method's transaction.

Spring additionally provides:

- `@BeforeTransaction`: runs before the test-managed transaction begins.
- `@AfterTransaction`: runs after the test-managed transaction ends.

These callbacks are useful for comparing **the database before and after rollback/commit** without being masked by the test transaction itself.

```mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant T as Spring TestContext
    participant DB as PostgreSQL
    J->>T: Prepare test
    T->>DB: @BeforeTransaction (outside test tx)
    T->>DB: BEGIN test-managed tx
    J->>DB: @BeforeEach (inside test tx)
    J->>DB: @Test (inside test tx)
    J->>DB: @AfterEach (inside test tx)
    T->>DB: Default ROLLBACK / COMMIT if requested
    T->>DB: @AfterTransaction (outside test tx)
    J->>J: Finish test
```

This is the conceptual flow in a typical JUnit/Spring setup. `@BeforeTransaction`/`@AfterTransaction` are only meaningful when Spring TestContext actually manages a test transaction; they are not callbacks for "before/after every database operation."

### Example: Observing Rollback

```java
@SpringBootTest
@Transactional
class TransactionLifecycleIT {
    @Autowired JdbcTemplate jdbc;
    private UUID enrollmentId;

    @BeforeTransaction
    void beforeTransaction() {
        enrollmentId = UUID.randomUUID();
        assertThat(countEnrollment(enrollmentId)).isZero();
    }

    @Test
    void insertIsVisibleInsideTestTransaction() {
        // Assumes valid learner and course are prepared beforehand.
        jdbc.update(
            """
            INSERT INTO enrollments
                (id, learner_id, course_id, status)
            VALUES (?, ?, ?, 'ACTIVE')
            """,
            enrollmentId, learnerId, courseId
        );
        assertThat(countEnrollment(enrollmentId)).isEqualTo(1);
    }

    @AfterTransaction
    void afterRollback() {
        // Query outside test tx: by default the test transaction has rolled back.
        assertThat(countEnrollment(enrollmentId)).isZero();
    }

    private int countEnrollment(UUID id) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, id
        );
    }
}
```

The illustrative code assumes the class has `learnerId` and `courseId` pointing to **already committed** parent rows and the corresponding schema; appropriate imports are required. In a real project, prepare independent preconditions outside the test transaction in a suitable setup, or use a dedicated test DB. The main point is that **asserting inside the transaction and asserting after rollback are two different observations**.

## 5. Application-Managed Transactions and Spring AOP Proxies

In a Spring application, `@Transactional` is typically enforced via a transaction interceptor when the call **passes through a Spring-managed proxy**.

```java
@Service
class EnrollmentService {
    private final EnrollmentRepository repository;
    private final OutboxWriter outboxWriter;

    EnrollmentService(EnrollmentRepository repository,
                      OutboxWriter outboxWriter) {
        this.repository = repository;
        this.outboxWriter = outboxWriter;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        Enrollment saved = repository.create(command);
        outboxWriter.insertEnrollmentCreated(saved);
        return saved.id();
    }
}
```

The types `EnrollmentRepository`, `OutboxWriter`, `EnrollCommand`, and `Enrollment` merely illustrate the business architecture. Application tests need to invoke the **Spring-injected** service bean, not instantiate `new EnrollmentService(...)` and assume the transaction interceptor is running.

### Self-Invocation Does Not Go Through the Regular Proxy

```java
@Service
class EnrollmentService {
    public UUID process(EnrollCommand command) {
        return saveWithOutbox(command); // this.saveWithOutbox(...)
    }

    @Transactional
    public UUID saveWithOutbox(EnrollCommand command) {
        // SQL enrollment + outbox
    }
}
```

In the commonly used Spring AOP proxy mode, an internal call on the same instance **does not pass through the proxy**, so `@Transactional` on `saveWithOutbox` does not automatically start a transaction as expected. A test that wraps the outside with its own `@Transactional` and calls `process` can keep all SQL inside the test transaction, hiding the missing application transaction bug.

**The right test:** trigger the real production entry point through the controller/service bean **without a test-managed transaction**, then test both the happy path and failure/rollback, and inspect the DB after the request. If you need to coordinate multiple services, consider placing the transaction boundary on a bean invoked externally through a proxy rather than relying on self-invocation.

## 6. Propagation: Which Transaction Does Each Call Join?

Propagation defines how a `@Transactional` method behaves when a transaction already exists on the current thread.

| Propagation | When a transaction already exists | When no transaction exists | What easily makes an integration test wrong |
| --- | --- | --- | --- |
| `REQUIRED` (default) | Joins the existing transaction | Creates a new transaction | Service joins the test transaction and does not commit on its own |
| `REQUIRES_NEW` | Suspends the existing transaction, opens a new one | Creates a new transaction | Child transaction commits even if the test transaction eventually rolls back |
| `SUPPORTS` | Joins the existing transaction | Runs without a transaction | A transactional test makes code "look always transactional" |
| `MANDATORY` | Joins the existing transaction | Throws an error if none exists | A transactional test hides the bug of an entry point missing a tx |
| `NOT_SUPPORTED` | Suspends the existing transaction | Runs without a transaction | Some SQL executes outside the test's rollback |
| `NEVER` | Throws an error if a transaction exists | Runs without a transaction | A `@Transactional` test creates conditions different from production |
| `NESTED` | Can create a savepoint within the existing transaction, if supported by the transaction manager/resource | Usually behaves like REQUIRED | Not an independently committed transaction like `REQUIRES_NEW` |

**Two exact caveats:** `NESTED` depends on support from the transaction manager and underlying resource; do not assume every `JpaTransactionManager`/provider permits savepoints like plain JDBC. `REQUIRES_NEW` requires a separate connection resource in many configurations and can exhaust the pool when many concurrent requests hold outer transactions.

### Example: Test Rolls Back, Yet the Audit Row Remains

```java
@Service
class AuditWriter {
    private final JdbcTemplate jdbc;

    AuditWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID attemptId) {
        jdbc.update(
            "INSERT INTO audit_attempts(id) VALUES (?)", attemptId);
    }
}
```

Suppose the test class has `@Transactional` and calls `auditWriter.recordAttempt(id)` via the Spring bean:

```text
Test transaction T (uncommitted)
    ↓
AuditWriter.recordAttempt (REQUIRES_NEW)
    → suspend T
    → BEGIN transaction N
    → INSERT audit_attempts
    → COMMIT N
    → resume T
    ↓
Test ends: ROLLBACK T
    ↓
audit_attempts from N still remains
```

This can be the intended behavior when **the audit must persist even if the business transaction fails**. However, if the test assumes every fixture will automatically roll back, it pollutes the database for other tests. Generate a unique attempt ID, verify it, and clean it up in an independent transaction if needed.

### Rollback-Only Errors Do Not Always Surface at the Failing Method

When an inner method joins a `REQUIRED` transaction and marks it rollback-only (for instance after an unchecked exception), the outer method might catch the exception and try to return normally. When the outer boundary attempts to commit, Spring can throw `UnexpectedRollbackException` because the transaction was already marked rollback-only.

**Do not "fix" this by removing error assertions.** Identify who owns the transaction, which exception was caught, and whether the contract allows continuing after the failure.

## 7. MockMvc: Same Thread Causes the Test Transaction to Enter the Application

`MockMvc` is designed to test Spring MVC in-process without opening an HTTP socket. With **standard synchronous** controller handling, the request is processed on the test's thread.

```mermaid
sequenceDiagram
    participant J as JUnit @Transactional test
    participant M as MockMvc/Controller
    participant S as EnrollmentService @Transactional(REQUIRED)
    participant DB as PostgreSQL
    J->>DB: BEGIN T_test
    J->>M: perform(POST /api/enrollments)
    M->>S: enroll(command)
    Note over S: Joins T_test bound to thread
    S->>DB: INSERT enrollment/outbox into T_test
    DB-->>S: SQL succeeds, uncommitted
    S-->>M: Result
    M-->>J: HTTP 201
    J->>DB: SELECT sees row inside T_test
    DB-->>J: Row exists (uncommitted)
    J->>DB: ROLLBACK T_test after method
    Note over DB: Row disappears
```

### Classic "False Green" Example

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class MisleadingEnrollmentIT {

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;

    @Test
    void reportsCreatedButNeverTestsCommit() throws Exception {
        mvc.perform(post("/api/enrollments")
                .contentType(MediaType.APPLICATION_JSON)
                .content(validBody))
            .andExpect(status().isCreated());

        Integer rows = jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, expectedId
        );
        assertThat(rows).isEqualTo(1);
    }
}
```

This class is an **illustrative anti-pattern**, not a recommended test. `JdbcTemplate` also participates in the thread-bound transaction when using the corresponding datasource/transaction manager, so reading the row **does not prove a commit**. Sometimes the test even unintentionally makes service code lacking a transaction appear transactional.

### Exceptions to Know

- Async controllers, `Callable`, `DeferredResult`, task executors, or code that spawns its own threads can execute work **outside the test thread/transaction**; you must inspect the actual execution flow.
- A service with `REQUIRES_NEW` can commit independently even inside a `@Transactional` test.
- Code using a different datasource or opening a standalone connection can fall outside the test transaction.
- A `MockMvc` request also does not test TCP, TLS, reverse proxies, or gateways.

**Rule of practice:** when verifying **use-case commit/rollback through HTTP**, prefer omitting `@Transactional` on the API integration test class/method. Use an isolated test database and managed cleanup.

## 8. Real HTTP Server: The Request Boundary Is Typically on Another Thread

With Spring Boot:

```java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class EnrollmentHttpIT {
    @Autowired TestRestTemplate client;
    // Sends HTTP to the server on a random port.
}
```

The request is handled by the embedded server (typically on a different thread from the test method). **The JUnit test's transaction does not automatically propagate over HTTP**, even if the test class is also annotated with `@Transactional`.

```mermaid
sequenceDiagram
    participant Test as Test thread
    participant Server as HTTP server thread
    participant Service as Service proxy
    participant PG as PostgreSQL
    Test->>PG: BEGIN T_test (if @Transactional)
    Test->>Server: Real HTTP POST
    Server->>Service: enroll(command)
    Service->>PG: BEGIN T_app → INSERT
    PG-->>Service: COMMIT T_app
    Service-->>Server: success
    Server-->>Test: HTTP 201
    Test->>PG: Query sees committed data
    Test->>PG: ROLLBACK T_test
    Note over PG: T_app remains committed
```

### Consequences for Fixtures

If the test creates the learner/course inside an **uncommitted** test transaction, the server thread may **not see** that fixture under normal isolation. The request returns `404` or a foreign key error, even though querying from the test thread shows the learner/course.

**The right approach:** seed fixtures in an independent transaction and commit before the HTTP request; after the response, query the committed state and clean up by ID. If the test needs to verify real HTTP protocol behavior, the embedded server is the right choice; if you only need MVC binding and service-to-DB behavior, `MockMvc` without a test-managed transaction is usually faster.

### Do Not Use `@Transactional` on HTTP Tests as a Cleanup Mechanism

Rolling back at the end of the test does not automatically delete what the server thread committed. Use a dedicated test database/schema/container, unique IDs, and reliable cleanup. Do not wipe entire tables in a database shared by multiple tests running in parallel.

## 9. Illustrative Schema and Application: Atomic Enrollment + Outbox

The following examples assume a learning platform where:

- The `POST /api/enrollments` endpoint accepts `learnerId`, `courseId`, and `requestId`, returning `201`/`409` per contract.
- `EnrollmentService` is a Spring bean, with the transaction boundary placed on a public method invoked via a proxy.
- `EnrollmentRepository` writes the enrollment and `OutboxWriter` writes the event within **the same PostgreSQL datasource and transaction manager**.
- Flyway/Liquibase manages a production-equivalent schema; Hibernate does not silently generate a different schema for tests.
- A publisher may send outbox events to Kafka after commit, but in database transaction tests the publisher is coordinated so it does not delete events before assertions run.

### 9.1. Illustrative Schema Shape

```sql
CREATE TABLE learners (
    id UUID PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    id UUID PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL
);

CREATE TABLE enrollments (
    id UUID PRIMARY KEY,
    learner_id UUID NOT NULL REFERENCES learners(id),
    course_id UUID NOT NULL REFERENCES courses(id),
    status TEXT NOT NULL,
    request_id UUID NOT NULL UNIQUE,
    CONSTRAINT uq_enrollment_pair
        UNIQUE (learner_id, course_id)
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL
);
```

This SQL illustrates the contract, **not an instruction to create migrations separate from production sources**. Real tests should run the application's Flyway/Liquibase migrations against the PostgreSQL container before creating fixture data.

### 9.2. A Service Transaction Shape

```java
@Service
class EnrollmentService {
    private final JdbcTemplate jdbc;
    private final OutboxWriter outbox;

    EnrollmentService(JdbcTemplate jdbc, OutboxWriter outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public UUID enroll(EnrollCommand command) {
        UUID enrollmentId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO enrollments(
                id, learner_id, course_id, status, request_id
            ) VALUES (?, ?, ?, 'ACTIVE', ?)
            """,
            enrollmentId,
            command.learnerId(),
            command.courseId(),
            command.requestId()
        );

        outbox.appendCreated(
            command.requestId(), enrollmentId,
            command.learnerId(), command.courseId()
        );

        return enrollmentId;
    }
}
```

`EnrollCommand`, `OutboxWriter`, and the controller are hypothetical application types. The crucial requirement is that **the outbox writer uses the same datasource/transaction manager as the service** and does not switch to `REQUIRES_NEW` if atomicity is required. If the outbox invokes a different transaction manager or sends directly to Kafka/HTTP, the atomicity of a single database transaction is not automatically guaranteed.

## 10. Setting Up PostgreSQL Testcontainers for Transaction Integration Tests

Using a PostgreSQL container verifies real behavior for `COMMIT`, `ROLLBACK`, unique/FK constraints, isolation, and SQL dialect. Do not use H2 and assume PostgreSQL behaves identically.

```java
import org.junit.jupiter.api.Tag;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Tag("integration")
@Tag("database")
@Testcontainers
@SpringBootTest
@ActiveProfiles("test")
@AutoConfigureMockMvc
class EnrollmentTransactionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    // @Autowired MockMvc, JdbcTemplate, and test methods below.
    // Intentionally NO @Transactional on this test class.
}
```

The declaration requires JUnit Jupiter, Spring Boot Test, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter/PostgreSQL dependencies, a compatible Docker/runtime environment, and a migration tool if the application uses one. The image version is illustrative and should be pinned per project policy.

With Spring Boot versions supporting `@ServiceConnection` (e.g., Boot 3.1+ with `spring-boot-testcontainers` and appropriate dependencies), service connections can be used instead of `@DynamicPropertySource`. Do not add two conflicting datasource configuration mechanisms in the same test.

### 10.1. Proving the Right Database and Schema

```java
String name = jdbc.execute(
    (ConnectionCallback<String>) connection ->
        connection.getMetaData().getDatabaseProductName()
);
assertThat(name).isEqualTo("PostgreSQL");
```

This snippet requires `JdbcTemplate`, `ConnectionCallback`, and AssertJ imports. It verifies the **engine**, but does not yet prove that migrations are correct. For transaction contracts, you also need to test DB behavior such as foreign keys, unique constraints, and post-commit/rollback state. Retain startup/migration logs when CI fails.

### 10.2. Container Lifecycle Must Match the Spring Context Cache

`@Container static` is typically managed per class by the Testcontainers extension, whereas Spring TestContext may cache `ApplicationContext` across classes. If class A stops container A while class B reuses the cached context pointing to A's datasource, tests can fail with `connection refused`. Choose a clear strategy: keep the container alive long enough for shared contexts, or use a dedicated context for a new container. Use `@DirtiesContext` only when truly needed; it does not automatically clean up side effects outside the Spring context.

## 11. The Right Test: HTTP Success and Committed Data

We design a test **without a test-managed transaction**, create committed fixtures using `JdbcTemplate`, trigger HTTP via `MockMvc`, and then query PostgreSQL through an independent read path.

### 11.1. Setting Up Fixtures with Unique UUIDs

```java
@Autowired MockMvc mvc;
@Autowired JdbcTemplate jdbc;

private UUID learnerId;
private UUID courseId;

@BeforeEach
void seedIndependentFixture() {
    learnerId = UUID.randomUUID();
    courseId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO learners(id, email) VALUES (?, ?)",
        learnerId, "learner-" + learnerId + "@example.test"
    );
    jdbc.update(
        "INSERT INTO courses(id, code, status) VALUES (?, ?, ?)",
        courseId, "COURSE-" + courseId, "OPEN"
    );
}
```

Because the test class **does not have `@Transactional`**, standalone JDBC statements typically commit via connection auto-commit in standard Spring JDBC configurations. If the project configures connections/transactions differently, ensure fixtures are explicitly committed. Do not use fixed UUIDs or another test's output as a Given.

### 11.2. Verifying Durable Side Effects

```java
@Test
void successfulPostCommitsEnrollmentAndOutbox() throws Exception {
    UUID requestId = UUID.randomUUID();

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "learnerId":"%s",
                  "courseId":"%s",
                  "requestId":"%s"
                }
                """.formatted(learnerId, courseId, requestId)))
        .andExpect(status().isCreated());

    UUID enrollmentId = jdbc.queryForObject(
        """
        SELECT id FROM enrollments
        WHERE learner_id = ? AND course_id = ?
          AND request_id = ?
        """,
        UUID.class, learnerId, courseId, requestId
    );

    Integer rows = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE id = ? AND status = 'ACTIVE'
        """,
        Integer.class, enrollmentId
    );

    Integer events = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE request_id = ?
          AND aggregate_id = ?
          AND event_type = 'EnrollmentCreated'
        """,
        Integer.class, requestId, enrollmentId
    );

    assertThat(rows).isEqualTo(1);
    assertThat(events).isEqualTo(1);
}
```

This test method extends `EnrollmentTransactionIT` from section 10. It assumes the controller/service/outbox follow the schema contract and Spring Security permits the request. If the endpoint uses JWT/CSRF/roles, configure an appropriate test principal and token so the request actually reaches the service.

**Why is this stronger than a `@Transactional` test?** Without an outer test transaction, a `@Transactional(REQUIRED)` service invoked through a standard proxy can open and finish its own transaction before the synchronous request returns. The test's JDBC queries read from an observation transaction/connection after the action, rather than being held inside the same test transaction.

Still, **a single success test is not enough to prove atomic rollback on error**. A failure test is also required.

### 11.3. An Outbox Record Does Not Mean Kafka Received It

Querying the outbox proves the event write in PostgreSQL; it does not prove the publisher serialized/sent the record to Kafka or that a consumer processed it. If the API requires Kafka propagation, test the publisher/consumer via Kafka Testcontainers and probe the message or DB effect. A database transaction **does not automatically encompass the Kafka broker**.

## 12. Verifying Real Rollback When the Outbox Fails

Suppose the service follows this sequence:

```text
BEGIN T_app
  INSERT enrollments
  INSERT outbox_events     ← intentionally throw exception before commit
ROLLBACK T_app
HTTP error per contract
```

**Invariant:** neither an enrollment nor an outbox event exists for the failed request. If the enrollment still exists, there is an atomicity bug (for example, the service lacks a transaction, the outbox runs in a separate transaction, or the exception was caught and swallowed).

### 12.1. Choosing How to Trigger the Failure

| Way to create failure | What it proves | Limitation |
| --- | --- | --- |
| Real PostgreSQL constraint violation on outbox | SQL path and rollback when the DB rejects the write | Requires a fixture/schema that can trigger the error at the desired step |
| Fault injection at outbox adapter with real repository/DB | Service transaction rolls back on adapter exception | Does not verify the outbox adapter's SQL on the error branch |
| Mocking both repository and outbox | Service exception handling/call order | Does **not** prove PostgreSQL rollback |
| Network error on external HTTP call | Error policy and transaction state | Cannot roll back HTTP actions already executed by the partner |

One technique is to create a **reproducible business error condition** in a test profile or data setup so the outbox writer throws an unchecked exception after the enrollment has been inserted but before commit. The HTTP/transaction path must invoke the real service bean. If using fault injection, document exactly which adapter is simulated and which oracle still uses real PostgreSQL.

### 12.2. Rollback Contract Test

```java
@Test
void outboxFailureRollsBackEnrollment() throws Exception {
    UUID requestId = UUID.randomUUID();
    // Given: configure data or fault injector so that
    // outbox append fails AFTER enrollment INSERT.

    mvc.perform(post("/api/enrollments")
            .contentType(MediaType.APPLICATION_JSON)
            .content(requestWithId(requestId)))
        .andExpect(status().is5xxServerError());

    Integer enrollmentCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM enrollments
        WHERE request_id = ?
        """,
        Integer.class, requestId
    );
    Integer outboxCount = jdbc.queryForObject(
        """
        SELECT COUNT(*) FROM outbox_events
        WHERE request_id = ?
        """,
        Integer.class, requestId
    );
    assertThat(enrollmentCount).isZero();
    assertThat(outboxCount).isZero();
}
```

This is a **template for placing the oracle**, not a standalone runnable test: the project must supply the failure trigger and the `requestWithId` helper. An error may be mapped to 4xx or 5xx depending on the API contract; assert only the status category appropriate for your system. Do not force a failure by replacing the real repository with Mockito and claiming DB verification.

### 12.3. Checked and Unchecked Exceptions

By Spring `@Transactional` defaults, unchecked exceptions (`RuntimeException`) and `Error` trigger rollback; checked exceptions do not trigger rollback automatically unless configured appropriately, for example:

```java
@Transactional(rollbackFor = Exception.class)
public void importEnrollment(ImportCommand command)
        throws ExternalSchemaException {
    // ...
}
```

If the service catches an exception inside the transaction and returns normally, the transaction interceptor may never see the exception to roll back. Decide explicitly whether to mark rollback-only, rethrow the exception, or treat the error as recoverable. **Do not just assert the error response; query the data after commit/rollback.**

## 13. TestTransaction: Controlling Test-Managed Transaction Completion When Truly Needed

Spring TestContext provides `TestTransaction` to inspect transaction status and intentionally end or restart the test transaction.

```java
@SpringBootTest
@Transactional
class ExplicitCommitTest {
    @Autowired JdbcTemplate jdbc;

    @Test
    void commitsThenVerifiesOutsideTestTransaction() {
        UUID id = UUID.randomUUID();
        // Assumes parent fixtures are already committed.
        jdbc.update(
            """
            INSERT INTO enrollments(
                id, learner_id, course_id, status, request_id
            ) VALUES (?, ?, ?, 'ACTIVE', ?)
            """,
            id, learnerId, courseId, UUID.randomUUID()
        );

        assertThat(TestTransaction.isActive()).isTrue();
        TestTransaction.flagForCommit();
        TestTransaction.end(); // immediately commits current test tx

        assertThat(TestTransaction.isActive()).isFalse();
        Integer count = jdbc.queryForObject(
            "SELECT COUNT(*) FROM enrollments WHERE id = ?",
            Integer.class, id
        );
        assertThat(count).isEqualTo(1);

        // Needs cleanup of this id in an independent transaction.
        // When the next part needs to run in a test tx:
        // TestTransaction.start();
    }
}
```

This snippet illustrates the purpose of `TestTransaction`; it is not meant to replace an API test design **without `@Transactional`**. It produces **committed** changes, so you must clean up by ID or use a dedicated database; a subsequent `TestTransaction.start()` does not "undo" the commit just performed.

### When Should It Be Used?

- Special tests that need to distinguish before/after commit within the same test method.
- Verifying `@AfterTransaction` lifecycle callbacks or transaction synchronization.
- When there is a valid reason to start inside a test transaction, yet finish it before observing from an independent connection.

### When Not to Use It?

- Simply proving `POST` creates a record: it is usually simpler **not to open a test transaction**.
- Relying on automatic data cleanup: explicit commits break the default rollback assumption.
- Trying to make a service transaction bug disappear: never manipulate the test transaction to patch business semantics.

## 14. Fixtures with `@Sql`: Setup and Cleanup Transactions Can Differ

`@Sql` is supported by Spring TestContext to run SQL scripts at specific test phases. However, scripts also have **transaction semantics** to understand.

```java
@Test
@Sql(
    scripts = "/db/testdata/learner-and-open-course.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD,
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
void postFindsCommittedParents() throws Exception {
    // HTTP request can see the committed fixture.
}
```

When configured properly with a transaction manager, `ISOLATED` uses an independent transaction for the script and commits when the script completes. This lets a server request on another thread see the fixture. However, if the script uses fixed IDs or cleanup is incorrect, data remains after the test.

### Distinguishing Three Fixture Seeding Approaches

| Seeding approach | Visible to the test | Visible to requests on another thread | Cleanup |
| --- | --- | --- | --- |
| `@BeforeEach` in a `@Transactional` test | Yes, within the same transaction | Usually **no**, until commit | Test rollback for SQL in the same tx |
| `@SqlConfig(ISOLATED)` with suitable transaction manager | Yes, because it is committed | Yes, under normal isolation | Delete by ID or use a dedicated DB |
| `JdbcTemplate` in a non-transactional test, auto-commit | Yes, after statement completes | Yes | Delete by ID or use a dedicated DB |

Do **not** seed fixtures via PostgreSQL entrypoint scripts before migrations create the tables. With Flyway/Liquibase, let migrations run first and seed afterward. Each test needs independent data; if using `@Sql` with fixed IDs, avoid collisions during concurrent execution.

### Cleanup Must Respect Ownership

`@Sql(... AFTER_TEST_METHOD)` can run cleanup, but it should not wipe an entire table shared with other tests. Prefer generating unique IDs and cleaning up records owned by the test in foreign-key order. When Kafka/HTTP side effects exist, SQL cleanup scripts cannot delete published messages or sent requests.

## 15. Propagation and Multiple DataSources/Transaction Managers

When an application has multiple datasources or adapters, a single `@Transactional` annotation does not cover **all** resources by default.

Example:

```java
@Transactional(transactionManager = "primaryTxManager")
public void enroll(EnrollCommand command) {
    enrollmentRepository.save(...);   // PostgreSQL A
    analyticsRepository.insert(...);  // PostgreSQL B?
}
```

If `analyticsRepository` uses a different datasource/transaction manager, the second call may not join transaction A. When one step fails, the two data sources may not roll back together. To achieve truly atomic cross-resource transactions, an appropriate coordination mechanism (such as XA/JTA where infrastructure supports it) or controlled eventual consistency/outbox/saga design is required.

### Test Decision Table

| Scope to prove | Action | Oracle |
| --- | --- | --- |
| One datasource, multiple repositories | Call real service transaction, induce failure in second repository | Both tables in **the same DB** roll back together |
| Two independent datasources | Call use case involving two DBs, induce failure in one DB | Read each DB, verify partial failure/compensation policy |
| DB + Kafka | Commit DB/outbox, then publish Kafka via worker | DB outbox and Kafka broker are two boundaries, not one transaction by default |
| DB + external HTTP | Call real HTTP adapter to stub, induce timeout/error | DB status and stub request journal; verify compensation policy |

Testing multiple datasources with two mocked repositories does not prove real transaction behavior. When atomicity must be verified, go through real resources or clearly scoped fault simulation.

## 16. Outbox, Kafka, and HTTP: They Do Not Roll Back with a PostgreSQL Transaction

A database transaction can roll back SQL on the same connection/resource; it **cannot recall an HTTP request already sent** or delete a Kafka record already accepted by the broker just because the service subsequently throws an exception.

### 16.1. Sending to Kafka Directly Inside a DB Transaction

```java
@Transactional
public void enroll(EnrollCommand command) {
    repository.save(...);
    kafkaTemplate.send("enrollment-created", ...);
    // An error occurs after send
}
```

In this case, the producer may have already sent the event successfully before the database rolls back. Spring Kafka provides transaction support and synchronization/coordination options depending on configuration, but **do not assume an atomic commit across two systems** simply because both APIs carry the word "transaction." In particular, examine errors at commit time, retries, and the "sent but not written to DB" state.

### 16.2. Transactional Outbox

A common approach is:

1. Within **one PostgreSQL transaction**, insert the enrollment and an outbox event.
2. Commit the DB.
3. An independent publisher reads committed outbox events and sends them to Kafka.
4. Record the publish result/retry; the consumer processes idempotently.

```mermaid
flowchart LR
    API["HTTP / Service"] --> TX["BEGIN PostgreSQL transaction"]
    TX --> E["INSERT enrollments"]
    TX --> O["INSERT outbox_events"]
    E --> C{"COMMIT?"}
    O --> C
    C -->|No| R["ROLLBACK both"]
    C -->|Yes| P["Outbox publisher"]
    P --> K[("Kafka")]
    K --> W["Consumer / HTTP client"]
    W --> G[("Learning access / external state")]
```

An API-to-DB test checks enrollment + outbox **after commit**; a publisher-to-Kafka test needs a real broker and consumer probe; a consumer test produces an event on the topic and observes the DB/HTTP side effect. Do not conflate "outbox exists" with "Kafka delivered."

### 16.3. `@TransactionalEventListener(AFTER_COMMIT)`

`@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` ensures a listener is triggered only after the originating transaction commits under conditions where Spring event synchronization applies. It is useful for post-commit side effects, yet **it does not make Kafka/HTTP part of an atomic commit with the DB**. If publishing after commit fails, the database has already committed; ensuring durable retries still requires persisted state/an outbox or an equivalent mechanism.

A test using `@Transactional` on JUnit with default rollback can prevent an `AFTER_COMMIT` listener from running at all, even though in production the service commits and invokes the listener. This is another illustration of how test transactions alter runtime behavior.

## 17. Async and Thread Boundaries: Calls Continue After the Test Has Finished

An HTTP endpoint can return `202 Accepted` while:

- A task executor is processing an enrollment command.
- A publisher is sending a Kafka event.
- A consumer is writing access grants to PostgreSQL.
- An HTTP client is retrying a partner call.

If a test immediately queries the DB upon receiving `202` and sees `0` rows, that **does not prove the command had no side effect**: the worker may simply not have run yet.

### Waiting for an Observable Condition

```java
await()
    .atMost(Duration.ofSeconds(15))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Integer count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM access_grants
            WHERE enrollment_id = ?
            """,
            Integer.class, enrollmentId
        );
        assertThat(count).isEqualTo(1);
    });
```

This is an Awaitility pattern, assuming the project has the dependency, `access_grants`, and the corresponding consumer/job. Wait for **business state** instead of using `Thread.sleep(2000)`. For negative assertions ("no grant exists"), wait until the message/job reaches a **terminal state** (ack, DLQ, terminal command status) before checking absence.

### Preemptive Timeouts Can Lose the Transaction Context

Some forms of timeout execute the test body on another thread, such as `assertTimeoutPreemptively(...)` or thread-isolating timeout configurations. Because Spring TestContext manages test transactions per thread in imperative applications, code running on that separate thread may **fail to join the test transaction** and commit unintended side effects.

If you rely on test rollback for DB isolation, be careful with **preemptive timeouts**. Prefer timeouts with clear semantics, or design independent fixtures/transactions without relying on the test's thread-local context.

## 18. Isolation and Concurrent Transactions: Do Not Extrapolate from a Single Transaction

A CRUD integration test using a single transaction cannot prove all behaviors under concurrency. PostgreSQL has isolation levels and locking/unique constraint mechanisms; when risk warrants it, they must be tested with **at least two independent transactions**.

### 18.1. Lost Updates and Optimistic Locking

```text
T1 reads enrollment E, version=0
T2 reads enrollment E, version=0
T1 updates E, commits version=1
T2 attempts to update E with version=0
→ With proper optimistic locking, T2 is rejected
```

To verify JPA `@Version`, use two independent `EntityManager`/transaction scopes rather than modifying the same entity inside one test transaction. When a conflict occurs, inspect the DB after transactions finish to ensure the winning transaction's data is preserved.

### 18.2. Unique Constraints Under Concurrent Creation

Two requests with the same `learnerId`/`courseId` can simultaneously observe "no enrollment yet." Checking `exists(...)` in the service before inserting is insufficient protection; the database needs a unique constraint when the business rule requires it.

```mermaid
sequenceDiagram
    participant A as Request A, tx A
    participant B as Request B, tx B
    participant DB as PostgreSQL
    A->>DB: SELECT pair → none
    B->>DB: SELECT pair → none
    A->>DB: INSERT same pair
    B->>DB: INSERT same pair
    DB-->>A: One transaction commits
    DB-->>B: Other transaction hits unique conflict
    Note over A,B: Do not assume A always wins
```

For concurrent tests, create committed fixtures before launching two requests; use barriers/latches and finite timeouts to coordinate, then assert that **ultimately only one row** and the corresponding number of events exist. Do not enforce nondeterministic thread ordering with `Thread.sleep`.

### 18.3. Aborted Transactions on PostgreSQL

After an SQL error such as a unique violation inside a PostgreSQL transaction, the current transaction enters a failed state until rolled back (or rolled back to a valid savepoint). A test that tries to query immediately on the same transaction after `DataIntegrityViolationException` can hit `current transaction is aborted`.

**Do not mistake that for a query oracle bug.** End/roll back the failed transaction, then verify the final state from a new transaction or from API tests whose requests run in separate transactions.

## 19. Fixture Isolation: Test Rollback Is Not a System-Wide Cleanup Mechanism

There are three main strategies:

| Strategy | When to use | Limitations |
| --- | --- | --- |
| **Test transaction rollback** | Same-thread repository/JPA tests without needing to prove commit | Does not roll back other DB transactions, Kafka, HTTP, or caches |
| **Unique IDs + selective cleanup** | Service/API tests requiring commit where multiple tests share a DB | Must clean up in foreign-key order, avoid races, and ensure resources are truly owned by the test |
| **Dedicated DB/schema/container** | Destructive SQL, migrations, concurrency, or strict isolation | Startup and resource cost |

### Example of Cleaning Up Only Test-Owned Records

```sql
DELETE FROM outbox_events WHERE request_id = :requestId;
DELETE FROM enrollments WHERE request_id = :requestId;
DELETE FROM courses WHERE id = :courseId;
DELETE FROM learners WHERE id = :learnerId;
```

This is an illustrative cleanup shape; projects must use their actual transactions, foreign-key order, and dependent tables. Do not run `TRUNCATE ... CASCADE` on tables in a database used by multiple parallel tests. Never delete real user data or databases not dedicated to testing.

### Do Not Depend on Test Execution Order

A test must never assume an earlier test created `learnerId` or a later test will clean up for it. Each method creates its own fixtures or uses clearly designed immutable fixtures; IDs should be distinct and oracle queries should filter by those IDs.

### Spring Singletons and Caches Do Not Roll Back

`@Transactional` SQL rollback does not automatically reset mutable singleton fields, Spring Cache entries, static variables, or HTTP stub mappings. If a service caches results across two tests sharing the same `ApplicationContext`, the second test may read stale data even though the DB rolled back. Design statelessly, evict per business rules, separate namespaces, or reset resources properly in setup. Use `@DirtiesContext` intentionally, not as a default broom for all side effects.

## 20. Test Design Matrix by Transaction Goal

| What to verify | Should the test be transactional? | Entry point | Oracle |
| --- | --- | --- | --- |
| Repository mapping and in-transaction constraints | Can use rollback `@DataJpaTest` | Repository/JPA | Flush, clear, SQL errors; read inside tx |
| Service commits data itself | **No** outer test tx | Spring service bean via proxy | Query DB after service returns |
| Synchronous HTTP commits enrollment/outbox | **No** outer test tx | `MockMvc` or real HTTP | Response + DB after request |
| HTTP request on another thread sees fixture | Fixture must commit before request | `RANDOM_PORT` HTTP client | Server response + DB query |
| Service rollback on outbox error | Do not let test tx hide the boundary | Real API/service, scoped failure injection | No partial commit |
| `REQUIRES_NEW` writes audit | Explicitly verify independent transaction | Bean via Spring proxy | Audit row remains after outer rollback |
| `AFTER_COMMIT` listener | Requires application transaction to truly commit | Service/API | Post-commit side effect observed |
| Kafka delivery | Test DB tx is insufficient | Real Kafka publisher/consumer | Broker record, key, payload, consumer effect |
| Concurrent writes/locking | Two independent txs | Two requests/service calls | Constraints/versions and final state |
| Database fixture cleanup | Depends on test type | Ownership-based setup/teardown | No test data left behind |

## 21. Triaging Transaction Failures in Integration Tests

| Symptom | Suspect cause | Evidence to inspect |
| --- | --- | --- |
| `MockMvc` returns `201`, DB is empty after suite | `@Transactional` test rollback | Read DB from outside the test transaction after the method ends |
| Repository query sees row, but HTTP server returns `404` | Uncommitted fixture, different server thread | Test-managed tx, isolation, parent row visibility |
| Row remains despite test rollback | `REQUIRES_NEW`, different HTTP thread, unmanaged datasource | SQL logs, transaction owner, tx manager |
| Outbox has row, but enrollment does not | Wrong transaction boundary / separate outbox tx | Transaction managers, propagation, and FKs |
| Enrollment exists, but outbox is empty | Swallowed exception, outbox on different tx, publisher already processed it | Query by request ID, publisher lifecycle |
| `UnexpectedRollbackException` | Inner `REQUIRED` marked rollback-only | Swallowed exception, outer commit attempt |
| Rollback does not happen for checked exception | Default rollback rules | `rollbackFor` on service, exception type |
| `@Transactional` on method has no effect | Self-invocation, manually instantiated bean, proxy mismatch | Call path through Spring bean |
| `current transaction is aborted` | Prior SQL error in PostgreSQL tx | Roll back failed tx before querying |
| Kafka record appears despite DB rollback | Broker is outside the DB transaction | Producer/outbox design and broker probe |
| `AFTER_COMMIT` does not run in test | Default test transaction rollback | Check application commit and event phase |
| Failure occurs only when running full suite | Shared DB/cache, cached context pointing to stopped container | IDs, cache keys, container lifecycle |
| Failure when parallel execution is enabled | Transaction/concurrency, pool exhaustion, global cleanup | Separate txs, locks, pool metrics |
| Gradle/Maven build passes, but DB tests did not run | Task, tag/filter, profile, or Docker skip | Test counts, reports, and logs |

### Step-by-Step Investigation Process

1. Identify **who starts the transaction**: the test listener or a service proxy? Is `@Transactional` on the test class?
2. Identify the **thread** executing the request: synchronous `MockMvc` or a separate HTTP server thread; is there async execution?
3. Check **propagation**: does `REQUIRED` join, or does `REQUIRES_NEW` open independently?
4. Confirm which transaction manager and datasource are used: real PostgreSQL or an embedded database?
5. Check migrations/constraints before concluding a business bug.
6. Separate the moments of **flush**, **commit**, and **rollback**, and read the DB from an observation transaction after processing.
7. Evaluate side effects outside the transaction: Kafka, HTTP, caches, and background jobs.
8. Run the test standalone, within the suite, and repeatedly; inspect context caching, fixtures, and cleanup.

## 22. Practice Exercise: Fixing Three "False Green" Tests

A development team encounters three scenarios:

**Scenario A:** `@SpringBootTest + @AutoConfigureMockMvc + @Transactional` sends `POST` and queries the repository, finding the enrollment. After the test, the database is empty. A developer says, "The service committed because the test passed."

**Scenario B:** `@SpringBootTest(RANDOM_PORT) + @Transactional` inserts a learner in `@BeforeEach`, then sends an HTTP request, yet the server reports the learner does not exist. Querying from the test still finds the learner.

**Scenario C:** A service writes an enrollment in the default transaction, while `AuditWriter.recordAttempt` uses `REQUIRES_NEW`. When the test rolls back, the audit row remains and the next test hits a duplicate.

### Tasks

1. Identify who owns the transaction in A, B, and C.
2. Explain why each test produces a misleading result or unwanted data.
3. Determine the proper setup/test boundary fix.
4. Choose an oracle to prove the service **actually commits or rolls back**.
5. If the system publishes to Kafka after commit, what additional evidence does the test need?

### Suggested Answers

| Scenario | Root cause | Fix | Suitable oracle |
| --- | --- | --- | --- |
| A | `REQUIRED` service joined same-thread test transaction; rolled back at end of test | Remove `@Transactional` on the API integration test, use unique fixture IDs | Query PostgreSQL after request, verify enrollment/outbox |
| B | Fixture existed only in uncommitted test transaction; HTTP server runs on another thread | Seed in an independent transaction and commit before HTTP | Server handles request properly and DB holds expected state |
| C | `REQUIRES_NEW` committed the audit transaction independently | Accept semantics if business-intended, use unique attempt IDs and cleanup | Audit persists after outer rollback; verify policy compliance |

### Practice Extensions

1. Change the service from `REQUIRED` to `REQUIRES_NEW` and predict the behavior inside a `@Transactional` test.
2. Have the service invoke an internal `@Transactional` method and assert after commit; identify the bypassed proxy path.
3. Have the outbox writer throw a checked exception; compare default rollback against explicit `rollbackFor`.
4. Use `@BeforeTransaction`/`@AfterTransaction` to verify differences before and after rollback.
5. Test that the Kafka publisher sends only after DB commit; verify no publish after rollback per contract.
6. Issue two concurrent requests enrolling the same ID pair and assert the unique constraint and event count.
7. Enable parallel execution in an experimental suite; observe how whole-table cleanup corrupts other tests, then fix it with unique fixture IDs.

### Self-Check Questions

1. How does a test-managed transaction differ from an application-managed transaction?
2. Why does synchronous `MockMvc` typically share a transaction thread with a JUnit test?
3. When is `@Transactional` on a test appropriate, and when does it make commit conclusions unreliable?
4. How do `flush`, `clear`, and `commit` differ?
5. Why can `RANDOM_PORT` make uncommitted test fixtures invisible to requests?
6. Is `REQUIRES_NEW` rolled back when an outer test transaction rolls back?
7. How do `@BeforeEach` and `@BeforeTransaction` differ in execution timing?
8. How do `@Commit` and `TestTransaction.flagForCommit()` impact suite cleanup?
9. How can self-invocation strip away `@Transactional`?
10. Why do Kafka records and HTTP calls not disappear when PostgreSQL rolls back?
11. To verify an atomic transaction between enrollment and outbox, what fault must be injected and what must be asserted?
12. Can optimistic locking be verified using a single test transaction?

## 23. Transaction Test Review Checklist

- [ ] Identified the boundary under test: repository mapping, service transaction, or HTTP-to-DB commit.
- [ ] Know precisely whether a test-managed transaction is active.
- [ ] For synchronous `MockMvc`, accounted for a `REQUIRED` service joining the test transaction.
- [ ] For `RANDOM_PORT`, ensured fixtures are committed before requests on another server thread.
- [ ] Service is called through a Spring-managed proxy; no manual `new` or unintended self-invocation.
- [ ] Propagation (`REQUIRED`, `REQUIRES_NEW`, `NESTED`) and transaction managers are clearly understood.
- [ ] Did not place `@Transactional` on API tests when aiming to prove application commits that it would mask.
- [ ] When using `@Rollback`, `@Commit`, or `TestTransaction`, lifecycle and cleanup are properly accounted for.
- [ ] `@BeforeEach`/`@Sql` seed fixtures in the appropriate transaction; uncommitted data is not used for cross-thread HTTP.
- [ ] Distinguished `save/flush/clear` from `commit`.
- [ ] PostgreSQL Testcontainers runs the real engine with schemas from real migrations.
- [ ] Oracle queries run after the service/request by unique business key/request ID and outside the transaction under test when required.
- [ ] Success tests verify durable data; failure tests verify **no partial commit**.
- [ ] Checked/unchecked exceptions and rollback rules match the contract.
- [ ] PostgreSQL aborted transactions are rolled back before subsequent independent queries.
- [ ] Outbox is verified in the DB; Kafka delivery is verified via a dedicated broker when in scope.
- [ ] HTTP/cache/async side effects are controlled without assuming rollback alongside the DB.
- [ ] Concurrency tests use separate transactions, real constraints/versions, and finite timeouts.
- [ ] No whole-table cleanup under parallel execution; fixtures have unique IDs.
- [ ] Spring context caching and Testcontainers lifecycle are compatible.
- [ ] CI actually executes integration tests and retains test counts, failure logs, and sanitized correlation IDs.

## 24. Summary

**The transaction boundary between a test and application components determines what an integration test actually proves.** A `@Transactional` test can be great for verifying repository/JPA mappings and automatically rolling back fixtures, yet it can cause `MockMvc`/a `REQUIRED` service to run inside a **test-owned** transaction, letting assertions read uncommitted data and skip real production commit conditions. When using an HTTP server on another thread, the opposite happens: requests cannot see uncommitted fixtures, and test rollbacks do not undo data written by the server.

Choose transaction boundaries according to your goal; invoke Spring beans through real proxies; use PostgreSQL Testcontainers and real migrations; verify state **after the business transaction** using an oracle keyed by request/aggregate ID; and introduce failure branches to prove rollback and prevent partial commits. For `REQUIRES_NEW`, Kafka, HTTP, and asynchronous tasks, manage each transaction/resource separately rather than relying on test rollback. Only by combining JUnit, Spring TestContext, independent fixtures, and CI checks with clear evidence does an integration test suite become trustworthy for both functional correctness and business atomicity.
