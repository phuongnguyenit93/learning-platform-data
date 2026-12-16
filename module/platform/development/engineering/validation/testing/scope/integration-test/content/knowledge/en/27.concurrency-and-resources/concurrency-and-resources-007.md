# Observing Per-Task Outcomes Alongside Final Invariants

> **Chapter:** Concurrency and Resources  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn to design integration tests verifying real interactions across API, service, database, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create a stable CI test suite.

## Learning Objectives

After completing this lesson, you will be able to:

1. Design concurrency tests built on **two layers of evidence**: **per-task** outcomes and **global invariants** of the system after all tasks finish.
2. Distinguish **success**, **expected business rejection**, **unexpected infrastructure failure**, **timeout**, **cancellation**, and **unknown outcome**; never treat a completed Future as proof a task succeeded.
3. Structure JUnit tests with **ExecutorService, Future/CompletableFuture, CountDownLatch, barriers, and deadlines**, collecting all outcomes and preserving causes to diagnose real errors.
4. Test **real PostgreSQL** transaction and concurrency control using Spring TestContext and Testcontainers: conditional UPDATEs, unique constraints, idempotency, rollbacks, and lock contention.
5. Select proper invariants: **no overselling**, **no duplicate writes**, **no lost quantities**, **no partial rows**, **every task has an outcome**, and **zero in-flight work remaining when final assertions begin**.
6. Evaluate the difference between **eventual invariants** and **always-valid invariants**, especially with Kafka, outboxes, consumer inboxes, caches, and async workflows.
7. Prevent flaky tests caused by schedulers, fixed sleeps, thread starvation, test-managed transactions, shared fixtures, container lifecycles, or incomplete exception collection.

## 1. Why Is Checking a Single Final Number Not Enough?

Suppose initial stock of an SKU is **3**. **8 tasks** concurrently request reserving **1 unit** using eight distinct request IDs. Expected behavior:

- **3 tasks succeed**: each creates one valid reservation.
- **5 tasks are validly rejected**: because stock ran out.
- **0 tasks suffer unexpected failures** such as connection pool timeouts, NullPointerExceptions, or swallowed exceptions.
- Final stock equals **0**, and committed reservations equal **3**.
- Total reserved quantity equals **3**, with no negative stock.

If a test merely writes:

~~~java
assertEquals(0, findRemainingStock());
~~~

it misses whole classes of bugs. For instance, **5 tasks may succeed and 2 fail**, while another piece of code clamped stock to 0. Or all 8 tasks threw exceptions while a cleanup job accidentally wiped stock. A right final number **does not prove every per-task behavior was right**.

Conversely, a test asserting only 3 HTTP 201 responses without reading the database is also weak: two requests could receive 201 while pointing to one reservation row, or the repository commit could fail post-response in an async architecture.

### 1.1. Two Sides of the Same Claim

| Verification Layer | Question | Typical Evidence |
|---|---|---|
| **Per-task outcome** | Which task succeeded, which was rejected, which timed out? | Result list with requestId/status/exception/duration |
| **Final invariant** | Is the final persisted state valid? | PostgreSQL stock, reservation rows, unique keys, summed quantities |
| **Cross-check** | Do returned outcomes match committed state? | Map winning requestIds ↔ exactly one reservation each |
| **Resource termination** | Is any work still running when taking the snapshot? | Completed futures, terminated executor, worker/consumer checkpoints |
| **Temporal invariant** | Was state ever invalid even if self-corrected later? | Event logs, constraints/locks, controlled interleavings, property-based histories |

**Key point:** The first two layers are **necessary yet insufficient** to prove correctness across every interleaving. They catch common violations, yet a system can end valid after briefly violating an intermediate invariant. Stronger proof requires guards/constraints, event histories, or targeted interleaving tests.

### 1.2. A Counterintuitive Example

~~~text
Initial stock = 3

Task A: returns SUCCESS, writes reservation A
Task B: returns SUCCESS, writes reservation B
Task C: returns SUCCESS, writes reservation C
Task D: returns SUCCESS, writes reservation D  <-- wrong!
Task E: times out with unknown outcome        <-- unknown
Tasks F, G, H: rejected

A scheduled reconciler sets stock = 0.

Test only asserts stock == 0 → FALSE PASS.
~~~

A proper test must catch **4 SUCCESS results exceeding 3**, cross-check reservation rows, and flag **Task E as inconclusive**. Never force timeouts into “rejected” just to make counts add up.

## 2. Defining Tasks and Outcome Models Before Concurrent Execution

### 2.1. Defining a Task

In this lesson, a task represents **one business intent** with:

- Authenticated **tenantId**.
- Target **sku** to reserve.
- Distinct **requestId**; when testing idempotency, intentionally share requestId per scenario.
- Requested **quantity**.
- **Attempt index** if the system retries.
- **startAt, finishedAt, or duration** for diagnostics.

Every task must produce **one outcome**. If a Callable throws an exception, the test harness must capture it as **evidence of an unexpected error**, never ignoring it.

### 2.2. Outcomes by Semantics, Not Just Booleans

~~~java
enum OutcomeKind {
    COMMITTED,            // A business operation committed.
    BUSINESS_REJECTED,    // Rule evaluated and validly rejected.
    IDEMPOTENT_REPLAY,    // Returned result of prior committed op.
    UNEXPECTED_FAILURE,   // App/DB/transport error outside contract.
    TIMED_OUT,            // Test received no result within deadline.
    CANCELLED             // Harness requested cancel; work may still run.
}
~~~

Never use a **boolean success** to lump **“insufficient stock”** together with **“PostgreSQL connection unavailable”**; one is a business outcome, the other a system outage. Both may return non-2xx HTTP statuses, yet require completely different test assertions.

### 2.3. A Record per Task

~~~java
import java.time.Duration;
import java.util.UUID;

record AttemptResult(
    UUID requestId,
    String tenantId,
    String sku,
    int quantity,
    OutcomeKind outcome,
    UUID reservationId,     // Present on commit/replay success.
    String failureCode,     // Stable code for failure analysis.
    Throwable cause,        // Retained in internal test results only.
    Duration elapsed
) {}
~~~

In tests, **cause** preserves stack traces and root exceptions. **Never** put Throwables, raw SQL parameters, or secrets into HTTP responses, public log files, or reports containing PII. `requestId` and `tenantId` in test samples are synthetic; production telemetry must respect security and cardinality policies.

### 2.4. Formulate Expected Counts Before Running

With eight distinct requests, each reserving one unit from stock=3:

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i=COMMITTED]=3
\]

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i=BUSINESS\_REJECTED]=5
\]

\[
\sum_{i=1}^{8} \mathbf{1}[outcome_i\in
\{UNEXPECTED\_FAILURE,TIMED\_OUT,CANCELLED\}]=0
\]

In a separate scenario testing **same-requestId retries**, some tasks yield `IDEMPOTENT_REPLAY`, so **successful HTTP responses** can exceed **new business operations**. Never apply the 3-committed + 5-rejected math to scenarios with repeated IDs.

## 3. Invariants to Check Before, During, and After Tasks

### 3.1. Safety: What Must Never Happen

Example stock reservation invariants:

\[
available \ge 0
\]

\[
initialStock = finalAvailable +
\sum_{\text{reservations COMMITTED}} quantity
\]

\[
|\mathrm{distinct}(tenantId,requestId)| =
\mathrm{count}(\mathrm{reservationRows})
\]

This conservation equation holds **only if no restocks, cancellations, manual adjustments, or out-of-band workflows alter stock during the test**. If those workflows exist, include their deltas in the equation.

For stock=3, 8 requests qty=1, invariants:

- `finalAvailable == 0`.
- `count(reservations) == 3`.
- `sum(reservations.quantity) == 3`.
- `finalAvailable + reservedQuantity == 3`.
- Every successful `requestId` appears **exactly once** in the DB.
- Rejected requests produce **no** reservation row.

**Safety** differs from **liveness**. `available >= 0` is safety; “every valid request eventually finishes or responds within deadline” is liveness. A test ending with non-negative stock while all threads hung failed to prove liveness.

### 3.2. Per-Task Contract

For a completed request:

| Outcome | HTTP/API or Service Contract | PostgreSQL Expectation |
|---|---|---|
| COMMITTED | Receipt with reservationId, requestId, qty | Exactly one reservation; stock decremented once |
| BUSINESS_REJECTED | 409 STOCK_NOT_AVAILABLE per example API | No row for requestId, no decrement |
| IDEMPOTENT_REPLAY | Prior receipt for same requestId/payload | No extra row, no extra decrement |
| UNEXPECTED_FAILURE | Exception or 5xx response | Investigate, do not guess outcome; DB readback |
| TIMED_OUT | Harness waited past deadline | **Unknown outcome**; cannot assume uncommitted |
| CANCELLED | Harness invoked cancel | May still run/commit; await + readback required |

### 3.3. A Conditional SQL Statement Is Stronger Than a Late Assertion

PostgreSQL:

~~~sql
UPDATE inventory_stock
SET available = available - :quantity
WHERE tenant_id = :tenant
  AND sku = :sku
  AND available >= :quantity;
~~~

When multiple transactions contend on one row, PostgreSQL coordinates updates/row locks and evaluates the predicate per isolation semantics. Only eligible transactions update the row. An update count of **0** is a business rejection **after SQL succeeded**, not an infrastructure error.

**Do not** write:

~~~java
int available = jdbc.queryForObject(
    "SELECT available FROM inventory_stock WHERE sku = ?",
    Integer.class, sku
);
if (available >= qty) {
    jdbc.update(
        "UPDATE inventory_stock SET available = ? WHERE sku = ?",
        available - qty, sku
    );
}
~~~

Two requests can both read `available=1`, both write `0`, and both think they won. Final state equals 0 yet **two reservations were created from one unit**—exactly what per-task + DB-row checks catch.

### 3.4. Scoped Invariants per Test

Every query must filter by **tenant/test ID**, avoiding reading the entire database across parallel tests:

~~~sql
SELECT available
FROM inventory_stock
WHERE tenant_id = :testTenant
  AND sku = :testSku;
~~~

When a test involves multiple SKUs, verify conservation **per `(tenant, sku)`**, never summing across the schema where a bug on SKU A cancels out on SKU B.

## 4. Designing an Observable Concurrency Test

### 4.1. Proper Lifecycle of a Test Run

~~~mermaid
flowchart TD
    S[Seed fixture and COMMIT] --> E[Create N-thread executor]
    E --> R[Submit N tasks, retain Future + requestId]
    R --> B[Barrier: wait for tasks ready]
    B --> G[Release at one logical instant]
    G --> C[Collect all outcomes within deadline]
    C --> T{Executor stopped?}
    T -->|No| U[Cancel/mark inconclusive, do not assert final state]
    T -->|Yes| V[Re-read PostgreSQL/Kafka/storage]
    V --> I[Assert per-task + final invariants + cross-check]
    I --> D[Clean up only this test's fixtures]
~~~

For background workers/Kafka consumers, add a step **awaiting a progress signal or terminal state** before asserting final state. A `Thread.sleep(500)` is never equivalent to a meaningful barrier.

### 4.2. Preventing a Barrier from Deadlocking Itself

If using `CountDownLatch ready = new CountDownLatch(N)` where each task **counts down ready and waits for start**, the executor needs **at least N threads** so all tasks reach the barrier. If pool size < N:

~~~text
Pool has 4 threads, 8 tasks submitted
Tasks 1–4 occupy all 4 threads waiting on start
Tasks 5–8 sit in queue, never calling countDown
Test waits for ready == 0 → harness-induced deadlock
~~~

Two solutions:

- Use `Executors.newFixedThreadPool(N)` for small controlled N.
- Or run waves whose barrier matches the **exact worker thread count**.

Do not raise N to thousands of threads “to test harder” on a few-vCPU CI container. Saturation tests have a different goal: **intentionally blocking the pool** and measuring exhaustion, not using the simultaneous-launch barrier above.

## 5. PostgreSQL Model Used Throughout the Lesson

### 5.1. Migrations for Stock and Reservations

We use **PostgreSQL**, **Spring Boot 3.x**, **Spring JDBC**, **JUnit Jupiter 5**, and **Testcontainers**. The model is a server-side business transaction with no network calls inside the reservation transaction:

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(100) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    initial_quantity INTEGER NOT NULL
        CHECK (initial_quantity >= 0),
    available INTEGER NOT NULL
        CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    request_id UUID NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_tenant_request
        UNIQUE (tenant_id, request_id),
    CONSTRAINT fk_reservation_inventory
        FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory_stock (tenant_id, sku)
);

CREATE INDEX idx_reservations_tenant_sku
    ON reservations(tenant_id, sku);
~~~

`initial_quantity` is a reference baseline for the examples; production systems with restocks, returns, manual adjustments, warehouse transfers, and cancellations need a **ledger** or full conservation equation rather than one static initial column.

Database constraints guard several invariants even if code has bugs:

- **`available >= 0`**: cannot commit negative stock.
- **`quantity > 0`**: cannot create reservations with invalid quantities.
- **`UNIQUE (tenant_id, request_id)`**: one tenant idempotency key produces at most one reservation.
- **`FOREIGN KEY (tenant_id, sku)`**: reservations cannot point to missing stock.

However, database constraints **do not automatically prove** rows and stock align. For example, buggy code could deduct stock twice while inserting one reservation; `available` stays non-negative and every constraint holds, yet the **conservation equation** breaks.

### 5.2. Scoping and Input Data

All commands use a **test-seeded tenant** and a **random SKU**. Each `requestId` is an independent UUID. Never share a fixed `SKU-DEFAULT` row across test classes, because under parallel Gradle execution test A will mutate test B's stock.

With 8 tasks and initial stock 3:

~~~text
tenant = tenant-it-{random UUID}
sku = sku-it-{random UUID}
available = 3
requestIds = 8 independent UUIDs
quantity = 1 per request
~~~

Never generate a fresh `requestId` inside retries of **the same task** when testing idempotency. One **business intent** needs a stable identity across retries; attempt IDs can vary for per-call diagnostics.

## 6. Spring JDBC: Transactions Ensuring Atomicity

### 6.1. Result Type Separating New Commits from Replays

~~~java
import java.util.UUID;

record ReservationReceipt(
    UUID reservationId,
    UUID requestId,
    String tenantId,
    String sku,
    int quantity,
    boolean created
) {}

class StockUnavailableException extends RuntimeException {
    StockUnavailableException() {
        super("Stock is not available");
    }
}

class RequestConflictException extends RuntimeException {
    RequestConflictException() {
        super("Request ID used with a different payload");
    }
}
~~~

A receipt has **`created=true`** when that transaction inserted a new reservation, and **`created=false`** when returning a prior operation's result. This is an internal contract aiding test classification; the HTTP API might omit it in favor of 201/200, yet still needs a way to distinguish them when verifying side effects.

### 6.2. Service Using INSERT with Unique Constraint and Guarded UPDATE

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ReservationService {
    private final JdbcTemplate jdbc;

    ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ReservationReceipt reserve(
            String tenantId,
            String sku,
            UUID requestId,
            int quantity) {

        if (tenantId == null || tenantId.isBlank()
                || sku == null || sku.isBlank()
                || requestId == null || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid reservation command"
            );
        }

        UUID reservationId = UUID.randomUUID();
        int inserted = jdbc.update(
            """
            INSERT INTO reservations(
                reservation_id, tenant_id, request_id,
                sku, quantity
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (tenant_id, request_id) DO NOTHING
            """,
            reservationId, tenantId, requestId, sku, quantity
        );

        if (inserted == 0) {
            // A concurrent request already committed the same key.
            List<ReservationReceipt> existing = jdbc.query(
                """
                SELECT reservation_id, request_id,
                       tenant_id, sku, quantity
                FROM reservations
                WHERE tenant_id = ? AND request_id = ?
                """,
                (rs, row) -> new ReservationReceipt(
                    rs.getObject("reservation_id", UUID.class),
                    rs.getObject("request_id", UUID.class),
                    rs.getString("tenant_id"),
                    rs.getString("sku"),
                    rs.getInt("quantity"),
                    false
                ),
                tenantId, requestId
            );

            if (existing.isEmpty()) {
                throw new IllegalStateException(
                    "Unique conflict without visible receipt"
                );
            }
            ReservationReceipt prior = existing.get(0);
            if (!prior.sku().equals(sku)
                    || prior.quantity() != quantity) {
                throw new RequestConflictException();
            }
            return prior;
        }

        int updated = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?,
                version = version + 1
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            quantity, tenantId, sku, quantity
        );

        if (updated != 1) {
            // Spring @Transactional rolls back by default
            // when RuntimeException exits the proxy.
            throw new StockUnavailableException();
        }

        return new ReservationReceipt(
            reservationId, requestId,
            tenantId, sku, quantity, true
        );
    }
}
~~~

### 6.3. Why Is the Order INSERT → UPDATE Valid Here?

Putting the **unique idempotency constraint** first prevents an already-committed request from deducting stock twice. Two calls sharing `requestId`:

~~~text
Task A INSERT requestId=K → wins uniqueness
Task B INSERT requestId=K → waits on A's outcome
Task A UPDATE stock → COMMIT
Task B ON CONFLICT DO NOTHING → 0 rows
Task B SELECT K → returns committed reservation
~~~

If A lacks stock, the transaction rolls back the INSERT as well, allowing B to proceed with its INSERT and evaluate stock in its own transaction. No orphaned reservation remains from a rejected command.

In this example, PostgreSQL uses its default **READ COMMITTED** isolation, where each SQL statement sees an appropriate snapshot; after waiting for the conflicting INSERT to commit, the subsequent SELECT observes the committed row. Under other isolation levels like REPEATABLE READ/SERIALIZABLE, code may need to handle **serialization errors** and retry transactions per dedicated rules. Do not generalize this example verbatim to every DBMS or ORM.

### 6.4. Buggy Variant Often Producing False Greens

~~~java
@Transactional
public boolean unsafeReserve(String sku, int quantity) {
    Integer before = jdbc.queryForObject(
        "SELECT available FROM inventory_stock WHERE sku = ?",
        Integer.class, sku
    );
    if (before < quantity) return false;
    jdbc.update(
        "UPDATE inventory_stock SET available = ? WHERE sku = ?",
        before - quantity, sku
    );
    return true;
}
~~~

This suffers a **lost update** because two transactions can both read stale stock. It also lacks tenant scoping, idempotency, and reservation rows. A test checking only non-negative final stock can miss the bug. Proper tests observe every confirmed outcome **and** committed reservations/stock.

### 6.5. Conditions for Spring `@Transactional` to Actually Take Effect

For the sample code to run real transactions:

- **`ReservationService`** must be a Spring-managed bean.
- Tests invoke it via the **Spring proxy**, never instantiated with `new`.
- Call `reserve` from outside the bean; **self-invocation** inside the same class bypasses proxy transactions.
- Use matching **`DataSourceTransactionManager`/`JdbcTransactionManager`** and `JdbcTemplate` on the same `DataSource`.
- Never expect Kafka, Redis, S3, or downstream HTTP to roll back alongside a JDBC transaction.
- For remote calls, never hold JDBC transactions/row locks open across slow network I/O.

### 6.6. Zero Query Results and Exceptions Mean Different Things

**`updated == 0`** after a successful SQL statement signals that **the business predicate wasn't met when the statement ran**. By contrast:

- **`CannotGetJdbcConnectionException`**: database/pool couldn't supply a connection.
- **`DeadlockLoserDataAccessException`** or equivalent transaction error: retry whole transaction per policy.
- **`QueryTimeoutException`**: operation deadline or lock waits needing investigation.
- **`DataIntegrityViolationException`**: a constraint fired; inspect which constraint.

Never catch generic **`DataAccessException`** and turn it into **`StockUnavailableException`**; otherwise all 8 tasks look “validly rejected” even when the database is actually down.

## 7. Spring TestContext and PostgreSQL Testcontainers: Real Setup

### 7.1. Required Components

The examples use:

- **`spring-boot-starter-jdbc`** and PostgreSQL JDBC driver.
- **`spring-boot-starter-test`** (JUnit Jupiter, Spring TestContext, AssertJ if included).
- **`org.testcontainers:postgresql`** and **`org.testcontainers:junit-jupiter`**.
- **Flyway/Liquibase** if migrations manage the schema.

In the integration suite, use **`PostgreSQLContainer`**; never swap PostgreSQL for an H2 database and claim concurrency/locks/unique conflicts were proven. Engines differ in SQL dialects, isolation, locking, and error semantics.

### 7.2. Class Setup and Isolated Fixture Data

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.time.Duration;
import java.util.stream.Collectors;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest
class ReservationConcurrencyIT {

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", pg::getJdbcUrl);
        registry.add(
            "spring.datasource.username", pg::getUsername
        );
        registry.add(
            "spring.datasource.password", pg::getPassword
        );
    }

    @Autowired ReservationService service;
    @Autowired JdbcTemplate jdbc;

    private String tenant;
    private String sku;
    private volatile boolean workersQuiescent = true;

    @BeforeEach
    void seedTestData() {
        tenant = "tenant-" + UUID.randomUUID();
        sku = "sku-" + UUID.randomUUID();
        workersQuiescent = true;
        jdbc.update(
            """
            INSERT INTO inventory_stock(
                tenant_id, sku, initial_quantity, available, version
            )
            VALUES (?, ?, 3, 3, 0)
            """,
            tenant, sku
        );
    }

    @AfterEach
    void removeOwnedFixtures() {
        if (!workersQuiescent) {
            // Failed in runBatch: workers may still be running.
            // Do not delete rows a worker might still touch.
            // Run tests in an isolated container/namespace.
            return;
        }
        // Clean up only owned tenant after workers finish.
        jdbc.update(
            "DELETE FROM reservations WHERE tenant_id = ?",
            tenant
        );
        jdbc.update(
            "DELETE FROM inventory_stock WHERE tenant_id = ?",
            tenant
        );
    }

    record StoredReservation(
        UUID reservationId, UUID requestId, int quantity
    ) {}

    List<StoredReservation> storedRows() {
        return jdbc.query(
            """
            SELECT reservation_id, request_id, quantity
            FROM reservations
            WHERE tenant_id = ? AND sku = ?
            ORDER BY request_id
            """,
            (rs, row) -> new StoredReservation(
                rs.getObject("reservation_id", UUID.class),
                rs.getObject("request_id", UUID.class),
                rs.getInt("quantity")
            ),
            tenant, sku
        );
    }

    int availableStock() {
        return jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
    }

    long totalReserved() {
        return jdbc.queryForObject(
            """
            SELECT COALESCE(SUM(quantity), 0)
            FROM reservations
            WHERE tenant_id = ? AND sku = ?
            """,
            Long.class, tenant, sku
        );
    }

    // Methods in subsequent sections belong inside this class.
}
~~~

**Note on reading the examples:** Java snippets in Sections 8–12 belong inside **`ReservationConcurrencyIT`** before its closing brace. When integrating into a real project, merge imports and methods into the right class/package without duplicating class names. The application must have Spring Boot main configuration and Section 5 SQL migrations applied.

### 7.3. Do Not Put `@Transactional` on the JUnit Test Method

So worker threads see the fixture:

1. Seed the stock row and **commit** before submitting tasks.
2. Each worker calls **`ReservationService`** via the Spring proxy, opening its own transaction.
3. Once all workers finish, the main test thread reads back the DB from a fresh connection/transaction.
4. Clean up `reservations` before `inventory_stock` per foreign-key order.

If the test method carries **`@Transactional`**, the seed may remain uncommitted and worker threads won't see the row. Spring's test-managed transaction on the test thread **does not auto-propagate** to `ExecutorService` threads. Moreover, test rollback does not replace cleanup of external/background side effects.

### 7.4. Container Lifecycle and Spring Context Caching

Spring TestContext caches an `ApplicationContext` across tests/classes with identical config. Meanwhile, **`@Container static`** may be stopped by Testcontainers when a class ends. If a reused context's JDBC URL points to a stopped container, subsequent classes fail with connection refused.

Ways to handle this:

- Align container and context lifecycle scopes.
- If sharing containers across classes, manage lifetimes explicitly without closing while contexts still use them.
- Use `@DynamicPropertySource` pointing to the running container's endpoints.
- Use `@DirtiesContext` only when evicting context is genuinely required; it does not clean DB rows, threads, or queues.
- Parallel tests must use separate fixture namespaces.

This is why a suite may PASS when run as a single class yet FAIL when Gradle runs the whole module.

## 8. Collecting Per-Task Outcomes Without Hiding Exceptions

### 8.1. Adapter Turning a Service Call into AttemptResult

Each worker uses **`System.nanoTime`** to measure elapsed duration rather than wall-clock timestamps, since NTP/clock adjustments skew elapsed math:

~~~java
private AttemptResult observeReservation(
        UUID requestId, int quantity) {
    long started = System.nanoTime();
    try {
        ReservationReceipt receipt = service.reserve(
            tenant, sku, requestId, quantity
        );
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            receipt.created()
                ? OutcomeKind.COMMITTED
                : OutcomeKind.IDEMPOTENT_REPLAY,
            receipt.reservationId(),
            null, null,
            Duration.ofNanos(System.nanoTime() - started)
        );
    } catch (StockUnavailableException knownRejection) {
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            OutcomeKind.BUSINESS_REJECTED,
            null, "STOCK_NOT_AVAILABLE", knownRejection,
            Duration.ofNanos(System.nanoTime() - started)
        );
    } catch (Throwable unexpected) {
        // Test harness only: never swallow errors into SUCCESS.
        return new AttemptResult(
            requestId, tenant, sku, quantity,
            OutcomeKind.UNEXPECTED_FAILURE,
            null, "UNEXPECTED",
            unexpected,
            Duration.ofNanos(System.nanoTime() - started)
        );
    }
}
~~~

**Note:** Catching `Throwable` belongs strictly in the **test outcome collector** to record evidence and FAIL the test; production code should never catch `Throwable` and keep serving. If the JVM hits `OutOfMemoryError` or fatal faults, the harness might not finish; CI must catch process exits/hangs rather than trusting the collector blindly.

If the business service throws checked exceptions or returns HTTP errors, the test adapter maps them to outcomes per the **exact contract**. Never classify by exception message substrings, which can change across framework upgrades.

### 8.2. Why Is `Future.get` Mandatory?

Faulty pattern:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(8);
for (int i = 0; i < 8; i++) {
    pool.submit(() -> service.reserve(
        tenant, sku, UUID.randomUUID(), 1
    ));
}
pool.shutdown();
assertEquals(0, availableStock()); // Wrong: didn't wait or inspect errors.
~~~

Because **`submit`** returns a **`Future`**, exceptions inside tasks stay inside the Future instead of throwing on the main test thread. Without calling **`get()`**, all stack traces vanish. **`shutdown()`** only stops accepting new tasks; it **does not wait** for active tasks to finish.

A proper pattern:

- Retain the list of Futures paired with request IDs.
- Call `get` with a **finite deadline**, distinguishing `ExecutionException`, `TimeoutException`, and `CancellationException`.
- Collect **every outcome**, including unexpected failures.
- Wait for the executor to terminate before reading final DB state.
- Never accidentally count cancelled/timed-out tasks as business rejections.

### 8.3. Using One Shared Deadline Instead of N Long Waits

Waiting on 8 Futures with **`get(15 seconds)`** each can take up to 120 seconds worst-case. To cap the whole batch at 15 seconds, use a **monotonic deadline**:

~~~java
long deadline = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(15);

for (Future<AttemptResult> f : futures) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        // Shared budget exhausted: record TIMED_OUT and cancel.
    } else {
        AttemptResult result =
            f.get(remaining, TimeUnit.NANOSECONDS);
    }
}
~~~

A shared deadline makes CI behavior predictable. **Timeouts only describe observability**: a JDBC/HTTP task may still commit even after `Future.cancel(true)` runs. To assert final state, prove workers stopped or reconcile by operation IDs.

## 9. ExecutorService, Latches, and Futures: A Complete Batch Runner

### 9.1. Associating Each Request ID at Submission Time

This batch runner uses an **8-thread pool for 8 tasks**, each with a `requestId` created **before submission**; one `CountDownLatch` signals readiness, another releases all together:

~~~java
private AttemptResult harnessFailure(
        UUID id,
        int quantity,
        OutcomeKind kind,
        String code,
        Throwable cause) {
    return new AttemptResult(
        id, tenant, sku, quantity, kind,
        null, code, cause, Duration.ZERO
    );
}

List<AttemptResult> runBatch(
        List<UUID> ids,
        int quantity) throws Exception {

    if (ids.isEmpty() || ids.size() > 32) {
        throw new IllegalArgumentException(
            "Test batch must contain 1..32 tasks"
        );
    }

    int n = ids.size();
    ExecutorService pool = Executors.newFixedThreadPool(n);
    CountDownLatch ready = new CountDownLatch(n);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<AttemptResult>> futures =
        new ArrayList<>(n);

    try {
        for (UUID id : ids) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                try {
                    if (!start.await(5, TimeUnit.SECONDS)) {
                        return harnessFailure(
                            id, quantity,
                            OutcomeKind.UNEXPECTED_FAILURE,
                            "START_BARRIER_TIMEOUT",
                            new TimeoutException(
                                "Start signal not released"
                            )
                        );
                    }
                    return observeReservation(id, quantity);
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                    return harnessFailure(
                        id, quantity,
                        OutcomeKind.UNEXPECTED_FAILURE,
                        "INTERRUPTED_BEFORE_START",
                        interrupted
                    );
                }
            }));
        }

        assertTrue(
            ready.await(5, TimeUnit.SECONDS),
            "Some workers never reached start barrier"
        );

        start.countDown();
        long deadline =
            System.nanoTime() + TimeUnit.SECONDS.toNanos(15);
        List<AttemptResult> outcomes = new ArrayList<>(n);

        for (int i = 0; i < n; i++) {
            UUID id = ids.get(i);
            Future<AttemptResult> future = futures.get(i);
            long remaining = deadline - System.nanoTime();

            if (remaining <= 0 && !future.isDone()) {
                future.cancel(true);
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.TIMED_OUT,
                    "BATCH_DEADLINE", null
                ));
                continue;
            }

            try {
                outcomes.add(future.get(
                    Math.max(0, remaining),
                    TimeUnit.NANOSECONDS
                ));
            } catch (TimeoutException deadlineExceeded) {
                future.cancel(true);
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.TIMED_OUT,
                    "BATCH_DEADLINE", deadlineExceeded
                ));
            } catch (CancellationException cancelled) {
                outcomes.add(harnessFailure(
                    id, quantity, OutcomeKind.CANCELLED,
                    "CANCELLED", cancelled
                ));
            } catch (ExecutionException unexpected) {
                outcomes.add(harnessFailure(
                    id, quantity,
                    OutcomeKind.UNEXPECTED_FAILURE,
                    "EXECUTOR_FAILURE", unexpected.getCause()
                ));
            }
        }
        return outcomes;
    } finally {
        // Crucial if assert ready.await(...) FAILS:
        // never leave workers waiting on start forever.
        start.countDown();
        for (Future<AttemptResult> future : futures) {
            if (!future.isDone()) future.cancel(true);
        }
        pool.shutdownNow();
        boolean stopped =
            pool.awaitTermination(5, TimeUnit.SECONDS);
        if (!stopped) workersQuiescent = false;
        assertTrue(
            stopped,
            "Workers may still mutate DB; final readback unsafe"
        );
    }
}
~~~

This is a **batch runner for small controlled scenarios**, not a production executor framework. Each task calls the service **after the start latch**, and the main thread **`get()`s every Future** under a shared deadline. In production code, manage executors with proper lifecycles rather than spawning an N-thread pool per request.

### 9.2. Why Must `ExecutionException` Be Collected?

If a task throws outside the collector, `Future.get()` throws **`ExecutionException`**, whose inner cause is the real failure:

~~~java
try {
    AttemptResult result = future.get(5, TimeUnit.SECONDS);
} catch (ExecutionException wrapped) {
    Throwable cause = wrapped.getCause();
    // Record original request ID + cause, fail the test.
}
~~~

Never write:

~~~java
try {
    future.get();
} catch (Exception ignored) {
    // Test keeps going and only checks stock.
}
~~~

Doing so erases every crashed task from evaluation. Likewise, never rely solely on **`future.isDone()`**, because `isDone=true` covers success, exceptions, and cancellations alike.

### 9.3. On Timeout, Mark the Conclusion Inconclusive

**`future.cancel(true)`** only **requests** interruption. Some JDBC drivers, socket I/O, locks, or sections do not respond immediately. A task can behave like:

~~~text
Main thread: Future.get → TimeoutException
Main thread: Future.cancel(true)
Worker: DB COMMIT already started or just succeeded
Main thread: reads DB immediately, sees unsettled state
~~~

The batch runner awaits **`awaitTermination`** before allowing final DB assertions. If the executor hasn't stopped, the test **FAILS** with a clear message that state cannot be considered final; **never** return PASS just because the rows read so far look plausible. Suites with non-cancellable side effects require **status lookups/idempotency/reconciliation**, not interrupts alone.

### 9.4. Why Record Outcome as TIMED_OUT Even If the Task Commits Later?

An outcome is an **observation at the deadline**. If a task commits post-deadline, tests must:

1. Preserve the `TIMED_OUT` record to reflect the SLA/timeout failure.
2. Wait to confirm the task stopped or reached a readable settled state.
3. Look up the business result by request ID.
4. Reconcile whether the operation committed in the database.
5. Never overwrite `TIMED_OUT` with `COMMITTED` without noting the client missed the response.

This distinguishes **client-observed outcome** from **server-committed outcome**. Both fields can be useful when testing APIs over the network:

~~~text
requestId=K
clientOutcome=TIMED_OUT
committedOutcome=RESERVED
resolution=REPLAY_SAME_KEY_RETURNS_RECEIPT
~~~

### 9.5. An Easy-to-Miss Test Harness Bug

If `finally` immediately deletes fixtures while the executor hasn't stopped, a lingering worker can insert a reservation against a deleted stock row, triggering an FK violation and randomly breaking another test. Hence **cleanup by ownership and after termination** is part of correctness.

When a timeout occurs and tasks won't stop, **preserve fixtures for investigation** or run inside an isolated disposable environment (e.g., dedicated container); never `TRUNCATE` a shared database while a worker might still use it.

## 10. Integration Test: 8 Tasks, 3 Successes, 5 Business Rejections

### 10.1. A Three-Layer Verification

This method goes inside **`ReservationConcurrencyIT`** (using helpers from Sections 7–9):

~~~java
private String describe(List<AttemptResult> outcomes) {
    return outcomes.stream()
        .map(r -> r.requestId() + " " + r.outcome()
            + " code=" + r.failureCode()
            + " cause="
            + (r.cause() == null ? "none"
               : r.cause().getClass().getSimpleName())
            + " elapsed=" + r.elapsed().toMillis() + "ms")
        .collect(Collectors.joining("\n"));
}

@Test
void eightDistinctRequestsProduceExactlyThreeCommits()
        throws Exception {

    List<UUID> requestIds = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();

    List<AttemptResult> outcomes =
        runBatch(requestIds, 1);

    // 1. Per-task completeness, no missing worker.
    assertEquals(8, outcomes.size(), describe(outcomes));
    Set<UUID> reportedIds = outcomes.stream()
        .map(AttemptResult::requestId)
        .collect(Collectors.toSet());
    assertEquals(new HashSet<>(requestIds), reportedIds);

    // 2. Each task outcome matches expected categories.
    long committed = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.COMMITTED
    ).count();
    long rejected = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.BUSINESS_REJECTED
    ).count();
    long unexpected = outcomes.stream().filter(r ->
        r.outcome() == OutcomeKind.UNEXPECTED_FAILURE
            || r.outcome() == OutcomeKind.TIMED_OUT
            || r.outcome() == OutcomeKind.CANCELLED
    ).count();

    assertEquals(0, unexpected, describe(outcomes));
    assertEquals(3, committed, describe(outcomes));
    assertEquals(5, rejected, describe(outcomes));

    // 3. Final state read from real PostgreSQL.
    List<StoredReservation> dbRows = storedRows();
    assertEquals(0, availableStock());
    assertEquals(3, dbRows.size());
    assertEquals(3L, totalReserved());
    assertEquals(
        3L,
        (long) availableStock() + totalReserved()
    );

    // 4. Cross-check per-task receipts with DB rows.
    Set<UUID> successfulRequests = outcomes.stream()
        .filter(r -> r.outcome() == OutcomeKind.COMMITTED)
        .map(AttemptResult::requestId)
        .collect(Collectors.toSet());

    Set<UUID> persistedRequests = dbRows.stream()
        .map(StoredReservation::requestId)
        .collect(Collectors.toSet());

    assertEquals(successfulRequests, persistedRequests);
    assertEquals(3, persistedRequests.size());

    for (AttemptResult result : outcomes) {
        if (result.outcome() == OutcomeKind.COMMITTED) {
            StoredReservation stored = dbRows.stream()
                .filter(r -> r.requestId().equals(
                    result.requestId()
                ))
                .findFirst()
                .orElseThrow();
            assertEquals(
                result.reservationId(),
                stored.reservationId()
            );
            assertEquals(result.quantity(), stored.quantity());
        } else if (
            result.outcome() == OutcomeKind.BUSINESS_REJECTED
        ) {
            assertEquals(
                "STOCK_NOT_AVAILABLE",
                result.failureCode()
            );
            assertFalse(persistedRequests.contains(
                result.requestId()
            ));
        }
    }

    Long committedVersions = jdbc.queryForObject(
        """
        SELECT version FROM inventory_stock
        WHERE tenant_id = ? AND sku = ?
        """,
        Long.class, tenant, sku
    );
    assertEquals(3L, committedVersions);
}
~~~

### 10.2. Four Levels of Assertions Catching Different Bugs

1. **Completeness:** exactly 8 outcomes, each `requestId` recorded once. A crashed or unsubmitted worker cannot disappear from the results table.
2. **Classification:** exactly 3 COMMITTED + 5 BUSINESS_REJECTED, zero other error types. A DB timeout must never be counted as out-of-stock.
3. **Final DB:** stock=0, 3 rows, sum quantity=3, version=3. Catches double-deducted stock, missing reservations, or broken rollbacks.
4. **Cross-check:** the set of `requestId`s reported successful equals **exactly** the set of `requestId`s with DB rows; `reservationId`/quantity match per row. Detects swapped receipts, duplicate writes, or returning task A's result to task B.

### 10.3. Why Not Assert Task A Must Win?

When eight tasks launch together, the scheduler, JVM, CPU, PostgreSQL lock acquisition, connection pool, and network scheduling dictate the real order. With stock=3:

- **You cannot predict which three UUIDs win**.
- You can predict **invariants**, commit counts, and rejection counts.

A test asserting A/B/C always win while D/E/F/G/H always lose is **flaky and violates the contract** unless ordering is explicitly mandated by the business. If fairness/FIFO/priority is required, build a scheduler/queue with that contract and test ordering using measured events rather than random timing.

### 10.4. What If All Eight Tasks Return 409?

If the outcome is **0 COMMITTED, 8 BUSINESS_REJECTED, stock=3**, the test must FAIL: the business wrongly rejected valid requests. If a broken DataSource exception gets caught as **`StockUnavailableException`**, per-task results can look identical, so:

- Never catch generic `SQLException`/`DataAccessException` as business rejections.
- Log root errors in internal test telemetry.
- Inspect real outcomes and DB row counts, not only HTTP status codes.

### 10.5. What If All Three Successes Returned Yet Version Equals 2?

That is proof a write path bypassed the **guarded UPDATE** or transactions mismatched receipts. Never loosen the assert to **`version >= 2`** “to stop flakiness”; investigate the business transaction.

## 11. Two Distinct Scenarios: Stock=0 and Idempotent Replay

### 11.1. Stock Empty from the Start

This test proves all calls reach business rejection without inserting orphaned rows:

~~~java
@Test
void zeroStockRejectsEveryDistinctRequest()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET initial_quantity = 0, available = 0
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    List<UUID> ids = java.util.stream.IntStream
        .range(0, 8)
        .mapToObj(i -> UUID.randomUUID())
        .toList();
    List<AttemptResult> outcomes = runBatch(ids, 1);

    assertEquals(8, outcomes.size());
    assertTrue(
        outcomes.stream().allMatch(r ->
            r.outcome() == OutcomeKind.BUSINESS_REJECTED
        ),
        describe(outcomes)
    );

    assertEquals(0, availableStock());
    assertEquals(0, storedRows().size());
    assertEquals(0L, totalReserved());
}
~~~

Eight business rejections are **not an infrastructure error**. The API may return 409 per contract; a separate health/availability suite still verifies PostgreSQL is genuinely healthy.

### 11.2. Eight Requests Sharing the Same Idempotency Key

This is a completely different problem from eight independent request IDs. With stock=3, same payload, and same tenant, **one new operation** must commit while the remaining seven **replay**:

~~~java
@Test
void eightCallsWithSameRequestIdCommitOnlyOnce()
        throws Exception {
    UUID sharedId = UUID.randomUUID();
    List<UUID> sameIdEightTimes =
        java.util.Collections.nCopies(8, sharedId);

    List<AttemptResult> outcomes =
        runBatch(sameIdEightTimes, 1);

    assertEquals(8, outcomes.size());
    assertEquals(
        1,
        outcomes.stream().filter(r ->
            r.outcome() == OutcomeKind.COMMITTED
        ).count(),
        describe(outcomes)
    );
    assertEquals(
        7,
        outcomes.stream().filter(r ->
            r.outcome() == OutcomeKind.IDEMPOTENT_REPLAY
        ).count(),
        describe(outcomes)
    );

    assertEquals(2, availableStock());
    assertEquals(1, storedRows().size());
    assertEquals(1L, totalReserved());
    UUID persistedReservationId =
        storedRows().get(0).reservationId();

    assertTrue(outcomes.stream().allMatch(r ->
        persistedReservationId.equals(r.reservationId())
    ), describe(outcomes));
}
~~~

**Important semantics:** There are **8 HTTP/business success responses**, yet only **1 new operation**. Never count all 8 returned receipts as 8 newly created reservations.

### 11.3. Same requestId with a Different Payload

~~~java
@Test
void sameRequestIdWithDifferentQuantityIsConflict()
        throws Exception {
    UUID id = UUID.randomUUID();
    ReservationReceipt first =
        service.reserve(tenant, sku, id, 1);
    assertTrue(first.created());

    assertThrows(
        RequestConflictException.class,
        () -> service.reserve(tenant, sku, id, 2)
    );

    assertEquals(2, availableStock());
    assertEquals(1, storedRows().size());
    assertEquals(1L, totalReserved());
    assertEquals(first.reservationId(),
        storedRows().get(0).reservationId());
}
~~~

In production, payload fingerprints may cover **user, tenant, SKU, quantity, destination, currency, and every field affecting the business operation**. Checking only quantity while omitting another side-effecting field allows reusing the same idempotency key with altered meaning.

### 11.4. Rollback When Stock Is Insufficient

~~~java
@Test
void failedReservationRollsBackInsert()
        throws Exception {
    UUID id = UUID.randomUUID();

    assertThrows(
        StockUnavailableException.class,
        () -> service.reserve(tenant, sku, id, 5)
    );

    assertEquals(3, availableStock());
    assertTrue(storedRows().isEmpty());
    assertEquals(0L, totalReserved());
}
~~~

This test holds special value: the code INSERTs first and UPDATEs second, so if transactions were missing or self-invocation bypassed the annotation, a reservation row could persist despite insufficient stock. Asserting **zero orphaned rows** forces real rollback behavior.

### 11.5. Invariants Must Differ Across Scenarios

| Scenario | Call Count | Distinct Request IDs | New Operations | Replays | Final Stock |
|---|---:|---:|---:|---:|---:|
| Competing for 3 units | 8 | 8 | 3 | 0 | 0 |
| Initial stock 0 | 8 | 8 | 0 | 0 | 0 |
| All share same key | 8 | 1 | 1 | 7 | 2 |

Never write a generic assertion “success count equals row count” ignoring **replay semantics**. For each scenario, define success as **new commit** vs **return of a previously committed result** before comparing.

## 12. Do Not Equate Submit, Start, Commit, and Completion Orders

### 12.1. At Least Four Distinct Orderings

For each task, we can observe:

1. **Submission order:** main test thread submits the task to the executor.
2. **Start order:** the worker actually starts executing.
3. **Commit order:** the PostgreSQL transaction commits successfully.
4. **Completion/response order:** the worker finishes and the caller receives the result.

They are **not necessarily identical**. Task A may submit before B, yet B gets a connection first and commits first; A might process slower and return after B. Unless the business contract mandates FIFO, tests must not assert a fixed A, B, C order.

~~~mermaid
sequenceDiagram
    participant T as Test thread
    participant A as Worker A
    participant B as Worker B
    participant D as PostgreSQL
    T->>A: submit A
    T->>B: submit B
    B->>D: UPDATE stock (acquires lock first)
    D-->>B: COMMIT
    A->>D: UPDATE stock (waits on lock)
    D-->>A: COMMIT or 0 rows
    A-->>T: Future A completed
    B-->>T: Future B retrieved later
~~~

**Calling `Future.get` in submission order** only controls the order in which the test reads results, not the order tasks finish. You can use **`CompletionService`** to handle whichever task finishes first, while still mapping results back to `requestId`s and confirming all N results arrived.

### 12.2. When to Use ExecutorCompletionService

If you want to observe **completion order** without letting a slow Future at the front of the list hide already-finished results:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(8);
java.util.concurrent.ExecutorCompletionService<AttemptResult>
    completion = new java.util.concurrent.ExecutorCompletionService<>(
        executor
    );

// Submit tasks with requestId captured in closure.
for (UUID id : requestIds) {
    completion.submit(() -> observeReservation(id, 1));
}

List<AttemptResult> completed = new ArrayList<>();
try {
    long deadline = System.nanoTime()
        + TimeUnit.SECONDS.toNanos(15);
    for (int i = 0; i < requestIds.size(); i++) {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Batch deadline reached");
        }
        Future<AttemptResult> next =
            completion.poll(remaining, TimeUnit.NANOSECONDS);
        if (next == null) {
            throw new TimeoutException("No completed task in time");
        }
        completed.add(next.get()); // May throw ExecutionException.
    }
} finally {
    executor.shutdownNow();
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        throw new AssertionError("Executor did not stop");
    }
}
~~~

This snippet is an **illustrative alternative**: to serve as a complete test harness, it also needs to track submitted Futures by ID and collect `ExecutionException`/timeouts as in Section 9. **Do not run both this and `runBatch` simultaneously on the same task set**; they are two separate execution patterns.

### 12.3. Using Event Histories for Timing Analysis

An audit/test event timeline can record:

~~~text
2026-12-12T03:00:01.001Z task=A stage=SUBMITTED
2026-12-12T03:00:01.004Z task=A stage=STARTED
2026-12-12T03:00:01.005Z task=B stage=STARTED
2026-12-12T03:00:01.008Z task=B stage=DB_COMMITTED
2026-12-12T03:00:01.009Z task=A stage=BUSINESS_REJECTED
2026-12-12T03:00:01.010Z task=A stage=RESPONSE_SENT
2026-12-12T03:00:01.013Z task=B stage=RESPONSE_RECEIVED
~~~

**Timestamps measured across different processes/hosts do not automatically establish a total order** because clocks can skew. To determine happens-before in tests, rely on barriers, transaction sequences/versions, commit markers, or causal correlation. Never conclude B committed after A solely from wall-clock logs on one host.

### 12.4. One Outcome Observed at Two Layers

Example:

~~~text
Request A:
  server transaction COMMITTED
  server built receipt OK
  client lost TCP connection before receiving receipt

Per-client outcome = TIMEOUT
Persisted outcome = COMMITTED
~~~

Both observations are consistent. For HTTP APIs, you can define a separate record:

~~~java
record ApiAttemptResult(
    UUID requestId,
    Integer httpStatus,      // null if no HTTP response arrived.
    String publicCode,
    Throwable transportFailure,
    UUID reservationIdFromBody,
    Duration elapsed
) {}
~~~

Then cross-check DB state by `requestId`. If HTTP timed out yet the DB committed, **never treat the timeout as a 409 business rejection**, and never mint a new `requestId` when retrying the same intent.

## 13. Final Invariants Do Not Replace Temporal Consistency Checks

### 13.1. A System Can End Right After Being Wrong Mid-Flight

Suppose a buggy implementation:

~~~text
Stock = 1
A reads stock=1
B reads stock=1
A confirms reservation A
B confirms reservation B
A writes stock=0
B writes stock=0
Final stock=0
~~~

Asserting only `stock=0` yields a FALSE PASS. Asserting `reservations=1` and `COMMITTED outcomes=1` catches the violation.

Yet another variant exists: the system temporarily **commits `stock=-1`** and another transaction later restores it to `0`, making final rows and conservation look healthy. Because intermediate commits occurred, a final snapshot misses the negative dip. You need **database CHECK constraints**, command-level guarded updates, audit logs, or interleaving tests to protect correctness **across every committed state**.

### 13.2. Safety and Liveness Are Different Questions

| Property | Example | How to Verify |
|---|---|---|
| **Safety** | Non-negative stock, no double reservations | DB constraints, guarded UPDATE, per-task receipts |
| **Liveness** | Every task reaches success/rejection/terminal failure | Deadlines, executor termination, progress signals |
| **Consistency** | Receipt reporting success has matching DB row | Cross-check requestId/reservationId |
| **Isolation** | Two tenants do not affect each other | Per-tenant seeds/queries, parallel tests |
| **Fairness** | Long-waiting requests do not starve forever | Queue contracts, bounded waits, workload tests |
| **Durability** | Reservations survive commits/restarts | Restart/recovery integration tests |

A test with 0 unexpected errors where all tasks **block forever** fails liveness; a test with 8 completed tasks creating 4 reservations out of 3 stock fails safety.

### 13.3. Resource Conditions Are Also Invariants

Beyond business data:

- The executor must **shut down** with zero live tasks remaining before cleanup.
- JDBC connections must return to the pool after commit/rollback.
- Row locks must not be held past deadlines where contracted.
- Semaphores/bulkheads must release permits on success, failure, and cancellation.
- With distributed leases, stale owners must not overwrite state after losing ownership.
- Consumer pause/resume must recover after fault tests.

A data test may PASS while leaving 100 live threads or leaking connections, breaking later tests. Resource observation is part of integration testing.

### 13.4. A Final Check Can Mask Unexpected Late Commits

Suppose an HTTP handler returns 409 on timeout while a background worker still commits the reservation afterward. If the test queries the DB **immediately**, sees no row, and passes—100 ms later the worker commits. To test properly:

1. Correlate operation IDs across handler and worker.
2. Await worker queue progress/terminal markers or controlled completion.
3. Inspect state after the marker.
4. Test fault injection specifically for commit-after-response scenarios.
5. Use idempotency/status lookups when outcomes are uncertain.

Never treat **not seeing a row at time t** as proof a row **will never appear**, unless you verified every relevant writer has stopped.

## 14. Controlled Interleaving: Deterministically Exposing Lost Updates Instead of Hoping for Luck

### 14.1. Why Spawning Multiple Threads Doesn't Always Catch a Race

If buggy code happens to be scheduled sequentially by the CPU:

~~~text
A SELECT, A UPDATE, A COMMIT
B SELECT, B UPDATE, B COMMIT
~~~

the bug hides. The race manifests only when:

~~~text
A SELECT stock=1
B SELECT stock=1
A UPDATE stock=0
B UPDATE stock=0
~~~

That is a **specific interleaving**, distinct from “launching two threads at the same time”. To verify reliably, place a test hook/barrier right after both read state and before writing.

### 14.2. Illustrating Buggy Behavior Against Real PostgreSQL

The snippet below intentionally **does not call the safe `ReservationService`**. It simulates the buggy **SELECT, compute in app, unguarded UPDATE** algorithm to demonstrate how checking only final stock yields a false green:

~~~java
@Test
void unsafeReadModifyWriteCanLieAboutTwoSuccesses()
        throws Exception {
    jdbc.update(
        """
        UPDATE inventory_stock
        SET initial_quantity = 1, available = 1
        WHERE tenant_id = ? AND sku = ?
        """,
        tenant, sku
    );

    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch allowWrite = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<Boolean> unsafeOperation = () -> {
        int observed = jdbc.queryForObject(
            """
            SELECT available FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenant, sku
        );
        bothRead.countDown();
        if (!allowWrite.await(5, TimeUnit.SECONDS)) {
            throw new TimeoutException("Read barrier expired");
        }
        if (observed < 1) return false;

        jdbc.update(
            """
            UPDATE inventory_stock
            SET available = ?
            WHERE tenant_id = ? AND sku = ?
            """,
            observed - 1, tenant, sku
        );
        return true;
    };

    try {
        Future<Boolean> a = pool.submit(unsafeOperation);
        Future<Boolean> b = pool.submit(unsafeOperation);
        assertTrue(bothRead.await(5, TimeUnit.SECONDS));
        allowWrite.countDown();

        assertTrue(a.get(5, TimeUnit.SECONDS));
        assertTrue(b.get(5, TimeUnit.SECONDS));
        assertEquals(0, availableStock());

        // Reported two successes from 1 initial unit.
        // No reservation rows created: illustrates false green.
        assertEquals(0L, totalReserved());
    } finally {
        allowWrite.countDown();
        pool.shutdownNow();
        boolean stopped = pool.awaitTermination(
            5, TimeUnit.SECONDS
        );
        if (!stopped) workersQuiescent = false;
        assertTrue(stopped);
    }
}
~~~

**This demonstrates buggy code, not an acceptance test of production `ReservationService`.** It shows `stock == 0` still PASSES while both tasks returned true for a single unit. A complete test of business logic cross-checks **success counts, rows, and conservation**, exposing the inconsistency.

### 14.3. Testing the Correct Implementation Under Forced Schedules

With the production implementation, rely on Section 6's **guarded SQL UPDATE** and **CHECK constraint**, then:

- Optionally insert a test-only hook before the guarded UPDATE so both operations hit the control point together.
- Never place a barrier inside a region holding a row lock if the other participant must acquire that lock to reach the barrier: self-deadlock.
- With **`SELECT FOR UPDATE`**, one task holds the lock and the other cannot pass the SELECT-lock until the first commits. Place latches **before `SELECT FOR UPDATE`**, never expecting both to hold the lock simultaneously.
- With optimistic locking, test **version** checks and conflict/retry logic.

Hook placement requires understanding transaction boundaries so you **never create impossible scenarios** or harness deadlocks absent from real code.

### 14.4. Do Not Let Test Clocks Fake Happens-Before

A timestamp `12:00:00.001` from A and `12:00:00.000` from B on two hosts does not prove B happened before A. Use:

- `CountDownLatch`/`Phaser` and internal checkpoints.
- Database row versions/sequences or appropriate transaction metadata.
- Trace span correlations and logical events.
- Controlled test hooks before/after specific actions.

Wall-clock timestamps aid diagnostics, never substituting for ordering proof when clocks drift or instrumentation lags.

## 15. Transaction Isolation, Lock Contention, and Unexpected Failures

### 15.1. A Row Lock Can Cause a Task to Time Out

Suppose task A holds a long transaction:

~~~text
Task A: BEGIN; UPDATE inventory_stock SET ...; (holds lock)
Task B: BEGIN; UPDATE same tenant+sku; (waits on row lock)
Task B: statement_timeout or lock_timeout
Task A: COMMIT
~~~

If B throws a database timeout, classify it as **`UNEXPECTED_FAILURE`** or a retryable infrastructure/concurrency failure per policy—**never count it as `BUSINESS_REJECTED`**. B has no proof stock was insufficient; it simply failed to finish the query.

**Never hold transactions across long network I/O** (HTTP, Kafka, S3) because locks and connections remain occupied while other tasks time out.

### 15.2. Testing Lock Waits with Two Independent Transactions

An integration test can:

1. Open connection A with `autoCommit=false`.
2. UPDATE `inventory_stock` for the test tenant/SKU to acquire the row lock.
3. Have task B start another transaction and attempt to update the same row.
4. Synchronize via progress signal; configure PostgreSQL `lock_timeout` on connection B or a deadline.
5. Observe B throwing a lock timeout or waiting until A commits, **per contract**.
6. Roll back/commit A in `finally` and close both connections.
7. Cross-check final stock/reservations.

Never run one `JdbcTemplate` inside the **same test-managed transaction** and assume two independent transactions ran. You need **two connections** or two threads calling a proxy service with separate transactions.

### 15.3. `@Transactional` Isolation Does Not Replace Idempotency

Higher isolation levels stop certain anomalies, yet:

- **`SERIALIZABLE`** causes serialization failures under contention; the app must handle retries properly.
- Unique idempotency keys remain essential to distinguish request replays from new operations.
- External HTTP charges **do not roll back** when JDBC transactions roll back.
- DB correctness does not prove the HTTP caller received the receipt.

Tests should classify serialization/deadlock errors separately in outcomes and verify retry policies; never relax expected outcomes from 3 successes to “at least 1 success” when the system is throwing unexpected errors.

### 15.4. Testing Transaction Rollbacks Using Real Data

In **`failedReservationRollsBackInsert`**, the reservation INSERT occurs before the stock UPDATE fails. When transactions work properly:

~~~text
PostgreSQL BEFORE:
  stock available=3
  reservations count=0

Command qty=5:
  INSERT reservations
  UPDATE stock WHERE available>=5 → 0 rows
  throw StockUnavailableException
  ROLLBACK

PostgreSQL AFTER:
  stock available=3
  reservations count=0
~~~

This tests **real transactions**, beyond merely asserting an exception was thrown. Misplacing `@Transactional` on a private method or hitting self-invocation leaves orphaned rows that DB readback catches immediately.

## 16. Observing Resources and Worker Liveness

### 16.1. Thread Pool Saturation Is a Distinct Outcome Category

Suppose an executor has **4 workers**, a queue of 100 tasks, and a 1-second test deadline. Queued tasks can end up `TIMED_OUT`/`CANCELLED` **without ever starting**. Never record them as business rejected because business logic never executed.

| Task State | Reason | How to Record |
|---|---|---|
| Rejected by executor | `RejectedExecutionException` | `UNEXPECTED_FAILURE` or `CAPACITY_REJECTED` per contract |
| Sitting in queue unstarted | Worker pool busy | `QUEUED`/`TIMED_OUT`; no business outcome claimed |
| Started, waiting for DB connection | Hikari pool saturation | `INFRA_FAILURE`/`CAPACITY_TIMEOUT` |
| Acquired connection, waiting on row lock | Lock contention | `TIMEOUT`/`CONCURRENCY_FAILURE` per policy |
| DB COMMITTED, failed to send response | Response path failure | Client unknown outcome, DB `COMMITTED` |
| Returned business conflict | Rule evaluated cleanly | `BUSINESS_REJECTED` |

### 16.2. Never Leak JDBC Connections or Executor Threads

After a batch, verify:

- Executor terminated with zero pending test tasks.
- `JdbcTemplate` operations committed/rolled back and returned connections to the pool.
- If raw `Connection`s were used to inject locks, every path **rolls back/closes in `finally`**.
- Test timers, scheduled cleanups, listeners, and consumers stop/restore cleanly.
- Never destroy containers/DB fixtures while writers still perform network/transaction calls.

Tests using HikariCP can monitor **active**, **idle**, **pending**, and **total** metrics. Avoid asserting `active == 0` **instantaneously** if health checks or other beans share the pool; scope measurements or poll until settled per test config.

### 16.3. When the Pool Is Full, Never Claim “Out of Stock”

If Hikari has `maxPoolSize=2` and two tasks hold connections, a third task can hit a pool acquisition timeout. It could not evaluate stock; an accurate collector output reads:

~~~text
requestId=K3
outcome=UNEXPECTED_FAILURE
failureCode=JDBC_POOL_ACQUIRE_TIMEOUT
cause=CannotGetJdbcConnectionException
committedReservation=unknown until verified
~~~

A test simply checking non-2xx HTTP count equals **8-3=5** lumps 409 stock unavailable with 503 database/pool unavailable, hiding critical failure evidence.

### 16.4. Timeouts Are Not One Hardcoded Number

Deadlines must fit each purpose:

- **Start barrier timeout**: time for all workers to launch (CI scheduling).
- **Business operation timeout**: service/DB/HTTP contract cap.
- **Batch deadline**: total time to collect outcomes.
- **Executor shutdown timeout**: time waiting for tasks to stop post-test.
- **Eventual consistency deadline**: time waiting for consumer/CDC/projections.

Never apply a single 100 ms threshold to all five. Use timeouts generous enough to absorb CI noise yet short enough to catch hangs; measure SLA/performance thresholds in dedicated suites.

### 16.5. Isolate Resource Tests Instead of Starving the Whole Module's Pool

To test Hikari saturation, build a **separate DataSource/TestContext** with a tiny pool, short timeout, and dedicated fixtures. Sharing a pool across parallel tests can time out the entire module and cause false failures.

Deterministic design:

~~~text
DataSource maxPoolSize=2
Task A holds Connection A, signals acquiredA
Task B holds Connection B, signals acquiredB
Test awaits both signals
Task C attempts acquire connection, records CAPACITY_TIMEOUT
Test releases A/B in finally
Assert connections returned, Task C wrote no reservation
~~~

**Never** keep transactions/connections open longer in production just to make faults easier to test. Use test-only hooks or test-specific components and release resources unconditionally after assertions.

### 16.6. Must We Assert Every Thread Stopped Within One Microsecond?

No. Worker completion is an **event**, not something asserted with short sleeps. Use:

~~~java
pool.shutdown();
boolean finished =
    pool.awaitTermination(5, TimeUnit.SECONDS);
assertTrue(finished);
~~~

On failure, call `shutdownNow` in `finally`, yet **never mistake cancel for a rollback**. When tasks block on network/DB ignoring interrupts, run in an isolated runner able to tear down the process/container or reconcile by `requestId` before drawing conclusions on final state.

### 16.7. ThreadLocal, Security Context, and Transaction Context

Spring `SecurityContext` and transaction synchronization rely on thread-bound contexts. Calling services directly from an executor:

- **Workers do not inherit authentication contexts** from the main thread.
- **Spring test-managed `@Transactional` does not propagate** to workers.
- If code needs `SecurityContext`, pass principals formally or invoke via authenticated HTTP requests.
- Never use custom `InheritableThreadLocal`/`ThreadLocal` hacks to share transactions across workers.
- Thread pool reuse can leak tenant/security contexts if not cleared cleanly.

In this lesson's service-layer setup, `tenant` is passed as an **explicit parameter**. In HTTP tests, extract `tenant` from verified JWTs/principals and filter SQL by tenant. Both test layers provide distinct guarantees.

## 17. Observing Every HTTP Request Instead of Only Calling the Service Directly

### 17.1. Why Add HTTP Integration Tests?

Section 10's service-layer test proves transactions/SQL and service call classification. Yet public APIs also involve:

- JSON binding, validation, and idempotency headers.
- Authentication/authorization and tenant scoping.
- Exception handlers mapping `StockUnavailableException` to HTTP 409.
- HTTP 201 for new commits vs 200 for replays per example contract.
- Request timeouts, gateway behavior, and lost responses.

A bug could make the service work properly while the controller returns **201 to all eight requests** due to broken exception catching. Hence **collect HTTP outcomes per request**, then read back PostgreSQL to cross-check.

### 17.2. Illustrative HTTP Endpoint

Addition to the Spring Boot application (a distinct API contract, not automatically part of Section 7's service test):

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record ReserveCommand(String sku, int quantity) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService reservations;

    ReservationController(ReservationService reservations) {
        this.reservations = reservations;
    }

    @PostMapping
    @PreAuthorize("hasAuthority('SCOPE_reservations.write')")
    ResponseEntity<ReservationReceipt> reserve(
            @RequestHeader("Idempotency-Key") UUID requestId,
            @RequestBody ReserveCommand command,
            @AuthenticationPrincipal Jwt principal) {
        String tenant = principal.getClaimAsString("tenant_id");
        if (tenant == null || tenant.isBlank()) {
            throw new AccessDeniedException(
                "Verified tenant is required"
            );
        }

        ReservationReceipt receipt = reservations.reserve(
            tenant, command.sku(), requestId, command.quantity()
        );
        return ResponseEntity
            .status(receipt.created()
                ? HttpStatus.CREATED : HttpStatus.OK)
            .body(receipt);
    }
}
~~~

Example exception handling:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ReservationErrorAdvice {

    @ExceptionHandler(StockUnavailableException.class)
    ResponseEntity<ProblemDetail> stock(
            StockUnavailableException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT, "Requested stock is unavailable"
        );
        body.setProperty("code", "STOCK_NOT_AVAILABLE");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }

    @ExceptionHandler(RequestConflictException.class)
    ResponseEntity<ProblemDetail> duplicate(
            RequestConflictException error) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.CONFLICT,
            "Request ID was used with a different payload"
        );
        body.setProperty("code", "REQUEST_ID_CONFLICT");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }
}
~~~

The app also requires a **`SecurityFilterChain`**, JWT resource server or test auth setup, and invalid JSON/header handling. Do not treat this controller/advice snippet as a full security config. 401/403 rejections typically happen in `SecurityFilterChain` **before** the controller executes.

### 17.3. Collecting HTTP Outcomes at the Same Boundary

A MockMvc adapter:

~~~java
record HttpAttempt(
    UUID requestId,
    Integer status,
    String errorCode,
    UUID receiptReservationId,
    Throwable failure
) {}

private HttpAttempt callViaMvc(
        MockMvc mvc,
        ObjectMapper json,
        UUID requestId) {
    try {
        MvcResult response = mvc.perform(
            post("/v1/reservations")
                .header("Idempotency-Key", requestId)
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    json.writeValueAsBytes(
                        new ReserveCommand(sku, 1)
                    )
                )
                .with(jwt()
                    .jwt(jwt -> jwt.claim(
                        "tenant_id", tenant
                    ))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_reservations.write"
                    ))
                )
        ).andReturn();

        int status = response.getResponse().getStatus();
        JsonNode body = json.readTree(
            response.getResponse().getContentAsString()
        );
        if (status == 201 || status == 200) {
            return new HttpAttempt(
                requestId, status, null,
                UUID.fromString(
                    body.path("reservationId").asText()
                ),
                null
            );
        }
        return new HttpAttempt(
            requestId, status,
            body.path("code").asText(),
            null, null
        );
    } catch (Throwable unexpected) {
        return new HttpAttempt(
            requestId, null, "UNEXPECTED", null, unexpected
        );
    }
}
~~~

This adapter uses **`MockMvc`** with **`spring-security-test` `jwt()`**; import `MockMvc`, `MvcResult`, `JsonNode`, `ObjectMapper`, `MediaType`, `MockMvcRequestBuilders.post`, `SecurityMockMvcRequestPostProcessors.jwt`, and `SimpleGrantedAuthority` in your test class. **`jwt()` does not verify real JWT signatures**; to test real JWT crypto/HTTP ingress over sockets, build another suite with signed tokens and **`RANDOM_PORT`**.

### 17.4. HTTP-Layer Assertions

Run eight HTTP calls behind Section 9's barrier (swapping the Callable body for `callViaMvc`), then assert:

- All eight `HttpAttempt`s carry their exact `requestId` with zero unexpected transport/serialization exceptions.
- With eight distinct IDs and stock=3: **3 `201` responses** and **5 `409 STOCK_NOT_AVAILABLE` responses**.
- **Zero HTTP `500`/`503` responses** miscounted as expected business rejections.
- The set of `requestId`s returning **`201`** equals the exact set of `requestId`s with DB reservations.
- Each `201`'s receipt `reservationId` matches the corresponding row's `reservationId`.
- Zero reservations exist for `requestId`s that returned business rejections.

**MockMvc opens no client-to-API TCP socket**, so it does not prove HTTP connection resets, gateway timeouts, or lost responses. It excels at API binding/security/exception-mapping + DB integration. To test real ingress transport, move to **`@SpringBootTest(webEnvironment=RANDOM_PORT)`** and a real HTTP client/proxy.

### 17.5. Why Not Assume Every HTTP 409 Is a Genuine Business Refusal?

If `ControllerAdvice` catches every `RuntimeException` and returns 409, HTTP codes look fine even while PostgreSQL is down. **HTTP statuses are only one layer of evidence**; tests must inspect `errorCode`, expected service exception classification, DB state, and include negative infrastructure-fault tests confirming 5xx responses still return per contract.

## 18. Invariants Across Tenants, SKUs, and Multiple Independent Operations

### 18.1. Cross-Tenant Isolation

In a multi-tenant system:

~~~text
Tenant A, SKU-X, stock=2
Tenant B, SKU-X, stock=5
4 requests for A and 4 requests for B interleaved
~~~

If SQL UPDATE filters only by SKU and forgets tenant, single-tenant tests pass while cross-tenant isolation breaks. Query back separately by **`(tenant_id, sku)`**:

\[
available_A + reserved_A = initial_A
\]

\[
available_B + reserved_B = initial_B
\]

Simultaneously verify A's successful `requestId`s never appear in B's rows and vice versa. Never infer isolation from the combined stock across both tenants adding up.

### 18.2. Two Competing SKUs Without Bugs Cancelling Out

Example:

~~~text
SKU-A initial 2, 4 requests
SKU-B initial 1, 4 requests

Right:
  SKU-A 2 commits, 2 rejects
  SKU-B 1 commit, 3 rejects
~~~

A bug could over-reserve SKU-A by 1 and under-reserve SKU-B by 1; total 3 commits looks fine, yet per-SKU stock is wrong. Assert **per-key conservation**:

~~~sql
SELECT i.tenant_id, i.sku,
       i.initial_quantity, i.available,
       COALESCE(SUM(r.quantity), 0) AS reserved
FROM inventory_stock AS i
LEFT JOIN reservations AS r
  ON r.tenant_id = i.tenant_id
 AND r.sku = i.sku
WHERE i.tenant_id = :testTenant
GROUP BY i.tenant_id, i.sku,
         i.initial_quantity, i.available;
~~~

For every returned row, assert **`initial_quantity = available + reserved`**. In systems with restocks/cancellations/transfers, expand the equation with ledger entries rather than forcing a simplified formula onto complex state.

### 18.3. Authentication Does Not Auto-Propagate Across ExecutorService

When hitting the Controller over HTTP, verify principals **per request**. When calling the service directly with a tenant parameter, you test business logic with an explicit tenant—**not** authentication. Capturing `SecurityContext` from the main thread and sharing it across workers alters test scope and risks context leakage when threads are reused.

### 18.4. Out-of-Scope Tasks Must Not Enter the Equation

If background restock jobs, inventory reconcilers, or other tests mutate the same SKU, simple conservation breaks. Ensure:

- Isolated test tenants/SKUs.
- Out-of-scope jobs disabled or paused at controlled checkpoints.
- If jobs must run, account for all inflows/outflows via a ledger.
- Begin final assertions only after all relevant writers hit checkpoints.

A test asserting “exactly 3 commits from stock=3” assumes **no stock-increasing source** ran during the test.

## 19. Extending to Kafka/Outbox: When Is Final State Truly “Final”?

### 19.1. A Business Commit Can Trigger Asynchronous Work

Suppose every successful reservation emits **`ReservationCreated`**, and a consumer updates a projection:

~~~mermaid
sequenceDiagram
    participant T as Concurrent test tasks
    participant A as Reservation service
    participant D as PostgreSQL source
    participant K as Kafka
    participant P as Projection consumer
    participant C as Consumer DB
    T->>A: 8 reserve commands
    A->>D: 3 successful DB commits + outbox intents
    A-->>T: 3 receipts / 5 business rejections
    Note over D,K: Async publication, may retry/duplicate
    D->>K: 3 unique eventIds, at-least-once delivery
    K->>P: Events, possible redelivery
    P->>C: Inbox dedup + projection commit
    Note over T,C: Test awaits checkpoint before asserting projection
~~~

Right after the eight service calls finish, **source PostgreSQL** has 3 reservations, yet **Kafka/consumer DB** may have processed only 1 or 2 events. Immediately asserting consumer row count=3 falsely FAILS even though the system works per eventual consistency.

Conversely, asserting only 3 source DB rows and returning PASS **leaves untested** broker publishing, consumers, inbox idempotency, and projections.

### 19.2. Outbox Intent Must Be Written in the Same Local Transaction

Extension to the example schema:

~~~sql
CREATE TABLE reservation_outbox (
    event_id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    request_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    state VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp(),
    CONSTRAINT uq_reservation_outbox_intent
        UNIQUE (tenant_id, request_id, event_type),
    CONSTRAINT fk_outbox_reservation
        FOREIGN KEY (reservation_id)
        REFERENCES reservations(reservation_id)
);
~~~

To test outbox, **extend `ReservationService` in the sample app**: after the guarded UPDATE succeeds and **before commit**, INSERT an outbox row with a **stable `eventId` for that operation**. When a command is business-rejected and rolls back, both reservation and outbox row must roll back.

**Never** call Kafka send directly and treat it as part of the JDBC transaction. PostgreSQL and Kafka do not share an atomic commit just because a method has `@Transactional`.

### 19.3. Immediate Source DB Invariants

After all tasks finish and DB transactions commit/roll back:

~~~text
3 COMMITTED outcomes from eight distinct commands
3 reservation rows
3 outbox rows with unique (tenant, requestId, eventType)
0 outbox rows for 5 BUSINESS_REJECTED commands
stock final=0
sum(reserved)=3
~~~

Cross-check using **sets of `requestId`s**, not just counts:

~~~sql
SELECT request_id
FROM reservation_outbox
WHERE tenant_id = :tenant
  AND event_type = 'ReservationCreated';
~~~

Compare this set against the `requestId` set of the three `COMMITTED` outcomes. If count=3 yet an event exists for a rejected task while a winning task lacks one, plain counting misses the bug.

### 19.4. Consumer Invariants After Reaching the Checkpoint

A consumer may:

- Receive the **same `eventId`** multiple times on broker redelivery.
- Run inside a consumer group with its own partition ordering.
- Write projection/inbox rows in a separate DB transaction.
- Commit Kafka offsets post-DB-commit per policy.

Expectations at the consumer:

~~~text
unique reservation events applied = 3
unique inbox (consumerName, eventId) records = 3
projection rows for exact 3 reservationIds
no projection for 5 rejected requestIds
redelivery causes no extra business side effects
~~~

**Never assert Kafka topic record count always equals exactly 3** if the publisher uses at-least-once retries and the broker may hold duplicates; what matters is **stable `eventId`s and consumer idempotency**. If broker-level exactly-once is contracted, test transactional producers, partitions, consumer read isolation, and exact guarantee limits separately.

### 19.5. JUnit Polling on Real State

With **Awaitility** and a configured test consumer DB:

~~~java
// Illustrative snippet in a suite with real Kafka/Testcontainers,
// inboxRepository, and projectionRepository.
Set<UUID> expectedReservationIds =
    committedResults.stream()
        .map(AttemptResult::reservationId)
        .collect(Collectors.toSet());

org.awaitility.Awaitility.await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        Set<UUID> actualIds =
            projectionRepository.reservationIdsForTenant(tenant);
        assertEquals(expectedReservationIds, actualIds);
        assertEquals(
            expectedReservationIds.size(),
            inboxRepository.distinctAppliedForTenant(tenant)
        );
    });
~~~

This snippet **does not belong inside the base `ReservationConcurrencyIT` class** because repositories/consumers weren't declared in earlier sections; it illustrates extending when deploying real Kafka. **Never** mock a repository to return count=3 and claim eventual processing was tested.

### 19.6. Passing Polling Once Does Not Prove No Future Duplicates

Suppose the consumer applied three events while a publisher still has **in-flight retries**. The test hits the expected set at time t, and seconds later a duplicate arrives. With an inbox unique constraint and transactional deduplication, the duplicate causes no extra side effect. To prove this:

1. Resend the same `eventId` in a controlled manner.
2. Await a consumer processing checkpoint (offset/ack/inbox update).
3. Assert projections and ledgers remain unchanged.
4. Verify the duplicate was actually processed, not merely unread by the consumer.

Asserting “no extra row appeared in 200 ms” is weaker than a **dedup constraint + replay integration test**.

### 19.7. Which Testcontainers Are Needed Here?

A suite can run **`PostgreSQLContainer`** for source, a separate PostgreSQL container/DB for consumer, and **`KafkaContainer`/`ConfluentKafkaContainer`** matching the project's Testcontainers versions. Spring TestContext and dynamic properties route producers, consumers, and migrations to their respective databases.

Do not spin up Kafka in tests checking only guarded SQL updates. However, **when making claims about consumer idempotency**, run a real broker/consumer; a JUnit unit test on a deserializer is not enough.

## 20. Other Resources: File Uploads, Caches, HTTP, and Leases

### 20.1. Two Uploads Sharing One Object Key

A file API might see two concurrent tasks using the same `uploadId`:

~~~text
Task A: PUT object bytes-A
Task B: PUT object bytes-B
Task A: DB status READY, checksum-A
Task B: DB status READY, checksum-B or rejected
~~~

If overwrites are allowed, the DB may record `checksum-A` while object storage holds `bytes-B`. Per-task HTTP 201 does not prove the final content matches. Require:

- Idempotent/unique upload session keys and appropriate **attempt/generation** guards.
- Blocking two writers from overwriting the same business operation key.
- Cross-checking **DB metadata + real GET bytes + SHA-256**.
- Cleanup distinguishing `READY` from failed/incomplete operations.
- Reconciliation for **late PUTs** arriving after cleanup/deletion.

An upload marked `ABORTED` in the DB whose in-flight PUT arrives late leaves an orphan. PostgreSQL lease fencing **does not automatically cancel** an already-started network `PutObject`. You need inventory/lifecycle reconciliation rather than assuming “DELETE ACK means the object can never reappear”.

### 20.2. Redis Cache Is Not Necessarily the Source of Truth

Two tasks invalidating/updating a cache concurrently can cause stale reads even when PostgreSQL stock is valid. When Redis is purely a cache:

- Authoritative business invariants live in PostgreSQL.
- The cache may be transiently stale per consistency contract.
- After an invalidation/refresh checkpoint, the cache must reflect the proper version.
- Never interpret a cache read timeout as “the key definitely does not exist”.

If Redis acts as a distributed lock or rate limiter, correctness must cover **TTL, lease extensions, fencing, idempotency, and failure policies**. An expired Redis lock does not mean the old worker stopped and can no longer write to the DB.

### 20.3. Two HTTP Charges and Unknown Outcomes

Suppose two tasks share a `paymentId` and the caller times out after the payment gateway committed. Both client-observed outcomes may be `TIMEOUT`, while the provider DB holds **one charge** via idempotency. Evidence must include:

| Layer | What to Collect |
|---|---|
| Each HTTP attempt | `requestId`/`paymentId`, status or transport failure, duration |
| Provider side effects | Charge rows per `paymentId`, amount/tenant |
| Local operation state | `PENDING`/`CONFIRMED`/`UNKNOWN`/`DECLINED` |
| Reconciliation | Status lookup ran and transitioned state accurately |
| Final invariant | No double charge; total money matches business intent |

**Never** classify `SocketTimeoutException` as `PAYMENT_DECLINED`. If the remote committed and the response dropped, the outcome is **UNKNOWN from the caller's perspective** until queried/reconciled.

### 20.4. Worker Queues and Lease Ownership

In multi-worker job queues, each task should log:

~~~text
jobId
workerId
leaseGeneration
startedAt
outcome=COMPLETED/RETRIED/REJECTED/FAILED
finalSideEffectId
~~~

Final invariants can state **each job produces one terminal business effect**, regardless of execution attempts. Use conditional updates checking owner+generation, dedup keys for external effects, and conditional lease reclaims. Never conflate **attempt count** with **unique processed job count**.

### 20.5. “Final” Depends on the Workflow Boundary

| Workflow | When Can a Meaningful Final Snapshot Be Taken? |
|---|---|
| Synchronous JDBC command | After all Futures complete / transactions end |
| HTTP API with background task | After task/operation terminal state or checkpoint |
| Transactional outbox → Kafka | Source DB right after commit; consumer projection after progress signal |
| Redis cache update | After invalidation/refresh policy reaches defined state |
| Multipart file upload | After Complete/Abort and cleanup/reconciliation per contract |
| Saga/payment | After terminal state or explicit UNKNOWN/in-flight recorded—never force “done” |

A common testing mistake is taking **return values at boundary A** and asserting final invariants at **boundary B** before B has had time to catch up per contract.

## 21. Test Matrix: Every Failure Scenario Needs Two Verification Layers

### 21.1. Design Table Before Writing More Code

| Scenario | Per-Task Outcomes | Final DB/System Invariant | What Must Not Be Inferred |
|---|---|---|---|
| 8 distinct IDs, stock=3, qty=1 | 3 COMMITTED, 5 BUSINESS_REJECTED | 3 rows, stock=0, sum qty=3 | Do not guess which task wins |
| 8 distinct IDs, stock=0 | 8 BUSINESS_REJECTED | 0 rows, stock=0 | Do not treat 409 as infra failure |
| 8 calls same ID/payload | 1 COMMITTED, 7 REPLAY | 1 row, stock=2 | Do not count 8 HTTP successes as 8 ops |
| Same ID, different payload | 1 COMMITTED, 1 CONFLICT | 1 row, no second decrement | Do not overwrite old receipt |
| 2 requests competing for 1 unit | 1 COMMITTED, 1 REJECTED | 1 row, stock=0 | Do not assert A always wins |
| Invalid input | N clearly invalid/rejected | No rows, no stock writes | Do not call dependencies unless policy requires |
| JDBC pool exhausted | Some tasks CAPACITY/UNEXPECTED | No partial commits from new errors | Do not turn pool timeout into out-of-stock |
| Database lock timeout | Specific concurrency failure | Commit/rollback per transaction | Do not fake zero updates when SQL didn't succeed |
| Serialization failure | Retryable error per policy | Invariant after attempts/retries | Do not treat aborted tx as business 409 |
| Future timeout/cancel | TIMED_OUT/CANCELLED | Cannot declare final if writers still run | Do not treat interrupt as rollback |
| Lost response after DB commit | Client TIMEOUT, server COMMITTED | One reservation, replays old receipt | Do not mint new `requestId` |
| Outbox publish retry | Source COMMITTED, publisher retries | One durable event intent, consumer dedup | Do not assert Kafka topic holds only one record |
| Kafka consumer lag | API COMMITTED, consumer PENDING | Projection matches expected IDs after checkpoint | Do not assert projection immediately |
| Late upload PUT after DELETE | API may FAIL/TIMEOUT | Orphan object needs reconciliation | Do not assume DELETE ACK cleans forever |
| Tenant isolation | Every task bound to tenant | Conservation and rows per tenant/SKU | Do not assert only global DB totals |

### 21.2. Assertion Design for Failed Tasks

When a task returns `UNEXPECTED_FAILURE`, preserve:

~~~text
requestId
operationId / tenant / sku (test-safe)
exception class
root cause (internal only)
elapsed time
transaction/commit outcome (if verifiable)
thread/worker info per log scope
~~~

Never dump full stack traces into a String and keep asserting `stock=0`; **fail the test with a message naming `requestId` and cause**. Every Future's outcome must appear in the report, including mid-list tasks that timed out.

### 21.3. Define “Expected” Outcomes According to the Failure Policy

For example, if the service transparently retries serialization errors up to twice, the per-task contract might read:

~~~text
One business command:
  attempt 1: serialization failure
  attempt 2: serialization failure
  attempt 3: COMMITTED

User-visible outcome: COMMITTED
Attempt count: 3
Business operation count: 1
~~~

Counting three attempts as three operations is wrong; conversely, hiding all attempts masks contention. Tests can collect **one final result per command** alongside a list of **attempt-level diagnostics**.

Errors like deadlocks can auto-retry if policy permits, yet **never retry raw JDBC transactions containing external-to-DB side effects** without idempotency or compensation.

## 22. Anti-Patterns Causing False Passes or Flaky Parallel Tests

### 22.1. Ignoring Future Exceptions

~~~java
for (int i = 0; i < 8; i++) {
    executor.submit(() -> operation());
}
executor.shutdown();
assertEquals(0, availableStock());
~~~

Wrong because it neither waits for tasks nor calls `Future.get`. Any SQL error hides inside the Future unseen by the main thread.

### 22.2. Using `Thread.sleep` Instead of Barriers

~~~java
startTasks();
Thread.sleep(150);
assertEquals(3, storedRows().size());
~~~

Wrong because **150 ms proves neither that all tasks started, finished, committed, nor were processed by consumers**. Passes on a fast laptop, fails on slow CI. Use `Future.get`/`awaitTermination` for sync work; progress/terminal states and polling deadlines for async work.

### 22.3. Using an Unsynchronized Shared `ArrayList`

~~~java
List<AttemptResult> shared = new ArrayList<>();
for (UUID id : ids) {
    executor.submit(() -> {
        shared.add(observeReservation(id, 1));
    });
}
~~~

`ArrayList` is not thread-safe; concurrent appends drop elements, corrupt structure, or yield stale visibility. This lesson **returns each task's `AttemptResult` via `Future` so the main thread appends safely** without synchronization. If a concurrent collector is truly required, use `ConcurrentLinkedQueue` or an appropriate concurrent structure while still awaiting all tasks before reading.

### 22.4. Mechanically Equating 201 Responses with DB Row Counts

With idempotent replays, multiple requests can return successes/receipts while creating only **one row**. Know the contract for 200/201 and distinguish **newly committed** from **replayed results**.

### 22.5. Catching All Exceptions and Reporting Business Rejection

~~~java
try {
    service.reserve(...);
    return "SUCCESS";
} catch (Exception any) {
    return "OUT_OF_STOCK";
}
~~~

Wrong because connection timeouts, SQL bugs, and `NullPointerException`s get counted as out-of-stock. A test could hit 3/5 by sheer coincidence while **ignoring an outage**. Catch only defined business exceptions; classify everything else as **`UNEXPECTED_FAILURE`** failing the test.

### 22.6. Asserting Inside Workers Without Propagating to JUnit

~~~java
executor.submit(() -> {
    assertEquals(201, sendRequest().status());
});
// JUnit method finishes, Future never awaited.
~~~

An `AssertionError` thrown in a worker stays inside the Future. The test harness must call `get` and propagate/collect errors onto the main JUnit thread. Using **`assertAll`** on the main thread after collecting all results yields cleaner diagnostics.

### 22.7. Annotating the Test `@Transactional` Expecting It to Cover Workers

Test-managed transactions bind to the test thread. Tasks in `ExecutorService` or HTTP handlers on server threads do not join that transaction; uncommitted seeds remain invisible. End-of-test rollback also does not undo worker-thread commits. Use committed fixtures and explicit cleanup.

### 22.8. Counting Rows Across the Entire Database

~~~sql
SELECT count(*) FROM reservations;
~~~

If tests A and B run concurrently on the same PostgreSQL instance, B's rows skew A's count. Filter queries by **tenant/testRunId/SKU/requestIds**. Never use global database `TRUNCATE` in teardown while parallel tests own fixtures.

### 22.9. Raising Worker Counts Indefinitely to “Test Harder”

With N=1000 on a 2-vCPU CI box, the test mostly exercises **thread scheduling, connection acquisition, and CI quotas**, rather than the guarded UPDATE race. Separate small barriered **concurrency correctness suites** from **load/saturation suites** with capacity targets and dedicated infrastructure.

### 22.10. Inspecting Final State Without Verifying Progress

With Kafka/outbox, observing projection count=3 does not prove the worker processed three new events if leftover fixtures could explain it. Require:

- Isolated test namespaces.
- Freshly generated IDs.
- Consumer progress/offsets/checkpoints.
- Cross-checks between expected event IDs and projection IDs.
- Duplicate/replay tests if idempotency is contracted.

### 22.11. Checking Task Completion Instead of Actual Success

~~~java
assertTrue(future.isDone());
~~~

Only proves the Future completed or cancelled—not its outcome. Call **`get()`** (or `CompletionStage` `handle`/`whenComplete` with evidence), then classify business outcomes vs unexpected failures.

### 22.12. Reusing Old Fixtures After a Timed-Out Run

When a batch times out before workers stop, deleting fixtures or reusing the same tenant/SKU in another test causes cross-contamination. Enforce **ownership**, terminal worker signals, and safe cleanup. If shutdown cannot be guaranteed, fail/mark the suite inconclusive and tear down/isolate the entire test resource rather than pretending state is clean.

## 23. Observing Per-Task Outcomes for CI Diagnostics

### 23.1. Printing a Compact Yet Complete Diagnostic Table

Example batch report:

~~~text
TestRun=reservation-concurrency-12
tenant=tenant-it-...
sku=sku-it-...
initialStock=3
submitted=8
readyAtBarrier=8
finished=8

requestId  outcome            elapsedMs  reservationId  cause
K1         COMMITTED          64         R1             -
K2         BUSINESS_REJECTED  72         -              StockUnavailable
K3         BUSINESS_REJECTED  76         -              StockUnavailable
K4         COMMITTED          61         R4             -
K5         BUSINESS_REJECTED  74         -              StockUnavailable
K6         COMMITTED          66         R6             -
K7         BUSINESS_REJECTED  80         -              StockUnavailable
K8         BUSINESS_REJECTED  82         -              StockUnavailable

DB available=0
DB reservationCount=3
DB reservedQty=3
successfulIds={K1,K4,K6}
persistedIds={K1,K4,K6}
~~~

On failure, print **all N results** for small batches rather than stopping at the first error. For thousands of tasks in load tests, summarize statistics alongside **sample correlation IDs** so JUnit reports don't bloat.

### 23.2. Which Metrics Distinguish Liveness from Resource Saturation?

| Metric | Helps Identify |
|---|---|
| `tasks_submitted` / `tasks_started` / `tasks_completed` | Are tasks stuck in queue, unstarted, or lost? |
| `task_outcome_total{outcome}` | Business success/rejection vs infrastructure failure |
| `task_duration_seconds` | Latency distributions, slow operations |
| `executor_active` / `queue_size` / `rejected_total` | Thread pool starvation/capacity |
| `hikaricp_active` / `pending` / `idle` | JDBC pool saturation |
| `database_lock_wait_seconds` | Lock contention, prolonged transactions |
| `transactions_committed` / `rolled_back` | DB outcomes vs business receipts |
| `idempotency_replays_total` | Operations invoked multiple times |
| `outbox_pending` / `consumer_lag` | Async workflows awaiting checkpoints |
| `retry_attempts_total{cause}` | Retry storms / concurrency retry amplification |
| `orphaned_operations_total` | Operations stuck `UNKNOWN`, awaiting reconciliation |

Metrics can carry **low-cardinality** tags like outcome, dependency, and route; never put raw UUIDs/`tenantId`s in Prometheus labels. Keep IDs inside access-controlled structured logs/traces.

### 23.3. Security Hygiene in Test Reports

Never print full JWTs, database passwords, raw HTTP `Authorization` headers, customer PII, file contents, or payment details in assertion errors. Use **synthetic `requestId`s** and **test tenants**; if running in staging with real data, enforce redaction and retention rules. Never enable logging all SQL parameters when chasing races if parameters can hold secrets.

### 23.4. A Log Saying Only DONE Is Insufficient

~~~text
worker=pool-4-thread-1 done
worker=pool-4-thread-2 done
~~~

DONE could mean the worker exited via exception or business rejection. Log structured outcomes linked to **`requestId`** and **`transaction/receipt ID`**. On timeouts, record the observed outcome and how to query authoritative state instead of a vague “failed”.

### 23.5. Using Exception Causes to Investigate the Right Layer

If a task records:

~~~text
outcome=UNEXPECTED_FAILURE
cause=CannotGetJdbcConnectionException
~~~

investigate **pool/database availability**, rather than changing expected rejections from 5 to 6. If a unique conflict comes from two requests with the same ID, it may be a **replay** if payloads match, or an **idempotency conflict** if they differ. Identical result counts with different causes require different verdicts.

### 23.6. Tracing by Request/Operation ID Across Components

One business intent can span:

~~~text
requestId=K
  → API HTTP attempt A, status=201
  → ReservationService transaction commit R
  → Outbox event E
  → Kafka records E (possibly multiple copies)
  → Consumer inbox (consumerName, E)
  → Projection reservation R
~~~

In concurrency tests, these IDs expose **Task X receiving Task Y's receipt**, outbox events mismatching reservations, or consumers applying updates to the wrong tenant. Checking only aggregate counts at every layer misses cross-mapping bugs.

### 23.7. Recording Seeds/Execution Schedules on Failure

When stress tests use randomized inputs:

- Log **random seed**, N tasks, initial stock, requested quantities, and test-safe unique IDs.
- Log runtime/config: JDBC pool size, isolation, PostgreSQL image/version, worker count.
- Log each task's outcome and committed row IDs.
- Record reached checkpoints/barriers, not timestamps alone.
- Never regenerate a fresh random seed when reproducing and claim the bug vanished.

When a random race proves hard to reproduce, convert it into a **controlled interleaving test** as in Section 14.

## 24. CI: Concurrency Test Stability Is Part of Quality

### 24.1. Separating Correctness, Integration, and Load Tests

| Test Group | Purpose | Suggested Resources |
|---|---|---|
| **Unit/domain** | Input validation, outcome classification, conservation helpers | Minimal; no containers |
| **PostgreSQL integration** | Uniqueness, transactions, concurrent UPDATEs, lock behavior | Testcontainers, 2–16 controlled tasks |
| **HTTP integration** | Per-request status/body/security + DB invariants | MockMvc or `RANDOM_PORT` per target layer |
| **Messaging integration** | Outbox/consumer IDs, replays, eventual projections | PostgreSQL + Kafka Testcontainers |
| **Resource saturation** | Hikari/HTTP pools, bulkheads/queue rejections | Dedicated pool config, isolated from other suites |
| **Stress/load** | Throughput, fairness, latency percentiles | Dedicated runner/infra, measurements over hard timing asserts |

**Avoid running N=1000 on every commit** when the goal is proving guarded SQL works. A small deterministic suite outperforms cranking thread counts without logs or deadlines.

### 24.2. Testcontainers and Container Images

CI requires:

- Container runtime permitted with sufficient CPU/RAM.
- PostgreSQL image pinned to a version matching migrations and drivers.
- Dynamic mapped ports, never hardcoded host ports.
- Fixture isolation per `tenant`/`testRunId`.
- Real Flyway/Liquibase migrations executed.
- Owned row cleanup and waiting for workers to stop before container teardown.
- Zero production databases, Kafka topics, or credentials.

If no Docker runtime is available, **never mock PostgreSQL and report integration concurrency as PASS**. Mark the suite skipped due to environment, clearly distinguishing **NOT RUN** from **PASS**.

### 24.3. Gradle/JUnit Test Tasks

Example layout:

~~~text
src/test/java/
  ReservationDomainTest.java
  ReservationOutcomeClassifierTest.java

src/integrationTest/java/
  ReservationConcurrencyIT.java
  ReservationApiConcurrencyIT.java
  ReservationOutboxConcurrencyIT.java

src/main/resources/db/migration/
  V1__inventory_and_reservations.sql
~~~

Illustrative command:

~~~bash
./gradlew test integrationTest
~~~

**`integrationTest` is not built into every Gradle project**: configure the JVM Test Suite plugin or custom source set/task, or use your build's existing test task. Never enable `ignoreFailures` to hide failures inside worker Futures.

### 24.4. JUnit Parallel Execution and Fixture Ownership

JUnit Jupiter can execute methods/classes in parallel when enabled. Because this lesson's batch runner already creates worker threads, running **multiple JUnit methods** concurrently can cause:

- Total threads/connections exceeding expectations.
- Tests sharing static fixtures, circuit breaker states, or MockWebServer modes interfering with each other.
- Class containers stopping while another class's context stays cached.
- Truncating shared tables wiping another test's data.

Solutions: use **dedicated namespaces**, disable parallelism on tests manipulating shared dependency modes, or cap integration forks. Never treat disabling all parallelism as a permanent substitute for data isolation.

### 24.5. Repeated Runs Are Valuable When Failure Evidence Is Captured

A subtle race might appear only 1 in 1,000 times. When running iterations:

~~~text
For each iteration:
  generate fresh tenant/SKU/requestIds
  seed/commit database state
  barrier-release concurrent batch
  collect all futures and verify termination
  assert per-task outcomes + DB invariants
  clean up owned fixtures
  record iteration number + random seed
~~~

Never reuse stock from a previous iteration expecting stock=3, and never ignore an exception in one round to report only the last round's result. When an iteration fails, capture its diagnostics to build a controlled reproduction.

### 24.6. Do Not Put Hard Performance Thresholds Inside Correctness Tests

Assertions like “8 calls must finish under 100 ms” break easily on CI CPU contention, cold classloading, PostgreSQL autovacuum, and container startup. Use **timeouts just tight enough to catch hangs** in correctness suites, and measure p50/p95/p99/throughput in performance suites on representative infrastructure.

If a timeout is **part of the business contract** (e.g., a 2-second API deadline), test that deadline per contract, while avoiding assuming every missed deadline stems from a business logic race.

## 25. Practice Exercises

### Exercise A — Distinguishing Per-Task Outcomes and Final State

Given `stock=3` and eight requests with distinct IDs, each `quantity=1`.

~~~gherkin
Given inventory_stock.available = 3
And there are no reservation rows for this tenant
When 8 distinct reservation commands run concurrently
Then exactly 3 commands are newly COMMITTED
And exactly 5 commands are BUSINESS_REJECTED
And no command is TIMED_OUT or UNEXPECTED_FAILURE
And inventory_stock.available = 0
And totalReservedQuantity = 3
And committedRequestIds = persistedRequestIds
~~~

**Requirements:** Write a JUnit test with PostgreSQL Testcontainers, a barrier, and all eight Future results collected without asserting a specific UUID wins. Describe at least three bugs missed if the test checked only `available=0`.

**Passing criteria:** Zero tasks “vanish” from the outcome list; every committed `requestId` matches its exact `reservationId` and `quantity`.

### Exercise B — Future Finished Yet Did Not Succeed

Given five tasks:

~~~text
T1 COMMITTED
T2 BUSINESS_REJECTED
T3 SQLException
T4 RuntimeException
T5 CANCELLED
~~~

A developer checks only `Future.isDone()==true` for all five and marks the test PASS.

Write an outcome aggregator that:

1. Uses `Future.get` with a deadline.
2. Catches `ExecutionException` and preserves root causes.
3. Distinguishes `CancellationException` and `TimeoutException`.
4. Fails the test because T3/T4/T5 violate the contract.
5. Prints a `requestId`/outcome/cause table.
6. Avoids deleting fixtures before confirming workers stopped.

**Passing criteria:** No `catch Exception` swallowing errors, and cancellations/timeouts are never labeled business rejections.

### Exercise C — Controlled Reproduction of a Lost Update

Given `stock=1`. Two threads both read `available=1`, then each UPDATEs `available` to `0` using its precomputed value.

Tasks:

- Use **`CountDownLatch bothRead`** so both finish reading before writing.
- Collect per-thread results: both may return true.
- Assert final stock is 0 while success count equals 2 → exposing the oversell.
- Replace the code with a guarded `UPDATE ... WHERE available>=1`.
- Re-run to assert one success and one business rejection.
- Explain why separate `SELECT` then `UPDATE` fails, and why `CHECK available>=0` does not block lost updates.

**Passing criteria:** Bug caught via per-task + invariants, not by raising `Thread.sleep` or randomly adding threads.

### Exercise D — Idempotent Replay Is Not a New Commit

Given `stock=3`. Eight requests share the same tenant, `requestId`, and `quantity=1`.

Tasks:

1. Return one unique receipt with a stable `reservationId`.
2. Verify exactly one transaction created a new reservation.
3. Classify the remaining seven calls as `IDEMPOTENT_REPLAY`.
4. Assert DB has one row and stock equals 2.
5. Resend the same `requestId` with `quantity=2`, asserting conflict and no extra stock deduction.
6. List payload fields beyond `quantity` that must enter the fingerprint in a real system.

**Passing criteria:** Never equate “8 successes → 8 rows”. Distinguish HTTP success, new business operation, and attempt count.

### Exercise E — JDBC Connection Pool Exhaustion

Configure a test-only Hikari pool with two connections. Two tasks hold connections while a third attempts to acquire one and times out.

Tasks:

- Isolate the tiny pool config from the shared integration suite.
- Use latches to guarantee both connections are held before starting the third task.
- Record **`CAPACITY_TIMEOUT`/`UNEXPECTED_FAILURE`**, never changing it to `STOCK_NOT_AVAILABLE`.
- Verify zero partial reservation rows from the incomplete operation.
- In `finally`, release connections and await task termination.
- Read Hikari active/pending metrics to prove pool saturation.

**Passing criteria:** Test verifies resource capacity accurately without breaking connectivity for other tests.

### Exercise F — Timeout After DB Commit

An HTTP request with `requestId=K` committed its reservation, yet the client suffered a connection reset before receiving the response.

Design:

~~~text
Client attempt #1:
  observed=TIMEOUT
  DB state: reservation K committed

Client attempt #2 (same key/payload):
  observed=SUCCESS/REPLAY
  DB state: still exactly one reservation K
~~~

Requires a full **`RANDOM_PORT`** HTTP server and a fault proxy/hook on the response path (never use MockMvc to fake TCP resets). Cross-check client-observed outcome and committed DB outcome separately. Explain why generating a fresh `requestId` on retry risks deducting stock twice.

### Exercise G — Lock Contention

Task A holds a PostgreSQL row lock in an uncommitted transaction; Task B attempts to UPDATE the same row and hits lock timeout.

Tasks:

- Position Task B right at the wait point using two independent transactions.
- Never place a barrier where Task B arrives only after acquiring the lock.
- Observe PostgreSQL lock wait and timeout.
- Classify B's outcome as a **concurrency/infrastructure failure**, not a business rejection.
- Roll back/commit A in `finally` and guarantee zero connection leaks.
- Re-read stock/reservations scoped by tenant/SKU.

**Passing criteria:** Never let both tasks return success when only one unit exists.

### Exercise H — Two Tenants Sharing an SKU

Given:

~~~text
Tenant A / SKU-1 / initial 2
Tenant B / SKU-1 / initial 5
Tenant A sends 4 reservation commands
Tenant B sends 4 reservation commands
~~~

Run all eight requests concurrently through the tenant-authenticated API. Goals:

- A gets 2 COMMITTED, 2 BUSINESS_REJECTED; `available A=0`.
- B gets 4 COMMITTED, 0 BUSINESS_REJECTED; `available B=1`.
- Each tenant holds strictly its own rows and `requestId`s.
- Zero SQL UPDATEs or SELECTs missing tenant scope.
- Never sum A+B reserved quantities in place of per-tenant invariants.

**Passing criteria:** Isolate tenant data via DB keys and assertions, not merely swapping untrusted HTTP tenant headers.

### Exercise I — Slow Kafka Consumer

Three reservations committed and the outbox has three unique events; the Kafka consumer has processed only one event when API tasks finish.

Tasks:

1. Assert source DB and outbox right after transactions finish.
2. Never assert projection equals 3 immediately under an eventual consistency contract.
3. Wait for consumer progress/checkpoint with bounded polling.
4. Cross-check the set of `reservationId`s in projections against committed receipts.
5. Resend the same `eventId`, asserting inbox dedup and zero duplicate side effects.
6. Explain why Kafka record counts can exceed unique business operations.

**Passing criteria:** Never use short `Thread.sleep`s to assert whether a consumer has or hasn't processed events.

### Exercise J — Interrupted Upload and Orphaned Object

Two tasks share an `uploadId`; one times out after storage accepted `PutObject`. Cleanup deletes the object, yet the stale PUT completes late and the object reappears.

Tasks:

- Distinguish **client-observed timeout** from **object-store committed bytes**.
- Prevent two concurrent writers from overwriting the same object key unless contracted.
- Apply proper generation/lease/idempotency sessions.
- Assert DB `READY`/`ABORTED` state and real storage bytes/checksums.
- Design reconciliation for `ABORTED` rows with late PUTs.
- State the limitations of a single `DeleteObject` ACK.

### Exercise K — Reproducible Stress Test

Run multiple rounds, each with:

~~~text
randomSeed = fixed or logged
initialStock = random 0..10
numberOfCommands = random 1..16
quantity = 1 per distinct command
~~~

For every round with **zero unexpected failures/timeouts**, expect:

\[
committed=\min(initialStock,numberOfCommands)
\]

\[
rejected=numberOfCommands-committed
\]

\[
available=initialStock-committed
\]

Log seeds, per-task outcomes, row counts, and versions. Clean up fixtures before the next round rather than overwriting prior data. When any round fails, save data to build a separate controlled interleaving test.

### Exercise L — Reviewing a False-PASS Test

Code under review:

~~~java
@Test
void passesButMayBeWrong() throws Exception {
    for (int i = 0; i < 8; i++) {
        pool.submit(() -> api.reserve(...));
    }
    Thread.sleep(200);
    assertTrue(stock() >= 0);
}
~~~

Identify **all** flaws:

- Does not await start/finish.
- Ignores Future exceptions.
- No `requestId` for correlation.
- Sleep is not synchronization.
- Does not count committed vs rejected.
- Does not verify reservation rows or total quantity.
- Does not compare winning IDs against persisted IDs.
- Does not guarantee shutdown/cleanup.
- Might be testing Hikari pool exhaustion instead of a race.
- Lacks fixture namespaces or tenant isolation.

**Passing criteria:** Rewrite with barriers, outcome collector, deadlines, executor termination, per-task classification, and DB invariants—never merely bumping sleep from 200 to 2000 ms.

## 26. Review Checklist: Per-Task Outcomes and Final Invariants

### 26.1. Defining Requirements Before Concurrent Runs

- [ ] A **list of task/`requestId`s** exists, either distinct or intentionally shared for idempotency testing.
- [ ] Every task has an explicit tenant, SKU/resource key, quantity, and identity.
- [ ] Contract table distinguishes **`COMMITTED`**, **`BUSINESS_REJECTED`**, **`IDEMPOTENT_REPLAY`**, **`UNEXPECTED_FAILURE`**, **`TIMED_OUT`**, and **`CANCELLED`**.
- [ ] Expected success/rejection counts derive from initial business state, not scheduling guesses.
- [ ] Never assert task A wins unless FIFO is contracted.
- [ ] Tests distinguish new business operations from HTTP attempts and retries.
- [ ] Source of truth and downstream checkpoint systems are defined.

### 26.2. Collecting All Outcomes

- [ ] Every `submit` returns a `Future`/`CompletionStage` that is **retained and tracked**.
- [ ] Worker exceptions are never dropped; `Future.get`/`handle` surfaces them to the test thread.
- [ ] Every result includes **`requestId`**, for both successes and failures.
- [ ] Safe duration/diagnostic causes are recorded for failure triage.
- [ ] Never catch broad `Exception` and convert to expected business rejection.
- [ ] Never rely solely on `Future.isDone`; outcomes may be exceptions or cancellations.
- [ ] A **start barrier** confirms how many workers reached the starting line.
- [ ] Barriers never expect N tasks on an executor with fewer than N workers.
- [ ] **Overall deadlines** and finite timeouts guard Futures—no infinite waits.
- [ ] Timeouts/cancellations record **uncertain outcomes**, never assuming rollback.
- [ ] A policy exists when workers fail to stop; never assert final state as settled.
- [ ] Workers never append concurrently to an unsynchronized shared `ArrayList`.
- [ ] Collected outcomes omit zero submitted tasks.

### 26.3. Database Invariants and Cross-Checks

- [ ] Real PostgreSQL schema/test migrations create proper unique keys and CHECK constraints.
- [ ] Guarded SQL UPDATEs keep stock non-negative and prevent lost updates.
- [ ] Reservation inserts and stock updates share the **same local DB transaction**.
- [ ] Transaction rollbacks leave zero orphaned reservation rows.
- [ ] Per-task outcomes contain no hidden DB/transport failures.
- [ ] Readbacks check **final stock, reservation rows, summed quantities, and version** per test tenant/SKU.
- [ ] Conservation equations include other operations (restock/cancel) when present.
- [ ] Set of **successful `requestId`s** equals the set of **persisted `requestId`s**.
- [ ] Each success's `reservationId`/quantity matches its matching DB row.
- [ ] Zero rows exist for `BUSINESS_REJECTED` tasks when rejection writes no reservation.
- [ ] With repeated `requestId`s, exactly one new commit occurs and replays do not decrement again.
- [ ] Same `requestId` with a different payload conflicts without overwriting the old receipt.
- [ ] Never substitute global DB counts or cross-SKU/tenant totals for per-key assertions.
- [ ] Uniqueness/idempotency enforced at the DB, not merely local `synchronized`.

### 26.4. Concurrency/Transaction/Resource Correctness

- [ ] JUnit test threads do not wrap worker transactions in `@Transactional`.
- [ ] Fixtures commit before thread/HTTP workers begin.
- [ ] Services run through real Spring proxies without self-invocation bypassing `@Transactional`.
- [ ] Controlled interleavings do not self-deadlock by putting barriers after locks.
- [ ] Last-stock contention or negative lost-update demonstrations exist where helpful.
- [ ] Lock/serialization/pool errors never map to `STOCK_NOT_AVAILABLE`.
- [ ] Executor shutdown/termination and connection/permit releases run in `finally`.
- [ ] Cleanup never runs while workers can still insert/commit into fixtures.
- [ ] Timeouts and resource budgets suit CI without hardcoding 100 ms SLAs everywhere.
- [ ] Concurrency correctness tests are separated from load/pool saturation tests.
- [ ] Passing sequential tests is never equated with interleaving safety.

### 26.5. HTTP, Messaging, and External-to-DB Side Effects

- [ ] In HTTP tests, every response records status, `errorCode`, `requestId`, and receipt ID.
- [ ] Business HTTP 409 is kept distinct from dependency/transport HTTP 503/504.
- [ ] Every HTTP success/rejection cross-checks against DB state.
- [ ] MockMvc is recognized as mock ingress; real socket tests use `RANDOM_PORT`/proxies where needed.
- [ ] `spring-security-test`'s `jwt()` is never mistaken for verifying real JWT signatures.
- [ ] When using an outbox, source reservations and event intents commit together locally.
- [ ] When using Kafka, tests wait for **consumer progress/checkpoints** instead of sleeping and guessing.
- [ ] Kafka unique `eventId`s and consumer inbox/dedup are tested for retries/redelivery.
- [ ] Under at-least-once semantics, tests do not demand Kafka record count equal unique business intents.
- [ ] On HTTP/payment timeouts post-request, client outcomes stay separate from server committed outcomes.
- [ ] For file uploads or distributed leases, DB fencing is not assumed to cancel external PUTs/DELETEs.
- [ ] Reconciliation or terminal-operation lookups handle unknown outcomes.

### 26.6. CI, Fixture Isolation, and Reporting

- [ ] Every test creates dedicated tenants/SKUs/`requestId`s and cleans up by ownership.
- [ ] Never `TRUNCATE` shared tables while test classes run in parallel.
- [ ] Spring TestContext cache and Testcontainers lifecycles never leave DataSources pointing at stopped containers.
- [ ] Gradle/JUnit tasks are verified to actually execute integration tests.
- [ ] CI runners have Docker/container runtimes; never mark suites PASS when unexecuted.
- [ ] Logs/assertion reports list all outcomes for small batches plus root failure types.
- [ ] Random seeds/iterations are logged for reproducibility.
- [ ] Never print secrets, JWTs, payment details, or PII in JUnit reports.
- [ ] When a task times out/throws, tests FAIL for the right reason instead of loosening assertions to hide bugs.
- [ ] Passing reports accurately describe the **verified real path** (service → JDBC → PostgreSQL, or API → DB → Kafka/consumer) without claiming all races are proven impossible.

**Takeaway:** A proper concurrency test never asks solely **“how much is left in the database?”**—it simultaneously asks **“what did each task return, were any exceptions hidden, has all work truly stopped, and do all those outcomes match what committed?”**. With **JUnit, Spring TestContext, and PostgreSQL Testcontainers**, combine **timed barriers, Future outcome collectors, unique/idempotency constraints, transactions + guarded UPDATEs, and `requestId`-scoped readbacks** to verify both **per-task behavior** and **final invariants**. Across Kafka, HTTP, caches, or object storage, pin down **commit boundaries, unknown outcomes, and asynchronous checkpoints** before declaring final state. Keep fixtures isolated and report evidence scope accurately so CI stays reliable.
