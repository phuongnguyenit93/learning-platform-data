# HTTP Requests, New Threads, or Background Processing Outside the Test Transaction

> **Chapter:** Transactions  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learn to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a test suite stable in CI.

An integration test annotated with `@Transactional` is typically **rolled back automatically by Spring TestContext when the test finishes**. However, an HTTP request entering an embedded server over a socket, work executed via `@Async`, a `@Scheduled` job, or a Kafka listener can run on **a different thread and a different transaction**. Data committed by those components **is not automatically rolled back** alongside JUnit's transaction.

This is a primary cause of tests that "pass alone, fail in the full suite": fixtures are created yet invisible to the server, stale data lingers after the test, or assertions run before background workers finish.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **test-managed transactions**, **Spring-managed application transactions**, and **programmatically** opened transactions.
2. Explain why Spring's transaction context is typically bound to a **thread** and does not propagate automatically to HTTP server threads, executors, or listeners.
3. Contrast `MockMvc` running **synchronously on the test thread** with `TestRestTemplate` calling `@SpringBootTest(RANDOM_PORT)` over a socket.
4. Design committed fixtures visible to requests or background workers; inspect side effects via independent connections/transactions.
5. Write JUnit 5 + Spring TestContext + PostgreSQL Testcontainers tests proving data committed by an HTTP request persists after the test transaction rolls back.
6. Analyze `@Async`, `@TransactionalEventListener`, `@Scheduled`, message listeners, and transaction propagation.
7. Properly implement synchronization, polling, timeouts, cleanup, and idempotency when testing background processing.
8. Bound test conclusions: an HTTP `201` does not by itself prove a Kafka consumer finished, and a rolled-back test transaction does not prove atomicity for side effects outside the database.

## 1. Three Actors That Can Open a Transaction

Suppose an Orders API calls a service, writes an order and outbox row to PostgreSQL, and a publisher then sends an event to Kafka.

```mermaid
flowchart LR
    J["JUnit test thread"] -->|"HTTP client"| H["Spring Boot server thread"]
    H --> S["OrderService @Transactional"]
    S --> DB[("PostgreSQL")]
    DB -.-> W["Outbox worker / listener thread"]
    W --> K[("Kafka")]
    J -.->|"JdbcTemplate in test"| DB
```

Transactions that may arise:

| Actor | Who initiates it? | What is it bound to? | Who commits/rolls back? |
|---|---|---|---|
| **Test-managed** | Spring TestContext when test is configured with `@Transactional` | Typically the JUnit test thread | Framework rolls back by default when the test ends, unless configured to commit |
| **Application-managed** | Spring transaction interceptor when calling a proxy-managed service | The thread executing the call and matching transaction manager | Interceptor commits on normal method completion or rolls back per rules |
| **Programmatic** | Code using `TransactionTemplate` / `PlatformTransactionManager` | The scope created in code | Code or transaction template decides commit or rollback |
| **Direct database transaction** | JDBC `setAutoCommit(false)` / SQL `BEGIN` | Specific database connection | `commit()` / `rollback()` on the connection |

**Key takeaway:** two methods both annotated with `@Transactional` **do not necessarily share the same transaction** if they execute on different threads or if propagation explicitly starts a new transaction.

### A Transaction Does Not Equal "All Test Side Effects"

A PostgreSQL rollback does not undo an HTTP request sent to an external system, an email already dispatched, a Kafka record already accepted by the broker, or a file written to disk. Even if business code triggers those side effects while a DB transaction is open, they have **their own commit/ack boundaries**.

To verify consistency across DB and messaging, you generally need an outbox, idempotency, and integration tests observing each boundary explicitly—not a rollback annotation assumed to span every component.

## 2. Lifecycle of a JUnit Test Transaction in Spring TestContext

With the Spring TestContext Framework, for example:

```java
@SpringBootTest
@Transactional
class OrderRepositoryIT {

    @Autowired OrderRepository repository;

    @Test
    void savesAnOrder() {
        repository.save(OrderEntity.example());
        // The test-managed transaction will usually roll back when the test ends.
    }
}
```

Typical behavior:

1. Spring TestContext creates a **test-managed transaction** before running the test method.
2. `@BeforeEach` and `@AfterEach` normally execute within the test's transaction scope per Spring TestContext and JUnit lifecycle integration.
3. Repository/JDBC operations on the same thread with a matching transaction manager can **join that transaction**.
4. After the test, Spring TestContext **rolls back by default** the transaction managed by the framework.

Do not infer from `@SpringBootTest` alone that rollback is always active: **without a suitable `@Transactional`, there is no test-managed transaction by default**. Spring Boot does not wrap every test method in a transaction automatically.

### Cases to Read Carefully

- `@Rollback(false)` or `@Commit` changes test-managed transaction completion to **commit**; avoid broad use if tests must stay isolated.
- `@BeforeTransaction` and `@AfterTransaction` are used for setup/checks **outside** the test-managed transaction, making them well suited to verifying committed state and lifecycle-accurate cleanup.
- `@BeforeAll`/`@AfterAll` generally do not execute inside a per-method test-managed transaction.
- Using `TestTransaction`, a test can explicitly flag commit/rollback, end, and restart transactions on the **test thread**.
- If a service uses `REQUIRES_NEW`, `NOT_SUPPORTED`, or runs work on another thread, the code may **not be inside the test-managed transaction** even though the caller is annotated `@Transactional`.
- Rollback/commit depends on the transaction manager and resource in use. A JPA transaction on datasource A does not manage a message broker or datasource B.

### Propagation Options That Commonly Cause Confusion

| Propagation | When called inside an existing test transaction | Consequence for tests |
|---|---|---|
| `REQUIRED` (typical default) | Joins the existing transaction if same manager/thread | Can be rolled back with the test |
| `REQUIRES_NEW` | Suspends the existing transaction and opens a new one | The new transaction **can commit independently** |
| `NOT_SUPPORTED` | Runs without a transaction, suspending the caller's transaction | JDBC statements may auto-commit depending on configuration |
| `SUPPORTS` | Joins if a transaction exists; does not open one otherwise | Behavior differs between test and real requests |
| `MANDATORY` | Requires an existing transaction | Can PASS when the test has `@Transactional` yet FAIL at an entry point lacking a transaction |

If rollback is what you want to prove, verify the **actual transaction and propagation** rather than just checking for the annotation.

## 3. How Are Spring Transactions Bound to Threads?

In the **imperative** model using `PlatformTransactionManager`, Spring typically binds transaction info/resources to the current thread (via a mechanism such as `TransactionSynchronizationManager`). When execution moves to a new thread, **there is no automatic rule copying the transaction** to that thread.

```text
Test thread J
  ├─ BEGIN test transaction TX-J
  ├─ INSERT fixture (uncommitted)
  ├─ submit async task ───────────────> Worker thread W
  │                                      ├─ does not inherit TX-J
  │                                      ├─ opens a different connection/transaction
  │                                      └─ does not see uncommitted fixture
  ├─ assert inside TX-J: sees fixture
  └─ ROLLBACK TX-J
```

**What can happen under PostgreSQL `READ COMMITTED`:** thread J sees the row inserted by its own transaction, while W using a separate connection **cannot see** the uncommitted row. The worker may return "not found," hit a foreign key error, or silently skip processing.

Never pass the same JDBC `Connection` or JPA `EntityManager` from the test thread to a worker to "share the transaction." Those resources have their own lifecycle and thread-safety requirements; doing so misrepresents the real application architecture.

### Exception to Distinguish

In reactive applications using Reactor and `ReactiveTransactionManager`, transaction context can propagate via the **Reactor context** rather than the imperative ThreadLocal model. This lesson focuses on imperative Spring MVC, JDBC/JPA, `@Transactional`, and executors; do not apply the thread rules above mechanically to reactive flows.

## 4. `MockMvc` and HTTP via `RANDOM_PORT` Are Different Paths

A widespread misconception is that every request triggered from JUnit runs on another thread. In fact, **the test tool's execution path decides**.

| How it is called | Where does the request run? | Can it join the test transaction? | What it does NOT automatically prove |
|---|---|---|---|
| `new OrderController(...).create(...)` | Direct Java call on test thread | Yes, if collaborators share the transaction context | No Spring MVC routing/filters/serialization |
| Synchronous `MockMvc.perform(...)` | Usually on test thread, through in-process MVC stack | **Yes**, if using the same manager and `REQUIRED` propagation | TCP/server sockets, cross-thread background workers |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Richer context, yet `MockMvc` stays in-process | **Yes** for synchronous requests | HTTP socket, real commit boundary of a server thread |
| `@SpringBootTest(RANDOM_PORT)` + `TestRestTemplate` | Embedded server processes request on a separate thread | **Does not automatically join** test-managed transaction | Kafka/other DB providers if mocked or disabled |
| `WebTestClient` bound to context | In-process reactive web path depending on config | Do not apply imperative `MockMvc` rules | Network socket unless targeting a live server |

### With `MockMvc`, Transaction Rollback Sometimes Masks Bugs

```java
@SpringBootTest
@AutoConfigureMockMvc
@Transactional
class InProcessOrderTest {
    @Autowired MockMvc mvc;

    @Test
    void acceptsAnOrder() throws Exception {
        mvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("""
                    {"requestId":"it-001","sku":"BOOK-001","quantity":1}
                    """))
            .andExpect(status().isCreated());
        // If controller -> REQUIRED service runs synchronously on same thread,
        // the service may join test transaction TX-J.
        // Default rollback does not prove the order COMMITTED as in real HTTP.
    }
}
```

This snippet is a structural example: real MockMvc/MediaType/static request builder imports, controllers/services, fixtures, and configurations are required. When JUnit opens a transaction for the test, same-thread `REQUIRED` logic can join the open transaction; `@TransactionalEventListener(AFTER_COMMIT)` **may never trigger** because the test rolls back, and commit-time validations may remain untested.

### With `MockMvc`, Not Every Request Stays on the Same Thread

If Spring MVC switches to asynchronous request handling, triggers `Callable`/`DeferredResult`/executors, or the controller dispatches `@Async` work, that portion may run on another thread. `MockMvc` still does not guarantee "every activity in the request shares TX-J." Inspect thread handoffs and how the test awaits async results (`asyncDispatch` when appropriate).

## 5. Real HTTP via Embedded Server: Rollback Does Not Cross a Socket

A `@SpringBootTest(RANDOM_PORT)` test calling the API with `TestRestTemplate`:

```mermaid
sequenceDiagram
    participant J as JUnit thread
    participant HTTP as Spring Boot server thread
    participant DB as PostgreSQL
    J->>J: BEGIN TX-J (if test is @Transactional)
    J->>HTTP: POST /orders over TCP
    HTTP->>DB: BEGIN TX-S inside OrderService
    HTTP->>DB: INSERT orders + outbox
    DB-->>HTTP: COMMIT TX-S
    HTTP-->>J: 201 Created
    J->>DB: SELECT order by requestId
    J->>J: ROLLBACK TX-J
    Note over J,DB: TX-J rollback does not undo committed TX-S
```

### Two Opposite Errors

**Error A — Server cannot see the fixture:** the test has `@Transactional`, inserts a product via `JdbcTemplate` inside TX-J without committing, and calls HTTP. The server thread opens a different connection and cannot see the product; the API returns `404` or a foreign key error.

**Error B — Cleanup fails to delete data:** the test sends HTTP to create an order in TX-S (which commits), then expects TX-J's rollback to clean up the order. Later tests encounter duplicate `requestId` errors, wrong row counts, or leftover events.

The fix is not guessing with higher isolation or timeouts; first identify the **transaction owner** of each operation.

### Accurate Claims After Testing

- Test asserts only `201`: proves the HTTP endpoint responds as expected under the setup, not necessarily that persistence succeeded.
- Test queries PostgreSQL via an independent connection after the request: can prove the row committed and is visible post-request, provided real service/repository beans ran.
- Test sees an outbox row: proves the outbox row was written, **does not prove the Kafka broker received the event**.
- Test sends a request that fails inside the DB transaction and subsequently finds neither order nor outbox: provides rollback evidence for that failure path.

## 6. Data Shapes and Fixtures for the Orders Example

The following examples use an illustrative application and **do not assume a real repository already contains these classes or tables**:

```text
POST /orders
  body: { "requestId": "...", "sku": "...", "quantity": 1 }
  success: 201 { "orderId": "<UUID>" }

products(sku PRIMARY KEY, status)
orders(id UUID PRIMARY KEY, request_id UNIQUE, sku, quantity)
outbox_events(id, aggregate_id UUID, event_type, payload, status)
```

Assumed processing flow:

1. `OrderService` validates SKU validity, business rules, and idempotency.
2. In one transaction, writes `orders` then `outbox_events`.
3. Commits DB **before** returning success or per an equivalent synchronous contract.
4. A background publisher may read the outbox and send `OrderCreated` to Kafka.

Do not infer code existence from table names: real execution requires a Spring Boot app, migrations, JUnit Jupiter, Spring Boot Test/JDBC, AssertJ, the PostgreSQL JDBC driver, and Testcontainers. In this lesson, code is **illustrative to adapt**, not build/test output of a repository.

## 7. JUnit Example: HTTP Commit Survives Test Rollback

The next test **intentionally** opens a test-managed transaction to demonstrate the boundary. `@BeforeTransaction` seeds the product outside TX-J, the test sends HTTP to the real server, and `@AfterTransaction` verifies state after Spring rolls back TX-J. **For routine HTTP integration tests, you do not need `@Transactional` on the test**; this pattern exists specifically to prove transaction ownership.

```java
import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.transaction.AfterTransaction;
import org.springframework.test.context.transaction.BeforeTransaction;
import org.springframework.transaction.annotation.Transactional;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.Map;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class HttpCommitOutsideTestTransactionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", postgres::getJdbcUrl);
        props.add("spring.datasource.username", postgres::getUsername);
        props.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    String requestId;
    String sku;
    UUID orderId;

    @BeforeTransaction
    void seedOutsideTestTransaction() {
        String suffix = UUID.randomUUID().toString();
        requestId = "it-" + suffix;
        sku = "BOOK-" + suffix;
        jdbc.update(
            "INSERT INTO products(sku, status) VALUES (?, ?)",
            sku, "ACTIVE");
        // INSERT auto-commits when no other transaction is active;
        // the HTTP server thread will read the committed fixture.
    }

    @Test
    @Transactional
    void postOrderCommitsInItsOwnServerTransaction() {
        ResponseEntity<JsonNode> response = http.postForEntity(
            "/orders",
            Map.of("requestId", requestId,
                   "sku", sku, "quantity", 1),
            JsonNode.class);

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.CREATED);
        assertThat(response.getBody()).isNotNull();
        orderId = UUID.fromString(
            response.getBody().path("orderId").asText());

        // Test thread is currently still inside TX-J.
        // Never conclude TX-J owns the server's commit.
    }

    @AfterTransaction
    void verifyAfterTestRollbackAndCleanUp() {
        if (requestId == null) return;

        try {
            if (orderId != null) {
                Long orders = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM orders " +
                    "WHERE id = ? AND request_id = ?",
                    Long.class, orderId, requestId);
                Long outbox = jdbc.queryForObject(
                    "SELECT COUNT(*) FROM outbox_events " +
                    "WHERE aggregate_id = ? AND event_type = ?",
                    Long.class, orderId, "OrderCreated");

                // Spring rolled back TX-J, yet TX-S from HTTP
                // committed, so the data remains.
                assertThat(orders).isEqualTo(1L);
                assertThat(outbox).isEqualTo(1L);
            }
        } finally {
            // Cleanup outside TX-J, scoped strictly to scenario data.
            jdbc.update(
                "DELETE FROM outbox_events WHERE aggregate_id IN " +
                "(SELECT id FROM orders WHERE request_id = ?)",
                requestId);
            jdbc.update(
                "DELETE FROM orders WHERE request_id = ?",
                requestId);
            jdbc.update("DELETE FROM products WHERE sku = ?", sku);
        }
    }
}
```

### Assumptions to Uphold When Applying

- The `products`, `orders`, and `outbox_events` tables and `POST /orders` contract exist as illustrated. Real migrations, JDBC driver, and service configuration are required.
- Select a test profile **with no publisher deleting or transitioning outbox rows asynchronously** during measurement, or adjust the oracle to check durable state matching your implementation. This test proves HTTP → DB/outbox only, not Kafka.
- `@BeforeTransaction` and `@AfterTransaction` are invoked by Spring TestContext for test methods running with a **test-managed transaction**. They execute **outside** that transaction.
- With `jdbc.update(...)` using auto-commit when no transaction is open, fixtures become visible to other connections. If extra proxies/transaction managers or special infrastructure exist, verify setup truly commits.
- Cleanup assumes no other FKs/rows depend on the order and no concurrent worker is actively touching the scenario's data; real projects should delete in complete FK order or use a dedicated database/container.
- `@DirtiesContext` is used here to avoid reusing a context whose JDBC URL points to a static `@Container` stopped after the class. Do not overuse it on contexts without lifecycle mismatches.

**Important:** `@AfterTransaction` above checks persistence only if the test method obtained `orderId`. In production-quality tests, ensure failure paths also collect evidence and clean up appropriately; do not treat `if (orderId != null)` as a way to skip assertions on an HTTP failure. The test method already asserted `201` and body beforehand, so an HTTP failure still fails JUnit.

### Cleaner Version for Routine HTTP → DB Tests

In most cases there is no need to open TX-J at all:

```java
@Test
void createOrderThroughHttp() {
    // Seed fixtures via JdbcTemplate, letting auto-commit run.
    // Send HTTP to RANDOM_PORT, query PostgreSQL after response.
    // Assert committed data and clean up by requestId in finally.
    // Do not place @Transactional on the test method.
}
```

This avoids confusion between test rollback and server commit. The test in section 7 is kept as a **boundary-proving test**, not a mandatory recipe for every HTTP IT.

## 8. The Reverse Failure: Uncommitted Fixtures Break HTTP Calls

The following code breaks if setup and test run together inside a test transaction:

```java
@Test
@Transactional
void wrongSetupForRealHttp() {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        "BOOK-NOT-COMMITTED", "ACTIVE");

    // Test thread sees the product; HTTP server thread likely does not.
    ResponseEntity<String> result = http.postForEntity(
        "/orders",
        Map.of("requestId", "id-1",
               "sku", "BOOK-NOT-COMMITTED",
               "quantity", 1),
        String.class);
}
```

In PostgreSQL under normal isolation, the INSERT sits inside uncommitted TX-J, so queries in TX-S **do not see the row**. This test might pass accidentally under a different database or setup, yet it is not a stable design.

### Four Proper Ways to Set Up Fixtures

1. Seed inside `@BeforeTransaction` (when the test has TX-J) so inserts commit before HTTP.
2. Omit test-managed transactions for HTTP ITs; use auto-committing `JdbcTemplate` in `@BeforeEach` or directly in the test.
3. Use `TransactionTemplate` to open and commit a **separate** transaction before the request.
4. Use `@Sql` configured with `ISOLATED` transaction mode **when compatible with your project's Spring TestContext and transaction manager**; verify the script executes and commits before the request.

Never share a global fixture with colliding keys just to avoid transaction setup. For tests running in parallel, use unique SKUs/request IDs and isolate data.

## 9. `TransactionTemplate`: Deliberate Fixture Commits and Cleanup

`TransactionTemplate` creates short, well-bounded transactions independent of test method annotations.

```java
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

class FixtureWriter {
    private final JdbcTemplate jdbc;
    private final TransactionTemplate tx;

    FixtureWriter(JdbcTemplate jdbc, PlatformTransactionManager manager) {
        this.jdbc = jdbc;
        this.tx = new TransactionTemplate(manager);
    }

    void seedProduct(String sku) {
        tx.executeWithoutResult(status -> {
            jdbc.update(
                "INSERT INTO products(sku,status) VALUES (?,?)",
                sku, "ACTIVE");
        }); // Commits on callback success when no outer transaction exists.
    }
}
```

### When Does This Pattern Actually Open a New Transaction?

`TransactionTemplate` defaults to `REQUIRED` propagation. If `seedProduct(...)` is called when **TX-J is already active**, the template may **join TX-J** and produce no independent commit when the callback returns. To make fixtures commit regardless of whether called from a test transaction, configure:

```java
TransactionTemplate isolatedFixtureTx =
    new TransactionTemplate(transactionManager);
isolatedFixtureTx.setPropagationBehavior(
    TransactionDefinition.PROPAGATION_REQUIRES_NEW);

isolatedFixtureTx.executeWithoutResult(status -> {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        sku, "ACTIVE");
});
```

`REQUIRES_NEW` suspends TX-J and commits a new transaction on callback success. However, **you must understand FK/visibility constraints**: if the new fixture depends on a row just inserted inside uncommitted TX-J, the new transaction cannot see that row. Do not use `REQUIRES_NEW` to mask a broken data setup sequence.

### Connection Pool Caution

While TX-J holds a database connection and `REQUIRES_NEW` requests an additional connection, the pool must have enough capacity. If every test thread holds TX-J and waits for a connection for a new transaction, pool exhaustion or resource deadlocks can occur. That reinforces choosing **not to wrap HTTP tests in TX-J** unnecessarily.

### `TestTransaction` Controls the Spring TestContext Transaction

`TestTransaction` is useful if a special test needs to create data inside TX-J, **deliberately commit or roll back**, and then continue testing:

```java
@Test
@Transactional
void commitFixtureBeforeRealHttp() {
    jdbc.update(
        "INSERT INTO products(sku,status) VALUES (?,?)",
        sku, "ACTIVE");

    TestTransaction.flagForCommit();
    TestTransaction.end();  // Ends TX-J and commits the fixture.

    // Send HTTP here; server reads the committed product.
    // Can call TestTransaction.start() to start a new test-managed TX
    // if clearly warranted, though it does not own the server TX.
}
```

Requires importing `org.springframework.test.context.transaction.TestTransaction`. This test also needs `sku` initialized independently and proper infrastructure; the snippet explains behavior. `TestTransaction` controls only **the current thread's test-managed transaction**; it does not terminate HTTP server or worker thread transactions.

## 10. `@Sql` Fixtures and Commit Timing

Some tests use:

```java
@Sql(
    scripts = "/sql/seed-products.sql",
    config = @SqlConfig(
        transactionMode = SqlConfig.TransactionMode.ISOLATED))
@Test
@Transactional
void requestSeesCommittedFixture() {
    // HTTP request via RANDOM_PORT ...
}
```

Under a compatible setup, `ISOLATED` instructs `SqlScriptsTestExecutionListener` to run the SQL script in an **independent transaction that commits** when the script finishes—an option for seeding fixtures visible to the HTTP server thread. Do not assume `@Sql`'s default executes an independent commit when joining a test transaction.

**Do not overuse global scripts:** a script seeding a fixed SKU in a shared DB causes unique conflicts on reruns. When data must be dynamic per scenario, `@BeforeTransaction`/`TransactionTemplate` with newly generated IDs is usually easier to isolate.

When using multiple pre/post-test scripts, specify execution phase (`BEFORE_TEST_METHOD`/`AFTER_TEST_METHOD`), transaction mode, and FK ordering clearly. `@Sql` does not clean up Kafka topics, external HTTP stubs, or file outputs.

## 11. New Threads Do Not Inherit TX-J: A Small Experiment

To **observe** the transaction difference rather than just talking about it, create a row inside an uncommitted test-managed transaction, then read from a worker thread using `JdbcTemplate`. Under PostgreSQL's default `READ COMMITTED`, the worker will not see the test thread's uncommitted row.

```java
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
@Transactional
void workerThreadCannotSeeUncommittedTestFixture()
        throws Exception {
    String id = "fixture-" + UUID.randomUUID();
    jdbc.update(
        "INSERT INTO demo_fixture(id) VALUES (?)", id);

    // The test thread itself sees its own uncommitted record.
    Long inTest = jdbc.queryForObject(
        "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
        Long.class, id);
    assertThat(inTest).isEqualTo(1L);

    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
        Future<Long> otherThread = executor.submit(() ->
            jdbc.queryForObject(
                "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
                Long.class, id));

        Long externallyVisible = otherThread.get(10, TimeUnit.SECONDS);
        assertThat(externallyVisible).isZero();
    } finally {
        executor.shutdownNow();
    }
}
```

**Preconditions:** real PostgreSQL, a `demo_fixture(id PRIMARY KEY)` table already created via migrations/committed setup, test-managed transaction activated by Spring, at least two connections available in the pool, and the worker using the matching database/transaction manager. This is a snippet to integrate into a test class with `JdbcTemplate`, not a complete standalone Java file.

### Interpreting the Test

- On the test thread, the JDBC query joins TX-J and therefore sees TX-J's INSERT.
- On the worker thread, TX-J's Spring transaction context **does not cross the executor**; a separate database connection does not see the uncommitted row.
- When the test finishes, TX-J rolls back and the row also disappears for all other connections.
- A finite timeout on `Future.get` prevents CI from hanging if the pool cannot supply a connection.

**Do not** fix tests so workers see fixtures by letting the worker share the test thread's `Connection`. When real business work runs in the background, fixtures must commit beforehand or worker transactions must be designed around committed data.

### Pool Size Is an Important Precondition

If the test thread holds TX-J's connection while waiting on the worker and the pool has only **one** connection, the worker cannot borrow a fresh connection until TX-J ends. The test hangs/times out without ever reaching the snapshot question. In concurrency tests, verify pool size, connection timeouts, and how each worker owns its transaction.

## 12. `@Async`: Transactions Do Not Follow Calls Across Executors

An application service may create an order and ask a background worker to update a read model or send a notification:

```java
@Service
class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    @Transactional
    public UUID create(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));
        events.publishEvent(new OrderCreatedInDb(order.getId()));
        return order.getId();
    }
}
```

If a listener invokes an `@Async` worker immediately when the event is published **before commit**, the worker can run early and query the database while the order is **not yet visible**. A few milliseconds of latency on a laptop is not a guaranteed contract.

### Mistake: Dispatching Background Work Mid-Transaction

```text
T1 (OrderService): BEGIN
T1: INSERT orders (uncommitted)
T1: submit async job --------------------> T2 worker
                                           T2: SELECT order -> not found
T1: COMMIT
```

Under PostgreSQL `READ COMMITTED`, a worker on a separate connection cannot read uncommitted rows. If the worker sends an event to Kafka immediately, the event can reach consumers **before the DB commits**, and if T1 later rolls back, consumers receive an event for a nonexistent order.

### Better When the Goal Is Post-Commit Action

One in-process solution uses `@TransactionalEventListener(phase = AFTER_COMMIT)` to start work **after the originating transaction commits**:

```java
record OrderCreatedInDb(UUID orderId) {}

@Component
class OrderAfterCommitListener {
    private final ProjectionDispatcher dispatcher;

    OrderAfterCommitListener(ProjectionDispatcher dispatcher) {
        this.dispatcher = dispatcher;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderCommitted(OrderCreatedInDb event) {
        dispatcher.schedule(event.orderId());
    }
}

@Service
class ProjectionDispatcher {
    private final ProjectionWriter writer;

    ProjectionDispatcher(ProjectionWriter writer) {
        this.writer = writer;
    }

    @Async("projectionExecutor")
    public void schedule(UUID orderId) {
        writer.writeProjection(orderId);
    }
}

@Service
class ProjectionWriter {
    @Transactional
    public void writeProjection(UUID orderId) {
        // Reads committed orders, writes projection in a new transaction.
    }
}
```

**Snippet requirements:** appropriate imports for Spring events, `@Async`, `@Transactional`, `@Service`, `@Component`, transaction phases, and an executor bean named `projectionExecutor`. Spring must enable asynchronous method execution (e.g., `@EnableAsync` per configuration). This is an illustrative model, not standalone runnable code.

### Why Split Into Three Beans?

- `OrderService` owns the DB transaction creating the order.
- `OrderAfterCommitListener` receives notification **after commit**, which does not mean it is inside a fresh transaction for DB writes.
- `ProjectionDispatcher` hands work off to the executor; `@Async` must be called through a Spring proxy to take effect in proxy mode.
- `ProjectionWriter` is a separate bean so the `@Transactional` call crosses a proxy and starts a transaction **on the worker thread**, rather than touching the previously committed transaction.

With `@Async`, the new worker thread normally has no caller transaction, so `@Transactional(REQUIRED)` on `ProjectionWriter` can open a new transaction. If explicit propagation is required, `REQUIRES_NEW` may be chosen per policy; do not assume adding it everywhere is always better.

### Limitations of After-Commit Event Listeners

1. `AFTER_COMMIT` listeners **do not run when a transaction rolls back**. A `@Transactional` + synchronous `MockMvc` test can roll back instead of committing, keeping the listener from ever firing.
2. If the listener is not `@Async`, the post-commit callback may run **synchronously on the committing thread**, though the source transaction has already completed commit.
3. Some resources of the just-committed transaction may still remain attached to the thread during after-completion. If the callback writes to the database, create an **appropriate independent transaction** rather than assuming it commits as part of the source transaction.
4. `AFTER_COMMIT` does not make background work durable across process crashes: if the app dies after DB commit yet before/after in-process enqueueing, the job can be lost. For high-reliability tasks, use a **transactional outbox or durable queue**.
5. If a `@Transactional` method is called via **self-invocation** or on a manually `new`'d bean, proxy advice may not activate; verify real wiring.

## 13. `@TransactionalEventListener` and Its Phases

Common phases:

| Phase | Timing relative to DB transaction | Verification expectation |
|---|---|---|
| `BEFORE_COMMIT` | Before commit | Logic can participate in commit, yet errors can fail the transaction; unsuitable for un-rollbackable side effects |
| `AFTER_COMMIT` | Once commit succeeds | Suitable for triggering post-commit work; verify delivery/lifecycle separately |
| `AFTER_ROLLBACK` | Once transaction rolls back | Compensating cleanup/telemetry per design; never assume old TX DB writes committed |
| `AFTER_COMPLETION` | After transaction finishes, whether commit or rollback | Logging/metrics or cleanup per contract |

By default, `@TransactionalEventListener` binds to an active transaction; if an event is published **without a transaction**, the listener may **not fire** by default unless `fallbackExecution = true` is configured per design. Enabling fallback alters semantics and should be tested separately.

### Oracles Must Be Split Into Two Parts

For tests creating an order via HTTP:

1. **DB oracle:** request returns success, order/outbox committed in PostgreSQL.
2. **Async oracle:** listener ran after commit and the projection/notification actually has the corresponding row.

Asserting only the DB row does not prove the post-commit job finished; asserting only a mock `verify(dispatcher).schedule(...)` does not prove the worker wrote the projection. Pick the oracle matching the boundary under test.

## 14. `@Scheduled`, Background Jobs, and Spring Batch: Outside TX-J

A `@Scheduled(fixedDelay = ...)` method usually runs on a scheduler executor, not the JUnit test thread. If it uses a `@Transactional` service via proxy or `TransactionTemplate`, it gets the job's own transaction, which may commit **after the test finishes**.

```text
JUnit:
  seed job row, call HTTP, assert response, rollback TX-J, finish

Scheduler thread:
  wake up, SELECT queued jobs, run @Transactional service,
  UPDATE job status, COMMIT (timing independent of JUnit)
```

If the test fails to coordinate the scheduler, these situations easily cause flakiness:

- Test counts 1 outbox row, yet the background publisher already transitioned or deleted it.
- Test cleans up rows while the job is processing, causing foreign-key violations or job failures.
- Worker picks up shared queue/job IDs from an earlier test.
- Slow CI lets the scheduler run an extra tick while the test is asserting.

### Strategy for Testing Background Workers

**Test A — Order transaction:** disable/avoid starting the scheduler **via an application-supported property or test configuration**, write real order/outbox rows, and assert the DB. Valid conclusion is scoped to the HTTP → DB boundary.

**Test B — Publisher/worker:** set up a committed outbox row, trigger the worker via an appropriate entry point or controlled scheduler execution, and observe broker/DB outcomes. Verify retries, idempotency, and failure policies.

**Test C — Full flow:** enable the full HTTP → outbox → publisher → broker → consumer chain; wait for end-state with a timeout, then confirm the end-to-end path really occurred.

Do not "disable background jobs" in a full-flow test and claim event propagation was tested. Conversely, do not keep schedulers running in every JSON validation test, as that only adds out-of-scope noise.

### Do Not Use `@DirtiesContext` as a Data-Deletion Tool

`@DirtiesContext` marks a Spring application context for recreation; it **does not roll back committed rows in PostgreSQL**, delete Kafka topics, or undo emails. Even with a fresh context, externally persisted data can remain.

## 15. Kafka Listeners, Queue Consumers, and Separate Transactions

When a publisher sends `OrderCreated` to Kafka, the consumer typically runs on a listener container thread. The HTTP request's (or test thread's) transaction **does not travel across the broker with the event**.

```mermaid
sequenceDiagram
    participant J as JUnit / HTTP client
    participant S as Orders service
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer thread
    J->>S: POST /orders
    S->>DB: INSERT order + outbox; COMMIT
    S-->>J: 201 Created
    P->>DB: Read committed outbox
    P->>K: Publish OrderCreated
    K->>C: Deliver record
    C->>DB: BEGIN TX-C; write notification
    DB-->>C: COMMIT TX-C
    Note over J,C: J receiving 201 does not mean TX-C committed
```

### Two Different "Done" Events

- **Order API done:** the server completed the synchronous part of the request per contract.
- **Consumer done:** the listener received the event, deserialized, processed, and committed the side effect/ack appropriately.

You cannot measure consumer success merely by HTTP returning `201` or a mock producer being called. The consumer could fail schema parsing, retry, subscribe to the wrong topic, or dead-letter while HTTP still succeeded.

### Example Oracle Waiting on Side Effects

```java
// Example inside a test with Kafka Testcontainers started,
// OrderCreated published to broker, and real listener enabled.
await().atMost(Duration.ofSeconds(15)).untilAsserted(() -> {
    Long n = jdbc.queryForObject(
        "SELECT COUNT(*) FROM notifications WHERE event_id = ?",
        Long.class, eventId);
    assertThat(n).isEqualTo(1L);
});
```

This snippet needs Awaitility, `JdbcTemplate`, fixture/event IDs, and a real consumer. `Awaitility` waits for **observable state**; it does not guarantee the broker works if no record was ever published. The test must drive the real flow, use proper event keys/topics/headers, a clear consumer group, and sufficient logging to investigate timeouts.

### Message Redelivery and Idempotency

With *at-least-once* brokers/consumers, a record can be redelivered. Tests must:

1. Generate a unique `eventId` for the scenario and publish the record once.
2. Wait for the side effect to finish, e.g., exactly one `notifications(event_id)` row.
3. Trigger **redelivery of the same event ID** through the chosen real path.
4. Prove the listener received/processed or rejected the duplicate per policy.
5. Assert the DB holds no duplicate logical side effects, plus offsets/acks/dead-letter state if in scope.

Simply asserting the row count is still one right after sending the duplicate **without confirming the listener actually ran** is a false positive. Kafka offsets and DB commits do not automatically form a unified distributed transaction; choose orchestration/transactional outbox/inbox and idempotency per architecture.

## 16. HTTP Returned a Response While Background Work Continues

Distinguish two API contracts:

| HTTP contract | When can the response be returned? | Oracle to verify |
|---|---|---|
| **Synchronous**: create order and commit before response | After the service transaction commits or per completion contract | HTTP status, committed order/outbox post-response |
| **Asynchronous**: accept request and enqueue job | May return `202 Accepted` before background worker finishes | `202` + job/correlation ID, then eventually completed/failed within deadline |
| **Sync DB, async event** | DB commits first; Kafka consumer finishes afterward | HTTP+DB assertions first, consumer outcome later |
| **Async before DB commit** (risky without explicit protocol) | Job might start against uncommitted state | Avoid races using outbox/after-commit or durable protocols |

Never use HTTP `202` as evidence the order exists in the database or was processed by consumers. Conversely, if the contract is `201` with a committed order, immediate post-response DB assertions are meaningful when real services and DBs are on the execution path.

### Eventual Consistency Contract

An API may specify that an order is created immediately while search index/notifications appear within a bounded delay. Tests should state explicitly:

```text
Given: POST /orders with unique requestId
When:  HTTP returns 201 and order row committed
Then:  await projection row by orderId up to 15 seconds
And:   projection reflects accurate status/amount
```

"15 seconds" in the example is a **test bound**, not automatically a production SLO. If requirements state a 2-second SLA, base tests on that deadline and measure soundly; never inflate timeouts arbitrarily to hide slow consumers.

### What If the Background Job Fails After the Response?

A successful HTTP response can still be followed by background worker errors:

- Publishing event to Kafka fails due to broker unavailability.
- Consumer fails deserialization or hits a DB error and retries.
- Notification provider returns `429`, moving the job to retry/dead-letter.
- Worker stops during an application restart.

Synchronous HTTP tests are insufficient to cover these branches. Write dedicated tests for retries, dead-letter/idempotency, and recovery using **durable state**, not just "job started" logs.

## 17. Synchronizing Async Tests Without Relying on `Thread.sleep`

A fixed sleep like `Thread.sleep(1000)` has two flaws: on slow CI it may still be too short, while on fast machines it wastes suite time. When tests must coordinate workers, use **the right primitive for the condition**.

| What needs to be ensured | Usually suitable tool | Limitation |
|---|---|---|
| Worker **has started** before the test takes the next step | `CountDownLatch`/`Phaser` | Does not prove the worker committed |
| Two workers read shared state before writing | `CyclicBarrier` or phased latches | Needs timeouts and cleanup if one worker fails |
| Worker task returned a result | `Future.get(timeout)`, `CompletableFuture` with completion/timeout | Future completion does not prove DB commit if the task only enqueued work |
| DB row appears after consumer processing | Awaitility polling by ID | Requires real events/workers to be triggered |
| HTTP async controller completes in MockMvc | `asyncDispatch` after async-start | Does not replace real TCP/server tests |
| Kafka consumer received the duplicate | Metrics/test probe/durable ack or distinguishable side effect | Avoid measuring duplicates solely by single row count |

### Pattern for Synchronizing After Commit with a Latch

Example using `TransactionTemplate` to commit a row before letting the worker query. The worker has its own thread and does not receive TX-J.

```java
@Test
void backgroundReaderSeesFixtureCommittedBeforeSignal()
        throws Exception {
    String id = "fixture-" + UUID.randomUUID();
    CountDownLatch releasedAfterCommit = new CountDownLatch(1);
    ExecutorService workers = Executors.newSingleThreadExecutor();

    try {
        Future<Long> observed = workers.submit(() -> {
            if (!releasedAfterCommit.await(10, TimeUnit.SECONDS)) {
                throw new AssertionError("Fixture commit signal timed out");
            }
            return jdbc.queryForObject(
                "SELECT COUNT(*) FROM demo_fixture WHERE id = ?",
                Long.class, id);
        });

        fixtureTx.executeWithoutResult(status -> {
            jdbc.update("INSERT INTO demo_fixture(id) VALUES (?)", id);
        });
        // Callback completed; test has no TX-J,
        // or fixtureTx used REQUIRES_NEW where needed.
        releasedAfterCommit.countDown();

        assertThat(observed.get(10, TimeUnit.SECONDS))
            .isEqualTo(1L);
    } finally {
        releasedAfterCommit.countDown();
        workers.shutdownNow();
        jdbc.update("DELETE FROM demo_fixture WHERE id = ?", id);
    }
}
```

This illustrative code assumes `fixtureTx` is a `TransactionTemplate` configured to create/commit its own transaction, `jdbc` is Spring's `JdbcTemplate`, `demo_fixture` exists, and no TX-J holds the fixture. Without those preconditions, claiming "callback finished means committed" is insufficient.

**What the test proved:** the worker thread sees the row after the fixture transaction committed; the latch enforces **commit → worker SELECT** order. It does **not** prove Kafka consumer or scheduler logic works, because the test directly spawned a worker thread to measure JDBC visibility.

### For Real Work Queues, Do Not Scatter Latches into Production

When testing job schedulers/consumers, prefer:

1. Set up durable fixtures and commit.
2. Trigger the **real entry point** of the worker, or a scoped test-only trigger.
3. Poll durable completion state via DB/broker.
4. Define explicit timeouts and log the processing stage on failure.

Never write a test where `CountDownLatch.countDown()` runs **before** the commit you intend to prove and then claim the worker succeeded just because the latch reached zero.

## 18. Transaction Rollback, After-Commit, and Side Effects: Failure Matrix

| Scenario | TX-J | App/worker transaction | Accurate conclusion |
|---|---|---|---|
| JUnit `@Transactional` calls `REQUIRED` repository synchronously | Rolls back after test | Joins TX-J if same manager/thread | That DB write can be rolled back |
| JUnit `@Transactional` calls synchronous `MockMvc` → `REQUIRED` service | Rolls back after test | May join TX-J | Does not prove server commit or `AFTER_COMMIT` works |
| JUnit `@Transactional` sends HTTP over `RANDOM_PORT` | Rolls back after test | TX-S on server thread commits independently | TX-S rows can remain after test |
| Test creates uncommitted fixture, then calls HTTP | Rolls back after test | Server TX-S does not see fixture | "Not found" error may be setup, not API |
| Test submits executor task, then rolls back | Rolls back | Worker's own transaction may commit | Worker side effects do not auto-rollback |
| Service commits, sync `AFTER_COMMIT` listener runs | Unrelated or TX-J if same thread | Post-commit callback; DB writes need own transaction | Callback running does not mean durable DB write |
| Service commits, `@Async` listener runs in background | Unrelated | Worker opens new transaction when proxied properly | Test must wait and assert side effect separately |
| Post-commit Kafka publisher fails | Unrelated | DB TX-S committed; broker send failed | Cannot "roll back order" via TX-J |
| Consumer receives duplicate event | Unrelated | Separate TX-C per handling attempt | Idempotency invariant must be verified in DB |

### Example of a "False Green" Mistake

A `@Transactional` test uses `MockMvc` to call a service, runs `verify(kafkaProducerMock).send(...)`, and concludes "the event was published after commit." If production code relies on `@TransactionalEventListener(AFTER_COMMIT)`, test-managed rollback can prevent the listener from firing, or the test replaced the publisher with a mock so no real broker transaction exists. That conclusion must be narrowed to "the mock path was invoked in the chosen setup," if it was even called at all.

Conversely, a `@Transactional` test calls real HTTP, rolls back, yet the DB still holds the order: do not conclude Spring rollback broke; recognize that the server's TX-S committed independently.

## 19. Thread Context Differs from Transaction Context

Different contexts have their own management mechanisms:

| Context | Typically bound to | Automatically propagates transactions? |
|---|---|---|
| Spring transaction (imperative) | Thread-local resources / transaction synchronization | No when crossing to a worker thread |
| Spring Security `SecurityContext` | Usually thread-local per configuration | No; executor wrappers exist to propagate security context, yet **do not propagate DB transactions** |
| MDC / logging correlation | Usually thread-local logging context | No; needs propagation for per-request logging |
| `RequestContextHolder` | Usually thread-bound request attributes | No; does not replace transaction context |
| Reactor context | Reactive subscriber chain | Differs from ThreadLocal model; needs reactive-specific rules |

For example, `DelegatingSecurityContextAsyncTaskExecutor` can carry an appropriate security context into `@Async`, yet **does not turn TX-J into the worker's transaction**. Likewise, copying MDC to log `requestId` does not let a worker use the test thread's JDBC connection.

### Designing Correlation for Integration Tests

Use test-generated IDs:

```text
requestId = "it-" + random UUID
orderId   = UUID returned by service, verified via DB
eventId   = durable event ID correlated to order
jobId     = background job state ID
```

Tests can trace request → DB row → outbox → Kafka → notification using these IDs. Avoid looking up "the latest row" via `ORDER BY created_at DESC LIMIT 1` in parallel suites: that row may belong to another test.

## 20. Isolation and Cleanup in CI

A test owns several kinds of resources:

| Resource | Isolation method | Proper cleanup |
|---|---|---|
| Committed PostgreSQL rows | Unique `requestId`/`sku`/`eventId`, dedicated schema/container when needed | Delete by scenario key in FK order, or destroy dedicated container |
| Test-managed TX-J | Spring TestContext default rollback | Do not rely on rollback to delete TX-S commits |
| Async executor jobs | Per-scenario executor/test trigger; await completion | Shut down and cancel remaining work; prevent post-cleanup DB writes |
| HTTP stub | Dynamic port, per-scenario mappings, isolated request journal | Reset/stop when no other test uses it |
| Kafka topics/consumer groups | Scoped topic/group or key namespace per test | Avoid deleting shared topics; manage container/lifecycle |
| File outputs | JUnit `@TempDir` and unique filenames | Clean up only inside allocated temp dir |
| Spring ApplicationContext | Stable config/profiles and dynamic endpoints | `@DirtiesContext` when needed; do not treat it as DB cleanup |

### Cleanup Checklist After Asynchronous Work

1. Wait for a **confirmed terminal state**: DB committed result, listener acknowledgement, or suitable job terminal state.
2. When a test fails, cancel/stop remaining workers cleanly so they do not write to the DB **after** cleanup.
3. Never reset WireMock, delete topics, or truncate tables while listeners/background workers are running.
4. Clean up by ownership: one scenario must never delete another scenario's rows or messages.
5. With failure injection, restore toggles/profiles without shared mutable state; better yet, use test-specific app contexts/containers.

### Testcontainers and the Spring Context Cache

If a static `@Container` is stopped by JUnit after a class while Spring TestContext caches a context whose `spring.datasource.url` points to the old mapped port, the next class hits `Connection refused`. Align container lifecycle with context caching or use `@DirtiesContext` when needed. **Using a real DB container does not automatically solve transaction/fixture isolation**, and `@DirtiesContext` does not delete rows in an external database.

### Parallelism and Pool Configuration

When multiple test methods run concurrently:

- Each method needs its own fixture/correlation namespace.
- If every test holds TX-J while waiting on workers/`REQUIRES_NEW`, the pool can run out of connections.
- Schedulers/consumers may scan a shared queue; enforce ownership/leases or run tests isolated.
- Database cleanup must not `TRUNCATE` tables shared across active tests.
- Never bind fixed ports when HTTP servers/containers may run in parallel.

## 21. Classifying Failures in Tests Involving HTTP, Threads, and Background Jobs

| Symptom | Likely root cause | What to check |
|---|---|---|
| `MockMvc` PASS, `RANDOM_PORT` 404 | Uncommitted fixture, different profile, security filter, or different mapping | Fixture setup/visibility before HTTP, server logs |
| HTTP returns 201, next test reports duplicate `requestId` | Server committed outside TX-J | Clean up by ID; do not expect test rollback |
| Async worker does not see order | Job started before commit or queried wrong DB | after-commit/outbox, independent connection/transaction |
| `@TransactionalEventListener` never fires in test | Test-managed TX-J rolled back instead of committing, or published outside TX | Transaction phase and `fallbackExecution` |
| Test waiting on Future times out | Pool has only one connection or worker is locked | Pool size, SQL locks, thread dumps, timeouts |
| Worker ran, yet DB has no projection | Worker transaction/commit error or swallowed exception | SQLSTATE, async exception handling, DB side effects |
| Mockito `verify` PASS, yet Kafka has no record | Producer/adapter is mocked | Kafka Testcontainers producer integration |
| Kafka consumer slow to see notification | Listener not subscribed/ready, bad message schema, retries | Topic/group, serializer, consumer readiness, dead-letter |
| Test fails sporadically in full suite | Shared scheduler job or shared cleanup | Namespaces, fixture isolation, background lifecycle |
| `@Async` does not run asynchronously | Self-invocation, async not enabled, non-proxied bean | Spring wiring and executor config |
| Test passes only after increasing `sleep` | Unsynchronized race/readiness | Latches, Future timeouts, Awaitility/terminal states |
| Rows remain after `@DirtiesContext` | DB committed outside Spring context | DB cleanup or container isolation |

### Observe Rather Than Guess

When a failure is hard to reproduce, record at minimum:

- Test method/run ID and scenario `requestId`.
- Executing thread (test/server/worker), transaction phase, and where commit/rollback happened.
- JDBC datasource/connection URL at metadata level **without credentials**.
- Event ID, topic/consumer group, and retry/dead-letter state if relevant.
- Timestamps for fixture commit, request response, worker start, and committed side effect.
- Root exception, SQLSTATE, and readiness logs—not just the timeout wrapper's stack trace.

This evidence separates **visibility problems**, **races**, **dependency readiness**, and **business bugs**. Never include tokens, passwords, or real PII payloads in CI logs or artifacts.

## 22. Matrix of Scenarios to Include in the Integration Test Suite

For the Orders API, do not build a single giant test trying to prove everything from HTTP to Kafka without stage-by-stage diagnostics. Instead, let each scenario state its transactions and oracle clearly.

| ID | Scenario | Real transactions/threads | Oracle and what remains unproven |
|---|---|---|---|
| `TX-01` | Repository save inside `@Transactional` test | TX-J, same thread | Verifies mapping/SQL inside TX-J; does **not** prove HTTP server commit |
| `TX-02` | Uncommitted fixture read by HTTP server | TX-J and TX-S on different threads | TX-S misses fixture under proper isolation; do not assume endpoint is broken |
| `TX-03` | Committed fixture before HTTP request | TX-setup + TX-S | HTTP creates order; DB row committed; consumer not yet proven |
| `TX-04` | HTTP commits, then JUnit test rolls back | TX-J and TX-S | TX-S row remains after TX-J rollback; separate cleanup |
| `TX-05` | Sync `MockMvc` with `REQUIRED` service | May share TX-J | Mapping/service path; does not prove HTTP-over-socket commit lifecycle |
| `TX-06` | Background reader before commit | TX-S and TX-worker | Worker does not see uncommitted row; requires after-commit/outbox design |
| `TX-07` | `@TransactionalEventListener(AFTER_COMMIT)` | TX-S and post-commit callback | Listener fires after commit; side effect must be asserted separately |
| `TX-08` | `@Async` writes projection | TX-S and TX-worker | Await committed projection; do not infer from job submission alone |
| `TX-09` | Outbox publisher sends to Kafka | TX-outbox-read + broker send | Record reaches broker; consumer business behavior needs separate test |
| `TX-10` | Kafka listener handles event | Listener thread + TX-consumer | DB side effect keyed by event ID; producer/API not necessarily covered |
| `TX-11` | Consumer receives same event again | At least two deliveries; separate TX-consumer | No duplicate side effect after confirming both deliveries were processed |
| `TX-12` | HTTP creates order, DB outbox write fails | TX-S fails before commit | No committed order/outbox left; unrelated to TX-J rollback |

### Criteria for Choosing the Right Test

When verifying **JPA mappings**, a default-rollback `@DataJpaTest` on PostgreSQL is useful and fast. When verifying **API commits**, use real requests and a post-request DB oracle. When verifying **async/events**, run workers/brokers as configured and await outcomes. Test names, annotations, or the word `integration` never replace asking: "Which transaction committed, and who could observe it?"

## 23. Guided Practice: Three Execution Paths, Three Outcomes

**Context:** `OrderService` is `@Transactional`, `POST /orders` uses Spring MVC, and data is stored in PostgreSQL Testcontainers. After commit, the service emits `OrderCreatedInDb`; an `AFTER_COMMIT` listener invokes `@Async` to update `order_projection`. Another publisher reads the outbox and sends `OrderCreated` to Kafka. Use a fresh `requestId` per scenario.

### Exercise 1 — Why Is the Fixture Invisible?

Given:

```text
JUnit test TX-J:
  INSERT products('BOOK-001')     -- uncommitted
  POST /orders via TestRestTemplate

Server thread TX-S:
  SELECT products('BOOK-001')     -- row not seen
  returns error
```

Tasks:

1. Sketch both transactions and identify which transaction owns the INSERT.
2. Explain why querying the product from the test thread sees the row while the server does not.
3. Fix the setup using `@BeforeTransaction`, `TransactionTemplate`, or proper auto-commit seeding.
4. State why sharing one connection from test to server should **not** be done.

**Guided answer:** TX-J is uncommitted; the server uses TX-S on another connection. Fixtures must commit before the request and be isolated by unique SKU/ID. Sharing a JDBC connection across threads violates lifecycle rules and fails to reflect real HTTP architecture.

### Exercise 2 — Why Didn't Rollback Clean Up the Order?

A test annotated with `@Transactional` calls `POST /orders` over `RANDOM_PORT` and gets `201`. After the test finishes, the row remains in PostgreSQL.

Tasks:

1. Distinguish TX-J rollback from TX-S commit.
2. Write a check in `@AfterTransaction` to read the row **after TX-J rolls back**.
3. Design cleanup by `requestId` in FK order.
4. Explain why switching from `TestRestTemplate` to `MockMvc` can alter test behavior.

**Guided answer:** socket requests are handled by the server thread, where TX-S commits independently. Synchronous `MockMvc` can join TX-J on the same thread, altering commit hooks and rollback behavior; it is not an equivalent substitute.

### Exercise 3 — Committed, Yet Projection Has Not Appeared

HTTP returns `201`, `orders` has the row, yet `order_projection` does not. The code has an `AFTER_COMMIT` listener calling `@Async`.

Tasks:

1. List possible causes: listener not registered, event published outside transaction, executor has not run yet, worker DB error, wrong context/profile, worker transaction did not commit.
2. Write a test awaiting `order_projection` by `orderId` using bounded polling.
3. Distinguish "listener scheduled the job" from "projection transaction committed."
4. State when an outbox must be used instead of in-memory events alone.

**Guided answer:** assert durable state in the DB after the worker finishes. `AFTER_COMMIT` prevents reading uncommitted rows, yet does not make the job durable across process crashes. An outbox is appropriate when post-commit work notifications must not be lost.

### Exercise 4 — Proving the Kafka Consumer Does Not Duplicate

An `OrderCreated` event has `eventId=E`, `orderId=O`. Kafka redelivers E.

Tasks:

1. Publish via Kafka Testcontainers with the real listener enabled.
2. Wait for the notification row keyed by event ID E.
3. Resend the exact same E within the same scenario.
4. Ensure the listener passed through processing of the duplicate before verifying idempotency.
5. Assert exactly one logical notification despite two deliveries.

**Guided answer:** reuse the event ID for redelivery *within the same test*; use distinct event IDs across different tests. Do not treat a single row after the first send as proof the listener received and handled the duplicate.

### Exercise 5 — Spotting Mistakes in CI

Review this hypothetical test:

```java
@Test
@Transactional
void shouldCreateOrder() throws Exception {
    jdbc.update("INSERT INTO products ..."); // uncommitted fixture
    ResponseEntity<String> r = http.postForEntity(
        "/orders", request, String.class);
    Thread.sleep(1500);
    assertThat(r.getStatusCode()).isEqualTo(HttpStatus.CREATED);
}
```

Identify at least **six** flaws:

- Uncommitted fixture may be invisible to the HTTP server.
- A `201` status does not verify committed order/outbox rows.
- `Thread.sleep` does not synchronize with worker lifecycle.
- Test transaction rollback does not delete DB writes from the HTTP server.
- No unique fixture/request ID or per-scenario cleanup is shown.
- No oracle for async projections/Kafka or job failures.
- The test command does not prove which real dependencies/Testcontainers ran.

**Redesigned approach:** committed seed, unique request ID, real HTTP server, order/outbox DB queries, wait for background side effects when in scope, controlled cleanup, and accurate reporting of any out-of-scope messaging parts.

### Practice Acceptance Criteria

| Item | Evidence required |
|---|---|
| Thread/transaction diagram | TX-J, TX-S, and TX-worker clearly separated |
| Fixture visibility | Data committed before server/worker reads |
| HTTP test | Dynamic port, real service/repository, post-request DB query |
| Transaction rollback | DB checked after pre-commit failure and TX-J distinguished from TX-S |
| Async completion | Polling/await by ID, finite timeout, no fixed sleeps |
| Messaging | Real Kafka broker/listener when claiming consumer works |
| CI isolation | UUIDs, schemas/containers/consumer groups, and ownership-scoped cleanup |
| Reporting | Precisely states what was proven and what was not |

## 24. Run Commands and CI Evidence

Depending on whether the project uses Maven Surefire/Failsafe or Gradle `test`/`integrationTest` tasks, you can run a class individually while investigating:

```bash
# Maven: only when Failsafe is configured to run *IT during verify.
./mvnw "-Dit.test=HttpCommitOutsideTestTransactionIT" verify

# Gradle: only when an integrationTest task is configured.
./gradlew integrationTest --tests "com.example.orders.HttpCommitOutsideTestTransactionIT"
```

Do not execute Gradle/Maven inside a documentation authoring scope; the commands above are for learners in an appropriate repository. With Maven `verify`, plugins/test suites in earlier lifecycle phases **can still run**; a Failsafe filter does not mean the entire build runs only one method.

In test reports/CI artifacts, confirm the class/method was actually **executed**—not 0 tests, skipped, or cached build success. When `@TransactionalEventListener` or `@Async` is part of the oracle, reports should show evidence that the listener ran and side effects committed, not just HTTP status.

### Diagnosing "Local PASS, CI FAIL"

1. Compare JDKs, dependency versions, active Spring profiles, and container images.
2. Check Docker runtime, PostgreSQL URLs, and dynamic HTTP ports.
3. Verify schedulers/consumers are enabled/disabled at the intended boundaries.
4. Check pool sizes when test threads hold transactions and workers need separate connections.
5. Inspect fixtures, request/event IDs, and cleanup across parallel suites.
6. Read timestamps across insert, commit, event publish, consume, and assertion phases.
7. On `Connection refused` in a later class, check Testcontainers lifecycle vs. Spring context caching.

**Do not** fix CI failures by blindly raising timeouts, adding sleeps, or mocking out services/repositories. Those tricks hide the exact integration bugs you need to catch.

## 25. Pre-Completion Checklist for Transaction and Thread Tests

- [ ] Identified clearly which transaction is **test-managed** and which are created by apps/workers.
- [ ] Checked whether the test method has `@Transactional`; did not assume every `@SpringBootTest` rolls back.
- [ ] When using `MockMvc`, accounted for synchronous requests sharing the thread and joining TX-J.
- [ ] When using HTTP `RANDOM_PORT`, accounted for server transactions not belonging to TX-J.
- [ ] Fixtures needed by servers/workers are committed **before** those components read them.
- [ ] `TransactionTemplate` uses the right propagation, never confusing `REQUIRED` with an independent transaction.
- [ ] Used `@BeforeTransaction`/`@AfterTransaction` or `TestTransaction` intentionally where needed.
- [ ] Never shared mutable JDBC `Connection` or JPA `EntityManager` across test and worker threads.
- [ ] Did not rely on test rollback to clean up rows committed by servers, listeners, or workers.
- [ ] For `@Async`, verified proxies, executors, and worker transaction boundaries.
- [ ] For `@TransactionalEventListener`, distinguished `AFTER_COMMIT` from `AFTER_ROLLBACK` and commit hooks.
- [ ] Checked effects of self-invocation/proxies and `REQUIRES_NEW` propagation where relevant.
- [ ] Documented that background jobs may finish **after** the HTTP response.
- [ ] Async tasks are awaited via state/probes with finite timeouts rather than fixed sleeps.
- [ ] Real Kafka broker/consumer ran whenever claiming events were processed.
- [ ] Idempotency tested with the same event ID within the scenario, verifying no duplicate side effects.
- [ ] DB transaction rollback is never treated as rolling back Kafka, emails, or external provider calls.
- [ ] Testcontainers/HTTP stubs/topics/schemas have scopes and lifecycles compatible with Spring TestContext caching.
- [ ] Data and cleanup have strict per-test/per-job ownership in parallel CI.
- [ ] Reports clearly record executed tests, committed states, transaction boundaries, and unverified areas.

## 26. Summary

**A JUnit test's transaction is not a system-wide transaction.** In imperative Spring MVC/JDBC/JPA applications, test-managed transactions are typically bound to the test thread and rolled back by default; synchronous `MockMvc` may share that thread, whereas HTTP requests over `RANDOM_PORT`, `@Async`, `@Scheduled`, and Kafka listeners normally run on separate threads and transactions. They may **fail to see uncommitted data** and can also **commit data that will not roll back when the test ends**.

For reliable integration tests, **commit fixtures before other components need to read them**, invoke the real HTTP/worker/broker boundaries, inspect outcomes from an independent connection or durable state, synchronize using bounded polling/latches, and clean up per scenario. Across HTTP → DB → outbox → messaging flows, separate **DB commit**, **event publish**, and **consumer side effects**. Every test should answer: **Who opens the transaction? Who commits or rolls back? When do other components see the data? And what still remains unproven?**
