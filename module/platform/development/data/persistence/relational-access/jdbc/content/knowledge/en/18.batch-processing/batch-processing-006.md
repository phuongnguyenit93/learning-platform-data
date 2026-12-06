# Handling Failed Batch Commands and Already Executed Parts in JDBC

## 1. The Problem: When One Command in a Batch Fails, What Happens to the Others?

**Batch processing** in JDBC allows grouping multiple SQL commands to reduce round trips between a Java application and a database. With `PreparedStatement`, an application can bind multiple parameter sets via `addBatch()` and then call `executeBatch()` once. However, if one entry violates a unique key, contains an invalid value, or encounters a dropped connection, the critical question is:

> Have the entries before or after the failing command been executed, and which changes were actually saved to the database?

The answer depends on the **batch results reported by the driver**, the stop/continue policy on error, **transaction** usage, and `commit`/`rollback` state. The terms **executed** and **committed** are not synonymous.

This lesson belongs to the **Batch Processing** chapter of the **JDBC** module, within the scope of relational database access using drivers, `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, transactions, error handling, and performance via standard APIs. After this lesson, you will be able to:

1. Read `BatchUpdateException` and `getUpdateCounts()` to understand the status **reported by the driver** for each command.
2. Distinguish a driver that **stops at the failing entry** from a driver that **continues trying remaining entries**.
3. Decide explicitly when to roll back the entire batch and when to allow partial success.
4. Handle `Statement.SUCCESS_NO_INFO`, `Statement.EXECUTE_FAILED`, entries missing update counts, and transaction errors.
5. Design logging, testing, chunking, retry, and reconciliation mechanisms to prevent data loss or duplicate writes.

## 2. How Batching Operates in JDBC

Suppose an application imports inventory data into a table with a unique request key:

```sql
CREATE TABLE inventory_imports (
    request_id VARCHAR(50) PRIMARY KEY,
    sku        VARCHAR(80) NOT NULL,
    quantity   INTEGER NOT NULL CHECK (quantity > 0)
);
```

This `CREATE TABLE` syntax is illustrative; check exact data types and constraints for your DBMS. Each `request_id` represents an import request and must be unique.

The application adds four parameter sets to one batch:

| Batch position | `request_id` | `sku` | `quantity` | Initial assumption |
|---:|---|---|---:|---|
| 0 | `req-101` | `SKU-A` | 10 | Expected valid |
| 1 | `req-102` | `SKU-B` | 5 | Expected valid |
| 2 | `req-101` | `SKU-C` | 2 | Duplicate key with entry 0 |
| 3 | `req-103` | `SKU-D` | 7 | Expected valid |

Write example:

```java
String sql = """
        INSERT INTO inventory_imports (request_id, sku, quantity)
        VALUES (?, ?, ?)
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (ImportItem item : items) {
        ps.setString(1, item.requestId());
        ps.setString(2, item.sku());
        ps.setInt(3, item.quantity());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
    // Reached only when executeBatch() completes normally.
}
```

This snippet assumes `connection` and `items` already exist, with `ImportItem` being a Java record holding the three values above. It illustrates batch execution without handling transactions or errors yet. `PreparedStatement` uses `?` placeholders and setters to pass properly typed **values** without concatenating user data directly into SQL.

The `addBatch()` loop adds parameter sets to the list of pending commands; it is **not proof** that rows have been saved. When `executeBatch()` is called, the driver sends or executes those commands in whatever manner it supports. Some drivers may optimize by combining operations, so never assume "each `addBatch()` call equals one network round trip."

## 3. `executeBatch()`, `BatchUpdateException`, and Update Counts

### 3.1. When a Batch Completes Normally

`executeBatch()` returns an `int[]` whose elements describe execution outcomes for the commands added to the batch. In standard JDBC, the values to understand are:

| Value `counts[i]` | Meaning | What can be concluded? |
|---|---|---|
| Non-negative integer, e.g., `0`, `1`, `3` | Affected row count reported by the driver | Command was processed; this number **does not confirm commit** |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Command reported as executed successfully, without a concrete row count | Success signal present; exact affected row count **unknown** |
| `Statement.EXECUTE_FAILED` (`-3`) | Corresponding command failed | Commonly seen in `BatchUpdateException` arrays when the driver continues after an error |

The constants `SUCCESS_NO_INFO` and `EXECUTE_FAILED` reside on `java.sql.Statement`. **Never treat `-2` as negative two rows**, and never add `-3` into update totals.

For `UPDATE ... WHERE id = ?`, an update count of `0` may mean the SQL executed cleanly but **matched no rows**. If business rules require exactly one row, that is a **business contract failure**, even if JDBC threw no exception. Conversely, with some statement types or drivers, `SUCCESS_NO_INFO` is normal even though the application gets no concrete row count.

### 3.2. When an Entry Fails

If `executeBatch()` encounters an error, JDBC may throw `java.sql.BatchUpdateException` (a subclass of `SQLException`). Retrieve diagnostic info using:

```java
try {
    int[] counts = statement.executeBatch();
    // Evaluate counts against the business contract.
} catch (BatchUpdateException failure) {
    int[] reported = failure.getUpdateCounts();
    String sqlState = failure.getSQLState();
    int vendorCode = failure.getErrorCode();

    // reported reflects what the driver reported; not commit confirmation.
    throw failure;
}
```

`statement` is a `PreparedStatement` containing the batch. This snippet requires importing `java.sql.BatchUpdateException`.

Beyond `getUpdateCounts()`, `BatchUpdateException` provides `getLargeUpdateCounts()` returning `long[]` when large row counts need wider representation; `executeLargeBatch()` likewise uses `long[]`. Align your API choice with your data scale and driver capabilities.

**Important characteristic:** JDBC allows a driver either to **stop** on a failing entry or to **continue** trying remaining entries. These two behaviors produce different shapes for the update counts array.

## 4. The Two Behaviors: Stop vs. Continue After Error

In the 4-element example from Section 2, suppose the third command (index 2) violates the `PRIMARY KEY`:

### 4.1. Driver Stops on Error

One reporting scenario might be:

```text
Batch index :   0     1     2     3
Data        : req101 req102 req101 req103

Update counts from BatchUpdateException:
                [1,    1]
                       ^ first 2 elements reported successful

Index 2 element: command causing error at stop point
Index 3 element: not attempted under stop policy
```

If the driver follows JDBC's stop-on-error mode, `getUpdateCounts()` has one entry for each command that succeeded **before** encountering the failure. The array length is smaller than the total number of commands added to the batch.

The array `[1, 1]` **does not mean** those two rows definitely exist in the DB when the method returns. If the transaction rolls back, both changes are undone. If the connection broke or an error occurred during transmission, verify actual state before drawing business conclusions.

### 4.2. Driver Continues After Error

Another reporting scenario might be:

```text
Batch index :   0     1      2       3
Update counts: [1,    1,    -3,      1]
                              |
                              +-- Statement.EXECUTE_FAILED
```

When a driver continues, the update counts array usually has one element **for every command in the batch**. Failed elements are marked with `Statement.EXECUTE_FAILED`; succeeded elements contain row counts or `SUCCESS_NO_INFO`.

With DBMSs that mark a transaction as "aborted after an SQL error," subsequent commands may keep failing until rollback. Thus, the concrete array could look like `[1, 1, -3, -3]`, depending on the DB, driver, and execution policy. Do not assume element 3 is guaranteed to succeed simply because its own data is valid in isolation.

### 4.3. What Can and Cannot Be Inferred From the Array

| Statement | True or false? | Reason |
|---|---|---|
| `counts[i] == 1` means the driver reported one affected row | True | That is the command's update count |
| `counts[i] == 1` means the row is committed | **False** | It may still be inside a transaction and get rolled back |
| `SUCCESS_NO_INFO` means the command failed | **False** | It is a success signal, with unknown row count |
| `EXECUTE_FAILED` means an element failed | True | It is the code reporting command failure |
| An array shorter than the input always means everything else committed/rolled back | **False** | Update counts do not replace transaction state |
| No exception means all business contract rules passed | **False** | Some `UPDATE` commands can return `0` rows |
| `BatchUpdateException` means the whole batch automatically rolls back | **False** | Depends on transaction setup and DB mechanisms |

A critical rule during failure analysis is **never to label items "committed" solely from update counts**. Execution results are one layer of information; transaction outcomes are another layer.

## 5. Three States to Keep Separate: Queued, Executed, and Committed

```mermaid
flowchart TD
    A["setXxx and addBatch()"] --> B["Queued in batch"]
    B --> C["executeBatch()"]
    C --> D{"How did the driver execute each command?"}
    D --> E["Reports count >= 0 or SUCCESS_NO_INFO"]
    D --> F["Reports EXECUTE_FAILED / stops / drops connection"]
    E --> G{"Did the transaction commit successfully?"}
    G -->|Yes| H["Changes are committed"]
    G -->|No, rolled back| I["Executed changes are undone"]
    F --> J["Read BatchUpdateException; decide rollback, recovery, or reconciliation"]
```

- **Queued:** `addBatch()` called; no execution commitment yet.
- **Executed:** driver/DB reported execution or affected row counts, but changes may **not yet be committed**.
- **Committed:** transaction completed successfully and the DB durably accepted the writes per its guarantees.

A timeout or dropped connection around `commit()` can leave the application **uncertain** whether the commands committed or not, because the server's response may have been lost. This is an **unknown outcome**, and should not be lumped into "failed, safe to retry."

This distinction is vital for operations with external or side-effect impact: creating orders, recording financial entries, issuing coupons, deducting stock, or generating keys. Blind batch retries can create duplicate records or double-apply business actions.

## 6. Designing an All-or-Nothing Batch

When business rules require **all rows to succeed together, or none to be saved**, you should:

1. Obtain **one** `Connection` from `DataSource`.
2. Disable `autoCommit` before executing write commands.
3. Queue the batch and execute with `executeBatch()`.
4. Inspect update counts against the business contract.
5. Call `commit()` only after all conditions succeed.
6. On error, attempt `rollback()` **on that same `Connection`**; never catch the error and commit the rest.
7. Close `PreparedStatement` and `Connection` via `try-with-resources`.

### 6.1. Complete Java Example

The code below uses Java 17+, `javax.sql.DataSource`, and standard JDBC APIs. It requires the provided `Connection` to start with `autoCommit=true` so it does not hijack a transaction already opened by a caller. For differently configured pools, use a transaction manager with its own contract.

```java
import javax.sql.DataSource;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;

public final class InventoryBatchImporter {
    public record ImportItem(
            String requestId,
            String sku,
            int quantity
    ) {}

    public record BatchReceipt(
            int commands,
            long reportedAffectedRows,
            int commandsWithoutCount
    ) {}

    private static final String INSERT_SQL = """
            INSERT INTO inventory_imports (request_id, sku, quantity)
            VALUES (?, ?, ?)
            """;

    private final DataSource dataSource;

    public InventoryBatchImporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public BatchReceipt importAll(List<ImportItem> items)
            throws SQLException {
        Objects.requireNonNull(items, "items");
        validate(items);

        if (items.isEmpty()) {
            return new BatchReceipt(0, 0, 0);
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Connection is already in a manual transaction context");
            }

            connection.setAutoCommit(false);

            boolean transactionResolved = false;
            Throwable originalFailure = null;

            try {
                int[] counts;

                try (PreparedStatement ps =
                             connection.prepareStatement(INSERT_SQL)) {
                    for (ImportItem item : items) {
                        ps.setString(1, item.requestId());
                        ps.setString(2, item.sku());
                        ps.setInt(3, item.quantity());
                        ps.addBatch();
                    }

                    try {
                        counts = ps.executeBatch();
                    } catch (BatchUpdateException batchFailure) {
                        // Preserve the exception and update counts so the
                        // caller can diagnose after rollback.
                        throw batchFailure;
                    }
                }

                if (counts.length != items.size()) {
                    throw new SQLException(
                            "Update counts length does not match input size");
                }

                long affectedRows = 0;
                int unknownCounts = 0;

                for (int count : counts) {
                    if (count >= 0) {
                        affectedRows += count;
                    } else if (count == Statement.SUCCESS_NO_INFO) {
                        unknownCounts++;
                    } else {
                        throw new SQLException(
                                "Batch has unsuccessful result code: "
                                        + count);
                    }
                }

                // For single-row INSERT, a count of 0 violates this
                // example's contract. If the driver withholds row
                // counts, SUCCESS_NO_INFO is still accepted.
                for (int count : counts) {
                    if (count == 0) {
                        throw new SQLException(
                                "INSERT succeeded at SQL level but count = 0");
                    }
                }

                connection.commit();
                transactionResolved = true;

                return new BatchReceipt(
                        items.size(), affectedRows, unknownCounts);
            } catch (SQLException | RuntimeException | Error failure) {
                originalFailure = failure;

                try {
                    connection.rollback();
                    transactionResolved = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            } finally {
                // Restore autoCommit only after the transaction
                // has been cleanly resolved (committed/rolled back).
                if (transactionResolved) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }
    }

    private static void validate(List<ImportItem> items) {
        for (int i = 0; i < items.size(); i++) {
            ImportItem item = Objects.requireNonNull(
                    items.get(i), "items[" + i + "]");

            if (item.requestId() == null
                    || item.requestId().isBlank()
                    || item.requestId().length() > 50
                    || item.sku() == null
                    || item.sku().isBlank()
                    || item.sku().length() > 80
                    || item.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "Invalid ImportItem at index " + i);
            }
        }
    }
}
```

**Key points in the example:**

- All elements share one `PreparedStatement` and one `Connection`. `executeBatch()` may run several statements before throwing `BatchUpdateException`; the outer `catch` block still rolls back **the entire transaction**.
- `validate` performs only basic syntactic data checks before opening a connection; the `PRIMARY KEY` constraint in the DB remains the authoritative check under concurrency. Two items with the same `requestId` in the same batch will also trigger a constraint failure if the DB executes both.
- Non-negative counts are summed into `reportedAffectedRows`, while `SUCCESS_NO_INFO` increments `commandsWithoutCount`. Therefore `reportedAffectedRows` is **not the exact total** if `commandsWithoutCount > 0`.
- For single-row-per-input `INSERT`s here, an update count of `0` is an anomaly to investigate; deciding whether it is an error differs if SQL uses `ON CONFLICT DO NOTHING` or an `UPDATE` allowed to match 0 rows.
- The `Connection` may come from a pool. You must finish `commit`/`rollback` before returning it to the pool. If rollback fails, the code **does not** call `setAutoCommit(true)`, because toggling auto-commit while an unresolved transaction remains open could trigger an unintended commit.
- If `commit()` succeeds but restoring `autoCommit` or `close()` throws an error, the caller still receives an exception **after the data has committed**. Critical systems need request IDs and dedicated reconciliation.

A transaction guarantees all-or-nothing only if **the DB engine, tables, and statement types properly support transactions**. DDL with implicit commits, external non-DB operations, or non-transactional storage engines may not roll back as desired. Test against a real DB rather than relying on code inspection alone.

### 6.2. What Is the State After Rollback?

Suppose `req-101` and `req-102` executed before index 2 failed, and the update counts array recorded them as successful. If `connection.rollback()` succeeds on a transactional DB, new records created by **this transaction** are undone; existing records from other transactions remain untouched.

To verify, open a **fresh connection after the method completes** and query by `request_id`. Never treat positive values in `getUpdateCounts()` as proof that data survived a rollback.

## 7. Reading and Reporting Failure Positions in `BatchUpdateException`

### 7.1. Parser for Driver-Reported Statuses

A diagnostic utility can pair each element of `getUpdateCounts()` with its corresponding **input position**. To avoid exposing sensitive data, this example returns only indices:

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;

public final class BatchDiagnostics {
    public record Report(
            int batchIndex,
            String driverStatus
    ) {}

    private BatchDiagnostics() {}

    public static List<Report> inspect(
            int submittedCommands, BatchUpdateException failure) {
        int[] counts = failure.getUpdateCounts();
        List<Report> reports = new ArrayList<>();

        for (int i = 0; i < submittedCommands; i++) {
            if (i >= counts.length) {
                reports.add(new Report(
                        i, "No update count from driver"));
                continue;
            }

            int count = counts[i];
            String status;

            if (count == Statement.EXECUTE_FAILED) {
                status = "Driver reported EXECUTE_FAILED";
            } else if (count == Statement.SUCCESS_NO_INFO) {
                status = "Driver reported success, row count unknown";
            } else if (count >= 0) {
                status = "Driver reported " + count + " affected rows";
            } else {
                status = "Unrecognized status code: " + count;
            }

            reports.add(new Report(i, status));
        }

        return List.copyOf(reports);
    }
}
```

`inspect` interprets what is present in the array rather than determining commit status. For instance, `counts = [1, 1]` with 4 inputs produces reports with counts for indices 0–1, and "No update count" for 2–3. If the driver obeys stop-at-error semantics, index 2 is the failing position and 3 was not attempted; on connection drops or driver batch rewrites, rely on driver documentation and DB evidence to confirm what actually happened.

Avoid writing:

```java
// Wrong: entries without a count are assumed definitely unwritten,
// or count > 0 is assumed definitely committed.
boolean persisted = i < counts.length && counts[i] > 0;
```

More useful reporting labels are **driverReportedSuccess**, **driverReportedFailure**, **notReported**, plus a separate field for **transactionOutcome** (`COMMITTED`, `ROLLED_BACK`, `UNKNOWN`). Once a transaction rolls back cleanly, previously reported successful items are no longer newly committed data from this transaction.

### 7.2. Inspecting `SQLState`, Vendor Code, and Exception Chain

`BatchUpdateException` is an `SQLException`, so it exposes these APIs:

```java
System.out.println("SQLState: " + failure.getSQLState());
System.out.println("Vendor code: " + failure.getErrorCode());

for (SQLException e = failure;
     e != null;
     e = e.getNextException()) {
    System.out.printf(
            "Type=%s, SQLState=%s, vendor=%d%n",
            e.getClass().getSimpleName(),
            e.getSQLState(),
            e.getErrorCode());
}
```

This snippet assumes `failure` is a `BatchUpdateException` and requires importing `java.sql.SQLException`. In production, do not dump freely to `System.out`; use a structured logger carrying request ID, operation name, batch index, and sanitized diagnostics.

Commonly useful `SQLState` classes include **`23`** (constraint violation), **`22`** (invalid data/conversion), **`42`** (SQL syntax or access rule), **`08`** (connection), and **`40`** (transaction rollback). Full codes, exception subtypes, and handling can vary by driver and DB; never assume every error class is safe to retry.

When row counts can exceed `int` limits, consider `executeLargeBatch()` and `BatchUpdateException.getLargeUpdateCounts()`, testing against the real driver before adoption.

## 8. When Business Rules Allow Partial Batch Success

Not every import task requires all-or-nothing. For instance, importing 10,000 CSV rows may need to save valid rows and return a report of invalid ones. In that scenario, **design the commit unit** explicitly rather than leaving it to the driver's stop/continue behavior.

### 8.1. Three Common Policies

| Policy | Implementation | Advantages | Drawbacks |
|---|---|---|---|
| **All-or-nothing for the whole batch** | One transaction; roll back everything on failure | Simple to guarantee business consistency | One bad row prevents saving the entire batch |
| **Atomic per chunk** | Split into groups, one transaction per group | Bounds memory/transaction size; easy to retry rolled-back chunks | Earlier chunks may commit before a later chunk fails |
| **Independent per record** | Separate transaction per item; record status per item | Exact clarity on which record succeeded/failed when outcomes are known | More DB round trips, potentially slower; still must handle commit connection drops |

The right choice depends on data requirements. For money transfers or rows that must stay mutually consistent, rolling back only failed items is **insufficient**. For independent imports, accepting partial successes can be more practical.

### 8.2. Strategy: Try Batch, Roll Back Failing Chunk, Then Reprocess Row-by-Row

One way to build an import tool that tolerates per-row errors:

1. Split input into bounded **chunks**, e.g., up to 200 items/chunk.
2. Open a transaction per chunk and execute the batch.
3. On success, verify results and commit the chunk.
4. On `BatchUpdateException`, **roll back the entire chunk** and mark the chunk uncommitted.
5. After rollback succeeds, process items in that chunk in **individual transactions** (or savepoints with a clear contract) to identify valid items and report failing ones.
6. Persist status keyed by a stable `request_id`; if commit outcome is uncertain, reconcile before resubmitting.

Benefit: avoids relying on whether the driver stopped or continued after an error to know **what committed**. Cost: chunks with errors require executing additional SQL statements. Single-item retries must honor business invariants and idempotency; never unconditionally rerun commands that might have committed.

**Important:** After a `BatchUpdateException`, some DBs (notably PostgreSQL) mark the active transaction as aborted. You cannot simply catch the exception and keep running `executeUpdate()` inside that same transaction without performing a valid rollback.

### 8.3. Savepoints for Smaller Recovery Scopes

If the DB and driver support `Savepoint`, you can set a checkpoint before a batch:

```java
Savepoint beforeBatch = connection.setSavepoint();

try {
    statement.executeBatch();
} catch (BatchUpdateException failure) {
    connection.rollback(beforeBatch);
    // The batch has been rolled back to the savepoint;
    // only here can you decide to try individual commands
    // or report the error, per your business contract.
}
```

This snippet requires importing `java.sql.Savepoint` and `java.sql.BatchUpdateException`. `connection` must be in manual transaction mode (`autoCommit=false`) and `statement` is the statement holding the batch. Continue only if `rollback(beforeBatch)` **succeeds** and the DB state is healthy. If rolling back to the savepoint also fails, let the outer coordinator attempt a full rollback.

`Savepoint` **does not auto-commit** anything prior to the checkpoint; the outer transaction must still be committed or rolled back. `Connection.getMetaData().supportsSavepoints()` gives a capability hint, though you must test with your exact SQL statements and driver. Avoid treating savepoints as a cure-all for network drops or uncertain commit outcomes.

### 8.4. Why Not Immediately "Commit Commands Reported as Successful"?

When a batch encounters an error, trying to commit the preceding commands can:

- Violate a business requirement to import the complete dataset together.
- Be impossible because the DB marked the transaction aborted and requires rollback.
- Skip unattempted commands and fail to reflect the full batch outcome.
- Corrupt relationships across rows, such as saving a parent row when child inserts failed.
- Complicate reconciliation if the driver rewrote the batch or returned incomplete responses.

If your goal is partial data ingestion, establish **explicit commit rules upfront**, per item or per chunk, and define how error reports are persisted. Never derive a commit strategy ad hoc from whatever counts array happens to come back.

## 9. Retries, Idempotency, and Post-Error Consistency

### 9.1. Should You Rerun the Entire Batch?

There is no "always retry" or "never retry" rule. Distinguish the scenarios:

| Situation | Safer decision |
|---|---|
| `UNIQUE`, `FOREIGN KEY`, `CHECK`, or type-mismatch data error | Fix the data or conflict; retrying verbatim will usually fail again |
| Syntax error or invalid column name | Fix SQL/schema; do not retry indefinitely |
| Deadlock or serialization failure when the transaction rolled back cleanly | Can retry **a fresh full transaction** with bounded attempts and backoff, if business rules allow |
| Connection lost before any SQL was sent | Can reconnect and retry per policy |
| Connection lost after `executeBatch()` or around `commit()` | Outcome may be **unknown**; reconcile rather than resending blindly |
| An `UPDATE` returns count `0` | Check business contract; sometimes normal, sometimes a conflict |

Use **bounded** retries (max attempts, time limit, backoff, and logging) when proven safe. Drivers may throw subclasses of `SQLTransientException`, yet that class hierarchy is only a transience hint—it does not prove an `INSERT` can be re-sent without creating duplicates.

### 9.2. Using a Stable Request Key for Reconciliation

The sample table has `request_id PRIMARY KEY`. Before retrying a batch whose commit outcome is unclear, the system can inspect those `request_id` values in the DB over a **fresh valid connection** and reconcile import status.

However, checking only whether `request_id` exists is insufficient if the same key could carry a **different payload**. Strict idempotency must verify that the key, business payload, and processing state belong to the same request. If writes carry side effects such as adding stock quantities, ensure those effects are never applied twice.

If the requirement supports ignoring duplicate keys via `ON CONFLICT DO NOTHING`, `INSERT IGNORE`, or `MERGE`, those use **DBMS-specific syntax and semantics**. They can legitimately produce update count `0`, requiring you to adapt count-checking rules to that SQL contract.

## 10. How Batching and Transactions Affect Performance

Batching cuts repeated statement-call overhead, though stuffing more elements into a single batch is not always better. Factors to weigh:

- **Chunk size:** overly large batches consume more memory, lengthen transactions, extend lock durations, and complicate recovery. Test realistic sizes (e.g., 100, 500, 1,000) via benchmarking instead of picking one fixed constant for every DB.
- **Commit boundary:** committing per chunk shortens transaction duration, meaning earlier chunks stay saved if a later chunk fails. Record each chunk's state clearly.
- **Batch rewrite:** some drivers offer options to combine multiple `INSERT` statements into multi-row SQL; this can alter throughput as well as how update counts and generated keys are returned. Test under the exact driver, version, and deployment config.
- **Indexes and constraints:** batches can still hit `UNIQUE`, `CHECK`, `FOREIGN KEY`, or deadlocks; fewer network round trips do not remove those checks.
- **Resources:** use `try-with-resources`; do not leave `ResultSet` or `PreparedStatement` open unnecessarily long. With a statement reused across chunks, `clearBatch()` clears retained pending commands when needed; verify driver reset and error behavior.
- **End-to-end measurement:** evaluate committed rows/second, latency, memory allocation, rolled-back transactions, and retry counts. A design that runs fast on 100% clean input can become very expensive when 1% of input contains errors.

### Generated Keys in Batches

You can create a `PreparedStatement` with `Statement.RETURN_GENERATED_KEYS` and call `getGeneratedKeys()` after the batch. However, **never** assume every driver returns all N keys in exact 1-to-1 order with the N inputs when a batch errors or uses batch rewriting. To reliably correlate outputs back to inputs, use a stable business/correlation key and test key retrieval on your target DB/driver.

## 11. Integration Testing: Inducing Intentional Errors

Use a DB and driver close to production, operate on isolated sample data, and inspect results from a fresh connection after the transaction completes.

| Case | Scenario | What to confirm |
|---|---|---|
| Fully valid batch | Four distinct request IDs, positive quantities | Valid counts, row count matches contract, commit succeeds |
| One duplicate-key item | Index 2 duplicates `request_id` | Throws `BatchUpdateException`; capture counts, `SQLState`, error index, and roll back |
| Failure at first element | Index 0 duplicates key | Count array may be empty or contain error codes depending on driver; do not assume later items ran |
| Failure at last element | Last index violates `CHECK` | Confirm prior items got counts yet roll back under all-or-nothing |
| Driver continues after error | Supported config/DB | Receives `EXECUTE_FAILED` at failing item and inspects subsequent items |
| `SUCCESS_NO_INFO` | Driver or batch mode returning this code | Do not add `-2` to totals; still treat as driver-reported success |
| `UPDATE` matches 0 rows | Run batch `UPDATE ... WHERE id=?` | SQL succeeds, while business logic decides how to handle `0` |
| Batch fails inside transaction | Error at middle element | After rollback, zero new rows from the batch exist |
| Chunked import | Chunk 1 succeeds, chunk 2 fails | Distinct commit states between chunks are accurately represented |
| Connection loss around commit | Fault injection in test environment | Outcome recorded as `UNKNOWN`; no duplicate-creating retry |
| Rollback failure | Simulated error or controlled fault | Preserves original exception and suppressed rollback error |
| Retry with stable ID | Resubmits after commit state is resolved | No duplicate writes or doubled business side effects |

### A Concrete Test Walkthrough

Using the 4 items from Section 2:

1. Create an empty `inventory_imports` table and verify `req-101`, `req-102`, `req-103` do not exist.
2. Call `importAll(items)`; index 2 triggers a unique key violation if the first two inserts succeed in the transaction.
3. Catch `BatchUpdateException` or the appropriate `SQLException`, inspect `getUpdateCounts()` when the exception is indeed `BatchUpdateException`; **do not** hardcode one array shape across all drivers.
4. After the runner rolls back and closes the connection, use a **fresh connection** to verify no new rows from the batch remain.
5. Change index 2's request ID to `req-104`, rerun from scratch, and verify all 4 rows are saved once.

Across DBMSs, exception subtypes or reporting granularity may differ. Tests must evaluate **final data semantics** alongside diagnostic info, rather than matching exception message strings verbatim.

## 12. Checklist for Handling Failing Batches

When a JDBC batch fails, answer in order:

1. **What transaction was the batch running in?** What is `autoCommit`, who owns `commit`/`rollback`, and does the DB support transactions for this table/statement?
2. **What did the driver report?** Was there a `BatchUpdateException`; how long is `getUpdateCounts()`; are there `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, or missing counts?
3. **Can input index ordering be trusted?** Check the driver, SQL shape, batch rewrite options, and generated keys behavior.
4. **Does business logic require all-or-nothing or allow partial success?** Choose a commit unit of the whole batch, per chunk, or per record.
5. **Did rollback succeed?** If it failed or the connection dropped, keep the state uncertain and reconcile.
6. **Is a retry permitted?** Check root cause, idempotency, request IDs, and whether commit might already have occurred.
7. **Did you verify on an independent connection after the transaction?** Actual database state is the ultimate source of truth.

**Remember:** `BatchUpdateException.getUpdateCounts()` tells you **which commands the driver reported processing and how**, while `commit()`/`rollback()` plus database verification determine **which changes actually persist**. Sound batch design keeps those two facts separate and establishes clear policies when outcomes are uncertain.
