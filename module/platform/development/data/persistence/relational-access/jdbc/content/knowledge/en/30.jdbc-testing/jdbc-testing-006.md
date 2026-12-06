# Testing Commit, Rollback, and Savepoints

In **JDBC**, calling `Connection.commit()`, `Connection.rollback()`, or `Connection.rollback(Savepoint)` acts on a **real database transaction**, not merely a Java method call. A unit test verifying that `commit()` was invoked cannot prove SQL changes became durable. To test properly, prepare committed fixture data, execute mutations inside a controlled transaction, **end the transaction**, and verify database state from a separate connection.

This lesson belongs to the **JDBC Testing** chapter of the **JDBC** module. Using `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `Savepoint`, we test three properties: **commit persists all changes**, **rollback discards all uncommitted changes**, and **rollback to a savepoint discards only work after the savepoint**. Alongside the happy path, this lesson covers SQL errors, connection pools, framework-managed transactions, CI environments, and indeterminate commit outcomes.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish mock-based tests from real-database transaction integration tests.
2. Create fixtures and run cleanup in transactions **independent of the transaction under test**.
3. Verify both primary and secondary tables after `commit()`/`rollback()`.
4. Use a **fresh observer connection** to avoid false conclusions caused by *read-your-writes*.
5. Test `Savepoint` and prove the outer transaction still controls final commit.
6. Check `DatabaseMetaData.supportsSavepoints()` to determine driver-advertised capability.
7. Test paths involving `SQLException`, constraint violations, and failing rollbacks.
8. Avoid pitfalls with `autoCommit`, implicit DDL commits, and test-wrapping `@Transactional`.
9. Design CI-repeatable tests that never interfere with other tests' rows.
10. Classify timeouts, deadlocks, serialization failures, and **indeterminate commit outcomes**.

## 2. JDBC Transaction Contract

| API | Meaning | Required Assertion |
| --- | --- | --- |
| `setAutoCommit(false)` | Application explicitly commits or rolls back transactions | DML statements execute within one real transaction |
| `commit()` | Confirms uncommitted changes | A **different** connection observes the new results |
| `rollback()` | Discards all uncommitted changes | Database returns to committed state prior to transaction |
| `setSavepoint()` | Creates a marker inside the current transaction | Work after the marker can be undone |
| `setSavepoint("step")` | Creates a named marker | Savepoint exists and later steps are clearly delimited |
| `rollback(savepoint)` | Reverts to marker without ending outer transaction | Work before marker stays in transaction; later work is discarded |
| `releaseSavepoint(savepoint)` | Releases marker per driver/DBMS | Does **not** commit work before the marker |
| `getMetaData().supportsSavepoints()` | Driver advertises savepoint capability | Test applies an explicit fail or skip policy |

A `Savepoint` **is not an independently committable sub-transaction**. After `rollback(savepoint)`, the current transaction stays open. It can still be rolled back completely, discarding changes made **before** the savepoint as well.

~~~mermaid
sequenceDiagram
    participant T as Connection T
    participant DB as Database
    T->>DB: setAutoCommit(false)
    T->>DB: UPDATE A (mandatory)
    T->>DB: setSavepoint("optional")
    T->>DB: INSERT B (optional)
    T->>DB: rollback(savepoint)
    Note over T,DB: B is discarded; A remains uncommitted
    T->>DB: commit()
    Note over T,DB: Only A becomes committed data
~~~

### Conclusions Tests Must Distinguish

- `commit()` **throwing no exception** is not enough: the SQL might have updated **0 rows** or targeted the wrong table.
- `rollback()` **being called** is not enough: DML might have auto-committed earlier or executed on another connection.
- Re-reading from the writer itself **before commit** is not enough: a normal transaction always sees its own writes.
- Checking only one table is not enough if business logic must update multiple tables atomically.
- Calling `releaseSavepoint` successfully does not mean prior work has been committed.

## 3. Unit Tests and Integration Tests Complement Each Other

Suppose a unit test uses a mocking library:

~~~java
// Pseudocode; not a runnable standalone example.
verify(connection).setAutoCommit(false);
verify(connection).commit();
~~~

This helps verify **API call ordering** and **exception handling branches**, yet does not prove the DBMS persisted anything properly. Differences such as transaction modes, storage engines, foreign keys, savepoints, and how a DBMS behaves after an SQL error can only be verified reliably against a **real database**.

| Test Kind | Good For | What It Cannot Prove |
| --- | --- | --- |
| Pure logic unit tests | Decisions to commit/roll back, business errors | Real data was actually committed |
| Mocked JDBC | Parameter binding, statement calls, exception handling | DBMS constraints, locks, savepoints |
| Embedded DB differing from production | Fast mapper and basic CRUD tests | Full transaction semantics of production DBMS |
| Integration test on matching DBMS | DML commit/rollback, savepoints, constraints | Production network faults unless fault-injected |
| Fault injection | Timeouts, network failures, indeterminate commit outcomes | Business rules if data assertions are missing |

Use **the same DBMS/driver** as deployment for critical transaction tests. Passing on H2 does not prove PostgreSQL, MySQL InnoDB, SQL Server, or Oracle behave identically on SQL failures.

## 4. Test Data and Transaction Boundaries

Create tables before tests via migrations or dedicated setup. Illustrative SQL:

~~~sql
CREATE TABLE tx_test_account (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(12, 2) NOT NULL
);

CREATE TABLE tx_test_event (
    id BIGINT PRIMARY KEY,
    account_id BIGINT NOT NULL,
    note VARCHAR(80) NOT NULL
);
~~~

Each test case uses its own IDs, for example:

| Test Case | `account_id` | `event_id` | Committed Fixture |
| --- | ---: | ---: | --- |
| Commit | 70001 | 80001 | Balance = 100.00; 0 events |
| Rollback | 70002 | 80002 | Balance = 100.00; 0 events |
| Savepoint | 70003 | 80003 | Balance = 100.00; 0 events |

The probe class below **seeds and cleans up** by ID. The design avoids auto-increment IDs so fixtures remain predictable; in parallel CI runs, partition IDs per test run or use dedicated schemas/databases.

**Do not create tables inside a transaction testing rollback.** Many DBMSs perform an *implicit commit* on certain DDL statements. Mixing `CREATE TABLE` with `UPDATE` and then `rollback()` may accidentally measure DDL behavior instead of DML atomicity.

### Standard Test Sequence

~~~mermaid
flowchart TD
    S["SETUP: seed fixture and COMMIT"] --> A["ACT: start transaction, run DML"]
    A --> E["END: commit, rollback, or savepoint rollback + commit"]
    E --> O["OBSERVE: open another connection to read final state"]
    O --> V["ASSERT: balance and event count match"]
    V --> C["CLEANUP: delete fixture and COMMIT separately"]
~~~

Important guidelines:

1. **Seed must be committed** before the transaction under test begins.
2. **Writer must disable auto-commit** before the first DML statement.
3. **Observer runs after writer finishes**; never use the writer connection to prove commit.
4. Assert **all effects**—such as balance and event count—not just `executeUpdate()` row counts.
5. **Cleanup uses a separate transaction** and runs even when assertions fail.
6. If cleanup fails, the test must fail; never silently leave orphan fixtures in the database.
7. Never run these tests against production or unauthorized shared databases.

## 5. Complete Java Example: Transaction Verification Probe Using DataSource

This Java 8+ class uses **plain JDBC**, with no JUnit dependency. It provides three methods: `verifyCommit`, `verifyRollback`, and `verifySavepoint`. Each throws `AssertionError` if the final state is wrong. `DataSource` must come from test infrastructure pointing to a database that already has the two tables from Section 4.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Savepoint;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransactionProbe {
    private final DataSource dataSource;

    public TransactionProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    @FunctionalInterface
    private interface SqlWork {
        void run(Connection connection) throws SQLException;
    }

    private static BigDecimal amount(String text) {
        return new BigDecimal(text);
    }

    private static void rollbackBestEffort(
            Connection connection, Throwable failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
    }

    private void runSetupTransaction(SqlWork work)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                work.run(connection);
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                rollbackBestEffort(connection, failure);
                throw failure;
            }
        }
    }

    private static void deleteEvents(
            Connection c, long accountId) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "DELETE FROM tx_test_event WHERE account_id = ?")) {
            ps.setLong(1, accountId);
            ps.executeUpdate();
        }
    }

    private static void deleteAccount(
            Connection c, long accountId) throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(
                "DELETE FROM tx_test_account WHERE id = ?")) {
            ps.setLong(1, accountId);
            ps.executeUpdate();
        }
    }

    private static void insertAccount(
            Connection c, long id, BigDecimal balance)
            throws SQLException {
        String sql = "INSERT INTO tx_test_account (id, balance) "
                   + "VALUES (?, ?)";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setBigDecimal(2, balance);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Fixture INSERT failed");
            }
        }
    }

    private static void updateBalance(
            Connection c, long id, BigDecimal balance)
            throws SQLException {
        String sql = "UPDATE tx_test_account SET balance = ? "
                   + "WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setBigDecimal(1, balance);
            ps.setLong(2, id);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("UPDATE did not affect exactly 1 row");
            }
        }
    }

    private static void insertEvent(
            Connection c, long eventId, long accountId, String note)
            throws SQLException {
        String sql = "INSERT INTO tx_test_event "
                   + "(id, account_id, note) VALUES (?, ?, ?)";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, eventId);
            ps.setLong(2, accountId);
            ps.setString(3, note);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Event INSERT failed");
            }
        }
    }

    private static BigDecimal readBalance(
            Connection c, long accountId) throws SQLException {
        String sql = "SELECT balance FROM tx_test_account WHERE id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, accountId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing fixture account");
                }
                BigDecimal value = rs.getBigDecimal("balance");
                if (value == null) {
                    throw new SQLException("balance is NULL");
                }
                return value;
            }
        }
    }

    private static int countEvents(
            Connection c, long accountId) throws SQLException {
        String sql = "SELECT COUNT(*) FROM tx_test_event "
                   + "WHERE account_id = ?";
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setLong(1, accountId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("No COUNT result");
                }
                return rs.getInt(1);
            }
        }
    }

    private static void requireMoney(
            String expected, BigDecimal actual) {
        if (amount(expected).compareTo(actual) != 0) {
            throw new AssertionError(
                    "Expected balance=" + expected
                  + ", actual=" + actual);
        }
    }

    private static void requireEvents(
            int expected, int actual) {
        if (expected != actual) {
            throw new AssertionError(
                    "Expected events=" + expected
                  + ", actual=" + actual);
        }
    }

    private void seed(long accountId) throws SQLException {
        runSetupTransaction(c -> {
            deleteEvents(c, accountId);
            deleteAccount(c, accountId);
            insertAccount(c, accountId, amount("100.00"));
        });
    }

    private void cleanup(long accountId) throws SQLException {
        runSetupTransaction(c -> {
            deleteEvents(c, accountId);
            deleteAccount(c, accountId);
        });
    }

    private void assertFinalState(
            long accountId, String balance, int events)
            throws SQLException {
        // Never reuse writer: observe post-transaction state
        // via another connection from DataSource.
        try (Connection observer = dataSource.getConnection()) {
            requireMoney(balance, readBalance(observer, accountId));
            requireEvents(events, countEvents(observer, accountId));
        }
    }

    public void verifyCommit(long accountId, long eventId)
            throws SQLException {
        seed(accountId);
        try {
            try (Connection writer = dataSource.getConnection()) {
                writer.setAutoCommit(false);
                try {
                    updateBalance(writer, accountId, amount("135.00"));
                    insertEvent(writer, eventId, accountId, "committed");
                    writer.commit();
                } catch (SQLException | RuntimeException failure) {
                    rollbackBestEffort(writer, failure);
                    throw failure;
                }
            }
            // Both SQL changes must be committed.
            assertFinalState(accountId, "135.00", 1);
        } finally {
            cleanup(accountId);
        }
    }

    public void verifyRollback(long accountId, long eventId)
            throws SQLException {
        seed(accountId);
        try {
            try (Connection writer = dataSource.getConnection()) {
                writer.setAutoCommit(false);
                try {
                    updateBalance(writer, accountId, amount("135.00"));
                    insertEvent(writer, eventId, accountId, "discarded");
                    writer.rollback();
                } catch (SQLException | RuntimeException failure) {
                    rollbackBestEffort(writer, failure);
                    throw failure;
                }
            }
            // No uncommitted changes may remain.
            assertFinalState(accountId, "100.00", 0);
        } finally {
            cleanup(accountId);
        }
    }

    public void verifySavepoint(long accountId, long eventId)
            throws SQLException {
        seed(accountId);
        try {
            try (Connection writer = dataSource.getConnection()) {
                DatabaseMetaData meta = writer.getMetaData();
                if (!meta.supportsSavepoints()) {
                    throw new SQLFeatureNotSupportedException(
                            "Driver/DBMS does not support savepoints");
                }

                writer.setAutoCommit(false);
                try {
                    // Mandatory step BEFORE savepoint.
                    updateBalance(writer, accountId, amount("120.00"));

                    Savepoint point =
                            writer.setSavepoint("optional_stage");

                    // Two optional operations AFTER savepoint.
                    insertEvent(writer, eventId, accountId, "optional");
                    updateBalance(writer, accountId, amount("999.00"));

                    writer.rollback(point);

                    // Verify state inside transaction.
                    requireMoney("120.00",
                            readBalance(writer, accountId));
                    requireEvents(0,
                            countEvents(writer, accountId));

                    // Now commit the mandatory part.
                    writer.commit();
                } catch (SQLException | RuntimeException failure) {
                    rollbackBestEffort(writer, failure);
                    throw failure;
                }
            }

            // Independent connection confirms durable outcome.
            assertFinalState(accountId, "120.00", 0);
        } finally {
            cleanup(accountId);
        }
    }
}
~~~

### Why Is This Verification Probe Valuable?

**Commit test:** After `UPDATE balance=135.00` and `INSERT event` in the same transaction, `commit()` must make both changes visible to the observer connection. Updating only balance without the event fails the test.

**Rollback test:** The writer also updates both tables, then calls `rollback()`. A fresh connection must still observe balance `100.00` and zero new events. This distinguishes real rollback from merely returning early from a Java method.

**Savepoint test:** The mandatory part sets balance to `120.00` before the savepoint. The optional part inserts an event and sets balance to `999.00` after the savepoint. `rollback(point)` restores balance to `120.00` and discards the optional event inside the transaction, and `commit()` makes **only the pre-savepoint work** visible on a new connection.

**Cleanup:** `seed` and `cleanup` run in separate explicitly committed transactions; `cleanup` runs via `finally`. Test IDs must be unique, and tests must not run concurrently against the same IDs.

**Resources:** `Connection`, `PreparedStatement`, and `ResultSet` are closed via `try-with-resources`. On SQL failures, `rollbackBestEffort` retains any rollback failure as a *suppressed exception* rather than masking the primary failure. In larger test suites, also preserve assertion errors if cleanup in `finally` fails (see Section 12).

## 6. Using the Verification Probe in JUnit 5

Example test suite:

~~~java
import org.junit.jupiter.api.Test;

final class JdbcTransactionIT {
    // TestDatabase is project-supplied test infrastructure;
    // not a built-in JDK/JUnit class.
    private final TransactionProbe probe =
            new TransactionProbe(TestDatabase.dataSource());

    @Test
    void commitPersistsBothChanges() throws Exception {
        probe.verifyCommit(70001L, 80001L);
    }

    @Test
    void rollbackDiscardsBothChanges() throws Exception {
        probe.verifyRollback(70002L, 80002L);
    }

    @Test
    void savepointKeepsOnlyEarlierChanges() throws Exception {
        probe.verifySavepoint(70003L, 80003L);
    }
}
~~~

`TestDatabase.dataSource()` must be configured to target a **test database** via project config, with tables created by migrations before execution and sufficient connections available. This hook is intentionally left for learners to pick H2, a PostgreSQL test container, or a real test database; the JDK does not ship a universal `DataSource` connecting to every DBMS.

If the application **requires** savepoint support, `supportsSavepoints()==false` should **fail** the test. If savepoints are optional with a valid business fallback, tests can use JUnit's `Assumptions.assumeTrue(...)` to skip with a clear reason. **Never skip a required test just to keep CI green.**

## 7. Why Reading via a Fresh Connection Matters

Consider a flawed test:

~~~java
connection.setAutoCommit(false);
updateBalance(connection, id, new BigDecimal("200.00"));

BigDecimal actual = readBalance(connection, id);
// actual == 200.00 does NOT prove COMMIT!
~~~

Inside a transaction, a session normally sees records it updated itself. To verify commit:

~~~text
Writer transaction:
  BEGIN
  UPDATE balance = 200.00
  COMMIT
  CLOSE

Fresh observer connection:
  SELECT balance
  ASSERT balance == 200.00
~~~

Similarly, to verify rollback:

~~~text
Seed:
  INSERT balance = 100.00
  COMMIT

Writer transaction:
  BEGIN
  UPDATE balance = 200.00
  ROLLBACK
  CLOSE

Fresh observer connection:
  SELECT balance
  ASSERT balance == 100.00
~~~

Observing **before commit** in another session tests isolation/locking. Under `READ_COMMITTED`, the observer may see the old value or block if the writer holds locks, depending on the DBMS. Never turn a basic commit test into a hanging test by waiting on an observer before allowing the writer to finish.

On snapshot-based DBMSs, an observer whose transaction started earlier may still see old versions **after the writer commits**. Always open a fresh observer connection/transaction **after** commit/rollback when merely checking final state.

## 8. Testing SQL Errors and Full Transaction Rollback

Happy paths are not enough. In production, a service may update table A and then fail on an `INSERT` into table B due to duplicate keys, missing foreign keys, type errors, or DBMS failures. If code swallows the error and still commits, data gets **partially updated**.

Recommended scenario:

1. Seed account balance `100.00` and event ID `81001`; **commit fixture**.
2. Writer disables auto-commit, updates account balance to `150.00`.
3. Writer tries to insert another event with the same ID `81001`, causing a **primary key violation**.
4. Verify the insert throws `SQLException` and perform a full `rollback()`.
5. Fresh connection verifies balance is still `100.00`, the original event remains, and no extra event exists.

Illustrating error handling in a test:

~~~java
try (Connection writer = dataSource.getConnection()) {
    writer.setAutoCommit(false);

    try {
        updateBalance(writer, accountId, new BigDecimal("150.00"));

        // duplicateEventId was already INSERTed and COMMITted in setup.
        insertEvent(writer, duplicateEventId, accountId, "duplicate");

        throw new AssertionError("INSERT should have failed");

    } catch (SQLException expectedConstraintError) {
        writer.rollback();
    }
}

// After closing writer, open a fresh observer to verify state.
~~~

The `updateBalance` and `insertEvent` helpers are shown in `TransactionProbe`; `duplicateEventId` must be a key **already present** in the fixture. Otherwise the insert might succeed and fail to trigger the expected error. To assert exact SQLState values, verify against your driver/DBMS; never assert verbatim English messages across different drivers and versions.

**Important:** Once an `SQLException` occurs, the transaction may no longer be able to continue. PostgreSQL, for example, marks a transaction as failed after most SQL errors until rolled back or rolled back to a suitable savepoint. Without a partial-recovery policy, roll back **the entire transaction**.

### Do Not Hide Rollback Failures

~~~java
try {
    connection.rollback();
} catch (SQLException ignored) {
    // Wrong: impossible to know whether rollback actually succeeded.
}
~~~

In tests, rollback failures must be reported. In application code, attach `rollbackError` to the primary exception via `addSuppressed`, mark the connection untrustworthy for the pool/driver to handle, and never reuse that connection for new work.

## 9. Testing SQL Errors After a Savepoint

Testing `rollback(savepoint)` without an error (Section 5) verifies basic API mechanics. A more critical test is **rolling back when the optional SQL actually fails**.

Suppose event ID `81002` was already committed in setup:

~~~text
BEGIN
UPDATE account SET balance = 120.00       -- mandatory part
SAVEPOINT optional
INSERT event id = 81002                   -- duplicate key, SQLException
ROLLBACK TO SAVEPOINT optional            -- recover transaction
COMMIT                                    -- persist balance = 120.00
~~~

JDBC pattern:

~~~java
try (Connection writer = dataSource.getConnection()) {
    writer.setAutoCommit(false);

    try {
        updateBalance(writer, accountId, new BigDecimal("120.00"));
        Savepoint optional = writer.setSavepoint();

        try {
            insertEvent(writer, existingEventId, accountId, "duplicate");

            throw new AssertionError("Expected unique constraint failure");
        } catch (SQLException expectedUniqueViolation) {
            // Must roll back to the savepoint before committing part A.
            writer.rollback(optional);
        }

        writer.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            writer.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
~~~

This is a **pattern inside a test harness** that already created and committed `existingEventId`, not a standalone test without setup and assertions. After writer finishes, an observer connection must see balance `120.00` and no extra event record.

Never catch every exception and unconditionally roll back to a savepoint. Lost connections, deadlocks, or serialization failures can render the **entire transaction** unrecoverable. Test each failure class against the real DBMS and design appropriate rollback/retry policies.

### Follow-Up Test: Full Rollback After Savepoint Rollback

~~~text
Seed balance = 100.00, COMMIT
BEGIN
UPDATE balance = 120.00
SAVEPOINT s
INSERT optional event
ROLLBACK TO s
ROLLBACK entire transaction
New observer: balance = 100.00 and zero events
~~~

This test proves `rollback(savepoint)` **does not commit** work prior to the marker. The final outcome is still decided solely by the outer transaction's `commit()` or `rollback()`.

## 10. Auto-Commit Pitfalls

### Forgetting to Disable Auto-Commit

~~~java
try (Connection c = dataSource.getConnection()) {
    updateBalance(c, id, new BigDecimal("200.00"));
    c.rollback();
}
~~~

If the connection has `autoCommit=true`, the `UPDATE` may already have committed, so `rollback()` afterward **cannot undo it**. Tests must explicitly call `setAutoCommit(false)` before the first DML statement; never depend on a pool's default setting.

### Re-Enabling Auto-Commit While a Transaction Is Active

~~~java
c.setAutoCommit(false);
updateBalance(c, id, new BigDecimal("200.00"));

c.setAutoCommit(true); // May COMMIT the active transaction.
c.rollback();          // Not a recovery mechanism.
~~~

Per JDBC, switching auto-commit from `false` to `true` while a transaction is active commits that transaction. Never call `setAutoCommit(true)` as cleanup **before** finishing the transaction. When using a connection pool, let the connection/pool owner manage state resets according to its contract.

### Changing Isolation Mid-Transaction

Some drivers/DBMSs prohibit changing transaction isolation once a transaction has started, or behave inconsistently. If a test requires a specific isolation level, configure it before executing the SQL that starts the transaction. For basic commit/rollback tests, set a clear configuration without pulling unrelated DBMS isolation quirks into assertions.

### Closing a Connection and Assuming Rollback

`Connection.close()` does not replace an explicit rollback. Closing a connection with an open transaction behaves differently across drivers and pools; in tests, always call `commit()` or `rollback()` before closing.

## 11. DDL, Connection Pools, and Framework Transactions

### Implicit DDL Commits

SQL `CREATE TABLE`, `ALTER TABLE`, and `TRUNCATE` can commit implicitly depending on the DBMS, even when `autoCommit=false`. Never use DDL as general proof of DML rollback. Create schemas **before tests**, and keep transaction tests strictly to `INSERT`, `UPDATE`, and `DELETE`.

### Connection Pools

Each `dataSource.getConnection()` usually borrows a logical connection from a pool. After network timeouts or severe errors, the pool must discard broken physical connections. When simulating errors, avoid reusing a broken connection merely because Java still holds a reference.

A test with `Pool size = 1` will block if it tries to borrow an observer while the writer still holds a connection. In the basic probes in Section 5, the writer is **closed before** the observer borrows a connection. When testing two truly concurrent transactions, size the pool to at least two connections.

### `@Transactional` and Automatic Test Rollback

Some test frameworks automatically open a transaction around each `@Test` method and roll it back when the test finishes. While handy for fixture cleanup, **it can produce false positives when testing real service commits**.

~~~java
// Illustrating the risk when using a framework:
@Transactional
@Test
void savesSuccessfully() {
    service.save(...);
    assertNotNull(repository.find(...)); // May be in the same transaction!
}
~~~

If the service merely **joins the test-owned transaction**, the assertion sees uncommitted writes and passes even if the service never actually commits as required in production.

To verify commit behavior:

- Identify who owns the transaction: service, test framework, or JDBC connection.
- Ensure the transaction under test **genuinely finishes**.
- Observe from an **independent** connection/transaction afterward.
- Do not rely on automatic test rollback for fixture cleanup when verifying real commits.
- Understand differences among framework propagation modes (`REQUIRED`, `REQUIRES_NEW`, `NESTED`); a savepoint is not an independent sub-transaction.

## 12. Cleaning Up Fixtures Without Masking Original Failures

In `TransactionProbe`, `cleanup(accountId)` sits in `finally` so it always runs. That is simple, yet if cleanup throws `SQLException` after an assertion already failed, the cleanup exception can **hide the original assertion**.

In larger test frameworks, you can:

- Use a fixture manager to coordinate setup and teardown.
- Save the primary failure and attach cleanup exceptions as *suppressed exceptions*.
- Isolate schemas/databases per test run for safe teardown.
- Log fixture identifiers needed for investigation without exposing sensitive data.
- Never wipe an entire shared schema from one test running in parallel with others.

Example pattern preserving the original exception:

~~~java
Throwable primary = null;
try {
    runAssertions();
} catch (Exception | AssertionError failure) {
    primary = failure;
    throw failure;
} finally {
    try {
        cleanupFixture();
    } catch (Exception cleanupFailure) {
        if (primary != null) {
            primary.addSuppressed(cleanupFailure);
        } else {
            throw cleanupFailure;
        }
    }
}
~~~

This block is a **structural template** for a test harness defining `runAssertions`/`cleanupFixture`. For checked exceptions, declare appropriate `throws` signatures or wrap them in your harness. The goal is preserving **the root failure** so CI reports stay easy to diagnose.

## 13. Parallel Execution and Visibility Between Two Transactions

Basic commit/rollback/savepoint tests **do not require** two threads; the writer finishes before the observer reads. When testing visibility **before the writer commits**, use two **concurrently open** connections with explicit coordination.

~~~mermaid
sequenceDiagram
    participant A as Connection A
    participant B as Connection B
    A->>A: setAutoCommit(false)
    A->>A: UPDATE balance = 180.00
    B->>B: SELECT balance (before commit)
    Note over B: Usually sees old value or blocks per DBMS
    A->>A: COMMIT
    B->>B: New transaction / SELECT balance
    Note over B: Verify committed value
~~~

When enforcing specific interleavings, use `CountDownLatch`/`CyclicBarrier` and timeouts. Never rely on `Thread.sleep(1000)` as verification logic, since timing varies under CI load. If B blocks on a lock while a single-threaded test waits for B to finish before letting A commit, the test will **deadlock itself**.

Also, if the observer uses snapshot isolation and transaction B started earlier, B may continue seeing the old value even after A commits. When the goal is purely confirming a commit, a **fresh observer transaction** is clearer and far more stable.

## 14. DBMS Differences and Unrecoverable Transaction Errors

| DBMS | Notes for Your Test Plan |
| --- | --- |
| **PostgreSQL** | Supports savepoints. Most SQL errors put the transaction into a failed state until rolled back or rolled back to a valid savepoint; catching the exception alone does not recover the transaction. |
| **MySQL InnoDB** | Supports transactions/savepoints on InnoDB tables. Non-transactional storage engines prevent expected rollbacks; many DDL statements trigger implicit commits. |
| **SQL Server** | Supports save transactions; post-error transaction state depends on error severity and settings such as `XACT_ABORT`. Not every failed transaction remains committable. |
| **Oracle Database** | Supports savepoints; many DDL statements commit implicitly. Verify constraint errors and transactions against the real driver. |
| **SQLite** | Supports savepoints, yet locking and transaction mechanics differ from client/server DBMSs, especially with multiple concurrent writers. |

Certain failures require a **full rollback**, never local recovery via savepoint:

- Deadlocks where the DBMS aborts the transaction.
- Serialization failures requiring re-running all logic in a new transaction.
- Lost connections or network timeouts rendering the transaction unusable.
- Transactions marked uncommittable by DBMS rules.
- External side effects (such as sent emails or HTTP calls) that savepoints cannot undo.

**SQLState** and vendor error codes help classify failures. For instance, SQLState `40001` commonly indicates serialization failure, and DBMSs define dedicated deadlock codes. Never match exact English error strings expecting consistency across driver versions.

### Indeterminate Commit Outcomes

If Java sends `COMMIT` and loses the connection before receiving the response, **the database may already have committed**. An `SQLException` does not prove the transaction rolled back. For critical writes, use idempotency keys, unique constraints, and state reconciliation over a new connection once connectivity returns. Never blindly retry a mutating operation.

## 15. Recommended Test Scenario Matrix

| Scenario | Operations | Test Oracle (Final State) |
| --- | --- | --- |
| Commit 1 UPDATE | Disable auto-commit, update, commit | Fresh connection sees new balance |
| Multi-table commit | Update account + insert event, commit | Both exist |
| Full rollback | Update + insert then roll back | Original balance, no new event |
| Rollback after constraint violation | Update then duplicate-key insert, roll back | No partial commit |
| Successful savepoint | A, savepoint, B, rollback to marker, commit | A exists, B discarded |
| Savepoint after SQL error | A, savepoint, B fails, rollback to marker, commit | A exists if DBMS supports transaction recovery |
| Full rollback after savepoint rollback | A, savepoint, B, rollback to marker, full rollback | Both A and B discarded |
| `releaseSavepoint` | Create marker, release, do not commit | Release does not auto-save data |
| Auto-commit accidentally enabled | Update with `autoCommit=true`, then roll back | Test detects update already committed |
| Interleaved schema/DDL | DDL inside transaction test | Verify DBMS implicit commit; do not use as DML oracle |
| Same-connection observer | Read back before commit | Rejected as proof of commit |
| Concurrent tests | Unique IDs per test | No fixture interference across tests |
| Rollback exception | Simulate cleanup/rollback failure | Original failure preserved; broken connection not reused |
| Commit timeout/network failure | Drop response during commit | Outcome marked uncertain; reconciled |

## 16. Self-Practice Exercises

### Exercise 1 — Spot the Test Flaw

~~~java
connection.setAutoCommit(false);
updateBalance(connection, id, new BigDecimal("500.00"));
BigDecimal value = readBalance(connection, id);
assertEquals(0, new BigDecimal("500.00").compareTo(value));
~~~

**Question:** Does this test prove the commit succeeded? Why or why not?

**Hint:** No; the same transaction sees its own uncommitted changes. You must commit successfully, end the transaction, and read from a different connection.

### Exercise 2 — Two-Table Rollback

The fixture starts with balance `100.00` and 0 events. The writer updates balance to `150.00` and inserts an event, then calls `rollback()`. What minimum assertions are needed?

**Hint:** A fresh connection reads balance with numeric `BigDecimal` comparison and counts events. Expected: `100.00` and 0.

### Exercise 3 — Successful Savepoint

~~~text
BEGIN
UPDATE balance = 120
SAVEPOINT optional
INSERT event
UPDATE balance = 999
ROLLBACK TO optional
COMMIT
~~~

**Question:** What are the final balance and event count?

**Hint:** `120` and 0. Work before the marker was committed by the outer transaction.

### Exercise 4 — Savepoint Followed by Full Rollback

Keep the schedule above, replacing the final `COMMIT` with a full `ROLLBACK`. What is the final balance if the initial committed fixture was `100`?

**Hint:** `100`. Rolling back to a savepoint does not commit part A.

### Exercise 5 — SQL Error and Failed Transaction

On a DBMS where a duplicate-key `INSERT` causes every subsequent SQL statement in the transaction to fail even after Java catches `SQLException`, what must happen if a savepoint was placed before the INSERT to allow continuing?

**Hint:** `rollback(savepoint)` if the DBMS/error kind supports recovery; otherwise roll back the whole transaction. Catching the exception alone does not alter DBMS state.

### Exercise 6 — Framework Automatic Test Rollback

A JUnit test runs inside a framework-created transaction; the service updates data, the same test reads the new value, and the framework rolls back at the end. Why can this test report a misleading result about commit?

**Hint:** The test never observed committed state from an independent transaction; it only read uncommitted data inside the test transaction.

### Exercise 7 — Network Failure During Commit

`commit()` throws a network exception. Can you conclude the payment operation was not committed? What must be added if retrying?

**Hint:** No. You need an idempotency key, unique constraint, and business-state reconciliation over a fresh connection.

### Exercise 8 — Parallel Execution

Two tests both use `account_id=70001` and both run seed/cleanup. What flaky errors can arise, and how do you eliminate them?

**Hint:** Test A may delete test B's fixture, breaking balance/COUNT assertions or triggering unique violations. Use unique IDs per test run or dedicated schemas/databases.

## 17. Checklist Before Accepting the Test Suite

- [ ] Uses a **test database** matching your critical DBMS/driver, never production.
- [ ] Schema created prior to transaction tests; no implicit-commit DDL inside DML oracles.
- [ ] Fixtures **committed before** the writer starts.
- [ ] Unique IDs, clean teardown, and zero test-order dependencies.
- [ ] `setAutoCommit(false)` executes before the first DML statement of the transaction.
- [ ] Commit tests verify **all** required effects from a separate connection.
- [ ] Rollback tests confirm original fixture state and zero uncommitted side rows.
- [ ] Savepoint tests verify state both after `rollback(savepoint)` and after outer `commit()`.
- [ ] `supportsSavepoints()` checked with a clear fail/skip policy.
- [ ] Real SQL error tests verify rollback and failed-transaction behavior per DBMS.
- [ ] Framework `@Transactional` does not mask missing real commits.
- [ ] Resources controlled, rollback on error, and cleanup exceptions never swallowed.
- [ ] Policy exists for dead connections, timeouts, and indeterminate commit outcomes.
- [ ] Sensitive data and credentials excluded from test logs.
- [ ] Outcomes verified by **data assertions**, not mocked API calls alone.

**Conclusion:** Testing `commit`, `rollback`, and `savepoint` in JDBC means verifying **database state after a transaction ends**, not merely Java call ordering. Seed committed fixtures, run DML inside clearly bounded transactions, finish with commit or rollback per scenario, and open a **fresh connection** to inspect both primary and secondary data. Savepoints discard only post-marker work **inside the current transaction**; final commit or full rollback still belongs to the outer transaction. Combine real SQL failures, target-DBMS testing, and safe cleanup to build dependable test results.
