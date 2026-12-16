# Verifying Real Commits and Post-Commit Side Effects

## 1. Core Problem: Saving Successfully Does Not Mean Data Is Committed

A test calls `orderRepository.saveAndFlush(order)`, queries it back, sees the order, and passes. Yet when an HTTP request or Kafka consumer runs in another transaction, it cannot read the order. Another test sees `POST /orders` return HTTP 202 and concludes the order was saved and the event reached Kafka; in reality, the database may have only just written the outbox row while the publisher has sent nothing yet. Yet another test mocks `KafkaTemplate.send(...)`, verifies the method was called, and assumes the user received a notification, even though the broker is disconnected.

These three examples share the same reasoning flaw: **confusing a called operation, flushed data, a committed transaction, and an actually completed side effect**.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, we learn how to design integration tests that verify real interactions across **APIs, services, databases, messaging, and external dependencies**. Our toolkit includes **JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation** so the suite stays reliable in CI. This lesson in the **Transactions** chapter focuses on **verifying real commits and post-commit side effects**.

After this lesson, you will be able to:

- Distinguish `save`, `flush`, `commit`, `rollback`, visibility from another transaction, and confirmation of external effects.
- Design assertions that verify **committed state** on real PostgreSQL rather than reading uncommitted data from the persistence context.
- Understand Spring TestContext's test-managed transaction and why a test thread's rollback does not roll back an HTTP server thread or Kafka worker thread.
- Use `TestTransaction`, `TransactionTemplate`, `@Commit`, or independent transactions **for their intended purposes**.
- Analyze `TransactionSynchronization.afterCommit`, `@TransactionalEventListener`, transaction propagation, and their limits.
- Write integration tests for **transactional outbox**, Kafka delivery, HTTP side effects, retries, and idempotency.
- Design ownership-scoped fixtures/cleanup, bounded polling, and tests reliable under parallel CI execution.

**Rule:** a claim such as "the order was committed" or "the event was processed" must be backed by **evidence observable from an independent boundary**, not by the fact that a method named `save`, `publish`, or `send` was invoked.

## 2. Running Example: Order, Outbox, Kafka, and Inventory

Suppose the Order application follows this journey:

1. Client sends `POST /orders`.
2. `OrderService` creates an order with status `PENDING` and an `order.created` outbox record within **the same PostgreSQL transaction**.
3. The service commits the transaction, and the API returns `202 Accepted`.
4. The outbox publisher reads committed events and sends `order.created` to Kafka.
5. The Kafka consumer reads the event and calls the Inventory HTTP API to reserve stock.
6. Once Inventory accepts, the consumer commits the order status as `CONFIRMED`.

```mermaid
flowchart LR
    CLIENT["HTTP client"] --> API["Order API"]
    API --> TX["OrderService transaction"]
    TX --> DB[("PostgreSQL: orders + outbox")]
    DB --> PUB["Outbox Publisher"]
    PUB --> K[("Kafka broker")]
    K --> CON["Reservation Consumer"]
    CON --> INV["Inventory HTTP API"]
    CON --> DB
```

**There are multiple milestones to distinguish**, not a single "success":

| Milestone | What is proven? | What is NOT yet proven |
| --- | --- | --- |
| `repository.save()` returns an object | Java/JPA manipulated the entity as of that moment | SQL executed, transaction committed |
| `saveAndFlush()` completes | Required SQL was flushed and constraints may have been checked by the DB | Transaction committed, other consumers see the data |
| Spring transaction manager completes commit | Transaction containing order/outbox committed if no commit error occurred | Kafka received it, Inventory reserved stock |
| Another transaction queries and sees order/outbox | Committed data is visible under the isolation/replica path used | Event reached the broker |
| Producer receives Kafka broker acknowledgement | Broker recorded the produce per acks/producer config | Consumer processed the business effect |
| Consumer commits state `CONFIRMED` | Workflow in DB reached the expected business state | External provider has zero duplicate side effects unless verified |

When writing a test, pick the **furthest milestone you are allowed to claim**. A repository test may stop at constraints/SQL; a service atomicity test must verify commit/rollback; a full-flow integration test must go further to the consumer outcome.

## 3. Transaction Lifecycle: Flush, Commit, Rollback, and Visibility

A typical PostgreSQL transaction proceeds through these steps:

```mermaid
sequenceDiagram
    participant T as Application transaction
    participant EM as JPA EntityManager
    participant DB as PostgreSQL
    participant R as Another reader transaction
    T->>EM: save(order)
    EM->>DB: INSERT on flush (timing depends on config)
    Note over T,DB: SQL ran, but TX is still open
    R->>DB: SELECT order under READ COMMITTED
    DB-->>R: Cannot see uncommitted row
    T->>DB: COMMIT
    DB-->>T: Commit succeeds
    R->>DB: Fresh SELECT
    DB-->>R: Sees committed row
```

### 3.1. What Does `save()` Do?

In Spring Data JPA, `save()` may `persist` or `merge` an entity in the persistence context. Depending on the ID strategy, flush mode, and provider, SQL may execute immediately or be deferred. **Never infer a commit from `save()` returning.**

### 3.2. What Does `flush()` Do?

`EntityManager.flush()` and `repository.saveAndFlush()` request synchronizing pending changes with the database **within the current transaction**. SQL is typically sent and non-deferred unique/FK/NOT NULL constraints may be checked, yet the transaction can still roll back. Some PostgreSQL constraints can be deferrable and only fail at commit; therefore, even a successful `flush` does not prove **all commit-time constraints** passed.

### 3.3. What Does `commit()` Do?

Commit is the step that ends a transaction successfully, turning its changes into committed state according to transaction isolation and database rules. Tests should observe results via **an independent connection/transaction** after the transactional operation finishes.

### 3.4. Is Reading from Another Connection Guaranteed to See It?

Under PostgreSQL `READ COMMITTED`, each statement takes a snapshot of committed data as of the start of the statement. After the writer commits, a **new statement** from a standard reader can see that data. However, under `REPEATABLE READ`/`SERIALIZABLE`, a reader transaction started before the commit retains its older snapshot; reading through a replica also depends on replication lag. Thus, an assertion that "the row is absent" must distinguish uncommitted state from a **stale reader snapshot or lagging read replica**.

When testing commits on a PostgreSQL primary, typically open a fresh reader connection with `READ COMMITTED`, rather than holding an old test transaction open and querying repeatedly.

### 3.5. Rollback and Side Effects

Rollback reverts only changes **inside that transaction**. An HTTP request already sent to Inventory, a Kafka record already accepted by the broker, or an email already sent is not automatically rolled back by PostgreSQL. Likewise, a database operation using `REQUIRES_NEW` that has already committed can remain even if the outer transaction rolls back.

## 4. Designing Assertions Around Evidence Rather Than API Names

| What you want to claim | Appropriate assertion | Insufficient assertion |
| --- | --- | --- |
| Entity holds valid data | Assert fields on the domain object | Setting fields yourself and claiming persistence |
| SQL/constraints work | Flush and observe DB/exceptions on real PostgreSQL | Mocking repository `save` |
| Transaction committed | Query from an independent reader **after completion** | `saveAndFlush`, `entityManager.find` in the same persistence context |
| Two tables written atomically | Induce failure intentionally, assert both exist or neither exists post-transaction | Asserting one row exists in the same TX |
| Outbox event persisted | Query committed outbox row | `eventPublisher.publishEvent` was called |
| Broker received event | Producer acknowledgement or consumer reading from real broker | Only verifying mock `KafkaTemplate.send()` |
| Consumer processed event | Observe committed business state, idempotency record, or corresponding outbound effect | Broker received message, but consumer never ran |
| HTTP side effect occurred | HTTP stub request journal or provider test API/DB state | Only asserting client method was called |
| Retries do not duplicate effects | Two attempts with the same key, one business effect | One final successful response |

**No single universal assertion proves everything.** Choose an observation source external to whatever is mutating state: an uncommitted JPA object cannot be evidence for a database commit; a fake event publisher cannot prove Kafka delivery.

## 5. Big Trap: `@Transactional` on a Spring Test Rolls Back by Default

Spring TestContext can create a **test-managed transaction** when a test runs with `@Transactional` and a suitable transaction manager. With `@DataJpaTest`, Spring Boot typically configures tests as transactional by default; the test transaction rolls back after the method unless instructed to commit.

```java
@DataJpaTest
class OrderRepositoryIT {
    @Autowired OrderRepository orders;
    @Autowired EntityManager entityManager;

    @Test
    void givenOrder_whenFlush_thenCanReadInsideTestTransaction() {
        String externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
        entityManager.clear();

        Order actual = orders.findByExternalId(externalId).orElseThrow();
        assertThat(actual.getStatus()).isEqualTo(OrderStatus.PENDING);
    }
}
```

**What is proven:** JPA insert/query and constraints up to flush inside the test's transaction.

**What is NOT proven:** that a consumer/HTTP request running in another transaction sees the row; that the writer committed; or that after-commit callbacks executed. When the test ends, the row is normally rolled back.

### 5.1. Clearing the Persistence Context Does Not Create an Independent Transaction

`entityManager.clear()` forces subsequent reads not to pull entities from the first-level persistence context, yet the transaction is still the **open test transaction**. It can read its own uncommitted changes. `flush` + `clear` is great for checking SQL/mappings, **not for testing committed visibility**.

### 5.2. When to Use `@Commit` and `@Rollback(false)`?

You can override the rollback policy using `@Commit` or `@Rollback(false)` in Spring-managed tests. However:

```java
@DataJpaTest
@Commit
class CommitInsteadOfRollbackIT {
    // The test-managed transaction will commit instead of rolling back,
    // per the corresponding transaction manager configuration.
}
```

This annotation changes how Spring **ends the test transaction**; it does not ensure that an assertion executed **before the test ends** observed a commit. It also leaves real data in the test database, requiring explicit isolation/cleanup. Do not sprinkle `@Commit` across the whole suite just to "check commits."

### 5.3. Which Transaction Do `@BeforeEach` and `@AfterEach` Run In?

With a Spring test-managed transaction, the transaction lifecycle typically begins before JUnit's `@BeforeEach` and ends after `@AfterEach`, due to coordination between Spring TestContext and JUnit callbacks. Thus, fixtures created in `@BeforeEach` can reside inside the test transaction; `@BeforeAll`/`@AfterAll` should not be assumed to run inside any individual test's transaction.

Spring also offers `@BeforeTransaction` and `@AfterTransaction` for code running **outside** the test-managed transaction; these are useful when intentionally inspecting data before or after commit/rollback.

## 6. Controlling the Test Transaction with `TestTransaction`

Spring TestContext provides `TestTransaction` to control an **active test-managed transaction**. Example:

```java
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class CommitVisibilityIT {
    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void givenOrder_whenTestTransactionCommits_thenIndependentReadSeesIt() {
        String externalId = "it-" + UUID.randomUUID();
        assertThat(TestTransaction.isActive()).isTrue();

        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Ends the test-managed TX with a commit.

        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

This example assumes a real PostgreSQL Testcontainers datasource is registered on the class/suite, the schema is ready, and `TestTransaction` operates against the test transaction manager. After `TestTransaction.end()`, the test thread **no longer has that test-managed transaction**; `JdbcTemplate` queries as a separate operation per configuration, allowing observation of the committed row. If needed, call `TestTransaction.start()` to start another test transaction; do not call `end()` when `isActive() == false`.

**Caveat/cleanup:** this test intentionally commits data. It must use a disposable DB/schema or clean up the exact rows and dependent relationships, rather than relying on end-of-test rollback. If the commit itself fails, `end()` may throw an exception, and the test must surface that as a real commit error.

### 6.1. Need `@AfterTransaction` to Verify After Commit?

Another pattern pairs `@Commit` with `@AfterTransaction` to inspect data after the test-managed transaction finishes:

```java
@DataJpaTest
class CommittedOrderIT {
    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;
    String externalId;

    @Test
    @Commit
    void createsOrder() {
        externalId = "it-" + UUID.randomUUID();
        orders.saveAndFlush(OrderFixtures.pendingOrder(externalId));
    }

    @AfterTransaction
    void checkCommittedOrder() {
        if (externalId == null) return; // Demo uses a single test method.
        Integer count = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        );
        assertThat(count).isEqualTo(1);
    }
}
```

This illustrates the transaction callback style, requiring proper class/lifecycle design for multiple test methods and cleanup of committed data. `@AfterTransaction` runs outside the corresponding test transaction, making it suitable for proving visibility from an independent operation. With multiple methods or parallel execution, never store shared state in static fields; give each test its own identifier and clear scope.

### 6.2. When to Avoid `TestTransaction`?

In API tests using `@SpringBootTest(RANDOM_PORT)`, the server thread has its own transaction; manipulating `TestTransaction` on the JUnit thread **does not control the HTTP request's commit**. Verify the HTTP response, committed DB state, and side effects directly rather than calling `TestTransaction.end()` to "commit on behalf of" the server.

## 7. PostgreSQL Testcontainers: Right Database, Schema, and Reader Required

To prove commit/rollback behavior under the right database dialect, tests need a real PostgreSQL instance instead of mocked repositories or an embedded DB with different semantics.

```java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class OrderPersistenceIT {
    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProps(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired OrderRepository orders;
    @Autowired JdbcTemplate jdbc;
}
```

This snippet is an infrastructure skeleton with no test methods. Add Spring Boot Test, Spring Data JPA, Testcontainers JUnit Jupiter/PostgreSQL, JDBC driver, JUnit, and assertion dependencies; schema/migrations must match the application.

- `@AutoConfigureTestDatabase(replace = NONE)` prevents the test slice from replacing the target datasource with an embedded database.
- `@DynamicPropertySource` supplies the runtime JDBC URL/username/password; never hardcode `localhost:5432`.
- Production migrations should run for real if the test verifies schema state; do not silently substitute `ddl-auto=create-drop` for Flyway/Liquibase when migration behavior is in scope.
- When using a PostgreSQL primary to verify commits, the reader must query **the exact same database and schema**. A read replica datasource can lag and cause false conclusions about failed commits.
- Use the mapped port from `POSTGRES.getJdbcUrl()` when the application runs in the host JVM; if the application runs inside another Docker container, use the appropriate Docker network address.

### 7.1. Fixture Transactions Must Also Commit Across Threads

If `@BeforeEach` creates an `Order` inside an uncommitted test-managed transaction and the HTTP server thread needs to read that order, the server thread may **not see** the row. Commit fixtures via `TransactionTemplate`/an independent setup transaction, or create fixtures via the API itself and wait for the operation to commit. Never patch around this by disabling isolation or adding `Thread.sleep`.

## 8. Atomicity: Order and Outbox Must Commit Together or Roll Back Together

A transactional outbox stores the order and the event to be published in **the same database transaction**:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public OrderId create(CreateOrder command) {
        Order order = orders.save(
            Order.pending(command.externalId(),
                          command.sku(),
                          command.quantity())
        );
        outbox.save(
            OutboxEvent.orderCreated(order.getId(),
                                    UUID.randomUUID())
        );
        return new OrderId(order.getId());
    }
}
```

This is a Java/Spring Data JPA example in the Order domain. Conditions for sharing **the same transaction**: both repositories share the same transactional datasource/transaction manager and are called properly through the `@Transactional` proxy. If one repository uses a different datasource/transaction manager, or uses `REQUIRES_NEW`/async side effects, merely seeing the `@Transactional` annotation **does not prove atomicity**.

### 8.1. Testing the Happy Path and Real Commit

To invoke the service **outside a test-managed transaction**, use `@SpringBootTest` without `@Transactional` on the test, then read back via JDBC:

```java
@SpringBootTest
class OrderTransactionIT {
    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void givenValidOrder_whenCreating_thenOrderAndOutboxAreCommitted() {
        String externalId = "it-" + UUID.randomUUID();

        OrderId id = service.create(
            new CreateOrder(externalId, "BOOK-1", 2)
        );

        Integer orderCount = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class, externalId
        );
        Integer outboxCount = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
            Integer.class, id.value().toString()
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
```

This test assumes repositories/schemas/DTOs and real PostgreSQL are configured. When the test is not inside any transaction, a standard `@Transactional` service opens and commits its own transaction before returning; a new query can then see the data. If an outbox publisher runs concurrently and deletes/marks records immediately after commit, the outbox count assertion must either control the publisher **out of scope** or check an event ledger state instead of assuming the row always stays intact.

### 8.2. Testing Rollback When the Outbox Insert Fails

Induce an error **in the real database** (such as a unique or CHECK constraint on the outbox) so the transaction fails **after the Order has been persisted**:

```java
@Test
void givenOutboxConstraintViolation_whenCreating_thenNoOrderIsCommitted() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeOutboxConstraintFailureFor(externalId);

    assertThatThrownBy(() ->
        service.create(new CreateOrder(externalId, "BOOK-1", 2))
    ).isInstanceOf(DataIntegrityViolationException.class);

    assertThat(countCommittedOrders(externalId)).isZero();
    assertThat(countCommittedOutboxEvents(externalId)).isZero();
}
```

`arrangeOutboxConstraintFailureFor` and the reader helpers are **hypothetical** and must trigger the constraint **within the transaction under test**; if setup fails before the order insert, the test does not prove atomic rollback. The actual exception may be `TransactionSystemException`, `DataIntegrityViolationException`, or an application-mapped type depending on flush/commit timing; choose an assertion specific enough for the real layer without coupling to unstable stack traces.

### 8.3. Why Not Mock `OutboxRepository` to Prove Atomicity?

A mock throwing an exception on `outbox.save()` proves the service propagates the error or follows that control flow; it does not prove that **the PostgreSQL transaction rolled back the row**. To test real atomicity, you need a real database, a DB-originated failure or real transaction rollback scenario, and committed-state observation from an independent connection/transaction.

## 9. HTTP Requests on a Real Port: The Transaction Belongs to the Server Thread

With `@SpringBootTest(webEnvironment = RANDOM_PORT)`, the HTTP client sends requests over TCP to the embedded server. The JUnit test method and the HTTP request handler execute on **different threads**. When the controller calls a `@Transactional` service, the service transaction is typically managed on the **server thread**, not as the JUnit method's transaction.

```mermaid
sequenceDiagram
    participant J as JUnit test thread
    participant HTTP as HTTP server thread
    participant DB as PostgreSQL
    J->>HTTP: POST /orders over TCP
    HTTP->>DB: BEGIN
    HTTP->>DB: INSERT orders
    HTTP->>DB: INSERT outbox_events
    HTTP->>DB: COMMIT
    HTTP-->>J: 202 Accepted + orderId
    J->>DB: SELECT in independent reader
    DB-->>J: Sees committed data
```

### 9.1. HTTP + PostgreSQL Testcontainers Test Pattern

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = "order.outbox.publisher.enabled=false"
)
@ActiveProfiles("integration")
class CreateOrderHttpCommitIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dbProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;
    @LocalServerPort int port;

    @Test
    void givenValidRequest_whenPosting_thenResponseAndRowsAreCommitted() {
        String externalId = "it-" + UUID.randomUUID();

        ResponseEntity<CreateOrderResponse> response =
            http.postForEntity(
                "/orders",
                new CreateOrderRequest(externalId, "BOOK-1", 2),
                CreateOrderResponse.class
            );

        assertThat(port).isGreaterThan(0);
        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.ACCEPTED);
        UUID orderId = Objects.requireNonNull(
            response.getBody()
        ).orderId();

        Integer orderCount = jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE id = ?",
            Integer.class, orderId
        );
        Integer outboxCount = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events WHERE aggregate_id = ?",
            Integer.class, orderId.toString()
        );

        assertThat(orderCount).isEqualTo(1);
        assertThat(outboxCount).isEqualTo(1);
    }
}
```

This is an illustrative skeleton: the HTTP endpoint name, 202 status, DTOs, `aggregate_id` table/column, and `order.outbox.publisher.enabled` flag are **hypothetical application contracts**. The flag only works if production code actually reads and respects it to control the publisher. The snippet omits migrations, Spring Security, or Inventory/Kafka beans if the application requires them to boot; configure the appropriate scope.

**Crucial point:** do not add `@Transactional` to this method solely for cleanup. The HTTP server committed rows independently; rolling back the test method will not revoke them. The test should use a disposable database/schema or clean up precisely by `externalId` after background jobs become quiescent.

### 9.2. What If the Endpoint Returns 202 Before the DB Commit?

A `202 Accepted` contract may only promise the request **was accepted**, not that the DB write or workflow has completed. If the implementation handles order creation asynchronously, querying immediately after the response may not find the row yet while still obeying the contract.

In that case:

1. Clearly define when the operation is considered accepted/durable.
2. Wait for an observable state (`GET /orders/{id}`, committed DB query, or job status).
3. Use Awaitility with a reasonable timeout bound.
4. Do not unilaterally reinterpret the test as a "synchronous commit" if the API contract is deferred.

Two distinct tests—**API acceptance** and **eventual durable state**—provide different evidence. Do not conflate them into a single untimed assertion.

## 10. Independent Readers: Distinguishing Real Queries from Caches and Stale Snapshots

To verify a commit, the observation source must be sufficiently independent of the writer. In JPA applications, misleading read sources include:

| Read style | Can it see uncommitted data? | What to control |
| --- | --- | --- |
| `entityManager.find` inside writer TX | **Yes** | First-level cache and own writes |
| `repository.find` in same TX | **Yes** | Even after `clear()`, still the same transaction |
| `JdbcTemplate` in same test TX | **Yes** | Spring may reuse the thread-bound connection |
| `JdbcTemplate` **after** `TestTransaction.end()` | Typically sees only committed state | Correct datasource, isolation, fresh transaction |
| Independent `TransactionTemplate` after writer completion | Can be used to read committed state | Ensure writer finished and does not join an old outer TX |
| Querying via HTTP GET to server | Usually a separate transaction/request | Caching, consistency, and replica path |
| Read replica | Can lag behind primary | Replication lag; do not misinterpret as rollback |

### 10.1. `TransactionTemplate` for Writing Committed Fixtures

When an HTTP/Kafka test needs an order fixture **already committed before a worker reads it**, use an independent setup transaction:

```java
@Autowired TransactionTemplate transactionTemplate;
@Autowired OrderRepository orders;

String createCommittedOrderFixture() {
    String externalId = "it-" + UUID.randomUUID();

    transactionTemplate.executeWithoutResult(status ->
        orders.saveAndFlush(
            OrderFixtures.pendingOrder(externalId)
        )
    );
    // After executeWithoutResult succeeds, the transaction started
    // by the template has completed if it did not join an outer TX.
    return externalId;
}
```

**Precondition:** the test method must not already be inside an outer transaction that the template joins via `REQUIRED` propagation. If an outer test transaction exists, the template will **join** it by default instead of committing independently. For dedicated setup, configure the transaction template/manager and propagation explicitly, or run setup outside any test-managed transaction. Do not scatter `REQUIRES_NEW` everywhere: it creates another transaction and can cause tests to hide atomicity bugs we are trying to catch.

### 10.2. `TransactionTemplate` for Committed Reads

If you need to read from a transaction separated from the writer:

```java
@Autowired PlatformTransactionManager transactionManager;
@Autowired JdbcTemplate jdbc;

int countCommittedOrders(String externalId) {
    TransactionTemplate reader =
        new TransactionTemplate(transactionManager);
    reader.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW
    );
    reader.setIsolationLevel(
        TransactionDefinition.ISOLATION_READ_COMMITTED
    );
    reader.setReadOnly(true);

    Integer count = reader.execute(status ->
        jdbc.queryForObject(
            "SELECT count(*) FROM orders WHERE external_order_id = ?",
            Integer.class,
            externalId
        )
    );
    return Objects.requireNonNull(count);
}
```

This reader example uses the Spring transaction manager backing the corresponding JDBC datasource. `REQUIRES_NEW` separates the reader from any transaction attached to the test thread; **if the writer has not committed**, the reader properly *does not* see the row. Never use a fresh reader to prove a commit if the writer transaction under test has not actually completed.

**Connection pool caution:** `REQUIRES_NEW` holds the outer TX's connection while acquiring a new one. If the pool has only one connection and the outer TX is holding it, the test can block or time out due to pool exhaustion; size pools and design transactions reasonably. Do not treat the read-only flag as a security boundary or as proof that the DB strictly blocks writes.

### 10.3. Real Reads Still Fail If Querying the Wrong Source

If `orders` are written to PostgreSQL container A while the test query connects to PostgreSQL container B or a default H2 database, a missing row does not mean the writer rolled back. Before concluding, verify the effective JDBC URL, schema, datasource routing, and transaction manager. Never log passwords or secrets while debugging.

## 11. After-Commit Callbacks: When Do They Execute?

Spring transaction synchronization provides callbacks tied to transaction completion. A `TransactionSynchronization` can be registered inside an active transaction:

```java
@Transactional
public OrderId create(CreateOrder command) {
    OrderId id = persistOrderAndOutbox(command);

    TransactionSynchronizationManager.registerSynchronization(
        new TransactionSynchronization() {
            @Override
            public void afterCommit() {
                auditPublisher.signalCommitted(id);
            }
        }
    );
    return id;
}
```

**Reading the semantics accurately:** `afterCommit()` is invoked **after the transaction manager commits successfully** for a matching transaction synchronization, before full cleanup/completion finishes. It does not make `auditPublisher.signalCommitted` part of the PostgreSQL transaction that just committed.

### 11.1. Phases and What Can Be Guaranteed

| Hook / phase | Conceptual timing | Safe conclusion |
| --- | --- | --- |
| `beforeCommit(...)` | Before commit attempt | Transaction has **not** committed yet; hook may run and then roll back |
| `beforeCompletion()` | Before completion | Does not prove a successful outcome |
| `afterCommit()` | After successful commit | Writer TX committed; external side effects can still fail |
| `afterCompletion(status)` | After commit or rollback completion | Reports observed manager status; use for cleanup |
| `@TransactionalEventListener(AFTER_COMMIT)` | Listener bound to after-commit phase | Side effect runs per framework scheduling/registration; brings no automatic atomicity |

Do not assume every transaction manager, event publication mechanism, and async executor shares identical exact timing. Callback names are also not answers to **Kafka event durability** or whether an HTTP request reached a provider.

### 11.2. A Crucial Failure Mode: `afterCommit` Throws an Exception

Suppose a service commits an order, then `afterCommit` calls a synchronous notifier and the notifier throws an exception. The database transaction **is not rolled back retroactively** just because the notifier failed. Depending on transaction manager/callback handling and exception mapping, the post-commit exception can bubble up the call stack and make the HTTP endpoint return 500 even though the order is already committed.

This case must be tested:

- **DB state:** the order/outbox row may already be committed.
- **HTTP response:** may report an error despite a successful commit.
- **Retry:** the client may resend the request, easily creating duplicates without idempotency.
- **Observability:** logs must distinguish `COMMITTED_BUT_NOTIFICATION_FAILED` from `ORDER_TRANSACTION_ROLLED_BACK`.

If the system cannot afford to lose the event in this state, use a transactional outbox or durable intent mechanism instead of treating an in-memory callback as a delivery guarantee.

## 12. `@TransactionalEventListener`: In-Memory Events and the After-Commit Phase

Spring provides `@TransactionalEventListener` to run event listeners tied to a transaction phase:

```java
public record OrderCreatedDomainEvent(
    UUID orderId, String externalId
) {}

@Service
class OrderService {
    private final ApplicationEventPublisher events;

    @Transactional
    public OrderId create(CreateOrder command) {
        OrderId id = persistOrderAndOutbox(command);
        events.publishEvent(new OrderCreatedDomainEvent(
            id.value(), command.externalId()
        ));
        return id;
    }
}

@Component
class OrderCreatedListener {
    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onCreated(OrderCreatedDomainEvent event) {
        // Invoked in the after-commit phase,
        // but NOT yet durable broker delivery.
        metrics.incrementOrdersCommitted();
    }
}
```

The collaborators/methods `persistOrderAndOutbox` and `metrics` are illustrative. Events published via Spring's in-process application event bus are **not** automatically Kafka records and do not survive a process crash.

### 12.1. Different Phases

| Phase | Well suited for | Risk |
| --- | --- | --- |
| `BEFORE_COMMIT` | Validating/adjusting state tied to the transaction | Transaction can still roll back; do not send emails/Kafka as "committed" |
| `AFTER_COMMIT` | Recording metrics, signaling durable outbox processing | Does not guarantee delivery; callback crashes/errors happen after commit |
| `AFTER_ROLLBACK` | Cleanup/telemetry for failed transactions | Never treat as proof the order committed |
| `AFTER_COMPLETION` | Cleanup regardless of commit/rollback | Must inspect outcome if behavior differs |

By default, `@TransactionalEventListener` may **not be invoked** if no transaction is active, unless `fallbackExecution = true` is explicitly configured per design. Tests should cover both **with transaction** and **without transaction** paths if the application supports both; never enable fallback merely to paper over publishing events outside the intended boundary.

### 12.2. Do Not Put Transactionless DB Writes Inside `afterCommit`

An easily missed detail: during the after-commit phase, transactional resources may **still be bound to the thread** before cleanup. DB writes inside the listener can attach to stale resources without a subsequent commit to persist them as expected.

If you truly need **a new DB transaction** after commit, delegate to another bean/proxy annotated with `@Transactional(propagation = REQUIRES_NEW)` or use a `TransactionTemplate` with matching propagation:

```java
@Service
class PostCommitAuditWriter {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordCommittedOrder(UUID orderId) {
        auditRepository.save(new AuditRecord(orderId));
    }
}
```

`PostCommitAuditWriter` must be called **through a Spring proxy from another bean**, not via `self-invocation` of a `@Transactional` method on the same object expecting AOP to activate `REQUIRES_NEW`. Remember also that the new audit runs in an **independent transaction**: if it fails, the prior order transaction remains committed.

### 12.3. `@Async` Changes How You Test

When a listener executes via `@Async` or an executor, the test thread cannot assume the callback has completed right when the service method returns. Use Awaitility or observable markers to await completion, configuring the executor and error policy properly. `@TransactionalEventListener` does not automatically propagate exceptions from an async callback back to the HTTP caller.

Do not write tests that immediately check `verify(notificationService).send(...)` and claim it ran "after commit" when the listener runs asynchronously. Observe that **the commit occurred before** the listener ran, or ensure side effects are driven solely from a committed outbox.

## 13. Distinguishing `REQUIRES_NEW`, `REQUIRED`, and the Originating Transaction

In Spring, propagation determines whether an operation joins the current transaction or creates another. Common pitfalls include:

| Propagation | When an outer transaction exists | Consequence to test |
| --- | --- | --- |
| `REQUIRED` | Joins the current transaction | An outer rollback can roll back all writes in the same TX |
| `REQUIRES_NEW` | Suspends outer and opens an independent transaction | Inner commit can persist even if outer rolls back |
| `NESTED` | Uses a savepoint when supported by transaction manager/driver | Not equivalent to an independent global transaction |
| `NOT_SUPPORTED` | Runs outside the current transaction | DB actions may auto-commit per statement |
| `MANDATORY` | Requires an existing transaction | Fails fast when invoked in the wrong context |

Do not equate `NESTED` with `REQUIRES_NEW`. In a JDBC transaction with a savepoint, rolling back to a savepoint does not open independent commit visibility; Spring/JPA/transaction manager support also differs.

### 13.1. Example: "Audit Commits While Order Rolls Back"

```java
@Service
class OrderWorkflow {
    private final AuditService audit;
    private final OrderRepository orders;

    @Transactional
    public void createThenFail(String externalId) {
        orders.save(OrderFixtures.pendingOrder(externalId));
        audit.recordAttempt(externalId); // REQUIRES_NEW
        throw new IllegalStateException("simulate business failure");
    }
}

@Service
class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(String externalId) {
        auditRepository.save(new AttemptRecord(externalId));
    }
}
```

With two beans invoked through Spring AOP proxies, the same transaction manager, and a database supporting transactions properly, `recordAttempt` can commit independently while the outer order transaction rolls back. The test should query **both tables after the method fails**:

- `orders` has no row for `externalId`.
- `attempt_audit` has the committed row per contract.

However, if the inner audit transaction **must read the outer's uncommitted order row** to satisfy an FK, it typically will not see that row; tests must design schemas and sequencing properly. Avoid using `REQUIRES_NEW` as a "quick fix for listener bugs" without examining isolation, FKs, and connection pools.

### 13.2. Checked Exceptions, Runtime Exceptions, and Rollback Rules

By default, Spring `@Transactional` typically rolls back when an unchecked `RuntimeException` or `Error` escapes, whereas checked exceptions may not roll back unless `rollbackFor` or a matching rule is configured. In addition, code might `catch` an exception without marking rollback-only, causing a logical partial commit.

When testing, do not trigger just **one** exception class and assume "every error rolls back." Test the domain error classes and real application rollback rules; note that marking a transaction rollback-only can lead to `UnexpectedRollbackException` when the outer boundary tries to commit.

## 14. Transactional Outbox: Turning Event-Publish Intent into Durable Data

An `AFTER_COMMIT` event listener calling Kafka directly still leaves a failure gap:

```text
1. PostgreSQL COMMIT succeeds.
2. Process crashes before the afterCommit callback sends to Kafka.
3. No event remains in RAM to retry sending.
```

A **transactional outbox** stores a record to be published within the same transaction as the order:

```mermaid
sequenceDiagram
    participant APP as OrderService
    participant DB as PostgreSQL
    participant POLL as Outbox Publisher
    participant K as Kafka
    APP->>DB: BEGIN
    APP->>DB: INSERT orders
    APP->>DB: INSERT outbox_events
    APP->>DB: COMMIT
    DB-->>APP: Committed
    POLL->>DB: SELECT unpublished committed events
    DB-->>POLL: Event payload / key / ID
    POLL->>K: Produce event
    K-->>POLL: Acknowledgement
    POLL->>DB: Mark published / update attempt
```

This is a common **at-least-once publication** architecture; if the publisher crashes after Kafka acks yet before marking the row published, the event can be sent again. Never claim exactly-once business effects solely because an outbox exists. Consumers must be idempotent or enforce strong dedupe/business invariants.

### 14.1. Outbox Tests Have Three Distinct Goals

1. **Atomic persistence:** `orders` and `outbox_events` commit together or roll back together on real PostgreSQL.
2. **Outbox publisher delivery:** the publisher reads **committed** outbox records, sends to a real broker, receives acknowledgement, and updates outbox state.
3. **Consumer outcome:** the consumer processes the event and updates committed business state/idempotency records; duplicate deliveries cause no duplicate side effects.

Do not collapse all three goals into a single test that just calls `service.create()` and `verify(kafkaTemplate).send`. A mock send proves neither the broker nor the consumer.

### 14.2. Testing "Do Not Publish Before Commit"

To prove the publisher does not see uncommitted outbox rows:

- Create an order/outbox inside an **open** transaction on the PostgreSQL primary.
- Let the publisher poll over **another connection** at the appropriate isolation level.
- Assert the publisher does not pick up that row/event while the writer transaction is uncommitted.
- Commit the transaction.
- Let the publisher poll again; assert the event is picked up/sent per policy.

**Note:** if the test thread uses Spring's `JdbcTemplate` and accidentally joins the writer transaction, the reader may see the uncommitted row and produce a false conclusion. Separate transactions/connections intentionally; do not use `Thread.sleep` instead of reliable synchronization checkpoints.

### 14.3. Publisher Marking Strategies Must Also Be Tested

If the publisher uses `SELECT ... FOR UPDATE SKIP LOCKED` to coordinate multiple workers, test worker concurrency and locking behavior on real PostgreSQL; H2 or mocked repositories cannot faithfully simulate it. When Kafka send fails, the record must remain retryable; never mark published before send evidence per policy. If the broker ack arrives and the DB update subsequently fails, retries can create duplicates—tests must verify consumer idempotency.

## 15. Kafka: Broker Acknowledgement Is Not Consumer Commit

`KafkaTemplate.send(...)` typically returns a future; **calling the method** is distinct from the future completing. Producer acknowledgement per `acks`/idempotence/config indicates the broker persisted the write under Kafka's producer contract, **not that the business consumer committed its data**.

```java
@Test
void givenCommittedOutbox_whenPublishing_thenBrokerReceivesEvent()
        throws Exception {
    String eventId = UUID.randomUUID().toString();
    String orderId = "it-" + UUID.randomUUID();

    SendResult<String, String> ack = kafkaTemplate
        .send(
            "order.created.it",
            orderId,
            eventJson(eventId, orderId)
        )
        .get(10, TimeUnit.SECONDS);

    assertThat(ack.getRecordMetadata().topic())
        .isEqualTo("order.created.it");
}
```

This illustrative code requires Kafka Testcontainers, a dedicated test topic, `KafkaTemplate<String,String>`, a serializer, and the `eventJson` helper. Calling `get(10, SECONDS)` on the **JUnit test thread** with a timeout is a way to verify broker acks, not a pattern to apply on a Reactor Netty event loop or in production business logic. Across Spring Kafka versions, future APIs and `SendResult` may vary; match your actual dependencies.

**Proven:** the broker producer API returned an ack for the sent record. **Not yet proven:** that a consumer in the right group received, processed, committed offsets, and updated PostgreSQL.

### 15.1. Kafka Consumer Integration on Testcontainers

```java
@Testcontainers
@SpringBootTest
class OrderConsumerIT {
    @Container
    static final KafkaContainer KAFKA =
        new KafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.8.0")
        );

    @DynamicPropertySource
    static void broker(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.kafka.bootstrap-servers",
            KAFKA::getBootstrapServers
        );
    }
}
```

This is an illustrative infrastructure setup, not a complete test. Some Testcontainers versions provide `ConfluentKafkaContainer` instead of the class shown; choose compatible modules/APIs/images. Besides the broker, the consumer may need PostgreSQL Testcontainers, migrations, and an Inventory HTTP stub to satisfy startup dependencies.

A meaningful consumer test should:

1. Ensure the Kafka topic exists and the listener has partition assignments before publishing.
2. Use per-test `eventId`, `orderId`, and keys; if sharing a broker, consider topic/group isolation.
3. Send the event through a real producer and wait for broker ack when publisher behavior is in scope.
4. Await consumer completion using **committed business state**, not merely a mocked method invocation.
5. Re-send the same event and assert the idempotency effect.

**Do not confuse offset commit with DB commit.** A consumer can commit to the DB and crash before committing offsets (causing redelivery), or commit offsets at the wrong time before the DB commit (risking lost effects). Use fault-injection tests to verify ordering/retry policies.

### 15.2. What About Kafka Transactions?

Kafka producer transactions can coordinate certain Kafka `send`/offset operations via the API, yet they **do not automatically form a global ACID transaction with PostgreSQL and Inventory HTTP**. Even when a producer configures `transactional.id` and the broker supports exactly-once processing semantics within an appropriate Kafka topology, external business side effects still require idempotency/outbox/saga mechanisms per scope.

Never claim that "because Kafka transactions are enabled, the order row and external reservation are always atomic." Verify every commit boundary and failure window.

## 16. Post-Commit HTTP Side Effects: Calling Inventory Is Not Part of the DB TX

A common side effect after consuming a Kafka event is calling the Inventory HTTP API. In a test using WireMock/MockWebServer on a real port, you can observe:

- The real HTTP client sends the expected method, path, headers, and body.
- Requests include a stable `Idempotency-Key` across retries.
- The provider stub receives the request per its request journal.
- Responses `201`/`409`/`429`/`503` map to the proper domain states.
- The consumer commits the corresponding final state to PostgreSQL.

Still, **an HTTP stub request journal does not prove the production provider created a reservation**. To verify real Inventory provider business effects, run a provider integration test against an observable provider database or API in an authorized test environment.

### 16.1. What Risks Arise from Calling HTTP Before DB Commit?

Suppose a `@Transactional` service does:

```java
@Transactional
public void reserveAndCreateOrder(CreateOrder command) {
    inventoryClient.reserve(command);  // External HTTP side effect
    orderRepository.save(Order.pending(command));
    // DB may roll back after Inventory already reserved stock.
}
```

If the PostgreSQL transaction rolls back due to a constraint, Inventory **may still hold the reservation**. `@Transactional` cannot revoke HTTP side effects.

Better design options depending on the domain:

- **Transactional outbox:** commit the order + durable intent, then handle Inventory later via a consumer and state machine.
- **Saga/compensation:** if a reservation succeeded and a later step fails, execute designed compensating actions (e.g., release reservation) with retries/idempotency.
- **Idempotency + reconciliation:** when a response is lost or times out, query state by operation key before repeating side effects.

### 16.2. Timeouts or HTTP 500 Do Not Guarantee DB Rollback

If Inventory succeeds and TCP drops before the response arrives, the client sees a timeout while the reservation may already exist. Similarly, if Order commits to the DB and a post-commit callback fails, the client may see HTTP 500 even though the order committed. Tests should include **unknown outcome where the business effect already happened**:

```text
Client POST order
  -> Order COMMIT
  -> afterCommit notifier fails
  -> Client receives error / no response
  -> Client retries with same Idempotency-Key
  -> Expected: no duplicate order or reservation
```

Do not design tests assuming "every timeout means the transaction did not commit." Uncertainty across network boundaries is precisely why idempotency keys, correlation IDs, and committed-state checks are essential.

### 16.3. WireMock 503 Differs from Connection Refused

A stub returning HTTP 503 means the HTTP server **received the request and returned a status**. Connection refused/DNS/TLS failures mean no valid HTTP response occurred. To test post-commit resilience, inject faults at the right layer: WireMock responses for 503/malformed JSON, fault proxies like Toxiproxy or socket server setups for TCP resets/timeouts, and HTTPS test servers for TLS.

## 17. Failure Matrix: Before Commit, at Commit, and After Commit

To know what a test should assert, classify failures by **timeline point**:

| Failure point | PostgreSQL order/outbox | Kafka/HTTP effect | Core assertion |
| --- | --- | --- | --- |
| Validation fails before DB write | No rows created | No effects created | HTTP 400, no record in committed DB |
| Unique constraint fails at flush | Transaction rolls back per policy | Must not emit committed event | No committed order/outbox |
| Outbox insert fails after order insert | **Both roll back** if same TX | Must not send event as committed | Atomicity on real PostgreSQL |
| DB commit fails (e.g., deferred constraint) | No successful commit | Must not be treated as a successful order | Assert commit failure; do not confuse with flush success |
| Commit succeeds, notifier callback fails | **Committed** | Notifier may not have finished | Query committed state; retry/idempotency |
| Commit succeeds, process crashes before publish | **Committed**, outbox exists | Kafka has not received it | Publisher can recover and publish from outbox |
| Kafka broker rejects send | Order/outbox committed | No broker ack yet | Outbox stays retryable, not marked published early |
| Kafka ack succeeds, outbox update fails | Order/outbox committed | Broker may already have event | Redelivery possible; consumer idempotency |
| Consumer DB commits, offset commit fails | Consumer state **committed** | Event may be redelivered | Dedupe/idempotency on reprocessing |
| Inventory processes request, response times out | Order may be committed | Reservation may have occurred | Reconciliation/idempotency, not blind unsafe retry |
| Consumer crashes before DB commit | Order remains PENDING or prior state | Provider side effect may have occurred | State machine, retry/compensation per contract |

### 17.1. Testing Each Failure Window Deterministically

Merely putting `throw new RuntimeException()` at the top of a method is not enough. A test proving outbox rollback must ensure **the order insert already ran in the same transaction before the outbox write fails**. A test proving the Kafka ack–DB marker gap must ensure **the broker already acked before the marker DB update fails**.

Ways to induce faults intentionally:

- Database constraints / test-fixture triggers / fail points in repository adapters to fail after a specific step.
- A publisher test seam or callback controlling checkpoints before/after Kafka acknowledgement.
- WireMock response scenarios for 503→201; Toxiproxy for socket-level latency/resets.
- Consumer process/state-machine test seams to reproduce "DB committed, offset uncommitted."
- Bounded barriers/latches to create controlled race conditions instead of `Thread.sleep`.

Do not write tests that randomly kill processes or shared brokers in a parallel suite; use dedicated test resources with clear cleanup/stop policies.

### 17.2. "No Side Effect" Requires Waiting Over the Right Observation Window

An assertion `count == 0` executed **immediately** can pass even if a background publisher creates the event one second later. For claims of "never publishes after rollback," tests need a coordination or observation mechanism:

1. Induce rollback and confirm the transaction finished.
2. Run/drain the publisher via a controllable mechanism, or observe over a defined processing window per SLA.
3. Assert no committed outbox record/event exists for the rolled-back transaction.
4. Verify the publisher emitted no record with that correlation ID.

Avoid using `Thread.sleep(5000)` to claim absolute proof of "never"; in event-driven tests, inspecting durable sources, publisher checkpoints, and invariants is much stronger than an arbitrary silent wait.

## 18. Waiting for Post-Commit Side Effects: Awaitility and Committed Reads

Side effects over Kafka, outbox, retries, HTTP, or schedulers are typically **eventually consistent**. To verify them, await the business condition within a bound and query **committed state**:

```java
@Test
void givenInventoryReserved_whenOrderIsCommitted_thenEventuallyConfirmed() {
    String externalId = "it-" + UUID.randomUUID();
    arrangeInventorySuccess(externalId);

    UUID orderId = submitOrderViaHttp(externalId);

    await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            String status = readCommittedOrderStatus(orderId);
            assertThat(status).isEqualTo("CONFIRMED");
        });

    verifyInventoryReceivedOperation(externalId);
}
```

The helpers `arrangeInventorySuccess`, `submitOrderViaHttp`, `readCommittedOrderStatus`, and `verifyInventoryReceivedOperation` are illustrative APIs. Real tests must start Kafka/outbox/consumer, run Testcontainers and HTTP stubs in the proper topology, and wait for readiness before publishing.

### 18.1. Why Not Read a Previously Loaded JPA Entity?

An entity already loaded into the test's persistence context may continue showing `PENDING` even after the consumer transaction committed `CONFIRMED`. To check the final state, use a fresh reader transaction, `EntityManager.clear()/refresh` in an appropriate transaction, or an HTTP GET backed by a database-reading service. `clear` is no substitute for **transaction isolation**; never hold an old `REPEATABLE READ` snapshot across the polling loop.

### 18.2. What Does the Polling Timeout Mean?

`Awaitility.atMost(...)` is the **test deadline** for observing the outcome; it does not adjust producer/consumer retry policies or Inventory client read timeouts. Base the duration on backoff policies, startup readiness, and CI budgets. Too short causes flakiness, too long hides misconfigurations; always log final status, `eventId`, attempts, and relevant error codes on failure.

### 18.3. Waiting "After Commit" Does Not Mean "After Test Method"

In a synchronous `@Transactional` service, the method may return after commit thanks to Spring AOP wrapping. In reactive/asynchronous HTTP endpoints or queue-backed workflows, the method may return **before** the DB commits in a separate operation. Explicitly specify which milestone you await: service TX completion, durable outbox, Kafka ack, consumer DB commit, or provider effect.

## 19. Verifying `@TransactionalEventListener` Runs in the Right Phase

A phase listener test must not stop at `verify(listener).handle(...)`, because that does not tell whether the handler ran before or after commit. To prove **AFTER_COMMIT**:

### 19.1. Building a Listener That Observes Committed State

```java
@Component
class CommittedOrderProbe {
    private final JdbcTemplate jdbc;
    private final BlockingQueue<UUID> observed =
        new LinkedBlockingQueue<>();

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onCreated(OrderCreatedDomainEvent event) {
        UUID id = event.orderId();
        Integer count = readUsingIndependentTransaction(id);
        if (count != null && count == 1) {
            observed.add(id);
        }
    }

    // readUsingIndependentTransaction() is illustrative;
    // it must be isolated from the original transaction via an
    // appropriate transaction manager / connection.
}
```

`readUsingIndependentTransaction` is a helper that must implement true isolation (e.g., `TransactionTemplate` with `REQUIRES_NEW` or a reader datasource); having a `JdbcTemplate` field alone **does not make a query independent** when old resources are still bound during an after-commit callback. `BlockingQueue` is an illustrative test probe, not a durable messaging system.

### 19.2. Verifying the Rollback Path Does Not Trigger `afterCommit`

Two complementary cases:

1. **Commit case:** run the order creation transaction, wait for the probe to receive `orderId`, and confirm an independent reader sees the committed row.
2. **Rollback case:** trigger a transaction failure, assert the probe **does not** contain that `orderId`, and confirm an independent reader does not see the row.

Proving "event was not received" requires executor/phase coordination or a reasonable time window, not just an immediate `queue.poll()`. In a synchronous same-thread listener, state can be checked once transaction completion returns; with `@Async`, await/coordinate before concluding.

### 19.3. Why Is an In-Memory Queue Only a Probe?

An in-JVM queue lets tests observe the listener, yet if the process crashes after DB commit, the queue loses data. A probe test only proves callback phase behavior; **it does not prove reliable event delivery**. Durable publication testing must rely on an outbox and a real message broker.

## 20. Fixtures and Cleanup When Data Is Really Committed

Real-commit tests differ from rollback-by-default repository slices: after an HTTP API request or a `@Commit` test, data remains in the PostgreSQL test database. Define clear ownership:

| Resource | Owner in test | Isolation/cleanup approach |
| --- | --- | --- |
| Order and outbox rows | Unique `externalOrderId`/aggregate ID | Delete by ID in FK order, or use a disposable schema |
| Kafka events | Suite/test topic, event ID, group | Topic/group namespace or disposable broker |
| Consumer idempotency records | Operation key from test | Clean up alongside operation or use dedicated DB |
| Inventory HTTP stub | Test class/instance | Reset mappings, scenarios, and journal within scope |
| Retry jobs | Scheduler/test workflow | Wait for quiescence, cancel job, or isolate scheduler |
| Spring context/DataSource | TestContext | Container lifecycle matched with cached context |
| Files/caches/Redis keys | Test prefix/namespace | Delete exact keys, use TTL, or isolated instances |

### 20.1. Row Cleanup Must Respect Relations and Background Activity

```java
void deleteOrderFixture(UUID orderId) {
    transactionTemplate.executeWithoutResult(status -> {
        jdbc.update(
            "DELETE FROM outbox_events WHERE aggregate_id = ?",
            orderId.toString()
        );
        jdbc.update(
            "DELETE FROM orders WHERE id = ?",
            orderId
        );
    });
}
```

This is an illustrative cleanup assuming the outbox schema and foreign keys match. Real systems may also have `inventory_reservations`, `inbox_dedup`, retry records, or audit rows with FKs; cleanup must follow real relationships and delete only test-owned data. If `transactionTemplate` joins a test transaction that later rolls back, cleanup may never commit; pick the right setup.

**Warning:** do not clean up in `@AfterEach` while a consumer is still processing the order. If the worker updates rows after cleanup, other tests may see recreated data or leaked errors. Wait for workflow quiescence or use a per-test isolated database/schema.

### 20.2. Running in Parallel: Never `TRUNCATE` Shared Tables

In a parallel suite, `TRUNCATE orders CASCADE` in test A's teardown can wipe test B's data. Use one of these approaches:

- Each test has its own business keys and performs conditional cleanup.
- A dedicated schema/database per test class or worker when needed.
- Per-class/JVM Testcontainers with explicit isolation; destructive tests run separately.
- Reduce parallelism for test groups sharing mutable global resources that cannot be isolated.

Do not assume unique UUIDs solve every race: a publisher may scan **all pending outbox rows**, a scheduler may hold a global lock, or a WireMock reset may wipe all mappings. Inspect all shared state.

### 20.3. `@DirtiesContext` Does Not Delete DB Data

`@DirtiesContext` tells Spring TestContext not to reuse the dirtied context, yet it does not `TRUNCATE` PostgreSQL, reset Kafka offsets, or clear WireMock scenarios. Do not use it as a data cleanup strategy. It is useful when a context truly holds stale endpoints/beans or needs reconfiguration; overusing it slows the suite down.

## 21. Spring Context Caching and Testcontainers Lifecycle

If class A declares a `@Container static` PostgreSQL container, the Testcontainers extension may stop container A after the class finishes. Spring TestContext may still keep the `ApplicationContext` with a `DataSource` pointing to A's mapped port; class B shares a matching context cache key and starts container B, yet the old cached context still points to the stopped port.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant DB1 as PostgreSQL A
    participant CTX as Cached Spring Context
    participant B as Test Class B
    participant DB2 as PostgreSQL B
    A->>DB1: Start at mapped port P1
    A->>CTX: DataSource(P1)
    A->>DB1: Stop after class
    B->>DB2: Start at mapped port P2
    B->>CTX: Reuse DataSource(P1)
    CTX--xDB1: Connection refused
```

Two safer designs:

1. **Per-test-JVM singleton container** whose lifetime equals or exceeds the shared context, with per-test data cleanup.
2. **Per-class container and Spring context**: distinct context cache configurations or intentional `@DirtiesContext` so old datasources are not reused.

Do not assume `@DynamicPropertySource` updates existing beans automatically when mapped ports change: a singleton `DataSource` generally keeps the URL resolved when the bean was created. For real-commit tests, `Connection refused` in the second reader class does not prove a failed commit—it may be a **lifecycle mismatch**.

## 22. Separating HTTP, Database, Kafka, and External Provider Outcomes

A full-flow test spans four "truth zones":

| Layer | What is verified | How it is measured |
| --- | --- | --- |
| HTTP ingress | Client accepted/rejected per contract | HTTP status, headers, body |
| PostgreSQL | Durable domain state and atomicity | Committed read via independent transaction |
| Kafka | Event record published/received | Broker ack, consumer subscription/record |
| Inventory HTTP | Reservation request/effect handled | Stub request journal or provider test state |

**Do not swap assertions across layers**:

- HTTP 202 is no substitute for DB commit.
- Committed outbox is no substitute for broker ack.
- Broker ack is no substitute for consumer DB commit.
- HTTP 201 from WireMock is no substitute for a production provider creating a reservation.
- Consumer DB `CONFIRMED` does not by itself prove network provider side effects were not duplicated unless an idempotency assertion checks it.

Tests do not need to prove every layer at once, but test names and claims must match their scope. Examples:

| Test name | Accurate scope of evidence |
| --- | --- |
| `whenFlushing_thenUniqueConstraintRejectsDuplicate()` | SQL/constraints inside test transaction |
| `whenServiceReturns_thenOrderAndOutboxAreCommitted()` | Commit/atomicity for synchronous service |
| `whenPostingViaHttp_thenCommittedOrderIsVisible()` | HTTP server thread and committed DB state |
| `whenPublishingOutbox_thenKafkaBrokerAcknowledges()` | Durable outbox → producer/broker |
| `whenConsumingEvent_thenOrderEventuallyConfirmed()` | Kafka consumer and committed final business state |
| `whenRetryingInventory_thenSameOperationKeyHasSingleEffect()` | HTTP retry and idempotency across observed boundary |

## 23. Diagnosing Broken Commits or Post-Commit Side Effects

```mermaid
flowchart TD
    A["Test claims commit or side effect yet fails"] --> B{"Did writer TX complete?"}
    B -->|No| C["Check flush, test TX rollback, async timing"]
    B -->|Yes| D{"Does independent reader see committed state?"}
    D -->|No| E["Check rollback, isolation, schema, datasource/replica"]
    D -->|Yes| F{"Do outbox row / afterCommit signal exist?"}
    F -->|No| G["Check event publication, phase, publisher flag"]
    F -->|Yes| H{"Do Kafka ack / consumer effect exist?"}
    H -->|No| I["Check broker, topic, group, listener, retries"]
    H -->|Yes| J{"Is external Inventory effect right?"}
    J -->|No| K["Check HTTP status, timeouts, idempotency"]
    J -->|Yes| L["PASS within defined scope"]
```

### Failure A: Repository Test Reads the Row, HTTP Test Does Not

The repository test may be using an uncommitted JUnit transaction; the HTTP server thread uses another connection and cannot see it. Use committed fixtures when the HTTP handler must read them, or create data via HTTP first. Never turn off transaction isolation to "make the row visible."

### Failure B: `saveAndFlush` Passes, DB Is Empty at End of Test

If the test uses `@DataJpaTest`, default rollback is expected behavior. You have not tested commit yet. Use `TestTransaction.flagForCommit(); end()` or a service/HTTP test without a test-managed TX, then read committed state independently.

### Failure C: `@TransactionalEventListener(AFTER_COMMIT)` Never Runs

Check whether the method actually runs inside a Spring-managed transaction, whether the event was published inside the transaction, whether the listener bean is registered, whether `fallbackExecution` or an async executor is involved, and whether the transaction committed or rolled back. Do not force the listener to `BEFORE_COMMIT` just to make it pass.

### Failure D: `afterCommit` Notification Fails, Order Still Exists

This can be **committed-then-side-effect-failed**. Inspect the committed DB row, notifier status, error propagation, retry policy, and idempotency key. Use a transactional outbox if durable intent is needed for retries.

### Failure E: Kafka Producer Acks, Yet Consumer Has Not Updated DB

Producer ack does not mean consumer processed. Inspect topic/key, consumer group, partition assignment, serializer, listener readiness, retry/DLQ, and consumer transaction. Use Awaitility on committed business state rather than mocking `verify(send())`.

### Failure F: CI Occasionally Sees 0 Rows After Commit

Check whether the test reads from a lagging replica, holds an old `REPEATABLE READ` snapshot, uses a cache/persistence context, or points at a different container datasource. If the contract is async, poll with a bound; if a synchronous commit is invisible on a fresh primary reader, investigate rollback/commit failure.

### Failure G: Passes Standalone, Fails in Parallel

Check shared DB cleanup, publishers scanning the whole outbox, Kafka group/topic reuse, WireMock global resets, Spring context caching, and static mutable fixtures. Never raise timeouts as a first fix when tests are deleting each other's data.

## 24. Strategy for Testing Commits and After-Commit Effects in CI

A stable pipeline needs multiple **layers of evidence**. Putting everything into one full-flow test makes failures hard to localize; relying solely on mock tests fails to verify real transactions/brokers.

| Test layer | Tools/setup | Question answered | Relative cost |
| --- | --- | --- | --- |
| Domain/service logic | JUnit 5, intentional fake collaborators | When should an order creation request be rejected? | Low |
| Repository constraints | `@DataJpaTest` + PostgreSQL Testcontainers | Do SQL, unique/FK/NOT NULL really work? | Medium |
| Transaction atomicity | `@SpringBootTest`/minimal context + PostgreSQL | Do order/outbox commit or roll back together? | Medium |
| After-commit phase | Spring TestContext + independent listener/probe | Does the listener run after commit and not after rollback? | Medium |
| Outbox publisher | PostgreSQL + Kafka Testcontainers | Does the publisher read committed rows, get broker acks, and retry properly? | Medium–High |
| HTTP integration | `RANDOM_PORT` + real HTTP client + PostgreSQL | Does the request thread commit observable state? | Medium–High |
| Consumer integration | Kafka + PostgreSQL + Inventory stub | Does the consumer process, commit, and handle idempotency? | High |
| Full-flow | HTTP → DB → outbox → Kafka → Inventory → DB | Does the end-to-end business journey complete in a test environment? | High |

A pipeline can run lightweight layers early, focused integration tests in groups, and full-flow tests for critical paths. Not everything must run sequentially; independent jobs can run in parallel when resource isolation is strong.

### 24.1. Baseline Requirements

- JUnit Jupiter executes on JUnit Platform; Maven/Gradle has properly configured test tasks/source sets.
- Compatible versions of Spring Boot/Spring TestContext, JDBC/JPA, PostgreSQL driver, Spring Kafka, and Testcontainers.
- Docker runtime available on CI runners; no reliance on PostgreSQL or Kafka left running on a developer laptop.
- Schemas/migrations applied deterministically on the test DB; image versions pinned per policy.
- Connections use dynamic properties/mapped ports, never hardcoded `localhost:5432` without guaranteed topology.
- Fixtures carry unique identifiers; avoid fixed sleeps; async tests await committed state with timeouts.
- Container logs, HTTP error bodies, broker topics/groups, correlation IDs, and transaction errors retained on failure, **without exposing secrets**.

### 24.2. Meaningful Test Names and CI Tags

```java
@Tag("integration")
@Testcontainers
@SpringBootTest
class OrderOutboxAtomicityIT {
    // ...
}
```

`@Tag("integration")` filters tests only if the build actually configures tag filtering. The `*IT` suffix is a convention and does not automatically create a Gradle `integrationTest` task or Maven Failsafe execution. When splitting suites, verify that tests acting as release gates **actually executed** and reports do not omit classes due to naming conventions.

### 24.3. Optimizing Suite Speed at the Right Layer

- Reuse Docker image pull caches and static per-class/per-JVM containers when isolated.
- Align Spring context caching with container lifecycles.
- Start Kafka only in tests needing a broker; repository constraint tests do not need Kafka.
- Use focused tests for numerous error branches, and full-flow tests for a few core journeys.
- Do not disable publishers/consumers inside tests claiming to verify them.
- Do not replace PostgreSQL with mocked repositories when proving real commits.
- Do not put `@DirtiesContext` on every test and hide the cost behind huge timeouts.

## 25. Scenario Matrix: Commits and Post-Commit Side Effects

An integration test suite may cover the following cases depending on the application contract:

| Code | Given | When | Then / evidence |
| --- | --- | --- | --- |
| `TX01` | Valid order | `saveAndFlush` in test TX | SQL/mapping works, **commit not yet concluded** |
| `TX02` | Test TX has pending row | Independent reader queries before commit | Row not visible under `READ COMMITTED` |
| `TX03` | Row committed via `TestTransaction` | Independent reader queries | Exact committed row visible |
| `TX04` | Valid order + outbox | Service TX commits | Both rows exist after commit |
| `TX05` | Outbox insert violates constraint | Service TX rolls back | Neither order nor outbox row exists |
| `TX06` | Deferred constraint fails at commit | Commit transaction | Do not infer success from flush |
| `TX07` | Valid HTTP POST | Server thread handles request | 202 and committed rows visible |
| `TX08` | Invalid HTTP POST | Controller/service rejects | 4xx, no committed effect |
| `TX09` | Async HTTP 202 request | Poll committed state | Eventually visible/reaches state per contract |
| `TX10` | Transaction rolls back | Publish Spring domain event | `AFTER_COMMIT` listener produces no effect |
| `TX11` | Transaction commits | Publish Spring domain event | `AFTER_COMMIT` listener sees committed row |
| `TX12` | After-commit notifier fails | Service already committed | DB keeps row; failure/retry handled |
| `TX13` | `REQUIRES_NEW` audit | Outer rollback | Audit persists, order absent, per contract |
| `TX14` | Uncommitted outbox row | Publisher polls on another connection | Does not send that event |
| `TX15` | Committed outbox row | Publisher polls + Kafka send | Broker ack, marker updated per policy |
| `TX16` | Broker send fails | Publisher retries | Outbox stays retryable |
| `TX17` | Kafka ack succeeds, DB marker update fails | Publisher retries | Consumer idempotency, no double effect |
| `TX18` | Consumer commits DB, offset uncommitted | Redelivery | Single business effect |
| `TX19` | Inventory HTTP 503→201 | Consumer retries | Single operation key, valid final state |
| `TX20` | Inventory processes, response lost | Request retries | No duplicate reservation created |
| `TX21` | Async consumer has pending retries | Test teardown | No lingering job pollutes other tests |
| `TX22` | Multiple tests run in parallel | Scoped shared DB/Kafka/stub | No accidental deletion/reading of another test's fixtures |
| `TX23` | Context cache + Testcontainers | Multiple consecutive classes | DataSource never points to stopped container |
| `TX24` | Lagging read replica | Query right after primary commit | Do not mistake lag for rollback |

You do not have to implement all of these in one class. Each test should have clear **Given, When, Then**, use the minimal resources needed to prove its goal, and place assertions at the promised boundaries.

## 26. Practice Exercises

### Exercise A — Distinguishing Flush from Commit

Create `OrderRepositoryIT` with PostgreSQL Testcontainers and `@DataJpaTest`:

1. Save an order with `saveAndFlush`; read it back via the repository inside the test TX.
2. Create an independent reader at `READ COMMITTED`; observe whether it sees the row **before** commit.
3. Call `TestTransaction.flagForCommit(); end()`; read again via a fresh reader.
4. Create a rollback case and verify a post-completion reader does not see the row.
5. Explain why `entityManager.clear()` does not replace an independent reader.

**Expected outcome:** distinguish flushed SQL, own uncommitted reads, and committed visibility. Do not mistake `@DataJpaTest`'s default rollback behavior for a bug.

### Exercise B — Order/Outbox Atomicity

Use `@Transactional` `OrderService.create` with two repositories backed by real PostgreSQL:

1. Success: create order/outbox, then query committed state—both exist.
2. Failure: trigger a constraint violation on the outbox after the order insert ran—neither exists.
3. Try a broken version using `REQUIRES_NEW` on the outbox; observe how atomicity can break.
4. Compare with a unit test mocking `OutboxRepository` to throw an exception: what different things do the two tests prove?

**Expected outcome:** the test observes failure at a real transaction boundary rather than relying on mock invocations.

### Exercise C — HTTP Threads and Committed Data

Write `@SpringBootTest(webEnvironment=RANDOM_PORT)` with `TestRestTemplate`:

1. Send a valid `POST /orders` with a unique external ID; assert the HTTP status.
2. Read the committed row via `JdbcTemplate` on the test thread.
3. Add `@Transactional` to the test and observe why test rollback does not clean up the server thread's row.
4. Design cleanup by ID or a disposable schema without `TRUNCATE`ing whole tables.
5. Explain how the test needs Awaitility if the `202` response happens **before** the DB write.

**Expected outcome:** accurately describe the transaction boundary between JUnit and the embedded HTTP server.

### Exercise D — Phase-Aware `@TransactionalEventListener`

Design `OrderCreatedDomainEvent` and an `AFTER_COMMIT` listener:

- Successful commit: listener runs and an independent reader sees the order.
- Rollback: `AFTER_COMMIT` listener does not run; `AFTER_ROLLBACK` listener (if present) triggers per contract.
- Listener writes DB audit: use a separate `REQUIRES_NEW` bean and verify independent audit persistence.
- Listener throws error: observe the order transaction stayed committed while the callback effect failed.

**Expected outcome:** understand that event listeners do not replace outbox delivery guarantees.

### Exercise E — Durable Outbox and Kafka

Start PostgreSQL/Kafka Testcontainers and have the publisher read committed outbox rows:

1. Create an uncommitted outbox row and verify the poller does not see it.
2. Commit the writer transaction, have the publisher poll and send the event, and verify the broker ack.
3. Induce a Kafka outage; assert the outbox remains retryable.
4. Simulate broker ack followed by DB marker failure; let the publisher resend.
5. Real consumer receives the duplicate event, yet business state updates only once per idempotency key.

**Expected outcome:** distinguish DB commit, broker acknowledgement, and consumer commit, understanding at-least-once delivery.

### Exercise F — Inventory Faults After DB Commit

Use an Inventory HTTP stub on a real port:

- Success: 201 RESERVED, consumer commits CONFIRMED.
- Temporary failure: 503 then 201, retries the policy-defined number of times.
- Network timeout after stub records request: consumer must not assume the reservation did not happen.
- Client retries same operation key: assert the request journal shows the same idempotency key; if provider test state is available, assert one business reservation.

**Expected outcome:** never equate HTTP responses, transport errors, and committed business side effects.

### Self-Check Questions

1. How do `saveAndFlush()` and commit differ?
2. Why does reading a JPA entity in the same persistence context not prove commit?
3. Is default-rollback `@DataJpaTest` appropriate when testing constraints? Why or why not?
4. What does `TestTransaction.end()` accomplish, and why shouldn't it be applied to an HTTP server thread?
5. How does `@AfterTransaction` differ from `@AfterEach` when a test-managed transaction is active?
6. Why might committed data not appear immediately if the reader uses an old `REPEATABLE READ` snapshot or a read replica?
7. What does `@TransactionalEventListener(AFTER_COMMIT)` guarantee, and what does it not guarantee?
8. Why might writing to the database inside an after-commit callback require `REQUIRES_NEW`?
9. If an after-commit callback throws an exception, does PostgreSQL roll back the earlier commit?
10. What failure gap in direct after-commit sending does a transactional outbox close?
11. Does a Kafka producer ack mean the consumer committed its DB state?
12. Why can't Kafka transactions automatically turn PostgreSQL + Inventory HTTP into a global ACID transaction?
13. Does a request timeout mean Inventory did not create a reservation?
14. Why must an assertion checking for no event inspect publisher lifecycle/checkpoints rather than polling once?
15. When does `TRUNCATE` in teardown make parallel tests flaky?

## 27. Checklist Before Accepting Commit and After-Commit Tests

- [ ] Test clearly states the milestone to prove: flush, commit, broker ack, consumer commit, or provider effect.
- [ ] Does not substitute `verify(repository.save)` or object fields for committed database assertions.
- [ ] Commit-verifying reader runs from an independent transaction/connection against the right database/schema and isolation.
- [ ] Does not hold stale persistence contexts or repeatable-read snapshots while checking async updates.
- [ ] `@DataJpaTest`/test-managed `@Transactional` rollback is understood; no commit claims from in-TX assertions.
- [ ] `@Commit`, `@Rollback(false)`, `TestTransaction`, and `@AfterTransaction` are used only when the test truly needs that milestone.
- [ ] PostgreSQL Testcontainers uses real schemas/migrations/constraints; does not accidentally connect to H2 or an unintended DB.
- [ ] `@Transactional` service is invoked through a Spring proxy and repositories needing atomicity share the right transaction manager.
- [ ] Atomicity is verified on both success and failure paths **after transaction completion**.
- [ ] If `REQUIRES_NEW` is used, the test explains clearly why inner state can remain after outer rollback.
- [ ] `afterCommit`/`@TransactionalEventListener` is tested across commit/rollback phases, not just method invocation.
- [ ] DB writes needing a new post-commit transaction are separated via a proxy or `TransactionTemplate`.
- [ ] Does not treat in-memory application events as durable Kafka delivery guarantees.
- [ ] Outbox is written in the order transaction; publisher emits only committed records per design.
- [ ] Kafka producer ack is distinguished from consumer handling and consumer DB commit.
- [ ] Faults after Kafka ack / before DB marker updates are handled via retries/idempotency.
- [ ] HTTP client/Inventory stub injects faults at the right layer: HTTP 503 differs from connection refused/timeout.
- [ ] Timeouts/cancellations are not misconstrued as rollback of committed side effects.
- [ ] Async assertions use bounded polling on committed state rather than `Thread.sleep` for readiness.
- [ ] Business keys/event IDs/operation keys are test-isolated; retries reuse the same operation key.
- [ ] Teardown waits for worker quiescence or isolates jobs; never deletes another test's data.
- [ ] Spring context caching and Testcontainers lifecycle are compatible, never holding stopped endpoints.
- [ ] CI runs with real Docker/test dependencies, dynamic endpoints, and secret-masked logs.
- [ ] Test names and CI reports do not promise more than the actual verified boundary.

## 28. Summary

Testing transactions in integration tests is more than confirming `save` throws no exceptions. **Flush** synchronizes SQL inside the transaction; **commit** turns changes into committed state; an **independent reader** observes that outcome under appropriate isolation. With Spring TestContext, JUnit's test-managed transaction usually rolls back, while HTTP servers and Kafka consumers typically have their own transactions that are not rolled back by the test thread.

After commit, side effects such as Spring event listeners, Kafka publishing, or Inventory HTTP calls **are not automatically part of the same PostgreSQL transaction**. `@TransactionalEventListener(AFTER_COMMIT)` helps select callback timing yet provides no durable delivery guarantee; `REQUIRES_NEW` creates an independent transaction rather than restoring cross-system atomicity; a **transactional outbox** persists event-publish intent alongside the order, while publishers/consumers rely on retries and idempotency to handle at-least-once processing.

In the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, a trustworthy test suite places assertions at the right **boundary and timing**: PostgreSQL Testcontainers for real commit/rollback, an HTTP client to exercise server request threads, Kafka Testcontainers for brokers and consumers, HTTP stubs for controlled faults, plus isolated fixtures/correlation IDs and bounded polling to observe final outcomes. Separating these milestones makes a "green test" true evidence that **data and side effects reached the proper business state**, not merely that code passed through a method.
