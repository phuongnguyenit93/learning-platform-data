# Detecting Deadlocks, Resource Wait Timeouts, and Leaks

## Learning Objectives

An ordering API works fine on single requests, yet when two customers edit the same order, request A locks the `orders` row and waits on `inventory`, while request B locks `inventory` and waits on `orders`. PostgreSQL detects the deadlock and aborts one transaction. Another failure looks similar: no wait cycle exists, yet the JDBC pool holds only four connections while each request keeps a connection open waiting 20 seconds for a partner HTTP call; the fifth request times out borrowing a connection. In a third scenario, whenever a parser throws an exception, a response stream stays unclosed; a few dozen failures later, the HTTP client runs out of available connections.

All three incidents make the application “hang or time out”, yet their **causes, detection methods, and fixes differ**. If an integration test merely asserts HTTP `500`, `503`, or an exception class, we have proven neither recovery capability nor resource integrity.

The lesson **Detecting Deadlocks, Resource Wait Timeouts, and Leaks** belongs to the **Concurrency and Resources** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Module scope: designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies using JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI runs.

After this lesson, you will be able to:

1. Distinguish **true deadlocks**, **lock contention**, **starvation**, **timeouts**, **pool exhaustion**, **livelocks**, and **connection/resource leaks**.
2. Draw a wait-for graph and locate wait cycles across Java locks, PostgreSQL row locks, or executor/future dependency chains.
3. Build **controlled** concurrent reproductions using `CountDownLatch`, `CyclicBarrier`, `Future`, `Clock`, and bounded waits instead of hoping a race occurs.
4. Run PostgreSQL Testcontainers to test `40P01` deadlocks, `55P03` lock timeouts, and `57014` statement timeouts while distinguishing Hikari connection borrow errors.
5. Read `ThreadMXBean`, thread dumps, HikariCP MXBean, `pg_stat_activity`, and `pg_locks` as complementary sources of evidence.
6. Verify error paths execute **rollbacks, connection releases, stream closes, and executor drains** without producing double effects after retries.
7. Design tests for deadlock prevention, lock ordering bounds, multi-layer timeouts, and owner-scoped resource cleanup.
8. Isolate test threads, databases, brokers, HTTP stubs, and background workers so tests run repeatably in CI.

## 1. From Symptoms to Bottleneck Mechanisms

Never treat a long wait time as proof of a deadlock. First ask: **which thread/transaction owns which resource, and who is it waiting on?**

| Phenomenon | Mechanism | Mandatory Wait Cycle? | Signs |
| --- | --- | --- | --- |
| **Deadlock** | Multiple participants hold resources and wait in a cycle on each other | Yes | Java deadlock dump; PostgreSQL `40P01` |
| **Lock contention** | One request waits for a lock held by another | No | Wait event = Lock; finishes when owner releases |
| **Lock timeout** | Waiting for a lock exceeds limit | No | PostgreSQL `55P03` when `lock_timeout` expires |
| **Statement timeout** | SQL statement executes/waits past limit | No | PostgreSQL `57014` from `statement_timeout` |
| **Pool exhaustion** | No free connection available to grant | No | High Hikari active/max, waiting climbs, borrow timeout |
| **Resource leak** | Borrowed resource not returned on a branch | No | Borrowed/leased grows after each failure |
| **Starvation** | Valid work continually denied CPU/threads/locks | Not necessarily | Queue backlog, unfair priority/scheduling |
| **Thread-pool starvation deadlock** | Task A waits for Future B, while B sits queued in the same exhausted pool | Task dependency cycle, not necessarily in monitor graph | Futures never finish, WAITING thread dump |
| **Livelock** | Workers remain active, repeatedly retrying/rolling back without progress | Not necessarily | High retry counts, zero throughput |
| **Network timeout** | Socket/remote fails to respond before deadline | No | Connect/read/request timeouts, downstream faults |

A deadlock is a specific concurrency failure. An exhausted connection pool can put **many threads into WAITING** without forming a wait-for cycle. Conversely, database deadlocks occur between **database sessions/transactions**; Java's `ThreadMXBean` cannot directly inspect internal PostgreSQL lock cycles.

### Three Diagnostic Questions

- **Who is waiting?** Java thread, JDBC transaction, HTTP caller, Kafka consumer, or scheduler?
- **Waiting for what?** Monitor/`ReentrantLock`, row lock, connection slot, socket response, Future, semaphore, or queue?
- **Deadline and owner?** What timeout applies; on failure, which component releases/rolls back the resource?

A strong integration test answers all three with evidence: state, timing, and side effects.

## 2. The Wait-For Graph Model

If transaction A holds a lock on row X and waits on row Y, while transaction B holds Y and waits on X, the graph has a cycle:

~~~mermaid
flowchart LR
    A["Transaction A"] -->|"waits for lock Y"| B["Transaction B owns Y"]
    B -->|"waits for lock X"| A
~~~

In a wait-for graph, edge `A → B` means A is waiting on a resource held by B. **A cycle is the central condition** for identifying deadlocks under exclusive lock models. More complex models involve shared/exclusive locks, semaphore capacities, worker scheduling, or multi-instance resources; inspecting a single WAITING log is insufficient to draw the whole graph.

### Contrast with Linear Waiting

~~~mermaid
flowchart LR
    C["Transaction C waiting for X"] --> D["Transaction D holds X"]
    D --> E["Processing and will commit"]
~~~

No cycle exists. C can hit a lock timeout if D holds X too long, yet raising `deadlock_timeout` or changing lock order will not fix D being slow.

### Four Classic Conditions Often Leading to Deadlocks

1. **Mutual exclusion:** resources cannot be shared.
2. **Hold and wait:** a participant holds one lock while waiting for another.
3. **No preemption:** locks cannot be arbitrarily revoked without abort/rollback.
4. **Circular wait:** a wait cycle exists.

In real applications, solutions include consistent lock ordering, shorter locks, timeouts + bounded retries, transaction rollbacks, or designs avoiding holding multiple locks together. Merely “increasing timeouts” cannot break a genuine deadlock cycle.

## 3. Case Study: Two Requests Updating Orders and Inventory

Suppose a service executes “reserve inventory and update order status” in PostgreSQL:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    state VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE inventory (
    sku BIGINT PRIMARY KEY,
    available INTEGER NOT NULL,
    CHECK (available >= 0)
);

INSERT INTO orders(id, state) VALUES
    (101, 'PENDING'), (102, 'PENDING');

INSERT INTO inventory(sku, available) VALUES
    (501, 10), (502, 10);
~~~

An implementation lacking lock-ordering rules:

~~~text
Request A:
  BEGIN
  UPDATE orders WHERE id=101         (holds lock order-101)
  UPDATE inventory WHERE sku=501      (waits for inventory-501)

Request B:
  BEGIN
  UPDATE inventory WHERE sku=501      (holds lock inventory-501)
  UPDATE orders WHERE id=101          (waits for order-101)
~~~

If both transactions reach these points concurrently, a cycle forms. In PostgreSQL, the detector usually aborts **one** transaction with SQLSTATE `40P01`, letting the other proceed once locks release. Never assume “A is always the victim”: thread scheduling, session states, and detector timing can make either A or B abort.

### Business Invariants After a Deadlock

- No “order confirmed yet inventory not deducted” state caused by a half-rolled-back transaction.
- Any failing transaction rolls back **all** of its changes.
- Retries (if any) replay the **entire transaction logic**, not just the final SQL statement, using idempotency keys for external-to-DB side effects.
- The victim transaction's connection returns to the pool after rollback.
- A subsequent valid request still completes cleanly.
- No background workers still hold or read fixtures after test cleanup.

## 4. Resource and Telemetry Matrix

| Layer | Resource | Direct Telemetry | Supporting Telemetry |
| --- | --- | --- | --- |
| JVM | Monitor/ownable synchronizer | `ThreadMXBean.findDeadlockedThreads()`, thread dumps | Stack traces, lock owner IDs |
| Executor | Worker slots, task queues | Active count, queue size, submitted/completed | Future states, task age |
| PostgreSQL | Row/table/advisory locks | `pg_locks`, `pg_blocking_pids()` | `pg_stat_activity`, SQLSTATE |
| HikariCP | JDBC connection leases | Active, idle, total, threads awaiting | Acquisition timeouts, usage duration |
| HTTP client | HTTP sockets/response streams | Leased/available per client pool | Retry counts, request completions |
| R2DBC | Reactive connection leases | Provider pool acquired/pending | Subscription/disposal metrics |
| Kafka | Consumer threads, partitions, offsets | Consumer group assignments/lag | Retry/DLT/outbox state |
| File/object storage | Streams, upload sessions | Open handles, incomplete multipart uploads | Orphan objects, cleanup jobs |
| Distributed lock/lease | Ownership tokens, TTL | Lock/lease rows, heartbeats | Expired owners, fencing checks |

Never conclude “zero leaks” from a single metric. For instance, Hikari active connections can return to zero while an HTTP response body remains leased; or Java threads may stop WAITING while a PostgreSQL session stays `idle in transaction` holding locks.

## 5. Test Goals: Detect, Recover, and Prevent Contamination

Separate three kinds of tests:

1. **Reproduction test:** deterministically trigger a deadlock or timeout and verify the classifier/error path detects the right category.
2. **Recovery test:** after one attempt fails, verify transaction rollback, resource release, and a subsequent request succeeding.
3. **Prevention regression test:** with lock ordering/design fixed, run the same contention scenario and prove no wait cycle forms while invariants hold.

A test intentionally triggering `40P01` does not prove production is deadlock-free. Conversely, a prevention test run once without seeing `40P01` does not prove no race exists. You must **synchronize at the lock-contention point**, confirm genuine concurrency, and cover all relevant update paths.

### Test Decision Table

| Question | If “Yes” | If “No” |
| --- | --- | --- |
| Does the test create real lock contention? | Use latches/barriers and real PostgreSQL | Unit test workflow first |
| Do you need to observe SQLSTATE? | Use JDBC/PG Testcontainers | Mock exceptions suffice for mapping unit tests |
| Does it use Spring transactions? | Test proxy + commit/rollback boundaries | Test manual JDBC owners |
| Are there external side effects? | Test idempotency/reconciliation | DB invariants usually suffice |
| Are there async workers? | Await terminal futures/jobs and quiescence | Simple synchronous assertions |
| Does it use a real connection pool? | Hikari telemetry and liveness | Do not claim pool is leak-free |
| Can tasks be cancelled on timeout? | Clear interrupt/`finally` cleanup | Isolate uninterruptible deadlocks in separate process/sandbox |

## 6. Define Timeouts by Layer, Not One Single Number

| Timeout | What Does It Guard? | Failure Example | What It Does Not Guarantee |
| --- | --- | --- | --- |
| HTTP inbound/request deadline | Client wait duration | Gateway 504/client disconnect | Downstream transaction stopped |
| HTTP connect timeout | TCP/TLS setup | ConnectionRefused/ConnectTimeout | Reading response on time |
| HTTP response/read timeout | Waiting for response/body | SocketTimeoutException | Overall retry budget |
| Business overall deadline | Total across steps, retries/backoff | Business timeout | External operation rolled back |
| Hikari connection timeout | Borrowing a JDBC connection | SQLTransientConnectionException | DB query/lock timeout |
| JDBC/driver socket timeout | Network to PostgreSQL | I/O error/connection lost | Exact lock wait duration |
| PostgreSQL `lock_timeout` | Waiting **per lock acquisition** | SQLSTATE `55P03` | Heavy CPU/IO queries |
| PostgreSQL `statement_timeout` | Statement duration | SQLSTATE `57014` | Multi-statement workflow budget |
| PostgreSQL `deadlock_timeout` | Delay before checking for deadlocks | May raise `40P01` afterward | Not a lock wait budget |
| Java `tryLock(timeout)` | Acquiring one lock | returns false/timeout | Any external side effects |
| `Future.get(timeout)` | Caller wait for result | TimeoutException | Task was cancelled |
| Kafka consumer poll/processing deadline | Partition liveness and retries | Rebalance/lag | DB/network calls stopped |
| Lease/TTL | Ownership of a job/lock | Stale owner | Side effects didn't happen twice |

### SQLSTATEs Must Be Distinguished

- `40P01`: PostgreSQL `deadlock_detected`.
- `55P03`: `lock_not_available`, typically from `lock_timeout` or `NOWAIT` failing to acquire a lock.
- `57014`: `query_canceled`, caused by `statement_timeout` or statement cancellation; inspect context to know which.
- `40001`: `serialization_failure` under `SERIALIZABLE` isolation or serialization contention, **distinct** from deadlock `40P01`.
- Hikari acquisition timeouts surface as client-side exceptions; **there is no equivalent PostgreSQL SQLSTATE for “waiting on Hikari pool”**.

With Spring `DataAccessException`, vendor SQLSTATE often sits in the cause chain rather than the top-level exception; test helpers must traverse nested causes safely.

## 7. Designing a Dedicated PostgreSQL Fixture for Lock Contention

Use a business-independent table when the initial goal is reproducing DB lock behavior:

~~~sql
CREATE TABLE lock_probe (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL DEFAULT 0
);

INSERT INTO lock_probe(id, value)
VALUES (1, 0), (2, 0);
~~~

Two transactions A and B will run:

~~~text
A: BEGIN, UPDATE lock_probe id=1, barrier, UPDATE id=2
B: BEGIN, UPDATE lock_probe id=2, barrier, UPDATE id=1
~~~

**Strong evidence for a deadlock test:**

- Each transaction uses its own connection/transaction.
- Each transaction acquired its first row lock **before the barrier**.
- The barrier releases only after both are ready.
- Each transaction's second UPDATE waits for the row held by the other.
- PostgreSQL raises **at least one** `40P01` exception; the other transaction can proceed.
- Both transactions end/roll back in `finally`, leaving no test DB locks.
- Hikari active connections return to baseline, with zero test-owned pending locks.
- A fresh query executes cleanly afterward.

Never put `@Transactional` on the **test method** to create two transactions: the test thread's transaction does not wrap worker threads, and test rollbacks can hold locks unexpectedly long. Explicitly open two JDBC connections or invoke two Spring beans with `REQUIRES_NEW` on two separate threads.

## 8. JUnit 5 + PostgreSQL Testcontainers + HikariCP

Example setup for Spring Boot 3.1+, Java 17+, PostgreSQL driver, JUnit 5, Testcontainers:

~~~java
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=5",
    "spring.datasource.hikari.minimum-idle=1",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.jobs.scheduler.enabled=false"
})
class DatabaseContentionIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired HikariDataSource dataSource;
    @Autowired JdbcTemplate jdbc;

    // @BeforeEach: reset lock_probe(1,2) after no workers/txs
    // remain from the prior test.
    // @Test: examples below.
}
~~~

In a real project, provide a Flyway/Liquibase migration creating `lock_probe` or an equivalent test migration; never create probe tables in a shared production schema. `@ServiceConnection` wires PostgreSQL when supported by your Boot version without hardcoding ports. Disable `@Scheduled` jobs so background workers don't touch fixtures. For parallel execution, isolate DB/schema namespaces or serialize tests using the same row IDs.

### Why Max Pool Size 5?

The deadlock test borrows two separate connections. The test thread may borrow a third to inspect state, and Spring health checks/observability may trigger others. With pool size 1, two tasks cannot simultaneously hold two row locks; the error will be a **Hikari pool timeout**, not a DB deadlock. Pool exhaustion tests later use **a separate small pool with its own owner**.

### Never Hold an Observer Connection While Asserting “active = 0”

If you call `jdbc.queryForObject(...)` inside an Awaitility callback and immediately read Hikari active connections, the callback query itself fluctuates the metric. Avoid snapshotting active connections mid-JDBC call; measure after method return within a deadline in an isolated environment.

## 9. Reproducing a PostgreSQL Deadlock with a Barrier and Separate Transactions

The test sample below runs two tasks on a **test-created executor**, not a shared Spring executor bean. Each worker borrows a pooled connection and rolls back in `finally`.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;

@Test
void detectsDeadlockAndBothConnectionsReturn()
        throws Exception {

    var pool = Executors.newFixedThreadPool(2);
    var firstLocks = new CountDownLatch(2);
    int baseline = dataSource.getHikariPoolMXBean()
        .getActiveConnections();

    Callable<String> a =
        () -> lockTwoRows(1, 2, firstLocks);

    Callable<String> b =
        () -> lockTwoRows(2, 1, firstLocks);

    try {
        Future<String> resultA = pool.submit(a);
        Future<String> resultB = pool.submit(b);

        String aState = resultA.get(15, TimeUnit.SECONDS);
        String bState = resultB.get(15, TimeUnit.SECONDS);

        assertThat(List.of(aState, bState))
            .contains("40P01");

        awaitPoolActiveBaseline(dataSource, baseline);
        assertThat(jdbc.queryForObject(
            "SELECT 1", Integer.class)).isEqualTo(1);

    } finally {
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
            5, TimeUnit.SECONDS)).isTrue();
    }
}

private String lockTwoRows(
        int first, int second,
        CountDownLatch firstLocks) throws Exception {

    try (Connection c = dataSource.getConnection()) {
        c.setAutoCommit(false);

        try {
            // Budget wider than deadlock detection time.
            try (Statement setup = c.createStatement()) {
                setup.execute(
                    "SET LOCAL lock_timeout = '5s'");
                setup.execute(
                    "SET LOCAL statement_timeout = '8s'");
            }

            try (var stmt = c.prepareStatement(
                    "UPDATE lock_probe SET value = value + 1 "
                    + "WHERE id = ?")) {
                stmt.setInt(1, first);
                stmt.executeUpdate();
                firstLocks.countDown();

                if (!firstLocks.await(
                        5, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                        "Both first row locks not acquired");
                }

                stmt.setInt(1, second);
                stmt.executeUpdate();
                return "NO_ERROR";
            } catch (SQLException sql) {
                return sql.getSQLState();
            }

        } finally {
            // Roll back both winner and victim:
            // fixtures do not mutate across runs.
            c.rollback();
        }
    }
}
~~~

`awaitPoolActiveBaseline` is a helper shown in the metrics section below, using Awaitility and an isolated pool. Both futures return `"40P01"` or `"NO_ERROR"`, and depending on scheduling, one transaction aborts while the other proceeds once the victim's lock releases. If `"55P03"`/`"57014"` appears instead of `"40P01"`, inspect `deadlock_timeout`/budgets and confirm **both first locks were genuinely held concurrently**.

### Why Is `finally` Needed Even After `get(15s)` Times Out?

If `Future.get` times out in the caller, **the worker may still be running** and holding locks/connections. `shutdownNow` sends an interrupt that JDBC drivers aren't guaranteed to honor immediately. Pair `statement_timeout`, worker connection close/rollback, and bounded termination. If termination fails after the deadline, **fail with diagnostics**, rather than immediately deleting fixtures or stopping a shared PostgreSQL container (which breaks other tests).

### A Design Mistake to Avoid

Running the first `UPDATE` **before** the transaction starts, or with `autoCommit=true`: the row lock releases as soon as the statement commits, eliminating hold-and-wait; the test won't trigger a deadlock. Placing the barrier after the update inside an uncommitted transaction is essential.

## 10. Lock Timeout Is Not Deadlock: Reproduce Separately

When one transaction holds a lock long while another merely waits, **no cycle exists**. Only one row is needed:

1. A opens a transaction, runs `UPDATE lock_probe id=1`, and holds the connection and lock.
2. B opens another connection, sets `SET LOCAL lock_timeout='200ms'`, and runs `UPDATE id=1`.
3. B receives SQLSTATE `55P03`.
4. A rolls back/commits in `finally`.
5. Pool returns to baseline; subsequent queries succeed.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Tx A
    participant B as Tx B
    participant D as PostgreSQL
    T->>A: Acquire row lock id=1
    A->>D: UPDATE id=1 (uncommitted)
    D-->>A: Lock acquired
    T->>B: UPDATE id=1, lock_timeout=200ms
    B->>D: Wait for id=1
    D-->>B: 55P03 lock_not_available
    T->>A: Rollback + close
    T->>B: Rollback + close
    T->>D: SELECT id=1
    D-->>T: Success
~~~

This test must not assert `40P01`. It proves a lock-wait timeout, not a deadlock. If A holds the lock via the same pool while the test thread remains inside `@Transactional`, scope carefully to prevent carrying locks into teardown.

### Using SET LOCAL Properly Within a Transaction

~~~sql
BEGIN;
SET LOCAL lock_timeout = '200ms';
UPDATE lock_probe SET value = value + 1 WHERE id = 1;
ROLLBACK;
~~~

`SET LOCAL` is transaction-scoped; when PostgreSQL cancels a statement on timeout, the transaction remains aborted until rollback. In Java tests, ensure `c.setAutoCommit(false)` runs before `SET LOCAL` and `c.rollback()` runs after exceptions; otherwise returning the connection to the pool in a dirty state contaminates other tests.

## 11. Statement Timeouts and Serialization Failures

A heavy or blocked statement can exceed `statement_timeout`:

~~~sql
BEGIN;
SET LOCAL statement_timeout = '250ms';
SELECT pg_sleep(2);
ROLLBACK;
~~~

Expected SQLSTATE `57014` (`query_canceled`). This can arise from timeout or client cancellation; to classify accurately, prove `statement_timeout` was set and inspect elapsed time/context rather than just reading code.

### SERIALIZABLE Differs from Deadlock

Two transactions under `SERIALIZABLE` isolation can hit `40001` `serialization_failure` with no deadlock wait-for cycle. The application must retry **the entire transaction**, handling inputs/idempotency and external effects properly. Never map every `DataAccessException` to an infinite retry loop.

| SQLSTATE | Meaning | Usually Retryable? |
| --- | --- | --- |
| `40P01` | Deadlock detected | Bounded retry of **whole transaction** |
| `40001` | Serialization conflict | Typically retry whole transaction |
| `55P03` | Lock not available/lock timeout | Consider retry/backoff depending on context |
| `57014` | Query canceled / statement timeout | Review timeout/cancellation policy |
| `23505` | Unique violation | Do not auto-retry as transient deadlock |
| `08006` | Connection failure | Connection invalid, outcome may be unknown |

An external email/payment already sent before rollback **must not blindly replay** on `40P01`/`40001` retry. Use outbox/idempotency keys and test side effects separately.

## 12. Java Monitor Deadlocks and Executor Starvation Differ

### Locks in Java

~~~java
Object left = new Object();
Object right = new Object();

// Thread A:
synchronized (left) {
    synchronized (right) {
        // ...
    }
}

// Thread B:
synchronized (right) {
    synchronized (left) {
        // ...
    }
}
~~~

If both hold their first lock before requesting the second, they deadlock the JVM. Yet creating **two threads using `synchronized` and intentionally deadlocking** inside the shared JUnit JVM usually **cannot be cancelled via interrupt**, because a thread BLOCKED entering `synchronized` ignores interrupts on monitor waits. Such a test can pin threads forever and break CI.

**Never create an unrecoverable intentional `synchronized` deadlock inside a shared test JVM.** If studying monitor deadlocks is strictly necessary, fork a separate process and terminate it after a deadline. In most tests, use `ReentrantLock.lockInterruptibly()` or a fake lock graph so cleanup stays clean.

### Executor Starvation Does Not Appear as a Monitor Deadlock

~~~java
// A pool with only 1 worker.
ExecutorService one = Executors.newFixedThreadPool(1);
Future<?> parent = one.submit(() -> {
    Future<?> child = one.submit(() -> "done");
    child.get(); // Waits for child, yet the lone worker is busy with parent.
});
~~~

This snippet illustrates a conceptual flaw; the lambda would need `InterruptedException`/`ExecutionException` handling to compile. Parent blocks waiting on a child sitting in the same pool's queue; `ThreadMXBean.findDeadlockedThreads()` may return null because no monitor/ownable-synchronizer wait cycle exists for the detector. Inspect **queue depth, active workers, Future states, and task dependencies**, and avoid blocking awaits inside the same bounded executor.

Fix: never block waiting on a child Future submitted to the same saturated pool; use async composition or separate worker/pool roles by design. Raising pool size unboundedly is not a durable fix.

## 13. Detecting Java Deadlocks with ThreadMXBean

`java.lang.management.ThreadMXBean` can find deadlocked JVM threads waiting on **object monitors** or **ownable synchronizers** like `ReentrantLock`, subject to JVM capabilities. It **cannot** directly see PostgreSQL locks or logical dependencies on queued Futures.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads =
    ManagementFactory.getThreadMXBean();

long[] ids = threads.findDeadlockedThreads();

if (ids != null) {
    ThreadInfo[] details =
        threads.getThreadInfo(ids, true, true);

    for (ThreadInfo detail : details) {
        System.err.println(detail.getThreadName()
            + " waits for " + detail.getLockName()
            + " owned by " + detail.getLockOwnerName());
    }
}
~~~

**Limitations:** `findDeadlockedThreads()` may not be supported on all JVMs; check `isSynchronizerUsageSupported()` for ownable synchronizers, or use `findMonitorDeadlockedThreads()` for monitors alone. `getThreadInfo` can return `null` for terminated threads; production diagnostic code must filter nulls and avoid logging payloads/secrets from stacks.

### Reproducing with Cancellable ReentrantLocks

To test deadlock detection **without leaving permanently blocked threads**, use `lockInterruptibly()`, a barrier, and then interrupt one worker to break the cycle. Illustrative JUnit snippet:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.time.Duration;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
import java.util.concurrent.locks.ReentrantLock;

@Test
void findsAndRecoversFromInterruptibleLockDeadlock()
        throws Exception {

    ThreadMXBean mx =
        ManagementFactory.getThreadMXBean();

    org.junit.jupiter.api.Assumptions.assumeTrue(
        mx.isSynchronizerUsageSupported());

    ReentrantLock left = new ReentrantLock();
    ReentrantLock right = new ReentrantLock();
    CountDownLatch bothFirstLocks = new CountDownLatch(2);
    AtomicReference<Thread> threadA = new AtomicReference<>();
    AtomicReference<Thread> threadB = new AtomicReference<>();
    ExecutorService ownedPool = Executors.newFixedThreadPool(2);

    try {
        Future<?> a = ownedPool.submit(
            () -> waitForOtherLock(
                left, right, bothFirstLocks, threadA));
        Future<?> b = ownedPool.submit(
            () -> waitForOtherLock(
                right, left, bothFirstLocks, threadB));

        await().atMost(Duration.ofSeconds(5))
            .untilAsserted(() -> {
                long[] deadlocked =
                    mx.findDeadlockedThreads();

                assertThat(deadlocked).isNotNull();
                assertThat(deadlocked)
                    .contains(
                        threadA.get().getId(),
                        threadB.get().getId());
            });

        // Unblock one participant and let the remaining
        // participant proceed.
        threadA.get().interrupt();

        org.assertj.core.api.Assertions
            .assertThatThrownBy(
                () -> a.get(5, TimeUnit.SECONDS))
            .isInstanceOf(ExecutionException.class)
            .hasCauseInstanceOf(RuntimeException.class)
            .hasRootCauseInstanceOf(InterruptedException.class);

        b.get(5, TimeUnit.SECONDS);

    } finally {
        if (threadA.get() != null) threadA.get().interrupt();
        if (threadB.get() != null) threadB.get().interrupt();
        ownedPool.shutdownNow();
        assertThat(ownedPool.awaitTermination(
            5, TimeUnit.SECONDS)).isTrue();
    }
}

private static void waitForOtherLock(
        ReentrantLock first,
        ReentrantLock second,
        CountDownLatch bothFirstLocks,
        AtomicReference<Thread> ownThread) {

    ownThread.set(Thread.currentThread());
    try {
        first.lockInterruptibly();
        try {
            bothFirstLocks.countDown();
            if (!bothFirstLocks.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Barrier did not release");
            }

            second.lockInterruptibly();
            try {
                // Test creates no business side effect.
            } finally {
                second.unlock();
            }
        } finally {
            first.unlock();
        }
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw new RuntimeException(interrupted);
    }
}
~~~

In the main sample, the helper catches `InterruptedException` and wraps it in `RuntimeException`. Thus the assertion checks direct cause `RuntimeException` and root cause `InterruptedException`. A cleaner option is declaring `throws InterruptedException` on the helper and submitting as `Callable<Void>`; then `ExecutionException.getCause()` is directly `InterruptedException` with no wrapper. Alternative helper:

~~~java
private static Void lockTwoInterruptibly(
        ReentrantLock first,
        ReentrantLock second,
        CountDownLatch both,
        AtomicReference<Thread> ownThread)
        throws InterruptedException {

    ownThread.set(Thread.currentThread());
    first.lockInterruptibly();
    try {
        both.countDown();
        if (!both.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Barrier timed out");
        }

        second.lockInterruptibly();
        try {
            return null;
        } finally {
            second.unlock();
        }
    } finally {
        first.unlock();
    }
}
~~~

With the alternative helper, submit using:

~~~java
Future<Void> a = ownedPool.submit(
    () -> lockTwoInterruptibly(
        left, right, bothFirstLocks, threadA));
Future<Void> b = ownedPool.submit(
    () -> lockTwoInterruptibly(
        right, left, bothFirstLocks, threadB));
~~~

Then assertions check `InterruptedException` as the direct cause. Prefer this helper in real test code to avoid confusing exception hierarchies. Both patterns illustrate that **tests must be able to reclaim locks** instead of leaving immortal monitor deadlocks in Spring's worker pool. If a JVM lacks monitor/synchronizer inspection support, this test is capability-specific; do not broadly infer “no deadlocks exist”.

### What Else Does ThreadMXBean Miss?

A worker can hang indefinitely on `CountDownLatch.await()` or `CompletableFuture.join()` because another producer never submits a task. The detector likely won't classify that as an ownable-synchronizer deadlock. For hung requests, combine **thread dumps + queue/future dependencies + DB wait graphs**.

## 14. Measuring PostgreSQL Locks and Blocking Sessions Within Scope

In an isolated test environment, use an observer connection to see **which PID blocks which PID**:

~~~sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    query_start,
    xact_start
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY pid;
~~~

Meaning:

- `pg_blocking_pids(pid)` lists backends PostgreSQL's lock manager considers blocking that process; may include complex concurrency waits, not only row locks.
- `wait_event_type = 'Lock'` shows a lock wait, **not automatically a deadlock**.
- Long `xact_start` with `state='idle in transaction'` deserves scrutiny because transactions hold locks while idle.
- `query_start`/`wait_event` help distinguish heavy queries, lock waits, and I/O waits.

When lock mode details are needed:

~~~sql
SELECT
    a.pid,
    a.application_name,
    a.state,
    a.wait_event_type,
    l.locktype,
    l.mode,
    l.granted,
    l.relation::regclass AS relation_name,
    l.transactionid
FROM pg_stat_activity AS a
JOIN pg_locks AS l ON l.pid = a.pid
WHERE a.datname = current_database()
ORDER BY a.pid, l.granted, l.locktype;
~~~

**Never infer row IDs directly from `pg_locks` in all cases.** PostgreSQL handles row-level locking and transaction-ID waits internally; much lock contention shows up via `transactionid`, not simply tuple rows in `pg_locks`. `pg_blocking_pids` is generally a more accurate way to find blockers.

### Keep Telemetry Queries from Polluting the Test

The observer opens its own PostgreSQL session; filter by test `application_name`, server PID, or appropriate tags, and never use observer stats to assert “zero sessions exist”. Hikari maintaining idle connections is normal. Behind PgBouncer, logical JDBC connections and backend PostgreSQL sessions are not always 1:1.

### When Prolonged Blocking Is Detected

Never rush to run `pg_terminate_backend(pid)` on a shared DB. In isolated tests, prefer rolling back/closing **test-owned** connections, letting finite `lock_timeout`/`statement_timeout` handle waits. If terminating sessions for fault injection, verify the PID belongs strictly to your dedicated test process/fixture with proper permissions; never ship session-killing logic into production CI.

## 15. HikariCP: Waiting to Borrow a Connection Is Not a PostgreSQL Deadlock

Hikari enforces a maximum number of physical connections. When all are borrowed by the application, another request waits up to `connectionTimeout`.

~~~mermaid
flowchart LR
    R1["Request 1"] --> C1["JDBC connection 1"]
    R2["Request 2"] --> C2["JDBC connection 2"]
    R3["Request 3"] --> W["Waiting for connection"]
    C1 --> D["PostgreSQL"]
    C2 --> D
    W --> X["Hikari acquisition timeout if deadline exceeded"]
~~~

Distinguish:

- **DB deadlock:** A and B already hold PostgreSQL connections and each waits on a lock, potentially getting `40P01`.
- **Pool exhaustion:** the new request **has not acquired** a connection yet; zero statements from that request ran inside PostgreSQL.
- **Connection leak:** after a request ends, the connection stays active/leased; repeated failures drain the pool.
- **Long transaction:** a connection is held across a network call or slow task; it may return eventually, yet starves traffic under load.

### Observing Hikari MXBean

~~~java
import com.zaxxer.hikari.HikariDataSource;
import com.zaxxer.hikari.HikariPoolMXBean;

HikariPoolMXBean pool = dataSource.getHikariPoolMXBean();

int active = pool.getActiveConnections();
int idle = pool.getIdleConnections();
int total = pool.getTotalConnections();
int awaiting = pool.getThreadsAwaitingConnection();
~~~

| Metric | What It Tells You | What It Does Not Prove |
| --- | --- | --- |
| Active | Connections currently borrowed | High active alone means a leak |
| Idle | Connections resting in pool | Idle means a leak |
| Total | Physical connections managed by pool | All must drop to 0 after a request |
| Threads awaiting | Threads waiting to borrow | PostgreSQL deadlock is happening |
| Connection timeout | Failed to obtain connection in time | SQL query raised `40P01` |
| Leak detection warning | Borrowed duration exceeded threshold | Connection will never return |

### Bounded Helper Waiting for Pool Stabilization

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;

static void awaitPoolActiveBaseline(
        HikariDataSource dataSource,
        int expectedActive) {

    await().atMost(Duration.ofSeconds(10))
        .pollInterval(Duration.ofMillis(100))
        .untilAsserted(() -> {
            var bean = dataSource.getHikariPoolMXBean();
            assertThat(bean.getActiveConnections())
                .isEqualTo(expectedActive);
            assertThat(bean.getThreadsAwaitingConnection())
                .isZero();
        });
}
~~~

This helper assumes an isolated pool or no background borrowers at that moment. During health checks, scheduled jobs, or parallel suites, exact active baseline can legitimately fluctuate; isolate contexts/background jobs or track borrows by request ID instead of loosening tolerances arbitrarily so tests pass.

## 16. Testing Hikari Pool Exhaustion Without Breaking the Shared Pool

A test proving pool timeouts **are not DB deadlocks** should create its own `HikariDataSource`, **owned and closed by the test**:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import java.sql.SQLTransientConnectionException;
import java.util.UUID;

@Test
void borrowerTimesOutWhenAllSlotsAreHeld()
        throws Exception {

    HikariConfig config = new HikariConfig();
    config.setPoolName("pool-exhaustion-" + UUID.randomUUID());
    config.setJdbcUrl(postgres.getJdbcUrl());
    config.setUsername(postgres.getUsername());
    config.setPassword(postgres.getPassword());
    config.setMaximumPoolSize(2);
    config.setMinimumIdle(0);
    config.setConnectionTimeout(750);

    try (HikariDataSource tiny = new HikariDataSource(config);
         var one = tiny.getConnection();
         var two = tiny.getConnection()) {

        assertThat(
            tiny.getHikariPoolMXBean().getActiveConnections())
            .isEqualTo(2);

        assertThatThrownBy(tiny::getConnection)
            .isInstanceOf(SQLTransientConnectionException.class);
    }
}
~~~

After `try`, both borrowed connections and the test-owned pool close. In HikariCP, acquisition timeouts typically throw `SQLTransientConnectionException`; verify per your driver/version. The Hikari resource here is **private** and leaves Spring's `DataSource` bean untouched. Hikari enforces a version-dependent minimum `connectionTimeout`; 750 ms is valid in modern versions, though verify in practice.

### Negative Control to Confirm Metrics Measure the Right Pool

~~~java
int baseline =
    dataSource.getHikariPoolMXBean()
        .getActiveConnections();

try (var borrowed = dataSource.getConnection()) {
    assertThat(
        dataSource.getHikariPoolMXBean()
            .getActiveConnections())
        .isGreaterThan(baseline);
}

awaitPoolActiveBaseline(dataSource, baseline);
~~~

If “active” never increases even after borrowing from the target pool, the test may be observing the wrong `DataSource` bean or a polluted baseline. Never create intentional leaks in a shared pool to test leak detection; use a test-owned connection inside `try-with-resources`.

## 17. Combining Lock Timeout, Hikari Timeout, and HTTP Timeout in One Request

Example booking service calling a database and an external provider:

~~~mermaid
sequenceDiagram
    participant U as Client
    participant S as Booking Service
    participant H as Hikari pool
    participant D as PostgreSQL
    participant P as Remote Payment
    U->>S: POST /bookings
    S->>H: Borrow JDBC connection
    H->>D: SELECT FOR UPDATE order row
    D-->>S: Lock acquired
    S->>P: HTTP authorize (slow)
    Note over S,H: While transaction remains open, JDBC connection may be held
    P-->>S: Timeout / unknown outcome
    S->>D: Rollback
    S->>H: Release JDBC connection
    S-->>U: 503 / accepted pending reconciliation
~~~

**Architectural recommendation for testing:** Avoid holding row locks/transactions across slow network calls unless an atomic transaction is strictly required. Split into:

1. Short transaction creating intent/version and committing.
2. HTTP request outside DB transaction with an overall deadline and idempotency key.
3. Short transaction recording outcome using CAS/optimistic version.
4. Reconciliation/outbox when HTTP outcome is unknown.

If the partner processed the request yet the response dropped, rolling back SQL does not undo the payment. Resilience tests must check both **pool release** and **business idempotency**, not just latency.

### Hikari Errors Can Mask Real DB Errors

With pool size 1, request B cannot enter PostgreSQL to contend for row locks with A, so the test gets a Hikari timeout; it **does not** reproduce a SQL deadlock. To test DB concurrency, pool max must be ≥ participating transactions plus room for instrumentation/test observers, with no test-thread transaction silently holding a connection.

## 18. Reducing Deadlocks with Consistent Lock Ordering

The clearest safeguard when workflows update multiple rows is enforcing a **global ordering** on keys or resource types.

For example, when transferring stock between two SKUs, always lock the smaller SKU first:

~~~java
@Transactional
public void transferStock(
        long sourceSku, long targetSku, int quantity) {

    long first = Math.min(sourceSku, targetSku);
    long second = Math.max(sourceSku, targetSku);

    inventoryRepository.lockForUpdate(first);

    if (second != first) {
        inventoryRepository.lockForUpdate(second);
    }

    // Check invariants, then update actual source/target.
    inventoryRepository.transfer(
        sourceSku, targetSku, quantity);
}
~~~

`lockForUpdate`/`transfer` are repository methods implemented using PostgreSQL row locking; this is illustrative Spring service code, not a built-in JPA API. **Ensure every code path capable of acquiring the same locks obeys the exact same order**; fixing one method while a listener locks in reverse order still deadlocks.

### Tests Must Go Beyond `assert no exception`

To verify lock ordering:

- Launch A→B and B→A transfers concurrently at a barrier.
- Instrument right before each lock to verify actual key order.
- Both requests finish within deadline; zero `40P01` in this test case.
- Total inventory is conserved, non-negative, with no lost updates.
- Metadata/foreign effects commit only per winner, with bounded retries if any.
- Post-test, the connection pool retains zero worker leases.
- Run multiple deterministic schedules where possible; one schedule does not prove all interleavings are safe.

### Avoiding Accidental Lock-Order Reversals in JPA

JPA dirty checking may issue SQL UPDATEs at flush/commit in an order different from Java setters. When lock order is critical, perform explicit lock acquisition via ordered `SELECT ... FOR UPDATE` queries or inspect real SQL logs. Never take sorting IDs in a collection as proof that Hibernate/the driver locks in that order if the ORM flushes differently.

## 19. Safe Deadlock Retries: Full Transaction, Bounded, Idempotent

PostgreSQL can pick a victim transaction; the app must decide whether to retry on `40P01` or `40001`. Retrying a single SQL statement inside an aborted transaction **is invalid**: PostgreSQL transactions must roll back before retrying.

~~~mermaid
flowchart TD
    A["Execute transactional operation"] --> B{"SQLSTATE?"}
    B -->|"No error"| C["Commit + return"]
    B -->|"40P01 / 40001"| D["Rollback current transaction"]
    D --> E{"Attempts < max and deadline remains?"}
    E -->|Yes| F["Backoff with jitter"]
    F --> A
    E -->|No| G["Return bounded failure / enqueue recovery"]
    B -->|"Other error"| H["Classify / fail without blind retry"]
~~~

Spring sample:

~~~java
@Service
class BookingRetryFacade {
    private final BookingTransactionService transactions;

    BookingRetryFacade(
            BookingTransactionService transactions) {
        this.transactions = transactions;
    }

    public BookingResult reserveWithRetry(
            BookingCommand command) {

        RuntimeException last = null;

        for (int attempt = 1; attempt <= 3; attempt++) {
            try {
                // Call DIFFERENT bean via Spring proxy:
                // each attempt gets a fresh transaction.
                return transactions.reserveOnce(command);
            } catch (RuntimeException error) {
                if (!isDeadlockOrSerialization(error)) {
                    throw error;
                }
                last = error;
                if (attempt == 3) break;

                // Production uses bounded backoff/jitter
                // and overall deadline, not blind sleep.
                backoffBeforeNextAttempt(attempt);
            }
        }

        throw new BookingTemporarilyUnavailable(last);
    }
}
~~~

`isDeadlockOrSerialization` must walk the `SQLException` cause chain/driver error codes and classify `40P01`/`40001` per contract; `backoffBeforeNextAttempt` needs budget/cancellation semantics. Both helper methods and the record/exceptions must be implemented by the app. Never invoke a `@Transactional` method via `this.reserveOnce(...)` inside the same bean because that can bypass the Spring proxy.

### Idempotency Across Retries and Cross-Service Effects

- If the transaction contains **only PostgreSQL writes** and rolls back cleanly, the whole transaction can retry per policy.
- If Kafka events, emails, payments, or object-storage uploads already fired before rollback, you need outbox/transactional messaging/idempotency keys/reconciliation. Never fire a second side effect blindly.
- Use a stable `operationId` across all attempts of the same business request.
- When retry budgets exhaust, persist pending state or return an explicit error without tying up threads forever.
- Business retries can compound with SDK/HTTP retries; test the overall deadline.

### Testing Retries After Deadlock

1. Trigger a controlled DB deadlock on one attempt.
2. Verify the first transaction rolled back.
3. Retry in a fresh transaction, never on the aborted connection/transaction.
4. Assert business state committed exactly once.
5. With an outbox, verify only one logical event effect despite attempts > 1.
6. Pool metrics settle; subsequent requests work normally.

## 20. Semaphores, ReentrantLock, and Unlocking in `finally`

Explicit Java locks require matching release logic:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

class KeyGuard {
    private final ReentrantLock lock = new ReentrantLock();

    void updateSafely(Runnable action)
            throws InterruptedException {

        boolean acquired =
            lock.tryLock(1, TimeUnit.SECONDS);

        if (!acquired) {
            throw new ResourceWaitTimeoutException();
        }

        try {
            action.run();
        } finally {
            lock.unlock();
        }
    }
}
~~~

`ResourceWaitTimeoutException` is an application exception. `tryLock(timeout)` prevents waiting indefinitely, yet timing out does not roll back any external operation already started; actions must follow operation semantics.

### Semaphore Release Must Match Acquire

~~~java
Semaphore slots = new Semaphore(3);

boolean acquired =
    slots.tryAcquire(1, TimeUnit.SECONDS);

if (!acquired) {
    throw new ResourceWaitTimeoutException();
}

try {
    doBoundedWork();
} finally {
    slots.release();
}
~~~

Never place `release()` outside the `acquired == true` branch; releasing without acquiring **artificially inflates permits** and breaks the concurrency limit. When catching `InterruptedException`, restore the interrupt flag where appropriate and abort per cancellation policy; never silently continue side effects.

### Dedicated Tests

- Force `action` to throw after acquiring the lock/semaphore, and verify the permit/lock releases.
- Confirm a second task acquires cleanly after the failure branch.
- On timeout, verify `action` did not run and permits were not over-released.
- With multiple locks, verify consistent acquisition order.
- With keyed lock maps, test eviction policies to avoid **memory leaks** even when locks unlock.

## 21. Executor Starvation: Test Both Queues and Dependencies

Suppose a `ThreadPoolTaskExecutor` serving HTTP handlers/background tasks has only 2 workers. Task A occupies worker 1, submits B, and calls `join()`. Task C occupies worker 2, submits D, and calls `join()`. B and D sit in the queue; no worker is free to run them.

~~~mermaid
flowchart TD
    A["Worker 1: Task A waiting B"] --> B["Queued Task B"]
    C["Worker 2: Task C waiting D"] --> D["Queued Task D"]
    B --> W["Needs available worker"]
    D --> W
    W --> A
    W --> C
~~~

This is a scheduling **thread-pool starvation deadlock**, not necessarily visible as a monitor deadlock in `ThreadMXBean`. Investigation steps:

- `activeCount == poolSize`.
- Queue depth > 0.
- Active worker stacks blocked in `Future.get`/`CompletableFuture.join`.
- Zero task completions within a finite deadline.
- Hikari `getThreadsAwaitingConnection` may be 0; the bottleneck is the executor, not the DB.
- Trace future dependencies, not just `WAITING` in thread dumps.

### Testing Without Spawning Permanently Hung Threads

Instead of unbounded `join()`, use `future.get(500, MILLISECONDS)` or a test-owned executor with cooperative interruption and bounded cleanup; assert task timeouts match policy, then cancel all submissions and shut down the test-owned pool in `finally`. Never run intentional hanging tasks on a Spring singleton executor shared across test classes.

### Designs Avoiding Starvation

- Never synchronously wait on a child Future submitted to the same saturated bounded pool.
- Use non-blocking async composition/callbacks, or split CPU and IO pools by role.
- Bound queues and configure rejection/backpressure policies.
- Separate request-handling threads from background workers when needed.
- Test overload liveness, queue draining, fairness, and cancellation—not only happy-path throughput.

## 22. Resource Leaks: Distinguishing a Live Pool from Lost Connections

A classic leak in raw JDBC:

~~~java
// Buggy: exception in executeQuery() or map()
// skips close() and leaks the borrowed connection.
Connection c = dataSource.getConnection();
PreparedStatement s = c.prepareStatement(
    "SELECT * FROM orders WHERE id = ?");
s.setLong(1, id);
ResultSet rs = s.executeQuery();
return map(rs); // c/s/rs never closed
~~~

Proper ownership outside a Spring transaction:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement s = c.prepareStatement(
         "SELECT * FROM orders WHERE id = ?")) {

    s.setLong(1, id);

    try (ResultSet rs = s.executeQuery()) {
        return map(rs);
    }
}
~~~

When inside a Spring transaction, prefer `JdbcTemplate`/Spring Data repositories or `DataSourceUtils` per framework contract rather than borrowing raw non-transactional connections. With JPA streaming, close `Stream<T>` inside the transaction scope; close HTTP `ResponseBody`/`InputStream` even when parsers throw; manage Kafka consumer/producer and file streams by owner.

### Testing Repeated-Failure Leaks via Liveness

~~~java
@Test
void mapperFailuresDoNotConsumePoolForever() {
    int baseline =
        dataSource.getHikariPoolMXBean()
            .getActiveConnections();

    for (int attempt = 0; attempt < 20; attempt++) {
        org.assertj.core.api.Assertions
            .assertThatThrownBy(
                () -> jdbc.query(
                    "SELECT generate_series(1, 100) AS n",
                    (rs, index) -> {
                        int n = rs.getInt("n");
                        if (n == 37) {
                            throw new IllegalArgumentException(
                                "Injected mapper error");
                        }
                        return n;
                    }))
            .isInstanceOf(IllegalArgumentException.class);

        awaitPoolActiveBaseline(dataSource, baseline);
    }

    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class)).isEqualTo(42);
}
~~~

This test passes through real `JdbcTemplate`, Hikari, and PostgreSQL; it proves resource cleanup along this mapper path, yet **does not** automatically prove other raw JDBC methods don't leak. To test manual JDBC methods, inject an exception **after connection borrowing** and watch that method's pool.

### LeakDetectionThreshold Is Only a Signal

Hikari `leakDetectionThreshold` warns when a borrowed connection lives past the threshold. Legitimate slow transactions can warn and still return connections; absence of warnings also does not prove leak-freedom. Tests must check metrics/borrow counts, confirm operations terminate, and verify subsequent requests succeed.

## 23. HTTP Response Stream Leaks and Timeouts with External Dependencies

An app may return `503` when a partner HTTP call fails, yet forget to close the client's response stream. Hikari stays healthy while the **HTTP connection pool** drains.

OkHttp example:

~~~java
import java.io.IOException;
import okhttp3.OkHttpClient;
import okhttp3.Request;
import okhttp3.Response;

String fetch(OkHttpClient client, String url)
        throws IOException {

    Request req = new Request.Builder().url(url).build();

    try (Response res = client.newCall(req).execute()) {
        if (!res.isSuccessful()) {
            throw new IOException(
                "Partner status " + res.code());
        }
        if (res.body() == null) {
            throw new IOException("Missing response body");
        }
        return res.body().string();
    }
}
~~~

The response owns its lifecycle in `try`; parser or status-check exceptions still close it. **Never** close the shared `OkHttpClient` after each request; its pool/dispatcher belongs to the application context.

### HTTP Contract Tests with Real Stream Errors

Use WireMock/MockWebServer with:

- `503` carrying large error bodies across repeated attempts.
- `200` with truncated JSON forcing parser throws.
- Connection resets or read timeouts mid-body.
- Slow requests cancelled before HTTP responses arrive.
- Small HTTP client max-connection pool so leaks expose quickly.
- 15–30 failures followed by a healthy GET; verify leased HTTP connections return to baseline and liveness holds.

Never use `HikariPoolMXBean` as evidence for HTTP leased connections; they are **two different pools**. For Reactor Netty, check connection provider/channel/resource metrics and reactive cancellation/data buffer lifecycles; for Apache HttpClient, check `PoolingHttpClientConnectionManager` leased stats.

### Never Hold a JDBC Transaction Across Slow HTTP

If a Spring service puts `@Transactional` around both SELECT/UPDATE and HTTP calls, the JDBC connection stays held while the socket waits. That isn't strictly a leak (timeout may return it), yet causes **pool starvation** under concurrency. Integration tests compare Hikari active count while WireMock holds a response, confirm active returns to baseline after timeout, and use short transactions when the business contract allows.

## 24. Timeouts, Cancellation, and Side Effects Do Not Finish Simultaneously

`Future.get(timeout)` only bounds how long the **caller waits**. The underlying task can keep running, holding JDBC connections or firing HTTP requests. `Future.cancel(true)` sends an interrupt for some Future implementations, yet does not guarantee JDBC/HTTP drivers stop immediately or roll back.

~~~mermaid
sequenceDiagram
    participant T as Test/request caller
    participant F as Async Future
    participant W as Worker
    participant D as PostgreSQL
    participant X as External Service
    T->>F: get(1s)
    F-->>T: TimeoutException
    Note over W: Worker may still be running!
    W->>D: SELECT FOR UPDATE
    W->>X: POST idempotency-key
    T->>F: cancel(true)
    Note over X: Remote effect may have committed
    W->>D: Rollback or commit
    W-->>F: Terminal
    T->>T: Await quiescence + reconcile outcome
~~~

### Proper Test Cleanup

1. Trigger the timeout and confirm the deadline took effect.
2. Block new submissions for the fixture.
3. Cancel or allow tasks to finish per policy—never stop blindly.
4. Await bounded completion of all worker futures/consumer attempts.
5. Confirm PostgreSQL connections released and no locks remain on test-owned sessions.
6. Reconcile external operations by stable operation ID; if the effect happened, do not retry duplicates.
7. Clean up rows/objects by ID via the proper transaction/owner.
8. Close test-owned executors/pools in `finally`; Spring-shared beans close with `ApplicationContext` lifecycle.

### Interruption in Java

~~~java
try {
    blockingWork();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Do not continue side effects as if uncancelled.
    throw new JobInterruptedException(
        "Task interrupted", interrupted);
}
~~~

`JobInterruptedException` is an application exception. When JDBC code blocks on native/socket I/O, interrupts may not exit immediately; configure driver/network/query timeouts as well. A cancelled task must never report “no side effect” while the remote outcome stays UNKNOWN.

## 25. End-to-End Testing from HTTP Through Database and Resource Pools

The earlier JDBC cases verify PostgreSQL deadlocks and timeouts. Integration tests matching module scope must also prove the **API → service → database → messaging/HTTP dependency** path preserves business integrity under contention.

~~~mermaid
flowchart LR
    C["HTTP client"] --> API["Spring MVC"]
    API --> S["OrderApplicationService"]
    S --> R["Transactional repository"]
    R --> DB["PostgreSQL Testcontainers"]
    S --> H["Partner HTTP client"]
    H --> W["WireMock / fault proxy"]
    S --> O["Outbox"]
    O --> K["Kafka Testcontainers if present"]
    T["JUnit latches + metrics"] --> S
    T --> DB
~~~

Correlate evidence with a **single unique operation ID**:

| Layer | What to Observe |
| --- | --- |
| HTTP | 200/201/409/503 per contract, bounded latency |
| Service | Retry count, operation ID/idempotency key |
| DB | Winning/losing transactions, versions, invariants, zero partial commits |
| Hikari | Active/awaiting return to baseline when tasks finish |
| HTTP client | Connections leased, body streams closed |
| Outbox/Kafka | No duplicate logical events after retries |
| Worker | Futures/consumer attempts terminated |
| Cleanup | No lingering locks/rows/late writes on fixture |

### Full-Context Test Skeleton

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.TestPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import com.zaxxer.hikari.HikariDataSource;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@Testcontainers
@TestPropertySource(properties = {
    "spring.datasource.hikari.maximum-pool-size=6",
    "spring.datasource.hikari.connection-timeout=1500",
    "app.jobs.scheduler.enabled=false"
})
class OrderConcurrencyHttpIT {
    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @LocalServerPort int port;
    @Autowired JdbcTemplate jdbc;
    @Autowired HikariDataSource hikari;

    // Test harness includes per-operation barriers,
    // committed DB fixtures and worker completion probes.
}
~~~

Use `RANDOM_PORT` for real HTTP transport when testing cross-thread transactions. Using synchronous `MockMvc` inside an `@Transactional` test method can make the service join the test transaction that rolls back after assertions, failing to reflect production DB commits and server workers. In concurrency tests, seed data with a **committed transaction** and give each request/worker its own transaction.

## 26. Placing Concurrency Barriers at Real Lock-Contention Points

Sending two requests at once does not prove a race occurred. One may finish before the other enters the repository. Tests need a **checkpoint after first-lock acquisition**, releasing only when both arrive.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant A as Request A
    participant B as Request B
    participant D as PostgreSQL
    T->>A: Send request A
    T->>B: Send request B
    A->>D: Acquire lock row 1
    B->>D: Acquire lock row 2
    A-->>T: Reached checkpoint
    B-->>T: Reached checkpoint
    T-->>A: Release
    T-->>B: Release
    A->>D: Request lock row 2
    B->>D: Request lock row 1
    D-->>A: Deadlock victim or success
    D-->>B: Deadlock victim or success
~~~

Example test gate:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

final class FirstLockGate {
    final CountDownLatch entered = new CountDownLatch(2);
    final CountDownLatch release = new CountDownLatch(1);

    void afterFirstLock() throws InterruptedException {
        entered.countDown();
        if (!release.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Test checkpoint timed out");
        }
    }

    void waitForBoth() throws InterruptedException {
        if (!entered.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError(
                "Two first locks not acquired");
        }
    }

    void releaseAll() {
        release.countDown();
    }
}
~~~

Gates must be **scoped by operation/test ID**, never a singleton latch across all requests. If both transactions seek the **same first lock**, request B waits before the checkpoint; that is contention, not yet deadlock, and the gate must time out with diagnostics.

Inside the test:

~~~java
FirstLockGate gate = gates.installFor(operationId);

try {
    Future<?> a = submitHttpRequestA();
    Future<?> b = submitHttpRequestB();
    gate.waitForBoth();
    gate.releaseAll();

    // Await both HTTP results with finite timeout.
    awaitBothWithDeadline(a, b);

} finally {
    gate.releaseAll(); // Even when assertions fail.
    gates.remove(operationId);
}
~~~

`gates` and HTTP helpers belong to the application's test harness, not built-in JUnit APIs. Never rely on `Thread.sleep` hoping requests reach the same point.

## 27. Post-Deadlock Cleanup Must Wait for Workers to Finish

A test intentionally causing a deadlock that deletes fixtures before rollback can let late workers write, lock fresh rows, or break the next test. Proper order:

1. Block new tasks/HTTP retries/scheduled triggers for the fixture.
2. Release all test-only latches in `finally`.
3. Await genuine completion of all worker futures/consumer attempts with a deadline.
4. Request cancellation if needed, relying on database `statement_timeout`/`lock_timeout` to unwind queries unresponsive to interrupts.
5. Verify test-owned transactions/locks closed and pool active/waiting counts settled.
6. Reconcile external side effects by stable operation ID.
7. Clean up rows/outbox/objects by **exact IDs** once no late writers remain.
8. Shut down **test-owned executors**; Spring-managed executors/schedulers close only with the `ApplicationContext` lifecycle.

~~~mermaid
flowchart TD
    A["Test assertion done/fails"] --> B["Prevent new work"]
    B --> C["Release checkpoints"]
    C --> D["Await futures and DB transactions"]
    D --> E{"Quiescent within deadline?"}
    E -->|No| F["Diagnostics + fail, no blind fixture delete"]
    E -->|Yes| G["Check pool, locks, external state"]
    G --> H["Cleanup exact fixture IDs"]
    H --> I["Close test-owned resources"]
~~~

### `@AfterEach` Pseudocode

~~~java
import java.time.Duration;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;

@AfterEach
void cleanUp() {
    Set<UUID> ids = Set.copyOf(fixtureIds);

    try {
        testControl.preventNewWork(ids);
        for (UUID id : ids) {
            gates.releaseIfPresent(id);
        }

        await().atMost(Duration.ofSeconds(10))
            .untilAsserted(() -> {
                for (UUID id : ids) {
                    assertThat(workerProbe.hasInFlight(id))
                        .isFalse();
                    assertThat(dbProbe.hasOpenAttempt(id))
                        .isFalse();
                }
            });

        awaitPoolActiveBaseline(hikari, poolBaseline);

        for (UUID id : ids) {
            remoteFixtures.cleanup(id);
            databaseFixtures.deleteExactly(id);
        }
    } finally {
        for (UUID id : ids) {
            gates.releaseIfPresent(id);
            gates.remove(id);
        }
        fixtureIds.clear();
    }
}
~~~

This is an **illustrative test harness**: `testControl`, `workerProbe`, `dbProbe`, `remoteFixtures`, `databaseFixtures`, and baseline must match your workflow. Never call `hikari.close()` in `@AfterEach` on Spring's singleton `DataSource`; cached contexts may reuse it in another class. If quiescence times out, **fail** the test and keep diagnostics rather than deleting rows while threads could still be running.

## 28. Repeated-Failure Leak Tests Need a Negative Control

A trustworthy leak test proves **a connection was actually borrowed**, the error branch actually ran, and the resource then returned.

~~~java
@Test
void repeatedFailuresDoNotLeakConnections() {
    int baseline =
        hikari.getHikariPoolMXBean()
            .getActiveConnections();

    for (int n = 0; n < 25; n++) {
        assertThatThrownBy(() ->
            failingRepository.queryThenThrow())
            .isInstanceOf(ExpectedTransientError.class);

        awaitPoolActiveBaseline(hikari, baseline);
    }

    assertThat(jdbc.queryForObject(
        "SELECT 42", Integer.class)).isEqualTo(42);
}
~~~

`failingRepository` and `ExpectedTransientError` are custom test fixtures; the failure must occur **after** borrowing the connection. If a helper throws before running JDBC, active connections won't change and cleanup isn't proven.

### Negative Control Checking Telemetry Sensitivity

~~~java
int baseline =
    hikari.getHikariPoolMXBean()
        .getActiveConnections();

try (var borrowed = hikari.getConnection()) {
    assertThat(
        hikari.getHikariPoolMXBean()
            .getActiveConnections())
        .isGreaterThan(baseline);
}

awaitPoolActiveBaseline(hikari, baseline);
~~~

With an isolated Spring context/pool and zero background tasks, active rising and returning to baseline is a valid signal. `Idle`/`Total` do not necessarily hit 0: Hikari retains idle physical connections for reuse. When measuring HTTP connection leaks, inspect **HTTP client pool leased** metrics, never using Hikari to infer sockets closed.

| Observation | Interpretation |
| --- | --- |
| Active grows on every error and never drops | Suspected borrowed connection leak |
| Active high during slow query, then drops | Long transaction / contended work |
| Waiting rising, active=max | Pool exhaustion |
| JDBC active steady, HTTP leased rising | HTTP stream/response leak |
| Zero active yet `idle in transaction` exists | Inspect session/transaction lifecycles |
| Pool steady yet Java worker count grows | Executor/thread leak |
| Resource returned yet next request sees old tenant | ThreadLocal/session context contamination |

## 29. Distributed Contention: HTTP Callbacks, Kafka, and Leases

Not every deadlock happens inside a single JVM or a single PostgreSQL instance.

~~~mermaid
flowchart LR
    A["Service A holds DB transaction"] -->|"Synchronous HTTP"| B["Service B"]
    B -->|"Callback depends on A"| A
    A --> D["JDBC lock/connection"]
    B --> Q["Thread slot/connection"]
~~~

Cross-service dependency graphs can create **distributed wait cycles**. `ThreadMXBean` in JVM A cannot see locks in B; PostgreSQL A only sees a waiting session. Trace by operation ID across services, enforce end-to-end deadlines, and decouple short transactions from remote calls.

### WireMock and HTTP Timeouts

- Hold callback responses at a fault gate with a deadline.
- Verify the API enforces bounded timeouts/fallbacks without holding Hikari leases indefinitely.
- Release the fake endpoint and confirm retry/reconciliation creates no duplicates.
- Check both HTTP leased metrics and JDBC active connections, plus a succeeding follow-up request.
- Never reset a shared WireMock server while another test uses it.

### Kafka Consumers

Consumer A acquires a DB lock and waits for an event from consumer B while B waits on A's commit: a dependency cycle can arise. Test:

- Consumer handlers enforce clear transaction and retry budgets.
- Outbox records publish only when DB commits per contract.
- Consumer failures roll back/release connections; redelivery is idempotent.
- Separate topic/group namespaces so test observers never steal partition assignments from app consumers.
- Wait for consumer attempts/offsets to settle before cleaning up fixtures.

### Distributed Leases

With Redis locks/DB leases, TTL expiration does not stop the old owner immediately. A new owner can execute side effects concurrently unless the old owner is blocked by **fencing tokens, optimistic versions, or provider idempotency**. Tests pause A at a safe point, advance an injected `Clock` past lease expiry, let B take over, and then release A: A must not overwrite B's outcome. Never let an old token delete B's lock.

## 30. Diagnosing CI Timeouts

When a test fails, gather evidence scoped properly:

| Source | Contents |
| --- | --- |
| ThreadMXBean/thread dump | Thread IDs, states, lock owners, stacks |
| Executor | Active/max workers, queue size, Future dependencies |
| Hikari | Pool name, active/idle/total/waiting, acquisition timeouts |
| PostgreSQL | SQLSTATE, `pg_blocking_pids`, wait events, `xact_start` |
| HTTP client | Leased/pending connections, retry counts, timeout types |
| Kafka | Lag, consumer groups, partitions, attempt/ack states |
| Business | Operation IDs, versions, row/job states, outbox IDs |
| Test synchronization | Gates arrived/released, outstanding attempts |
| Fault setup | Fault point hit counts, timestamps |

Never log JWTs, credentials, raw file/billing payloads, full presigned URLs, or SQL bind secrets. Quick classification:

- `40P01`: PostgreSQL deadlock → find the lock-order cycle.
- `55P03`: lock timeout → find the transaction owner holding the lock long.
- `57014`: statement canceled → inspect `statement_timeout`/cancel cause.
- Hikari borrow timeout with no new queries in DB → pool exhausted prior to acquisition.
- Executor active=max, queue>0, workers awaiting child Futures → starvation deadlock.
- Hikari healthy, HTTP pool leased climbing → HTTP response/stream leak.
- Test ends while workers keep running → teardown lacks quiescence.
- `40001` under SERIALIZABLE → retry whole transaction properly, never conflate with `40P01`.

Never bump timeouts before finding the blocker. Any test with an intentionally uninterruptible `synchronized` deadlock must run **in a separate process terminated by deadline**, never leaving permanent threads in a shared Spring/JUnit JVM.

## 31. CI Isolation and Anti-Flakiness

| Source of Contamination | Mistake | Solution |
| --- | --- | --- |
| Test-level `@Transactional` | Holds connections/locks past assertions | Commit fixtures before workers start |
| Hikari max too small | Pool times out before DB deadlocks | 2+ worker connections plus observer |
| Shared row IDs | Other tests contend for locks | Unique fixture IDs/schemas |
| Mutable static gate | Unrelated request hits wrong barrier | Per-operation checkpoints |
| Auto scheduler | Worker mutates rows under test | Disable or use dedicated context |
| Parallel tests sharing Hikari | Active baseline fluctuates | Separate pools or serialize |
| `Thread.sleep` | Fails to reproduce target interleaving | Latches/Awaitility |
| Test accidentally deadlocks monitor | Cannot tear down cleanly | Interruptible locks/forked process |
| Shared HTTP fault server | Stub/reset breaks other tests | Dedicated server/namespace |
| Shared Kafka group | Observer steals partitions | Dedicated group/topic namespaces |
| Unreleased latch on fail | Whole executor pins threads | Always release in `finally` |
| Stopping Testcontainers early | Cached Spring context retains dead JDBC clients | Close aligned with owner/lifecycle |
| `@DirtiesContext` on every method | Slow and masks external leaks | Class-level only when needed |
| Cleanup before workers settle | Late write recreates fixture | Await quiescence before deletion |
| No overall timeout | CI hangs forever | Per-layer deadlines |
| Non-idempotent retries | Duplicate external effects | Stable operation IDs/outbox |
| Asserting exception only | Misses leaks and partial state | Verify DB + pool + liveness |
| Running test only once | Misses cumulative resource leaks | Repeated-failure/CI reruns |

Testcontainers gives isolated DB/broker instances, yet does not automatically stop workers holding connections or clean remote objects. For tests intentionally stopping/restarting databases, use dedicated containers/contexts so normal tests don't fail.

## 32. Recommended Test Matrix

| Case | Fault/Synchronization | Evidence |
| --- | --- | --- |
| Two-row DB deadlock | Reverse lock order + barrier | At least one `40P01`, rollback |
| Lock contention timeout | A holds row, B `lock_timeout` | `55P03`, not confused with deadlock |
| Statement timeout | `pg_sleep`/long query | `57014`, rollback |
| Serializable conflict | Concurrent serializable tx | `40001`, full-tx retry |
| Lock-order prevention | Transfers A→B and B→A | Invariants, bounded completion |
| JVM ReentrantLock deadlock | Interruptible locks + MXBean | Detected, clean teardown |
| Thread pool starvation | Parent awaits queued child | Queue metrics, bounded failure |
| Hikari exhaustion | Test-owned max=2 pool | Acquisition timeout, clean release |
| JDBC mapper throws | Failure after borrow | Active returns to baseline |
| HTTP truncated response | WireMock/MockWebServer | HTTP body closed, pool restored |
| HTTP read timeout | Fault proxy/delay | Overall deadline, next GET OK |
| Deadlock retry 3 attempts | Inject transient DB conflict | No duplicate events/effects |
| `@Async` task timeout | Future/cancel gate | Worker terminal, zero JDBC leases |
| Kafka listener error | Real broker test | Rollback, idempotent redelivery |
| Stale distributed owner | Lease expiry + gate | Fencing blocks overwrite |
| Failing test teardown | Throw assertion while gate held | `finally` releases all tasks |
| Repeated failure ×25 | Stable pool + fault | Zero borrowed growth |
| CI rerun | Full suite repeated | No lingering locks/threads/rows |

Expensive network/forked-JVM cases belong in nightly/reliability suites; deadlock, lock-timeout, pool-release, and retry paths generally merit PR regression tests where feasible.

## 33. Practice Exercise

**Context:** Order & Inventory Service uses Spring Boot, PostgreSQL, HikariCP, Kafka outbox, and calls a partner HTTP endpoint. Under concurrent traffic, users hit timeouts and occasional lost updates.

Steps:

1. Draw the wait-for graph of requests; distinguish Java locks, row locks, Hikari slots, HTTP sockets, and executor queues.
2. Spin up PostgreSQL Testcontainers, create `lock_probe` with two rows via real migrations.
3. Write a test with two JDBC transactions locking in opposite order over a barrier, asserting `40P01`, rollback, and a clean follow-up query.
4. Write a `55P03` lock-timeout test with one owner and one waiter, no cycle.
5. Write a `57014` statement-timeout test, plus `40001` SERIALIZABLE if the workflow uses it.
6. Print filtered `pg_stat_activity`/`pg_blocking_pids` for test sessions on failure.
7. Reproduce an interruptible `ReentrantLock` deadlock and inspect `ThreadMXBean`, avoiding uninterruptible JVM hangs.
8. Create a test-owned size-2 Hikari pool, borrow all slots, and assert acquisition timeout; close all resources.
9. Inject a JDBC mapper exception after acquisition, compare baseline, and verify a follow-up query succeeds.
10. Use WireMock to inject HTTP 503/timeouts/truncated bodies, measuring HTTP leased stats separately plus liveness.
11. Fix long transactions holding row locks across HTTP using short txs + CAS/outbox/idempotency.
12. Standardize multi-row update lock order; test two opposite transfers concurrently.
13. Write a Spring `RANDOM_PORT` test with committed fixtures, test-only checkpoints, and per-operation correlation.
14. Implement bounded full-transaction retries for `40P01`/`40001` without duplicate side effects.
15. If using Kafka/`@Async`, await terminal futures/consumers before cleanup; test stale owners/lease expiry.
16. Implement `@AfterEach`: release gates → await quiescence → verify settled pools/locks → clean exact fixture IDs.
17. Add a borrow/release negative control and a 25-iteration repeated-failure test.
18. Run the suite twice in different orders with no blind sleeps and without stopping shared pools/containers.

**Passing criteria:** Evidence clearly distinguishes **deadlocks**, **lock timeouts**, **statement timeouts**, **pool exhaustion**, and **resource leaks** across real boundaries. No partial transaction commits, no duplicate effects on retries, tasks/locks reclaim cleanly, and a fresh request works after faults.

## 34. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Deadlocks distinguished from contention, starvation, pool exhaustion? | Wait-for graphs/metrics |
| `40P01`/`55P03`/`57014` tested with proper semantics? | SQLSTATEs |
| `40001` serialization distinguished? | Transaction retry cases |
| Both DB transactions genuinely held first locks? | Barrier after first update |
| Workers not wrapped in test-managed transactions? | Separate committed fixtures |
| Rollback/close executed in `finally`? | No lingering row locks |
| Hikari max large enough for concurrency? | Pool config |
| `pg_blocking_pids` and `wait_event` observed? | Test-scoped observer |
| Hikari idle not mistaken for leaks? | Active/idle baseline |
| JVM test deadlocks cancellable? | ReentrantLock/fork isolation |
| `ThreadMXBean` not misused to infer PostgreSQL deadlocks? | Layer distinction |
| Executor futures/queues observed? | Starvation diagnostics |
| Lock ordering consistent across code paths? | Concurrent transfers |
| ORM flush order verified? | Real SQL/lock instrumentation |
| Retries roll back full tx and stay bounded? | `40P01`/`40001` tests |
| External side effects idempotent? | Outbox/operation IDs |
| JDBC and HTTP streams closed on errors? | Resource probes |
| Hikari metrics have negative controls? | Borrowed active rises then settles |
| HTTP pools measured independently? | Leased HTTP connections |
| Cancellation treated as a request, not an outcome? | Worker terminal/reconcile |
| Gates always released in `finally`? | Failure teardown tests |
| Outstanding attempts awaited before deletes? | Quiescence evidence |
| Real PostgreSQL Testcontainers used? | Driver/locks/migrations |
| Schedulers, Kafka, HTTP mocks isolated? | Test namespaces |
| Finite timeouts configured at each layer? | Query/network/future deadlines |
| Repeated failures tested against cumulative leaks? | Stable pool snapshots |
| Healthy requests succeed post-fault? | Liveness assertions |
| Spring singleton pool not shut down per test? | Context lifecycle |
| Shared containers not stopped mid-suite? | Test isolation |
| Diagnostics include blockers without secrets? | Safe logs |
| CI reruns stable and flake-free? | Repeated-run evidence |

## 35. Summary

A **deadlock** is a resource wait cycle; a **lock timeout** is exceeding a lock wait budget even without a cycle; a **pool timeout** happens before borrowing a connection; a **resource leak** occurs when borrowed resources fail to return across lifecycle paths. Their symptoms overlap while their evidence and fixes differ.

Strong integration tests build true contention with barriers, inspect `40P01`/`55P03`/`57014` against real PostgreSQL, measure Hikari/HTTP pools, wait for workers to genuinely stop, verify transactions and side effects, and only then clean up. **Never** let a test designed to trigger a deadlock become the reason CI hangs.

**Takeaway:** The goal is not merely making a test throw an error, but proving **the application classifies the bottleneck accurately, keeps data consistent, recovers cleanly, leaks no resources, and leaves subsequent tests unaffected**.
