# Testing Failed Batches and Partial Updates in JDBC

## 1. Why Test Batches That Fail Mid-Execution?

In Java applications using **JDBC**, `PreparedStatement.addBatch()` and `executeBatch()` submit multiple parameter sets for one SQL statement. This is useful for data imports, inventory updates, order status synchronization, and scheduled jobs. However, a batch of 1,000 operations is **not automatically an atomic transaction**. If the 400th operation violates a unique key, at least three independent questions arise:

1. **Which commands did the driver attempt?** Did it stop at the failing item or continue executing subsequent items?
2. **What results did the driver report?** What do the elements of `BatchUpdateException.getUpdateCounts()` actually say about each command?
3. **Which changes did the database persist?** Were earlier successful commands `commit`ted or `rollback`ed?

This is the focus of **"Testing Failed Batches and Partial Updates"**, in the **JDBC Testing** chapter of the **JDBC** module. The scope covers drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, batching, error handling, and data verification via standard APIs.

A test asserting only that `executeBatch()` throws an exception is **not enough**. A solid test observes data using an **independent connection after the transaction ends**, separates command errors from transaction outcomes, and documents what depends on the driver/DB.

After this lesson, you will be able to:

- Build fixtures with a failing entry placed amid valid entries.
- Read and interpret `getUpdateCounts()`, `SUCCESS_NO_INFO`, and `EXECUTE_FAILED`.
- Verify all-or-nothing behavior using `autoCommit=false` and `rollback()`.
- Observe partial updates under `autoCommit=true` without **hardcoding** single-driver-specific outcomes.
- Test policies that intentionally allow per-record or per-chunk partial success.
- Guard systems against blind retries, indeterminate commit outcomes, and discrepancies between in-memory databases and deployment engines.

## 2. Distinguishing Four States of a Batch Entry

An entry can pass through these states:

```mermaid
flowchart LR
    Q["Added to batch via addBatch()"] --> S["Sent/attempted by driver"]
    S -->|Success| E["Driver reports count >= 0 or SUCCESS_NO_INFO"]
    S -->|Failure| F["BatchUpdateException / EXECUTE_FAILED"]
    E --> T{"Transaction"}
    T -->|commit succeeds| C["Changes persisted"]
    T -->|rollback succeeds| R["Changes undone"]
    T -->|commit outcome unclear| U["Outcome unknown"]
    F --> T
```

This diagram illustrates logical flow rather than requiring every driver to communicate with the server in identical order. Specifically:

- **Queued:** calling `addBatch()` does not prove SQL executed.
- **Attempted/executed:** the driver may have sent the command and received a response, yet the transaction may still be uncommitted.
- **Reported success:** a non-negative update count or `SUCCESS_NO_INFO` reflects what the driver knows about a command, not durability after rollback.
- **Committed:** data was committed by the transaction and becomes visible per DB isolation/visibility rules.
- **Unknown:** losing connectivity around `commit()` or failing cleanup can leave the client unsure of the final state; never label it rolled back without proof.

| Test Question | Proper Source of Evidence |
|---|---|
| Which commands did the driver report as succeeded/failed? | `executeBatch()` or `BatchUpdateException.getUpdateCounts()` |
| Was the error a constraint, data, or connection failure? | `SQLException`, `SQLState`, DB error code, exception chain |
| Did the transaction roll back? | `connection.rollback()` outcome and re-querying after transaction close |
| Which rows remain after the failure? | `SELECT` using a **fresh Connection**, not counts alone |
| Is behavior stable across driver changes? | Integration tests on the exact engine/version/driver/configuration |

**Core rule:** *execution success* does not equal *commit success*.

## 3. BatchUpdateException and Update Counts Shapes

### 3.1. Key APIs

When a command in a batch fails, JDBC typically throws `java.sql.BatchUpdateException`, a subclass of `SQLException`. Useful methods:

```java
int[] counts = failure.getUpdateCounts();
long[] largeCounts = failure.getLargeUpdateCounts();

String state = failure.getSQLState();
int vendorCode = failure.getErrorCode();
SQLException next = failure.getNextException();
```

Here `failure` is a `BatchUpdateException`. `getUpdateCounts()` returns `int` values; for massive update volumes, look at `executeLargeBatch()` and `getLargeUpdateCounts()` depending on driver support.

Key values inside the array:

| Value | JDBC Constant | Meaning |
|---:|---|---|
| `0` | No dedicated constant | SQL processed and reported 0 affected rows; valid for an unmatched `UPDATE` |
| `1, 2, ...` | No dedicated constant | Affected-row count reported by driver; **not guaranteed committed** |
| `-2` | `Statement.SUCCESS_NO_INFO` | Driver reports command succeeded, exact affected row count unknown/unavailable |
| `-3` | `Statement.EXECUTE_FAILED` | Driver reports that entry failed |

**Never** sum `-2` or `-3` as row counts. When counting inserted records, `SUCCESS_NO_INFO` proves the driver reported success while **not** revealing exact row totals.

### 3.2. Drivers May Stop or Continue After an Error

Suppose an input has four entries; the third entry (index 2) duplicates the first entry's key:

```text
index        0       1       2       3
input       A       B       A       C
            |       |       |       |
              key A inserted a second time -> UNIQUE violation
```

Two reporting behaviors can happen:

**Driver stops on error:**

```text
getUpdateCounts() -> [1, 1]
                          |
   First two commands reported successful before stopping point.
   Entry at index 2 failed under stop-on-error policy;
   index 3 was never attempted under this policy.
```

**Driver continues after error:**

```text
getUpdateCounts() -> [1, 1, -3, 1]
                               |
                       index 2 EXECUTE_FAILED
```

Another driver/DB might report `[1, 1, -3, -3]` because a constraint error marks the transaction aborted so subsequent commands are rejected. When rewriting multiple inserts into a single internal SQL statement, the shape and precision of counts also depend on the driver.

Under the JDBC contract, a stopping driver reports commands completed before the error; a continuing driver may report each command as a row count, `SUCCESS_NO_INFO`, or `EXECUTE_FAILED`. **Do not require tests to receive exact `[1, 1]` or `[1, 1, -3, 1]` across all DBs.**

Some `executeBatch()` errors arrive as a plain `SQLException` rather than `BatchUpdateException` during driver or connection failures. Tests should inspect the actual exception type rather than casting every `SQLException` to `BatchUpdateException`.

### 3.3. The Counts Array Does Not Replace DB Verification

| Statement | Verdict |
|---|---|
| `counts[0] == 1` so row 0 definitely exists after rollback | **False** |
| `counts[2] == EXECUTE_FAILED` means entry 2 errored | True per driver reporting |
| Batch threw an exception so everything prior rolled back automatically | **False** |
| `autoCommit=true` guarantees every successful entry committed independently | **Not universally guaranteed**: drivers may rewrite statements; DBs have statement-level atomicity |
| `autoCommit=false` and rollback succeeds on transactional tables | Changes within the transaction are undone |
| Missing count for an entry means it is safe to resend immediately | **False**, especially during network drops or unclear commit outcomes |

## 4. Preparing a Fixture with a Mid-Batch Failure

### 4.1. Dedicated Schema for Integration Tests

Use a small table with a real constraint:

```sql
CREATE TABLE jdbc_batch_test_items (
    item_id BIGINT PRIMARY KEY,
    label VARCHAR(80) NOT NULL
);
```

This syntax works on many RDBMSs, though check dialect details on specialized engines. Create the table inside an isolated **test database** or test schema; never mutate production data.

To keep observations clear, one test uses four rows:

| Position (0-based) | `item_id` | `label` | Expected Status |
|---:|---:|---|---|
| 0 | `base + 1` | `first` | Valid |
| 1 | `base + 2` | `second` | Valid |
| 2 | `base + 2` | `duplicate` | Duplicates position 1's key |
| 3 | `base + 3` | `last` | Valid on its own, though whether attempted depends on driver |

Here the **duplicate key occurs at index 2**. Whether it surfaces as `BatchUpdateException` with a particular counts array depends on the DB/driver, yet `PRIMARY KEY` triggers a genuine data-driven failure rather than a mocked exception.

Allocate `base` from a **per-run reserved ID block** and verify `base+1..base+3` do not exist beforehand. Never share the same `base` across parallel tests. For repeatable runs, fixtures must perform controlled cleanup or create dedicated schemas/tables per suite.

### 4.2. Conditions for Valid Conclusions

A failing-batch test should keep stable:

- DB engine, JDBC driver, versions, auto-commit setting, and batch-rewrite options.
- Initial fixture data, including pre-existing keys.
- Identical `addBatch()` ordering and SQL statement.
- Transaction policy of the method under test.
- Whether parallel tests touch the same keys/table.
- Observation point: writer connection mid-transaction vs. fresh connection post-transaction.

If a test hits a key left behind by a **previous test**, `executeBatch()` throwing does not prove the intended scenario occurred. Isolated fixtures and cleanup are just as vital as assertions.

## 5. Building Test Helpers with Standard JDBC

The code below provides Java 17+ utilities taking a `DataSource` supplied by the test environment. It requires no vendor-specific driver APIs or mocking libraries; SQL is fixed, and values bind via `PreparedStatement`.

### 5.1. Running a Batch Guaranteed to Hit a Duplicate Key

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Arrays;

public final class BatchFailureProbe {
    public record ErrorReport(
            boolean batchUpdateException,
            String sqlState,
            int vendorCode,
            int[] reportedCounts
    ) {
        public ErrorReport {
            reportedCounts = reportedCounts.clone();
        }

        @Override
        public int[] reportedCounts() {
            return reportedCounts.clone();
        }
    }

    private static final String INSERT_SQL = """
            INSERT INTO jdbc_batch_test_items (item_id, label)
            VALUES (?, ?)
            """;

    private BatchFailureProbe() {}

    /**
     * Assumes IDs base+1 .. base+3 do not yet exist in the DB.
     * Does not commit or roll back the caller's Connection.
     */
    public static ErrorReport runExpectedFailure(
            Connection connection, long base
    ) throws SQLException {
        long[] ids = {
                base + 1, base + 2, base + 2, base + 3
        };
        String[] labels = {
                "first", "second", "duplicate", "last"
        };

        try (PreparedStatement ps =
                     connection.prepareStatement(INSERT_SQL)) {
            for (int i = 0; i < ids.length; i++) {
                ps.setLong(1, ids[i]);
                ps.setString(2, labels[i]);
                ps.addBatch();
            }

            try {
                ps.executeBatch();

                // No error indicates a fixture/test configuration bug:
                // check schema, primary key, auto-commit, and inputs.
                throw new AssertionError(
                        "Expected PRIMARY KEY error but batch succeeded");
            } catch (SQLException failure) {
                if (failure instanceof BatchUpdateException batch) {
                    int[] counts = batch.getUpdateCounts();
                    return new ErrorReport(
                            true,
                            batch.getSQLState(),
                            batch.getErrorCode(),
                            counts == null ? new int[0] : counts
                    );
                }

                return new ErrorReport(
                        false,
                        failure.getSQLState(),
                        failure.getErrorCode(),
                        new int[0]
                );
            }
        }
    }
}
```

**Intentional properties of this helper:**

1. All four entries are added with `setLong`/`setString` and `addBatch()`, never building SQL by concatenating user values.
2. The helper catches `SQLException` from `executeBatch()`, capturing `SQLState`, vendor error code, and counts if present.
3. The helper **never** calls `connection.commit()`, `rollback()`, or `close()`. The caller owns the connection, letting the same helper run under both auto-commit and manual transactions.
4. If the batch succeeds without error, `AssertionError` fails the test: under valid fixtures, duplicate keys must be rejected.
5. `ErrorReport` clones the counts array so callers cannot mutate diagnostic info; this reflects only the **driver report**, not commit state.

Note that `java.util.Arrays` is listed in the imports above without being used inside the helper; it can be removed when adopting this into a codebase. It does not affect JDBC semantics.

### 5.2. Helper to Observe Rows Actually Remaining in the DB

To verify state **after the writer connection closed**, open a **different** Connection from `DataSource`:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.LinkedHashSet;
import java.util.Set;

public final class BatchStateReader {
    private BatchStateReader() {}

    public static Set<Long> presentIds(
            DataSource dataSource, long base
    ) throws SQLException {
        String sql = """
                SELECT item_id
                FROM jdbc_batch_test_items
                WHERE item_id >= ? AND item_id <= ?
                ORDER BY item_id
                """;

        Set<Long> ids = new LinkedHashSet<>();

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setLong(1, base + 1);
            ps.setLong(2, base + 3);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    ids.add(rs.getLong("item_id"));
                }
            }
        }

        return Set.copyOf(ids);
    }
}
```

This method returns present IDs after the query finishes; callers do not hold an open `ResultSet` outside `try-with-resources`. To attribute rows strictly to the **current batch**, tests must ensure keys in `base+1..base+3` **did not exist beforehand** and no other writer intervenes. When baseline rows exist, compare **before/after** snapshots rather than checking only final IDs.

## 6. Testing All-or-Nothing: autoCommit=false and Rollback

### 6.1. Scenario

Goal: a batch with valid initial entries followed by a primary-key violation must **undo every operation in that transaction** when `rollback()` runs.

Preconditions:

- Database/table supports transactions for this `INSERT`.
- Connection is dedicated solely to this test transaction.
- Auto-commit is disabled prior to executing the batch.
- Regardless of whether the driver stops or continues on error, code **rolls back** instead of committing.
- State is re-checked after rolling back and closing the connection.

### 6.2. Rollback Verification Method

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Set;

public final class AtomicBatchCheck {
    private final DataSource dataSource;

    public AtomicBatchCheck(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BatchFailureProbe.ErrorReport verifyRollback(long base)
            throws SQLException {
        // Fixture must have an empty ID range beforehand.
        if (!BatchStateReader.presentIds(dataSource, base).isEmpty()) {
            throw new AssertionError(
                    "Fixture not empty in ID range " + base);
        }

        BatchFailureProbe.ErrorReport report;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "This fixture requires initial autoCommit=true");
            }

            connection.setAutoCommit(false);

            try {
                report = BatchFailureProbe.runExpectedFailure(
                        connection, base);
            } finally {
                // Always attempt rollback, even if the helper or
                // an inner assertion fails.
                connection.rollback();

                // Reached only when rollback succeeds.
                connection.setAutoCommit(true);
            }
        }

        Set<Long> persisted =
                BatchStateReader.presentIds(dataSource, base);

        if (!persisted.isEmpty()) {
            throw new AssertionError(
                    "Rollback did not undo everything: " + persisted);
        }
        return report;
    }
}
```

This example suffices for a **basic integration check**: rollback runs in `finally`; if rollback throws, the test skips the "no rows left" check and reports failure. After closing the connection, a fresh Connection queries the key range to confirm zero batch writes persisted.

**Do not simplify this into** `assertThrows(BatchUpdateException.class, ...)` without checking the DB. That only proves the driver reported an error, not that the application preserved all-or-nothing atomicity.

### 6.3. Limitations of This Pattern and How to Strengthen It

- If `rollback()` fails, transaction state may be uncertain. The sample propagates the error without restoring `autoCommit(true)` if rollback fails. In production, preserve the **original root cause** and attach rollback failures via `addSuppressed(...)` when both happen so cleanup never hides the first error.
- If your production `DataSource` pool defaults to `autoCommit=false`, this example rejects it to avoid accidentally hijacking an existing transaction. Write a runner matching your pool/framework contract.
- This test checks post-rollback state without proving the driver necessarily **executed the first two commands** before failing. Inspect counts and write driver-specific checks if stop/continue mode must be proven.
- Certain DDL, non-transactional table engines, or self-committing stored procedures may not roll back as expected. Never extrapolate from a different test DB to production.
- If an application performs multiple operations in one transaction, verify **every affected table**, not just `jdbc_batch_test_items`.

### 6.4. How JUnit 5 Can Use the Helper

Inside an integration test given `testDataSource` by its fixture:

```java
@Test
void batchFailureRollsBackAllRows() throws SQLException {
    long base = fixture.allocateUnusedIdBlock();

    AtomicBatchCheck check =
            new AtomicBatchCheck(testDataSource);

    BatchFailureProbe.ErrorReport report =
            check.verifyRollback(base);

    assertNotNull(report);
    assertTrue(
            BatchStateReader.presentIds(testDataSource, base).isEmpty()
    );
}
```

This snippet belongs **inside a JUnit 5 test class** importing `org.junit.jupiter.api.Assertions` static methods and `org.junit.jupiter.api.Test`. `fixture.allocateUnusedIdBlock()` is a suite-supplied method issuing IDs isolated from parallel tests; `testDataSource` connects to the test database. There is no built-in JDK factory that automatically spins up a real database without a driver and configuration.

The test avoids hardcoding item counts or exact update-count shapes; the goal here is ensuring **no rows remain after rollback**.

## 7. Testing Partial Updates with autoCommit=true

### 7.1. What Can Happen?

Without an explicit transaction wrapper, drivers and DBs process batch items differently:

- Some commands execute and commit before the failing item hits an error.
- The driver stops at the failing entry without attempting later entries.
- The driver continues sending later entries and marks one or more with `EXECUTE_FAILED`.
- The driver rewrites multiple parameter sets into a single multi-row SQL statement; the DB may reject the whole statement, persisting zero rows from that group.
- Disconnecting during execution or around commit leaves several entries in a state **impossible to deduce completely from counts**.

Consequently, portable tests **must not** assert that for inputs `A, B, B, C`, the first two rows always exist after the failure. That may be true for one configuration, not a universal contract.

### 7.2. An Observation Helper Instead of Forcing One Outcome

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;
import java.util.Set;

public final class AutoCommitBatchCheck {
    public record Observation(
            BatchFailureProbe.ErrorReport error,
            Set<Long> persistedIds
    ) {}

    private final DataSource dataSource;

    public AutoCommitBatchCheck(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Observation observePartialExecution(long base)
            throws SQLException {
        if (!BatchStateReader.presentIds(dataSource, base).isEmpty()) {
            throw new AssertionError(
                    "Fixture ID range already contains data");
        }

        BatchFailureProbe.ErrorReport report;

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "This scenario requires autoCommit=true");
            }

            report = BatchFailureProbe.runExpectedFailure(
                    connection, base);
        }

        // Observe outcome after closing the writer connection.
        Set<Long> persisted =
                BatchStateReader.presentIds(dataSource, base);

        return new Observation(report, persisted);
    }
}
```

Usage inside a diagnostic test:

```java
AutoCommitBatchCheck.Observation observed =
        new AutoCommitBatchCheck(testDataSource)
                .observePartialExecution(base);

System.out.println(
        "counts=" + Arrays.toString(
                observed.error().reportedCounts()));

System.out.println(
        "persisted=" + observed.persistedIds());
```

Here `testDataSource` and `base` come from the fixture; import `java.util.Arrays`. In CI, replace `System.out` with structured logging/test reports capturing DB/driver versions, auto-commit mode, batch rewrite settings, and actual persisted IDs.

**This is an observation probe.** When building regression suites for a **specific chosen driver/version**, teams can lock in verified expectations—such as certain rows being committed. Document that expectation as **a contract of that specific configuration**, not a general rule of JDBC.

### 7.3. Tests Must Clean Up Actually Committed Rows

After an auto-commit run, rows in the `base` range may remain persisted. Cleanup should:

1. Use a **fresh connection** (never reuse a connection left in an error state).
2. Delete **only** the fixture's ID range; never run unfiltered `DELETE` or `TRUNCATE` on a shared table.
3. If cleanup fails, **fail the test** or mark the fixture dirty so subsequent runs are not poisoned.
4. Ensure tests never target production and never delete rows belonging to concurrent tests.

An even stronger strategy gives each suite its own schema/tables with explicit setup/teardown and full environment recreation after severe failures. Since auto-committed rows are already durable, **rolling back later in a new transaction does not erase earlier auto-committed rows**.

## 8. Testing Policies That Intentionally Allow Partial Success

Partial updates can be an **accidental bug**, or an **intentional business policy**: importing 10,000 CSV rows, accepting valid rows, and reporting invalid rows.

Never build this policy by relying on a driver "continuing after error." Instead, pick an **explicit commit unit**.

### 8.1. Three Policies and What to Test

| Policy | Transaction Boundary | Key Assertion |
|---|---|---|
| **All-or-nothing** | One transaction for the whole batch | One item fails → zero batch changes committed |
| **Per-chunk** | One transaction per chunk | Committed chunks stay; failing chunk rolls back completely |
| **Per-item** | One transaction per item | Valid items commit; bad items roll back and report errors independently |

Moving from all-or-nothing to per-chunk or per-item makes "partially saved" an **intentional design**, not a driver accident.

### 8.2. Testing Atomic Chunks

Suppose six inputs are split into two chunks:

```text
Chunk 1 (transaction T1):
    item 1 valid
    item 2 valid
    item 3 valid
    -> commit T1

Chunk 2 (transaction T2):
    item 4 valid
    item 5 duplicate key
    item 6 valid
    -> rollback T2
```

Once the job finishes, use a fresh Connection to verify:

- All three items from chunk 1 exist (starting from an empty ID range).
- Zero new items from chunk 2 exist.
- Success/failure chunk counts match the business report.
- If chunk 2 threw `BatchUpdateException`, log the update counts for analysis without substituting them for DB checks.
- Retry chunk 2 only after fixing bad rows or applying a skip/mark-failed policy.

**Never** claim the whole job is one transaction: chunk 1 already committed and cannot be `rollback()`ed via chunk 2's Connection.

### 8.3. Testing Per-Item with Independent Transactions

A straightforward approach when item counts are modest:

```java
for (InputRow item : items) {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            repository.insertOne(connection, item);
            connection.commit();
            outcomes.add(success(item.id()));
        } catch (SQLException failure) {
            try {
                connection.rollback();
                outcomes.add(rejected(item.id(), failure));
            } catch (SQLException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
                outcomes.add(unknown(item.id(), failure));
            }
        }
    }
}
```

This is **illustrative Java pseudocode**: `InputRow`, `items`, `repository`, `outcomes`, `success`, `rejected`, and `unknown` are application-defined types/helpers. Production code must validate initial connection state / reset state, separate uncertain `commit()` failures from pre-commit SQL errors, and guarantee resource cleanup. In particular, if `commit()` throws after the server may already have committed, **do not immediately label the item REJECTED** just because a subsequent `rollback()` ran or succeeded.

Tests should verify an **outcome model** with at least three states when high reliability is required: `COMMITTED`, `REJECTED`, and `UNKNOWN`. Network drops around commit require reconciliation by business ID; exceptions alone cannot settle it.

### 8.4. Savepoints Are Not Independent Sub-Transactions

If you want to try individual items inside **one transaction** while skipping bad items, JDBC offers `Savepoint`:

```java
Savepoint point = connection.setSavepoint();

try {
    insertOne(connection, item);
} catch (SQLException itemError) {
    connection.rollback(point);
    // Continue only if rollback to savepoint succeeds
    // and business policy allows skipping this item.
}
```

This snippet assumes `connection` has `autoCommit=false`, the DB supports savepoints, and `insertOne` and `item` are application-defined. Savepoints never commit prior work; the outer transaction still has to end after processing items.

Savepoint tests should confirm bad items are undone, prior/subsequent items persist **only if the outer transaction commits**, and a full outer rollback still erases every change within it. Never use savepoints to "recover" from a dropped connection or indeterminate commit state.

## 9. Testing Count-Classification Logic Without a DB

One slice of batch testing belongs cleanly in **pure Java unit tests**, needing no DB: classifying update count codes. Mocks or plain arrays excel here.

### 9.1. A Simple Classifier

```java
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

public final class UpdateCountClassifier {
    public enum Status {
        REPORTED_SUCCESS,
        SUCCESS_WITHOUT_COUNT,
        REPORTED_FAILURE,
        NOT_REPORTED,
        UNKNOWN_CODE
    }

    public record Entry(int index, Status status, int updateCount) {}

    private UpdateCountClassifier() {}

    public static List<Entry> classify(
            int submitted, int[] counts
    ) {
        if (submitted < 0 || counts == null
                || counts.length > submitted) {
            throw new IllegalArgumentException(
                    "Invalid classifier input");
        }

        List<Entry> result = new ArrayList<>();

        for (int i = 0; i < submitted; i++) {
            if (i >= counts.length) {
                result.add(new Entry(
                        i, Status.NOT_REPORTED, 0));
                continue;
            }

            int count = counts[i];
            Status status;

            if (count == Statement.SUCCESS_NO_INFO) {
                status = Status.SUCCESS_WITHOUT_COUNT;
            } else if (count == Statement.EXECUTE_FAILED) {
                status = Status.REPORTED_FAILURE;
            } else if (count >= 0) {
                status = Status.REPORTED_SUCCESS;
            } else {
                status = Status.UNKNOWN_CODE;
            }

            result.add(new Entry(i, status, count));
        }

        return List.copyOf(result);
    }
}
```

**Note on semantics:** `REPORTED_SUCCESS` for non-negative counts—including `0`—only means the driver reported the SQL was processed. It **does not assert** the item met its business contract (e.g., an `UPDATE` requiring one affected row) or committed.

`NOT_REPORTED` means no entry existed in the counts array. When a driver stops per standard rules, this covers commands from the error point onward; however, missing info from dropped connections or rewrites needs deeper diagnosis. Never label every `NOT_REPORTED` item as "definitely unexecuted and safe to retry."

### 9.2. Illustrative Unit Tests

With JUnit 5:

```java
@Test
void stopOnErrorReportsOnlyPrefix() {
    var result = UpdateCountClassifier.classify(
            4, new int[] {1, 1});

    assertEquals(
            UpdateCountClassifier.Status.REPORTED_SUCCESS,
            result.get(0).status());

    assertEquals(
            UpdateCountClassifier.Status.NOT_REPORTED,
            result.get(2).status());
}

@Test
void continueOnErrorContainsFailureMarker() {
    var result = UpdateCountClassifier.classify(
            4,
            new int[] {1, 1, Statement.EXECUTE_FAILED,
                       Statement.SUCCESS_NO_INFO});

    assertEquals(
            UpdateCountClassifier.Status.REPORTED_FAILURE,
            result.get(2).status());

    assertEquals(
            UpdateCountClassifier.Status.SUCCESS_WITHOUT_COUNT,
            result.get(3).status());
}

@Test
void zeroCountIsNotExecuteFailed() {
    var result = UpdateCountClassifier.classify(
            1, new int[] {0});

    assertEquals(
            UpdateCountClassifier.Status.REPORTED_SUCCESS,
            result.get(0).status());
    assertEquals(0, result.get(0).updateCount());
}
```

These snippets live inside a JUnit class importing `org.junit.jupiter.api.Test`, assertions from `org.junit.jupiter.api.Assertions`, and `java.sql.Statement`. These unit tests verify **interpretation rules**, not whether the DB committed or whether a driver actually produces such arrays.

## 10. Failure Types to Include in Batch Integration Tests

### 10.1. Constraint Violations

- **PRIMARY KEY / UNIQUE:** two items sharing a key, as in Section 4's fixture.
- **FOREIGN KEY:** inserting a child row referencing a nonexistent parent key.
- **NOT NULL:** sending SQL NULL to a required column.
- **CHECK:** supplying a negative quantity to a `quantity > 0` column.

Constraint errors typically carry SQLState class `23`, though exact codes vary by DB. PostgreSQL, MySQL, and SQL Server differ in vendor codes and message formatting; **do not hardcode PostgreSQL's `23505` inside multi-DB test suites**.

Also test **deferrable** constraints if your DB supports them. With constraints deferred until commit, `executeBatch()` may report success while `commit()` fails. Tests must span the commit boundary rather than asserting only around `executeBatch()`.

### 10.2. Type Conversion and Data Limit Errors

For example, sending strings longer than `VARCHAR(80)` or out-of-range numbers. Some DBs reject them, while others warn or truncate depending on SQL mode. When a test expects a guaranteed failure, pick a constraint **enforced deterministically by the target DB** instead of relying on inconsistent truncation rules.

SQLState class `22` typically represents data/conversion errors; an exception of type `SQLDataException` is one signal, though drivers may throw other subclasses.

### 10.3. Syntax Errors

If the SQL in `PreparedStatement` has invalid syntax or references a nonexistent column, it may fail **before the batch even runs**—at `prepareStatement()` or `executeBatch()`, depending on the driver. "Mid-batch failure" tests should trigger data constraint violations rather than syntax errors, since syntax errors can prevent the entire batch from executing at all.

### 10.4. Connection Losses, Timeouts, and Cancellation

When a connection drops, `SQLException` may lack complete counts, or the transaction outcome may be uncertain. Controlled simulations should test:

- Connection drop before sending the batch.
- Connection drop after the driver sent part of the batch.
- Connection drop inside `executeBatch()`.
- Statement timeout/cancellation while the DB is executing.
- Network loss right during `commit()` or while reading the commit response.
- Failing `rollback()` or `close()` following a primary error.

Never assume from a single disconnect experiment that every DBMS behaves identically. Use **fault injection** in an isolated test environment—never intentionally disrupt production connectivity.

## 11. Driver Rewrites and Why Per-Item Mapping Gets Tricky

Some JDBC drivers support batch optimizations—for example, rewriting multiple `INSERT` parameter sets into a single multi-row SQL statement. This improves throughput yet changes error reporting, update counts, and generated keys.

Original logical statements:

```sql
INSERT INTO items (id, label) VALUES (?, ?); -- item 0
INSERT INTO items (id, label) VALUES (?, ?); -- item 1
INSERT INTO items (id, label) VALUES (?, ?); -- item 2
```

A driver may rewrite them into something equivalent to:

```sql
INSERT INTO items (id, label)
VALUES (?, ?), (?, ?), (?, ?);
```

If one row in the multi-row statement violates a constraint, the DB can reject **that entire statement**. Consequently, outcomes may differ from executing three standalone statements under `autoCommit=true`.

In tests, record:

| Factor | Significance |
|---|---|
| JDBC driver version | Batching behavior often changes across versions |
| Rewrite / batch-optimization properties | Controls actual SQL statements transmitted |
| DB engine/version | Transaction, constraint, and update-count semantics |
| Auto-commit and isolation | Determines rollback scope |
| Item count and SQL kind | Single-row insert, upsert, update, or stored procedure |
| Whether generated keys are requested | Can alter whether driver rewrites batches |
| Chunk size | Driver may split batches at internal thresholds |

If an application must know exactly which items succeeded, a failed batch with coarse counts may require **rolling back the chunk and re-evaluating items in separate transactions**, or pre-validating inputs, rather than guessing from `getUpdateCounts()`.

### 11.1. Generated Keys on Failed Batches

When inserts request `Statement.RETURN_GENERATED_KEYS`, some drivers return generated keys via `getGeneratedKeys()` after a batch. Yet on failed batches, continue-on-error runs, or rewrites, **never** assume the returned key count matches successful inputs or aligns 1–1 in input order.

For idempotency and reconciliation, maintain an **application-supplied stable request ID** alongside generated keys. Tests must verify key mapping per the actual driver contract instead of zipping generated keys blindly with input indices.

## 12. Testing Retries After Batch Failures

### 12.1. Never Retry Reflexively

| Root Cause | Retry Whole Batch? | Reason |
|---|---|---|
| `UNIQUE` violation | Not blindly | Duplicate data stays duplicate |
| `CHECK` / `NOT NULL` violation | No | Input violates data contract |
| Bad SQL / column / schema | No | Fix code or migration |
| Deadlock or serialization failure | Possibly | Only after disposing old transaction, in a new transaction, with bounded retries |
| Connection lost before SQL ran | Possibly | If zero impact is certain, retry with backoff |
| Connection lost mid-batch or around commit | Not blindly | Writes may have committed or outcome is unknown |
| Chunked batch where prior chunk committed | Never resend full job | Use checkpoints and per-chunk/item idempotency |

`SQLTransientException` only hints that an error *might* be temporary. It **does not prove** an already-sent `INSERT` is safe to repeat.

### 12.2. Testing Idempotency with Request Keys

A reliable import design uses a `request_id` or stable business key storing processing status. In tests:

1. Submit a valid batch with deterministic request IDs and commit.
2. Simulate the caller **missing** the final response; do not delete rows to make the test look clean.
3. Resubmit the exact same request under the application's idempotency policy.
4. Verify records and business side effects **are not duplicated**.
5. Resubmit the same request ID with a **different** payload; verify the app detects the conflict instead of silently treating it as identical.
6. Verify "in-progress / completed / unknown" states if your workflow models them.

Adding a `UNIQUE(request_id)` constraint prevents duplicate rows, yet is **not enough** to stop all business side effects from running twice. If an import updates inventory, sends notifications, or writes downstream systems, test the full chain of effects.

## 13. Testing Across Three Levels

| Level | What It Verifies | What It Cannot Replace |
|---|---|---|
| **Unit tests** | Count classification, error mapping, retry decisions, mocked orchestrator `rollback()` calls | Real database and driver behavior |
| **Real-DB integration tests** | Constraints, driver-reported counts, transaction rollback/commit, surviving rows after errors | Behavior under heavy load or diverse network faults |
| **Controlled fault/load tests** | Disconnects, timeouts, batch rewrites, contention, pool exhaustion, uncertain commits | Correctness of individual SQL logic |

### 13.1. Minimum Integration Test Matrix

| Scenario | Setup | Key Assertions |
|---|---|---|
| Full batch succeeds | `autoCommit=false`, no errors | Post-commit rows complete; verify count and values |
| Failure at first index | Duplicate key at item 0 | Do not assume later items ran; roll back and check DB |
| Failure at middle index | Duplicate key at item 2 | Record counts, roll back all, verify zero new rows |
| Failure at last index | Duplicate key at final item | Despite earlier counts, rollback removes every transaction change |
| Stopping driver | Driver/config with stop policy | Prefix counts per driver contract; make no universal claims on later items |
| Continuing driver | Driver/config genuinely supporting it | `EXECUTE_FAILED` or proper diagnostics; check DB state |
| `SUCCESS_NO_INFO` | Driver/config emitting it | Do not add `-2` into row sums; still treat as reported success |
| `UPDATE` affecting 0 rows | Non-matching `WHERE` | Handle per business contract without mistaking for SQL error |
| Partial commit under auto-commit | No transaction wrapping batch | Observe actually persisted rows; avoid one rigid cross-DB expectation |
| All-or-nothing | Transaction wrapping batch | Rollback succeeds → zero new changes remain |
| Chunked batches | Chunk 1 commits, chunk 2 fails | Chunk 1 retained, chunk 2 rolled back |
| Per-item | One item fails, later items valid | Valid rows persisted when policy allows |
| Failure at commit | Deferrable constraint or fault injection | Verify outcome, not just exceptions at executeBatch |
| Mid-batch disconnect | Fault injection | Never infer committed subset from incomplete counts |
| Retry after rollback | Recoverable transient error | Runs only in a fresh transaction per retry policy |
| Retry on uncertain commit | Idempotency key and reconciliation | Zero duplicate business side effects |
| Two tests running concurrently | Isolated fixture IDs/tables | No interference with each other's rows or cleanup |
| Driver rewrite on/off | Same query/dataset, toggled setting | Document differences in counts and final state |

### 13.2. Both Negative and Positive Assertions Matter

For a rolled-back transaction:

- **Positive:** confirm `SQLException` occurred on the duplicate-key entry; record driver SQLState/vendor code.
- **Negative:** confirm **zero** new rows exist in the test range after rollback.
- **Structural:** confirm Connection closed/returned to pool; no leaked `ResultSet` or statement.
- **Business:** if the transaction also touched audit tables or inventory, verify those effects vanished too.
- **Repeatable:** re-run on a fresh ID block; outcomes must not depend on prior runs.

A suite asserting only "exception thrown" easily misses bugs like calling `commit()` inside `catch`, returning a connection with an open transaction to the pool, or opening a second connection mid-batch.

## 14. Controlling Transaction Cleanup and Secondary Failures

A tricky case occurs when `executeBatch()` throws `BatchUpdateException` and then `rollback()` also fails. Coordination code should preserve **the primary cause** and attach the cleanup failure:

```java
SQLException primary = null;

try {
    statement.executeBatch();
    connection.commit();
} catch (SQLException failure) {
    primary = failure;

    try {
        connection.rollback();
    } catch (SQLException rollbackFailure) {
        failure.addSuppressed(rollbackFailure);
    }

    throw failure;
}
```

This excerpt sits inside a caller-created transaction; `statement` and `connection` must still be closed properly by their owner. If `commit()` succeeded and subsequent cleanup failed, the caller might receive an exception despite persisted writes; never classify every exception as "transaction definitely failed."

In tests, simulate:

- `executeBatch()` fails, followed by successful rollback.
- `executeBatch()` fails, followed by failing rollback.
- `commit()` throws due to network drop.
- Closing statement/connection throws after commit.
- DBMS marks transaction aborted after an SQL error and rejects further commands until rollback.

**Never** set `autoCommit(true)` to "reset" a connection while a transaction remains unresolved: per JDBC, switching auto-commit during an active transaction can commit it. If connection state is uncertain, the pool/driver must safely evict or reset it.

Also distinguish testing "rollback succeeded" from "rollback was called": a mock verifying `rollback()` never proves the DB undid changes.

## 15. Measuring Performance Under Failure Scenarios, Not Only Happy Paths

Batching is often chosen to cut round trips and boost throughput. Yet if 1% of entries fail, total throughput can behave completely differently than in an all-valid benchmark.

Variables to measure:

| Variable | Values to Test | What to Observe |
|---|---|---|
| Batch size | 10, 100, 1,000 | Send time, rollback cost, error pinpointability |
| Failing entry position | Beginning, middle, end | Attempted commands and wasted work |
| Failure rate | 0%, 0.1%, 1%, 10% | Effective throughput, actually committed items |
| Error kind | Constraint, conversion, deadlock, connection | Differing retry/rollback paths |
| Auto-commit | `true` vs. `false` | Partial commit semantics |
| Rewrite | On/off if supported by driver | Executed SQL, counts, speed, and atomicity |
| Concurrency | 1, 5, 20 workers | Lock waits, deadlocks, pool waits |
| Data skew | Small, large, skewed keys | Index/lock impact and transaction duration |

Useful metrics include: **successfully committed** rows/second, failed batch count, rollback latency, p95/p99, connection hold duration, retry count, and items needing reconciliation. Do not measure `executeBatch()` calls per second alone.

If benchmarks skip cleanup between runs, keys collide over time and later measurements diverge, ruining repeatability. Also never run disconnect fault injection against production DBs.

## 16. Anti-Patterns to Spot in Code Reviews

| Anti-Pattern | Why It Is Wrong | How to Test / Prevent |
|---|---|---|
| `catch(BatchUpdateException) { log; }` then `commit()` | May commit unintended partial rows or hit aborted transaction state | Integration test mid-batch failures and inspect all tables |
| Requiring `counts.length == items.size()` on all errors | Stopping drivers return shorter arrays | Test both stop and continue behaviors; avoid hardcoding shapes |
| Treating `counts[i] > 0` as committed | Counts report execution only | Re-read after commit/rollback on a fresh connection |
| Treating `SUCCESS_NO_INFO == failure` | `-2` means success without row count | Unit test count classification |
| Treating `EXECUTE_FAILED == -3 rows` | It is a status code, not a row count | Never add status codes into totals |
| Assuming `executeBatch()` error auto-rolls back | Auto-commit, rewrites, and DBs vary | Test post-error data with `autoCommit=true/false` |
| Running more SQL after a transaction error | DB may mark transaction aborted | Roll back fully or to a valid savepoint |
| Using another connection for one transaction step | Changes sit outside the batch's transaction | Test rollback across all related tables |
| Resending entire batch after timeout | Can duplicate rows if commit status was unclear | Idempotency and retry tests |
| Claiming rollback works using JDBC mocks | Mocks do not simulate DB transactions | Integration tests on real engine/driver |
| Cleaning tests via `TRUNCATE` on a shared table | Wipes other tests' rows and may implicitly commit | Dedicated schemas/IDs and scoped cleanup |
| Ignoring rollback/close exceptions | Hides primary error or uncertain state | Test suppressed exceptions and outcome models |
| Benchmarking failed batches on 10 rows vs. millions | Misses skew, indexes, and concurrent load | Representative datasets and stress/fault tests |

## 17. Practice Exercises

### Exercise 1 — Prove Full-Batch Rollback

Create `jdbc_batch_test_items` in a test database, pick an unused ID range, then:

1. Call `AtomicBatchCheck.verifyRollback(base)`.
2. Record `SQLException` class, `SQLState`, vendor code, and `reportedCounts`.
3. Verify `BatchStateReader.presentIds(dataSource, base)` is empty.
4. Move the failing entry to the start or end of the batch and re-verify rollback.
5. Explain why counts can report two successful entries while the DB contains zero rows after rollback.

### Exercise 2 — Observe Partial Updates

Run `AutoCommitBatchCheck.observePartialExecution(base)` on a **different ID block**. Save a report:

```text
DB / driver version:
batch rewrite config:
autoCommit:
SQLState / vendor code:
getUpdateCounts:
persisted IDs from new Connection:
conclusion:
```

Then:

1. Compare every ID reported by the driver with every ID actually present.
2. Toggle rewrite options if supported by your driver and re-measure on a fresh ID block.
3. Never generalize this driver's outcome into a rule for every DB.
4. Clean up committed rows with a scoped fixture and re-run to verify repeatability.

### Exercise 3 — Explicitly Define Partial Success Outcomes

Build two import variants:

- **Chunk transactions:** chunk 1 has valid rows; chunk 2 contains a duplicate key.
- **Per-item transactions:** each row is independent; one bad row does not discard valid committed rows.

Write tests counting new rows per group from a fresh Connection. Add a disconnect test at commit (under fault injection) and explain why `UNKNOWN` is required instead of "definitely failed."

### Exercise 4 — Unit Test the Count Classifier

Test `UpdateCountClassifier.classify()` with:

```text
[1, 1]               for 4 inputs
[1, 1, -3, 1]        for 4 inputs
[-2, 0, -3]          for 3 inputs
[]                   for 4 inputs
```

Verify unreported items are **not** labeled guaranteed rolled back or safe to retry. From the classified entries, design a report with **two independent fields**: driver status and transaction status.

## 18. Summary

- **Testing failed batches must observe exceptions, update counts, and post-transaction database state**—not merely assert `executeBatch()` threw an error.
- **`BatchUpdateException.getUpdateCounts()` may be a short prefix or an array containing `EXECUTE_FAILED`**, depending on driver stop/continue policy; `SUCCESS_NO_INFO` signals success without a specific row count.
- **Executed does not mean committed.** With proper transactions and successful rollback, work run prior to the failure is undone.
- **Auto-commit can leave partial rows behind**, though exact surviving rows must not be assumed across all engines/drivers. Always inspect via a fresh connection.
- **To accept partial success, define explicit commit units**: per chunk or per record, paired with clear outcome models and matching cleanup/retry policies.
- **Network/commit failures can leave outcomes uncertain**; use stable request IDs, idempotency, reconciliation, and bounded retries.
- **Integration tests on the exact DB/driver are mandatory** to verify transactions, batch rewrites, constraints, and persisted state; mocks fit pure Java logic only.
- **Independent fixtures and representative data** keep tests repeatable and safe; always test start/middle/end errors and verify JDBC resources close properly.
