# Grouping Parameter Sets With `PreparedStatement.addBatch()` in JDBC

When a Java application needs to insert hundreds of invoice lines, update stock for many products, or record a group of events, the simplest approach is calling `PreparedStatement.executeUpdate()` once per record. That works functionally, but it often creates many round trips between the application, the JDBC driver, and the database. With **the same SQL structure and only changing parameter values**, JDBC provides *batch processing*: call `PreparedStatement.addBatch()` to group multiple parameter sets, then use `executeBatch()` to request execution of the entire group.

This lesson belongs to the **Batch Processing** chapter of the **JDBC** module, focusing on grouping **parameter sets** in `PreparedStatement`, managing batch size, analyzing results, and coordinating transactions. The relevant APIs include `DataSource`, `Connection`, `PreparedStatement`, `Statement`, `BatchUpdateException`, and `SQLException`. No ORM or third-party batching library is required.

After this lesson, you will be able to:

- Distinguish `addBatch()`, `executeBatch()`, `clearBatch()`, and `clearParameters()`.
- Group multiple sets of values into **one parameterized SQL statement** and execute them in chunks.
- Read the resulting `int[]` and handle `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, and `BatchUpdateException`.
- Place batches inside a transaction with `commit()`/`rollback()` aligned to atomicity requirements.
- Choose a batch size and avoid false assumptions about generated key order, speed, or driver behavior.

## 1. From Individual Statements to a Parameterized Batch

Suppose you need to insert three stock adjustment lines into the same table:

```sql
INSERT INTO stock_adjustment
    (request_id, line_no, product_sku, quantity_delta)
VALUES (?, ?, ?, ?);
```

Each row has a different `request_id`, line number, product SKU, and quantity delta. The SQL structure is identical. Calling `executeUpdate()` three times asks the driver to execute three parameter sets sequentially; using a batch moves the parameter sets into a pending command queue:

```text
PreparedStatement: INSERT ... VALUES (?, ?, ?, ?)

setString/setInt ("REQ-7", 1, "SKU-A", +5)  -> addBatch()
setString/setInt ("REQ-7", 2, "SKU-B", -2)  -> addBatch()
setString/setInt ("REQ-7", 3, "SKU-C", +8)  -> addBatch()
                                               |
                                         executeBatch()
                                               |
                                       JDBC driver / DBMS
                                               |
                                         int[] results
```

`addBatch()` **adds the current parameter set to the batch**; it is not a commit command, nor does it mean each row has been written to the database yet. `executeBatch()` is the operation that requests execution of the pending statements. Once an `executeBatch()` run completes, the statement's batch list is cleared per the JDBC contract; you can continue binding new parameters and queuing another batch on the same `PreparedStatement`.

### Minimal Example

```java
String sql = """
        INSERT INTO stock_adjustment
            (request_id, line_no, product_sku, quantity_delta)
        VALUES (?, ?, ?, ?)
        """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setString(1, "REQ-7");
    statement.setInt(2, 1);
    statement.setString(3, "SKU-A");
    statement.setInt(4, 5);
    statement.addBatch(); // First parameter set.

    statement.setString(1, "REQ-7");
    statement.setInt(2, 2);
    statement.setString(3, "SKU-B");
    statement.setInt(4, -2);
    statement.addBatch(); // Second parameter set.

    int[] results = statement.executeBatch();
    System.out.println("Result count: " + results.length); // Typically: 2.
}
```

The example above illustrates parameter grouping, but **does not yet manage a transaction spanning multiple batches**. If the DB has `autoCommit = true`, behavior when part of a batch fails can differ across drivers and DBMSs. For a multi-row write request requiring *all or nothing*, use the transaction pattern in Section 4.

## 2. How Does `addBatch()` Differ From `executeBatch()` and `clearBatch()`?

| API | Role | Key takeaway |
| --- | --- | --- |
| `setInt`, `setString`, `setBigDecimal`, ... | Binds parameters for the current addition | Parameter indices are **1-based** |
| `PreparedStatement.addBatch()` | Records the current parameter set as a pending command | Can be called repeatedly before execution |
| `PreparedStatement.executeBatch()` | Requests execution of the queued commands and returns `int[]` | May throw `BatchUpdateException` if a command fails |
| `PreparedStatement.clearBatch()` | Discards queued commands that have not yet executed | Does not undo commands already run on the DB |
| `PreparedStatement.clearParameters()` | Clears the **current parameter values** on the statement | Does not clear commands already saved in the batch |
| `Connection.commit()` / `rollback()` | Confirms / undoes the transaction | Not a replacement API for `executeBatch()` |

An easy mistake is that **parameters persist across bindings**. If you bind all four positions on the first row and forget position 4 on the next row, the previous value may still remain in the `PreparedStatement`'s parameter state. The practical rule is to **bind every placeholder for every row before calling `addBatch()`**, especially when some columns allow `NULL`.

```java
// For a nullable VARCHAR column:
if (note == null) {
    statement.setNull(5, java.sql.Types.VARCHAR);
} else {
    statement.setString(5, note);
}
statement.addBatch();
```

This snippet assumes the SQL statement has a **5th parameter** for `note`; it does not apply directly to the 4-parameter `INSERT` above. `setNull` explicitly declares the SQL type of the `NULL` value per the column contract and driver type-conversion rules.

When using `PreparedStatement`, distinguish the no-argument `addBatch()` from `Statement.addBatch(String sql)`. The variant taking an SQL string is for plain `Statement` and is not how you queue parameter sets on a `PreparedStatement` with precompiled SQL. The goal of this lesson is to keep the SQL fixed, swap parameter values via `setXxx`, and call `addBatch()`.

## 3. Preparing the Table and Data Model

The main example logs a group of inventory adjustments for auditing. Each request has a `request_id` and multiple `line_no` entries. This is a **change log**, not a direct update to live stock quantities; applying those deltas to the actual inventory table is a separate business decision.

```sql
CREATE TABLE stock_adjustment (
    request_id     VARCHAR(64) NOT NULL,
    line_no        INTEGER NOT NULL,
    product_sku    VARCHAR(64) NOT NULL,
    quantity_delta INTEGER NOT NULL CHECK (quantity_delta <> 0),
    PRIMARY KEY (request_id, line_no)
);
```

The composite primary key `(request_id, line_no)` uniquely identifies each line within a request. If two requests reuse the same `request_id`, they can collide on the primary key; handling duplicate requests automatically (*idempotency*) requires dedicated design—do not assume batching will silently ignore duplicate rows.

Java input should be strongly typed. Use a `record` (Java 16+) to represent an immutable line after creation:

```java
import java.util.Objects;

public record AdjustmentLine(String sku, int quantityDelta) {
    public AdjustmentLine {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || sku.length() > 64) {
            throw new IllegalArgumentException("sku must contain 1..64 characters");
        }
        if (quantityDelta == 0) {
            throw new IllegalArgumentException("quantityDelta must not be zero");
        }
    }
}
```

These checks are strictly for this example. A real application also has to determine whether SKUs are case-sensitive, require Unicode normalization, or have character restrictions; never silently mutate strings inside a mapper just to pass DB checks.

## 4. Complete Example: Grouping Up to 500 Parameter Sets per Call

A giant batch can consume substantial memory in the application or driver and hit DB parameter-count or packet-size limits. Instead of queuing every single row before executing, you can **flush in bounded chunks** on the same `PreparedStatement` and within the same transaction.

The `AdjustmentBatchWriter` below takes a `requestId` and a list of lines, groups up to `500` parameter sets per batch, calls `executeBatch()` whenever a chunk fills up, and flushes any remaining lines at the end. It calls `commit()` **only after all chunks succeed**.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class AdjustmentBatchWriter {
    private static final int BATCH_SIZE = 500;

    private static final String INSERT = """
            INSERT INTO stock_adjustment
                (request_id, line_no, product_sku, quantity_delta)
            VALUES (?, ?, ?, ?)
            """;

    private final DataSource dataSource;

    public AdjustmentBatchWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public int insert(String requestId, List<AdjustmentLine> input)
            throws SQLException {
        Objects.requireNonNull(requestId, "requestId");
        if (requestId.isBlank() || requestId.length() > 64) {
            throw new IllegalArgumentException("Invalid requestId");
        }

        List<AdjustmentLine> lines = List.copyOf(
                Objects.requireNonNull(input, "input"));
        if (lines.isEmpty()) {
            return 0; // Do not open a connection when there are no lines.
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement = connection.prepareStatement(INSERT)) {
                    int pending = 0;

                    for (int i = 0; i < lines.size(); i++) {
                        AdjustmentLine line = lines.get(i);

                        // Bind all four parameters for EVERY set.
                        statement.setString(1, requestId);
                        statement.setInt(2, i + 1);
                        statement.setString(3, line.sku());
                        statement.setInt(4, line.quantityDelta());
                        statement.addBatch();
                        pending++;

                        if (pending == BATCH_SIZE) {
                            verifyCounts(statement.executeBatch(), pending);
                            pending = 0;
                        }
                    }

                    if (pending > 0) {
                        verifyCounts(statement.executeBatch(), pending);
                    }
                }

                // Commit only after every batch has succeeded.
                connection.commit();
                return lines.size();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void verifyCounts(int[] counts, int expected)
            throws SQLException {
        if (counts.length != expected) {
            throw new SQLException("Unexpected batch result length: "
                    + counts.length + " instead of " + expected);
        }

        for (int count : counts) {
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new SQLException("Unexpected INSERT count: " + count);
            }
        }
    }
}
```

Usage example:

```java
import java.util.List;

AdjustmentBatchWriter writer = new AdjustmentBatchWriter(dataSource);

int inserted = writer.insert("REQ-2026-001", List.of(
        new AdjustmentLine("SKU-A", 5),
        new AdjustmentLine("SKU-B", -2),
        new AdjustmentLine("SKU-C", 8)));

System.out.println("Number of lines requested and inserted successfully: " + inserted);
// 3, if all executeBatch and commit calls complete successfully.
```

The example uses Java 17+ for `record` and text blocks `"""`. It assumes `dataSource` is configured, the DB supports transactions, and the driver supports `PreparedStatement` batching. Some DBs differ in `CHECK` syntax or `VARCHAR` length limits; adapt the DDL to your actual environment. The code actively throws an error if an update count violates the assumption that "each parameter set inserts exactly one row," instead of silently reporting success.

### Analyzing the Key Points

| Location | Meaning |
| --- | --- |
| `List.copyOf(input)` | Freezes the input list while building the batch; `AdjustmentLine` elements are immutable records |
| `setString` / `setInt` | Binds values into placeholders of **the same** SQL statement |
| `statement.addBatch()` | Records the bound parameter set; does not commit data |
| `pending == BATCH_SIZE` | Caps the number of queued parameter sets; prevents unbounded accumulation |
| `statement.executeBatch()` | Executes one queued chunk and returns results |
| `verifyCounts(...)` | Validates results against the one-`INSERT`/one-row contract |
| `connection.commit()` | Confirms **all** chunks inside one transaction |
| `connection.rollback()` | Attempts to undo all executed but uncommitted chunks on failure |

In each iteration, `pending` counts **queued parameter sets**, not total committed rows. After `executeBatch()` succeeds, the statement's batch queue is cleared and `pending` resets to 0. Statements executed in earlier chunks remain **uncommitted changes** in the transaction; if a later chunk fails, `rollback()` can still undo them on a transactional DB.

The returned value `lines.size()` is **the number of parameter sets confirmed successful under the method's policy** after `commit` completes, not a sum computed from `int[]`. This distinction matters because `SUCCESS_NO_INFO` means the driver reported command success without providing the affected row count. If business logic requires counting actual rows precisely, you must choose an appropriate DB/driver contract or reconcile with a post-commit query; do not blindly translate `SUCCESS_NO_INFO` to "exactly one row changed" for every kind of SQL statement.

## 5. Understanding What `executeBatch()` Returns

On success, `PreparedStatement.executeBatch()` returns `int[]`. Under the JDBC contract, elements correspond to the commands in the batch in the order they were added, though a driver may report **unknown affected row count** rather than a concrete number.

Common values:

| Value in `int[]` | Meaning | Interpretation in the `INSERT` example |
| --- | --- | --- |
| `1` | One row was affected | Matches the expectation of adding one row |
| `0` | Zero rows were affected | Unusual for the sample `INSERT`; treat as an error |
| `2` or another positive number | Number of affected rows reported by the driver | Unusual for a single-row contract; review SQL/driver |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Command succeeded, but the driver provided no row count | Accept success without inferring an exact row count |
| `Statement.EXECUTE_FAILED` (`-3`) | Command in the batch failed | Report error and roll back if atomicity is required |

Example batch result check:

```java
int[] counts = statement.executeBatch();
for (int count : counts) {
    if (count == Statement.SUCCESS_NO_INFO) {
        // Succeeded, exact row count unknown.
    } else if (count == Statement.EXECUTE_FAILED) {
        throw new SQLException("A batch command failed");
    } else if (count != 1) {
        throw new SQLException("Expected one inserted row, got " + count);
    }
}
```

`EXECUTE_FAILED` is typically seen in **`BatchUpdateException`'s count array when the driver continues executing after a failure**; normal successful execution paths need not produce this status. Do not sum the integers in the array because negative values carry status meaning, not affected row counts.

### When `BatchUpdateException` Occurs

If a command in the batch fails, the driver may throw `BatchUpdateException` (a subclass of `SQLException`). In that situation, there is no universal rule that the DB automatically rolled back **all** preceding commands. JDBC allows drivers either to stop immediately at the error or to continue with subsequent commands; detailed results depend on how the driver reports them.

```java
try {
    int[] counts = statement.executeBatch();
    verifyCounts(counts, expected);
} catch (BatchUpdateException failure) {
    int[] partialCounts = failure.getUpdateCounts();
    // For diagnostics: some commands may have run before the error.
    // Do not treat commands with count = 1 as already committed.
    // The Connection-owning layer must roll back per the business contract.
    throw failure;
}
```

The snippet above assumes it sits inside a class with `verifyCounts` as in the main example and with `statement` and `expected` already declared. It shows how to **read diagnostic info** while propagating the exception to the transaction layer. If you want `long[]` counts for huge update counts, JDBC also provides `executeLargeBatch()` and `BatchUpdateException.getLargeUpdateCounts()` on supporting drivers; do not switch to that API simply because the batch list has many items, as `int[]` represents **rows per command**, not the batch list length.

**Operational rule:** When all-or-nothing writes are required, a failure on any parameter set fails the entire operation. The transaction-owning layer rolls back and returns an error. Do not manually retry only the "failing" parameter sets inside a transaction in an unclear state, because some DBs mark a transaction as aborted after a constraint violation.

## 6. Batching and Transactions Solve Two Different Problems

`PreparedStatement.addBatch()` and `executeBatch()` are tools for **grouping commands and requesting execution in chunks**. They do not enforce atomicity across multiple parameter sets, especially when the `Connection` is in `autoCommit = true`. To achieve "all of the batch or nothing," you must manage transactions explicitly.

| Aspect | Batch | Transaction |
| --- | --- | --- |
| Primary APIs | `addBatch`, `executeBatch`, `clearBatch` | `setAutoCommit(false)`, `commit`, `rollback` |
| Purpose | Reduce overhead of executing many commands with the same structure | Maintain atomicity and consistency of changes |
| When one command fails | Driver may stop or continue part of the batch | Application decides to roll back the entire transaction if partial results are unacceptable |
| Batch size relevance | Yes, to control queued command count | Can contain **multiple** batches in one transaction |
| Interchangeability | Does not replace a transaction | Does not automatically optimize SQL round trips |

For instance, an order with 1,200 lines and `BATCH_SIZE = 500` runs in three passes: **500 + 500 + 200**. All three passes still belong to the same transaction in `AdjustmentBatchWriter`. If the third pass hits a primary key error, the rows successfully executed in the first two passes **must also be rolled back**.

Note that `commit()` can fail due to a dropped connection at the exact moment the DB confirms the transaction. In that case, the client may **not know for certain** whether the operation committed or not; calling `rollback()` after a network error does not always prove all changes were undone. When designing retries, use a request identifier or an appropriate reconciliation mechanism to avoid creating duplicate data. The `(request_id, line_no)` key in the example helps identify records of a request, though building a truly idempotent API requires handling the full status and result of the previous call.

### Should You `commit()` After Every Small Batch?

This depends on business requirements. For an operation that requires atomicity across **the whole list**, committing every 500 rows breaks the contract: a failure in the third batch leaves 1,000 committed rows behind. For large imports where business logic allows each chunk to be an independent unit, committing per chunk can reduce lock duration and transaction size, provided you clearly record which chunks completed and how to rerun failed chunks.

## 7. `clearBatch()` and Managing Unexecuted Commands

Not every workflow executes all queued parameter sets. For example, a user cancels the action before `executeBatch()` is called, or the program detects an invalid value after adding several sets. In such cases, you can call `clearBatch()` to discard the commands **pending inside the `PreparedStatement`**:

```java
statement.setString(1, "REQ-8");
statement.setInt(2, 1);
statement.setString(3, "SKU-A");
statement.setInt(4, 2);
statement.addBatch();

if (cancelRequested) {
    statement.clearBatch(); // Discards the queued set not yet sent via executeBatch.
} else {
    statement.executeBatch();
}
```

`clearBatch()` **does not mean rollback**. If you already called `executeBatch()` on the first chunk and then call `clearBatch()` on the second chunk, changes from the first chunk remain inside the transaction, and you must call `rollback()` to undo them. Likewise, `clearParameters()` only clears the parameter values currently bound to the statement; it does not replace `clearBatch()`.

When a batch fails, you should close the `PreparedStatement` and handle the transaction per your defined policy, rather than trying to guess internal state and keep reusing the same statement for critical records.

## 8. Choosing a Batch Size and Practical Performance

There is no universal optimal number for every application. `BATCH_SIZE = 500` in the example is an **illustrative value**, not a mandatory recommendation. The right value depends on row size, placeholder count, DB/driver limits, network speed, transaction log, memory pressure, and concurrent connections.

| Batch too small | Moderate batch | Batch too large |
| --- | --- | --- |
| Many round trips and JDBC overhead | Balances round trips and memory; easy to measure | May consume high RAM, hold transactions open long, or hit packet/parameter limits |
| Easy to pinpoint failing row | Easy to chunk and manage rollback | Failure late in the batch can waste much prior work |
| Often underutilizes driver optimizations | Usually a good experimental starting point | Not guaranteed faster if DB is bottlenecked on disk writes or locks |

Sensible measurement steps:

1. Take the **non-batched case** as a baseline: same dataset, same DB, and same transaction conditions.
2. Test controlled batch sizes such as 50, 200, 500, and 1,000 rows, depending on practical limits.
3. Measure total processing time, commands/second, transaction duration, memory, and lock wait errors.
4. Measure under realistic concurrency, not just a single uncontended thread.
5. Verify data after commit and test mid-batch failures to ensure optimizations do not break atomicity.

Some drivers offer a **batch rewrite** mechanism that turns batches into multi-row SQL or uses a specialized protocol to boost throughput, which may require driver configuration options. Do not assume `executeBatch()` always equals **one network round trip** or is always received by the DB as **a single SQL statement**. Check your specific driver documentation and measure on the target system. If optimizations alter execution mechanics or order, also verify constraints, generated keys, and trigger interactions.

### Checking Batch Support From the Driver

JDBC exposes metadata:

```java
try (Connection connection = dataSource.getConnection()) {
    boolean supported = connection.getMetaData().supportsBatchUpdates();
    System.out.println("Batch updates supported: " + supported);
}
```

`true` indicates the driver/DB reports batch support; it does not guarantee every SQL type or special feature behaves identically across driver versions. If `false`, the application can fall back to an `executeUpdate()` loop using **the same `PreparedStatement` and transaction**; throughput may be lower, but the atomicity contract is preserved if commit/rollback are managed properly. For applications where batching is mandatory, you can fail configuration checks early and stop before writing.

## 9. Limitations of Batching and Common Mistakes

| Mistake or scenario | Consequence | Fix |
| --- | --- | --- |
| Forgetting `addBatch()` inside the loop | Only the last set or none runs via the batch | Call `addBatch()` after binding all parameters for each row |
| Forgetting `executeBatch()` | Pending queue is never executed | Flush when chunk size is reached and flush the remainder after the loop |
| Forgetting to bind a placeholder on a later row | May reuse the previous parameter value | Always bind all placeholders, including `setNull` |
| Calling `clearParameters()` to clear the batch | Queued parameter sets may still remain in the queue | Use `clearBatch()` when discarding unexecuted commands |
| Assuming successful `executeBatch()` means committed | With `autoCommit = false`, the transaction has not ended yet | Return success only after `commit()` |
| Second batch fails after first batch committed | Saves part of an atomic request | Wrap chunks in one transaction and roll back on error |
| Summing integers in `int[]` directly | `SUCCESS_NO_INFO = -2` is not a negative row count | Interpret each status individually |
| Catching `BatchUpdateException` and ignoring it | May leave partial changes behind | Diagnose from update counts, then roll back or handle per an explicit policy |
| Using overly large batches | Increases RAM, transaction pressure, and hits driver/DB limits | Split into chunks and benchmark actual performance |
| Expecting `getGeneratedKeys()` to match every row in the batch | Key count or order can vary by driver/rewrite mode | Test on the target DB or insert parent rows individually when exact keys are needed |
| Batching heterogeneous SQL with `PreparedStatement` | Incompatible with parameter-set grouping | Separate into distinct `PreparedStatement` instances per SQL shape |

### Is Batching Suitable for Generated Keys?

JDBC provides `getGeneratedKeys()`, and some drivers can return multiple keys for batched `INSERT` statements. However, **you should not assume returned keys will always be complete, properly typed, and ordered 1-to-1 per row** across all drivers, especially when a driver rewrites batches into multi-row `INSERT` statements. If you must pair generated keys reliably with each parent record to insert child records, verify the DB/driver contract or insert parent rows individually and retrieve each key per row. The main example uses the business key `(request_id, line_no)` to avoid depending on auto-generated keys.

### Does Batching Protect Against SQL Injection?

`PreparedStatement` with `?` placeholders and `setXxx` methods **parameterizes SQL values**. That is what protects against concatenating user input directly into SQL syntax. `addBatch()` only queues multiple parameter assignments; it does not allow placeholders in place of table names, column names, or SQL keywords. If dynamic SQL identifiers must be built, use only explicitly allowlisted values from the application.

## 10. Testing Batching Against a Real Database

Certain batch behaviors follow the general JDBC contract, while execution and reporting details depend on the driver and DB. Test cases to include:

| Scenario | What to verify |
| --- | --- |
| 3 valid lines, one batch | All 3 rows written with matching `line_no`, SKU, and quantity delta |
| Empty list | Returns 0 without opening an unnecessary transaction |
| 500 lines | Flushes exactly one batch; commits completely |
| 501 lines | Flushes two batches (500 and 1); all data written |
| 1,200 lines | Flushes three batches (500, 500, and 200); commits in one transaction |
| Later batch has a duplicate primary key | Error occurs; all new rows of the request roll back, including earlier batches |
| Driver reports `SUCCESS_NO_INFO` | Does not treat `-2` as a negative row count; still handles success state |
| One batch command fails | Inspect `BatchUpdateException.getUpdateCounts()`; roll back per contract |
| Connection drops right at commit | Do not assume rollback occurred; reconcile before retrying |
| Two requests share the same `request_id` | Primary key constraint or idempotency policy handles consistently |

**Note on testing rollback:** The `AdjustmentLine` record rejects `quantityDelta = 0` in Java, so merely passing `0` does not prove the DB can roll back after executing part of a batch. To test real rollback, pre-populate a row whose `(request_id, line_no)` key collides **with a row in the middle or end of the run**, then call `insert`. After the failure, query on a different connection and verify only the rows that existed **before the transaction** remain, with none of the new rows from the failed call.

For performance tests, record both elapsed time and data correctness, not just the number of `executeBatch()` calls. Batching can cut overhead, but overall results also depend on indexes, constraints, triggers, storage engine writes, and concurrent load.

## 11. Self-Check Exercises

**Exercise 1 — Spot the missing flush.** With 1,001 lines and batch size 500, a loop only calls `executeBatch()` when `pending == 500` and does nothing after the loop ends. How many lines are requested for execution?

**Answer:** 1,000 lines are requested in two batches; **the final 1 line remains pending**. You must call `executeBatch()` once more when `pending > 0`.

**Exercise 2 — Distinguish the APIs.** A method has called `addBatch()` three times. Is calling `clearParameters()` followed by `executeBatch()` the right way to cancel the three queued parameter sets?

**Answer:** No. `clearParameters()` clears the current parameter values; `clearBatch()` is what cancels commands waiting in the batch.

**Exercise 3 — Reading results.** An `executeBatch()` call returns `[1, SUCCESS_NO_INFO, 1]`. Can you sum the elements and conclude that exactly 0 rows were updated?

**Answer:** No. `SUCCESS_NO_INFO = -2` is a status code indicating success with **unknown row count**, not an arithmetic value to sum.

**Exercise 4 — Mid-batch error across multiple batches.** Batches 1 and 2 succeeded but have not committed. Batch 3 throws `BatchUpdateException`. If all 1,200 lines must be saved completely, what should happen?

**Answer:** Attempt `rollback()` on the entire transaction and return an error; do not keep the first two batches as partial success.

**Exercise 5 — Retained parameters.** An `INSERT` has five placeholders, where parameter 5 is a nullable note. Row 1 sets a note; row 2 has no note and sets only the first four parameters. Why is this dangerous?

**Answer:** The 5th placeholder may retain the value from the previous row. You must call `setNull(5, Types.VARCHAR)` on rows without a note before calling `addBatch()`.

**Exercise 6 — Choosing transaction boundaries.** An ingestion team wants to save 100,000 events, allowing each chunk of 500 events to commit independently with a mechanism to rerun failed chunks. Is a single transaction required for all 100,000 events?

**Answer:** No; when business rules allow partial success per chunk, you can commit per chunk and track progress. If all 100,000 rows are a single atomic operation, you must maintain an appropriate transaction boundary or redesign the requirement to avoid an overly large transaction.

## Summary

`PreparedStatement.addBatch()` is JDBC's standard tool for **grouping multiple parameter sets for the same SQL statement**. For each row, bind all parameters via `setXxx`, call `addBatch()`, and then call `executeBatch()` when reaching the chunk size or finishing the list. Interpret each result element by its meaning—especially `SUCCESS_NO_INFO` and `BatchUpdateException`—and never infer that commands are committed automatically. When an operation must succeed atomically as a whole, use the same `Connection` with `autoCommit = false`, execute every chunk, then `commit()` once or `rollback()` on error. Verify `supportsBatchUpdates()`, batch size, generated keys, and error behavior on your actual deployment DB/driver to achieve performance while honoring your data contract.
