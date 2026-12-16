# Detecting False-Green Tests Caused by Missing Flush or Uncommitted Transactions

## 1. Comprehensive Problem: The Test Is Green, Yet Data Does Not Exist After the Request

A team builds an Order Service with Spring Boot and Spring Data JPA. The integration test calls `orderService.placeOrder()`, reads the Order back immediately via the repository inside the test, and asserts that the Order has status `PLACED`. The test PASSES. In real execution, PostgreSQL rejects a constraint during flush or commit, the transaction rolls back, and the API returns an error. Why did the test miss it?

Three scenarios can diverge:

~~~text
TEST READS WITHIN THE SAME PERSISTENCE CONTEXT
  entity.setStatus(PLACED)
  repository.findById(id) -> entity object in memory
  assertion PASSES

DATABASE HAS NOT RECEIVED SQL
  JPA mutates state, waiting for flush
  unique / FK / NOT NULL violation may not fire yet
  test finishes, test-managed transaction rolls back

PRODUCTION
  HTTP request -> service transaction
  Hibernate flush / DB COMMIT -> constraint failure
  transaction rollback -> Order does not exist as the test concluded
~~~

An even subtler case: the test calls `entityManager.flush()` and PostgreSQL executes the SQL, yet the data is still **uncommitted**; an independent connection/consumer cannot see it. If the test invokes "after-commit" code in the same transaction and asserts on a mock, it may report green even though that callback would never run after a rollback.

**Lesson objective:** build integration tests capable of distinguishing **in-memory object mutation**, **flushed SQL**, **actual transaction commit**, **independent connection observing committed state**, and **completed after-commit side effects**. This is a comprehensive practice lesson in the **Comprehensive Practice** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**: designing integration tests for real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI.

After this lesson, you will be able to:

1. Create an **intentionally false-green** test, document why it is wrong, and fix it into a test with real evidence.
2. Explicitly flush and clear the persistence context to expose SQL/constraint errors before the test rolls back.
3. Verify COMMIT using `TestTransaction` or a real application transaction; read back via an independent transaction/connection.
4. Distinguish Spring test's default rollback from the commit of an HTTP request running on a server thread.
5. Verify atomicity between Order and transactional outbox, after-commit callbacks, Kafka publisher, and consumer effects.
6. Design negative controls, fault injection, fixture ownership, test isolation, and CI diagnostics sufficient to tell true greens from false greens.

> **Rule:** never conclude "persisted successfully" just because a repository returns an entity, `saveAndFlush()` throws no error, or a test reads back from the same persistence context. Match the **evidence level** to what the requirement actually demands.

## 2. Evidence Ladder: From Object State to Durable Effects

| Level | Observation | What Does It Prove? | Not Yet Proven |
| --- | --- | --- | --- |
| 0 | Java entity has new field | In-JVM object changed | SQL ran |
| 1 | `repository.save(...)` returns entity | Entity persisted/merged in context per JPA semantics | DB committed |
| 2 | `EntityManager.flush()` completes | Provider attempted to sync pending writes to DB; immediate SQL errors can surface | Transaction committed |
| 3 | Transaction manager commit succeeds | Framework considers transaction committed | Kafka/HTTP side effect completed |
| 4 | Reader in new transaction sees it | State committed and visible per isolation/replica rules | Consumer processed it |
| 5 | Outbox row committed | Publish intent durable alongside business state | Broker acknowledged |
| 6 | Kafka producer acknowledgement | Broker acknowledged record per producer settings | Consumer DB committed |
| 7 | Consumer/provider ledger committed | Side effect verified at independent boundary | Every eventual observer updated |

Not every test needs level 7. Mapper/validation tests only need logic; repository tests need SQL constraints; workflow tests need committed state; cross-service tests need broker/provider outcomes. **Placing assertions at the wrong layer** is a major source of false-green tests.

### 2.1. How Do Flush, Commit, and Visibility Differ?

~~~mermaid
sequenceDiagram
    participant T as Test or Service
    participant EM as JPA EntityManager
    participant DB as PostgreSQL Tx A
    participant R as Independent Reader Tx B
    T->>EM: persist(order)
    Note over EM: Pending INSERT
    T->>EM: flush()
    EM->>DB: INSERT order
    DB-->>EM: SQL accepted
    R->>DB: SELECT under READ COMMITTED
    Note over R: Cannot see uncommitted row
    T->>DB: COMMIT
    DB-->>T: Commit succeeds
    R->>DB: SELECT in fresh statement/snapshot
    Note over R: Committed row visible
~~~

The diagram illustrates standard PostgreSQL behavior with a reader at `READ COMMITTED` and no cache or lagging replica. A reader transaction holding an older `REPEATABLE READ` snapshot may continue not seeing the row until a new transaction starts. Reads from an asynchronous read replica may lag even after the primary has committed.

### 2.2. Flush Does Not Mean Durable Commit

`flush()` sends pending SQL so the DB checks constraints evaluated at statement time. The transaction can still roll back afterward; constraints deferred until commit can still fail. `saveAndFlush()` is **save + flush**, not "save + commit".

### 2.3. A Java Exception Is Not the Only Signal

Normal method return does not prove commit if a transaction opened by the caller/test remains active. With a `@Transactional` service, commit typically occurs when the call through the proxy completes **if the service actually owns the transaction**; if it joins the test's transaction, method return does not trigger commit. You must know who owns the transaction.

## 3. Hibernate/JPA: How Tests See Uncommitted Data

JPA uses a **persistence context** (first-level cache/identity map) to manage entities. For a managed entity:

~~~java
Order order = entityManager.find(Order.class, orderId);
order.setStatus(OrderStatus.PLACED);

Order again = entityManager.find(Order.class, orderId);
assertThat(again.getStatus()).isEqualTo(OrderStatus.PLACED);
~~~

The assertion can PASS via object identity alone, even when no `UPDATE` has executed. Dirty checking typically generates SQL at flush time (upon commit, explicit flush, or before a query depending on flush mode/provider).

### 3.1. Flush Timing Is Not Identical Across Providers

`FlushModeType.AUTO` may cause the provider to flush before certain queries or at commit; `COMMIT` changes that timing. With `IDENTITY` identifier generation, SQL `INSERT` may run early to obtain an ID; with a sequence allocator, insertion may be deferred. Therefore, do not teach false rules like "`save()` never sends SQL" or "`findById()` always queries the database".

### 3.2. Entity States and Persistence Context

| State | Description | Misconception to Avoid |
| --- | --- | --- |
| Transient | New object, not yet managed | Having an ID on the object does not prove a row exists |
| Managed | Tracked by persistence context | Changing a field does not guarantee UPDATE was flushed |
| Detached | No longer managed | Mutating a detached object does not auto-sync DB |
| Removed | Marked for deletion | Row may not be DELETEd until flush |

### 3.3. `clear()` Helps, but Does Not Replace Commit

After `entityManager.flush(); entityManager.clear();`, subsequent repository loads must go to the DB or another configured cache rather than returning the same managed object. This catches "re-reading a Java object", but if still inside the **same transaction**, queries will see that transaction's own uncommitted writes. Only an **independent reader after commit** verifies durability/visibility.

### 3.4. Second-Level Cache and Query Cache

Hibernate second-level cache, Spring `@Cacheable`, or Redis can return stale or fresh data differing from the DB. When a test needs to prove committed state, use a JDBC reader independent of the persistence context and bypass caches. Testing cache behavior should be separate, not mixed into DB proof via cache hits.

## 4. Spring TestContext: `@Transactional` Tests Normally Roll Back

Spring TestContext supports **test-managed transactions**. When a test method/class uses `@Transactional` with `TransactionalTestExecutionListener`, a transaction usually starts before the test method and **rolls back by default** afterward. Setup/teardown running in certain phases may also participate in the transaction; callbacks follow specific rules.

~~~java
@SpringBootTest
@Transactional
class MisleadingOrderIT {

    @Autowired OrderService orderService;
    @Autowired OrderRepository orderRepository;

    @Test
    void greenButDoesNotProveCommittedOrder() {
        UUID id = orderService.placeOrder(command()).id();

        assertThat(orderRepository.findById(id)).isPresent();
        // PASSES, but the test-managed transaction is still open.
        // Spring TestContext normally ROLLS BACK after the test.
    }
}
~~~

If `OrderService.placeOrder` uses `REQUIRED` propagation, it normally **joins the test's transaction** and does not commit when the service method returns. A passing test proves very little about the production commit boundary.

### 4.1. `@DataJpaTest` Is Transactional and Rolls Back by Default

Repository slices are convenient because each test rolls back data, but tests verifying flush/commit/visibility must intentionally adjust the boundary. `@DataJpaTest` may also fall back to an embedded DB instead of PostgreSQL if Testcontainers is misconfigured, creating false confidence about SQL dialect and constraint semantics.

### 4.2. `@Rollback(false)` and `@Commit`

These annotations instruct Spring to **end the test-managed transaction with a commit** instead of a rollback. However, commit still happens **after the test method**, so assertions inside the method before commit still do not prove commit succeeded. A commit-time failure at the end of the test can still fail the test; nevertheless, to assert committed DB state and after-commit callbacks, structure phases/boundaries with `TestTransaction` or `@AfterTransaction`.

### 4.3. `@AfterTransaction`

`@AfterTransaction` runs after the test-managed transaction ends (for the corresponding Spring test-managed transaction). Assertions on committed state can be placed there if the test is configured to commit and fixture/run IDs remain accessible. It is not a generic test lifecycle callback; ensure a real transaction is needed and cleanup is clear.

### 4.4. Common False Claims

- "Repository found the entity, so it was written to DB": it may only be seeing the object in the persistence context.
- "I called `flush()`, so it committed": flush still resides inside the transaction.
- "The service has `@Transactional`, so it committed": not if it joined the test transaction.
- "The test PASSED and rolled back cleanly, so production will PASS": rollback can bypass commit-time errors or after-commit behavior.
- "`@DirtiesContext` commits the transaction": no; it only affects the Spring context cache.

## 5. Cross-Cutting Scenario: Order and Transactional Outbox

Consider an Order API that creates an order and records an event intent for a publisher to send to Kafka:

~~~text
Client POST /orders
   |
OrderController
   |
OrderService.placeOrder()  @Transactional
   |-- INSERT orders
   |-- INSERT outbox_events
   +-- COMMIT (atomic)
           |
Outbox publisher (async)
   +-- Kafka order.created
           |
Order consumer
   +-- update downstream view
~~~

### 5.1. Business Invariants

1. Valid order: Order and outbox event commit together; never "Order exists while event intent is lost".
2. If outbox insert fails: **both Order and outbox roll back**.
3. Publish the event only after the intent has committed and the publisher retrieves the row.
4. When Kafka is down: Order/outbox can still commit; the event remains retryable per contract.
5. Kafka ack does not prove the consumer finished; verify that boundary separately if required.
6. Publisher retries/redelivery do not produce duplicate business effects, thanks to a stable event ID and consumer idempotency.

### 5.2. Illustrative Data Model

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    test_run_id VARCHAR(80) NOT NULL,
    external_ref VARCHAR(120) NOT NULL UNIQUE,
    status VARCHAR(40) NOT NULL,
    total_cents BIGINT NOT NULL CHECK (total_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES orders(id),
    event_type VARCHAR(100) NOT NULL,
    payload_json JSONB NOT NULL,
    published_at TIMESTAMPTZ NULL,
    test_run_id VARCHAR(80) NOT NULL
);

CREATE INDEX idx_outbox_run ON outbox_events(test_run_id);
~~~

This is a teaching schema example, not a mandatory migration for every project. With a production schema lacking `test_run_id`, use namespacing in business keys and a fixture registry rather than arbitrarily altering the production model.

### 5.3. Service Skeleton

~~~java
@Service
class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    OrderService(OrderRepository orders, OutboxRepository outbox) {
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResult placeOrder(PlaceOrderCommand command) {
        Order order = new Order(
            command.orderId(),
            command.testRunId(),
            command.externalRef(),
            OrderStatus.PLACED,
            command.totalCents()
        );
        orders.save(order);

        OutboxEvent event = new OutboxEvent(
            command.eventId(),
            order.getId(),
            "order.created",
            command.eventJson(),
            command.testRunId()
        );
        outbox.save(event);
        return new PlaceOrderResult(order.getId(), event.getEventId());
    }
}
~~~

Constructors, repository types, DTOs, and JSON serialization are assumed helpers. **The service return value is not proof of commit** if the caller/test holds an active transaction. The following exercises deliberately create red tests and fix them using proper read boundaries.

## 6. Testcontainers: Using Real PostgreSQL for SQL Evidence

H2/embedded DBs cannot replace PostgreSQL when verifying `JSONB`, constraint timing, SQLSTATE, transaction isolation, locks, commits, and JDBC driver semantics. Use PostgreSQL Testcontainers with production-like schema/migrations.

~~~java
@Testcontainers
@SpringBootTest
class OrderCommitIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
~~~

The example uses Testcontainers JUnit Jupiter and Spring TestContext dynamic properties. Add dependencies, migrations, and embedded-DB replacement config per project; image tags should be pinned per application policy. If a container stops while a cached Spring context still holds the old JDBC URL, other tests may fail randomly. Container scope must align with context reuse.

### 6.1. Two Different Readers

- `JpaRepository` inside the current transaction: checks domain mapping and dirty checking, can see uncommitted writes.
- `JdbcTemplate`/fresh JDBC connection, independent transaction: checks committed state and real SQL constraints.

If the datasource pool returns the same physical connection after a transaction finishes, what matters is **not sharing the same active transaction/snapshot/persistence context**, rather than the physical connection being permanently distinct. When testing **before commit**, use genuinely concurrent independent transactions/connections.

### 6.2. Do Not Annotate Out of Habit

Tests verifying commits normally **do not put `@Transactional` on the entire test**; let the application service own its transaction, call through the Spring proxy, and read via a fresh connection. When manual control of the test transaction is needed, use `TestTransaction` deliberately.

## 7. False-Green Type A: `save()` Has Not Flushed SQL

Suppose `orders.external_ref` has a unique constraint and `orders.total_cents` has `CHECK > 0`. The test below can be false-green:

~~~java
@DataJpaTest
class FalseGreenRepositoryIT {
    @Autowired OrderRepository orders;

    @Test
    void misleadingSaveAssertion() {
        Order invalid = orderWithInvalidTotal(-100);
        orders.save(invalid);

        assertThat(invalid.getTotalCents()).isEqualTo(-100);
        // Assertion only checks that the Java object holds -100.
        // Does not prove SQL was accepted or committed.
    }
}
~~~

Under some ID generation/flush modes, the database might receive the INSERT early and fail before the assertion; therefore this is a **risky pattern**, not guaranteed to reproduce on every ORM setup. For a deterministic experiment, use a managed entity update and control explicit flush:

~~~java
@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
class ConstraintFlushIT {
    @Autowired EntityManager entityManager;
    @Autowired OrderRepository orders;

    @Test
    void invalidManagedUpdateFailsWhenFlushed() {
        Order valid = existingManagedOrderWithPositiveTotal();
        valid.setTotalCents(-100);

        // Before flush: object changed, but DB may not have run UPDATE yet.
        assertThat(valid.getTotalCents()).isEqualTo(-100);

        assertThatThrownBy(entityManager::flush)
            .isInstanceOf(PersistenceException.class);
    }
}
~~~

`existingManagedOrderWithPositiveTotal` must seed a valid row and ensure the entity is managed, with the real constraint created by migration. Spring/provider may wrap `PersistenceException` into another type if invoked via a repository/translation layer; real tests should inspect cause/SQLSTATE per contract. In PostgreSQL, CHECK constraints are typically evaluated at statement execution, so explicit flush surfaces the error when UPDATE is sent.

### 7.1. Fixing the Test According to the Requirement

- Goal "SQL constraint is enforced": explicit flush and assert exception/root SQLSTATE in a transaction test.
- Goal "business operation commits successfully": let the service own the transaction, assert committed DB state from a separate reader.
- Goal "commit is rejected": test the exception at transaction completion/commit, not just `flush()`.

### 7.2. `flush()` Exposes Errors, It Does Not Make a Test Truly Green

If after flush the test still rolls back by default, `flush()` throwing no error only proves SQL was valid at that instant. Do not infer the row will exist after the test. If a statement fails inside a PostgreSQL transaction, roll back; do not keep querying/flushing in the same failed transaction to draw new conclusions.

## 8. False-Green Type B: Flush Succeeded, Yet Transaction Has Not Committed

This is the most common pitfall in integration tests: SQL was accepted by the database, but only inside the test's own transaction. A reader on the same connection sees the row; an independent reader does not. To observe clearly, use real PostgreSQL JDBC:

~~~java
@Test
void flushLikeSqlExecutionDoesNotMeanCommit() throws Exception {
    UUID orderId = UUID.randomUUID();
    String runId = "it-" + UUID.randomUUID();
    String externalRef = runId + "-order";

    try (Connection writer = dataSource.getConnection();
         Connection reader = dataSource.getConnection()) {

        writer.setAutoCommit(false);
        reader.setAutoCommit(true); // Each SELECT is a fresh transaction.

        try (PreparedStatement insert = writer.prepareStatement("""
                INSERT INTO orders
                    (id, test_run_id, external_ref, status, total_cents)
                VALUES (?, ?, ?, 'PLACED', 5000)
                """)) {
            insert.setObject(1, orderId);
            insert.setString(2, runId);
            insert.setString(3, externalRef);
            assertThat(insert.executeUpdate()).isEqualTo(1);
        }

        assertThat(countOrders(writer, orderId)).isEqualTo(1);
        assertThat(countOrders(reader, orderId)).isZero();

        writer.commit();

        assertThat(countOrders(reader, orderId)).isEqualTo(1);
    }
    // Cleanup scoped by runId on a separate committed connection.
}

private long countOrders(Connection connection, UUID id)
        throws SQLException {
    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT count(*) FROM orders WHERE id = ?")) {
        statement.setObject(1, id);
        try (ResultSet rows = statement.executeQuery()) {
            rows.next();
            return rows.getLong(1);
        }
    }
}
~~~

This code is a skeleton of a test class that injects `DataSource` and has applied the `orders` migration. `countOrders` must live in the same class/helper. **Run cleanup by exact ID in `finally` or a test-owned resource scope**; a "cleanup" comment alone does not clean data.

### 8.1. Why Is This Test Convincing?

- INSERT executed successfully in the writer transaction.
- Writer SELECT returns 1, proving the transaction itself sees pending writes.
- Reader SELECT before commit returns 0, proving it is not visible externally.
- Reader SELECT after commit returns 1, proving committed visibility.

There is no need to guess from a JPA logger showing `insert into orders`. SQL logs show the statement was sent; **they do not mean COMMIT succeeded**.

### 8.2. Try the Rollback Branch

Replace `writer.commit()` with `writer.rollback()` and assert the reader still returns 0. With default test-managed rollback, this is the real outcome if the test never explicitly commits.

### 8.3. Scope of Conclusion

A PostgreSQL `READ COMMITTED` reader sees new commits on the next statement. A `REPEATABLE READ` reader holding an old snapshot or an async replica might not see it immediately; that alone does not prove the writer failed to commit. To verify real commit, pick a fresh connection to the primary and a fresh transaction/snapshot.

## 9. False-Green Type C: Spring Service Joins the Test Transaction

Placing `@Transactional` on a test can prevent the production service from ever being exercised at its commit boundary:

~~~java
@SpringBootTest
@Transactional
class MisleadingServiceIT {
    @Autowired OrderService orderService;
    @Autowired OrderRepository orders;

    @Test
    void doesNotProveCommit() {
        UUID orderId = UUID.randomUUID();
        PlaceOrderResult result = orderService.placeOrder(
            validCommand(orderId)
        );

        assertThat(orders.findById(result.orderId()))
            .isPresent(); // Test transaction is still active.
    }
}
~~~

### 9.1. Why Doesn't the Service Commit?

With default `REQUIRED` propagation, the transaction interceptor joins the already-open test transaction. The service returns its result, while the **test-managed transaction** retains control over commit/rollback. At the end of the test Spring rolls back by default, leaving no Order externally.

### 9.2. Fastest Fix: Do Not Wrap the Entire Test in a Transaction

~~~java
@SpringBootTest
class CommittedServiceIT {
    @Autowired OrderService orderService;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderAndOutboxAreCommitted() {
        String runId = uniqueRunId();
        PlaceOrderCommand command = validCommand(runId);

        PlaceOrderResult result =
            orderService.placeOrder(command);

        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
    }
}
~~~

Helpers/DTOs here are illustrative. This test requires the service to be called through the **Spring proxy**, the `@Transactional` service to actually manage commit, JDBC to read in a fresh transaction, and cleanup by run ID. If the service uses `@Async` or returns `202 Accepted` for a worker to process later, the return value may only indicate acceptance; you must then await the worker's committed state with a deadline.

### 9.3. Do Not Put Repository Assertions Inside the Same Service Transaction

A test calling `orderRepository.findById()` inside the same `@Transactional` method under test does not prove commit. Place assertions **after the service call completes** in a non-transactional test using independent JDBC.

## 10. Controlling the Test Transaction Deliberately with `TestTransaction`

Sometimes a test needs to set up/execute within a test-managed transaction and then explicitly commit before asserting. Spring provides `org.springframework.test.context.transaction.TestTransaction` when a transaction is managed by the test framework.

~~~java
@SpringBootTest
@Transactional
class ExplicitCommitIT {
    @Autowired OrderService orderService;
    @Autowired JdbcTemplate jdbc;

    @Test
    void committedStateIsVisibleAfterTestTransactionEnds() {
        String runId = uniqueRunId();
        PlaceOrderResult result =
            orderService.placeOrder(validCommand(runId));

        assertThat(TestTransaction.isActive()).isTrue();

        TestTransaction.flagForCommit();
        TestTransaction.end(); // Commit test-managed transaction now.

        assertThat(TestTransaction.isActive()).isFalse();
        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
    }
}
~~~

Helpers must be implemented, and the test must clean up committed rows by run ID afterward. `TestTransaction.end()` terminates the transaction according to the flag set; if commit fails, the exception must FAIL the test. Once the test method is outside the test transaction, `JdbcTemplate` autocommit queries perform fresh reads. Do not call `flagForCommit` in a test without an active test-managed transaction.

### 10.1. Starting a New Phase with `TestTransaction.start()`

After `end()`, you can call `start()` to open a new test-managed transaction—useful for a subsequent read phase—but if the new transaction rolls back, any writes in that phase roll back. Do not treat the new transaction as durability proof of the old phase if queries are masked by JPA cache; clear/JDBC reader is appropriate.

### 10.2. `@AfterTransaction` as an Assertion Location

If a test method is marked `@Commit`, `@AfterTransaction` can assert committed state because the callback runs after the test transaction ends. However, if the class has multiple methods, field state/test instance lifecycle and cleanup must be managed clearly so the callback reads the right run. Test methods are usually easier to read when explicit `TestTransaction.end()` sits right before JDBC assertions.

### 10.3. Do Not Commit All Tests Just to "Look Real"

Many repository tests aim to be fast and isolated; default rollback is sensible. Only scenarios requiring committed visibility, deferred constraints, or after-commit behavior should commit explicitly. Every committing test must clean up by ownership and never run unconditional `DELETE FROM orders`.

## 11. False-Green Type D: Entity Cache Makes Queries Look Like DB Proof

Example:

~~~java
@Transactional
@Test
void deceptiveReadback() {
    Order order = managedOrder();
    order.setStatus(OrderStatus.PAID);

    assertThat(repository.findById(order.getId()))
        .get()
        .extracting(Order::getStatus)
        .isEqualTo(OrderStatus.PAID);
}
~~~

When the persistence context manages the same object, the test can read the modified state even if no SQL UPDATE ran. Fix at two levels:

~~~java
entityManager.flush(); // Expose statement-time DB constraints.
entityManager.clear(); // Discard stale managed objects.

Order reloaded = repository.findById(orderId)
    .orElseThrow();
assertThat(reloaded.getStatus()).isEqualTo(OrderStatus.PAID);
~~~

**However:** if the code remains inside the same transaction, the reload sees its own uncommitted changes. To verify committed durability, end the transaction first and query through an independent reader. Do not treat `clear()` as a commit command.

### 11.1. Native SQL or JPA Query?

A JPA JPQL query under `FlushModeType.AUTO` can trigger a flush and still read inside the same transaction. A native JDBC reader from an independent connection separates both persistence context and transaction. A test may need both: JPA mapping assertions and committed JDBC assertions.

## 12. Testing Through Real HTTP: The Transaction Lives on the Server Thread

A `@SpringBootTest(webEnvironment = RANDOM_PORT)` runs an embedded server and the client calls over a real socket. The request is processed on a server thread, normally **not sharing the JUnit thread's test-managed transaction**.

~~~java
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderHttpCommitIT {
    @Autowired TestRestTemplate rest;
    @Autowired JdbcTemplate jdbc;

    @Test
    void returnsCreatedOnlyAfterServiceCommit() {
        String runId = uniqueRunId();
        PlaceOrderHttpRequest request = validHttpRequest(runId);

        ResponseEntity<PlaceOrderHttpResponse> response =
            rest.postForEntity(
                "/orders",
                request,
                PlaceOrderHttpResponse.class
            );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        UUID id = response.getBody().orderId();
        assertThat(countOrder(jdbc, id)).isEqualTo(1);
    }
}
~~~

`TestRestTemplate` may be provided when using Spring Boot web test dependencies; API/DTOs above are illustrative and version-specific imports must be verified. Do not place `@Transactional` on the test and assume it rolls back server-thread data; committed data must be cleaned up explicitly.

### 12.1. Compared with `MockMvc`

| Invocation Style | Boundary Under Test | Transaction Implication |
| --- | --- | --- |
| Service method directly from `@Transactional` JUnit test | Spring service bean | `REQUIRED` typically joins test transaction |
| `MockMvc` synchronous request | Spring MVC stack without real socket | May run on test thread and join test-managed transaction; depends on async handling |
| `RANDOM_PORT` + HTTP client | TCP/HTTP + server request thread | Server transaction is normally independent of JUnit transaction |
| Application/service triggers async worker | Different queue/thread/process | Must await worker committed effect |

`MockMvc` is very useful for validation/controller/security and MVC serialization, and is not inherently lower quality. Just avoid inferring it tests the same commit boundary as a real HTTP server. If a `MockMvc` test is non-transactional, the service can still commit normally; base conclusions on actual transaction ownership.

### 12.2. HTTP 201 Does Not Automatically Guarantee All Side Effects Finished

If the controller returns `201` after a normal service transaction, local DB commit may be complete. But if the code fires an async event or returns `202 Accepted`, do not assume the Kafka consumer already processed it. Assert at the boundary where the requirement lives.

### 12.3. Comparing App Response Against the Database

An API might return a body ID even if insert fails later at commit; integration tests must assert HTTP status and committed DB state, as well as constraint-violation-to-HTTP-error mapping, rather than only deserializing the response.

## 13. Commit-Time Constraints: Errors That Appear Only at Transaction Completion

Most non-deferrable CHECK/NOT NULL/UNIQUE/FK constraints in PostgreSQL fail when the statement executes. However, PostgreSQL supports `DEFERRABLE` constraints for certain types such as UNIQUE/FK/EXCLUDE (not CHECK/NOT NULL in this manner). With a deferred constraint, `flush()` can succeed while `COMMIT` fails.

### 13.1. Illustrative DDL

~~~sql
CREATE TABLE commit_probe (
    id UUID PRIMARY KEY,
    external_ref TEXT NOT NULL,
    CONSTRAINT uq_commit_probe_ref
        UNIQUE (external_ref)
        DEFERRABLE INITIALLY DEFERRED
);
~~~

### 13.2. One Transaction Containing Two Duplicate Rows

~~~text
BEGIN;
INSERT INTO commit_probe(id, external_ref) VALUES (id1, 'same-key');
INSERT INTO commit_probe(id, external_ref) VALUES (id2, 'same-key');

-- Statements/flush may succeed.
COMMIT;
-- PostgreSQL rejects due to deferred UNIQUE.
-- Transaction is not committed.
~~~

If a test only inserts/flushes and rolls back by default at the end, it can PASS without discovering the constraint that explodes on COMMIT. This is a strong negative control to verify that the test harness actually reaches the commit boundary.

### 13.3. JUnit Integration Test

~~~java
@Test
void deferredConstraintMustFailOnCommit() {
    String externalRef = "it-" + UUID.randomUUID();

    assertThatThrownBy(() -> transactionTemplate.execute(status -> {
        jdbc.update(
            "INSERT INTO commit_probe(id, external_ref) VALUES (?, ?)",
            UUID.randomUUID(), externalRef
        );
        jdbc.update(
            "INSERT INTO commit_probe(id, external_ref) VALUES (?, ?)",
            UUID.randomUUID(), externalRef
        );
        // Callback returns normally. TransactionTemplate commit happens after.
        return null;
    })).isInstanceOf(DataAccessException.class);
}
~~~

The example assumes `TransactionTemplate` uses the PostgreSQL transaction manager and `JdbcTemplate` participates in the same transaction. The framework may wrap commit exceptions into `TransactionSystemException` or another translated exception; for strict checks, inspect exception cause/SQLSTATE `23505`. **The assertion wraps the entire `transactionTemplate.execute`**, not just the two INSERT calls.

### 13.4. Do Not Put `@Transactional` on the Test Outside `transactionTemplate`

If `TransactionTemplate` uses `REQUIRED` propagation and the test already opened a transaction, it joins the test transaction so returning from the callback does not commit yet. Keep the test **non-transactional** or configure a deliberate separate transaction boundary so the negative control truly reaches COMMIT.

## 14. AOP/Self-Invocation Can Break Expected Transaction Boundaries

Spring `@Transactional` typically relies on proxies. Calling `this.saveOrder()` within the same bean can bypass the proxy advice on the annotated method, preventing a transaction from opening as expected.

~~~java
@Service
class OrderFacade {
    public void placeOrder() {
        this.saveInTransaction(); // Self-invocation may bypass proxy.
    }

    @Transactional
    public void saveInTransaction() {
        // ...
    }
}
~~~

### 14.1. Designing Clear Transaction Ownership

Move the transactional operation into a separate injected bean; invoke it through the Spring bean and test the public production entrypoint. Or use `TransactionTemplate` for explicit transaction boundaries. Never call an annotated method via reflection/`new` instance and conclude Spring AOP was tested.

### 14.2. `REQUIRES_NEW` Propagation

A `REQUIRES_NEW` method can commit its own transaction even when the outer test-managed transaction rolls back. Therefore "JUnit rollback cleans up everything" can be false; inspect rows committed by the inner transaction and clean them up. If Order+Outbox atomicity is required, `REQUIRES_NEW` on outbox can break the invariant: outbox commits first while the outer order transaction rolls back.

### 14.3. `NESTED` and Savepoints

`NESTED` generally relies on savepoints when supported by the transaction manager; releasing a savepoint **is not equivalent to a top-level commit**. Tests must verify top-level transaction outcome and rollback behavior. Do not infer `NESTED` committed independently merely because the nested block returned.

## 15. False Passes Around After-Commit Callbacks

Applications may use `TransactionSynchronization.afterCommit()` or `@TransactionalEventListener(phase = AFTER_COMMIT)` to run work after commit.

~~~java
@Component
class OrderCreatedListener {
    private final AuditRecorder audit;

    OrderCreatedListener(AuditRecorder audit) {
        this.audit = audit;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void onOrderCreated(OrderCreated event) {
        audit.recordOrderCreated(event.orderId());
    }
}
~~~

If the event is published **inside a test-managed transaction that then rolls back**, an `AFTER_COMMIT` listener normally **never runs**. A test mocking `applicationEventPublisher.publishEvent` and verifying invocation only proves the event fired inside the JVM, not that the after-commit callback ran.

### 15.1. Testing the Commit Phase

1. Invoke the service in an application-owned transaction or use `TestTransaction.flagForCommit()/end()`.
2. Assert committed business state via JDBC.
3. Observe listener effects at the real boundary: committed audit row or external test provider ledger.
4. Test the rollback branch and assert **no after-commit effect**.
5. For async listeners, await the committed outcome with a deadline; do not guess with `Thread.sleep`.

### 15.2. Writing to the Database in `AFTER_COMMIT` Requires a New Transaction

During the after-commit phase, transaction resources may still be bound to the thread even though the original transaction has completed. If the listener needs a durable DB write, use a **new** transaction (e.g., a separate bean with `@Transactional(propagation = REQUIRES_NEW)`) per Spring semantics; the test must prove the audit row actually committed. Calling a repository from the listener and seeing a "save" log is insufficient.

### 15.3. Crash Window of After-Commit Callbacks

After DB commit, the process may crash before the callback/publish runs; an in-memory callback is not a durable queue. Transactional outbox turns the event intent into a row committed alongside business state so a publisher can resume after a crash. Crash/restart tests should observe outbox recovery rather than claiming callbacks alone guarantee exactly-once delivery.

## 16. Testing Atomicity: Order and Outbox Must Commit Together

With a transactional outbox, the requirement is not "Order called save and Event called save", but **both commit together or both roll back together**.

### 16.1. Success: Committed Order and Outbox

~~~java
@SpringBootTest
class OrderOutboxAtomicityIT {
    @Autowired OrderService service;
    @Autowired JdbcTemplate jdbc;

    @Test
    void commitsOrderAndOutboxTogether() {
        String runId = uniqueRunId();
        PlaceOrderCommand command = validCommand(runId);

        PlaceOrderResult result = service.placeOrder(command);

        assertThat(countOrder(jdbc, result.orderId()))
            .isEqualTo(1);
        assertThat(countOutbox(jdbc, result.eventId()))
            .isEqualTo(1);
        assertThat(outboxAggregateId(jdbc, result.eventId()))
            .isEqualTo(result.orderId());
    }
}
~~~

Here the test is **not** annotated with `@Transactional`; the service transaction is managed by the Spring proxy. The JDBC test queries are fresh queries after the service returns/commits. Assert payload/event type and run ID as required by the contract, not just counts.

### 16.2. Failure Injection: Outbox Save Fails

A negative scenario can supply an event ID colliding with an already-committed row to trigger a unique constraint violation:

~~~text
Given:
  outbox event E already committed (belongs to test fixture)

When:
  create Order O2
  attempt to insert outbox event E again

Then:
  application transaction fails
  O2 is NOT committed
  previous outbox E remains unchanged
  no new event intent for O2
~~~

Test:

~~~java
@Test
void rollsBackOrderWhenOutboxInsertFails() {
    String runId = uniqueRunId();
    UUID reusedEventId = seedExistingCommittedEvent(runId);
    UUID attemptedOrderId = UUID.randomUUID();

    assertThatThrownBy(() -> service.placeOrder(
        commandWithIds(runId, attemptedOrderId, reusedEventId)
    )).isInstanceOf(RuntimeException.class);

    assertThat(countOrder(jdbc, attemptedOrderId)).isZero();
    assertThat(countOutbox(jdbc, reusedEventId)).isEqualTo(1);
}
~~~

The exception type here is broad because Spring/JPA translation can vary; a real integration suite should assert root SQLSTATE `23505` or the domain exception mapping **matching the contract**, not use "any RuntimeException means PASS" as the sole oracle. The decisive check is that the new Order was not committed.

### 16.3. Converse: Order Insert Fails

If `orders.external_ref` is duplicated, the outbox event for the new order attempt **must not exist**. Test both directions. If the service uses two separate transactions or incorrect `REQUIRES_NEW`, the test can catch an orphan outbox.

### 16.4. This Test Proves Local DB Atomicity

Order+Outbox in one transaction proves atomic DB intent; it does **not** prove the Kafka record or downstream action occurred. A separate test must verify the publisher and consumer.

## 17. Distinguishing Successful Commit from Event Published to Kafka

A proper flow looks like this:

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant S as OrderService
    participant P as PostgreSQL
    participant W as Outbox Publisher
    participant K as Kafka
    participant C as Consumer
    T->>S: placeOrder(command)
    S->>P: INSERT Order + Outbox
    P-->>S: COMMIT succeeds
    S-->>T: orderId/eventId
    T->>P: Independent SELECT
    Note over T,P: Assert committed Order + Outbox
    T->>W: trigger publisher in test
    W->>K: Produce event E
    K-->>W: Acknowledgement
    C->>K: Poll event E
    C->>P: Commit inbox/projection
    T->>P: Await committed projection
~~~

### 17.1. Kafka Unavailable Does Not Erase the Database Commit

If the broker goes down after Order/Outbox commit, the outbox row remains a durable intent by design. The test should assert that Order and Outbox committed, `published_at`/publish state remains retryable, and once the broker recovers the publisher can publish.

### 17.2. Producer Ack Differs from Consumer Commit

Kafka producer ack states that the broker acknowledged the record per producer configuration; it does not prove the consumer read/committed the business effect. If the requirement only demands the event be enqueued, assert broker read via an independent consumer. If the requirement demands downstream projection, await **committed consumer-side DB state** by correlation ID.

### 17.3. Avoid "Testing That `publishEvent()` Was Called"

Mockito verifying `publisher.publish(...)` or `KafkaTemplate.send(...)` is only an in-JVM interaction assertion and does not guarantee broker acknowledgement. When practicing with Testcontainers, keep the real broker for the integration boundary being proven.

### 17.4. Exactly-Once Is a Scoped Concept

The publisher can send an event, lose the acknowledgement, and retry; Kafka may receive duplicate logical events depending on scope/idempotent producer semantics. The consumer should have an inbox/unique event ID so it never executes the business effect twice. Tests should assert an exactly-once **business effect per event ID**, rather than claiming the network provides end-to-end exactly-once just because a test saw one record.

## 18. Reading Committed State from an Independent Transaction

There are two distinct observations:

### 18.1. Before Commit: Prove Reader Cannot See Data

Create separate writer and reader transactions. Writer inserts/flushes, but **has not committed**. Reader queries and asserts 0. Ensure the reader does not accidentally join the writer's transaction via Spring thread-bound transactions.

### 18.2. After Commit: Prove Reader Sees Data

Let the writer COMMIT, then let the reader open a fresh transaction/snapshot and query. Under PostgreSQL `READ COMMITTED`, the next statement in the reader sees the new commit. If the reader holds an old `REPEATABLE READ` snapshot, end/restart the transaction; query the primary rather than an async replica to avoid replication lag.

### 18.3. Using `TransactionTemplate` to Separate Reader/Writer

~~~java
TransactionTemplate writeTx = new TransactionTemplate(txManager);
TransactionTemplate readTx = new TransactionTemplate(txManager);
readTx.setReadOnly(true);

UUID id = UUID.randomUUID();

writeTx.execute(status -> {
    jdbc.update("""
        INSERT INTO orders(id,test_run_id,external_ref,status,total_cents)
        VALUES (?, ?, ?, 'PLACED', ?)
        """, id, runId, runId + "-o1", 5000);
    return null;
}); // COMMIT happens when execute() finishes.

Long persisted = readTx.execute(status ->
    jdbc.queryForObject(
        "SELECT COUNT(*) FROM orders WHERE id = ?",
        Long.class, id
    )
);
assertThat(persisted).isEqualTo(1L);
~~~

This skeleton assumes **no active outer transaction**, JDBC and TransactionTemplate share the exact right `PlatformTransactionManager`, and the Testcontainers schema is ready. If both templates use `REQUIRED` propagation inside a `@Transactional` test, they can join the test transaction and lose independence. `REQUIRES_NEW` can open a separate transaction, but watch outer connection/visibility and connection pool capacity.

### 18.4. Do Not Treat a Self-Populated Read API Cache as Proof

If an HTTP GET response comes from Redis just seeded by the test, it does not prove PostgreSQL committed. Use JDBC queries and cache assertions separately. When the requirement is a user-facing read API after commit, assert both: committed DB state and GET response per the consistency contract.

## 19. Avoiding False-Green Tests Caused by Weak Assertions

| Weak Assertion | Why It Can False-Pass | Better Assertion |
| --- | --- | --- |
| `assertThat(order.getId()).isNotNull()` | ID can be generated in memory | Independent reader sees committed row |
| `verify(repository).save(order)` | Only proves method was called | Real SQL/transaction outcome |
| `assertThat(repository.findById(id)).isPresent()` in same tx | Persistence context sees object | Commit then query via JDBC/new tx |
| `entityManager.flush()` throws no error | Can still roll back or fail deferred constraint on commit | Commit and assert with reader |
| HTTP 201 response | Handler may return before async workflow | Committed DB + follow-up state |
| EventPublisher called | Callback may run before rollback | Committed outbox / broker ack |
| Kafka producer send future created | Future not yet completed | Producer ack and broker read |
| `Thread.sleep(500)` then query | Async timing, non-deterministic | Await committed condition with deadline |
| DB row count > 0 | Could be leftover row from prior test | Count by unique run/order/event ID |
| No event seen within 50ms | Consumer may not be ready yet | Quiescent state or meaningful bounded observation |

### 19.1. Assertions Must Identify the Logical Operation

Attach explicit `testRunId`, `orderId`, `eventId`, and business operation keys; a test with 3 rows from other runs must never PASS "created one row" via `SELECT count(*) > 0`.

### 19.2. Testing "No Side Effect" Is Harder Than "Has Side Effect"

If an async listener has not run yet, reading 0 immediately **does not prove** the listener will never run. For rollback cases:

- Verify transaction rollback completed.
- Read **durable outbox state** to prove no intent exists.
- Wait for/reach a quiescence checkpoint of publisher/consumer if they might be running.
- Assert the test provider ledger has no entry for the operation key after work settles.

### 19.3. Multi-Layer Oracles Must Be Consistent

For example, a PLACED Order has an outbox event, the event has the right aggregate ID, and downstream consumer state carries the same operation ID. A test that only counts 1 outbox row without checking payload/event identity can PASS even if the event references the wrong order.

## 20. Negative Controls: Proving a Test Turns Red When the System Is Wrong

A proper integration test must not only PASS on correct code; it must **FAIL when a key invariant is intentionally broken**. Do not leave permanent mutations in production code; create a fault test configuration or negative test scenario:

| Controlled Fault | Which Test Must Turn Red? | Why |
| --- | --- | --- |
| Remove COMMIT / force rollback | Committed-state test | Independent reader sees no row |
| Remove `flush()` in constraint-only test | Statement constraint test | Pending SQL not exposed before rollback |
| Duplicate deferred UNIQUE key | Commit negative test | Flush may pass, commit must fail |
| Outbox insert throws SQL error | Atomicity test | Order must not commit alone |
| Put Outbox in wrong `REQUIRES_NEW` | Rollback atomicity test | Leaves orphan event intent |
| Skip publisher | Broker publishing test | No Kafka ack/record |
| Skip consumer commit | Downstream outcome test | Ledger not updated |
| Use stale JPA EntityManager | Reader independence test | Same-context read misleads |
| Reuse old consumer group | Kafka event correlation test | Offset/readiness bug surfaces |
| Cleanup deletes other runs' rows | Isolation test | Sibling-run rows affected |

### 20.1. Implementing Negative Controls

Create a controlled throwing fake `OutboxRepository` only inside a focused test configuration when testing transaction rollback; however, to test **real DB constraint timing**, use PostgreSQL Testcontainers and real constraints. Document the scope of mocks/fakes clearly: a mocked repository exception does not prove SQL errors at flush/commit.

### 20.2. When a Mutation Fails to Turn the Test Red

If replacing `COMMIT` with `ROLLBACK` still leaves the test green, the assertion is reading too early or from a non-independent source. If deleting the outbox insert leaves the test green, the test is not verifying atomic intent. Fix the oracle rather than merely adding more tests.

## 21. Fault Injection: Placing Errors at the Right Point

A failure can occur across 5 phases:

~~~text
A: before persistence method
B: during flush/SQL execution
C: during COMMIT
D: after COMMIT, before after-commit publisher
E: after Kafka publish, before consumer commit
~~~

### 21.1. At A

Validation/domain exception before SQL: transaction has written nothing. The test should assert no Order/Outbox in DB and proper API mapping.

### 21.2. At B

Unique/NOT NULL/CHECK violation at statement execution: test explicit flush (if testing repository) or let service transaction complete and assert exception; rollback must remove all pending writes.

### 21.3. At C

Deferrable constraint failure or connection loss during COMMIT: the client may receive an error, but outcome ambiguity differs. With a deterministic deferred constraint, expect commit failure/rollback. With connection loss at commit, query the operation ID on a fresh connection to reconcile: **never assume uncommitted by default**.

### 21.4. At D

DB committed, but process crashed before callback/publisher: Order/Outbox exist; event may not have reached Kafka. Test restarting the publisher and verify outbox recovery—do not roll back the Order just because the broker has not received it.

### 21.5. At E

Kafka received the record, consumer failed processing or acknowledgement was lost. The event may be redelivered. Test inbox/dedup, consumer DB commit, and retry/DLT per policy; never equate "send succeeded" with "business processing succeeded".

### 21.6. Checkpoints Instead of Sleep

In-process tests use latches/barriers or test-only hooks at chosen boundaries: after SQL insert, before commit, immediately after committed row, after broker ack. For external processes, use controlled test HTTP hooks/IPC. Ensure `finally` releases all barriers so CI never deadlocks if an assertion fails.

## 22. Concurrency: Reading and Writing in Different Transactions

A race test can have a reader query between flush and commit:

~~~mermaid
sequenceDiagram
    participant W as Writer thread (Tx A)
    participant DB as PostgreSQL
    participant R as Reader thread (Tx B)
    W->>DB: INSERT + flush
    W-->>R: checkpoint "SQL executed, not committed"
    R->>DB: SELECT by orderId
    DB-->>R: 0 rows
    R-->>W: checkpoint "read complete"
    W->>DB: COMMIT
    W-->>R: checkpoint "commit completed"
    R->>DB: SELECT in fresh snapshot
    DB-->>R: 1 row
~~~

### 22.1. Why Use Barriers?

`Thread.sleep(100)` does not control thread scheduling, GC, connection pools, or database latency. Barriers let the test know deterministically that the reader queried **after flush but before commit**, proving the visibility boundary. Waits carry timeouts to avoid hanging CI.

### 22.2. Are Two Java Threads Automatically Two Independent DB Transactions?

Spring transaction contexts are typically thread-bound, so two threads usually get separate transactions; however, a helper could accidentally share a JDBC connection (not thread-safe) or query a cache instead of the DB. Open/close separate connections and ensure sufficient pool size and proper isolation.

### 22.3. Connection Pool Exhaustion

If the writer holds one connection and the reader waits on a pool of size 1, the reader cannot proceed to query before commit: the test deadlocks/times out instead of proving visibility. For concurrent connection tests, provision a pool large enough for concurrent transactions and record effective pool config in diagnostics.

### 22.4. Isolation Levels

In PostgreSQL, a new `READ COMMITTED` statement sees recently committed writes; `REPEATABLE READ`/`SERIALIZABLE` use different snapshot semantics and may require a new transaction. Do not conclude "reader did not see it = writer did not commit" without knowing snapshot and replica status.

## 23. Verifying Transaction Manager, Proxy, and Connection Ownership

When a test "committed" yet the reader still does not see the row, check:

1. Was the service obtained from the Spring Context, or instantiated manually with `new`?
2. Is `@Transactional` on a public method intercepted by proxy, or self-invoked?
3. Did the service join the test transaction (`REQUIRED`), or open its own?
4. Do `TransactionTemplate` and `JdbcTemplate` use the same datasource/transaction manager, or two different databases?
5. Is the test querying the primary DB or a lagging replica?
6. Could Hibernate persistence context/caches be returning stale state?
7. Is the reader holding a `REPEATABLE READ` snapshot taken before commit?
8. Did transaction commit fail due to an exception/deferred constraint that was caught/swallowed?
9. Is an `@Async`/scheduled Kafka consumer committing in another unfinished transaction?
10. Did background cleanup/purge delete the row after commit and before the assertion?

### 23.1. Safe Diagnostic Log

~~~text
testAttemptId      = it-commit-a3
threadName         = junit-worker-3
transactionActive  = true
txOwner            = test-managed
propagation        = REQUIRED
orderId            = order-test-782
flushCompleted     = true
commitObserved     = false
readerIsolation    = READ_COMMITTED
readerSource       = postgres-primary
outboxEventId      = event-test-783
~~~

These values are illustrative, not an automatic Spring API dump. Never log passwords/PII. Do not take a "Transaction is active" log as commit proof; require after-transaction status and committed state.

## 24. Asynchronous Assertions: Waiting for the Right State, Not Guessing

After COMMIT, the outbox publisher and Kafka consumer may run asynchronously. Asserting `consumer_projection.count == 1` right after the service returns can fail even when the system works; asserting "no projection" right then can false-pass simply because the consumer has not processed yet.

### 24.1. Awaitility with Committed JDBC Reads

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*)
            FROM order_projections
            WHERE source_event_id = ?
              AND test_run_id = ?
            """,
            Long.class,
            eventId,
            runId
        );
        assertThat(count).isEqualTo(1L);
    });
~~~

This snippet requires Awaitility, a JDBC reader not wrapped in an old test transaction/snapshot, and a consumer actually capable of processing the event. Polling uses an explicit deadline rather than `Thread.sleep(2000)`. If the consumer works properly yet reads a stale replica, awaiting may be measuring replication lag rather than business logic; distinguish boundaries.

### 24.2. Testing No Event After Rollback

When the service transaction rolls back and no outbox row exists, assert the **durable invariant**: no outbox intent exists. If an async publisher runs on another test-owned queue/scheduler, stop/await quiescence before confirming zero publish/provider effects. Never treat a single 0-Kafka-messages check after 50 ms as negative proof.

### 24.3. Do Not Let Awaitility Mask a Commit Failure

If `placeOrder()` swallows an exception and returns "pending" while the DB transaction rolls back, having Awaitility wait 10 seconds for the Order is futile. Tests must assert the expected exception/API contract and read DB state rather than catching everything and waiting until timeout as "eventual".

### 24.4. Completion Differs from Acceptance

HTTP `202 Accepted` typically means the request was received/job intent recorded, not business completion. Tests must await the job ledger reaching `COMPLETED` or downstream committed state; never treat 202 as committed transactions in downstream subsystems.

## 25. Fixture Ownership: Committed Tests Need Active Cleanup

Default rollback in `@Transactional` tests is convenient because rolled-back rows leave no trace. Once switching to real commits/HTTP, **data persists after the test**. Without cleanup, subsequent tests hit unique conflicts or old events and false-PASS/FAIL.

### 25.1. Use Unique Run IDs

~~~java
String runId = "it-" + UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID eventId = UUID.randomUUID();
String externalRef = runId + ":order-001";
~~~

Do not rely solely on timestamps, test method names, or fixed sequences when CI runs multiple forks/shards. Embed run/attempt IDs into business keys or test-owned columns/manifests; avoid PII in fixtures.

### 25.2. Dependency-Ordered Cleanup

~~~text
1. Stop test-owned outbox publisher/consumer and scheduled jobs.
2. Await in-flight operations / quiescence.
3. Capture failure evidence (if test failed) before destructive cleanup.
4. Delete consumer projections/inbox rows by test-run/event IDs.
5. Delete outbox rows belonging to run.
6. Delete orders and related child rows belonging to run.
7. Verify absence using independent DB reader.
8. Release test-owned topics/queues/stubs/containers.
~~~

Never wipe shared tables with `TRUNCATE ... CASCADE`, Redis with `FLUSHDB`, or shared Kafka topics. If tests share a broker, use per-run consumer groups and filter by event IDs; cleanup must never disturb sibling runs.

### 25.3. Teardown Can Fail Too

If a test assertion FAILS and cleanup also fails, preserve the primary assertion failure, attach the cleanup exception as suppressed/secondary, and log resource IDs. If the test PASSES but cleanup FAILS, CI must surface the failure rather than staying green with leaked data. A test resource registry can manage handles.

### 25.4. Never Clean Up Before Capturing Evidence

When a test fails at commit, retain SQLSTATE, transaction exception, outbox state, and HTTP/Kafka request journals before deleting rows. A passing rerun after cleanup does not erase the fact that the first attempt failed; artifacts per attempt need distinct, immutable paths.

## 26. Layering Tests to Be Both Fast and Real

| Test Layer | Dependencies | Goal | Limitation |
| --- | --- | --- | --- |
| Unit test | Fakes/mocks | Domain validation, state transitions | Does not prove DB flush/commit |
| JPA slice | EntityManager + DB | Mapping, SQL generation, immediate constraints | Default transaction rollback |
| Repository transaction IT | PostgreSQL Testcontainer + explicit commit | Deferred constraints, transaction visibility | Does not prove HTTP/Kafka |
| Service IT | Spring context + real Postgres | Service-owned commit and outbox atomicity | Does not prove HTTP request thread |
| HTTP IT | Spring `RANDOM_PORT` + client + Postgres | Controller-service-DB boundary | Async downstream needs await |
| Messaging IT | Kafka Testcontainer + outbox publisher/consumer | Broker/consumer committed effects | Higher latency, needs isolation |
| Crash/recovery IT | Worker process + DB + broker | Durable outbox/restart behavior | High cost, select critical cases |

### 26.1. Choosing the Test Level via "Minimum Required Evidence?"

- Does the unique/CHECK constraint work when SQL runs? JPA slice + explicit flush may suffice.
- Does deferred UNIQUE fail on COMMIT? PostgreSQL transaction IT with real commit.
- Do Order and outbox commit together? Service IT.
- Is HTTP 201 returned only after transaction success? HTTP IT.
- Does the broker receive the record and consumer persist the outcome? Messaging IT.
- Does crash after commit, before publish recover? Crash/restart IT.

Not every test needs the full stack, but **never lower the evidence bar** required by the requirement.

## 27. Guided Practice: From False Green to True Green

### 27.1. Intentional Red Phase

Create a JPA test with an invalid managed entity without calling flush, asserting only on the Java object. Record that the test PASSES even though the database constraint rejects that state. Add an explicit flush and observe the test fail. Do not keep the false-green test as a final regression guard.

### 27.2. SQL Verification Phase

Seed a valid entity, set an invalid field, explicitly flush, assert the exact SQL exception/constraint, roll back, and verify no invalid row exists. Use PostgreSQL Testcontainer instead of an embedded DB when constraints/dialect depend on PostgreSQL.

### 27.3. Transaction Visibility Phase

One transaction inserts/flushes; an independent reader querying before commit gets 0; after commit gets 1. Repeat with rollback: reader always gets 0. Watch isolation, pool size, and avoid reusing the same transaction.

### 27.4. Commit-Deferred Constraint Phase

Create `DEFERRABLE INITIALLY DEFERRED UNIQUE`, insert two duplicate rows in one transaction. Confirm statements complete, then assert `commit` fails; independent reader sees 0 new rows. Demonstrate how a flush/rollback-only test misses this bug.

### 27.5. Service Integration Phase

Call `OrderService.placeOrder()` through the Spring bean from a **non-transactional** test. Assert Order and Outbox committed via JDBC, and inject a SQL error on outbox insert to assert both roll back.

### 27.6. HTTP Phase

Call the real endpoint on a random port: valid request returns expected status and DB commit; invalid request triggers DB constraint/domain error, proper API mapping, and no partial DB writes. Do not rely on `MockMvc` inside a test-managed transaction to claim server-thread behavior.

### 27.7. Kafka Phase

After commit, trigger the publisher under the test harness; assert the event ID on the broker using a separate consumer test. Await the consumer's committed projection/inbox. Test duplicate delivery and Kafka unavailable to distinguish committed DB intent from downstream effects.

### 27.8. CI and Isolation Phase

Run two run namespaces in parallel against shared PostgreSQL/Kafka Testcontainers; clean up run A, assert run B's rows/events remain intact. Save diagnostics on failure; do not auto-rerun and report green.

## 28. Test Matrix: One Requirement, One Proper Proof

| Code | Given | When | Then / Evidence |
| --- | --- | --- | --- |
| `JPA01` | Valid managed Order | Set another status | Same-context find sees state even before flush |
| `JPA02` | Invalid total_cents | Set field, no flush | Weak object assertion can false-green |
| `JPA03` | Invalid total_cents | Explicit flush | Constraint failure observed |
| `JPA04` | Persisted entity | `flush(); clear()` | Reload bypasses first-level identity map |
| `JPA05` | Detached entity | Modify detached object | Does not auto-update DB without merge |
| `JPA06` | IDENTITY generation | Save new entity | Check actual INSERT timing, do not assume deferred |
| `JPA07` | FlushMode AUTO | Query before commit | May flush before query, still not committed |
| `TX01` | `@Transactional` JUnit test | Call `REQUIRED` service | Service joins test transaction |
| `TX02` | Test-managed transaction | Test completes normally | Default rollback, no committed row |
| `TX03` | Same tx sees row | Independent tx reads before commit | Row invisible |
| `TX04` | Writer flushes | Independent read before commit | No row at READ COMMITTED |
| `TX05` | Writer commits | New reader reads | Row visible |
| `TX06` | Writer rolls back | New reader reads | No row |
| `TX07` | `TestTransaction.flagForCommit()` | `TestTransaction.end()` | Commit executed, JDBC reads committed row |
| `TX08` | `@Commit` test | `@AfterTransaction` callback | Post-transaction assertion sees committed state |
| `TX09` | `@Rollback(false)` test | Assertion before method exit | Cannot claim commit already happened |
| `TX10` | Outer `@Transactional` test | `TransactionTemplate(REQUIRED)` | No independent commit before test ends |
| `TX11` | `REQUIRES_NEW` service | Outer test rolls back | Inner committed row may remain |
| `TX12` | `NESTED` savepoint | Nested completes | Top-level commit still required |
| `TX13` | Service self-invokes annotated method | Call entrypoint | Transaction proxy may be bypassed |
| `TX14` | Connection pool size 1 | Concurrent reader/writer | Diagnose pool wait vs visibility |
| `TX15` | Reader uses REPEATABLE READ snapshot | Writer commits | Old snapshot may not see new data |
| `TX16` | Reader uses async replica | Writer commits primary | Lag is not proof of rollback |
| `SQL01` | CHECK total_cents > 0 | UPDATE -100, flush | Statement failure |
| `SQL02` | Duplicate normal UNIQUE | INSERT/flush | Constraint failure at statement |
| `SQL03` | DEFERRABLE UNIQUE duplicate | Statements/flush | May succeed before commit |
| `SQL04` | DEFERRABLE UNIQUE duplicate | COMMIT | Failure; no committed duplicate rows |
| `SQL05` | Deferred FK | Child references absent parent | Commit can fail even after successful flush |
| `SQL06` | Connection lost at COMMIT | Reconnect and query ID | Outcome reconciled rather than assumed rollback |
| `SVC01` | Valid Order request | Service-owned transaction | Order committed |
| `SVC02` | Valid Order and event | Commit service | Both Order and Outbox committed |
| `SVC03` | Outbox insert fails | Service transaction ends | Order rolled back, existing outbox unaffected |
| `SVC04` | Order insert fails | Service transaction ends | No new orphan outbox |
| `SVC05` | Outbox uses wrong REQUIRES_NEW | Outer rollback | Test detects orphan intent |
| `HTTP01` | Valid body | POST through RANDOM_PORT | Correct HTTP status and committed row |
| `HTTP02` | Invalid body | POST through RANDOM_PORT | Error mapping, no partial commit |
| `HTTP03` | `MockMvc` in transactional test | Controller call | Cannot infer real request-thread commit |
| `HTTP04` | Controller returns 202 | Async worker | Acceptance separated from completion |
| `EVT01` | Event published inside rolled-back tx | AFTER_COMMIT listener | No after-commit effect |
| `EVT02` | Business tx committed | AFTER_COMMIT listener | Listener invoked per phase |
| `EVT03` | Listener writes DB without new tx | After-commit save | Test checks durable audit, not just save call |
| `EVT04` | Process crashes after DB commit | Restart publisher | Outbox intent survives |
| `KAFKA01` | Outbox committed | Publisher disabled | No broker ack yet; DB remains |
| `KAFKA02` | Outbox committed | Publisher sends | Broker record acknowledged |
| `KAFKA03` | Broker record acknowledged | Consumer delayed | Consumer state not yet committed |
| `KAFKA04` | Consumer receives event | Handler commits | Projection/inbox row visible |
| `KAFKA05` | Duplicate event delivery | Handler retries | One business effect by event ID |
| `KAFKA06` | Kafka down | Order transaction commits | Outbox remains retryable |
| `NEG01` | Force rollback | Run committed-state test | Test must FAIL on missing row |
| `NEG02` | Skip outbox insert | Run atomicity test | Test must FAIL |
| `NEG03` | Skip publisher | Run broker integration test | Test must FAIL |
| `NEG04` | First-level cache seeded | Independent JDBC query | Test cannot falsely PASS from cache |
| `NEG05` | Old event exists from run A | Run B query | Run B must filter by own event ID |
| `CI01` | Two runs A/B | Cleanup A | B rows remain |
| `CI02` | Cached Spring context | Container port changes | No stale endpoint false result |
| `CI03` | Scheduler still active | Teardown | No in-flight write after cleanup |
| `CI04` | Assertion failure | Rerun attempt | First-failure DB/outbox evidence retained |
| `CI05` | Constraint fails only on commit | Transaction rollback-only test | Weak test exposed by negative control |

### 28.1. Criteria for Marking PASS

For each scenario, the report must record **Given**, transaction owner, assertion phase, data source queried, actual persisted result, and cleanup. A "committed" test must have evidence from transaction completion or an independent committed read, not merely method return.

### 28.2. Grouping by Cost

- Fast: JPA mapping/flush constraints and negative controls.
- Medium: PostgreSQL Testcontainers, service commit, `TestTransaction`, deferrable constraints.
- Higher: HTTP RANDOM_PORT, Kafka producer/consumer/outbox.
- Stress: two-worker concurrency, crash/restart, race, parallel suite isolation.

It is unnecessary to run the entire stress matrix on every PR if cost is prohibitive, but critical transaction invariants must be protected by sufficiently strong tests in CI.

## 29. Diagnosing a Suspiciously Green Test

~~~mermaid
flowchart TD
    A["Test reports PASS for persistence behavior"] --> B{"Where does assertion read?"}
    B -->|Object/managed entity| C["May not have flushed: force flush + clear"]
    B -->|Same test transaction| D["May not have committed: close/commit tx"]
    B -->|Independent reader| E{"Primary snapshot after commit?"}
    E -->|No| F["Check isolation, replica, cache"]
    E -->|Yes| G{"Business invariant still holds?"}
    G -->|No| H["False pass detected; fix test oracle"]
    G -->|Yes| I{"Async side effect in scope?"}
    I -->|Yes| J["Await outbox/broker/consumer boundary"]
    I -->|No| K["PASS per commit requirement"]
~~~

### A. `save()` Returns Object, Test Is Green, DB Row Does Not Exist

Check whether the test has `@Transactional`, default rollback, or same persistence context. Observe SQL flush and transaction begin/commit/rollback. Do not simply add `saveAndFlush()` and assume commit; require explicit commit and independent read when durability is required by business rules.

### B. `flush()` Throws No Error, Yet Production COMMIT Fails

Check deferred UNIQUE/FK, transaction synchronization, and external transaction owner. Run a negative control with a `DEFERRABLE INITIALLY DEFERRED` constraint and assert at top-level COMMIT. In a rollback-only test, commit-deferred constraints may never be evaluated along the production path.

### C. Service Returns Success Response, Yet JDBC Reader Finds No Row

Did the service join the test transaction, did self-invocation bypass the Spring proxy, did the transaction roll back because an exception was swallowed, did the app write to a different datasource, or did the workflow return `202` before an async write? Log the transaction owner and query the primary database with the exact IDs.

### D. Reader Cleared JPA Cache, Yet Still Sees Row Before Commit

`clear()` only detaches managed entities; queries inside the **same transaction** are allowed by the DB to read its own writes. Use a JDBC connection on a different transaction to test visibility; when querying committed state, finish the writer transaction first.

### E. Reader Does Not See Row Even Though Writer Committed

The reader may hold an old `REPEATABLE READ` snapshot, be querying an async read replica, using the wrong `testRunId` in the SQL predicate, hitting a stale cache, or another cleanup may have just deleted the row. Record commit completion, transaction/snapshot start, datasource URL, and exact IDs.

### F. Rollback Test Finds an Outbox Row

Outbox may have been saved via `REQUIRES_NEW`, written by a trigger, or left over from a prior test sharing the same event key. Use a unique `eventId`, inspect transaction propagation, and check committed state. If outbox commits independently when Order rolls back, that is a real atomicity bug.

### G. HTTP Test Is Green, Yet Service Transaction Fails on Real Server

A synchronous `MockMvc` test inside a `@Transactional` test may never touch a real server-thread transaction. Run a focused non-transactional `RANDOM_PORT` test to verify HTTP status + database. Distinguish synchronous endpoints from async 202 contracts.

### H. Outbox Committed, Yet Test Sees No Kafka Message

The Kafka publisher may not be running, broker down, producer ack failed, consumer assignment not ready, or the test is reading the wrong group/offset. Separate outbox DB proof, publisher ack, broker topic record, and consumer ledger. Never reset a global Kafka topic as a "fix".

### I. Test Is Red/Flaky Only in CI

Container startup, connection-pool sizing, parallel tests sharing a schema, cleanup schedulers, and consumer readiness can all cause timing bugs. Use correlation IDs and bounded checkpoints; never extend `Thread.sleep` indefinitely. Save first-failure logs/committed snapshots before rerunning.

### J. Constraint Error Surfaces After the Test Method Finishes

With `@Commit`, transaction completion can occur in the test lifecycle after the method body. The test runner may report the exception in the teardown/after-test phase. If you need explicit assertions inside the method, call `TestTransaction.end()` and then assert. Inspect the failure cause rather than treating "test body passed = overall pass".

## 30. Anti-Patterns When Writing Persistence Tests

| Anti-pattern | Why It Is Weak | Replace With |
| --- | --- | --- |
| `verify(repo).save(...)` as sole oracle | Mock invocation is not a DB write | PostgreSQL committed read |
| `assertNotNull(entity.getId())` | ID can be generated before SQL/commit | Query exact row by ID |
| `flush()` treated as commit | Transaction can still roll back | Explicit commit + JDBC read |
| `clear()` treated as independent | Still inside the same transaction | New transaction/connection |
| `@Transactional` wrapping entire HTTP test | Can mask commit behavior in MVC/test thread | HTTP RANDOM_PORT without test transaction |
| `@Commit` yet asserting inside method | Assertion may run before commit | `TestTransaction.end()`/`@AfterTransaction` |
| `TransactionTemplate` inside outer tx treated as independent | `REQUIRED` joins outer | Remove outer tx or use proper propagation |
| Querying total row count | Stale rows cause false PASS | Exact test-owned IDs |
| Calling Kafka `send()` treated as delivered | Future/ack/consumer unproven | Ack + broker/consumer proof |
| Fixed sleep waiting for callback | Timing flaky | Await committed state/checkpoint |
| Mocking constraint SQL | Does not prove DB semantics | Testcontainers + migrations |
| H2 for PostgreSQL-specific features | Dialect/constraint timing differs | PostgreSQL Testcontainer |
| `TRUNCATE` shared table after commit test | Breaks parallel tests | Delete by owner/run ID |
| Making every test `@Commit` | Leaked state, slow CI | Commit-focused tests only, scoped cleanup |
| Swallowing commit exception in finally | Test green despite commit failure | Preserve failure, assert right phase |
| Testing only the success path | Misses rollback/partial commit | Negative controls + fault matrix |

## 31. Practice Exercises and Acceptance Criteria

### Exercise 1 — Deliberately Create a False-Green Test

**Given:** `orders.total_cents > 0` is a CHECK constraint in PostgreSQL.

**When:** create a managed Order, set `total_cents = -1`, do not flush, assert on the Java field.

**Then:** the test can turn green even though the object is invalid. Document **why this is false confidence**, not proof the database accepts the data.

**Extension:** add `entityManager.flush()` and expect the constraint exception. If the ORM sends SQL early due to IDENTITY, switch the scenario to a dirty-checking UPDATE to control timing.

### Exercise 2 — Distinguish Flush from Commit

**Given:** `orders` table with a dedicated run ID.

**When:** a JDBC writer starts a transaction and inserts a row; an independent reader queries before and after commit.

**Then:** 0 before commit, 1 after commit. Repeat with rollback: 0 after rollback. Use PostgreSQL `READ COMMITTED` and query the primary.

**Acceptance:** the test has explicit checkpoints and does not share the same JDBC connection between writer and reader.

### Exercise 3 — Spring TestTransaction Commit

**Given:** `@SpringBootTest @Transactional`, `REQUIRED` service.

**When:** call service, assert `TestTransaction.isActive()`, `flagForCommit()/end()`.

**Then:** an independent JDBC read sees Order/Outbox committed. Try switching the flag to rollback and verify the reader sees nothing. Clean up committed rows by run ID.

**Acceptance:** the test does not merely query the repository before transaction completion.

### Exercise 4 — Deferred Constraint Fails Only on Commit

**Given:** PostgreSQL table with `DEFERRABLE UNIQUE`.

**When:** insert two rows with the same unique key in one transaction, flush succeeds since the constraint is deferred, then commit.

**Then:** commit fails and both rows are rolled back. Contrast with a rollback-only test-managed transaction that does not explicitly commit to observe the risk of missing the bug.

**Acceptance:** assertion wraps transaction completion and checks SQLSTATE/constraint.

### Exercise 5 — Order/Outbox Atomicity

**Given:** Order Service with one transaction writing two tables.

**When:** normal request, then inject an outbox insert error on the next request.

**Then:** normal: 1 Order + 1 Outbox committed; failure: 0 new Orders + 0 new Outbox rows. Existing fixtures remain untouched.

**Acceptance:** inspect committed primary database by unique IDs, not Mockito verify as the sole oracle.

### Exercise 6 — Real HTTP vs MockMvc Transaction

**Given:** the same OrderController endpoint.

**When:** invoke via `MockMvc` in a test-managed transaction, then invoke via HTTP `RANDOM_PORT` from a non-transactional test.

**Then:** observe that transaction owner and commit behavior can differ. With real HTTP, assert status and committed row; for validation/controller behavior, `MockMvc` remains appropriate.

**Acceptance:** explain why an HTTP response alone does not prove Kafka consumer completion.

### Exercise 7 — After-Commit Phase

**Given:** a `@TransactionalEventListener(AFTER_COMMIT)` listener writing an audit record in a new transaction.

**When:** publish the event in a rolled-back transaction and a committed transaction in two separate scenarios.

**Then:** rollback: no committed audit; commit: audit row exists in the JDBC reader. If async, await completion.

**Acceptance:** do not just verify the `publishEvent` call or `auditRepository.save` invocation.

### Exercise 8 — Broker Down, Order Still Commits

**Given:** transactional outbox + Kafka Testcontainer.

**When:** block the publisher from calling the broker after Order commit; read Order/Outbox, then restore the broker and trigger the publisher.

**Then:** DB state stays durable before Kafka; after recovery the broker receives event E and the consumer commits the right projection. Retrying the same E produces no duplicate business effect.

**Acceptance:** distinguish all 3 boundaries: DB COMMIT, broker ack, and consumer committed effect.

### Exercise 9 — Two Parallel Runs

**Given:** Runs A/B with unique namespaces sharing PostgreSQL/Kafka Testcontainers.

**When:** execute commit-focused tests in parallel, clean up A first.

**Then:** B's rows/events remain intact and B's test is unaffected; subsequent cleanup removes only B.

**Acceptance:** no `TRUNCATE`/`FLUSHDB`/shared topic deletion, and include a negative ownership assertion.

### Exercise 10 — Mutation/Negative-Control Campaign

**Given:** a test suite passing on valid code.

**When:** inject faults one by one: omit flush in repository constraint test, force rollback, skip outbox, skip publisher, use stale reader.

**Then:** the right test oracle must fail when the contract is broken. If it stays green, identify which assertion reads only in-memory state/same transaction and fix it.

**Acceptance:** record a table `mutation → test expected to fail → observed result → action`; do not hack production behavior just to pass the exercise.

### Self-Check Questions

1. Why does `save()` returning an entity not prove commit?
2. How can `IDENTITY` cause INSERT to execute earlier than a sequence strategy?
3. What does `EntityManager.flush()` do, and what does it not do?
4. Does `EntityManager.clear()` change the transaction boundary?
5. How does `@DataJpaTest` handle transactions/rollbacks by default?
6. What does a `@Transactional(REQUIRED)` service do when the caller already has an open test transaction?
7. Why does `@Commit` not guarantee assertions inside the test run after commit?
8. What does `TestTransaction.end()` do after `flagForCommit()`?
9. Why can a reader in the same DB transaction see uncommitted data?
10. Why might a reader in a `REPEATABLE READ` snapshot fail to see a new commit?
11. Which constraints can be deferrable in PostgreSQL? Is `CHECK` a valid example?
12. What happens if outbox insert fails after Order insert in the same transaction?
13. Why can `REQUIRES_NEW` break outbox atomicity?
14. Under what conditions does self-invocation disable a transaction proxy?
15. How does synchronous `MockMvc` differ from HTTP `RANDOM_PORT` regarding test thread/transaction?
16. When does HTTP 202 prove request acceptance without proving completion?
17. Does `@TransactionalEventListener(AFTER_COMMIT)` execute after rollback?
18. What transaction boundary is required to save an audit row inside an after-commit callback?
19. What does a Kafka producer acknowledgement prove?
20. Does immediately reading 0 consumer events prove the event will never be published?
21. Why must test cleanup scope by run ID instead of wiping the whole table?
22. If a negative control forces rollback yet the test PASSES, what does that reveal?
23. If the PostgreSQL connection drops at COMMIT, can you assume the transaction rolled back?
24. Why can a test that "flushed and cleared" still be false-green?

## 32. Checklist Before Accepting a Persistence/Commit Test

### 32.1. Understanding the Assertion

- [ ] Requirement clearly classified: entity state, SQL constraint, committed DB state, or downstream effect.
- [ ] Test knows which transaction `EntityManager`/repository runs in.
- [ ] Managed objects/repository mocks are not used as sole proof of database commit.
- [ ] If testing SQL constraints, explicit flush or a boundary guaranteed to emit SQL is used.
- [ ] If testing committed state, a real commit and independent read occur.
- [ ] If testing after-commit callbacks, assertions go beyond in-JVM event publication.
- [ ] If testing Kafka/consumer, broker/consumer outcomes are verified at the right boundary.

### 32.2. JPA and Flush

- [ ] Aware that identifier strategy, Hibernate flush mode, and timing can alter SQL execution.
- [ ] `save()`/`saveAndFlush()` are not described as commit.
- [ ] `flush(); clear()` is used only for its intended purpose, not as a substitute for an independent transaction.
- [ ] SQL constraint tests use production-matching DB dialect/migrations when behavior depends on PostgreSQL.
- [ ] Test reads the proper exception/root cause/SQLSTATE without swallowing commit errors.
- [ ] Deferred constraints are tested at COMMIT when relevant to the requirement.

### 32.3. Spring Transaction Boundary

- [ ] `@Transactional` is not blindly placed on tests meant to verify production commits.
- [ ] When a test-managed transaction is active, `REQUIRED` service joining behavior is properly understood.
- [ ] Tests use `TestTransaction.flagForCommit()/end()` when asserting right after commit.
- [ ] If using `@Commit`/`@AfterTransaction`, callback phase and fixture IDs are clearly designed.
- [ ] Verified the service is invoked via the Spring proxy, without self-invocation bypassing the boundary.
- [ ] `REQUIRES_NEW`/`NESTED` are chosen per atomicity contract, not just to make tests "pass easily".
- [ ] Readers query the primary database in a fresh transaction/snapshot, avoiding inadvertent caches/replicas.
- [ ] Concurrent transaction tests provision enough pool connections and timeout barriers.

### 32.4. Atomicity and Side Effects

- [ ] Order and outbox commit together on success.
- [ ] Faulty outbox insert rolls back Order.
- [ ] Faulty Order insert creates no orphan outbox.
- [ ] Rollback triggers no `AFTER_COMMIT` effect.
- [ ] After-commit audit writes (if any) use a suitable new transaction and verify committed rows.
- [ ] Kafka unavailability after DB COMMIT does not lose durable outbox intent.
- [ ] Broker acknowledgement and consumer committed effects are asserted separately.
- [ ] Event IDs/idempotency keys remain stable across retries, preventing duplicate business effects.
- [ ] Negative assertions wait for quiescence or rely on true durable invariants.

### 32.5. Fixtures and CI

- [ ] PostgreSQL Testcontainers runs with migrations; effective connection URL is verified.
- [ ] Shared Spring TestContext cache aligns with Testcontainers lifecycle and dynamic ports.
- [ ] Each test/run uses unique IDs, namespace/tenant, or owned schema.
- [ ] Committed tests clean up within resource scope without `TRUNCATE` on shared DBs.
- [ ] Scheduled/async workers are stopped before cleanup to prevent late writes.
- [ ] Parallel tests do not globally reset shared Kafka topics/Redis DBs/WireMock mappings.
- [ ] Failure artifacts preserve SQL exceptions, commit state, event IDs, and correlation IDs.
- [ ] Passing reruns do not overwrite initial failures; tests include fault/mutation negative controls.
- [ ] Timeouts/polling have finite deadlines and avoid guesswork sleeps.

## 33. Quick Verification Workflow When Suspecting a False-Green Test

Debug in this time-saving sequence:

1. **Identify the contract:** "save called", "valid SQL", "row committed", or "consumer effect"?
2. **Read the assertion:** does the test assert on a Java object, mock invocation, same-context repository, or independent reader?
3. **Record transaction ownership:** is Spring test-managed active? Is service `@Transactional` proxied? `REQUIRED` or `REQUIRES_NEW`?
4. **Force explicit flush:** if catching statement constraints, call `flush()` and observe the DB exception before rollback.
5. **Reach real commit:** remove outer `@Transactional` from the test or use `TestTransaction.end()`/explicit transaction template.
6. **Read in a new transaction/snapshot:** JDBC query against primary by exact `orderId`/`eventId`.
7. **Inject negative controls:** force rollback/duplicate deferred key/throw on outbox insert; does the test turn red at the right point?
8. **Separate async phases:** if outbox/Kafka/after-commit exists, trigger/await separately and distinguish acceptance vs completion.
9. **Verify fixture isolation:** no stale rows/events from other runs; cleanup does not kill running workers.
10. **Save evidence and fix assertion:** record SQLSTATE, transaction completion/rollback, independent DB counts, broker/consumer state, and first-failure artifacts.

### 33.1. Example Diagnostic Report

~~~text
testId                    = OrderOutboxAtomicityIT.commitsOrderAndOutbox
testRunId                 = it-4d2a
testManagedTxActive       = true
servicePropagation        = REQUIRED
serviceJoinedTestTx       = true
orderRepositorySave       = invoked
entityManagerFlush        = completed
transactionCommit         = NOT_EXECUTED_YET
independentReaderOrder    = 0
independentReaderOutbox   = 0
testOriginalAssertion     = PASS in same persistence context
diagnosis                 = FALSE_GREEN
fix                       = end/commit transaction, JDBC readback
~~~

This illustrates how to record evidence; fields like `serviceJoinedTestTx` and `transactionCommit` must come from safely configured instrumentation/transaction-aware diagnostics rather than guessing from a logger. Never emit tokens/passwords or customer data into artifacts.

### 33.2. Mapping Tests to Failure Phases

| Failure Phase | Suggested Log/Exception | Provable State |
| --- | --- | --- |
| Before flush | Validation/domain exception | Pending SQL not yet sent |
| Flush/statement | DB constraint SQLSTATE | Transaction must roll back or handle properly |
| Commit | Deferred constraint, connection loss | Definite commit failure or ambiguous outcome |
| After commit | After-commit callback/publisher error | Local DB may already be durable |
| Broker/consumer | Kafka ack timeout/handler failure | Must read broker and consumer ledger separately |

If a test asserts at an earlier phase while the requirement lives at a later phase, strengthen the test oracle rather than merely raising timeouts.

## 34. Grading Rubric for Comprehensive Practice

| Criterion | Needs Improvement | Meets Expectations | Strong |
| --- | --- | --- | --- |
| Distinguishing flush/commit | Treated as synonyms | Explained and tested separately | Includes before/after commit independent reader |
| JPA persistence context | Asserts on managed object | Proper `flush/clear` | Separates cache, SQL, and commit oracles |
| Spring TestContext | `@Transactional` wraps all | Knows default rollback | Uses `TestTransaction`/service-owned tx correctly |
| DB constraints | Only mocks exception | Real immediate constraint | Includes deferred commit-time case |
| Atomicity | Verifies save calls | Order/Outbox committed together | Injects faults, verifies two-way rollback |
| HTTP boundary | Mocks controller only | HTTP RANDOM_PORT + DB read | Checks response/error mapping/async scope |
| Messaging | Asserts send invocation | Broker ack/record | Consumer committed effect + idempotency |
| Negative controls | None | One mutation turns test red | Phase-by-phase fault matrix |
| Isolation | Deletes entire table | Cleanup by IDs | Runs in parallel, sibling data intact |
| Diagnostics | Just "test green" | Assertion/SQLSTATE/root cause | First-failure evidence + transaction ownership |

### 34.1. Expected Learner Submission

A good submission should include:

- An initial false-green test and an exact explanation of why its oracle is flawed.
- A revised test with flush/constraint or commit/independent-read assertions matching the requirement.
- At least one rollback atomicity test and one commit success test.
- Logs/notes detailing transaction ownership and committed visibility.
- Cleanup code scoped by unique run IDs.
- Evidence of negative controls turning tests red when commit/outbox is missing.
- A breakdown of "verified" vs "not yet verified" for Kafka/consumer/HTTP scope.

Exercises do not need to compile standalone directly from textbook snippets; when implementing in a repository, learners must adapt DTOs/schemas/dependencies/framework versions to the target project.

## 35. Summary

**Detecting false-green tests caused by missing flush or uncommitted transactions** is a core integration testing skill. JPA lets tests observe modified objects in the persistence context; `save()` may not yet emit SQL, `flush()` only synchronizes pending statements, and Spring `@Transactional` tests roll back by default when the method ends. Consequently, assertions on entities or repositories inside the same test transaction can PASS even if business data never committed.

To obtain **genuine commit evidence**, manage transaction boundaries explicitly: let the service own the transaction via Spring proxy in a non-`@Transactional` test, or use `TestTransaction.flagForCommit()/end()` or `TransactionTemplate` at the proper scope. After commit, read committed state from an independent JDBC/transaction/snapshot against the PostgreSQL primary. For deferred constraints, assertions must span **COMMIT** rather than stopping at `flush()`.

For an **Order → Outbox → Kafka → Consumer** workflow, do not collapse evidence levels. Order and Outbox must commit/roll back together in the local transaction. Kafka producer ack only proves broker acknowledgement, while consumer effects require checking the consumer's committed ledger. `AFTER_COMMIT` callbacks and asynchronous publishers also need separate phase tests; failures after DB commit do not automatically undo the DB transaction.

Use **JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers, JDBC committed readers, TestTransaction, Awaitility, and unique-run-ID fixtures** to practice each layer. Verify both happy paths and negative controls: if dropping commit, failing outbox, or swallowing an event still leaves the test green, the test oracle lacks evidence. A trustworthy integration test must answer: **which SQL flushed, which transaction committed, what did an independent observer see, which side effects completed, and does the test truly FAIL when the invariant is broken?**
