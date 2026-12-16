# `@Transactional` in Tests and Assumptions About Rollback

## Learning Objectives

In integration testing, the `@Transactional` annotation often makes tests easy to write: create data, call a repository, run assertions, and let Spring roll back after the test finishes. Yet a conclusion like "the test has `@Transactional`, so every change is automatically undone" is **incorrect in many situations**. A test's transaction has a specific scope: it is bound to Spring TestContext, a transaction manager, and usually the current thread. An HTTP server running on another thread, `REQUIRES_NEW`, asynchronous tasks, message brokers, file systems, or independently committed transactions can all fall outside that rollback scope.

This lesson sits in the **Transactions** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, focusing on designing integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. The examples use JUnit 5, Spring TestContext, Spring Data JPA, Testcontainers, fixtures, transactions, and data isolation mechanisms to keep the test suite stable in CI.

After this lesson, you will be able to:

- Explain who initiates a transaction, when a transaction begins/ends, and when Spring TestContext rolls back.
- Distinguish a **test-managed transaction** from a **service's Spring-managed transaction** and independent transactions from another request or thread.
- Spot false assumptions about `repository.save()`, `flush()`, `clear()`, commit, and visibility from another connection.
- Choose appropriately among `@Transactional` tests, `@Rollback`, `@Commit`, `TestTransaction`, and explicit cleanup.
- Design tests for `@TransactionalEventListener(AFTER_COMMIT)`, `REQUIRES_NEW`, MockMvc, real HTTP, and side effects outside the database.
- Use PostgreSQL via Testcontainers to verify real transaction behavior, avoiding false positives caused by mocks or non-production-equivalent databases.

## 1. Which Transaction Is "The Test's Transaction"?

Suppose a test invokes a service:

~~~java
@Test
@Transactional
void createsOrder() {
    orderService.createOrder(...);
    assertThat(orderRepository.count()).isEqualTo(1);
}
~~~

Three different transaction kinds may appear here:

| Type | Who controls it | Example | Subject to default test rollback? |
| --- | --- | --- | --- |
| **Test-managed** | Spring TestContext, primarily via `TransactionalTestExecutionListener` | Test method annotated with `@Transactional` | **Yes**, if it belongs to the transaction opened by the listener |
| **Spring-managed** | `PlatformTransactionManager` via `@Transactional` on a bean/service | `OrderService.createOrder()` | **Yes if it joins the test transaction**; no if it opens an independent transaction |
| **Application-managed** | Code directly using `TransactionTemplate`/transaction manager, or transaction mechanisms outside the framework | A `TransactionTemplate.execute` block | Depends on propagation and the transaction actually opened |

What matters is **joining the same transaction**, not merely sharing the same annotation. When a service uses the default `REQUIRED` propagation, is called synchronously on the test's thread, and uses the same transaction manager, it usually joins the active test transaction. When the service runs in an independent transaction, rolling back the test method cannot undo the prior commit.

### Boundary Diagram

~~~mermaid
flowchart TD
    T["JUnit test method @Transactional"] --> L["Spring TestContext: begin test transaction"]
    L --> S["Call REQUIRED service on same thread"]
    S --> D["Repository / SQL inside test transaction"]
    D --> R["Spring TestContext: default rollback"]
    L --> N["Service REQUIRES_NEW via Spring proxy"]
    N --> C["Independent transaction: own commit/rollback"]
    L --> H["HTTP RANDOM_PORT or @Async"]
    H --> O["Different thread/transaction"]
    O --> E["Commits per application logic"]
    R -. "Does not auto-rollback" .-> C
    R -. "Does not auto-rollback" .-> E
~~~

In a multi-component integration test, a database rollback also **does not automatically revert** messages sent to Kafka/RabbitMQ, files written, emails sent, requests made to external APIs, or changes in another database. To control side effects, you need test fixtures/namespaces, cleanup mechanisms, outbox patterns, or appropriate compensation flows.

## 2. How Does Spring TestContext Manage Transaction Lifecycle?

Spring TestContext's `TransactionalTestExecutionListener` supports creating a **test-managed transaction** when a test method/class has a suitable `@Transactional` annotation and a transaction manager exists in the ApplicationContext.

Simplified per-method sequence:

~~~mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant T as Spring TestContext
    participant DB as Database
    J->>T: @BeforeTransaction
    Note over T: No test-managed transaction yet
    T->>DB: BEGIN test transaction
    J->>T: @BeforeEach
    J->>T: @Test
    T->>DB: INSERT / UPDATE / SELECT
    J->>T: @AfterEach
    T->>DB: Default ROLLBACK
    J->>T: @AfterTransaction
    Note over T: Test-managed transaction has ended
~~~

Key points:

- `@BeforeTransaction` and `@AfterTransaction` run **outside** the test-managed transaction; they are suited for verifying committed state before/after the test.
- `@BeforeEach` and `@AfterEach` typically run **inside** the test-managed transaction when the method is transactional. Data changes created there can also be rolled back.
- `@BeforeAll`/`@AfterAll` are not inside any individual test method's transaction; if you set up DB state there, you must clean it up separately.
- If a method is not transaction-managed, Spring TestContext does not roll back automatically simply because Spring Boot is used.
- `@Transactional` on a test method/class takes effect only when the test runs with Spring TestContext and a matching transaction manager. The test's ability to call a repository does not by itself prove the listener is managing a transaction.

### Defaults Across Test Styles

| Configuration | Default test method transaction | Consequence |
| --- | --- | --- |
| `@DataJpaTest` | Usually **has** a test-managed transaction, rolls back by default | Very convenient for testing JPA/repositories, but requires separate tests to observe commits |
| `@JdbcTest` | Usually has a transaction and rolls back by default | Tests SQL/JDBC with isolated data |
| `@SpringBootTest` | **Does not automatically create** a test transaction just from this annotation | Requests/services may commit normally |
| `@SpringBootTest + @Transactional` on test | Has a test-managed transaction | Synchronous `REQUIRED` services can join; verify thread/propagation |
| `@SpringBootTest(webEnvironment=RANDOM_PORT)` | Server handles requests over real HTTP connections | The test thread's transaction does **not** cover the server's request |

Annotations like `@DataJpaTest`/`@JdbcTest` target a test slice and do not prove that the full API, messaging, or external dependencies ran. Choose the testing layer according to the risk you want to verify.

## 3. Default Rollback, `@Rollback`, and `@Commit`

In a test transaction managed by Spring TestContext, **rollback is the default** even when the test passes. This can be overridden with:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.test.annotation.Commit;
import org.springframework.test.annotation.Rollback;
import org.springframework.transaction.annotation.Transactional;

class TransactionPolicyExamples {

    @Test
    @Transactional
    void defaultRollback() {
        // Changes in the test-managed transaction will roll back.
    }

    @Test
    @Transactional
    @Rollback(false)
    void commitsInstead() {
        // Spring TestContext commits the transaction when the method ends.
    }

    @Test
    @Transactional
    @Commit
    void alsoCommits() {
        // @Commit is equivalent to choosing commit instead of rollback.
    }
}
~~~

This snippet only illustrates annotations: the application still needs Spring TestContext/transaction manager configured properly. **Do not use `@Commit` just to "check that the data is still there"** while leaving the database dirty for the next test. If you need post-commit checks, use explicit fixtures and cleanup.

### Distinguishing Service Rollback Rules from Test Rollback Rules

- For an **application transaction**, the default rule usually rolls back on `RuntimeException` or `Error`; checked exceptions may not trigger rollback unless `rollbackFor` or a corresponding global policy is configured.
- For a **test-managed transaction**, Spring TestContext rolls back according to test policy, defaulting to **rollback even when assertions pass**; `@Rollback`/`@Commit` control this directly.
- Attributes such as `rollbackFor`/`noRollbackFor` on a test's `@Transactional` **do not replace** Spring TestContext's `@Rollback`/`@Commit`.

This distinction is easy to confuse: a test can pass and roll back, while the real service commits when invoked over HTTP. The test result only confirms the business logic **within the transaction opened by the test**.

### Some `@Transactional` Attributes Do Not Behave as You Might Expect in Tests

Spring TestContext officially supports a specific subset of `@Transactional` attributes for tests. You can use `value`/`transactionManager` to select the manager; `NOT_SUPPORTED` or `NEVER` propagation makes the test **run without a test-managed transaction**. Attributes such as isolation, timeout, readOnly, and rollbackFor/noRollbackFor should not be assumed to be applied by the listener the same way a proxy applies them when calling a service.

If you want to test business isolation or timeouts, place those configurations on the **real service/transaction**, execute the test across the corresponding boundary, and observe from independent connections. Do not slap `@Transactional(isolation=SERIALIZABLE)` onto a test method and conclude that the business transaction always runs at that isolation level.

## 4. Minimal Example with JUnit 5, JPA, and PostgreSQL

Let's build a small reservation entity to observe the difference between **executed SQL** and **committed data**.

### 4.1. Entity and Repository

~~~java
import jakarta.persistence.*;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

@Entity
@Table(name = "test_reservations")
public class ReservationEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "reservation_code",
            nullable = false,
            unique = true,
            length = 80)
    private String reservationCode;

    protected ReservationEntity() {}

    public ReservationEntity(String reservationCode) {
        this.reservationCode = reservationCode;
    }

    public Long getId() {
        return id;
    }

    public String getReservationCode() {
        return reservationCode;
    }
}

interface ReservationRepository
        extends JpaRepository<ReservationEntity, Long> {
    Optional<ReservationEntity> findByReservationCode(String code);
}
~~~

Illustrative PostgreSQL migration:

~~~sql
CREATE TABLE test_reservations (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    reservation_code VARCHAR(80) NOT NULL UNIQUE
);
~~~

In a learning environment, the migration should be applied via Flyway/Liquibase or the designated schema-creation mechanism. The example below assumes the table already exists and Hibernate can validate the mapping.

### 4.2. Test Proving Flushed SQL Can Still Roll Back

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import jakarta.persistence.EntityManager;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.transaction.AfterTransaction;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
@TestPropertySource(properties =
        "spring.jpa.hibernate.ddl-auto=validate")
class ReservationRollbackIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired ReservationRepository repository;
    @Autowired EntityManager entityManager;
    @Autowired JdbcTemplate jdbc;

    private String code;

    @Test
    void flushSendsSqlButTestStillRollsBack() {
        code = "RES-" + UUID.randomUUID();

        ReservationEntity saved =
                repository.save(new ReservationEntity(code));
        entityManager.flush();   // SQL is sent inside the transaction
        Long id = saved.getId();
        entityManager.clear();   // Drops first-level cache

        assertThat(repository.findById(id)).isPresent();
        Integer visibleInsideTest = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM test_reservations
                WHERE reservation_code = ?
                """, Integer.class, code);
        assertThat(visibleInsideTest).isEqualTo(1);
    }

    @AfterTransaction
    void rowIsAbsentAfterAutomaticRollback() {
        Integer afterRollback = jdbc.queryForObject(
                """
                SELECT COUNT(*) FROM test_reservations
                WHERE reservation_code = ?
                """, Integer.class, code);
        assertThat(afterRollback).isZero();
    }
}
~~~

To run this example, you need Spring Boot with `@ServiceConnection` (Spring Boot 3.1+), the dependencies `spring-boot-starter-data-jpa`, `spring-boot-starter-test`, `spring-boot-testcontainers`, Testcontainers PostgreSQL/JUnit, and the PostgreSQL driver. With `ddl-auto=validate`, the schema must be created beforehand by migrations or test setup.

**Step-by-step explanation:**

1. `@DataJpaTest` starts a test-managed transaction that rolls back by default.
2. `repository.save(...)` places the entity into the persistence context. Because `IDENTITY` is used, the SQL INSERT may execute early to obtain the ID.
3. `entityManager.flush()` ensures pending changes are sent to the database, **without committing**.
4. `entityManager.clear()` prevents `findById` from simply returning the object still sitting in the persistence context.
5. JDBC reads the row inside the same test transaction; this proves the data is present **inside the transaction**, not that the transaction has committed.
6. After the method ends, Spring TestContext rolls back. `@AfterTransaction` runs outside the test-managed transaction and proves the row no longer exists.

`@AfterTransaction` can run even if the test method fails, so fixtures must be designed not to dereference uninitialized variables if setup fails before assignment. In this single-test-method example, `code` is assigned before the write operation; when scaling to multiple tests, manage fixtures cleanly per method.

**A small but important consequence:** allocated sequence/identity values **are not necessarily reclaimed** on rollback. Never write tests expecting IDs to always be contiguous or reset to their initial values.

## 5. Save, Flush, Clear, Commit, and Rollback Are Distinct Steps

| Operation | Typical effect | Proves commit? |
| --- | --- | --- |
| `repository.save(entity)` | Persists/merges entity per Spring Data JPA; SQL may not have been sent yet | No |
| `repository.saveAndFlush(entity)` | Saves and flushes changes to the DB | No |
| `entityManager.flush()` | Synchronizes pending changes as SQL within the current transaction | No |
| `entityManager.clear()` | Detaches entities in the persistence context | No |
| `transactionManager.commit(...)` | Commits the real transaction if successful | Yes, within the scope of that transaction |
| Spring TestContext rollback | Reverts changes remaining within the test transaction | Does not apply to independently committed transactions |

**Flush does not mean commit.** A successful SQL INSERT after flush can still vanish when the transaction rolls back. Conversely, failures can surface only at commit—such as constraints declared `DEFERRABLE INITIALLY DEFERRED` in PostgreSQL or synchronization callbacks executing at commit time.

Therefore, `@DataJpaTest`'s default rollback **is insufficient to test all commit-time behavior**. If the risk lies in commit or after-commit events, use a test with a real commit followed by explicit cleanup.

### Misconception About the First-Level Cache

~~~java
repository.save(entity);
assertThat(repository.findById(entity.getId())).isPresent();
~~~

This snippet may merely read the entity managed in the persistence context. To **verify entity-column mappings**, flush, clear, and re-query; to **verify post-commit durability**, commit and then observe from an independent transaction/connection.

Even after `clear()`, if you remain in **the same transaction**, a fresh query can still see uncommitted changes made by that transaction. It does not prove another client can see the row.

## 6. MockMvc: When the Test and Controller Share a Thread

A `@SpringBootTest` using `MockMvc` typically executes the controller synchronously on the test's thread:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class ReservationMvcIT {
    @Autowired MockMvc mvc;

    @Test
    void postReservation() throws Exception {
        mvc.perform(post("/api/reservations")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"reservationCode":"RES-MOCK"}
                    """))
           .andExpect(status().isCreated());
    }
}
~~~

This is **an illustrative test method**: it assumes a `POST /api/reservations` controller, the corresponding MockMvc/JUnit/Spring imports, and real service/repository beans exist. If Spring Security is enabled, add authentication/CSRF per contract.

When the controller calls a `@Transactional(propagation=REQUIRED)` service **synchronously** with the same transaction manager, the service's transaction usually joins the transaction opened by the test. When the test method finishes, the listener rolls back: the simulated request returns `201`, yet the database retains no row.

This is handy for testing API mapping/service logic in isolation. However, it can **mask several problems**:

- Events emitted only after commit do not run because the test never commits.
- Constraints or callbacks triggered only at commit time remain unverified.
- Lazy loading may work accidentally because the transaction stays open throughout the test, even though in real execution the transaction ends before serialization.
- A service that normally commits at the end of a real request gets delayed until the end of the test transaction.
- Checking "row was created" via the repository on the same thread/transaction only proves in-transaction visibility.

Do not conclude that real HTTP requests will also roll back automatically just because a MockMvc test rolls back.

### When Should You Omit `@Transactional` from a MockMvc Test?

If your goal is to verify the service's real transaction boundary, after-commit events, commit-time failures, or cleanup after request completion, **do not open a transaction in the test**. Then the controller/service manages transactions just like normal application execution. The test must clean up committed rows and side effects.

## 7. `RANDOM_PORT`: Test Rollback Does Not Cross an HTTP Socket

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the test client sends requests to an embedded server listening on a random port. The server's HTTP handler typically runs on a thread different from the test thread. The test's transaction relies on thread-bound context, so it **does not encompass** the server request's transaction.

~~~mermaid
sequenceDiagram
    participant T as JUnit test thread
    participant M as Test transaction manager
    participant W as Web server thread
    participant D as PostgreSQL
    T->>M: BEGIN (if test is @Transactional)
    T->>W: HTTP POST /api/reservations
    W->>D: BEGIN application transaction
    W->>D: INSERT reservation
    W->>D: COMMIT
    W-->>T: HTTP 201 Created
    T->>M: ROLLBACK test transaction
    Note over D: Row committed by server still exists
~~~

Example of a real HTTP test, **without `@Transactional` on the test method**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.jdbc.core.JdbcTemplate;

@SpringBootTest(webEnvironment =
        SpringBootTest.WebEnvironment.RANDOM_PORT)
class ReservationHttpIT {
    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedHttpWriteNeedsExplicitCleanup() throws Exception {
        String code = "RES-HTTP-" + UUID.randomUUID();

        String json = """
                {"reservationCode":"%s"}
                """.formatted(code);

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:" + port
                        + "/api/reservations"))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(json))
                .build();

        try {
            HttpResponse<String> response =
                    HttpClient.newHttpClient().send(
                        request,
                        HttpResponse.BodyHandlers.ofString());

            assertThat(response.statusCode()).isEqualTo(201);

            Integer stored = jdbc.queryForObject(
                "SELECT COUNT(*) FROM test_reservations "
                        + "WHERE reservation_code = ?",
                Integer.class, code);
            assertThat(stored).isEqualTo(1);
        } finally {
            jdbc.update(
                "DELETE FROM test_reservations "
                        + "WHERE reservation_code = ?", code);
        }
    }
}
~~~

This example assumes a real API/DB with the table name and contract from section 4; the PostgreSQL test container must be configured in the ApplicationContext. If the test runs in a system with authorization, add valid test headers/tokens. The `finally` block ensures cleanup even if an assertion fails, though in systems with FKs/outboxes/messages, all related data must be cleaned up in the proper order.

**Do not add `@Transactional` to the test above for "automatic cleanup."** Even if you do, the test thread's transaction and the web server thread's transaction remain independent; explicit cleanup is what controls committed data.

## 8. Propagation: `REQUIRED` and `REQUIRES_NEW`

A service's propagation can completely change whether a test can roll it back.

### 8.1. `REQUIRED` Usually Joins the Test's Transaction

~~~java
@Service
class ReservationService {
    private final ReservationRepository repository;

    ReservationService(ReservationRepository repository) {
        this.repository = repository;
    }

    @Transactional // Propagation.REQUIRED is the default
    public Long create(String code) {
        return repository.save(
                new ReservationEntity(code)).getId();
    }
}
~~~

If this method is invoked via a Spring bean proxy on the same thread as a test-managed transaction and with the same transaction manager, it usually **joins** the test transaction. When the test rolls back, the row disappears. This is the expected behavior for `REQUIRED` propagation.

### 8.2. `REQUIRES_NEW` Has an Independent Transaction

~~~java
@Service
class ReservationAuditService {
    private final AuditRepository auditRepository;

    ReservationAuditService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAudit(String reference) {
        auditRepository.save(new AuditEntry(reference));
    }
}
~~~

This is an illustrative snippet; `AuditRepository` and `AuditEntry` are application components to be implemented. When calling `recordAudit()` **through a Spring proxy**, Spring suspends the current transaction and opens another transaction. If the method completes normally, the new transaction can commit **even though the outer test transaction later rolls back**.

For example, suppose a service creates an order inside the test transaction and then writes an audit record using `REQUIRES_NEW`. After the test rolls back:

- The order row in the outer transaction is rolled back.
- The audit row in the independent transaction **may still exist**.
- If the audit carries an FK pointing to the uncommitted order row in the outer transaction, behavior changes: the new transaction cannot see the uncommitted row and may suffer an FK violation, lock wait, or timeout.

Therefore, in propagation tests, fixtures must be designed around real commit order and FKs. To measure `REQUIRES_NEW` accurately, initialize committed parent rows beforehand in an independent transaction/fixture and clean up committed audit rows after the test.

**Proxy note:** Calling `this.methodAnnotatedRequiresNew()` from another method inside **the same bean** typically bypasses the Spring proxy, so the propagation annotation may not take effect. Transaction tests should invoke through real container-managed beans and, when needed, observe transactions at the database/connection level rather than relying solely on annotations.

### 8.3. Decision Table by Execution Path

| Call path | Joins the test transaction? | Rolled back when test ends? |
| --- | --- | --- |
| Repository called directly from `@Transactional` test | Usually yes | Yes |
| Synchronous `@Transactional(REQUIRED)` service, same thread/manager | Usually yes | Yes |
| `@Transactional(REQUIRES_NEW)` service via proxy | No, new transaction | No if the new transaction committed |
| `NOT_SUPPORTED` service via proxy | No, current transaction suspended | DB writes may auto-commit or use another transaction |
| `@Async` / thread pool | Does not inherit thread-bound test transaction | Not automatically rolled back |
| HTTP `RANDOM_PORT` | No, server uses its own thread/transaction | No |
| Message broker / object storage / external HTTP | Outside standard DB transaction | No |

"Usually yes" assumes a single matching `PlatformTransactionManager`, services sharing that manager, and no custom transaction logic. When multiple datasources/managers exist, determine precisely which transaction manager owns each resource.

## 9. `TestTransaction`: Controlling Commit/Rollback Inside a Test

Spring TestContext provides `TestTransaction` to control an active test-managed transaction. It is useful when a single method needs to:

1. Create data inside a test transaction.
2. **Really commit** to trigger after-commit listeners or observe from another connection.
3. Run assertions outside the just-committed transaction.
4. Clean up explicitly.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.test.context.transaction.TestTransaction;
import org.springframework.transaction.annotation.Transactional;

@Test
@Transactional
void explicitCommitForAfterCommitBehavior() {
    String code = "RES-COMMIT-" + UUID.randomUUID();

    ReservationEntity created = repository.save(
            new ReservationEntity(code));
    repository.flush();
    Long id = created.getId();

    assertThat(TestTransaction.isActive()).isTrue();

    TestTransaction.flagForCommit();
    TestTransaction.end(); // ends and commits current transaction

    assertThat(TestTransaction.isActive()).isFalse();
    assertThat(repository.findById(id)).isPresent();

    try {
        // Verify after-commit event, outbox, state from a new connection...
    } finally {
        repository.deleteById(id); // clean up committed data
    }
}
~~~

This snippet is a method placed inside a Spring test class with `ReservationRepository` injected and a DB configured. After `TestTransaction.end()`, repository methods may open their own transactions for reads/writes per Spring Data JPA configuration. When the project involves FKs/events/outboxes, clean up related resources as well; you can use `JdbcTemplate` or a dedicated cleanup service.

If you want to continue testing in a **new test-managed transaction** in the same method, call `TestTransaction.start()` after `end()`, then set the appropriate commit/rollback flag. `TestTransaction` manages only the transaction opened by Spring TestContext; it provides no way to roll back an HTTP request's transaction on another thread.

### Do Not Overuse Explicit Commits

Committing in tests carries a cost: you must clean up persisted data, external DB side effects, and state that could affect other tests. Keep most repository tests on default rollback, reserving real commits for behaviors that require them, such as:

- `@TransactionalEventListener(phase = AFTER_COMMIT)`.
- Constraints/callbacks triggered only at commit.
- Transaction visibility from an independent connection.
- Concurrent transactions and real isolation.
- API contracts with services that commit at request boundaries.

## 10. `AFTER_COMMIT` Events and Outbox: Why Rollback Tests Miss Bugs

Suppose a service publishes a domain event:

~~~java
@Service
class ReservationApplicationService {
    private final ReservationRepository repository;
    private final ApplicationEventPublisher events;

    ReservationApplicationService(
            ReservationRepository repository,
            ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Transactional
    public Long create(String code) {
        ReservationEntity saved = repository.save(
                new ReservationEntity(code));
        events.publishEvent(
                new ReservationCreated(saved.getId(), code));
        return saved.getId();
    }
}
~~~

A hypothetical listener:

~~~java
@Component
class ReservationEventListener {
    private final NotificationGateway gateway;

    ReservationEventListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    void afterCommit(ReservationCreated event) {
        gateway.notifyCreated(event);
    }
}
~~~

In a `@Transactional` test that rolls back by default, the `AFTER_COMMIT` listener **does not run** because no successful commit occurred. The test can pass even if the listener implementation is broken. If the business rule requires sending an event after commit, you must use a test with a real commit or invoke across a committing request boundary like production.

### Does Commit Guarantee Successful Message Delivery?

**No.** Database transaction commit and broker publishing are two independent resources unless the application coordinates them. A listener running after commit can fail while sending the message; the DB row remains committed. When event delivery must be guaranteed, consider a **transactional outbox**: the service writes business data and the outbox record in the same DB transaction, and a separate publisher delivers events from the outbox with retries/idempotency.

Integration tests should verify two layers:

- Inside the business transaction, the order/reservation and outbox are written atomically; rollback leaves neither behind.
- After commit, publisher/broker/consumer tests use Testcontainers or isolated test dependencies; messages are sent/consumed per contract, no events are lost, and duplicates are handled properly.

If using Kafka/RabbitMQ, do not use a shared development environment broker as a fixture. Use isolated namespaces/topics/queues/correlation IDs and polling with a deadline; avoid fixed `Thread.sleep` calls to "wait for events."

## 11. Asynchronous Tasks and Preemptive Timeouts

### 11.1. `@Async`, Schedulers, and Executors

Spring transactions are typically bound to the current thread via `TransactionSynchronizationManager`. When code runs inside `@Async`, `CompletableFuture.supplyAsync`, a thread pool, or a scheduled task, it does not automatically inherit the test-managed transaction.

~~~java
@Service
class ReportService {
    @Async
    public CompletableFuture<Void> createReportAsync(
            String reference) {
        // Executes on another thread.
        // Does not automatically join the transaction open on the test thread.
        return CompletableFuture.completedFuture(null);
    }
}
~~~

If that task uses a repository with its own transaction, it can commit. Moreover, it **cannot see uncommitted data** on the test thread depending on isolation/DB; tests can become flaky if an async worker reads a parent row inserted in a test-managed transaction that has not yet committed.

The solution is to build committed fixtures before starting the task, use synchronization primitives with a deadline, and clean up committed data afterward. Do not enable transactions on the test just to avoid managing threads.

### 11.2. Timeouts Running the Test on Another Thread Can Break Rollback Assumptions

A subtle trap: JUnit Jupiter's `assertTimeoutPreemptively(...)` executes the tested lambda in a **separate thread**. The transaction Spring TestContext bound to the test method's thread **does not automatically appear on this separate thread**. Therefore, service/repository operations inside the callback can commit outside the test transaction, even though the test method is annotated with `@Transactional`.

Example to **avoid** when the callback writes to the database:

~~~java
@Test
@Transactional
void riskyTimeoutExample() {
    assertTimeoutPreemptively(
            Duration.ofSeconds(2),
            () -> reservationService.create("RES-TIMEOUT"));
}
~~~

Similarly, `@Timeout` configurations that execute on a separate thread (e.g., `threadMode = SEPARATE_THREAD`) require careful evaluation. For DB operations inside a test-managed transaction, prefer timeouts that do not move execution to another thread where appropriate, and configure driver/client/DB-level timeouts for real I/O. If you must test concurrent behavior, explicitly design separate transactions per worker rather than relying on the test thread's rollback.

## 12. Negative Tests: SQL Errors, Rollback-Only, and Aborted Transactions

An integration test checking FKs/uniques is often written like:

~~~java
@Test
void duplicateCodeFails() {
    repository.saveAndFlush(
            new ReservationEntity("RES-DUP"));

    assertThatThrownBy(() ->
            repository.saveAndFlush(
                new ReservationEntity("RES-DUP")))
            .isInstanceOf(DataIntegrityViolationException.class);
}
~~~

In PostgreSQL, after a statement triggers a constraint violation, the current transaction typically stays in an aborted state until rollback. Do not continue querying inside **the same transaction** to assert that "the old row still exists":

~~~java
// Prone to transaction-aborted errors on PostgreSQL:
assertThat(repository.count()).isEqualTo(1);
~~~

Instead, isolate negative tests into their own transactions, let the failed transaction roll back, and use a clean transaction/connection to read back the state. If you need to verify that a service rolled itself back on exception, test through an independent API/service transaction and assert after the request finishes.

Another common confusion: a service may mark a transaction **rollback-only** after catching an exception, causing the test method not to see the original exception yet receive `UnexpectedRollbackException` when trying to commit. Test exception propagation paths and rollback behavior per contract; never "swallow" exceptions just to make a test green.

**For FKs and uniques:** verify constraints in a real database via JDBC/repository, and also verify the API returns the proper business error (e.g., `409 Conflict`) without emitting a success event. Seeing an exception at the repository layer alone does not prove HTTP error mapping is right.

## 13. Defining Isolation and Concurrency at the Right Layer

Test transaction rollback is different from database isolation.

Common SQL isolation levels (enforcement varies by DB):

| Isolation | General meaning | Risk to test |
| --- | --- | --- |
| `READ_UNCOMMITTED` | Allows low isolation depending on DB | Dirty reads if the DB actually permits them |
| `READ_COMMITTED` | Does not read uncommitted data | Non-repeatable reads, phantoms, and lost updates can occur depending on protocol |
| `REPEATABLE_READ` | Repeated reads in a transaction are more stable | Write conflicts, serialization anomalies depending on DB |
| `SERIALIZABLE` | Outcomes equivalent to a serial schedule guaranteed by the DB | Serialization failures requiring retries |

Do not try to verify concurrency with two sequential repository calls inside **one** test-managed transaction: they do not simulate two independent clients.

Example of booking the last remaining seat:

1. Two clients send concurrent requests.
2. Each transaction reads the remaining seat count.
3. Both attempt to write.
4. Database/locking/versioning must guarantee total seats sold never exceed available seats.

Proper testing requires two distinct transactions/connections, committed fixture data, synchronization to force contention, and a deadline to prevent CI hangs. You can use `@Version`/optimistic locking or `SELECT ... FOR UPDATE` depending on architecture. Observe the final state from a third connection after both complete.

### Rollback Does Not Reclaim Consumed IDs/Sequences

PostgreSQL sequences are not transactionally rolled back in the sense of returning consumed IDs. Therefore, tests must not assert that after a rollback, the next created record will reuse the old ID or increment by exactly one. This is a classic source of flakiness when tests run in parallel.

## 14. `@Sql`, Fixtures, and Changes Outside the Test's Transaction

`@Sql` is convenient for seeding and cleanup, but you need to know which transaction the script runs in. Example:

~~~java
@Sql(
    scripts = "/fixtures/reservations-seed.sql",
    executionPhase = Sql.ExecutionPhase.BEFORE_TEST_METHOD
)
@Test
@Transactional
void readsSeed() {
    // Query fixture data.
}
~~~

Under Spring TestContext's default transaction resolution, `@Sql` can join an existing transaction where appropriate; if the script must run in its own transaction and commit before the test, configure isolated mode explicitly:

~~~java
@Sql(
    scripts = "/fixtures/reservations-seed.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED
    )
)
@Test
@Transactional
void readsCommittedSeed() {
    // Seed may already be committed in an independent transaction.
}
~~~

**Practical warning:** An `ISOLATED` fixture can persist **after the test transaction rolls back**, because the seed script committed. You must have separate cleanup or isolation via schema/container. Do not simply enable `@Sql` and assume every seeded row will vanish automatically.

### `@DirtiesContext` Is Not Database Cleanup

`@DirtiesContext` marks the ApplicationContext as no longer reusable; its job is not to delete data in databases, object storage, or message brokers. Using this annotation to cure dirty data typically slows down the test suite without solving the root cause.

### Data Isolation Strategies

| Strategy | When suitable | Limitations |
| --- | --- | --- |
| Test transaction + default rollback | Synchronous repository/JPA tests not needing commits | Does not cover side effects/independent transactions |
| UUID/test namespace + cleanup in `finally`/`@AfterEach` | Real HTTP, committing services | Must clean up FKs/outboxes/resources properly |
| Dedicated database/schema per test class/suite | Migrations, concurrency, many related tables | Initialization cost |
| Isolated Testcontainers database/broker | Real DB dialect and messaging in CI | Startup/container cost |
| `@Sql` cleanup in an independent transaction | Data committed outside the test transaction | Must know execution order, FKs, and propagation |
| Controlled migration/truncate reset of fixtures | Isolated group of tests on a dedicated schema | Never perform on a shared DB |

Never run whole-database cleanup unless the database environment **truly belongs exclusively to the test**. Prefer deleting by fixture ID/correlation ID or creating a dedicated schema/container.

## 15. Testing Transactions Across the Full API → Service → DB → Messaging Flow

A complete integration test suite should have at least two groups:

### 15.1. Fast Repository/Mapping Tests

- `@DataJpaTest` + PostgreSQL Testcontainers.
- Default rollback for insert/update/query and mapping tests.
- `flush()`/`clear()` when testing SQL round-trips rather than the persistence context.
- Separate negative tests for FK/unique/NOT NULL so aborted transactions roll back cleanly.
- Tests with real commits when verifying deferred constraints or transaction lifecycles.

### 15.2. Real Request Behavior Tests

- `@SpringBootTest + @AutoConfigureMockMvc` when testing MVC/service/DB without needing a socket.
- `RANDOM_PORT` + real HTTP client when the contract involves server/container/network behavior.
- Do not open a test transaction if the goal is to observe service commits, after-commit events, or failure paths outside the transaction.
- After the response, query from a new transaction/connection to verify committed data.
- Use Testcontainers for dependent databases/brokers; if an outbox exists, verify it in the same transaction as business writes.
- Clean up all rows, queue/topic namespaces, object storage keys, and side effects created by the test.

### Test Design Matrix

| Scenario | How to test | Key assertion |
| --- | --- | --- |
| JPA save called inside test transaction | Rollback `@DataJpaTest` | SQL/fields correct after flush/clear; row gone after rollback |
| `REQUIRED` service joins transaction | Synchronous `@SpringBootTest + @Transactional` | Data visible in test, rolled back within expected scope |
| `REQUIRES_NEW` service commits independently | Test with Spring bean proxy, separate transaction | Independent row persists after outer rollback; cleaned up |
| POST via `RANDOM_PORT` | Real HTTP, not relying on test rollback | Row commits and is cleaned up via fixture key |
| `AFTER_COMMIT` listener | `TestTransaction` commit or request commit | Event emitted only after commit, valid payload |
| Request returns error after DB write | Real API/service transaction | No committed success row/outbox after rollback |
| Message broker disconnected | Service + controlled failing broker/container | Retry/outbox obeys contract; DB is not assumed to auto-rollback |
| Two competing requests | Two independent transactions | No overbooking, proper status/error, consistent final DB |
| Test uses preemptive timeout | Targeted test on thread-bound context | Does not silently commit data from another thread |

## 16. Signs That Tests Are Giving Misleading Results

### Sign 1: Tests Pass, Yet Production Loses Events

**Possible cause:** Tests run in a default-rollback transaction, so the `AFTER_COMMIT` listener never executes. Tests only assert rows visible inside the transaction.

**Fix:** Add integration tests with real commits and isolated broker/outbox tests; assert post-commit events via a consumer or outbox.

### Sign 2: Another Test Fails Because a Reservation Code Already Exists

**Possible cause:** A `REQUIRES_NEW` service, a real HTTP request, or an `@Sql(ISOLATED)` script committed while the author assumed the test rolled everything back.

**Fix:** Use unique codes/IDs, identify the transaction boundary, and clean up in a separate transaction or use an isolated database/schema.

### Sign 3: MockMvc Passes, `RANDOM_PORT` Fails

**Possible cause:** The synchronous controller in MockMvc joined the test's transaction, whereas the HTTP server uses a different thread/transaction; code relied on lazy loading, uncommitted seeds, or commit events.

**Fix:** Create committed fixtures when requests must read them, verify real service transactions and DTO mapping outside the persistence context, and add `RANDOM_PORT` tests.

### Sign 4: After Asserting a Unique Violation, Every Subsequent Query Fails

**Possible cause:** The PostgreSQL transaction was marked aborted after the constraint violation.

**Fix:** Roll back the failed transaction before querying; isolate negative tests and use a fresh transaction to verify final state.

### Sign 5: Passes Alone, Fails When Run in Parallel

**Possible cause:** Multiple tests share fixed codes, shared topics, shared fixture rows, or rely on ID/sequence ordering.

**Fix:** Per-test namespaces, independent fixtures, appropriate containers/schemas, polling with deadlines, and precise cleanup.

## 17. Practice Exercise

**Context:** A reservation application exposes `POST /api/reservations`; the service writes to `test_reservations` and then publishes `ReservationCreated` via an after-commit listener or transactional outbox. The database is PostgreSQL, and the test environment uses Testcontainers.

Implement the following:

1. Write `ReservationRepository` and a migration containing a unique constraint on `reservation_code`.
2. Use `@DataJpaTest` to save a reservation, `flush()`/`clear()`, and assert a JDBC query sees the row inside the transaction; use `@AfterTransaction` to prove default rollback.
3. Write a test where a `REQUIRED` service is called from a `@Transactional` test method; verify why the row rolls back when the test finishes.
4. Write a test for a `REQUIRES_NEW` service through a Spring proxy; observe the independent committed row, then clean it up in a separate transaction.
5. Write an HTTP test via `RANDOM_PORT`; assert `201` and that the DB holds the row **after the request**, cleaning up by the fixture's ID/unique code.
6. Write an `AFTER_COMMIT`/outbox event test using a real commit; assert no success event is emitted when the transaction rolls back.
7. Write a negative unique conflict test: verify the failed transaction leaves no committed row/outbox, and do not continue querying inside the aborted PostgreSQL transaction.
8. Run repeatedly or in parallel with isolated namespaces; do not rely on contiguous IDs or data from other tests.

**Completion criteria:** You can explain and prove by assertion the difference between **flushed SQL**, a **rolled-back test transaction**, and a **committed application transaction**. All committed test data/events are properly cleaned up; the test suite is order-independent.

## 18. Pre-Review Checklist

| Question | Expected evidence |
| --- | --- |
| Have you verified whether a test-managed transaction is active? | Proper annotations + Spring TestContext/transaction manager, or `TestTransaction.isActive()` |
| Do you know if the test defaults to rollback or commit? | Explicit `@Rollback`/`@Commit`/test configuration |
| Have you distinguished flush from commit? | SQL assertions inside transaction and state checks after commit/rollback |
| Does the test use MockMvc or real HTTP? | Thread/transaction boundaries documented, cleanup matches |
| Can service propagation create an independent transaction? | `REQUIRES_NEW` and proxy invocation tested |
| Are there async/thread-pool tasks? | Committed fixtures, finite deadlines, not relying on test rollback |
| Are there `AFTER_COMMIT`/outbox listeners? | Tests with real commits and verified side effects |
| Are there negative SQL tests on PostgreSQL? | Failed transaction rolls back before reading new state |
| Is committed data cleaned up? | Unique IDs/namespaces, SQL/service cleanup, FK order respected |
| Are `@Sql` isolated scripts or non-transactional setups used? | Scope of fixture commits and cleanup known |
| Did you avoid preemptive timeouts stripping thread-bound transactions? | Intentional timeout/transaction boundaries chosen |
| Are production-equivalent DBs/brokers used? | Testcontainers or isolated test dependencies |
| Did you avoid contiguous-ID assertions and shared data? | UUID fixtures, runs independently and in parallel |

**Remember:** `@Transactional` on a test method is a tool for **managing the test's transaction within a defined scope**, not a promise that every change made by the application will roll back. Identify the **thread, transaction manager, propagation, commit timing, and affected resources**, then verify at the appropriate boundary: repository/JPA, real HTTP, post-commit database, outbox, and broker.
