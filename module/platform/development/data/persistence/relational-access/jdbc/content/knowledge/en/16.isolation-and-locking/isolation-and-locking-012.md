# Verifying Isolation Using Multiple Independent Connections

In JDBC, **isolation** determines which changes from concurrent transactions a transaction can observe. Calling `Connection.setTransactionIsolation(...)` only asks the driver/DBMS to apply an isolation level; to see how the system actually behaves, you must open **at least two independent connections**, explicitly coordinate the order of reads, writes, `commit`, and `rollback`, and inspect the final state.

This lesson belongs to the **Isolation and Locking** chapter of the **JDBC** module. The examples use standard `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` APIs to verify dirty reads, non-repeatable reads, phantom reads, write conflicts, and cases where transactions block or abort due to serialization.

After this lesson, you will be able to:

- Set up two independent JDBC sessions, avoiding sharing one `Connection` or a framework-managed transaction.
- Build repeatable operation schedules to verify visibility across transactions.
- Distinguish the **configured** isolation level from observed behavior on each DBMS.
- Use threads, latches/barriers, and timeouts when tests may encounter lock waits.
- Write integration tests with isolated fixtures, exact transaction boundaries, and reliable cleanup.
- Interpret blocking, deadlocks, or serialization failures as part of isolation behavior.

## 1. Why Is One Connection Not Enough?

A `Connection` normally represents one transaction context at a time. When `autoCommit=false`, SQL statements on the same connection join the same transaction until `commit()` or `rollback()`.

~~~java
connection.setAutoCommit(false);
updateAmount(connection, 9001L, new BigDecimal("200.00"));
BigDecimal value = readAmount(connection, 9001L);
connection.rollback();
~~~

If `value` reflects the uncommitted update, that is **a transaction reading its own changes**. This is not a dirty read because no other transaction is involved.

Verifying isolation requires at least two concurrently open connections:

~~~mermaid
sequenceDiagram
    participant A as Connection A / Transaction A
    participant DB as Database
    participant B as Connection B / Transaction B
    A->>DB: SELECT amount (read 1)
    B->>DB: UPDATE amount
    B->>DB: COMMIT
    A->>DB: SELECT amount (read 2)
    A->>DB: ROLLBACK
    Note over A,B: Compare A's two read results
~~~

In Java:

~~~java
try (Connection reader = dataSource.getConnection();
     Connection writer = dataSource.getConnection()) {
    // Two connections are borrowed concurrently.
    // Transactions A and B must have independent DB sessions.
}
~~~

A `DataSource` using a connection pool must allow at least two active connections. `reader != writer` only proves two distinct Java objects, **not two separate physical sessions** across every proxy/transaction manager. For deep verification, query the session ID using SQL **specific to the DBMS under test** and verify both connections stay open. In environments with a transaction manager, prevent two `getConnection()` calls from enrolling in the same framework-managed transaction.

**A single Java thread can coordinate two connections** if SQL statements do not block each other. For operations that may wait on locks, at least two threads or an equivalent coordination mechanism are needed.

## 2. Four Isolation Levels and Phenomena

JDBC defines common levels via constants on `java.sql.Connection`:

| JDBC Level | Dirty read | Non-repeatable read | Phantom read | Typical meaning |
| --- | --- | --- | --- | --- |
| `TRANSACTION_READ_UNCOMMITTED` | Possible | Possible | Possible | May see uncommitted data, if permitted by the DBMS |
| `TRANSACTION_READ_COMMITTED` | Prevented | Possible | Possible | Each read may see newly committed versions |
| `TRANSACTION_REPEATABLE_READ` | Prevented | Prevented | Possible per traditional standard | Keeps values of read rows stable |
| `TRANSACTION_SERIALIZABLE` | Prevented | Prevented | Prevented | Outcome of committed transactions is equivalent to a serial order |

This is a **conceptual model and minimum set of guarantees**, not a rigid prediction for every DBMS. PostgreSQL, MySQL InnoDB, SQL Server, Oracle, and SQLite have distinct locking/MVCC strategies. Some levels map to stronger mechanisms or provide additional snapshot modes.

Terms:

- **Dirty read:** B reads A's **uncommitted** change. A rolls back, leaving B having seen a value that was never committed.
- **Non-repeatable read:** A reads the same row twice within one transaction; between the two reads, B commits an update to that row; A's read result changes.
- **Phantom read:** A re-runs the same filtered query; B commits an insert/delete or modification sufficient to change A's **result set**.
- **Serialization anomaly:** concurrent transactions produce a state not equivalent to any valid serial execution schedule. A common example is **write skew**.

**"Possible" does not mean "guaranteed to happen".** Seeing no dirty reads at `READ_UNCOMMITTED` does not necessarily mean the test is wrong; some DBMSs do not allow dirty reads even when accepting that constant. Conversely, some DBMSs prevent phantoms even at `REPEATABLE_READ` using snapshots.

## 3. Preparing the Test Environment

Use a **test database**, ideally matching the production DBMS/driver/version. Create tables before beginning experiments, because some DBMSs auto-commit on DDL:

~~~sql
CREATE TABLE isolation_probe (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(12, 2) NOT NULL
);
~~~

Initialize committed data:

~~~sql
INSERT INTO isolation_probe (id, amount)
VALUES (9001, 100.00);
~~~

After the test, close/roll back any open transactions and clean up the fixture:

~~~sql
DELETE FROM isolation_probe WHERE id = 9001;
~~~

Each test should use dedicated IDs or its own database/schema, and reset fixtures **before** re-running. Never run tests that intentionally hold locks on production data.

Conditions to verify:

1. Both connections point to the **same database/schema**, yet on **two independent sessions**.
2. The fixture has **committed** before transaction A performs its first read.
3. Select the isolation level **before executing SQL in the transaction**. Some drivers/DBMSs forbid changing isolation inside an open transaction.
4. Set `autoCommit(false)` before verification operations. If A auto-commits after its first read, the two reads are no longer in the same transaction.
5. Do not use ORM/application caches or lagging read replicas when verifying the database directly.
6. Every test has cleanup and timeouts; tests must never hold locks indefinitely.

### Checking Driver Support

~~~java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import javax.sql.DataSource;

try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData md = connection.getMetaData();

    if (!md.supportsTransactions()) {
        throw new IllegalStateException("Transactions not supported");
    }

    int requested = Connection.TRANSACTION_READ_COMMITTED;

    if (!md.supportsTransactionIsolationLevel(requested)) {
        throw new IllegalStateException(
                "READ_COMMITTED not advertised as supported");
    }

    connection.setTransactionIsolation(requested);
    int reported = connection.getTransactionIsolation();
    System.out.println("JDBC reported isolation = " + reported);
}
~~~

`getTransactionIsolation()` reflects the configuration reported by the driver. **It does not by itself prove** visibility behavior or locking strategy inside the DBMS. The actual experiments below are still required.

## 4. Experiment 1: Non-Repeatable Read

Suppose the fixture has `id=9001, amount=100.00`.

Test schedule:

~~~text
Transaction A (reader)             Transaction B (writer)
----------------------------       ------------------------------
BEGIN, READ_COMMITTED
SELECT amount -> 100.00
                                   BEGIN, READ_COMMITTED
                                   UPDATE amount = 150.00
                                   COMMIT
SELECT amount -> ? (A not ended)
ROLLBACK
~~~

If A reads `100.00` first and `150.00` next, a non-repeatable read has been **observed**. B committing before the second read is essential; if B has not committed, the scenario being tested is a dirty read instead.

### 4.1. JDBC Test Repository

This Java 8+ example works with a preconfigured `DataSource` and the `isolation_probe` table already created.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class IsolationProbe {
    private final DataSource dataSource;

    public IsolationProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public static final class Observation {
        public final BigDecimal first;
        public final BigDecimal second;

        public Observation(BigDecimal first, BigDecimal second) {
            this.first = first;
            this.second = second;
        }

        public boolean changed() {
            return first.compareTo(second) != 0;
        }
    }

    public Observation observeReadCommitted(
            long id, BigDecimal nextValue) throws SQLException {

        Objects.requireNonNull(nextValue);

        // Keep both A and B open concurrently from start to finish.
        try (Connection a = dataSource.getConnection();
             Connection b = dataSource.getConnection()) {

            int level = Connection.TRANSACTION_READ_COMMITTED;
            if (!a.getMetaData()
                  .supportsTransactionIsolationLevel(level)) {
                throw new IllegalStateException(
                        "Driver does not advertise READ_COMMITTED");
            }

            // Set isolation before starting transactions.
            a.setTransactionIsolation(level);
            b.setTransactionIsolation(level);
            a.setAutoCommit(false);
            b.setAutoCommit(false);

            try {
                // A reads initial value.
                BigDecimal first = readAmount(a, id);

                // B writes and commits on a separate connection.
                int affected = updateAmount(b, id, nextValue);
                if (affected != 1) {
                    throw new SQLException(
                            "Fixture does not have exactly one row");
                }
                b.commit();

                // A, still in the old transaction, reads a second time.
                BigDecimal second = readAmount(a, id);
                a.rollback(); // End read transaction.

                return new Observation(first, second);

            } catch (SQLException | RuntimeException failure) {
                try {
                    a.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                try {
                    b.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static BigDecimal readAmount(
            Connection c, long id) throws SQLException {

        String sql = "SELECT amount FROM isolation_probe WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing fixture");
                }
                BigDecimal value = rs.getBigDecimal("amount");
                if (value == null) {
                    throw new SQLException("Unexpected NULL amount");
                }
                return value;
            }
        }
    }

    private static int updateAmount(
            Connection c, long id, BigDecimal value)
            throws SQLException {

        String sql = "UPDATE isolation_probe SET amount = ? "
                   + "WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, value);
            ps.setLong(2, id);
            return ps.executeUpdate();
        }
    }
}
~~~

Example usage after the fixture `(9001, 100.00)` has committed:

~~~java
IsolationProbe probe = new IsolationProbe(dataSource);
IsolationProbe.Observation observed =
        probe.observeReadCommitted(
                9001L, new BigDecimal("150.00"));

System.out.println(observed.first);  // Example: 100.00
System.out.println(observed.second); // Example: 150.00
System.out.println(observed.changed()); // Example: true
~~~

**Notes on the example:**

- `a` and `b` are **two concurrently open connections**. Two Java threads are not needed for this scenario if the SQL statements do not block.
- `a` reads twice with `autoCommit=false` and no `commit`/`rollback` in between. Closing `ResultSet` does **not** commit the transaction.
- `b.commit()` makes B's change visible according to isolation policy; `a.rollback()` ends A without modifying the data B committed.
- The method **leaves a committed update** in the fixture. Tests must reset data back to `100.00` or delete the fixture after closing connections.
- `BigDecimal.compareTo` compares numeric value; `equals` can give a different result if scales differ.
- The method handles rollback on errors on a **best-effort** basis. If `b.commit()` already succeeded and A later fails, `b.rollback()` cannot undo the committed update. If commit encounters a network error, commit status may be undetermined and require separate verification.

Some isolation levels/DBMSs use read locks held until transaction end. In that case B may be blocked by A, preventing a **single-threaded** script from reaching `a.rollback()`. For `REPEATABLE_READ`, `SERIALIZABLE`, or locking reads, use two threads and timeouts as in section 8.

### 4.2. Interpreting Observations Properly

| A's Outcome | Interpretation |
| --- | --- |
| `100.00 → 150.00` | Observed a non-repeatable read |
| `100.00 → 100.00` | No non-repeatable read seen in this run; could be due to snapshots/locks/stronger isolation |
| B blocks before commit | Measure waits/locks and change coordination design |
| A/B aborted with serialization error | DBMS may have protected isolation by aborting a transaction |
| A fails with connection/statement error | JDBC execution error, insufficient evidence regarding visibility |

`READ_COMMITTED` generally permits re-reads to see newly committed data, yet **does not force** every run to return different values. When reporting results, record isolation level, driver, DBMS, SQL form, and commit timing.

## 5. Experiment 2: Dirty Read

Initial committed value is `100.00`. A updates to `999.00` without committing. B reads right during that interval. A rolls back.

~~~mermaid
sequenceDiagram
    participant A as Transaction A
    participant B as Transaction B
    A->>A: UPDATE amount = 999.00 (uncommitted)
    B->>B: SELECT amount
    Note over B: If 999.00 is seen, B read dirty data
    A->>A: ROLLBACK
    Note over A,B: True committed value remains 100.00
~~~

Configure B with `TRANSACTION_READ_UNCOMMITTED` if supported by the driver/DBMS; A can use an appropriate level. Read with parameterized SQL, never reusing connection A for B.

**If B reads `999.00` before A commits, and A then rolls back, that is proof of a dirty read.** If B reads `100.00` or must wait, you cannot conclude the isolation level was misconfigured. For example, PostgreSQL applies `READ_COMMITTED` semantics when `READ_UNCOMMITTED` is requested.

Because B may be blocked by A, run B on a separate thread with a timeout. If using one thread and invoking B's `SELECT` while A holds a write lock, no thread can reach A's `rollback()`, hanging the test.

## 6. Experiment 3: Phantom Read

A phantom occurs when **the set of rows matching a predicate** changes between two reads inside the same transaction.

Add committed fixtures:

~~~sql
INSERT INTO isolation_probe (id, amount)
VALUES (9101, 100.00), (9102, 200.00);
~~~

Scenario:

~~~text
Transaction A                         Transaction B
---------------------------------     -----------------------------
BEGIN
SELECT COUNT(*) WHERE amount >= 150
=> 1
                                      BEGIN
                                      INSERT (9103, 300.00)
                                      COMMIT
SELECT COUNT(*) WHERE amount >= 150
=> 2 (if phantom appears)
ROLLBACK
~~~

JDBC counting helper:

~~~java
static long countMatching(
        Connection connection, BigDecimal threshold)
        throws SQLException {

    String sql = "SELECT COUNT(*) AS total "
               + "FROM isolation_probe WHERE amount >= ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        ps.setBigDecimal(1, threshold);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new SQLException("Missing COUNT result");
            }
            return rs.getLong("total");
        }
    }
}
~~~

Both counts must run on **connection A and inside the same transaction A**, with the same `150.00` parameter. B must **commit** before the second count. Never run other tests concurrently sharing `isolation_probe` and the same filter range, as external test data can create false phantoms.

Important differences:

- PostgreSQL `REPEATABLE_READ` relies on a consistent snapshot, so two `SELECT` queries typically continue seeing the same result set.
- MySQL InnoDB `REPEATABLE_READ` typically keeps a snapshot for plain `SELECT`s; `SELECT ... FOR UPDATE` is a locking read with potentially different semantics.
- SQL Server `REPEATABLE_READ` may hold locks on rows read without locking the entire value range; phantoms can appear in that case.
- `SERIALIZABLE` may block B's insert or abort a transaction. Tests must record commit outcomes **and errors**, not just COUNT values.

For levels using range locks, use **two independent threads and timeouts** to avoid A waiting for B to commit while B waits on A's lock.

## 7. Verifying Write Conflicts: Lost Update and Write Skew

The three read anomalies above are not enough to prove the system protects every business constraint.

### Lost Update

Two transactions read `stock=10` and both compute `stock-1` in Java:

~~~text
A SELECT stock -> 10
B SELECT stock -> 10
A UPDATE stock = 9
A COMMIT
B UPDATE stock = 9
B COMMIT
Final result = 9, even though two stock deductions occurred.
~~~

This is a lost update example **if the DBMS permits both to commit**. On some DBMSs/isolation levels, B may block or abort with a conflict error. The test must capture **both the written result and commit status** of both transactions.

Risk can be reduced with an atomic update SQL statement:

~~~sql
UPDATE products
SET stock = stock - 1
WHERE product_id = ? AND stock > 0;
~~~

Or using optimistic locking:

~~~sql
UPDATE products
SET stock = ?, version = version + 1
WHERE product_id = ? AND version = ?;
~~~

After the `UPDATE`, check `executeUpdate() == 1`. A result of `0` means the condition no longer holds or the row disappeared; the business layer decides to retry by **re-reading and recomputing**, rather than unconditionally overwriting with stale values.

### Write Skew

Suppose table `doctor_on_call` has the rule **at least one doctor on call**. Initially A and B are both on call.

~~~text
T1 reads: two doctors on call
T2 reads: two doctors on call

T1 updates doctor A -> off duty
T2 updates doctor B -> off duty

If both T1 and T2 commit:
no doctor remains on call (invariant violated).
~~~

The two transactions update **two different rows**, so some snapshot isolation mechanisms allow both to commit. To verify, use a barrier forcing both T1 and T2 to **read the initial state before either writes**, then collect commit outcomes. Under a true `SERIALIZABLE` level, the DBMS can abort one of the two transactions instead of accepting the violating state.

Controlling conflicts via strong isolation, locking a shared entity, appropriate constraints, or business protocols must be grounded in the DBMS's capabilities. Merely raising isolation without testing real interleaving schedules is insufficient.

## 8. Concurrent Coordination and Preventing Hung Tests

If a statement might wait for a lock, sequential coordination on a single thread easily hangs indefinitely. Use two worker threads and `CountDownLatch` or `CyclicBarrier` to order operations.

Example two-latch coordination skeleton (SQL helpers must be implemented in the test):

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class InterleavingTest {
    public static void run(DataSource dataSource) throws Exception {
        CountDownLatch firstRead = new CountDownLatch(1);
        CountDownLatch writerDone = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Future<?> readerJob = executor.submit(() -> {
                try (Connection c = dataSource.getConnection()) {
                    c.setTransactionIsolation(
                            Connection.TRANSACTION_READ_COMMITTED);
                    c.setAutoCommit(false);

                    try {
                        readFixture(c, 9001L);
                        firstRead.countDown();

                        if (!writerDone.await(10, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Writer did not finish");
                        }
                        readFixture(c, 9001L);
                    } finally {
                        c.rollback();
                    }
                }
                return null;
            });

            Future<?> writerJob = executor.submit(() -> {
                if (!firstRead.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                            "Reader did not complete first read");
                }

                try (Connection c = dataSource.getConnection()) {
                    c.setTransactionIsolation(
                            Connection.TRANSACTION_READ_COMMITTED);
                    c.setAutoCommit(false);

                    try {
                        updateFixture(c, 9001L);
                        c.commit();
                        writerDone.countDown();
                    } catch (SQLException | RuntimeException failure) {
                        try {
                            c.rollback();
                        } catch (SQLException rollbackFailure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                        throw failure;
                    }
                }
                return null;
            });

            readerJob.get(15, TimeUnit.SECONDS);
            writerJob.get(15, TimeUnit.SECONDS);
        } finally {
            executor.shutdownNow();
        }
    }

    // readFixture / updateFixture: JDBC helpers using the
    // passed-in PreparedStatement and Connection.
}
~~~

This is an **illustrative skeleton**, not a runnable standalone program: you must add `readFixture`, `updateFixture`, and capture the two read outcomes. In a complete test, signal failure/completion via latches in `finally` branches so the peer thread does not wait pointlessly if a worker fails.

**Important:** `Future.get(timeout)` only bounds how long the coordinator thread **waits for the result**. It does not guarantee an SQL query waiting on a lock stops immediately when the Java thread is interrupted. Combine:

- `PreparedStatement.setQueryTimeout(seconds)` where supported by the driver.
- DBMS lock/statement timeouts and overall test timeouts.
- Statement cancellation/connection closure on timeout, plus data cleanup.
- Collecting outcomes from **both Futures**, including exceptions thrown by workers.

`Thread.sleep(...)` does not replace latches/barriers: on CI or loaded machines, waking up after a fixed duration does not prove the peer transaction reached the intended step.

| Goal | Primitive/strategy |
| --- | --- |
| B runs only after A's first read | `CountDownLatch` |
| A runs second read only after B commits | Latch signaled upon B's successful commit |
| Both A and B read before either writes | `CyclicBarrier` or two latches |
| Measure lock waiting | Dedicated worker + DBMS timeout |
| Measure serialization failures | Collect commit/rollback outcomes from both workers |

## 9. DBMS-Dependent Behavior

When comparing isolation levels, report **DBMS, version, configuration, and SELECT query form**. Never infer behavior solely from an isolation level name.

| DBMS | Notes for test design |
| --- | --- |
| **PostgreSQL** | `READ_UNCOMMITTED` behaves like `READ_COMMITTED`. `REPEATABLE_READ` uses snapshots so `SELECT` normally sees no phantoms. `SERIALIZABLE` can report SQLState `40001`. |
| **MySQL InnoDB** | `REPEATABLE_READ` typically uses snapshots for consistent reads; locking reads behave differently. Gap/next-key locks can cause blocking or prevent phantoms. |
| **SQL Server** | `READ_COMMITTED` may use locks or row versioning depending on `READ_COMMITTED_SNAPSHOT`. `SNAPSHOT` and `REPEATABLE_READ` are not the same mechanism. `SERIALIZABLE` may take range locks. |
| **Oracle Database** | `READ_COMMITTED` typically reads per-statement snapshots. `SERIALIZABLE` can detect conflicts and reject a transaction; do not assume all JDBC levels are supported identically. |
| **SQLite** | Journal/WAL, shared-cache, and transaction mode govern concurrent read/write capability. Two standard `:memory:` connections may point to two separate databases, breaking test assumptions. |

Also distinguish plain `SELECT` from `SELECT ... FOR UPDATE`. Locking reads may wait, fetch a fresher row version, or hold locks until transaction end depending on the DBMS. Never mix these read forms and conclude the isolation level changed.

## 10. Reading Errors as Part of Isolation Results

In concurrency tests, a transaction failing to commit is also meaningful data:

| Phenomenon | What to inspect |
| --- | --- |
| Query blocked | Who holds the lock? What are statement timeout/lock timeout set to? |
| Deadlock | Which transaction did the DBMS abort? What are the SQLState and retry mechanism? |
| Serialization failure | Which transaction was rejected? Should the **entire transaction** re-run? |
| Writer commits successfully | What does the reader see before/after commit? |
| Connection error | Is commit outcome undetermined? Is idempotency in place? |
| Rollback failed | Is the connection still usable? Does the pool discard broken sessions? |

`SQLException.getSQLState()` helps classify errors. SQLState `40001` often relates to serialization failures; `40P01` is PostgreSQL's deadlock code. Never assume all drivers/DBMSs use identical codes. When retrying, **open a new transaction, re-read the snapshot, and re-run the entire business logic**.

~~~java
for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        // Helper opens connection, runs transaction, commits/rolls back,
        // and closes connection before returning or throwing.
        executeCompleteBusinessTransaction(dataSource);
        break;
    } catch (SQLException ex) {
        if (!"40001".equals(ex.getSQLState()) || attempt == 3) {
            throw ex;
        }
        // Bounded backoff can be added in the orchestration layer.
    }
}
~~~

`executeCompleteBusinessTransaction` in the example is a hypothetical helper. If the transaction triggers external actions such as sending emails or processing payments, retries must apply idempotency and appropriate coordination. Never retry a standalone `UPDATE` if its logic depended on reads from an aborted transaction.

## 11. Integration Testing and Evaluation

An isolation test report should document:

| Item | Example |
| --- | --- |
| DBMS, version, and driver | PostgreSQL X, JDBC driver Y |
| Requested and reported levels | `TRANSACTION_READ_COMMITTED` |
| Snapshot/locking configuration | Active row-versioning or MVCC/lock mode |
| Initial fixture | `(9001, 100.00)` committed |
| Operation schedule | `A.SELECT1 → B.UPDATE → B.COMMIT → A.SELECT2` |
| A's outcome | `100.00 → 150.00` |
| B's outcome | Commit, timeout, deadlock, or serialization failure |
| Post-test state | Data reset, both transactions ended |

A solid test suite should include these cases:

1. **Non-repeatable read:** read twice in A, B commits in between; record both values and lock waits.
2. **Dirty read:** B attempts to read A's uncommitted data, then A rolls back; interpret per DBMS.
3. **Phantom:** repeat the same predicate in A; B inserts/deletes rows and commits; record result sets.
4. **Lost update:** both read the same initial value before updating; capture commit outcomes and final value.
5. **Write skew:** two transactions read the same multi-row invariant before updating two different rows.
6. **Serializable conflict:** create a conflicting schedule and observe the DBMS blocking/aborting to protect serializability.
7. **Timeout/deadlock:** tests complete within time bounds, cleanup leaves no open transactions.
8. **Connection pooling:** two connections borrowed concurrently; isolation/auto-commit reset per configuration upon return to pool.
9. **Repeatability:** each test uses its own fixture without relying on another test's run order.
10. **Final state:** inspect the table after both A and B finish, not only intermediate SELECTs.

### Common Mistakes

- **Using one connection:** two variables point to the same session; the test only checks read-your-writes.
- **Leaving auto-commit on for A:** the two reads belong to two separate transactions, so non-repeatable read cannot be confirmed.
- **Having B UPDATE without COMMIT:** tests dirty read, not committed changes.
- **Reusing dirty fixtures:** a previous test already changed data from `100.00` to `150.00`.
- **Using `sleep` for coordination:** unstable execution ordering, flaky results.
- **Waiting on writer commit on one thread while reader holds a lock:** the test can hang.
- **Assuming Future timeout stops SQL:** the driver may still be waiting on a lock.
- **Treating serialization failures as meaningless failures:** they may be the mechanism enforcing isolation.
- **Generalizing all DBMSs from one result:** MVCC usage, range locks, and default isolation differ.

## 12. Self-Practice Questions and Exercises

**Exercise 1 — Identify the flaw in the test.** Given the code:

~~~java
connection.setAutoCommit(false);
BigDecimal oldValue = readAmount(connection, 9001L);
updateAmount(connection, 9001L, new BigDecimal("200.00"));
BigDecimal newValue = readAmount(connection, 9001L);
connection.rollback();
~~~

Why does `oldValue` differing from `newValue` not prove a non-repeatable read?

**Exercise 2 — Design an execution schedule.** With two connections A and B, describe the complete steps to observe a dirty read. Must B read **before or after** A commits? What must A do afterward to prove the value B saw was dirty data?

**Exercise 3 — Finding phantoms.** A runs `SELECT COUNT(*) FROM isolation_probe WHERE amount >= 150` twice. B inserts a matching row. Where must `B.COMMIT` be placed and how many transactions must A's two SELECTs belong to?

**Exercise 4 — Explain the result.** A test at `REPEATABLE_READ` shows no phantoms while a test at `READ_COMMITTED` shows phantoms. Is this enough evidence to conclude every DBMS prevents phantoms at `REPEATABLE_READ`?

**Exercise 5 — Avoiding test deadlocks.** B is blocked by A's lock, yet the program waits for `B.commit()` before ending A. Why might the program fail to make progress? What should be used for coordination?

**Exercise 6 — Protecting invariants.** Two doctors are on call; two transactions both read sufficient staff and each toggles off a different doctor. How do you design the test schedule so both transactions definitely **read the initial data** before updating? Why is checking only successful UPDATE row counts insufficient?

**Suggested answers:** (1) Because the same transaction is reading its own uncommitted modification; (2) B reads while A has not committed, and A rolls back afterward; (3) B commits between two SELECTs inside one transaction A; (4) No, you must specify the DBMS, isolation level, and SELECT form; (5) Use two threads, latches/barriers, and DBMS timeouts; (6) Use a barrier after the read phase, then check both commit outcomes and the final invariant.

**Key Principle to Remember:** Verifying isolation in JDBC means building a **controlled execution schedule across multiple transactions on multiple independent connections**, maintaining clear commit/rollback boundaries, measuring observed data as well as locks and errors, and comparing against DBMS semantics. A single `setTransactionIsolation` call or re-reading on the same connection **cannot substitute** for this experiment.
