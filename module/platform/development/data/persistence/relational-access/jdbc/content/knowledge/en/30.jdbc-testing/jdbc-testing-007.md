# Testing Isolation and Contention with Multiple Connections

A `SELECT` or `UPDATE` that behaves properly with a single user **does not prove** a JDBC application works when multiple transactions read and write concurrently. **Lost updates**, *non-repeatable reads*, *phantom reads*, lock waits, and deadlocks normally surface only when there are **at least two independent physical `Connection`s** whose operations interleave in a specific schedule.

In the **JDBC Testing** chapter, this lesson explains how to build **controlled integration tests** for transaction isolation and relational contention. We use `DataSource`, `Connection.setTransactionIsolation()`, `setAutoCommit(false)`, `PreparedStatement`, `ResultSet`, `commit()`, `rollback()`, and `CountDownLatch` for concurrent runs. The goal is verifying **actual DBMS and JDBC driver behavior**, without assuming every database engine implements isolation levels identically.

> **Principle:** Two Java variables referencing the same `Connection` do not create two independent transactions. Each side of the test must borrow **its own `Connection`** from `DataSource`, verify the actual isolation setting, and terminate transactions explicitly.

## 1. Isolation Testing Differs from Repository Unit Testing

In unit tests, we can mock `DataSource`, `Connection`, and `PreparedStatement` and stub `executeUpdate()` to return `1`. That verifies result handling and error branches, yet **never checks real locks, snapshots, or write conflicts**.

| Test Type | What It Checks | What You Cannot Conclude From It |
| --- | --- | --- |
| Unit test with JDBC mocks | Whether code issues right SQL, binds parameters, handles counts and exceptions. | Whether the DBMS blocks dirty reads, detects deadlocks, rolls back, or serializes transactions. |
| Single-`Connection` integration test | SQL, table constraints, type mappings, basic commit/rollback. | Behavior when two transactions contend on the same rows. |
| **Two-or-more-`Connection`** integration test | Visibility per transaction, lock waits, write conflicts, retries after abort. | Automatically representing every DBMS, isolation level, or production load. |
| Multi-request/connection load test | Throughput, latency, pool exhaustion, lock waits, and deadlocks under load. | That specific interleavings occurred as intended. |

Prefer the **exact DBMS and driver version** used in deployment. In-memory databases are handy for quick unit/integration checks, yet their MVCC, locks, transactions, and SQL types can differ from real PostgreSQL, MySQL, SQL Server, or Oracle. Use a dedicated integration test DB or isolated DB container; never run mutating tests against production.

## 2. Preparing Test Tables and Data

To keep scenarios readable, use a small accounts table:

```sql
CREATE TABLE test_accounts (
    id BIGINT PRIMARY KEY,
    balance INTEGER NOT NULL,
    version INTEGER NOT NULL
);

INSERT INTO test_accounts (id, balance, version)
VALUES (1, 100, 0);

INSERT INTO test_accounts (id, balance, version)
VALUES (2, 200, 0);
```

This initialization SQL **illustrates setup on an empty test database**. Table-creation and teardown syntax depend on the DBMS. In the checks below, `id=1` starts with `balance=100`, `version=0`. Having two rows enables two-lock contention in deadlock exercises.

Before **each** test, restore the baseline rows and avoid running tests that mutate the same table concurrently:

```sql
UPDATE test_accounts
SET balance = 100, version = 0
WHERE id = 1;

UPDATE test_accounts
SET balance = 200, version = 0
WHERE id = 2;
```

If you need fully independent tests that run in parallel, give each test **its own schema or database** instead of sharing two fixed rows. Seeded fixtures must be committed **before** opening transactions A and B; never leave a setup transaction uncommitted and expect another connection to see it.

### Elements of a Trustworthy Isolation Test

1. **Stable fixture:** create tables, seed rows, and confirm initial values.
2. **Separate connections:** `DataSource` must supply at least two concurrent connections; avoid max pool size 1.
3. **Verified isolation:** inspect `DatabaseMetaData.supportsTransactionIsolationLevel(...)` and `getTransactionIsolation()` after configuring.
4. **Explicit schedule:** document A reads, B writes, B commits, A re-reads; use latches/barriers rather than `Thread.sleep()` when running concurrently.
5. **Scoped assertions:** distinguish "allowed to occur" from "required to occur" under the DBMS contract.
6. **Reliable cleanup:** `commit`/`rollback`, close `ResultSet`/`Statement`/`Connection`, and reset fixtures; attach rollback failures with `addSuppressed` if needed.

## 3. Distinguishing Anomalies When Two Transactions Interleave

| Phenomenon | Simple Schedule | Question to Test |
| --- | --- | --- |
| **Dirty read** | B modifies a row **without committing**; A reads it. | Does A observe B's uncommitted data? |
| **Non-repeatable read** | A reads a row; B updates and commits; A re-reads **the same row** in transaction A. | Did the second read return a changed value? |
| **Phantom read** | A counts rows matching `WHERE`; B inserts a matching row and commits; A recounts. | Did the matching row set change? |
| **Lost update** | A and B both read `balance=100`, then write values computed from the stale read. | Was one writer's update silently overwritten? |
| **Write-write conflict** | Two transactions attempt to modify the same row or lock rows in conflicting order. | Does one wait, abort, hit serialization failure, or deadlock? |
| **Write skew** | Two transactions read a shared aggregate condition, yet update **two different rows**. | Can a cross-row invariant break despite disjoint row writes? |

### Common JDBC Isolation Constants

| JDBC Constant | Value | What to Remember When Testing |
| --- | ---: | --- |
| `Connection.TRANSACTION_READ_UNCOMMITTED` | `1` | Allows dirty reads per standard model, though a DBMS may enforce stronger behavior. |
| `Connection.TRANSACTION_READ_COMMITTED` | `2` | Prevents uncommitted reads; non-repeatable reads may appear depending on DBMS/locking. |
| `Connection.TRANSACTION_REPEATABLE_READ` | `4` | Prevents certain read changes within a transaction, yet lock/MVCC mechanics and phantom prevention vary by DBMS. |
| `Connection.TRANSACTION_SERIALIZABLE` | `8` | Targets equivalence to some serial order; may **block** or **abort one transaction** to preserve correctness. |

`Connection.TRANSACTION_NONE` indicates the DBMS does not support transactions and is **not an isolation level for normal concurrency tests**.

**Crucial note:** never write tests asserting "`REPEATABLE_READ` must always allow phantoms" or "`READ_UNCOMMITTED` must always expose dirty data." These levels define minimum guarantees and/or DBMS-provided behavior; some engines use MVCC to prevent phantoms even at `REPEATABLE_READ`, or treat `READ_UNCOMMITTED` like `READ_COMMITTED`. Consult DBMS documentation and test on the actual engine.

## 4. A/B Scenario: Re-Reading the Same Row at READ_COMMITTED

Suppose `test_accounts.id=1` starts with `balance=100`. Schedule:

| Step | Connection A | Connection B | Committed DB Value |
| ---: | --- | --- | ---: |
| 1 | Set `READ_COMMITTED`, `autoCommit=false`. | Idle. | 100 |
| 2 | `SELECT balance WHERE id=1` → typically 100. | — | 100 |
| 3 | Keep transaction A open. | `UPDATE balance=balance+10 WHERE id=1`, commit. | 110 |
| 4 | Re-`SELECT` same row in transaction A. | — | 110 |
| 5 | `rollback()` / finish A. | — | 110 |

If the DBMS implements `READ_COMMITTED` using statement-level snapshots, A typically observes `100` then `110`. This is an example of a **non-repeatable read** permitted at this level. Engines with stronger locking or semantics may prevent this exact schedule; if B blocks waiting on A's lock, **do not treat that timeout as a JDBC failure**. Apply assertions matching the DBMS under test.

Corresponding diagram:

```mermaid
sequenceDiagram
    participant A as Connection A
    participant DB as Database
    participant B as Connection B
    A->>DB: setAutoCommit(false); SELECT id=1
    DB-->>A: balance=100
    B->>DB: UPDATE id=1 balance=balance+10
    B->>DB: COMMIT
    A->>DB: Second SELECT id=1
    DB-->>A: balance per A's isolation
    A->>DB: ROLLBACK (ends only transaction A)
```

**Test check:** `rollback()` on A never undoes B's committed `UPDATE`, because they are **two separate transactions**.

## 5. Complete Java Example: Observing Two Connections and Preventing Lost Updates

This example includes two integration probes:

- `observeReadCommitted(1)`: opens a transaction on A, B runs an auto-committed `UPDATE`, A reads again and returns both observed values.
- `simulateOptimisticConflict(1)`: A and B both read `version=0` before writing; A advances `version` to 1, while B uses the stale version in `WHERE` and must observe `0` updated rows.

The code expects the table from Section 2 to be reset and `DataSource` connected to the test DB:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcIsolationProbe {
    private final DataSource dataSource;

    public JdbcIsolationProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public ReadPair observeReadCommitted(long id) throws SQLException {
        try (Connection a = dataSource.getConnection();
             Connection b = dataSource.getConnection()) {
            requireAutoCommit(a);
            requireAutoCommit(b);
            DatabaseMetaData db = a.getMetaData();
            int level = Connection.TRANSACTION_READ_COMMITTED;
            if (!db.supportsTransactionIsolationLevel(level)) {
                throw new SQLFeatureNotSupportedException(
                        "DB does not support READ_COMMITTED");
            }

            int originalIsolation = a.getTransactionIsolation();
            a.setTransactionIsolation(level);
            a.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                int first = readRow(a, id).balance;
                // B is autoCommit=true: UPDATE runs as its own transaction.
                int changed = increaseBalance(b, id, 10);
                if (changed != 1) {
                    throw new SQLException("Failed to update test row");
                }
                int second = readRow(a, id).balance;

                // A only read, so roll back to end the short transaction.
                a.rollback();
                transactionEnded = true;
                return new ReadPair(first, second);
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    a.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            } finally {
                // Only reset settings after the transaction has ended.
                if (transactionEnded) {
                    try {
                        a.setAutoCommit(true);
                        a.setTransactionIsolation(originalIsolation);
                    } catch (SQLException resetError) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
            }
        }
    }

    public ConflictResult simulateOptimisticConflict(long id)
            throws SQLException {
        try (Connection a = dataSource.getConnection();
             Connection b = dataSource.getConnection()) {
            requireAutoCommit(a);
            requireAutoCommit(b);

            Row initialA = readRow(a, id);
            Row initialB = readRow(b, id);

            // B keeps the stale version read before A committed.
            int changedA = updateWithVersion(
                    a, id, initialA.balance + 10, initialA.version);
            int changedB = updateWithVersion(
                    b, id, initialB.balance + 10, initialB.version);
            Row actual = readRow(a, id);

            return new ConflictResult(
                    changedA, changedB, actual.balance, actual.version);
        }
    }

    private static void requireAutoCommit(Connection c)
            throws SQLException {
        if (!c.getAutoCommit()) {
            throw new SQLException(
                    "Example expects Connection initially autoCommit=true");
        }
    }

    private static Row readRow(Connection c, long id)
            throws SQLException {
        String sql = "SELECT balance, version "
                   + "FROM test_accounts WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setQueryTimeout(5);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing fixture row id=" + id);
                }
                return new Row(rs.getInt("balance"),
                               rs.getInt("version"));
            }
        }
    }

    private static int increaseBalance(Connection c, long id, int delta)
            throws SQLException {
        String sql = "UPDATE test_accounts "
                   + "SET balance = balance + ? WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setInt(1, delta);
            ps.setLong(2, id);
            ps.setQueryTimeout(5);
            return ps.executeUpdate();
        }
    }

    private static int updateWithVersion(
            Connection c, long id, int newBalance, int expectedVersion)
            throws SQLException {
        String sql = "UPDATE test_accounts "
                   + "SET balance = ?, version = version + 1 "
                   + "WHERE id = ? AND version = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setInt(1, newBalance);
            ps.setLong(2, id);
            ps.setInt(3, expectedVersion);
            ps.setQueryTimeout(5);
            return ps.executeUpdate();
        }
    }

    private static final class Row {
        final int balance;
        final int version;

        Row(int balance, int version) {
            this.balance = balance;
            this.version = version;
        }
    }

    public static final class ReadPair {
        public final int first;
        public final int second;

        ReadPair(int first, int second) {
            this.first = first;
            this.second = second;
        }
    }

    public static final class ConflictResult {
        public final int changedA;
        public final int changedB;
        public final int finalBalance;
        public final int finalVersion;

        ConflictResult(int changedA, int changedB,
                       int finalBalance, int finalVersion) {
            this.changedA = changedA;
            this.changedB = changedB;
            this.finalBalance = finalBalance;
            this.finalVersion = finalVersion;
        }
    }
}
```

Usage when `dataSource` has **at least two available connections** and the fixture was just reset:

```java
JdbcIsolationProbe probe = new JdbcIsolationProbe(dataSource);

JdbcIsolationProbe.ReadPair read = probe.observeReadCommitted(1L);
System.out.println("Read 1: " + read.first);
System.out.println("Read 2: " + read.second);
// On DBs implementing READ_COMMITTED via per-statement snapshots:
// typically prints 100, 110.

// Reset row id=1 to balance=100, version=0 before the next probe.
JdbcIsolationProbe.ConflictResult conflict =
        probe.simulateOptimisticConflict(1L);
System.out.println("A updated: " + conflict.changedA);       // 1
System.out.println("B updated: " + conflict.changedB);       // 0
System.out.println("balance: " + conflict.finalBalance);     // 110
System.out.println("version: " + conflict.finalVersion);     // 1
```

### What Makes This Example Meaningful?

1. **Two `getConnection()` calls yield two independent handles.** If a pool returns the same physical connection concurrently, the pool breaks normal usage; the test requires at least two active connections.
2. `setTransactionIsolation(READ_COMMITTED)` is called **before `setAutoCommit(false)`**; never change isolation mid-transaction. `supportsTransactionIsolationLevel` checks general capability, while `getTransactionIsolation()` confirms the active level.
3. A opens a read transaction; B runs with `autoCommit=true` so B's `UPDATE` commits as a separate statement. B does not share A's `commit`/`rollback`.
4. Before testing version conflicts, **the fixture must be reset**; otherwise the next run reads `balance=110` and expectations change.
5. Version conflict is created with a **deliberate sequential interleaving**: both A and B read first, then A writes, then B writes with the stale version. It avoids relying on luck from the thread scheduler.
6. `changedB == 0` demonstrates **conflict detection via conditional SQL**, not JDBC throwing a special lost-update exception on its own.

**Note:** `setQueryTimeout(5)` is only a driver-dependent statement timeout, not a whole-test deadline. If B blocks on A's read lock in a specific DBMS, `observeReadCommitted` cannot advance sequentially; treat that case as **lock observation** and build an async test instead of just raising timeouts.

## 6. JUnit Integration Tests: Distinct Assertions for Isolation vs. Contention

Example using **JUnit Jupiter (JUnit 5)**. Assume test fixtures configured `DataSource testDataSource` pointing to a test DB and reset row `id=1` before each test; DB/container provisioning, dependencies, and teardown belong to your project setup:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class JdbcIsolationIT {
    // Supplied via @BeforeEach, extension, or project test fixture.
    private javax.sql.DataSource testDataSource;

    @Test
    void staleVersionCannotOverwriteNewerUpdate() throws Exception {
        // Fixture starts with id=1, balance=100, version=0.
        JdbcIsolationProbe probe = new JdbcIsolationProbe(testDataSource);
        JdbcIsolationProbe.ConflictResult result =
                probe.simulateOptimisticConflict(1L);

        assertEquals(1, result.changedA);
        assertEquals(0, result.changedB);
        assertEquals(110, result.finalBalance);
        assertEquals(1, result.finalVersion);
    }

    @Test
    void inspectReadCommittedBehavior() throws Exception {
        // Fixture reset independently before this test.
        JdbcIsolationProbe probe = new JdbcIsolationProbe(testDataSource);
        JdbcIsolationProbe.ReadPair pair =
                probe.observeReadCommitted(1L);

        assertEquals(100, pair.first);
        // Only assertEquals(110, pair.second) if your DBMS contract
        // allows this A/B schedule to execute and observe B.
        System.out.println("Observed second read: " + pair.second);
    }
}
```

This snippet illustrates **the test bodies**, not a copy-and-run suite: you must supply `testDataSource`, seed/reset fixtures, and declare JUnit 5 dependencies. If your project wraps tests in framework auto-rollback transactions, inspect how the transaction manager issues connections: **do not assume B can see fixtures created inside the test framework's uncommitted transaction**.

### Which Assertions Are Reliable?

| Assertion | Preconditions |
| --- | --- |
| Stale version cannot overwrite: A updates `1` row, B updates `0`. | Table has `PRIMARY KEY` and `version`; both reads precede writes; `WHERE id=? AND version=?` runs with real auto-commit. |
| Final `balance` equals `110`, `version=1`. | Fixture initialized cleanly; no other worker edits the same row during the test. |
| `READ_COMMITTED` re-read sees `110`. | Depends on DBMS, locking/snapshot mode, and schedule; enforce strictly only after verifying environment contract. |
| `SERIALIZABLE` throws a specific SQLState. | **Not portable**; DBMSs may block, serialize in another order, or abort with different codes. |

Do not make a test pass via `assertTrue(value == 100 || value == 110)` when the goal is proving one specific DBMS contract. Exploratory probes can **record observations** across engines, while product tests must state the exact guarantees the product relies on.

## 7. Testing Lost Updates and Optimistic Locking

### Lost Update via Read-Then-Write Absolute Values

If A and B both read `balance=100` and both execute:

```sql
UPDATE test_accounts
SET balance = 110
WHERE id = 1;
```

then the final balance may end up `110`, even though each side thought it added `10`. A test can schedule A read, B read, A write and commit, then B write the precomputed absolute value and commit. This demonstrates **overwriting based on stale reads**; the database cannot guess both callers meant to add `10` unless the SQL expresses that intent or guards against conflicts.

Two ways to prevent it:

**Approach 1 — express the addition inside the DBMS:**

```sql
UPDATE test_accounts
SET balance = balance + 10
WHERE id = 1;
```

Depending on transactions and locking, two relative increments typically serialize on the row, avoiding *stale read → absolute overwrite*. Still, complex invariants and isolation levels require checking locks and conflicts.

**Approach 2 — optimistic locking with version:**

```sql
UPDATE test_accounts
SET balance = ?, version = version + 1
WHERE id = ? AND version = ?;
```

`executeUpdate() == 1` means the version matched and one row updated; `0` signals **conflict or missing row** (business logic should distinguish them). Retrying on conflict must **re-read state and recompute the change**, never blindly resend the old `newBalance` with the new version.

### Write Skew Scenario

Suppose two on-call staff members are stored in **two separate rows**. Business rule: "at least one person must remain on duty." A and B both read that two people are on duty, and each transaction sets its own person off duty. Neither `UPDATE` touches the same row, so per-row optimistic versions **alone** can miss the cross-row invariant violation. Tests must examine `SERIALIZABLE`, explicit locks, or a conditionally updated **aggregate/constraint row** protecting the invariant.

## 8. When Concurrency Is Needed: Use CountDownLatch, Not Sleep

A naive race test that "launches two threads and hopes they collide" is notoriously flaky. `CountDownLatch` guarantees **both workers read the initial version before either is allowed to write**:

```mermaid
sequenceDiagram
    participant T as Test coordinator
    participant A as Worker A / Connection A
    participant B as Worker B / Connection B
    T->>A: start task
    T->>B: start task
    A->>A: SELECT version=0
    B->>B: SELECT version=0
    A-->>T: ready.countDown()
    B-->>T: ready.countDown()
    T-->>A: start.countDown()
    T-->>B: start.countDown()
    A->>A: UPDATE WHERE version=0
    B->>B: UPDATE WHERE version=0
    Note over A,B: Only one UPDATE reports 1 row modified
```

Standalone example using Java `ExecutorService` and `CountDownLatch`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import javax.sql.DataSource;

public final class VersionRaceProbe {
    public static int[] run(DataSource dataSource, long id)
            throws Exception {
        ExecutorService workers = Executors.newFixedThreadPool(2);
        CountDownLatch bothRead = new CountDownLatch(2);
        CountDownLatch startWrite = new CountDownLatch(1);

        Future<Integer> fa = workers.submit(
                () -> attempt(dataSource, id, bothRead, startWrite));
        Future<Integer> fb = workers.submit(
                () -> attempt(dataSource, id, bothRead, startWrite));
        try {
            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new TimeoutException(
                        "Both workers did not read fixture in time");
            }
            startWrite.countDown();
            int changedA = fa.get(10, TimeUnit.SECONDS);
            int changedB = fb.get(10, TimeUnit.SECONDS);
            return new int[] {changedA, changedB};
        } finally {
            startWrite.countDown(); // Prevent workers hanging on failure.
            fa.cancel(true);
            fb.cancel(true);
            workers.shutdownNow();
        }
    }

    private static int attempt(
            DataSource source, long id,
            CountDownLatch ready, CountDownLatch startWrite)
            throws Exception {
        try (Connection c = source.getConnection()) {
            if (!c.getAutoCommit()) {
                throw new SQLException("Race test requires autoCommit=true");
            }

            int version;
            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT version FROM test_accounts WHERE id = ?")) {
                ps.setLong(1, id);
                ps.setQueryTimeout(5);
                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        throw new SQLException("Missing fixture row");
                    }
                    version = rs.getInt(1);
                }
            }
            ready.countDown();

            if (!startWrite.await(5, TimeUnit.SECONDS)) {
                throw new TimeoutException("Worker never released to write");
            }

            String sql = "UPDATE test_accounts "
                       + "SET balance = balance + 10, "
                       + "version = version + 1 "
                       + "WHERE id = ? AND version = ?";
            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, id);
                ps.setInt(2, version);
                ps.setQueryTimeout(5);
                return ps.executeUpdate();
            }
        }
    }
}
```

With fixture `id=1` starting at `version=0` and no third actor touching the row, one task is expected to return `1` and the other `0`. Which side wins (A or B) is **non-deterministic**:

```java
int[] changed = VersionRaceProbe.run(dataSource, 1L);
if (changed[0] + changed[1] != 1) {
    throw new AssertionError("Did not observe exactly one winner");
}
// Also verify on a NEW connection: balance=110, version=1.
```

**Testing caveats:**

- If the pool allows at most one connection, the second worker blocks waiting for a connection and `bothRead` never reaches two; configure pool size at least `2`.
- `Future.get(timeout)` stops the coordinator from waiting forever, yet `Future.cancel(true)` **does not guarantee the JDBC driver immediately aborts SQL or lock waits**. Configure statement/DB lock timeouts and let the driver/pool close or evict broken connections.
- `setQueryTimeout(5)` support varies across drivers. Do not rely on one exact timeout threshold across all CI environments; keep an overall test deadline and log timestamps on failure.
- Workers use separate connections with `autoCommit=true` so each `SELECT` finishes before the barrier without holding read locks across workers. The `UPDATE` checks test **versioned locking**, not an isolated guarantee that a given isolation level prevents lost updates.

## 9. Controlled Tests for Dirty Reads, Phantoms, and SERIALIZABLE

### Dirty Read: B Must Remain Uncommitted

Test schedule:

1. B opens `autoCommit=false`, updates `balance` from `100` to `999` **without committing**.
2. A sets the target isolation level and executes `SELECT balance`.
3. Record whether A sees `100`, `999`, blocks on a lock, or hits a timeout.
4. B calls `rollback()`, A ends its transaction, and confirm the DB returned to `100`.

If A observes `999` before B commits, that is a dirty read. However, `READ_UNCOMMITTED` does not require every DBMS to expose uncommitted writes, and higher levels may cause A to **block** on B. Never run B on the same thread and block synchronously on A without a timeout: the test will hang itself. Run A's read in a separate worker with a timeout, then always release B and clean up in `finally`.

### Phantom Read: Watch Query Predicate and Insert Timing

Suppose table `test_orders` has column `status`. A counts rows where `status='NEW'`; B inserts a matching row and commits; A counts again inside **the same transaction**. The schedule looks like:

```sql
SELECT COUNT(*)
FROM test_orders
WHERE status = 'NEW';

-- On Connection B, in its own transaction:
INSERT INTO test_orders (id, status)
VALUES (999, 'NEW');
-- COMMIT on Connection B.

-- On Connection A, read again:
SELECT COUNT(*)
FROM test_orders
WHERE status = 'NEW';
```

`test_orders` is an illustrative table that must be created in the fixture if running this scenario. On DBMSs using range locks or serializable locking, B may **block** waiting on A before inserting, so use two threads and reasonable timeouts. On snapshot-based DBMSs, A may observe an unchanged count at repeatable read; that is not a test bug.

### Serializable Does Not Mean Every Transaction Succeeds

Under `TRANSACTION_SERIALIZABLE`, a DBMS can hold locks or detect a non-serializable schedule and **abort one transaction**. Tests should accept **valid outcomes per DBMS mechanics**, for instance:

- B blocks until A finishes, and both transactions commit in a serially equivalent order;
- One transaction receives a serialization error and rolls back, after which business logic may retry **the entire transaction**;
- For non-conflicting schedules, both commit normally.

SQLState helps classify errors: `40001` often denotes serialization failure, while DBMSs use specific codes for deadlocks (e.g., PostgreSQL `40P01`). Never assert every vendor throws the exact same exception class or SQLState for a contention schedule.

## 10. Testing Deadlocks with Two Rows and Opposite Lock Order

Classic deadlock schedule on row-locking DBMSs:

| Step | Connection A | Connection B |
| ---: | --- | --- |
| 1 | `setAutoCommit(false)`. | `setAutoCommit(false)`. |
| 2 | `UPDATE test_accounts SET ... WHERE id=1`, uncommitted. | — |
| 3 | — | `UPDATE ... WHERE id=2`, uncommitted. |
| 4 | Both signal ready; coordinator opens barrier. | Both signal ready. |
| 5 | Attempts `UPDATE ... WHERE id=2`. | Attempts `UPDATE ... WHERE id=1`. |
| 6 | DBMS detects deadlock, aborts one side, or times out. | Survivor proceeds once lock is released. |

The test goal is **not guaranteeing A always wins**, but verifying the application:

1. Never lets both threads/connections hang indefinitely.
2. Captures `SQLState`/vendor code, distinguishing deadlock from connection loss.
3. Calls `rollback()` on the aborted transaction (if the connection remains valid), and finishes the surviving transaction via `commit` or `rollback` per test design.
4. Retries **the entire business unit**, not just the second `UPDATE` inside a failed transaction.
5. After transactions complete, re-reads rows to verify invariants and ensures no dirty connection returns to the pool.

To coordinate steps, use `CountDownLatch` after each first-row UPDATE before signaling the second-row UPDATE. **Never use `Thread.sleep` hoping locks are held.** Some DBMSs/drivers use different locking schemes, deadlock detectors, or serialization failures instead; verify behavior on the target environment before adding rigid CI assertions.

## 11. Transactions, Cleanup, and Test Stability

A concurrency test can fail due to bad JDBC code **or unstable test design**. Common traps:

| Mistake | Why Is It Dangerous | Better Practice |
| --- | --- | --- |
| Sharing one `Connection` across two threads. | Statements share session/transaction; drivers do not promise concurrent thread safety. | Each worker borrows and closes its own connection. |
| Pool sized to one connection. | Two workers never reach the barrier, causing fake timeouts. | Reserve at least two connections for A/B tests. |
| Using only `Thread.sleep(100)` to induce a race. | Scheduler, CI, and DB load make ordering unstable. | Use latches/barriers and log each interleaving point. |
| Seeding fixtures without committing. | Connection B cannot see initial rows. | Commit setup completely before A/B begin. |
| Changing isolation mid-transaction. | JDBC/DBMS may implicitly commit or behave non-portably. | Configure isolation before starting the transaction. |
| Catching timeout and assuming rollback occurred. | Statement timeout/cancel does not guarantee rollback; commit outcomes can be unclear. | End transactions explicitly and reconcile ambiguous outcomes. |
| Relying on a specific deadlock winner. | Scheduler/DBMS can pick either transaction as victim. | Assert invariants and conflict handling, not a fixed winner. |
| Leaving `ResultSet`/`PreparedStatement` unclosed. | Leaks cursors/connections and destabilizes later tests. | Use `try-with-resources` and `finally`. |
| Resetting rows while other tests share them. | Assertions fluctuate randomly as fixtures vanish. | Isolate test data/schemas or serialize execution. |
| Using an in-memory DB as an oracle for production. | Isolation, locks, MVCC, timeouts, SQL types, and drivers differ. | Integration test on target DBMS/driver; keep mock unit tests separate. |
| Asserting only `executeUpdate` counts without re-reading. | Misses commit failures or unintended mutations. | Verify final DB state on a fresh connection. |

### Reusing Pooled Connections

In standalone tests, managing `setAutoCommit(false)`/`commit()`/`rollback()` directly is normal. Under a framework transaction manager, never alter `autoCommit` or isolation on framework-owned connections. With connection pools, verify **isolation, read-only, and auto-commit resets** on connection return; calling `close()` on a pool handle does not necessarily close the physical socket.

If `commit()`/`rollback()` fails leaving transaction state unknown, never force `setAutoCommit(true)` unconditionally because switching modes can implicitly commit an open transaction. The pool must evict or cleanly reset failed connections. Log correlation IDs/test IDs and SQLState to explain CI failures, never logging secrets.

## 12. Minimum Test Suite Design by Priority

| Test | Preparation | A/B Actions | Primary Assertion |
| --- | --- | --- | --- |
| **Rollback isolation** | Row `id=1` has `100`. | B runs UPDATE in transaction then rolls back; A reads post-rollback. | Committed value remains `100`. |
| **READ_COMMITTED observation** | Two Connections; A uses READ_COMMITTED. | A reads, B updates+commits, A re-reads. | Matches DBMS contract; confirm A's rollback does not undo B's commit. |
| **REPEATABLE_READ observation** | Driver supports level. | A reads, B updates+commits while A stays open. | Snapshot/locking matches DBMS; avoid unbounded waits. |
| **Optimistic conflict** | `version=0`. | Both read version first; A updates conditionally, B uses old version. | One updates `1`, other `0`; final state consistent. |
| **Concurrent optimistic race** | Pool ≥2, stable fixture. | Two workers read before barrier, then write with version. | Sum of update counts equals `1`, final `version=1`. |
| **Deadlock handling** | Two rows, two transactions. | Lock in opposite order via barrier. | Never hangs; detected/cleaned/retried per DBMS. |
| **Ambiguous commit failure** | Idempotency key or transaction log. | Fault injection on commit or dropped response. | No blind retry; reconcile state before retrying. |

A good suite does not force every anomaly to happen at every isolation level. It clearly distinguishes **what the application's contract requires**, **what the DBMS mechanism does**, and **what is purely an observation of the test schedule**.

## 13. Practical Exercises

Suppose an application transfers reward points between two accounts. Table `test_accounts` starts with `balance=100` for `id=1` and `balance=200` for `id=2`. Two concurrent tasks both transfer `10` points from account 1 to account 2.

Answer:

1. Why can a unit test mocking `executeUpdate()` to return `1` never catch lost updates or deadlocks?
2. To test non-repeatable reads, outline an A/B schedule where A runs `SELECT` twice on the same row and B commits in between. If B can block on a lock, how should the test avoid hanging?
3. If A and B both read `balance=100` and both run `UPDATE ... SET balance=90 WHERE id=1`, what goes wrong with the transfer intent?
4. When using `WHERE id=? AND version=?` and both workers read `version=0`, what counts do you expect after both attempt to write? When one returns `0`, can the transfer be treated as automatically successful?
5. If the transfer involves **debiting account 1 and crediting account 2**, how should transaction boundaries be set? Can it be split into two separate commits to shorten lock duration?
6. When building a deadlock test locking rows in opposite order, should you assert A is always the victim? When a statement times out, can you assume all changes rolled back?
7. When retrying a transaction after a serialization failure, why must you re-read data and retry **the entire logic**, rather than only the last failing SQL statement?

**Suggested Answers:**

1. Mocks do not simulate locks, transaction isolation, commit timing, or real DBMS interleavings.
2. A reads inside a transaction; B updates and commits over another connection; A reads again. If B might block, run two workers with timeouts/latches and clean up safely rather than blocking in one thread.
3. Both may write absolute `90` from the stale state, subtracting `10` total instead of `20`; use direct relative SQL arithmetic or optimistic locking.
4. One worker gets `1`, the other `0` with proper version predicates and isolated fixtures. The `0` side **must handle the conflict**, never treat it as success.
5. Debit and credit must belong to **the same transaction** to preserve the total-points invariant. Committing the two halves separately can leave unbalanced data.
6. No. The DBMS picks deadlock victims using its own heuristics; statement timeouts also do not automatically prove transaction rollback.
7. The failed transaction may have aborted or relied on a stale snapshot. Retries must re-evaluate conditions on fresh data in a fresh transaction with a bounded retry limit.

**Key Takeaway:** Isolation testing in **JDBC** requires **multiple independent `Connection`s**, committed fixtures, controlled interleavings, and explicit transaction cleanup. `READ_COMMITTED`/`REPEATABLE_READ`/`SERIALIZABLE` only have real meaning when tested against **a real driver and DBMS**; some schedules produce visible changes, others trigger lock waits or aborted transactions. Use `CountDownLatch` to synchronize workers, parameterized `PreparedStatement`s, and `version`/`executeUpdate()` to detect conflicts, then verify final state on a fresh connection rather than trusting a single statement's outcome.
