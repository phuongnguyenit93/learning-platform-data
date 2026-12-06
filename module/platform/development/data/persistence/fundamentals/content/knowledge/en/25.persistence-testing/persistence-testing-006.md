# Concurrency Testing Using Controlled Execution Schedules

A transaction bug might surface only when two Java requests read the same record, decide to update it, and reach the database in a very specific order. If a test spawns two threads and lets them run freely, sometimes the bug appears and sometimes it does not; running it thousands of times still does not guarantee hitting the exact contention window.

**Concurrency testing using controlled execution schedules** (*controlled interleaving/concurrency testing*) actively creates rendezvous points between operations to verify outcomes at critical execution orders. Instead of merely asking “does running in parallel fail?”, the test must define: **what each transaction reads, where it blocks, which transaction can commit, what must be rejected, and which data invariants must still hold**.

Within the **Persistence Testing** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this topic connects Java persistence principles with transactions, isolation levels, locks, concurrency control, JDBC connection pools, retryable errors, and database durability. We use PostgreSQL as our primary example, construct schedules with `CountDownLatch`/`CyclicBarrier`, write JUnit 5 + JDBC tests, distinguish data errors from valid conflicts, and highlight the limits of such tests.

## 1. Why Are Sequential Tests Not Enough?

Suppose inventory holds **2 items**, and two customers order concurrently, each wanting 1 item. Naive code:

```java
int stock = repository.readStock(productId);
if (stock > 0) {
    repository.setStock(productId, stock - 1);
}
```

If the two requests execute the entire method sequentially, the result is `2 → 1 → 0`. Yet if both read `2` before either writes, both write `1`: one inventory decrement is lost even though both requests may report success.

```text
Initial stock = 2

T1 (order A)                    T2 (order B)
-------------------------      -------------------------
SELECT stock -> 2              |
                               SELECT stock -> 2
UPDATE stock = 1               |
COMMIT                         |
                               UPDATE stock = 1
                               COMMIT

Final stock = 1 (wrong: two decrements of 1 were accepted).
```

This is a **lost update** caused by the application computing a new value from stale data and blindly overwriting. A single-threaded test will never prove the code is safe against this execution schedule.

**Important note:** not every concurrent `UPDATE` causes a lost update. The statement `UPDATE stock = stock - 1 WHERE stock > 0` performs the decrement and condition check directly in the DB, behaving differently from `SELECT` followed by `UPDATE stock = computed_value`. Always test **the exact SQL emitted by the application**, not an assumed model of the repository.

## 2. Describing Execution Schedules with Testable Events

An **execution schedule** (*schedule*) describes the relative ordering of operations across transactions. For two transactions T1 and T2:

- `R1(x)`: T1 reads record x.
- `W1(x)`: T1 writes x.
- `C1`: T1 commits; `A1`: T1 aborts/rolls back.
- `R2(x)`, `W2(x)`, `C2` similarly for T2.

Example schedule causing a lost update:

```text
R1(stock=2) -> R2(stock=2) -> W1(stock=1)
            -> C1 -> W2(stock=1) -> C2
```

What needs to be controlled is typically a **happens-before** relation, for example:

```text
T1 completes SELECT ───┐
                       ├── both must finish reading before either UPDATEs
T2 completes SELECT ───┘
```

We do not need to control which thread gets scheduled on the CPU at every nanosecond. For a lost update test, we only need to force **both SELECTs to complete before any UPDATE**. Afterward, the DBMS itself decides who acquires the write lock first; both still act on the same stale read.

| Java Tool | Role in Building Schedules | Things to Watch Out For |
| --- | --- | --- |
| `CountDownLatch` | One thread signals a milestone, another waits for the gate | Counter only decrements; cannot be reset once at 0 |
| `CyclicBarrier` | N threads must reach a rendezvous before continuing | If one thread fails to arrive, all hang; always set timeouts |
| `Phaser` | Multi-phase synchronization with dynamic party counts | More complex; explicitly track register/deregister |
| `Future.get(timeout)` | Bounds total test/thread wait time | Future timeout **differs** from SQL/lock timeout; cancel does not always abort JDBC calls |
| DB locks, `NOWAIT`, lock timeout | Induce/observe real DB contention | Use when tests specifically target engine lock semantics |

**Never use `Thread.sleep(...)` as a primary synchronization point.** Sleep only approximates duration and proves neither that the other transaction read the row nor acquired a lock. Slow CI or multi-CPU machines easily shift timings.

## 3. Conditions for Controlled Schedules to Be Meaningful

A reliable test requires:

1. **At least two independent physical connections/transactions.** If both workers share one `Connection`, they do not represent two separate transactions. A pool with a size of 1 can also stall the second worker while the first waits at the barrier.
2. **Real DB or target-equivalent engine.** Simulating with an in-memory map, mocking the repository, or replacing PostgreSQL with a different embedded DB does not guarantee matching isolation/locks/SQLSTATEs.
3. **Fixed initial state.** Each test begins with known balances/stock/versions; never inherit data from prior tests.
4. **Synchronization point placed right between risky operations.** For lost updates, the barrier must sit **after SELECT and before UPDATE** of both transactions.
5. **Timeouts and cleanup.** Any thread failing before the barrier must fail the test clearly without hanging the pipeline.
6. **Assertions against the DB after both transactions end.** Do not assert only method return values; re-read committed state and check invariants.

Tests must be isolated from production environments: use test containers/DBs, non-sensitive data, scoped credentials, and post-run cleanup. Never induce deadlocks or table locks on a database shared with live applications.

## 4. Full Example: JUnit 5, Testcontainers, and JDBC

We test against **real PostgreSQL in a container**. The template below assumes the test project has JUnit Jupiter, Testcontainers PostgreSQL/JUnit Jupiter, PostgreSQL JDBC driver, and HikariCP. This is illustrative code for integration into a Java 17+ project; **containers or builds are not executed** during documentation authoring.

Test schema:

```sql
CREATE TABLE stock_test (
    product_id BIGINT PRIMARY KEY,
    stock INTEGER NOT NULL CHECK (stock >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

INSERT INTO stock_test(product_id, stock, version)
VALUES (42, 2, 0);
```

Using a single row `product_id=42` clearly demonstrates the outcome. In real applications, multiple products and concurrent transactions can create additional deadlocks/access skew; a single-row test is **a proof of one specific risk**, not certification that the entire system is safe.

### 4.1. Building the fixture with two independent transactions

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
class ControlledStockIT {
    @Container
    static final PostgreSQLContainer<?> DB =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private HikariDataSource dataSource;

    @BeforeEach
    void createFixture() throws SQLException {
        HikariConfig cfg = new HikariConfig();
        cfg.setJdbcUrl(DB.getJdbcUrl());
        cfg.setUsername(DB.getUsername());
        cfg.setPassword(DB.getPassword());
        cfg.setMaximumPoolSize(4);   // needs at least 2 concurrent connections
        cfg.setConnectionTimeout(5_000);
        dataSource = new HikariDataSource(cfg);

        try (Connection c = dataSource.getConnection();
             Statement s = c.createStatement()) {
            s.execute("""
                CREATE TABLE IF NOT EXISTS stock_test (
                    product_id BIGINT PRIMARY KEY,
                    stock INTEGER NOT NULL CHECK (stock >= 0),
                    version BIGINT NOT NULL DEFAULT 0
                )
                """);
            s.execute("TRUNCATE stock_test");
            s.execute("""
                INSERT INTO stock_test(product_id, stock, version)
                VALUES (42, 2, 0)
                """);
        }
    }

    @AfterEach
    void closePool() {
        if (dataSource != null) dataSource.close();
    }

    private int stock() throws SQLException {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                     "SELECT stock FROM stock_test WHERE product_id=42");
             ResultSet rs = ps.executeQuery()) {
            assertTrue(rs.next());
            return rs.getInt(1);
        }
    }

    // Test methods and workers are added in subsequent sections.
}
```

Examples in subsequent sections are **members of this same `ControlledStockIT` class**. For standalone readability, snippets are shown individually, yet in practice must be placed inside that class rather than left outside. These tests must not run in parallel on **the same** fixture/table; if parallel execution is enabled, provide separate databases/schemas/rows per test.

### 4.2. Creating a lost update schedule under READ COMMITTED

The deliberately buggy worker reads stock via SELECT, **both workers wait at the barrier**, and then each writes a value computed from its stale read:

```java
// Member of ControlledStockIT:
private int unsafeDecrement(CyclicBarrier bothRead) throws Exception {
    try (Connection c = dataSource.getConnection()) {
        c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
        c.setAutoCommit(false);

        try {
            int observed;
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT stock FROM stock_test WHERE product_id=42");
                 ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("Missing stock_test/42");
                observed = rs.getInt(1);
            }

            // Both T1 and T2 must read the old value before UPDATE.
            bothRead.await(10, TimeUnit.SECONDS);

            try (PreparedStatement ps = c.prepareStatement("""
                    UPDATE stock_test SET stock = ?
                    WHERE product_id=42
                    """)) {
                ps.setInt(1, observed - 1);
                ps.setQueryTimeout(10);
                if (ps.executeUpdate() != 1) {
                    throw new SQLException("Failed to update stock_test");
                }
            }
            c.commit();
            return observed;
        } catch (Exception failure) {
            try {
                c.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}

@Test
void exposesLostUpdateWithControlledSchedule() throws Exception {
    CyclicBarrier bothRead = new CyclicBarrier(2);
    ExecutorService workers = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> first = workers.submit(
                () -> unsafeDecrement(bothRead));
        Future<Integer> second = workers.submit(
                () -> unsafeDecrement(bothRead));

        assertEquals(2, first.get(30, TimeUnit.SECONDS));
        assertEquals(2, second.get(30, TimeUnit.SECONDS));

        // Two updates succeeded yet only 1 unit was subtracted:
        // this result PROVES the bug in the intentionally unsafe code.
        assertEquals(1, stock());
    } finally {
        workers.shutdownNow();
        assertTrue(workers.awaitTermination(15, TimeUnit.SECONDS));
    }
}
```

**Why does this schedule trigger the bug?** PostgreSQL under `READ COMMITTED` lets each transaction read `2` before the other updates. Both UPDATEs write **literal 1** computed outside the database. PostgreSQL makes the second UPDATE wait on the first's row lock until commit, yet the second SQL still writes the exact same literal `1` — with no version check or atomic decrement.

Do not write `assertEquals(0, stock())` in a test **just hoping broken code magically passes**. The test above intentionally demonstrates and reproduces a defect, so it asserts **the observed buggy behavior**. Once you fix the production code, update the test to assert the desired invariant and verify it holds under the same schedule.

### 4.3. Fixing with one atomic UPDATE

When the requirement is simply decrementing one unit while stock remains, there is no need to read first and send the value back; use a **DB-side conditional update**:

```sql
UPDATE stock_test
SET stock = stock - 1, version = version + 1
WHERE product_id = 42 AND stock > 0;
```

Two competing UPDATEs on the same row are serialized by DB locking and re-evaluated against the condition per isolation rules. Starting from stock 2, both succeed and the final state must be 0. Starting from stock 1, only one succeeds and the other sees 0 affected rows. Never ignore `executeUpdate()`.

```java
// Member of ControlledStockIT:
private int atomicDecrement(CyclicBarrier beforeUpdate) throws Exception {
    try (Connection c = dataSource.getConnection()) {
        c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
        c.setAutoCommit(false);
        try {
            // Force both workers to reach the UPDATE point together.
            beforeUpdate.await(10, TimeUnit.SECONDS);
            int changed;
            try (PreparedStatement ps = c.prepareStatement("""
                    UPDATE stock_test
                    SET stock = stock - 1, version = version + 1
                    WHERE product_id=42 AND stock > 0
                    """)) {
                ps.setQueryTimeout(10);
                changed = ps.executeUpdate();
            }
            c.commit();
            return changed;
        } catch (Exception failure) {
            try {
                c.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}

@Test
void atomicUpdatePreservesStockInvariant() throws Exception {
    CyclicBarrier beforeUpdate = new CyclicBarrier(2);
    ExecutorService workers = Executors.newFixedThreadPool(2);
    try {
        Future<Integer> a = workers.submit(
                () -> atomicDecrement(beforeUpdate));
        Future<Integer> b = workers.submit(
                () -> atomicDecrement(beforeUpdate));

        assertEquals(1, a.get(30, TimeUnit.SECONDS));
        assertEquals(1, b.get(30, TimeUnit.SECONDS));
        assertEquals(0, stock());  // Both decrements were preserved.
    } finally {
        workers.shutdownNow();
        assertTrue(workers.awaitTermination(15, TimeUnit.SECONDS));
    }
}
```

In this example the barrier is placed **before UPDATE**, not after a stale SELECT. Because the decrement and stock condition live in **one SQL statement**, the test verifies committed results without needing to force a separate read to become stale.

### 4.4. Fixing with optimistic locking

When business logic needs to read multiple attributes, validate rules, and then update, **version** detects decisions based on stale data:

```sql
SELECT stock, version FROM stock_test WHERE product_id=42;

UPDATE stock_test
SET stock = ?, version = version + 1
WHERE product_id=42
  AND version = ?
  AND stock > 0;
```

If both transactions read `stock=2, version=0` before writing, only one UPDATE is allowed to advance version from `0` to `1`; the other updates **0 rows** under PostgreSQL `READ COMMITTED` after re-evaluating the predicate. This is **proper conflict detection**, not a test failure. If the application wants both requests to eventually succeed while stock permits, retry the conflicted request in **a new transaction, re-reading the new version**, with bounded attempts and without duplicating external side effects.

If a barrier sits **inside every retry attempt**, the single retrying transaction waits at a barrier expecting two parties, hanging the test. Use barriers only to force contention on **the initial attempt**, keeping subsequent retries coordinated separately or running against verified state.

## 5. Testing Invariants, Not Only Exceptions

A concurrency test should express **which outcomes are permissible**:

| Problem | Right Outcome to Assert |
| --- | --- |
| Two requests taking 1 item each, initial stock 2 | Both succeed and final stock = 0; or clear conflict/retry policy |
| Two requests taking 1 item each, initial stock 1 | At most one accepted; stock never negative |
| Two payment requests with same `idempotency_key` | One logical payment recorded, consistent outcome on replay |
| Two transactions updating version 5 | At most one write succeeds at version 5; the other detects conflict or retries |
| Two transfers debiting the same balance | Ledger/balance sum satisfies invariant; no money created or lost via lost update |
| Two workers claiming one outbox event | One valid ownership at a time via lease/token; redelivery still possible and consumer must be idempotent |

Counting exceptions alone is not enough. For example, both requests return HTTP 200 yet inventory drops only once — **zero exceptions yet corrupted data**. Conversely, a transaction hitting a serialization failure because the DB prevented an anomaly is **the defense working**, not necessarily a test failure.

Test outcomes can be categorized:

```text
SUCCESS      -> valid commit, invariants hold
CONFLICT     -> intentionally rejected (version, state, lock)
RETRYABLE    -> transaction aborted due to DB deadlock/serialization
TIMEOUT      -> deadline exceeded; commit state may be unknown depending on failure point
BUG          -> commit succeeded yet invariant was broken
INFRA_ERROR  -> container/connection/pool/test harness failed
```

Categorization prevents tests from wrongly equating “exception thrown = wrong” or “no exception = right”.

## 6. Testing Write Skew Under Snapshot Isolation

**Lost update** is not the only anomaly. Another is **write skew**: two transactions read a multi-row invariant, then update **two different rows** without touching the same write lock.

Suppose **at least one doctor must always be on call**:

```sql
CREATE TABLE on_call (
    doctor_id BIGINT PRIMARY KEY,
    is_on_call BOOLEAN NOT NULL
);

INSERT INTO on_call(doctor_id, is_on_call)
VALUES (1, TRUE), (2, TRUE);
```

Schedule to test:

```text
T1 (doctor 1)                    T2 (doctor 2)
-----------------------         -----------------------
BEGIN REPEATABLE READ           BEGIN REPEATABLE READ
SELECT count(*) WHERE on_call   SELECT count(*) WHERE on_call
 -> 2                            -> 2
          [barrier: both have checked]
UPDATE doctor 1 -> FALSE        UPDATE doctor 2 -> FALSE
COMMIT                          COMMIT

Possible outcome: 0 doctors on call, violating invariant >= 1.
```

In PostgreSQL, `REPEATABLE READ` provides snapshot isolation and can **permit write skew** across two distinct rows because there is no write conflict on the same row. Under PostgreSQL `SERIALIZABLE`, Serializable Snapshot Isolation (SSI) can detect the dependency cycle and abort at least one transaction with `SQLSTATE 40001` in this classic schedule.

Design tests for two distinct expectations:

1. **Test exposing the risk under REPEATABLE READ:** force both to read `COUNT=2` before either updates; after both commit, verify `COUNT=0` is a reproducible business defect.
2. **Test the protection under SERIALIZABLE:** force the same read schedule; **do not assume which doctor aborts**. Verify the DB never commits the invalid state; one transaction may receive `40001`, which the app must roll back and retry only when safe.

If you want to preserve the invariant at lower isolation, introduce a **shared lock row** or conditional update mechanism serializing decisions on a single source of truth; merely running `SELECT FOR UPDATE` on **two separate rows** is not enough for a multi-row invariant. Concurrency control must lock **what protects the invariant**, not only the row being modified.

## 7. Schedules for Deadlocks, NOWAIT, and Lock Timeouts

### 7.1. Deadlock: crossing lock orders

Suppose two transactions both modify two accounts:

```text
T1                              T2
---------------------------     --------------------------
BEGIN                           BEGIN
UPDATE account A   (lock A)     UPDATE account B   (lock B)
           [barrier: both hold their first lock]
UPDATE account B   (wait B)     UPDATE account A   (wait A)
             \                    /
              \---- deadlock -----/
```

PostgreSQL detects the wait cycle and aborts one transaction with SQLSTATE `40P01` (*deadlock_detected*), allowing the other to proceed once locks release. Tests must assert:

- Neither transaction is silently treated as committed if the DB aborted it.
- At least one transaction fails as a deadlock **victim** under the properly constructed schedule; never hardcode “T1 always loses”.
- The surviving transaction finishes; post-completion data obeys business rules.
- If the app retries deadlocks, it must retry the **complete transaction unit** and emit external side effects only after commit.

In practice, deadlocks are reduced by **consistent lock ordering**, e.g. always updating the lower account ID before the higher ID. That deserves a control test: run the same transactions using normalized lock order and verify no deadlock occurs between those two rows.

### 7.2. NOWAIT and distinct timeouts

To test non-blocking lock attempts:

1. T1 `BEGIN`s, locks row `A` via `SELECT ... FOR UPDATE`; signals “locked” with a latch **after the SQL returns**.
2. T2 starts only after that signal and attempts `SELECT ... FOR UPDATE NOWAIT` on A.
3. In PostgreSQL, T2 typically receives SQLSTATE `55P03` (*lock_not_available*) when the lock cannot be acquired immediately.
4. T1 rolls back/commits, then T2 retries to prove the resource was released.

A `lock_timeout` failure, `statement_timeout` error, pool borrow timeout, and `Future.get()` timeout **are not the same event**. They occur at different layers and can require different handling. When a timeout strikes right at `COMMIT`, the commit outcome may be unknown; never auto-retry a command lacking an idempotency key.

## 8. Comparing Isolation Levels by Real Behavior

| Test Schedule | PostgreSQL READ COMMITTED | PostgreSQL REPEATABLE READ | PostgreSQL SERIALIZABLE |
| --- | --- | --- | --- |
| T1 reads, T2 updates & commits, T1 re-reads | May see different value | T1 continues seeing established snapshot | T1 gets appropriate snapshot, enforces serializable constraints |
| Both T read then overwrite literals on **same row** | Lost update possible without guard | Competing writer may abort due to concurrent row update | One transaction may abort under SSI/serialization |
| Both T read invariant then write **two different rows** | Write skew possible | Write skew possible | SSI can abort to prevent non-serializable schedule |
| Both T acquire locks A/B in opposite order | Deadlock possible | Deadlock possible | Deadlock also possible; plus serialization failures |

Rows describe **typical PostgreSQL behavior**, not a promise that all DBs sharing an isolation level name behave identically. In other engines, `REPEATABLE READ` may use different locking/protocols, and snapshot reads can differ. Tests should match **engine + version + schema + SQL** close to production.

Never write a test assuming “serializable = zero errors ever”. Serializable preserves equivalence to a serial schedule **by aborting a transaction**; the application still needs retry policies, backoff, deadlines, and user feedback.

## 9. Designing a Test Suite with Controlled Phases

General template for a T1/T2 schedule:

```text
SETUP:
  seed fixture; version=0; verify initial data

T1: begin -> action A1 -> signal "T1 reached phase A"
T2: begin -> wait phase A -> action B1 -> signal "T2 reached phase B"
T1: wait phase B -> action A2 -> commit/rollback
T2: action B2 -> commit/rollback

VERIFY:
  wait for both workers to finish (bounded timeout)
  record outcomes/SQLSTATEs, query DB via new connection
  check invariants, clean up, and close pool
```

Do not force the same barrier pattern onto every test. When you need **one side to finish before opening the other**, `CountDownLatch` or a coordinator suits better than `CyclicBarrier`. When a test needs **both to read before writing**, a two-party barrier is clean. When a test needs **one worker holding a lock while the other tries NOWAIT**, signal a latch after the SQL acquires the lock.

A good schedule typically includes three details:

- **Preconditions:** row values, version, isolation, connection count, indexes/constraints.
- **Wait points:** which SQL call completed before signaling; who opens the gate for whom.
- **Postconditions:** which transaction may commit/abort, which invariant must hold, and which error codes are acceptable.

### Cannot control everything with Java barriers alone

Barriers control Java code position, **not precisely** when the DB acquires row locks, flushes WAL, queues lock waiters, or detects deadlocks. If a test must prove T2 **began waiting on a lock**, session views like `pg_stat_activity`/`pg_locks` with correlation IDs or controlled coordination hooks can help; yet those observations also race and require DB privileges. Use them selectively instead of turning every test into a fragile engine-internals observer.

## 10. Preventing Flaky Tests and Time-Related Misconceptions

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Spawn two threads and `sleep(100)` | Unknown whether threads actually read/locked | Barriers/latches verified after SQL |
| Pool has 1 connection, barrier waits for 2 | First worker holds connection while waiting; second cannot borrow | Sufficient pool size, independent connections |
| Barrier without timeout | Early worker failure hangs suite forever | Timeouts on barriers, Futures, and statements |
| Worker fails yet test ignores `Future.get()` | Exceptions swallowed inside Future | Collect outcomes from both workers |
| Test asserts only return codes | DB can still violate invariant even if both return success | Query committed state after all workers exit |
| Test accepts only one specific worker winning | Scheduler/DB does not guarantee winner | Assert valid outcome set, do not pin thread names |
| Shared fixture across parallel tests | Tests collide, cross-truncate/reset | Isolate schemas/DBs/rows or disable parallel on shared fixture |
| Wrapping whole test method in `@Transactional` | Test transaction/connection masks worker commits/visibility | Manage transactions explicitly in workers, verify via fresh connection |
| Using H2 instead of PostgreSQL for locks/SQLSTATE | Engine differences yield false greens | Testcontainers/real DB engine |
| Workers retry inside the barrier | Single retrying worker arrives at barrier alone, hangs | Barrier on intentional attempts; retries in separate layer |
| Canceling Future assumes JDBC stopped immediately | Blocked statement may still be running | Statement/DB lock timeouts, rollback, verified cleanup |
| Running tests only when CI is idle | Misses contention, pool limits, real deadlines | Run stable deterministic schedules always, plus separate stress tests |

**Deterministic schedule tests and stress tests serve different purposes.** Controlled schedules catch known interleavings; multi-threaded stress tests uncover **unknown** schedules, resource contention, bottlenecks, and operational bugs. Both are useful and neither replaces the other. A strong suite keeps stable controlled schedules in CI alongside dedicated load/chaos runs with full observability.

## 11. Testing Retries, Unknown Commits, and External Side Effects

Many Java applications use `@Transactional`/JPA or JDBC to update multiple tables, then call email/broker/payment services. In concurrency tests, focus on **transaction boundaries**, not just Java lines:

```text
Request A
  TX1: read -> write -> COMMIT
  Post-commit side effect: publish event/outbox worker

Request B
  TX2: read -> conflict -> ROLLBACK
  Bounded retry in TX3: read fresh state -> re-evaluate decision
```

Scenarios worth testing:

1. **Optimistic conflict:** two requests share a version; one updates, one gets conflict; the loser must not emit a false success outbox event.
2. **Serialization failure `40001`:** two transactions are forced into contention; error is classified and retried from **start of transaction** with freshly read data, not re-running only the UPDATE.
3. **Deadlock `40P01`:** victim rolls back all changes, bounded retry with jitter/backoff; cross-table invariants remain valid.
4. **Commit-result-unknown:** simulate connection drop after DB may have committed; API uses **idempotency key** and reconciles on a sufficiently consistent source before acting again.
5. **Outbox/consumer:** two workers race to claim; event may be redelivered yet processed-event/ledger tables record the effect only once.

Do not simulate commit-result-unknown by throwing an exception **before** calling `commit()` and claiming unknown commit was tested. You need fault injection at a proxy/connection layer or test controls on the ACK path **after DB may have committed**; that is a distinct test verifying both DB state and external systems.

In Spring, with `@Transactional` proxies, calling an annotated method on **the same instance (self-invocation)** can bypass the transaction interceptor. Concurrency tests should confirm transactions actually start as intended via logs/traces or behavior checks, rather than merely trusting annotations.

## 12. Process for Adding Concurrency Tests to CI

1. **Describe the bug with a short schedule:** write two columns T1/T2 and expected values.
2. **Tie the schedule to an invariant:** non-negative stock, no double-booked seats, conserved ledger sum, valid status transitions.
3. **Seed independent data:** test DB/schema; apply real migrations/schemas required by the SQL under test.
4. **Record engine/isolation:** save PostgreSQL/driver versions, transaction manager, and pool size as a test manifest.
5. **Place barriers/latches after verified steps:** never rely on sleep; wrap with timeouts.
6. **Collect both outcomes and SQLSTATEs:** distinguish conflict/retryable from data errors.
7. **Verify via a fresh connection:** wait for workers to complete, query the DB and related tables.
8. **Bounded cleanup:** roll back/close connections, shut down executors, reset data; do not leak state to subsequent tests.
9. **Safe logging:** log only transaction IDs, phase names, timestamps, SQLSTATEs, and correlation IDs; never log secrets/PII/sensitive bind values.
10. **Keep tests small and focused:** one test per schedule/anomaly, reserving stress/soak tests outside mandatory fast gates if needed.

When a production bug happens, turn the observed event/transaction trace into a **reproducible controlled schedule** inside integration tests. This is often the highest long-term payoff: once fixed, the test prevents that exact interleaving from regressing across repository, ORM, isolation, or retry policy refactors.

## 13. Practice Exercises

### Exercise 1: where should the barrier go?

Two requests read `stock=2` and update using `stock-1`. To reproduce the lost update, should the barrier go before SELECT or after SELECT?

**Suggested answer:** after each SELECT and before each UPDATE so both transactions observe the stale value. A barrier before SELECT is insufficient to ensure both read before an update commits.

### Exercise 2: fixing SQL without optimistic versions

Write an SQL statement allowing two requests to both take one unit from initial stock 2 without losing an update.

**Answer:**

```sql
UPDATE stock_test
SET stock = stock - 1
WHERE product_id = 42 AND stock >= 1;
```

Check affected rows and read committed state; with two valid requests from initial stock 2, final stock must equal 0.

### Exercise 3: is a version conflict a DB error?

Two transactions read version 8; one `UPDATE ... WHERE version=8` updates 1 row, the other updates 0 rows. Should the test fail immediately because one request updated 0 rows?

**Answer:** not necessarily. That can be **proper contention detection**. Assertions must follow business policy: return a clear conflict, or retry the entire transaction with fresh data within bounds.

### Exercise 4: write skew

Two doctors both see 2 people on call and each turns off on-call status on two different rows. Under PostgreSQL `REPEATABLE READ`, what can happen?

**Answer:** both can commit because they update different rows, leaving nobody on call. Test also under `SERIALIZABLE` and verify one transaction can receive SQLSTATE `40001` instead of accepting invalid state; or guard the invariant with appropriate locks/update rules.

### Exercise 5: deadlock and valid outcomes

T1 locks A before B; T2 locks B before A. Why shouldn't a test assert “T1 always gets 40P01”?

**Answer:** the engine/scheduler picks the victim based on state when deadlock is detected, not thread names. Assert the valid outcome set, victim rollback, and post-commit invariants. Deadlocks are reduced by having transactions acquire locks in a consistent order.

### Exercise 6: CI test hangs

Two workers share `CyclicBarrier(2)` yet the DB pool allows only one connection. The first worker borrows a connection, reads, and waits at the barrier. The second worker cannot borrow a connection. Where is the bug?

**Answer:** the test schedule deadlocked at the **connection pool** before reaching the DB. Provision at least two independent connections and explicit deadlines, or restructure the fixture so resources aren't held while waiting for a blocked worker.

### Concurrency test design checklist

- Did the test specify the **T1/T2 schedule**, wait points, and invariant clearly?
- Do both transactions have separate connections, large enough pool, and target DB engine/isolation?
- Are barriers/latches placed after actual SQL completion rather than `sleep()`?
- Are timeouts set on barriers, Futures, JDBC/DB locks, with cleanup on worker failure?
- Do assertions check **committed state** and valid outcomes for both transactions?
- Does the test classify `40001`, `40P01`, `55P03`, conflicts, and timeouts at the right layer?
- Do retries use a fresh transaction and preserve idempotency without duplicating side effects?
- Are fixtures/tests isolated, avoiding shared tables under parallel runs and avoiding framework transaction wrappers?
- Does the suite pair controlled schedules with supplemental stress tests where needed, logging phases/SQLSTATEs for diagnosis?

**Conclusion:** Reliable concurrency testing is not “running two threads fast”, but **constructing an execution schedule that exposes the risk, forcing transactions to meet at the critical point, and verifying final invariants on committed data**. Barriers and latches control Java-side ordering; DB transactions, isolation, and locks decide real outcomes. Combining controlled schedules, business-aligned assertions, timeouts, and real-engine tests turns elusive race conditions into reproducible CI verification.
