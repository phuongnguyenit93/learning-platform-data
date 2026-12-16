# Reproducing Update Conflicts with Two Concurrent Transactions

> **Chapter:** Comprehensive Practice  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies. This practice uses JUnit, Spring TestContext, PostgreSQL Testcontainers, fixtures, transactions, and data isolation to build CI-stable suites.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Define **business invariants** when two transactions update the same record simultaneously: no lost updates, no overselling inventory, no duplicate side effects, and no reporting success after a transaction rolls back.
2. Construct two independent transactions over two distinct JDBC connections/threads with a barrier ensuring **both read the initial version before writing**; contrast controlled interleaving with `Thread.sleep`.
3. Use PostgreSQL Testcontainers and JUnit Jupiter to reproduce lost updates on an unprotected read–modify–write operation.
4. Test **optimistic locking** via a `version` column and `UPDATE ... WHERE version = ?`, verifying exactly one transaction commits, the other receives a conflict, and final data stays intact.
5. Compare optimistic locking against **atomic conditional UPDATE** and **pessimistic row locking** (`SELECT ... FOR UPDATE`/`NOWAIT`), understanding different valid outcomes per contract.
6. Understand the role of isolation levels (`READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`), SQLSTATEs (`40001`, `40P01`, `55P03`), and idempotent retry rules.
7. Integrate the test through Spring TestContext/transaction boundaries/APIs and, where applicable, verify no duplicate outbox/events are emitted.
8. Design fixtures, timeouts, cleanup, logs, and CI diagnostics to test concurrency without relying on scheduler luck.

**Scope:** focuses on a two-concurrent-transaction scenario and how to **prove a conflict occurred** against real PostgreSQL. Code snippets target Java 17+ and JUnit Jupiter; the JDBC harness runs independently of Spring, while Spring examples show how to bring the same test into an existing service/application.

## 2. Practice Context: Two Requests Decrementing the Same Stock

Suppose inventory has `100` units of SKU `BOOK-73`. Two order requests A and B both attempt to buy `10` units.

~~~text
Initially: available = 100, version = 0
A reads:   available = 100, version = 0
B reads:   available = 100, version = 0
A writes:  available = 90
B writes:  available = 90
Result:    available = 90, even though both A and B were acknowledged as successful
~~~

If the system promises both transactions succeed, the valid result must be `80`. If the system uses optimistic locking **without retry**, another valid outcome is `90`, with **one** transaction succeeding and **one** rejected with a conflict. The crux is not one fixed number, but **consistency among transaction outcomes, business responses, and committed DB state**.

### 2.1. Invariants to Write Before Coding Tests

| Invariant | Meaning | Oracle |
|---|---|---|
| No overselling | `available >= 0` | Database `CHECK` and post-commit query |
| No lost updates | Total stock reduction equals sum of quantities from **committed** transactions | Query final row and transaction outcomes |
| Conflicts surfaced accurately | Losing optimistic contender never returns SUCCESS | Update row count/version or domain error |
| Consistent version | Each successful write increments `version` per contract | Query version post-commit |
| Zero partial side effects | Order/outbox for rolled-back transaction does not exist | Query committed rows by request ID |
| Retry idempotency | Replaying request with same key never decrements twice | Dedup marker/ledger by request key |

For the main optimistic test in this chapter: two competing attempts each subtract 10 **without retry**. Expected outcome is `1 COMMITTED + 1 VERSION_CONFLICT`, `available=90`, and `version=1`.

### 2.2. Distinguishing "Transaction Conflict" from "Test Timeout"

A transaction can:

- Return `UPDATE 0 rows` because the version changed → optimistic conflict, a **controlled business outcome**.
- Raise SQLSTATE `40001` due to serialization failure → must roll back and may perform bounded retry if idempotent.
- Raise SQLSTATE `40P01` due to deadlock → one transaction chosen for rollback; investigate lock ordering.
- Raise SQLSTATE `55P03` with `FOR UPDATE NOWAIT` → row currently locked by another transaction.
- Time out on a barrier/JUnit future/Awaitility → **harness/test infrastructure issue** or unfinished work, never treat automatically as a business conflict.

These failures are not equivalent; tests must assert the exact category matching the **chosen concurrency strategy**.

## 3. Why Do Sequential Tests Miss Lost-Update Bugs?

A sequential test:

~~~java
service.reserve("BOOK-73", 10);
service.reserve("BOOK-73", 10);
assertThat(stock()).isEqualTo(80);
~~~

can PASS even if the implementation reads quantity and writes an absolute value with zero locking/versioning. Because operation B starts only after operation A committed, B always reads `90`.

The bug under test lives in **interleaving**:

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    A->>DB: BEGIN; SELECT available=100, version=0
    B->>DB: BEGIN; SELECT available=100, version=0
    Note over A,B: Barrier: both read before either writes
    A->>DB: UPDATE available=90
    A->>DB: COMMIT
    B->>DB: UPDATE available=90 (computed from stale snapshot)
    B->>DB: COMMIT
    Note over DB: Lost update: two commits, stock dropped by 10 only
~~~

This illustrates an **example** interleaving under `READ COMMITTED` for a read–modify–write storing a stale computed value. A and B may swap order with the same consequence. Under stricter isolation levels, the database may abort a transaction instead of letting both commit; never infer behavior from a diagram without testing on the real engine/isolation level.

### 3.1. Lost Update Is Not the Only Concurrency Anomaly

- **Lost update:** two transactions use stale reads to overwrite each other's changes.
- **Write skew:** two transactions write different rows based on a shared global invariant read beforehand; typically requires a different protection strategy.
- **Dirty read:** reading uncommitted data; PostgreSQL disallows dirty reads even when requesting `READ UNCOMMITTED` (treated effectively as `READ COMMITTED`).
- **Non-repeatable read:** reading the same row twice within one transaction yields different values under `READ COMMITTED`.
- **Phantom:** the set of rows matching a predicate changes across two reads, depending on isolation.
- **Deadlock:** transactions hold locks and wait on each other cyclically.
- **Optimistic conflict:** updating a stale version yields 0 affected rows or an ORM optimistic locking exception; no data is lost.

A quality test must state the specific anomaly/contract it targets.

## 4. Choosing Boundaries and Observation Conditions

The core exercise uses **two real JDBC connections against one PostgreSQL Testcontainer**. This is an exact DB/transaction integration test because it exercises the real driver, engine, row locks, and commits.

| Test Layer | What Is Real? | What It Proves | What It Does Not Prove |
|---|---|---|---|
| Unit with fake repository | Domain/service logic only | Business decisions on fake data | PostgreSQL locks/transactions |
| JDBC + PostgreSQL Testcontainer | JDBC driver, database, SQL, transactions | Locks, version checks, committed DB state | Controller/JSON/HTTP mappings |
| Spring service + Testcontainer | Bean/proxy, TransactionManager, repository, DB | `@Transactional`, optimistic conflict mapping | HTTP contract if bypassing API |
| API integration over random port | HTTP/server, service, DB | Responses + committed DB state | Kafka consumer effects unless awaited |
| Outbox/Kafka + DB | Producer, broker, listener, DB projection | Eventual side effects/idempotency | External payment provider if mocked |

**Never** claim "end-to-end is verified" after running JDBC alone. Yet before testing the whole API+broker stack, a barrier-controlled JDBC test reliably isolates and reproduces update conflicts, establishing engine behavior.

### 4.1. Why Is a Real Database Necessary?

Mock repositories have no row locks, MVCC snapshots, constraint enforcement, SQLSTATEs, or commits. H2 also differs from PostgreSQL in isolation, lock behavior, aborted transaction states, and concurrency scheduling. If production runs PostgreSQL, test on the same engine/major version close to production when verifying these bugs.

### 4.2. Oracle Must Read Committed State via an Independent Connection

Never assert `updateCount == 1` alone. Once both futures complete, open a **fresh connection** and query `available` and `version` by fixture key. With Spring/JPA, avoid reading an uncleared first-level persistence cache and never wrap the test in a transaction holding a stale snapshot.

## 5. Environment Setup: JUnit, JDBC, and Testcontainers

The JDBC example set needs no Spring Boot; it uses JUnit Jupiter, AssertJ, PostgreSQL JDBC driver, Testcontainers PostgreSQL, and Testcontainers JUnit Jupiter integration.

An **illustrative** Gradle Groovy DSL setup assuming appropriate project BOM/version management:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.assertj:assertj-core'
    testImplementation 'org.testcontainers:junit-jupiter'
    testImplementation 'org.testcontainers:postgresql'
    testRuntimeOnly 'org.postgresql:postgresql'
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
~~~

Without a BOM, specify compatible versions explicitly rather than omitting versions in a project lacking dependency management. Different Testcontainers release lines rename modules/artifacts; verify the actual project's dependency graph before running.

**CI prerequisites:**

- Docker runtime available with permission to pull/run the selected PostgreSQL image.
- Test worker has enough CPU/RAM for PostgreSQL and two concurrent connections.
- Image/version, PostgreSQL server version, test task, and JDK captured on failure.
- Never hardcode `localhost:5432`; obtain JDBC URL/username/password from the Testcontainers API.
- Finite timeouts on futures, barriers, DB statements, and the test runner.
- Never rely on reusable container state from prior runs for this correctness test.

### 5.1. Why Start with JDBC for the First Reproduction?

JDBC provides explicit control:

~~~text
Connection A: setAutoCommit(false) → SELECT → barrier → UPDATE → COMMIT
Connection B: setAutoCommit(false) → SELECT → barrier → UPDATE → COMMIT/ROLLBACK
Observer C: fresh connection → SELECT committed result
~~~

No confusion over ORM persistence contexts, `@Transactional` test-managed rollbacks, or proxy self-invocation. Once DB behavior is proven, carry the same invariant up into the Spring service/API layers.

## 6. Schema and Fixtures: One Dedicated SKU per Test

Minimal PostgreSQL schema:

~~~sql
create table if not exists stock_items (
    sku text primary key,
    available integer not null,
    version bigint not null default 0,
    constraint ck_stock_available_nonnegative
        check (available >= 0),
    constraint ck_stock_version_nonnegative
        check (version >= 0)
);
~~~

Dedicated fixture:

~~~sql
insert into stock_items(sku, available, version)
values (:unique_sku, 100, 0);
~~~

Key details:

- `sku` is the primary key so UPDATE cannot accidentally hit multiple inventory rows.
- `available >= 0` is a last-resort guard; yet that constraint **does not stop lost updates** (`90` is still non-negative).
- `version` enables compare-and-swap (optimistic concurrency control).
- Each test generates `sku = "it-stock-" + UUID.randomUUID()`, never sharing fixed SKUs across parallel tests.
- Fixtures insert via autocommit/committed transaction **before** either worker starts.
- Cleanup `DELETE ... WHERE sku = ?` scopes strictly by owner, **only after both worker threads have stopped**.
- Never `TRUNCATE stock_items` or wipe the whole table if Testcontainers/DB may be shared.

**Note:** `create table if not exists` DDL only keeps the JDBC example self-contained. In Spring Boot services with Flyway/Liquibase migrations, tests must run **production migrations** and verify the real schema rather than hiding drift behind ad-hoc DDL.

## 7. Controlling Interleaving with `CountDownLatch`

To reproduce the conflict, the minimal precondition is: both transactions must **read the same version snapshot before either is allowed to write**.

~~~mermaid
flowchart TD
    A[Main test: create fixture and 2 futures] --> B[Transaction A: BEGIN + SELECT]
    A --> C[Transaction B: BEGIN + SELECT]
    B --> D[A signals bothRead; awaits releaseWrites]
    C --> E[B signals bothRead; awaits releaseWrites]
    D --> F{Main sees bothRead = 0?}
    E --> F
    F -->|Yes| G[releaseWrites.countDown]
    F -->|Timeout| H[Fail with diagnostics + release workers]
    G --> I[A and B race UPDATE on same version]
    I --> J[Read committed state via fresh connection]
    J --> K[Assert one commit + one conflict]
~~~

Two latches serve distinct roles:

- `bothRead = new CountDownLatch(2)`: each transaction signals once it has read the snapshot.
- `releaseWrites = new CountDownLatch(1)`: the test thread opens the gate only after **both** have finished reading.

**Why not `Thread.sleep(100)`?** Sleeping cannot guarantee both connections actually ran `SELECT`. On an overloaded CI runner, B might not have started; on a fast machine, A could update first. Barriers turn the test's precondition into an assertable fact.

### 7.1. Place the Barrier Inside the Right Transaction

Wrong: both workers read under JDBC autocommit, **close connections**, wait at the barrier, and open new transactions to update—that fails to keep read and write inside one transaction.

Right: open dedicated connections, `setAutoCommit(false)`, `SELECT`, signal latch, await release, `UPDATE`, then `COMMIT/ROLLBACK` on **those exact connections**.

### 7.2. Putting a Barrier After `SELECT FOR UPDATE` Deadlocks the Test

If both workers must acquire `SELECT ... FOR UPDATE` on the **same row** before signaling `bothRead`, worker A acquires the lock and signals; worker B **blocks inside `SELECT`** and never signals. Main waits forever → harness timeout, not a business race. For pessimistic locking, use a different coordination pattern (section 12).

### 7.3. Terminate Workers Before Teardown

If one future fails before signaling the latch, main must:

1. Use a finite timeout on `bothRead.await`.
2. Open `releaseWrites` in `finally` so the other worker does not hang forever.
3. Cancel/interrupt if needed and **wait for worker termination** before cleaning fixtures.
4. Preserve the original exception and SQLSTATE on failure.

Never delete rows while a worker still holds a transaction/lock on them.

## 8. Core Exercise: Two JDBC Transactions with Optimistic Locking

The following is a **relatively self-contained JUnit Jupiter integration test** using PostgreSQL Testcontainers, AssertJ, and JDBC. It does not simulate a race with a fake repository; each worker opens **its own connection and transaction**. Fixtures use a unique SKU, finite timeouts, and committed-state verification.

### 8.1. A Complete Verifiable Java File

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class OptimisticStockRaceIT {

    @Container
    static final PostgreSQLContainer<?> DB =
        new PostgreSQLContainer<>("postgres:16-alpine");

    private String sku;
    private boolean safeToCleanup = true;

    enum Outcome {
        COMMITTED,
        VERSION_CONFLICT
    }

    record Stock(int available, long version) {}

    static Connection connect() throws SQLException {
        return DriverManager.getConnection(
            DB.getJdbcUrl(),
            DB.getUsername(),
            DB.getPassword());
    }

    @BeforeAll
    static void createSchema() throws Exception {
        try (Connection connection = connect();
             Statement statement = connection.createStatement()) {
            statement.execute("""
                create table if not exists stock_items (
                    sku text primary key,
                    available integer not null,
                    version bigint not null default 0,
                    constraint ck_stock_available_nonnegative
                        check (available >= 0),
                    constraint ck_stock_version_nonnegative
                        check (version >= 0)
                )
                """);
        }
    }

    @BeforeEach
    void insertOwnedFixture() throws Exception {
        sku = "it-stock-" + UUID.randomUUID();
        try (Connection connection = connect();
             PreparedStatement statement =
                 connection.prepareStatement("""
                     insert into stock_items
                         (sku, available, version)
                     values (?, 100, 0)
                     """)) {
            statement.setString(1, sku);
            assertThat(statement.executeUpdate()).isEqualTo(1);
        } // autocommit=true; fixture is committed.
    }

    @AfterEach
    void removeOwnedFixtureWhenSafe() throws Exception {
        if (!safeToCleanup || sku == null) {
            // Do not delete data while a worker might still be running.
            // Per-class container stops per JUnit lifecycle.
            return;
        }
        try (Connection connection = connect();
             PreparedStatement statement =
                 connection.prepareStatement(
                     "delete from stock_items where sku = ?")) {
            statement.setString(1, sku);
            statement.executeUpdate();
        }
    }

    @Test
    void twoConcurrentWritersYieldOneCommitAndOneConflict()
            throws Exception {

        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch releaseWrites = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        safeToCleanup = false;

        try {
            Callable<Outcome> attempt = () ->
                reserveTenOptimistically(
                    bothRead, releaseWrites);

            Future<Outcome> first = pool.submit(attempt);
            Future<Outcome> second = pool.submit(attempt);

            // Both transactions must read version=0.
            assertThat(bothRead.await(5, TimeUnit.SECONDS))
                .as("both transactions must read before writes")
                .isTrue();

            // Do not dictate whether thread A or B wins.
            releaseWrites.countDown();

            Outcome a = first.get(15, TimeUnit.SECONDS);
            Outcome b = second.get(15, TimeUnit.SECONDS);

            assertThat(List.of(a, b))
                .containsExactlyInAnyOrder(
                    Outcome.COMMITTED,
                    Outcome.VERSION_CONFLICT);

            // Query from a FRESH connection after both futures finish.
            try (Connection observer = connect()) {
                Stock committed = readStock(observer, sku);
                assertThat(committed.available()).isEqualTo(90);
                assertThat(committed.version()).isEqualTo(1);
            }
        } finally {
            // Open gate even if a worker fails/times out early.
            releaseWrites.countDown();
            pool.shutdownNow();
            boolean stopped = pool.awaitTermination(
                10, TimeUnit.SECONDS);
            safeToCleanup = stopped;
            assertThat(stopped)
                .as("worker threads stopped before fixture cleanup")
                .isTrue();
        }
    }

    private Outcome reserveTenOptimistically(
            CountDownLatch bothRead,
            CountDownLatch releaseWrites)
            throws Exception {

        try (Connection connection = connect()) {
            connection.setTransactionIsolation(
                Connection.TRANSACTION_READ_COMMITTED);
            connection.setAutoCommit(false);

            try {
                // Prevent infinite DB statement/row waits in CI.
                try (Statement control =
                         connection.createStatement()) {
                    control.execute(
                        "set local statement_timeout = '10s'");
                }

                Stock read = readStock(connection, sku);
                bothRead.countDown();

                if (!releaseWrites.await(
                        5, TimeUnit.SECONDS)) {
                    throw new TimeoutException(
                        "write barrier not released");
                }

                int affected;
                try (PreparedStatement update =
                         connection.prepareStatement("""
                             update stock_items
                             set available = ?,
                                 version = version + 1
                             where sku = ?
                               and version = ?
                             """)) {
                    update.setInt(1, read.available() - 10);
                    update.setString(2, sku);
                    update.setLong(3, read.version());
                    affected = update.executeUpdate();
                }

                if (affected == 1) {
                    connection.commit();
                    return Outcome.COMMITTED;
                }
                if (affected == 0) {
                    connection.rollback();
                    return Outcome.VERSION_CONFLICT;
                }

                throw new IllegalStateException(
                    "Expected a unique SKU, affected=" + affected);
            } catch (Exception failure) {
                connection.rollback();
                throw failure;
            }
        }
    }

    private static Stock readStock(
            Connection connection, String sku)
            throws SQLException {
        try (PreparedStatement query =
                 connection.prepareStatement("""
                     select available, version
                     from stock_items
                     where sku = ?
                     """)) {
            query.setString(1, sku);
            try (ResultSet rows = query.executeQuery()) {
                if (!rows.next()) {
                    throw new IllegalStateException(
                        "Missing fixture sku=" + sku);
                }
                Stock stock = new Stock(
                    rows.getInt("available"),
                    rows.getLong("version"));
                if (rows.next()) {
                    throw new IllegalStateException(
                        "Duplicate primary key for sku=" + sku);
                }
                return stock;
            }
        }
    }
}
~~~

### 8.2. What a PASS Permits You to Conclude

When the test PASSES, you may state:

- Two transactions used two real connections against PostgreSQL.
- Both read before either was allowed to UPDATE.
- Each transaction enforced `WHERE version = versionRead`.
- Exactly one UPDATE succeeded and committed; the other detected the stale state.
- Committed state holds `available=90` and `version=1`, preserving the winning writer's update.

Never claim a specific thread always wins. The test also **has not** proven HTTP response mapping or Kafka side effects since those boundaries were not executed.

### 8.3. Limitations and Prerequisites to Run the Sample

- Requires JDK 17+ for Java records and text blocks, with JUnit Jupiter, AssertJ, Testcontainers modules, PostgreSQL JDBC, and Docker configured.
- `static @Container` here belongs to one class **without Spring `ApplicationContext` caching**. When moving into a Spring context cached across classes, align container ownership so containers never stop prematurely.
- The test creates the table directly only to stay self-contained; production schema tests must run Flyway/Liquibase migrations.
- `statement_timeout` and future timeouts are **test bounds**, not promises that production runtime finishes within those exact numbers.
- `safeToCleanup=false` spares the fixture if a worker fails to stop before teardown, avoiding deletes against live transactions; the per-class container stops afterward. This guards correctness on failure without replacing CI diagnostics.
- If a worker throws before signaling `bothRead`, main fails on barrier timeout and `finally` opens the gate; inspect **future exceptions/root SQLSTATE/logs** to diagnose why the worker never reached the barrier. A fuller harness can collect worker failures via completion futures/exception collectors rather than surfacing timeout alone.

## 9. Inside the Optimistic Test Execution

### 9.1. Expected Timeline

~~~text
T0:  INSERT sku=it-..., available=100, version=0 COMMIT
T1:  Tx A BEGIN READ COMMITTED
T2:  Tx B BEGIN READ COMMITTED
T3:  A SELECT -> available=100, version=0
T4:  B SELECT -> available=100, version=0
T5:  bothRead = 0; main opens releaseWrites
T6:  A UPDATE ... WHERE version=0 -> affected=1
T7:  B UPDATE ... WHERE version=0 -> waits on row lock or re-evaluates
T8:  A COMMIT -> available=90, version=1
T9:  B re-evaluates WHERE version=0 -> affected=0; ROLLBACK
T10: Observer connection SELECT -> available=90, version=1
~~~

A and B may swap order. Under PostgreSQL `READ COMMITTED`, an UPDATE encountering a row modified by another active transaction waits for that transaction to finish and then re-evaluates the predicate against the newly committed version; thus the losing writer matches 0 rows. The invariant depends on `WHERE version = ?`, not lock scheduling luck.

### 9.2. Why Is the Result Not 80?

Each attempt reads `100, version=0` and computes `newAvailable=90`. In this test, there is **no retry** on conflict. Only one attempt commits, so `90` is correct. If the domain expects **both reservations to succeed**, retry the losing attempt on the fresh version or use atomic decrement; the contract/test would then expect `80` after both succeed.

### 9.3. Why Not Assert Only "No Exception"?

A broken implementation could allow both transactions to commit `90` without throwing any exception. "No exception" is far too weak an oracle. Count **COMMITTED vs. CONFLICT** and read committed **quantity + version**.

### 9.4. Version Must Increment in the Same Transaction as the Update

If the app increments `version` in a separate transaction or outside the DB in a cache, compare-and-swap no longer protects atomic state. Version and business fields must be updated in the same database UPDATE/transaction. When outbox exists, markers/events belong in that transaction when atomicity is required.

### 9.5. Assert Before or After Commit?

`executeUpdate() == 1` proves only that the statement matched at that instant. If `commit()` subsequently fails, the business operation **did not** succeed. In the test, `Outcome.COMMITTED` returns **only after `connection.commit()` succeeds**, and the observer queries after both futures finish.

## 10. Variant A: Deliberately Reproducing Lost Updates on Broken Code

Replace `WHERE version = ?` with SQL **intentionally omitting stale-read protection**:

~~~sql
update stock_items
set available = :valueCalculatedFromOldRead
where sku = :sku;
~~~

Both transactions read `100`, compute `90`, and overwrite with the absolute value:

~~~text
A: SELECT -> 100 ; B: SELECT -> 100
A: UPDATE SET available=90 -> COMMIT
B: UPDATE SET available=90 -> COMMIT
Final: available=90, while both report success.
~~~

This is a **lost update** under PostgreSQL `READ COMMITTED` for unprotected read–modify–write. Both writes succeed and `CHECK (available >= 0)` raises no error; yet business state is wrong because the system acknowledged two reservations while subtracting stock once.

### 10.1. Broken Code Snippet for Learning Detection

Reuse the two-connection barrier harness from section 8, replacing the UPDATE block:

~~~java
try (PreparedStatement update =
         connection.prepareStatement("""
             update stock_items
             set available = ?
             where sku = ?
             """)) {
    update.setInt(1, snapshot.available() - 10);
    update.setString(2, sku);
    assertThat(update.executeUpdate()).isEqualTo(1);
}
connection.commit();
~~~

Once both SELECT `100` before the barrier opens, both write `90`. Because the SQL ignores/never increments version, final state is `available=90, version=0`, regardless of which thread ran first.

**Lesson demo vs. regression gate:**

- A "bug demo" may assert the wrong value `90` to prove the anomaly was reproduced.
- A production regression test must assert the invariant: **if both attempts COMMITTED, final available must equal 80**; broken code must FAIL.
- Never leave a test that "PASSES when lost update occurs" in a correctness suite claiming the race was fixed.

### 10.2. Why Can SQL Arithmetic Behave Differently?

~~~sql
-- App-computed value from stale read: vulnerable to lost update
update stock_items set available = 90 where sku = :sku;

-- Subtraction computed directly at DB against current row
update stock_items
set available = available - 10
where sku = :sku;
~~~

Under `READ COMMITTED`, row-level locking serializes two `available = available - 10` updates to yield `80`. Still, the second statement **does not block overselling** if initial stock was 10 and both subtract 10. You need a predicate checking `available >= quantity` and/or a database `CHECK`.

## 11. Variant B: Atomic Conditional UPDATE

If the business contract expects two 10-unit reservations from 100 to both succeed, use one statement:

~~~sql
update stock_items
set available = available - :quantity,
    version = version + 1
where sku = :sku
  and available >= :quantity
returning available, version;
~~~

Under PostgreSQL `READ COMMITTED`, the second writer waits on the row lock and re-evaluates the predicate against the row updated by the first transaction. It never overwrites with a value computed from a stale Java snapshot.

### 11.1. JDBC Helper

~~~java
record ReservationResult(
    boolean accepted, Integer remaining, Long version) {}

static ReservationResult reserveAtomically(
        Connection connection, String sku, int quantity)
        throws SQLException {
    try (PreparedStatement statement =
             connection.prepareStatement("""
                 update stock_items
                 set available = available - ?,
                     version = version + 1
                 where sku = ? and available >= ?
                 returning available, version
                 """)) {
        statement.setInt(1, quantity);
        statement.setString(2, sku);
        statement.setInt(3, quantity);

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                return new ReservationResult(
                    false, null, null);
            }
            ReservationResult result =
                new ReservationResult(
                    true, rows.getInt("available"),
                    rows.getLong("version"));
            if (rows.next()) {
                throw new IllegalStateException(
                    "Expected unique SKU row");
            }
            return result;
        }
    }
}
~~~

This helper runs within the caller's transaction. Never return `accepted=true` to clients before `commit()` succeeds, because a succeeding statement can still be rolled back.

### 11.2. Outcomes Across Different Inputs

| Initial Stock | Two Concurrent Requests | Oracle After Both Complete |
|---|---|---|
| 100 | A=10, B=10 | Both accepted, final `80`, version `2` |
| 10 | A=10, B=10 | One accepted, one insufficient stock, final `0`, version `1` |
| 0 | A=1, B=1 | Both rejected, final `0` |
| 100 | A=100, B=1 | **Only one accepted**, final `0` if A wins or `99` if B wins |

Atomic UPDATE enforces single-row stock invariants cleanly. For invariants spanning multiple rows or multiple services, choose appropriate transactions/locks/unique constraints or isolation; never assume one UPDATE prevents multi-row write skew.

### 11.3. Comparing the Three Strategies

| Strategy | When Two Threads Subtract 10 from 100 | Detects Stale Reads? |
|---|---|---|
| Absolute write from stale snapshot, no version | Both succeed, final 90 (**wrong**) | No |
| Optimistic compare-and-swap, no retry | One succeeds, one conflicts, final 90 | Yes |
| Conditional atomic decrement | Both succeed, final 80 | Avoids client stale-read dependency |

Which outcome is "right" depends on the contract. Tests must state whether the server **rejects one request** or **serializes both requests**.

## 12. Variant C: Pessimistic Locking, `NOWAIT`, and Lock Conflicts

With a pessimistic strategy:

~~~sql
select available, version
from stock_items
where sku = :sku
for update;
~~~

Transaction A holds the row lock until commit/rollback; transaction B requesting the same lock waits. To fail fast instead:

~~~sql
select available, version
from stock_items
where sku = :sku
for update nowait;
~~~

When the lock is held, PostgreSQL raises SQLSTATE `55P03` (`lock_not_available`).

### 12.1. Barrier Differs from the Optimistic Test

Do not force both A and B to finish `SELECT ... FOR UPDATE` before counting down—B will block inside SELECT. Use two checkpoints:

~~~mermaid
sequenceDiagram
    participant T as JUnit main
    participant A as Transaction A
    participant DB as PostgreSQL
    participant B as Transaction B
    T->>A: start
    A->>DB: BEGIN; SELECT ... FOR UPDATE
    DB-->>A: row locked
    A-->>T: lockAcquired.countDown
    T->>B: run NOWAIT
    B->>DB: BEGIN; SELECT ... FOR UPDATE NOWAIT
    DB-->>B: SQLSTATE 55P03
    B-->>T: expected lock conflict
    T->>A: releaseHolder.countDown
    A->>DB: ROLLBACK / COMMIT
~~~

Core logic for contender B while holder A keeps the lock open:

~~~java
try (Connection contender = connect()) {
    contender.setAutoCommit(false);
    try (PreparedStatement query =
             contender.prepareStatement("""
                 select available
                 from stock_items
                 where sku = ?
                 for update nowait
                 """)) {
        query.setString(1, sku);
        assertThatThrownBy(query::executeQuery)
            .isInstanceOf(SQLException.class)
            .satisfies(error ->
                assertThat(((SQLException) error).getSQLState())
                    .isEqualTo("55P03"));
    } finally {
        contender.rollback(); // Transaction is aborted.
    }
}
~~~

This snippet assumes AssertJ and transaction A held open by the test. The holder must have a finite timeout and release in `finally`. If B runs before A acquires the lock, `NOWAIT` succeeds—a test setup flaw, not a PostgreSQL bug.

### 12.2. Reading the Semantics Right

- `FOR UPDATE`: B waits, then reads fresh committed state after A commits.
- `FOR UPDATE NOWAIT`: B fails immediately with lock unavailable; app maps to business conflict or retry policy per contract.
- `FOR UPDATE SKIP LOCKED`: B skips locked rows; suited for queue workers, **never** interpret "no row returned" as out-of-stock for a specific SKU.
- `lock_timeout`: waits finitely before failing, distinct from immediate `NOWAIT`.

Row locks alone do not protect multi-row invariants or absent rows. Locking multiple SKUs in opposite orders still deadlocks; establish a consistent global lock order where needed.

## 13. Integrating Spring Data JPA and `@Version`

When services use Hibernate/JPA, optimistic locking normally starts with `@Version`:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "stock_items")
class StockEntity {

    @Id
    private String sku;

    @Column(nullable = false)
    private int available;

    @Version
    @Column(nullable = false)
    private long version;

    protected StockEntity() {}

    void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new IllegalArgumentException(
                "quantity invalid or insufficient stock");
        }
        available -= quantity;
    }
}
~~~

This entity is **illustrative** and requires real constructors/repositories and migration schema alignment. When updating an entity read with an old version, Hibernate emits `UPDATE ... WHERE id=? AND version=?`; 0 affected rows raises an optimistic conflict (`OptimisticLockException`/Spring `ObjectOptimisticLockingFailureException`, depending on provider and exception translation).

### 13.1. Two Independent Persistence Contexts

Never share one `EntityManager` across two threads (JPA `EntityManager` is not thread-safe). Each worker should invoke the Spring bean via a transaction proxy/`TransactionTemplate`, giving each transaction its own persistence context. `@Transactional` on the test method does not propagate to child executor threads; Spring transaction contexts are normally thread-bound.

### 13.2. When Does the Exception Fire?

~~~java
@Service
class StockService {

    private final StockRepository repository;

    StockService(StockRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void reserve(String sku, int quantity) {
        StockEntity stock = repository.findById(sku)
            .orElseThrow();
        stock.reserve(quantity);
        // Dirty-check UPDATE may wait until flush/commit.
    }
}
~~~

This illustrates transaction boundaries: when calling `service.reserve()` via a Spring proxy, flush happens as the transaction interceptor commits **after the method body**. Tests must await method completion to observe commit outcomes. Calling `this.reserve()` inside the same bean bypasses proxy-based `@Transactional`; invoke through the injected bean/proxy or use `TransactionTemplate`.

### 13.3. `@Version` Does Not Protect Bulk JPQL Updates Automatically

A bulk query bypasses entity optimistic locking:

~~~java
@Modifying
@Query("""
    update StockEntity s
    set s.available = :newValue
    where s.sku = :sku
    """)
int unsafeOverwrite(String sku, int newValue);
~~~

`@Version` on the entity **does not automatically append** `AND version = :expected` or increment version on bulk JPQL/native SQL. To stay safe, use the entity lifecycle or write explicit atomic/CAS queries updating version/row counts and verifying transaction outcomes.

### 13.4. Conflicts Need Not Surface as SQLSTATE

JPA optimistic locking failures often manifest as ORM exceptions translated from 0 updated rows, **not** PostgreSQL SQLSTATE `40001`. Conversely, `SERIALIZABLE` conflicts or deadlocks surface from the database as `40001`/`40P01`. Classify errors by detection layer and business contract rather than treating all conflicts identically.

## 14. Spring `TransactionTemplate`: Reproducing Through the Real Transaction Manager

After the JDBC harness proves engine behavior, verify Spring's transaction proxy, connection routing, and DataSource pool by writing each worker as:

~~~java
private Outcome reserveViaSpring(
        String sku,
        CountDownLatch bothRead,
        CountDownLatch releaseWrites) {

    return transactionTemplate.execute(status -> {
        Stock read = jdbc.queryForObject("""
            select available, version
            from stock_items
            where sku = ?
            """, (rs, row) -> new Stock(
                rs.getInt("available"),
                rs.getLong("version")),
            sku);

        bothRead.countDown();
        try {
            if (!releaseWrites.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("barrier timeout");
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(ex);
        }

        int count = jdbc.update("""
            update stock_items
            set available = ?, version = version + 1
            where sku = ? and version = ?
            """, read.available() - 10, sku, read.version());

        if (count == 0) {
            status.setRollbackOnly();
            return Outcome.VERSION_CONFLICT;
        }
        if (count != 1) {
            throw new IllegalStateException(
                "unexpected update count: " + count);
        }
        return Outcome.COMMITTED;
    });
}
~~~

`Stock` and `Outcome` are the record/enum defined earlier; `TransactionTemplate` and `JdbcTemplate` are Spring-injected beans. With the right manager, `TransactionTemplate.execute` completes commit/rollback before returning. Because callbacks run on separate executor threads, they open independent JDBC connections/transactions rather than sharing the main thread's transaction.

### 14.1. Proper Boundary Setup in Spring TestContext

~~~java
@SpringBootTest
@Import(PostgresITConfig.class)
class SpringStockConcurrencyIT {

    @Autowired TransactionTemplate transactionTemplate;
    @Autowired JdbcTemplate jdbc;

    // @Test method is NOT @Transactional.
    // Seed/commit fixture in a separate transaction;
    // run two workers via ExecutorService;
    // after both finish, query committed DB state.
}
~~~

`PostgresITConfig` represents your Spring Boot context-managed Testcontainer or `@DynamicPropertySource` configuration; it is not included in section 8's standalone JDBC snippet. Never copy a skeleton expecting it to run without the app datasource, migrations, and bean graph.

### 14.2. Pool Starvation Causes False Timeouts

With `Hikari maximumPoolSize=1`, worker A opens a transaction and waits at the barrier; B cannot obtain a connection to `SELECT` and signal the latch. Main times out—a **deadlock of test orchestration + pool sizing**, not a business outcome. Provision at least two connections for two concurrent transactions, while the observer runs afterward. Record active/pending pool metrics on CI failures.

### 14.3. Spring Context Cache and Container Ownership

Two test classes sharing an effective Spring context share the pool/listeners and container; SKU fixtures must still be unique per method. If a static `@Container` stops under JUnit after one class while a cached Spring context retains the datasource pointing to it, the next class fails. Align container lifetimes with context caching or separate context/container ownership cleanly.

## 15. Extending to the API: Two Competing HTTP Requests

At the API layer, verify business outcomes:

- With optimistic locking **without retry**, one request may return `201/200` and the other `409 CONCURRENT_MODIFICATION` (or status/domain code per contract); final stock drops once.
- If the service retries safely while stock suffices, both requests succeed; final stock drops twice.
- When stock is insufficient, responses match committed operations with zero overselling.

### 15.1. Why Launching Two Futures Concurrently Is Insufficient

~~~java
CompletableFuture<HttpResponse<String>> first =
    CompletableFuture.supplyAsync(
        () -> callReserveApi(sku, 10));
CompletableFuture<HttpResponse<String>> second =
    CompletableFuture.supplyAsync(
        () -> callReserveApi(sku, 10));
~~~

Submitting two futures concurrently **does not prove both service transactions read the stale version**. One request can commit before the other starts, letting both succeed sequentially. To **deterministically trigger optimistic conflict**, place a barrier **right after the service's repository read and before its update** in a test harness, or test at the transaction/JDBC boundary as in section 8.

Never insert `Thread.sleep` into production services as a "test hook". Place hooks behind a test-scoped interface/bean/profile/instrumentation enabled only in integration tests, leaving production startup untouched. HTTP tests verify observable outcomes and committed DB state; transaction-level barrier tests protect the exact race anomaly.

### 15.2. Services Can Return Errors Yet Still Have Broken DB Rollbacks

An API returning `409` is necessary yet insufficient: query the DB by `requestKey`/SKU to verify the losing request created **zero** order/outbox rows or stock deductions. If a handler catches an exception after partial commits, the HTTP status looks right while data is corrupt.

**Example meaningful assertion:**

~~~text
Given: sku=X available=100 version=0
And: request A/B carry distinct requestKeys
When: A/B both read version=0 and race to reserve 10
Then: one API outcome SUCCESS
And: one API outcome CONCURRENT_MODIFICATION
And: stock(X).available=90, version=1
And: exactly one order/outbox exists for the succeeding request
And: conflicting request has zero committed order/outbox rows
~~~

If endpoint policy switches to auto-retry, update **both contract and test** deliberately rather than weakening assertions for a green build.

## 16. Isolation Levels, Deadlocks, and Database SQLSTATEs

Two connections and a barrier are not enough if you ignore isolation levels. PostgreSQL implements MVCC with distinct semantics across isolation modes:

| Isolation | Key Behavior | Testing Implication |
|---|---|---|
| `READ UNCOMMITTED` | Treated effectively as `READ COMMITTED` in PostgreSQL | Do not expect dirty reads |
| `READ COMMITTED` | Each statement sees a fresh snapshot; UPDATE re-evaluates rows after lock wait | Stale read–modify–write suffers lost updates unless guarded |
| `REPEATABLE READ` | Transaction-level snapshot; concurrent update of modified row raises serialization failure | Do not assume both UPDATEs commit |
| `SERIALIZABLE` | Detects non-serializable anomalies; can abort with `40001` | App needs bounded transaction retries where safe |

Never claim "`READ COMMITTED` prevents lost updates" just because single UPDATEs are atomic: applications computing values from an earlier SELECT still overwrite state. Conversely, never hardcode the same expected SQLSTATE across all isolation levels.

### 16.1. Relevant Error Codes

| SQLSTATE | PostgreSQL Name | Typical Meaning |
|---|---|---|
| `40001` | `serialization_failure` | Transaction must retry from start if safe |
| `40P01` | `deadlock_detected` | Cyclic lock wait among transactions |
| `55P03` | `lock_not_available` | `NOWAIT`/lock timeout could not acquire lock |
| `23505` | `unique_violation` | Two operations inserted the same unique key |
| `23514` | `check_violation` | `CHECK` invariant rejected |
| `57014` | `query_canceled` | SQL canceled by statement timeout or cancel signal |

Tests can receive `57014` from harness `statement_timeout` instead of a business conflict. Never map it to `VERSION_CONFLICT` and PASS. After a SQL error in PostgreSQL, transactions enter an aborted state until rollback; query status on a **fresh** post-rollback connection.

### 16.2. Deadlocks from Lock Ordering

~~~text
Tx A: lock SKU-X → wants SKU-Y
Tx B: lock SKU-Y → wants SKU-X
=> cycle; PostgreSQL detects deadlock and aborts one transaction.
~~~

Reduce risk by locking resources in a **consistent order** (e.g., ascending SKU) across all code paths. Integration tests can construct this cycle with barriers, provided they enforce `lock_timeout`/`statement_timeout`, future deadlines, and safe cleanup. Keep destructive deadlock stress tests out of parallel correctness suites if they disturb sibling tests.

### 16.3. Serialization Retries Must Restart the Whole Transaction

On `40001`, data read in the old transaction is invalid. Retries need a **fresh** transaction re-reading state and checking invariants. Never reuse managed JPA entities/old versions just to re-run `UPDATE`, and never retry unboundedly. Apply finite retry budgets, logging, and idempotency rules for external operations.

## 17. Safe Retries, Idempotency, and "Unknown" Outcomes

An optimistic conflict may be a business outcome (`409`) or a trigger to retry and succeed. Yet retries introduce duplicate risks across APIs/consumers:

- If attempt 1 committed to DB yet the client timed out before the response, resending can subtract stock twice.
- If a DB transaction rolls back on `40001`, the whole transaction can safely retry against fresh state.
- If a Kafka event published or payment charged **outside the transaction**, retrying the transaction duplicates events/charges.

### 17.1. Using `requestKey` as the Logical Operation Identity

~~~sql
create table reservations (
    id uuid primary key,
    request_key text not null unique,
    sku text not null references stock_items(sku),
    quantity integer not null check (quantity > 0),
    outcome text not null
);
~~~

Inside **one transaction**: claim/check `requestKey` per idempotency policy, perform the guarded stock update, insert the reservation and outbox event if accepted, and commit atomically. When clients retry the same key, return the stored outcome or contract-defined conflict **without** subtracting stock again.

A unique constraint on `request_key` guards concurrent duplicate requests; pre-checking "key absent" before inserting **fails** because two concurrent transactions can both observe it absent.

### 17.2. Never Blindly Retry Operations with External Side Effects

Transactions containing HTTP payment calls cannot roll back remote charges when the DB rolls back. Use outbox/idempotency with providers and explicit state transitions; verify tests produce zero duplicate effects across retries, redeliveries, or unknown responses.

### 17.3. Distinguishing Conflict from Unknown Commit Outcome

If the network drops during `COMMIT`, callers cannot know whether the database committed. Never resend with a fresh `requestKey`. Query by idempotency key/reconcile or perform safe retries per contract. Resilience tests can inject faults at this boundary using dedicated containers/DBs and clear diagnostics.

## 18. Extending to Outbox, Kafka, and Consumer Side Effects

Competing inventory updates may simultaneously emit reservations and events. When a transaction loses an optimistic conflict, **zero** committed orders/outbox events may exist for the rolled-back operation.

### 18.1. Transactional Outbox Preserves Atomicity

A successful business operation executes within **one transaction**:

~~~sql
begin;

update stock_items
set available = available - :quantity,
    version = version + 1
where sku = :sku and available >= :quantity;

-- Only when UPDATE affected 1 row and business rules pass:
insert into reservations(
    id, request_key, sku, quantity, outcome
) values (:reservation_id, :request_key, :sku,
          :quantity, 'ACCEPTED');

insert into event_outbox(
    event_id, request_key, aggregate_id,
    event_type, payload
) values (:event_id, :request_key, :reservation_id,
          'StockReservedV1', :payload);

commit;
~~~

This SQL is an **illustrative flow**; real apps verify affected rows/optimistic version before inserting reservation/outbox rows. If `UPDATE` affects 0 rows or throws, the whole transaction rolls back with no outbox row. For an owned SKU/`requestKey`:

| Business Outcome | Stock | Reservation | Outbox |
|---|---|---|---|
| Winner COMMITTED | Decremented by quantity | One accepted row | One logical event |
| Loser CONFLICT, no retry | Unchanged | No accepted row | Zero committed events |
| Loser retry succeeds | Decremented from new version | One accepted row | One logical event |
| Retry same committed `requestKey` | Unchanged | Returns stored outcome | Zero extra logical events |

### 18.2. Producer Acknowledgement Differs from Consumer Completion

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Consumer
    T->>DB: Run two stock transactions
    DB-->>T: One COMMIT and one CONFLICT
    T->>DB: Query committed reservation and outbox
    P->>DB: Read committed outbox
    P->>K: Send StockReservedV1
    K-->>P: Broker ack
    K->>C: Deliver event
    C->>DB: Commit idempotent projection
    Note over T,DB: Await projection by eventId
~~~

When extending with real Kafka, use a broker Testcontainer, real listener/serializer, isolated topics/groups/fixtures, and `Awaitility` for terminal effects:

~~~java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row =
            projectionProbe.findByEventId(winnerEventId)
                .orElseThrow();
        assertThat(row.status()).isEqualTo("APPLIED");
        assertThat(row.requestKey())
            .isEqualTo(winnerRequestKey);
        assertThat(projectionProbe.countByEventId(
            winnerEventId)).isEqualTo(1);
    });
~~~

`projectionProbe`, `winnerEventId`, and `winnerRequestKey` are illustrative domain helpers wired per application. Never equate producer ack with consumer DB commit. For the loser, assert zero committed outbox/projection rows for `loserRequestKey` only after the conflict/rollback reaches terminal state.

### 18.3. Duplicate Delivery Is a Distinct Concurrency Test

Kafka can redeliver after DB commit before consumer offset commit. Consumers must pair a dedup marker with the projection update atomically by `eventId`; a test sending the same `eventId` twice and awaiting terminal state must assert **one** effect. This complements rather than replaces the two-writer stock contention test.

## 19. Fixtures, Cleanup, and Isolation in Parallel Suites

Concurrency scenarios **intentionally** pit two workers against one SKU; **separate test methods** must never collide on SKUs accidentally.

- Within one scenario: two tasks sharing `sku=X` is **intentional contention**.
- Across scenarios: distinct `it-stock-<UUID>` SKUs, `eventId`s, and `requestKey`s.
- Setup: insert fixture and **COMMIT before** executor tasks start.
- Observe: await both futures, then query stock on a fresh connection.
- Cleanup: delete only `where sku=?` after workers stop.
- Never `TRUNCATE` shared tables or `DROP` schemas while other classes use them.

### 19.1. Test-Managed `@Transactional` Makes Fixtures Invisible

Fixtures seeded in an uncommitted `@Transactional` test method are hidden from worker threads and HTTP server threads. Spring transaction contexts are thread-bound and do not propagate automatically to executor tasks.

For Spring/API integration, commit fixtures in a dedicated setup transaction, execute two independent service transactions, await completion, and verify committed state. Never expect test-thread `@Rollback` to undo Kafka messages, API calls, or async consumer transactions.

### 19.2. Container Lifecycle and Context Cache

Section 8's JDBC harness uses `static @Container` in a standalone class. If Spring TestContext caches a `DataSource` bean after JUnit stops a class-scoped container, the next class hits a stopped server. With `@SpringBootTest`, align Testcontainer lifetimes with context caching or scope context/container ownership cleanly.

Tests that kill/restart databases or mutate global configs should use dedicated containers rather than disrupting shared PostgreSQL correctness suites.

### 19.3. Do Not Clean Up While Workers Are Still Running

A `Future.get()` timeout does not terminate the in-flight JDBC statement. Release barriers in `finally`, cancel/shut down pools, await bounded termination, and record SQLSTATE/last state. If workers refuse to stop, skip deleting live fixtures and let container-isolated teardown and failure diagnostics handle it.

## 20. Determinism: Force Same-Version Reads, Never Force Who Wins

Tests require:

1. **Verifiable precondition:** both A and B read `available=100, version=0` prior to `UPDATE`.
2. **Winner-agnostic oracle:** `[COMMITTED, VERSION_CONFLICT]` in either order, final `stock=90`/`version=1`.
3. **Bounded termination:** finite timeouts on barriers, SQL statements, and futures.
4. **Owned cleanup:** scenarios isolated by unique SKUs.

Barriers synchronize a **logical milestone**, not OS thread scheduling, PostgreSQL row-lock acquisition, CPU/GC/network, or Docker timing. Never assert "A must win", "B waits 150ms", or "thread name determines commit".

### 20.1. Common Test Traps

- Sharing one JDBC Connection/EntityManager across tasks → not two independent transactions.
- Placing a barrier **after `SELECT FOR UPDATE`** on the same row → transaction B cannot pass SELECT to count down.
- Connection pool size 1 → second worker cannot even enter a transaction.
- Uncommitted seed fixture → workers see no row.
- Main sleeps briefly before releasing → no proof both read before either wrote.
- Catching SQL errors and querying on the aborted PostgreSQL transaction → secondary errors mask root cause.
- Futures finish yet observer reads stale JPA first-level cache → misleading assertion.
- Early cleanup while a worker holds locks → nondeterministic side effects.
- Relying on `Clock.fixed` or Reactor virtual time to control PostgreSQL scheduling → zero effect on DB locking.

### 20.2. Reruns with Different Winners Should Still Pass

One run sees A win and B conflict; another sees B win and A conflict—both PASS under identical invariants. Seeds do not dictate transaction interleaving. For CI-only bugs, record initial fixtures, isolation levels, connection pools, JUnit forks, barrier timestamps, and transaction outcomes to locate the first divergence.

## 21. Diagnostics and Evidence When Concurrent Transactions Misbehave

A log showing only `Expected 90, actual 80` reveals nothing about root cause. To distinguish bad optimistic locking from broken race setup or differing DB isolation, capture:

- `runId`, `testId`, `attempt/shard`, and UTC timestamp.
- Unique `sku`/`requestKey`, initial `available/version`.
- Connection/transaction IDs or logical actor labels A/B (never credentials).
- Which version/available each actor read and barrier signal timestamps.
- Each `UPDATE`'s predicate and affected row count.
- Commit/rollback status **after transaction completion**.
- SQLSTATE/exception family on DB errors.
- Final state from a fresh observer connection.
- PostgreSQL server version, image/digest, and `READ COMMITTED` or other isolation level.
- JUnit parallelism, Gradle forks, pool sizes, and lock waits for CI-only failures.

### 21.1. Illustrative Timeline (Not Real Execution Data)

~~~text
runId=ci-4812 test=OptimisticStockRaceIT
sku=it-stock-34fd... initialAvailable=100 initialVersion=0
isolation=READ_COMMITTED pgImage=postgres:16-alpine
t0 A BEGIN connection=A
t1 B BEGIN connection=B
t2 A SELECT available=100 version=0
t3 B SELECT available=100 version=0
t4 bothRead=0; releaseWrites=OPEN
t5 B UPDATE WHERE version=0 affected=1
t6 B COMMIT success
t7 A UPDATE WHERE version=0 affected=0
t8 A ROLLBACK VERSION_CONFLICT
t9 observer SELECT available=90 version=1
~~~

This illustrates one valid interleaving; A and B may swap in reality. Record `COMMIT success` only after JDBC `commit()`/`TransactionTemplate` actually returns successfully—never fabricate unobserved milestones.

### 21.2. Structured Diagnostic Manifest

~~~json
{
  "schemaVersion": "stock-concurrency-it/v1",
  "runId": "illustrative-run",
  "testCase": "optimistic-two-writers",
  "attempt": 1,
  "sku": "it-stock-example",
  "database": {
    "engine": "PostgreSQL",
    "isolation": "READ_COMMITTED",
    "imageRef": "postgres:16-alpine"
  },
  "initial": {"available": 100, "version": 0},
  "actorA": {
    "readAvailable": 100,
    "readVersion": 0,
    "affectedRows": 0,
    "outcome": "VERSION_CONFLICT"
  },
  "actorB": {
    "readAvailable": 100,
    "readVersion": 0,
    "affectedRows": 1,
    "outcome": "COMMITTED"
  },
  "observedAfter": {"available": 90, "version": 1}
}
~~~

Sample values do not prove a real run. Real harnesses must populate observed values or `unknown/unavailable` when missing. Sensitive fields like JDBC passwords, connection strings with credentials, PII, or tokens must **never** enter CI artifacts.

### 21.3. Classifying Failures by First Divergence

| Symptom | Check First | Do Not Jump To |
|---|---|---|
| `bothRead.await` timeout | Worker exception, pool sizing, container readiness | "Lost update happened" |
| `Future.get` timeout | Lock wait, statement timeout, executor state | "Both deadlocked" |
| Both COMMITTED under CAS | Does version predicate exist? Did both read concurrently? | "PostgreSQL is broken" |
| Both `VERSION_CONFLICT` | Fixture version, third actor, `WHERE` predicate | "Optimistic locking doesn't work" |
| Final=80 yet only one COMMITTED | Triggers/third actor, transaction state | "Test passes because final dropped right" |
| Final=90/version=0 | Did UPDATE increment version? | "`@Version` covers bulk updates" |
| SQLSTATE `40001` | Isolation/snapshot conflict, retry policy | Normal `VERSION_CONFLICT` |
| SQLSTATE `40P01` | Lock ordering, transaction lengths | `UNIQUE` conflict |
| SQLSTATE `55P03` | `NOWAIT` holder, lock state | Insufficient stock |
| SQLSTATE `57014` | Statement timeout/cancel | Business conflict |
| API 409 yet loser outbox exists | Transaction scope, swallowed exception | "HTTP mapping is enough" |
| PASS alone, FAIL in suite | Shared SKU, context/container lifecycle | "Just random flakiness" |

### 21.4. Observing PostgreSQL Locks Properly

In isolated test databases, inspect `pg_stat_activity` and `pg_locks` to diagnose blocked queries, correlating via `application_name`/logical actor. Capture only needed metadata—never log raw SQL binds containing PII or use lock-wait timings as absolute correctness oracles. Diagnostics explain failures; **the oracle remains transaction outcomes and committed business state**.

## 22. Comprehensive Concurrency Test Matrix

| ID | Scenario | Outcome to Prove |
|---|---|---|
| CC-01 | Two sequential reservations from stock=100 | Both succeed, final 80 |
| CC-02 | Same snapshot, stale value write, no guard | **Bug demo:** both succeed, final 90 |
| CC-03 | Optimistic CAS same snapshot, no retry | One commit, one conflict, final 90/version=1 |
| CC-04 | Thread A/B winner flips | Winner-agnostic oracle holds |
| CC-05 | Atomic decrement, stock=100 | Both succeed, final 80/version=2 |
| CC-06 | Atomic decrement, stock=10 | One succeeds, one rejected, final 0 |
| CC-07 | Atomic decrement, stock=0 | Zero successes, non-negative |
| CC-08 | Holder `FOR UPDATE`, contender `NOWAIT` | SQLSTATE `55P03` |
| CC-09 | Holder normal `FOR UPDATE` | Contender waits, then reads new state |
| CC-10 | JPA `@Version`, separate persistence contexts | Stale entity cannot overwrite |
| CC-11 | JPQL/native bulk update bypassing `@Version` | Test catches missing guard |
| CC-12 | `TransactionTemplate` across two Spring worker threads | Two independent transactions |
| CC-13 | API optimistic conflict | One succeeds, one returns contract error code |
| CC-14 | API retry succeeds when stock suffices | Both succeed, final 80, no over-decrement |
| CC-15 | Duplicate `requestKey` | At most one reservation/effect |
| CC-16 | Transactional outbox on optimistic conflict | Loser emits zero committed events |
| CC-17 | Kafka duplicate `eventId` | Consumer applies one projection effect |
| CC-18 | `SERIALIZABLE` serialization failure | Rollback/`40001` when real outcome |
| CC-19 | Two-row lock order causing deadlock | `40P01` and zero partial business state |
| CC-20 | Pool size 1 with two-task barrier | Harness timeout classified accurately |
| CC-21 | One worker errors before barrier | Main opens latch, CI does not hang forever |
| CC-22 | Two parallel test methods with distinct SKUs | Zero cross-test state leakage |
| CC-23 | Observer queries after rollback/commit | Zero uncommitted/partial data seen |
| CC-24 | CI rerun flips winner | Still PASSES if invariants hold |
| CC-25 | Worker refuses to stop at cleanup | Live fixture preserved, diagnostics saved |

Not every repository needs all 25 cases. **Minimal critical set** for this lesson: CC-02 (bug demo), CC-03 (optimistic), CC-05/06 (atomic), CC-08 (lock), CC-12 (Spring transaction), and CC-13/16 when APIs/outboxes are present. Measure by behavior contracts rather than running huge suites with weak assertions.

## 23. Practice Exercises and Solutions

### Exercise A — Build a Race with Two JDBC Transactions

**Prompt:** on `stock_items`, spin up two workers, each reading `available=100, version=0` in its own transaction, awaiting a shared barrier, and updating with a version guard.

**Expected:** one `COMMITTED`, one `VERSION_CONFLICT`, final `90/version=1`. Do not mandate whether A or B wins.

**Hint:** `CountDownLatch(2)` for `bothRead`, `CountDownLatch(1)` for `releaseWrites`; separate `Connection` with `setAutoCommit(false)` and timeouts per worker; fresh observer connection.

### Exercise B — Prove a Lost Update

**Prompt:** replace the optimistic query with `UPDATE stock_items SET available = ? WHERE sku = ?` using the stale-read value.

**Illustrative expectation:** both commit leaving 90 instead of 80. Write a regression assertion expressing "two successes must subtract 20" so broken code FAILS.

**Follow-up:** why doesn't `CHECK (available >= 0)` catch this? Because 90 is locally valid yet wrong for the overall workflow.

### Exercise C — Switch to Atomic Conditional Update

**Prompt:** use `available = available - :quantity` and `available >= :quantity` in a single `UPDATE`, without pre-selecting to compute an absolute value.

**Case 1:** 100, two requests of 10 → final 80, both accepted.

**Case 2:** 10, two requests of 10 → final 0, one accepted.

**Case 3:** 0, two requests of 1 → final 0, none accepted.

**Hint:** inspect affected rows/`RETURNING` and transaction commit; never report accepted if the statement succeeded yet commit rolled back.

### Exercise D — Test Pessimistic `NOWAIT`

**Prompt:** transaction A holds `SELECT ... FOR UPDATE` on a row; transaction B executes `SELECT ... FOR UPDATE NOWAIT` while A stays open.

**Expected:** B receives `55P03` and rolls back; A is released via latch in `finally`.

**Trap:** never require both A and B to acquire locks before one shared barrier. B cannot count down while blocked on A's lock.

### Exercise E — Integrate JPA `@Version`

**Prompt:** define an entity with `@Version` and execute two independent service calls reading the same entity version. Observe the optimistic locking exception at flush/commit.

**Solution:** give each thread its own transaction/persistence context through the Spring proxy; never share `EntityManager` and never annotate the test method `@Transactional` expecting child workers to join cleanly. After failure, query via a fresh observer transaction.

### Exercise F — API 409 Yet DB Side Effect Remains

**Prompt:** competing requests A/B yield one 201 and one 409, yet a query reveals an outbox row for the loser.

**Question:** can this PASS?

**Answer:** no. HTTP error mapping alone is insufficient; stock, reservation, and outbox must share transaction/rollback atomicity. Assert zero committed loser side effects. If Kafka published pre-commit, switch to transactional outbox.

### Exercise G — Retries and Unknown Outcomes

**Prompt:** a client times out when the server may have committed a reservation. The client retries with the same request key, yet the app decrements stock again.

**Solution:** unique `request_key`/idempotency record returning the prior outcome or reconciling; never generate a fresh key. Query committed stock/reservation/outbox after both attempts and assert one business effect.

### Exercise H — CI Timeouts Only When Parallelism Is Enabled

**Prompt:** passes alone, times out at `bothRead.await` when run in parallel.

**Investigation checklist:** does pool max size allow at least two connections? Did the fixture commit? Did worker B throw before counting down? Did another test delete the row? Did a Spring context/container stop early? Are `statement_timeout` and Docker CPU sufficient?

**Conclusion:** timeout indicates a **failed test precondition**, not an optimistic conflict.

### Exercise I — Two-SKU Deadlock

**Prompt:** A locks SKU-X then requests Y; B locks Y then requests X. Use barriers to force this interleaving inside an isolated PostgreSQL test container.

**Expected:** PostgreSQL can return `40P01` and roll back one transaction; afterward, zero partial business effects remain. Fix: lock SKUs in a consistent global order, retrying transactions from the start when safe.

### Exercise J — Evaluate Three Strategies

Given `stock=100` and two requests subtracting 10, compare outcomes across: stale overwrite, optimistic CAS without retry, and atomic conditional decrement. Identify which uses one `UPDATE`, which produces a business conflict, and how tests stay winner-agnostic.

**Solution:** respectively `(2 successes, wrong final 90)`, `(1 success + 1 conflict, valid no-retry final 90)`, `(2 successes, final 80)`. Never check only final stock if the API reports the wrong number of successes.

### Exercise K — Bonus: Multi-Row Transfer

**Prompt:** transfer 5 units from SKU-X to SKU-Y in one transaction while two workers execute X→Y and Y→X concurrently.

**Requirements:** lock rows in consistent order, no negative stock, total inventory invariant, finite timeouts. If the database raises a deadlock, roll back/retry per policy with zero partial updates.

## 24. Submission and CI Integration Checklist

### 24.1. Transaction and Fixture Preconditions

- [ ] Test documents business contract and final invariants.
- [ ] Both workers use **two independent JDBC Connections** or Spring-managed transactions/persistence contexts.
- [ ] Unique `sku` fixture created per test and committed before workers start.
- [ ] Real database runs on an appropriate PostgreSQL Testcontainers version.
- [ ] Test isolation level is configured/recorded and matches target.
- [ ] Connection pool supports at least two concurrent transactions.
- [ ] Never use mocked repositories or H2 to claim PostgreSQL lock semantics.

### 24.2. Triggering Conflicts

- [ ] Barrier forces **both to read the old version before updating**.
- [ ] `bothRead` and `releaseWrites` enforce timeouts and `finally` release.
- [ ] Never use `Thread.sleep` as race proof.
- [ ] Never place a barrier after both must acquire the same exclusive row lock.
- [ ] Tests never assume thread A or B wins.
- [ ] If using `@Version`, no JPQL/native bulk updates bypass the guard unintentionally.

### 24.3. Oracles and Commits

- [ ] Test distinguishes `COMMITTED`, `VERSION_CONFLICT`, SQLSTATE errors, and `TIMEOUT`.
- [ ] Optimistic no-retry: one success, one conflict, final `90`/`version=1`.
- [ ] Atomic decrement from 100: both succeed, final `80`/`version=2`.
- [ ] Insufficient stock: zero overselling/negative quantities.
- [ ] Observer queries **after** both futures finish on a fresh connection/transaction.
- [ ] Statement `updateCount` is never treated as commit before `commit()`.
- [ ] Failed PostgreSQL transactions are rolled back before subsequent queries.
- [ ] API status/error codes reflect true outcomes without masking partial side effects.

### 24.4. Messaging, Cleanup, and CI

- [ ] When outbox exists, winner event commits with stock/reservation; loser leaves zero committed events.
- [ ] Kafka consumer completion is awaited by `eventId`, never inferred from producer ack.
- [ ] Duplicates/retries keep `requestKey`/`eventId` idempotent without double-decrementing stock.
- [ ] Cleanup deletes only owned SKUs/rows after related workers/listeners terminate.
- [ ] Never reset/kill shared containers, truncate global tables, or delete shared topics.
- [ ] Timeouts, SQLSTATE, initial snapshots, update counts, commit/rollback, and final state are logged with redaction.
- [ ] CI preserves first-failure artifacts if reruns PASS.
- [ ] Never claim total determinism; barriers control only one interleaving milestone.
- [ ] Illustrative code is adapted to your app's versions, schema, migrations, and transaction policies before executing.

### 24.5. Practice Grading Levels

| Level | Learner Demonstrates |
|---|---|
| Basic Pass | Two real transactions, proper barrier, lost-update demo |
| Good Pass | Optimistic CAS: 1 commit/1 conflict, accurate committed final state |
| Deep Pass | Compares atomic decrement and `NOWAIT`, handles SQLSTATE/rollbacks |
| Production Ready | Spring service/API contracts, outbox/idempotency, and CI isolation |
| Needs Improvement | Uses sleeps with two threads, asserts no exception, or queries uncommitted state |

## 25. Summary

**Reproducing update conflicts with two concurrent transactions is a lesson in transaction boundaries and oracle quality**, not merely "running two threads at once". A proper integration test opens two real connections/transactions, forces both to read the same version before writing, lets PostgreSQL schedule locks naturally, and then observes **who committed, who conflicted, and what final state persisted**.

Three key outcomes to remember:

- **Unprotected stale overwrite:** both transactions can commit, corrupting final stock (lost update).
- **Optimistic CAS without retry:** one commits, one conflicts, final stock matches **one successful operation**.
- **Atomic conditional UPDATE:** both succeed when stock allows, or one is rejected when depleted; the no-overselling invariant always holds.

When bringing this test into Spring Boot, JUnit, Testcontainers, and CI, attend to transaction proxies, connection pools, committed fixtures, async side effects/outboxes, and owner-scoped cleanup. Barriers create **reproducible contention conditions**, while winner-agnostic outcome and committed-state assertions keep tests stable even when winners flip. That is how you build regression tests that genuinely protect data against concurrency races instead of padding sleeps and timeouts.
